import unittest
import tempfile
import json
import urllib.request
import urllib.parse
import sys
import io
import zipfile
import urllib.error
from pathlib import Path
from unittest.mock import patch
import threading
import socketserver

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config
import db
import server


class TestJournalServer(unittest.TestCase):
    def setUp(self):
        self._orig_data_dir = config.DATA_DIR
        self.tmp = tempfile.TemporaryDirectory()
        config.DATA_DIR = Path(self.tmp.name)
        db.init_db("personal")
        db.init_db("demo")
        
        self.httpd = server.ThreadingHTTPServer((config.HOST, 0), server.JournalRequestHandler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever)
        self.thread.daemon = True
        self.thread.start()
    
    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)
        self.tmp.cleanup()
        config.DATA_DIR = self._orig_data_dir
    
    def _get(self, path):
        url = f"http://{config.HOST}:{self.port}{path}"
        try:
            resp = urllib.request.urlopen(url)
            return resp.status, resp.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()
    
    def _post(self, path, data):
        url = f"http://{config.HOST}:{self.port}{path}"
        body = json.dumps(data).encode()
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        try:
            resp = urllib.request.urlopen(req)
            return resp.status, json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def _patch(self, path, data):
        url = f"http://{config.HOST}:{self.port}{path}"
        body = json.dumps(data).encode()
        req = urllib.request.Request(url, data=body, method="PATCH", headers={"Content-Type": "application/json"})
        try:
            resp = urllib.request.urlopen(req)
            return resp.status, json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())
    
    def test_static_and_traversal(self):
        status, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("<!DOCTYPE html>", body)
        self.assertIn("ODS Journal", body)
        
        status, body = self._get("/style.css")
        self.assertEqual(status, 200)
        self.assertIn("--bg-deep:", body)
        
        status, _ = self._get("/../config.py")
        self.assertIn(status, [403, 404])
    
    def test_health(self):
        with patch("ods_client.check_health", return_value={"ok": True, "models": ["test"], "error": None}):
            status, body = self._get("/api/health")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["status"], "ok")
            self.assertTrue(data["ods"]["ok"])
    
    def test_entries_save_load_search(self):
        entry = {"date": "2026-12-10", "text": "Testing database search and echoes", "mood": "calm", "energy": 7, "tags": ["work"]}
        status, resp = self._post("/api/entries", entry)
        self.assertEqual(status, 200)
        self.assertTrue(resp["ok"])
        
        status, body = self._get("/api/entries/2026-12-10")
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["entry"]["date"], "2026-12-10")
        self.assertIn("Testing database", body)
        
        status, body = self._get("/api/entries?q=database")
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertGreaterEqual(len(data["entries"]), 1)
    
    def test_sparks(self):
        status, resp = self._post("/api/sparks", {"text": "Quick thought"})
        self.assertEqual(status, 200)
        self.assertTrue(resp["ok"])
        
        status, body = self._get("/api/sparks")
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(len(data["sparks"]), 1)
    
    def test_memory_echo(self):
        entry = {"date": "2026-12-10", "text": "Testing database search and echoes", "mood": "calm", "energy": 7, "tags": ["work"]}
        self._post("/api/entries", entry)
        
        status, resp = self._post("/api/echo", {"draft_text": "database search", "exclude_date": "2026-12-17"})
        self.assertEqual(status, 200)
        self.assertIn("echoes", resp)
        self.assertEqual(resp["echoes"]["date"], "2026-12-10")

    def test_close_today_and_mind_model(self):
        entry = {"date": "2026-12-10", "text": "Focused work day", "mood": "calm", "energy": 8, "tags": ["work"]}
        self._post("/api/entries", entry)
        
        mock_response = '{"headline": "Focused day", "proposals": [{"category": "goal", "content": "Ship app", "evidence_quote": "Testing"}], "drift_alerts": []}'
        with patch("ods_client.chat_completion", return_value=mock_response):
            status, resp = self._post("/api/close-today", {"date": "2026-12-10"})
            self.assertEqual(status, 200)
            self.assertTrue(resp["ok"])
            self.assertEqual(resp["result"]["headline"], "Focused day")
        
        status, resp = self._get("/api/mind-model")
        self.assertEqual(status, 200)
        data = json.loads(resp)
        self.assertIn("facts", data)
        
        if len(data["facts"]) > 0:
            fact_id = data["facts"][0]["id"]
            status, resp = self._patch("/api/mind-model", {"id": fact_id, "action": "approve"})
            self.assertEqual(status, 200)
            self.assertTrue(resp["ok"])
        
        db.add_mind_fact("habit", "Sleep early", source_date="2026-12-10")
        status, resp = self._get("/api/mind-model")
        self.assertEqual(status, 200)
        data = json.loads(resp)
        fact_id = data["facts"][-1]["id"]
        status, resp = self._patch("/api/mind-model", {"id": fact_id, "action": "dismiss"})
        self.assertEqual(status, 200)
        self.assertTrue(resp["ok"])

    def test_mirror_ask_and_lens(self):
        entry = {"date": "2026-12-10", "text": "I felt focused today", "mood": "calm", "energy": 8, "tags": ["work"]}
        self._post("/api/entries", entry)
        
        with patch("ods_client.chat_completion", return_value="You felt focused [2026-12-10]."):
            status, resp = self._post("/api/mirror/ask", {"question": "How did I feel?"})
            self.assertEqual(status, 200)
            self.assertTrue(resp["ok"])
            self.assertIn("answer", resp["result"])
        
        with patch("ods_client.chat_completion", return_value="You felt focused [2026-12-10]."):
            status, resp = self._post("/api/mirror/lens/emotional_patterns", {})
            self.assertEqual(status, 200)
            self.assertTrue(resp["ok"])
            self.assertIn("answer", resp["result"])

    def test_vault_stats(self):
        entry = {"date": "2026-12-10", "text": "Testing stats", "mood": "calm", "energy": 7, "tags": ["test"]}
        self._post("/api/entries", entry)
        
        status, resp = self._get("/api/vault/stats")
        self.assertEqual(status, 200)
        data = json.loads(resp)
        self.assertIsInstance(data["stats"], dict)
        self.assertIsInstance(data["heatmap"], list)

    def test_vault_backup_and_export_jsonl(self):
        entry = {"date": "2026-12-10", "text": "Backup test", "mood": "calm", "energy": 6, "tags": ["backup"]}
        self._post("/api/entries", entry)
        
        url = f"http://{config.HOST}:{self.port}/api/vault/backup"
        resp = urllib.request.urlopen(url)
        self.assertEqual(resp.headers["Content-Type"], "application/zip")
        zip_content = resp.read()
        with zipfile.ZipFile(io.BytesIO(zip_content)) as zf:
            self.assertIn("entries/2026-12-10.md", zf.namelist())
        
        url = f"http://{config.HOST}:{self.port}/api/vault/export-jsonl"
        resp = urllib.request.urlopen(url)
        lines = resp.read().decode().strip().split("\n")
        for line in lines:
            if line.strip():
                json.loads(line)

    def test_clear_demo_preserves_personal(self):
        personal_entry = {"date": "2026-12-10", "text": "Personal entry", "mood": "calm", "energy": 7, "tags": ["personal"]}
        self._post("/api/entries", personal_entry)
        
        demo_entry = {"date": "2026-12-10", "text": "Demo entry", "mood": "happy", "energy": 9, "tags": ["demo"]}
        self._post("/api/entries?vault=demo", demo_entry)
        
        status, resp = self._post("/api/vault/clear-demo", {})
        self.assertEqual(status, 200)
        self.assertTrue(resp["ok"])
        self.assertEqual(resp["vault"], "demo")
        
        status, _ = self._get("/api/entries/2026-12-10")
        self.assertEqual(status, 200)
        
        status, _ = self._get("/api/entries/2026-12-10?vault=demo")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
