import base64
import hashlib
import http.client
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

import server


class RealtimeCloudAutomationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.db_path = server.Path(cls.temp_dir.name) / "rt_test.db"
        server.init_db(cls.db_path)
        server.ChavpkHandler.db_path = cls.db_path
        conn = server.get_connection(cls.db_path)
        try:
            cls.founder_token = server.create_session(conn, 1)
            cls.member_token = server.create_session(conn, 2)
            conn.commit()
        finally:
            conn.close()
        cls.httpd = server.ChavpkHTTPServer(("127.0.0.1", 0), server.ChavpkHandler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.port = cls.httpd.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join()
        cls.temp_dir.cleanup()

    def request_json(self, path, body=None, method="GET", token=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port)
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        encoded = json.dumps(body) if body is not None else None
        conn.request(method, path, encoded, headers)
        resp = conn.getresponse()
        raw = resp.read()
        conn.close()
        return resp.status, json.loads(raw)

    def request_raw(self, path, method="GET", token=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port)
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        conn.request(method, path, headers=headers)
        resp = conn.getresponse()
        raw = resp.read()
        headers = dict(resp.getheaders())
        conn.close()
        return resp.status, headers, raw

    def test_realtime_publish_snapshot_and_sse_stream(self):
        status, snap = self.request_json("/api/v1/realtime/snapshot", method="GET")
        self.assertEqual(status, 200)
        self.assertTrue(snap["ok"])
        self.assertFalse(any(event["event_type"] == "record.seeded" for event in snap["events"]))

        status, pub1 = self.request_json(
            "/api/v1/realtime/publish",
            {"collection": "telemetry", "record_key": "edge-sensor-1", "data": {"temp": 42, "ok": True}},
            method="POST",
        )
        self.assertEqual(status, 201)
        self.assertEqual(pub1["record"]["version"], 1)
        seq1 = pub1["event"]["seq"]

        status, pub2 = self.request_json(
            "/api/v1/realtime/publish",
            {"collection": "telemetry", "record_key": "edge-sensor-1", "data": {"temp": 45, "ok": True}},
            method="POST",
        )
        self.assertEqual(status, 201)
        self.assertEqual(pub2["record"]["version"], 2)

        sse_status, sse_headers, sse_raw = self.request_raw(f"/api/v1/realtime/stream?once=1&since={seq1 - 1}")
        self.assertEqual(sse_status, 200)
        self.assertIn("text/event-stream", sse_headers.get("Content-Type", ""))
        self.assertEqual(sse_headers.get("X-Accel-Buffering"), "no")
        sse_text = sse_raw.decode("utf-8")
        self.assertIn("event: sync", sse_text)
        self.assertIn("edge-sensor-1", sse_text)

        status, deleted = self.request_json(
            "/api/v1/realtime/publish",
            {"collection": "telemetry", "record_key": "edge-sensor-1", "action": "delete"},
            method="POST",
        )
        self.assertEqual(status, 200)
        self.assertEqual(deleted["action"], "delete")

        status, bad = self.request_json(
            "/api/v1/realtime/publish",
            {"collection": "bad collection!", "record_key": "k", "data": {}},
            method="POST",
        )
        self.assertEqual(status, 400)
        self.assertFalse(bad["ok"])

    def test_fresh_database_has_no_sample_vault_realtime_or_workflow_records(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            fresh_db = server.Path(temp_dir) / "fresh.db"
            server.init_db(fresh_db)
            conn = server.get_connection(fresh_db)
            try:
                for table in ("cloud_vault", "realtime_records", "realtime_events", "automation_workflows"):
                    count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                    self.assertEqual(count, 0, table)
            finally:
                conn.close()

    def test_vault_upload_download_and_owner_isolation(self):
        content = b"private vault file contents"
        status, unauthorized = self.request_json(
            "/api/v1/vault/upload",
            {
                "file_name": "report.txt",
                "file_type": "text/plain",
                "content_base64": base64.b64encode(content).decode("ascii"),
            },
            method="POST",
        )
        self.assertEqual(status, 401)
        self.assertFalse(unauthorized["ok"])

        status, uploaded = self.request_json(
            "/api/v1/vault/upload",
            {
                "file_name": "../private/report.txt",
                "file_type": "text/plain",
                "content_base64": base64.b64encode(content).decode("ascii"),
            },
            method="POST",
            token=self.member_token,
        )
        self.assertEqual(status, 201)
        file_record = uploaded["file"]
        self.assertEqual(file_record["file_name"], "report.txt")
        self.assertEqual(file_record["content_bytes"], len(content))
        self.assertEqual(file_record["content_sha256"], hashlib.sha256(content).hexdigest())
        self.assertEqual(file_record["encryption"], "Not encrypted at application layer")

        status, own_files = self.request_json(
            "/api/v1/vault/list", token=self.member_token
        )
        self.assertEqual(status, 200)
        self.assertEqual([item["id"] for item in own_files["files"]], [file_record["id"]])
        status, other_files = self.request_json(
            "/api/v1/vault/list", token=self.founder_token
        )
        self.assertEqual(status, 200)
        self.assertEqual(other_files["files"], [])

        download_path = f"/api/v1/vault/{file_record['id']}/download"
        status, _, downloaded = self.request_raw(download_path, token=self.member_token)
        self.assertEqual(status, 200)
        self.assertEqual(downloaded, content)
        status, _, _ = self.request_raw(download_path, token=self.founder_token)
        self.assertEqual(status, 404)

        status, _ = self.request_json(
            f"/api/v1/vault/{file_record['id']}", method="DELETE", token=self.founder_token
        )
        self.assertEqual(status, 404)
        status, deleted = self.request_json(
            f"/api/v1/vault/{file_record['id']}", method="DELETE", token=self.member_token
        )
        self.assertEqual(status, 200)
        self.assertTrue(deleted["ok"])

    def test_vault_rejects_malformed_empty_and_oversized_content(self):
        for encoded in ("not-base64!", ""):
            status, response = self.request_json(
                "/api/v1/vault/upload",
                {"file_name": "file.bin", "content_base64": encoded},
                method="POST",
                token=self.member_token,
            )
            self.assertEqual(status, 400)
            self.assertFalse(response["ok"])

        oversized = b"x" * (server.MAX_VAULT_FILE_BYTES + 1)
        status, response = self.request_json(
            "/api/v1/vault/upload",
            {
                "file_name": "large.bin",
                "content_base64": base64.b64encode(oversized).decode("ascii"),
            },
            method="POST",
            token=self.member_token,
        )
        self.assertEqual(status, 413)
        self.assertFalse(response["ok"])

    def test_database_stats_require_founder_role(self):
        status, _ = self.request_json("/api/v1/db/stats")
        self.assertEqual(status, 401)
        status, _ = self.request_json("/api/v1/db/stats", token=self.member_token)
        self.assertEqual(status, 403)
        status, stats = self.request_json("/api/v1/db/stats", token=self.founder_token)
        self.assertEqual(status, 200)
        self.assertTrue(stats["ok"])

    def test_cloud_server_status_and_sync(self):
        status, cloud = self.request_json("/api/v1/cloud/status", method="GET")
        self.assertEqual(status, 200)
        self.assertTrue(cloud["ok"])
        self.assertTrue(cloud["cloud_ready"])
        self.assertIn("WAL", cloud["db_engine"].upper())
        self.assertTrue(cloud["automation"]["n8n_compatible"])
        self.assertFalse(cloud["cloud_resources_provisioned"])
        self.assertFalse(cloud["autoscaling_supported"])
        self.assertFalse(cloud["edge_cache_purge_supported"])
        self.assertGreaterEqual(len(cloud["cloud_adapters"]), 5)

        status, synced = self.request_json(
            "/api/v1/cloud/sync",
            {"region": "Mumbai (ap-south-1)", "auto_scale": True, "purge_cache": True},
            method="POST",
        )
        self.assertEqual(status, 200)
        self.assertTrue(synced["purge_cache"])
        self.assertEqual(synced["synced_region"], "Mumbai (ap-south-1)")
        self.assertFalse(synced["resources_provisioned"])
        self.assertFalse(synced["autoscaling_performed"])
        self.assertFalse(synced["cache_purge_performed"])
        synced_node = next(node for node in synced["nodes"] if node["node_id"] == "mumbai-ap-south-1")
        self.assertEqual(synced_node["status"], "configured")
        self.assertTrue(synced_node["cache_purge_requested"])

    def test_generated_n8n_workflows_use_supported_triggers_and_app_callback(self):
        uid = "wf-generated-test"
        with patch.dict("os.environ", {"CHAVPK_PUBLIC_URL": "https://app.example.test"}):
            webhook = server.build_n8n_workflow_json("Webhook", uid)
            schedule = server.build_n8n_workflow_json("Schedule", uid, trigger_type="schedule")

        webhook_node, set_node, request_node = webhook["nodes"]
        self.assertEqual(webhook_node["type"], "n8n-nodes-base.webhook")
        self.assertEqual(webhook_node["typeVersion"], 2.3)
        self.assertEqual(set_node["typeVersion"], 3.5)
        self.assertTrue(set_node["parameters"]["includeOtherFields"])
        self.assertEqual(request_node["typeVersion"], 4.5)
        self.assertEqual(request_node["parameters"]["url"], f"https://app.example.test/api/v1/automation/webhook/{uid}")

        schedule_node = schedule["nodes"][0]
        self.assertEqual(schedule_node["type"], "n8n-nodes-base.scheduleTrigger")
        self.assertEqual(schedule_node["parameters"]["rule"]["interval"][0]["hoursInterval"], 1)

        status, invalid = self.request_json(
            "/api/v1/automation/workflows",
            {"name": "Unsupported Trigger", "trigger_type": "realtime_db"},
            method="POST",
        )
        self.assertEqual(status, 400)
        self.assertFalse(invalid["ok"])

    def test_n8n_automation_workflows_webhooks_and_live_dispatch(self):
        status, catalog_res = self.request_json("/api/v1/automation/workflows", method="GET")
        self.assertEqual(status, 200)
        self.assertTrue(catalog_res["n8n_compatible"])
        tools = {t["id"]: t for t in catalog_res["catalog"]}
        self.assertEqual(tools["n8n"]["url"], "https://n8n.io/")
        self.assertIn("activepieces", tools)
        self.assertIn("zapier", tools)
        self.assertIn("make", tools)

        # Test SSRF protection on metadata IP
        status, bad_wh = self.request_json(
            "/api/v1/automation/workflows",
            {"name": "Bad Hook", "platform": "n8n", "webhook_url": "http://169.254.169.254/latest/meta-data"},
            method="POST",
        )
        self.assertEqual(status, 400)
        self.assertFalse(bad_wh["ok"])

        # Start local receiver to test real outbound HTTP dispatch
        received = []

        class ReceiverHandler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def do_POST(self):
                ln = int(self.headers.get("Content-Length", "0") or "0")
                received.append(json.loads(self.rfile.read(ln)))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"accepted":true}')

        rx_server = ThreadingHTTPServer(("127.0.0.1", 0), ReceiverHandler)
        rx_thread = threading.Thread(target=rx_server.serve_forever, daemon=True)
        rx_thread.start()
        rx_port = rx_server.server_address[1]
        try:
            status, created = self.request_json(
                "/api/v1/automation/workflows",
                {
                    "name": "Live n8n Dispatch Test",
                    "platform": "n8n",
                    "pricing_tier": "free_oss",
                    "trigger_type": "webhook",
                    "webhook_url": f"http://127.0.0.1:{rx_port}/hook",
                },
                method="POST",
            )
            self.assertEqual(status, 201)
            uid = created["workflow"]["workflow_uid"]
            self.assertIn("nodes", created["workflow"]["definition"])
            callback_node = created["workflow"]["definition"]["nodes"][-1]
            self.assertEqual(
                callback_node["parameters"]["url"],
                f"http://127.0.0.1:8000/api/v1/automation/webhook/{uid}",
            )
            self.assertNotEqual(callback_node["parameters"]["url"], f"http://127.0.0.1:{rx_port}/hook")

            status, triggered = self.request_json(
                "/api/v1/automation/trigger",
                {"workflow_uid": uid, "dispatch_live": True, "payload": {"lead": "Acme"}},
                method="POST",
            )
            self.assertEqual(status, 200)
            self.assertTrue(triggered["ok"])
            self.assertTrue(triggered["run"]["response"]["dispatched"])
            self.assertEqual(len(received), 1)
            self.assertEqual(received[0]["payload"]["lead"], "Acme")

            status, inbound = self.request_json(
                f"/api/v1/automation/webhook/{uid}",
                {"external_source": "n8n.io", "status": "ok"},
                method="POST",
            )
            self.assertEqual(status, 200)
            self.assertEqual(inbound["run"]["trigger_source"], "inbound-webhook")

            status, deleted = self.request_json(f"/api/v1/automation/workflows/{uid}", method="DELETE")
            self.assertEqual(status, 200)
            self.assertTrue(deleted["ok"])
        finally:
            rx_server.shutdown()
            rx_server.server_close()
            rx_thread.join()

    def test_payment_tiers_and_static_security_hardening(self):
        for plan, expected_usd in [("task_pass", 9.0), ("pro", 49.0), ("ent_1000", 1000.0), ("ent_2500", 2500.0), ("ent_5000", 5000.0)]:
            status, res = self.request_json(
                "/api/v1/payments/submit",
                {"plan": plan, "method": "upi_qr", "utr_or_hash": f"UTR-{plan}-{server.uuid.uuid4().hex[:8]}"},
                method="POST",
            )
            self.assertEqual(status, 201)
            self.assertEqual(res["receipt"]["amount_usd"], expected_usd)

        for blocked_path in ["/.git/HEAD", "/.vscode/settings.json", "/chavpk_auth.db"]:
            st, _, _ = self.request_raw(blocked_path)
            self.assertEqual(st, 404, f"Expected 404 for {blocked_path}")

    def test_frontend_branding_esports_n8n_and_problem_solver(self):
        st, _, raw = self.request_raw("/")
        self.assertEqual(st, 200)
        html = raw.decode("utf-8")
        self.assertNotIn("antigravity", html.lower())
        self.assertNotIn("anti-gravity", html.lower())
        self.assertIn("ChitraFlow", html)
        self.assertIn('<script src="problem_solver.js"></script>', html)
        self.assertIn("https://n8n.io/", html)
        self.assertIn("https://chavpk-esports-app.pages.dev/", html)
        self.assertIn("https://the-iah-esports-app.pages.dev/", html)
        self.assertIn("CHAVPK Esports", html)
        self.assertIn("The IAH Esports", html)
        self.assertIn("/api/v1/realtime/stream", html)


if __name__ == "__main__":
    unittest.main()
