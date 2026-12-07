"""문서 보관함 시험 (목업 모드). 실행: python -m unittest discover -s tests -p "test_archive.py"  (저장소 최상위에서)

시연 PDF를 실제로 올려 분석이 끝나면 보관함(SQLite)에 저장되는지, 시연 문서가 아니면 저장하지 않는지,
체크·삭제·비우기 API와 '보관함이 실패해도 분석은 성공'을 확인한다. 저장 위치는 임시 폴더다(backend/_archive 를 쓰지 않음).
"""
import os
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
# config 는 프로세스에서 처음 import 할 때 한 번 읽으므로, 다른 시험 파일과 같은 값을 먼저 넣는다
os.environ.update({"TP_MODE": "mock", "TP_TODAY": "2026-12-07", "TP_MOCK_STAGE_SEC": "0"})
os.environ.setdefault("TP_DATA_DIR", tempfile.mkdtemp(prefix="tp_runs_"))
os.environ.setdefault("TP_ARCHIVE_DIR", tempfile.mkdtemp(prefix="tp_archive_"))
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend" / "src")]

from fastapi.testclient import TestClient  # noqa: E402

import archive  # noqa: E402
from app import app  # noqa: E402

DOCS = ROOT / "backend" / "mock" / "docs" / "2026"
INV = "INV-26-1204_AtlasCycles.pdf"


class Archive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        archive.use_dir(tempfile.mkdtemp(prefix="tp_archive_"))
        cls.ctx = TestClient(app)
        cls.c = cls.ctx.__enter__()
        for _ in range(100):
            if cls.c.get("/health").json()["ready"]:
                break
            time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.ctx.__exit__(None, None, None)

    def run_doc(self, name, data=None):
        data = data if data is not None else (DOCS / name).read_bytes()
        jid = self.c.post("/analyze", files={"file": (name, data, "application/pdf")}).json()["id"]
        for _ in range(200):
            s = self.c.get(f"/status/{jid}").json()
            if s["done"] or s["error"]:
                break
            time.sleep(0.05)
        return s, jid

    def saved(self, jid):
        """분석 직후에는 저장 전일 수 있어 최대 5초 기다린다."""
        for _ in range(50):
            r = self.c.get(f"/documents/by-job/{jid}")
            if r.status_code == 200:
                return r.json()["id"]
            time.sleep(0.1)
        return None

    def events(self, doc_id):
        with sqlite3.connect(archive.base() / "archive.db") as c:
            return c.execute("SELECT e.action FROM checklist_events e JOIN checklist_items i ON i.id = e.item_id "
                             "WHERE i.document_id = ? ORDER BY e.id", (doc_id,)).fetchall()

    def test_demo_saved_and_opened(self):              # 1, 3, 6
        s, jid = self.run_doc(INV)
        self.assertTrue(s["done"], s)
        doc_id = self.saved(jid)
        self.assertIsNotNone(doc_id)
        d = self.c.get(f"/documents/{doc_id}").json()
        self.assertEqual(d["result"]["meta"]["job_id"], jid)
        self.assertEqual(d["checks"], {})
        r = self.c.get(f"/documents/{doc_id}/page")
        self.assertEqual((r.status_code, r.headers["content-type"]), (200, "image/png"))
        r = self.c.get(f"/documents/{doc_id}/original")
        self.assertEqual((r.status_code, r.content), (200, (DOCS / INV).read_bytes()))

    def test_not_demo_not_saved(self):                 # 2 시연 문서가 아니면 저장 안 함
        s, jid = self.run_doc(INV, (DOCS / INV).read_bytes() + b"\n")
        self.assertTrue(s["done"], s)
        self.assertIsNone(self.saved_quick(jid))

    def saved_quick(self, jid):
        time.sleep(0.5)
        r = self.c.get(f"/documents/by-job/{jid}")
        return r.json()["id"] if r.status_code == 200 else None

    def test_check_uncheck(self):                      # 4, 5
        _, jid = self.run_doc(INV)
        doc_id = self.saved(jid)
        r = self.c.patch(f"/documents/{doc_id}/checklist/0", json={"done": True}).json()
        self.assertEqual((r["seq"], r["done"]), (0, True))
        self.assertTrue(self.c.get(f"/documents/{doc_id}").json()["checks"]["0"]["done"])
        self.c.patch(f"/documents/{doc_id}/checklist/0", json={"done": False})
        self.assertFalse(self.c.get(f"/documents/{doc_id}").json()["checks"]["0"]["done"])
        self.assertEqual([e[0] for e in self.events(doc_id)], ["check", "uncheck"])
        self.assertEqual(self.c.patch(f"/documents/{doc_id}/checklist/999", json={"done": True}).status_code, 404)

    def test_copy_survives_job_delete(self):           # 7 작업을 지워도 보관함 사본은 남음
        _, jid = self.run_doc(INV)
        doc_id = self.saved(jid)
        self.assertTrue(self.c.delete(f"/jobs/{jid}").json()["deleted"])
        self.assertEqual(self.c.get(f"/documents/{doc_id}").status_code, 200)
        self.assertEqual(self.c.get(f"/documents/{doc_id}/original").status_code, 200)

    def test_delete_and_clear(self):                   # 8
        self.c.delete("/documents")
        _, jid = self.run_doc(INV)
        doc_id = self.saved(jid)
        self.assertEqual(self.c.delete(f"/documents/{doc_id}").json(), {"deleted": True})
        self.assertNotIn(doc_id, [d["id"] for d in self.c.get("/documents").json()])
        self.assertEqual(self.c.get(f"/documents/{doc_id}").status_code, 404)
        for name in ("INV-26-1204_net15.pdf", "INV-26-1204_rev.pdf"):
            _, j = self.run_doc(name)
            self.assertIsNotNone(self.saved(j))
        self.assertEqual(self.c.delete("/documents").json(), {"deleted": 2})
        self.assertEqual(self.c.get("/documents").json(), [])

    def test_po_origin(self):                          # 9 할 일 출처
        _, jid = self.run_doc("PO-GBR-26-0457.pdf")
        doc_id = self.saved(jid)
        with sqlite3.connect(archive.base() / "archive.db") as c:
            rows = c.execute("SELECT origin, evidence FROM checklist_items WHERE document_id = ?", (doc_id,)).fetchall()
        self.assertTrue(rows)
        self.assertTrue({o for o, _ in rows} <= {"rule", "llm", "system"})
        for o, ev in rows:
            if o == "llm":
                self.assertTrue(ev)

    def test_hook_failure_keeps_analysis(self):        # 10 보관함이 실패해도 분석은 성공
        with mock.patch("archive.save_job", side_effect=RuntimeError("보관함 고장")):
            s, jid = self.run_doc(INV)
        self.assertTrue(s["done"])
        self.assertIsNone(s["error"])
        self.assertEqual(self.c.get(f"/result/{jid}").status_code, 200)


if __name__ == "__main__":
    unittest.main()
