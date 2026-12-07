"""백엔드 API 시험 (목업 모드). 실행: python -m unittest discover -s tests -p "test_backend_api.py"  (저장소 최상위에서)

backend/mock/docs 의 시연 PDF 4건을 실제로 올려 처리 흐름 전체(입력 → 검산 → 용어 → 결과 JSON)와
오류 코드(형식·빈 파일·여러 페이지·손상)를 확인한다. 모델은 쓰지 않는다 (TP_MODE=mock).
"""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.update({"TP_MODE": "mock", "TP_TODAY": "2026-12-07", "TP_MOCK_STAGE_SEC": "0",
                   "TP_DATA_DIR": tempfile.mkdtemp(prefix="tp_runs_"), "TP_ARCHIVE_DIR": tempfile.mkdtemp(prefix="tp_archive_")})
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend" / "src")]

from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402

DOCS = ROOT / "backend" / "mock" / "docs" / "2026"


class BackendApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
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
        r = self.c.post("/analyze", files={"file": (name, data, "application/pdf")})
        if r.status_code != 200:
            return r, None
        jid = r.json()["id"]
        for _ in range(200):
            s = self.c.get(f"/status/{jid}").json()
            if s["done"] or s["error"]:
                break
            time.sleep(0.05)
        return s, jid

    def test_health(self):
        h = self.c.get("/health").json()
        self.assertTrue(h["ready"])
        self.assertEqual(h["mode"], "mock")

    def test_normal_invoice(self):          # TC-01 정상 송장
        s, jid = self.run_doc("INV-26-1204_AtlasCycles.pdf")
        self.assertTrue(s["done"], s)
        res = self.c.get(f"/result/{jid}").json()
        self.assertEqual(res["meta"]["doc_type"], "invoice")
        self.assertEqual(res["issues"], [])
        self.assertEqual((res["key_date"]["value"], res["key_date"]["d_day"]), ("2027-01-03", 27))
        self.assertTrue(res["explanation"]["text"])
        self.assertTrue(res["checklist"])
        self.assertEqual(self.c.get(res["meta"]["page_image"]).headers["content-type"], "image/png")

    def test_total_error(self):            # TC-02 총액 오류 + 기한 없음
        s, jid = self.run_doc("INV-26-1204_rev.pdf")
        res = self.c.get(f"/result/{jid}").json()
        tot = next(i for i in res["issues"] if i["rule"] == "R-10")
        self.assertEqual(tot["severity"], "error")
        self.assertEqual(tot["values"], {"computed": "15691.93", "document": "15961.93"})
        self.assertIn("V-01", [i["rule"] for i in res["issues"]])
        self.assertTrue(res["key_date"]["estimated"])

    def test_condition_conflict(self):     # Net 15 ↔ 결제 기한
        s, jid = self.run_doc("INV-26-1204_net15.pdf")
        res = self.c.get(f"/result/{jid}").json()
        self.assertEqual([i["rule"] for i in res["issues"]], ["R-13"])

    def test_purchase_order(self):
        s, jid = self.run_doc("PO-GBR-26-0457.pdf")
        res = self.c.get(f"/result/{jid}").json()
        self.assertEqual(res["meta"]["doc_type"], "purchase_order")
        self.assertEqual(res["key_date"]["kind"], "latest_shipment_date")
        review = [f for f in res["fields"] if f["source"] == "needs_review"]
        self.assertEqual([f["path"] for f in review], ["items[2].description"])

    def test_upload_errors(self):
        r = self.c.post("/analyze", files={"file": ("memo.txt", b"hello", "text/plain")})
        self.assertEqual((r.status_code, r.json()["code"]), (400, "ERR_UNSUPPORTED_FILE"))
        r = self.c.post("/analyze", files={"file": ("empty.pdf", b"", "application/pdf")})
        self.assertEqual(r.json()["code"], "ERR_EMPTY")

    def test_broken_and_multipage(self):    # TC 판독 불가 계열
        s, _ = self.run_doc("broken.pdf", b"not a pdf")
        self.assertEqual(s["error"]["code"], "ERR_FILE_BROKEN")
        import pymupdf
        d = pymupdf.open(); d.new_page(); d.new_page()
        s, _ = self.run_doc("two.pdf", d.tobytes())
        self.assertEqual((s["error"]["code"], s["error"]["pages"]), ("ERR_MULTI_PAGE", 2))

    def test_result_not_ready_and_delete(self):
        r = self.c.post("/analyze", files={"file": ("x.pdf", (DOCS / "PO-GBR-26-0457.pdf").read_bytes(), "application/pdf")})
        jid = r.json()["id"]
        self.c.post(f"/cancel/{jid}")
        self.assertTrue(self.c.delete(f"/jobs/{jid}").json()["deleted"])
        self.assertEqual(self.c.get(f"/status/{jid}").status_code, 404)


if __name__ == "__main__":
    unittest.main()
