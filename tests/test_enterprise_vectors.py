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

    def setUp(self):
        conn = server.get_connection(self.db_path)
        try:
            conn.execute(
                "UPDATE users SET plan = 'freemium', free_tasks_used = 0, free_tasks_limit = 3, task_pass_credits = 0 WHERE id = 2"
            )
            conn.execute("DELETE FROM task_executions WHERE user_id = 2")
            conn.commit()
        finally:
            conn.close()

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

        status, verification = self.request(
            "/api/v1/auth/verify-email",
            {"email": "smoke-test@example.com"},
        )
        self.assertEqual(status, 200)
        self.assertTrue(verification["verified"])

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

        status, otp = self.request("/api/v1/auth/otp", {"identifier": "smoke-test"})
        self.assertEqual(status, 200)
        status, otp_login = self.request(
            "/api/v1/auth/login",
            {
                "login_type": "company",
                "identifier": "smoke-test",
                "password": "SmokePass123",
                "otp": otp["demo_otp"],
            },
        )
        self.assertEqual(status, 200)
        token = otp_login["token"]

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
        self.assertEqual(payment["user"]["plan"], "task_pass")
        status, payment_history = self.request("/api/v1/payments/history", method="GET", token=token)
        self.assertEqual(status, 200)
        self.assertTrue(payment_history["payments"])

        status, task = self.request(
            "/api/v1/tasks/execute",
            {"title": "Smoke test task", "tier": "freemium"},
            token,
        )
        self.assertEqual(status, 201)
        self.assertTrue(task["ok"])
        status, history = self.request("/api/v1/tasks/history", method="GET", token=token)
        self.assertEqual(status, 200)
        smoke_task = next(item for item in history["tasks"] if item["title"] == "Smoke test task")
        self.assertEqual(smoke_task["execution_mode"], "light")
        self.assertEqual(smoke_task["worker_limit"], 1)

        status, uploaded = self.request(
            "/api/v1/vault/upload",
            {"file_name": "smoke.txt", "file_type": "Document"},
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
        status, stats = self.request("/api/v1/db/stats", method="GET")
        self.assertEqual(status, 200)
        self.assertIn("counts", stats)

        status, guest = self.request("/api/v1/auth/login", {"login_type": "guest"})
        self.assertEqual(status, 200)
        self.assertEqual(guest["user"]["role"], "guest")

        status, logout = self.request("/api/v1/auth/logout", {}, token)
        self.assertEqual(status, 200)
        self.assertTrue(logout["ok"])
        status, expired_profile = self.request("/api/v1/auth/me", method="GET", token=token)
        self.assertEqual(status, 401)
        self.assertFalse(expired_profile["ok"])

    def test_batch_is_created_atomically_with_selected_worker_mode(self):
        status, response = self.request(
            "/api/v1/tasks/execute-batch",
            {
                "execution_mode": "heavy",
                "tier": "freemium",
                "model": "test-model",
                "tasks": [
                    {"title": "Analyze quarterly trends", "summary": "Finance"},
                    {"title": "Review data pipeline", "summary": "Engineering"},
                    {"title": "Draft migration plan", "summary": "Platform"},
                ],
            },
            self.token,
        )

        self.assertEqual(status, 201)
        self.assertTrue(response["atomic"])
        self.assertEqual(response["execution_mode"], "heavy")
        self.assertEqual(response["worker_limit"], 4)
        self.assertEqual(len(response["tasks"]), 3)
        self.assertEqual(response["user"]["free_tasks_used"], 3)

        conn = server.get_connection(self.db_path)
        try:
            rows = conn.execute(
                "SELECT batch_id, execution_mode, worker_limit FROM task_executions WHERE user_id = 2"
            ).fetchall()
        finally:
            conn.close()
        self.assertEqual(len(rows), 3)
        self.assertEqual({row["batch_id"] for row in rows}, {response["batch_id"]})
        self.assertEqual({row["execution_mode"] for row in rows}, {"heavy"})
        self.assertEqual({row["worker_limit"] for row in rows}, {4})

    def test_batch_quota_failure_creates_no_partial_tasks(self):
        status, response = self.request(
            "/api/v1/tasks/execute-batch",
            {
                "execution_mode": "balanced",
                "tier": "freemium",
                "tasks": [
                    {"title": "Task one"},
                    {"title": "Task two"},
                    {"title": "Task three"},
                    {"title": "Task four"},
                ],
            },
            self.token,
        )
        self.assertEqual(status, 402)
        self.assertEqual(response["available_tasks"], 3)

        conn = server.get_connection(self.db_path)
        try:
            used = conn.execute("SELECT free_tasks_used FROM users WHERE id = 2").fetchone()[0]
            count = conn.execute("SELECT COUNT(*) FROM task_executions WHERE user_id = 2").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(used, 0)
        self.assertEqual(count, 0)

    def test_batch_worker_limits_cover_light_balanced_and_heavy(self):
        for mode, expected_limit in (("light", 1), ("balanced", 2), ("heavy", 4)):
            with self.subTest(mode=mode):
                status, response = self.request(
                    "/api/v1/tasks/execute-batch",
                    {
                        "execution_mode": mode,
                        "tier": "freemium",
                        "tasks": [{"title": f"{mode.title()} mode task"}],
                    },
                    self.token,
                )
                self.assertEqual(status, 201)
                self.assertEqual(response["worker_limit"], expected_limit)

    def test_pro_batch_requires_and_deducts_credits_for_the_whole_batch(self):
        conn = server.get_connection(self.db_path)
        try:
            conn.execute(
                "UPDATE users SET plan = 'task_pass', task_pass_credits = 2 WHERE id = 2"
            )
            conn.commit()
        finally:
            conn.close()

        payload = {
            "execution_mode": "balanced",
            "tier": "pro",
            "tasks": [{"title": "Task one"}, {"title": "Task two"}, {"title": "Task three"}],
        }
        status, response = self.request("/api/v1/tasks/execute-batch", payload, self.token)
        self.assertEqual(status, 402)
        self.assertEqual(response["available_credits"], 2)

        conn = server.get_connection(self.db_path)
        try:
            credits = conn.execute("SELECT task_pass_credits FROM users WHERE id = 2").fetchone()[0]
            count = conn.execute("SELECT COUNT(*) FROM task_executions WHERE user_id = 2").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(credits, 2)
        self.assertEqual(count, 0)

        payload["tasks"] = payload["tasks"][:2]
        status, response = self.request("/api/v1/tasks/execute-batch", payload, self.token)
        self.assertEqual(status, 201)
        self.assertEqual(response["user"]["task_pass_credits"], 0)

    def test_batch_rejects_invalid_mode_and_requires_authentication(self):
        status, response = self.request(
            "/api/v1/tasks/execute-batch",
            {"execution_mode": "turbo", "tasks": [{"title": "Task"}]},
            self.token,
        )
        self.assertEqual(status, 400)
        self.assertIn("execution_mode", response["error"])

        status, response = self.request(
            "/api/v1/tasks/execute-batch",
            {"execution_mode": "light", "tasks": [{"title": "Task"}]},
        )
        self.assertEqual(status, 401)
        self.assertFalse(response["ok"])

    def test_static_app_serves_the_task_batch_controls(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port)
        conn.request("GET", "/")
        response = conn.getresponse()
        html = response.read().decode("utf-8")
        conn.close()
        self.assertEqual(response.status, 200)
        self.assertIn("customTaskBatchTitles", html)
        self.assertIn("customTaskExecutionMode", html)
        self.assertTrue(html.rstrip().endswith("</html>"))

    def test_legacy_task_database_migrates_with_default_mode(self):
        legacy_path = server.Path(self.temp_dir.name) / "legacy.db"
        conn = server.get_connection(legacy_path)
        try:
            conn.execute(
                """
                CREATE TABLE task_executions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    bounty_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    tier TEXT NOT NULL,
                    model TEXT NOT NULL,
                    reward_usd REAL NOT NULL DEFAULT 0,
                    summary TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()
        finally:
            conn.close()

        server.init_db(legacy_path)
        conn = server.get_connection(legacy_path)
        try:
            columns = {row["name"]: row for row in conn.execute("PRAGMA table_info(task_executions)")}
        finally:
            conn.close()
        self.assertIn("batch_id", columns)
        self.assertIn("execution_mode", columns)
        self.assertIn("worker_limit", columns)
        self.assertEqual(columns["execution_mode"]["dflt_value"], "'light'")
        self.assertEqual(columns["worker_limit"]["dflt_value"], "1")


if __name__ == "__main__":
    unittest.main()
