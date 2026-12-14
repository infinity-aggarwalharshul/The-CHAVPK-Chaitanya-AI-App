import io
import http.client
import json
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request

import server


class EnterpriseVectorApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.db_path = server.Path(cls.temp_dir.name) / "test.db"
        server.init_db(cls.db_path)
        server.ChavpkHandler.db_path = cls.db_path
        conn = server.get_connection(cls.db_path)
        try:
            cls.tenant_id = "tenant-test-account"
            conn.execute(
                "INSERT INTO vector_tenants (user_id, tenant_id) VALUES (?, ?)",
                (2, cls.tenant_id),
            )
            cls.token = server.create_session(conn, 2)
            conn.commit()
        finally:
            conn.close()
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.ChavpkHandler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.port = cls.httpd.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join()
        cls.temp_dir.cleanup()

    def request(self, path, body=None, token=None, method="POST"):
        conn = http.client.HTTPConnection("127.0.0.1", self.port)
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        encoded_body = json.dumps(body) if body is not None else None
        conn.request(method, path, encoded_body, headers)
        response = conn.getresponse()
        payload = json.loads(response.read())
        conn.close()
        return response.status, payload

    def configured_env(self):
        return patch.dict(
            "os.environ",
            {
                "CHAVPK_QDRANT_URL": "https://qdrant.example",
                "CHAVPK_QDRANT_API_KEY": "qdrant-test-key",
                "CHAVPK_QDRANT_COLLECTION": "enterprise-test",
                "CHAVPK_EMBEDDING_API_URL": "https://embeddings.example/v1/embeddings",
                "CHAVPK_EMBEDDING_API_KEY": "embedding-test-key",
                "CHAVPK_EMBEDDING_MODEL": "test-model",
                "CHAVPK_VECTOR_SIZE": "2",
            },
        )

    def mock_vector_service(self, request: Request, timeout: int = 20):
        if request.full_url.endswith("/collections/enterprise-test") and request.method == "GET":
            payload = {"result": {"status": "green"}}
        elif request.full_url.endswith("/v1/embeddings"):
            self.assertEqual(request.headers.get("Authorization"), "Bearer embedding-test-key")
            inputs = json.loads(request.data)["input"]
            payload = {"data": [{"index": index, "embedding": [0.25, 0.75]} for index, _ in enumerate(inputs)]}
        elif "/points/search" in request.full_url:
            body = json.loads(request.data)
            self.assertEqual(
                body["filter"]["must"][0]["match"]["value"],
                self.tenant_id,
            )
            payload = {
                "result": [
                    {
                        "score": 0.91,
                        "payload": {
                            "tenant_id": self.tenant_id,
                            "document_id": "handbook",
                            "title": "Handbook",
                            "text": "Account-specific content",
                            "metadata": {"department": "engineering"},
                        },
                    },
                    {
                        "score": 0.88,
                        "payload": {
                            "tenant_id": "another-account",
                            "document_id": "private",
                            "text": "Must not be returned",
                        },
                    },
                ]
            }
        elif "/points?wait=true" in request.full_url:
            body = json.loads(request.data)
            self.assertEqual(body["points"][0]["payload"]["tenant_id"], self.tenant_id)
            self.assertEqual(request.headers.get("Api-key"), "qdrant-test-key")
            payload = {"result": {"status": "completed"}}
        elif "/points/delete?wait=true" in request.full_url:
            body = json.loads(request.data)
            self.assertIn("filter", body)
            must = body["filter"]["must"]
            self.assertEqual(must[0]["match"]["value"], self.tenant_id)
            payload = {"result": {"status": "completed"}}
        else:
            self.fail(f"Unexpected vector service request: {request.method} {request.full_url}")
        return io.BytesIO(json.dumps(payload).encode("utf-8"))

    def test_upsert_and_search_are_authenticated_and_tenant_scoped(self):
        path = "/api/v1/enterprise/vectors/upsert"
        with self.configured_env(), patch.object(server, "urlopen", side_effect=self.mock_vector_service) as upstream:
            status, result = self.request(
                path,
                {"document_id": "handbook", "title": "Handbook", "text": "Internal guide " * 900},
                self.token,
            )
            self.assertEqual(status, 200)
            self.assertTrue(result["ok"])
            self.assertEqual(result["document_id"], "handbook")

            status, result = self.request(
                "/api/v1/enterprise/vectors/search",
                {"query": "how do we deploy", "limit": 5},
                self.token,
            )
            self.assertEqual(status, 200)
            self.assertEqual(len(result["results"]), 1)
            self.assertEqual(result["results"][0]["document_id"], "handbook")
            self.assertGreaterEqual(upstream.call_count, 7)

    def test_vector_api_requires_a_valid_session(self):
        with self.configured_env(), patch.object(server, "urlopen") as upstream:
            status, payload = self.request(
                "/api/v1/enterprise/vectors/search",
                {"query": "secret"},
            )
        self.assertEqual(status, 401)
        self.assertFalse(payload["ok"])
        upstream.assert_not_called()

    def test_invalid_search_limit_is_rejected_before_upstream_calls(self):
        with self.configured_env(), patch.object(server, "urlopen") as upstream:
            status, payload = self.request(
                "/api/v1/enterprise/vectors/search",
                {"query": "guide", "limit": 21},
                self.token,
            )
        self.assertEqual(status, 400)
        self.assertIn("limit", payload["error"])
        upstream.assert_not_called()

    def test_missing_vector_configuration_returns_service_unavailable(self):
        with patch.dict("os.environ", {}, clear=True):
            status, payload = self.request(
                "/api/v1/enterprise/vectors/search",
                {"query": "guide"},
                self.token,
            )
        self.assertEqual(status, 503)
        self.assertIn("CHAVPK_QDRANT_URL", payload["error"])

    def test_delete_is_scoped_to_the_authenticated_account(self):
        with self.configured_env(), patch.object(server, "urlopen", side_effect=self.mock_vector_service):
            status, payload = self.request(
                "/api/v1/enterprise/vectors/delete",
                {"document_id": "handbook"},
                self.token,
            )
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])

    def test_missing_qdrant_collection_is_created_with_configured_dimension(self):
        created = []

        def qdrant_create(request, timeout=20):
            if request.method == "GET":
                raise HTTPError(request.full_url, 404, "Not Found", {}, None)
            created.append(json.loads(request.data))
            return io.BytesIO(b'{"result":true}')

        with self.configured_env(), patch.object(server, "urlopen", side_effect=qdrant_create):
            server._ensure_qdrant_collection(server._vector_config())

        self.assertEqual(created, [{"vectors": {"size": 2, "distance": "Cosine"}}])

    def test_static_server_serves_problem_solver_and_complete_app_page(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port)
        try:
            conn.request("GET", "/problem_solver.js")
            script_response = conn.getresponse()
            script = script_response.read().decode("utf-8")
            self.assertEqual(script_response.status, 200)
            self.assertIn("function buildPlan", script)

            conn.request("GET", "/")
            page_response = conn.getresponse()
            page = page_response.read().decode("utf-8")
            self.assertEqual(page_response.status, 200)
            self.assertIn('<script src="https://cdn.tailwindcss.com/3.4.17"></script>', page)
            self.assertIn('<script src="problem_solver.js"></script>', page)
            self.assertTrue(page.rstrip().endswith("</html>"))
        finally:
            conn.close()

    def test_existing_server_api_smoke_flows(self):
        status, health = self.request("/api/v1/health", method="GET")
        self.assertEqual(status, 200)
        self.assertTrue(health["ok"])

        status, registered = self.request(
            "/api/v1/auth/register",
            {
                "full_name": "Smoke Test",
                "username": "smoke-test",
                "email": "smoke-test@example.com",
                "password": "SmokePass123",
                "department": "Testing",
            },
        )
        self.assertEqual(status, 201)
        token = registered["token"]
        passkey = registered["user"]["passkey"]

        status, login = self.request(
            "/api/v1/auth/login",
            {
                "login_type": "company",
                "identifier": "smoke-test",
                "password": "SmokePass123",
                "passkey": passkey,
            },
        )
        self.assertEqual(status, 200)
        token = login["token"]
        status, profile = self.request("/api/v1/auth/me", method="GET", token=token)
        self.assertEqual(status, 200)
        self.assertEqual(profile["user"]["username"], "smoke-test")

        status, payment = self.request(
            "/api/v1/payments/submit",
            {
                "plan": "task_pass",
                "method": "upi_qr",
                "utr_or_hash": f"SMOKE-{server.uuid.uuid4().hex}",
            },
            token,
        )
        self.assertEqual(status, 201)
        self.assertEqual(payment["user"]["plan"], "freemium")
        self.assertEqual(payment["receipt"]["status"], "Demo - Unverified")
        self.assertEqual(payment["user"]["task_pass_credits"], 0)

        status, task = self.request(
            "/api/v1/tasks/execute",
            {"title": "Smoke test task", "tier": "freemium", "reward_usd": 5000},
            token,
        )
        self.assertEqual(status, 201)
        self.assertTrue(task["ok"])
        self.assertEqual(task["user"]["wallet_usd"], 0)

        status, invalid_tier = self.request(
            "/api/v1/tasks/execute",
            {"title": "Invalid tier task", "tier": "unlimited"},
            token,
        )
        self.assertEqual(status, 400)
        self.assertIn("tier", invalid_tier["error"])

        status, uploaded = self.request(
            "/api/v1/vault/upload",
            {"file_name": "smoke.txt", "file_type": "text/plain", "content_base64": "c21va2U="},
            token,
        )
        self.assertEqual(status, 201)
        file_id = uploaded["file"]["id"]
        status, files = self.request("/api/v1/vault/list", method="GET", token=token)
        self.assertEqual(status, 200)
        self.assertTrue(any(item["id"] == file_id for item in files["files"]))
        status, deleted = self.request(f"/api/v1/vault/{file_id}", method="DELETE", token=token)
        self.assertEqual(status, 200)
        self.assertTrue(deleted["ok"])

        status, contact = self.request(
            "/api/v1/contact",
            {"name": "Smoke Test", "email": "smoke-test@example.com", "message": "Smoke test"},
        )
        self.assertEqual(status, 201)
        status, stats = self.request("/api/v1/db/stats", method="GET", token=token)
        self.assertEqual(status, 403)
        self.assertIn("error", stats)


if __name__ == "__main__":
    unittest.main()
