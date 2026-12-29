import os
import re
import sys
import tempfile
import unittest

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

import app as flask_app
from services import diagram_service, history_service, youtube_service


class TestPodcastCondenserQA(unittest.TestCase):
    def setUp(self):
        # Isolate SQLite history DB per test run so QA never pollutes user history
        self._tmp_dir = tempfile.TemporaryDirectory()
        history_service.DB_DIR = self._tmp_dir.name
        history_service.DB_PATH = os.path.join(self._tmp_dir.name, "test_history.db")
        history_service.init_db()
        self.client = flask_app.app.test_client()

    def tearDown(self):
        self._tmp_dir.cleanup()

    def test_youtube_url_extraction_all_formats(self):
        vid = "aircAruvnKk"
        valid_cases = [
            vid,
            f"https://www.youtube.com/watch?v={vid}",
            f"https://www.youtube.com/watch?v={vid}&t=125s&list=PLZHQObOWTQDNU6R1_67000Dx_ZCJB-3pi",
            f"https://m.youtube.com/watch?v={vid}",
            f"https://youtu.be/{vid}?si=abc123",
            f"https://www.youtube.com/shorts/{vid}",
            f"https://www.youtube.com/live/{vid}?feature=share",
            f"https://www.youtube.com/embed/{vid}",
            f"youtube.com/watch?v={vid}",
        ]
        for url in valid_cases:
            with self.subTest(url=url):
                self.assertEqual(youtube_service.extract_video_id(url), vid)

        for invalid in ["", "not-a-url", "https://example.com/watch?v=123", "https://youtube.com/watch?v=short"]:
            with self.subTest(invalid=invalid):
                self.assertIsNone(youtube_service.extract_video_id(invalid))

    def test_health_endpoint(self):
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["status"], "ok")
        self.assertIn("executive", data["modes"])
        self.assertIn("study", data["modes"])

    def test_invalid_youtube_url_returns_400(self):
        res = self.client.post("/api/condense", json={"source_type": "youtube", "url": "https://example.com/nope"})
        self.assertEqual(res.status_code, 400)
        self.assertIn("error", res.get_json())

    def test_sample_all_modes_and_lengths(self):
        for mode in ("executive", "study", "bullets", "deep", "social"):
            for length in ("short", "medium", "detailed"):
                with self.subTest(mode=mode, length=length):
                    res = self.client.post(
                        "/api/condense",
                        json={
                            "source_type": "sample",
                            "mode": mode,
                            "length": length,
                            "language": "English",
                            "llm_config": {"engine": "local"},
                        },
                    )
                    self.assertEqual(res.status_code, 200)
                    d = res.get_json()
                    self.assertTrue(d["summary"]["tldr"])
                    self.assertGreaterEqual(len(d["summary"]["key_takeaways"]), 3)
                    self.assertGreaterEqual(len(d["summary"]["chapters"]), 3)
                    self.assertGreater(d["stats"]["compression_ratio"], 0)
                    self.assertIn("mindmap", d["diagrams"])
                    self.assertIn("flowchart", d["diagrams"])
                    self.assertIn("erd", d["diagrams"])

    def test_paste_transcript_timestamped_and_validation(self):
        bad = self.client.post("/api/condense", json={"source_type": "paste", "raw_text": "Too short"})
        self.assertEqual(bad.status_code, 400)

        pasted = """
        [00:00] Welcome to our Distributed Systems podcast where we dissect consensus algorithms and fault tolerance.
        [01:15] Raft splits consensus into leader election, log replication, and safety guarantees so engineers can reason about state machines.
        [02:40] Always test network partitions and clock skew early in staging because silent data divergence is the hardest outage to recover from.
        [04:10] Our key takeaway is to automate chaos testing and observe replication lag metrics continuously in production.
        """
        res = self.client.post(
            "/api/condense",
            json={
                "source_type": "paste",
                "title": "Distributed Systems Deep Dive",
                "raw_text": pasted,
                "mode": "study",
                "llm_config": {"engine": "local"},
            },
        )
        self.assertEqual(res.status_code, 200)
        d = res.get_json()
        self.assertEqual(d["metadata"]["title"], "Distributed Systems Deep Dive")
        self.assertEqual(len(d["transcript"]["segments"]), 4)
        self.assertEqual(d["transcript"]["segments"][1]["timestamp"], "01:15")

    def test_legacy_summarize_route_alias(self):
        res = self.client.post(
            "/summarize",
            json={"source_type": "sample", "llm_config": {"engine": "local"}},
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn("summary", res.get_json())

    def test_diagram_syntax_invariants(self):
        res = self.client.post(
            "/api/condense",
            json={"source_type": "sample", "llm_config": {"engine": "local"}},
        )
        d = res.get_json()
        diagrams = d["diagrams"]

        # Mind Map checks
        mm = diagrams["mindmap"]
        self.assertTrue(mm.startswith("mindmap\n"))
        self.assertIn("root((", mm)

        # Flowchart checks
        fc = diagrams["flowchart"]
        self.assertTrue(fc.startswith("flowchart TD\n"))
        self.assertIn("START([", fc)
        self.assertIn("SYNTH{", fc)
        self.assertIn("-->", fc)

        # ERD checks: entity blocks open and close cleanly
        erd = diagrams["erd"]
        self.assertTrue(erd.startswith("erDiagram\n"))
        entity_headers = re.findall(r"^\s+([A-Z0-9_]+)\s+\{$", erd, flags=re.MULTILINE)
        entity_closings = re.findall(r"^\s+\}$", erd, flags=re.MULTILINE)
        self.assertEqual(len(entity_headers), len(entity_closings))
        self.assertGreaterEqual(len(entity_headers), 4)
        for eh in entity_headers:
            self.assertRegex(eh, r"^[A-Z][A-Z0-9_]*$")

        # Verify standalone /api/diagrams endpoint
        diag_res = self.client.post(
            "/api/diagrams",
            json={"metadata": d["metadata"], "summary": d["summary"], "llm_config": {"engine": "local"}},
        )
        self.assertEqual(diag_res.status_code, 200)
        self.assertSetEqual(set(diag_res.get_json()["diagrams"].keys()), {"mindmap", "flowchart", "erd"})

    def test_grounded_chat_qa(self):
        res = self.client.post(
            "/api/condense",
            json={"source_type": "sample", "llm_config": {"engine": "local"}},
        )
        d = res.get_json()

        empty = self.client.post("/api/chat", json={"question": "", "segments": d["transcript"]["segments"]})
        self.assertEqual(empty.status_code, 400)

        ans = self.client.post(
            "/api/chat",
            json={
                "question": "Why is RAG still necessary for long podcasts?",
                "segments": d["transcript"]["segments"],
                "metadata": d["metadata"],
                "llm_config": {"engine": "local"},
            },
        )
        self.assertEqual(ans.status_code, 200)
        body = ans.get_json()
        self.assertTrue(body["answer"])
        self.assertGreaterEqual(len(body["citations"]), 1)
        self.assertIn("timestamp", body["citations"][0])

    def test_history_crud_lifecycle(self):
        # Initially empty
        self.assertEqual(len(self.client.get("/api/history").get_json()["items"]), 0)

        # Save one via /api/condense
        res = self.client.post(
            "/api/condense",
            json={"source_type": "sample", "llm_config": {"engine": "local"}},
        )
        hid = res.get_json()["history_id"]
        self.assertIsNotNone(hid)

        # List & Get
        items = self.client.get("/api/history").get_json()["items"]
        self.assertEqual(len(items), 1)
        detail = self.client.get(f"/api/history/{hid}")
        self.assertEqual(detail.status_code, 200)
        self.assertIn("diagrams", detail.get_json())

        # Delete & 404 verify
        del_res = self.client.delete(f"/api/history/{hid}")
        self.assertEqual(del_res.status_code, 200)
        self.assertEqual(self.client.get(f"/api/history/{hid}").status_code, 404)


if __name__ == "__main__":
    unittest.main(verbosity=2)
