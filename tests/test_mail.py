"""할 일 → 담당 부서 메일 시험 (12-11, 목업 모드 · 실제 메일 안 보냄).
실행: python -m unittest discover -s tests -p "test_mail.py"  (저장소 최상위에서)

- 송금 할 일 표시(kind='remit'): 정상 송장만. 금액 오류 송장·이미 결제된 송장·발주서는 없음
- 초안: 금액·계좌·기한이 추출 값 그대로인가, 조건 모순은 경고로 나오는가
- MCP 왕복(outbox): 초안 → 사람이 고친 본문으로 전송 → 두 번 전송 막기 → 보낸 목록
- gmail 모드 안전장치: 허용 목록 밖 주소 거부(네트워크 전에). 12-11부터 시연 문서가 아니어도 초안을 만든다
"""
import asyncio
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.update({"TP_MODE": "mock", "TP_TODAY": "2026-12-07", "TP_MOCK_STAGE_SEC": "0", "TP_MAIL_TRANSPORT": "outbox",
                   "TP_DATA_DIR": tempfile.mkdtemp(prefix="tp_runs_"), "TP_ARCHIVE_DIR": tempfile.mkdtemp(prefix="tp_archive_")})
for k in ("TP_MAIL_USER", "TP_MAIL_APP_PASSWORD", "TP_MAIL_ALLOW", "TP_MAIL_DB"):
    os.environ.pop(k, None)
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend" / "src")]

from fastapi.testclient import TestClient  # noqa: E402

import generation  # noqa: E402
import mail  # noqa: E402
from app import app  # noqa: E402

DOCS = ROOT / "backend" / "mock" / "docs" / "2026"


class RemitMark(unittest.TestCase):
    INV = {"doc_type": "invoice", "totals": {"total": "100.00"}, "payment_terms": "Net 30"}
    ITEMS = [{"dept": "finance", "text": "100.00 USD를 결제 기한까지 송금하기", "source_fields": ["totals.total", "due_date"]},
             {"dept": "logistics", "text": "입고 일정 잡기", "source_fields": ["parties.ship_to"]}]

    def kinds(self, doc, issues=()):
        return [x.get("kind") for x in generation.mark_remit(doc, list(issues), self.ITEMS)]

    def test_normal_invoice(self):
        self.assertEqual(self.kinds(self.INV), ["remit", None])

    def test_amount_issue_no_button(self):
        self.assertEqual(self.kinds(self.INV, [{"rule": "R-10"}]), [None, None])

    def test_paid_invoice_no_button(self):
        self.assertEqual(self.kinds({**self.INV, "payment_terms": "Paid by credit card"}), [None, None])

    def test_purchase_order_no_button(self):
        self.assertEqual(self.kinds({**self.INV, "doc_type": "purchase_order"}), [None, None])

    def test_do_not_remit_text(self):
        items = [{"dept": "finance", "text": "이미 결제된 송장이라 송금하지 않기", "source_fields": ["totals.total"]}]
        self.assertNotIn("kind", generation.mark_remit(self.INV, [], items)[0])

    def test_input_not_mutated(self):
        generation.mark_remit(self.INV, [], self.ITEMS)
        self.assertNotIn("kind", self.ITEMS[0])


class MailApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = TestClient(app)
        cls.c = cls.ctx.__enter__()
        for _ in range(100):
            if cls.c.get("/health").json()["ready"]:
                break
            time.sleep(0.1)
        cls.jobs = {}
        for name in ("INV-26-1204_AtlasCycles.pdf", "INV-26-1204_net15.pdf", "INV-26-1204_rev.pdf", "PO-GBR-26-0457.pdf"):
            jid = cls.c.post("/analyze", files={"file": (name, (DOCS / name).read_bytes(), "application/pdf")}).json()["id"]
            for _ in range(300):
                if cls.c.get(f"/status/{jid}").json()["done"]:
                    break
                time.sleep(0.05)
            cls.jobs[name] = (jid, cls.c.get(f"/result/{jid}").json())

    @classmethod
    def tearDownClass(cls):
        cls.ctx.__exit__(None, None, None)

    def remit(self, name):
        return [i for i, x in enumerate(self.jobs[name][1]["checklist"]) if x.get("kind") == "remit"]

    def test_remit_only_on_normal_invoices(self):
        self.assertEqual(len(self.remit("INV-26-1204_AtlasCycles.pdf")), 1)
        self.assertEqual(len(self.remit("INV-26-1204_net15.pdf")), 1)
        self.assertEqual(self.remit("INV-26-1204_rev.pdf"), [])      # 금액 오류: 이번 범위 밖
        self.assertEqual(self.remit("PO-GBR-26-0457.pdf"), [])

    def test_draft_uses_extracted_values(self):
        jid, res = self.jobs["INV-26-1204_AtlasCycles.pdf"]
        d = self.c.post("/mail/draft", json={"job_id": jid, "seq": self.remit("INV-26-1204_AtlasCycles.pdf")[0]}).json()
        x = res["extraction"]
        for v in (x["number"], f"{float(x['totals']['total']):,.2f}", x["bank"]["iban"], x["bank"]["swift"], x["due_date"]):
            self.assertIn(v, d["body"])
        self.assertEqual((d["dept"], d["status"], d["transport"], d["warnings"]), ("finance", "draft", "outbox", []))
        self.assertIn("전화로 계좌를 확인", d["body"])

    def test_conflict_shows_warning(self):
        jid, _ = self.jobs["INV-26-1204_net15.pdf"]
        d = self.c.post("/mail/draft", json={"job_id": jid, "seq": self.remit("INV-26-1204_net15.pdf")[0]}).json()
        self.assertTrue(d["warnings"])
        self.assertIn("※ 확인 필요", d["body"])

    def test_refuse_other_todo_and_unknown(self):
        jid, _ = self.jobs["INV-26-1204_AtlasCycles.pdf"]
        r = self.c.post("/mail/draft", json={"job_id": jid, "seq": 1})
        self.assertEqual((r.status_code, r.json()["code"]), (400, "MAIL_NOT_ALLOWED"))
        jr, _ = self.jobs["INV-26-1204_rev.pdf"]
        self.assertEqual(self.c.post("/mail/draft", json={"job_id": jr, "seq": 0}).json()["code"], "MAIL_NOT_ALLOWED")
        self.assertEqual(self.c.post("/mail/draft", json={"job_id": "nope", "seq": 0}).status_code, 404)
        self.assertEqual(self.c.post("/mail/draft", json={"job_id": jid, "seq": 99}).status_code, 404)

    def test_send_flow(self):
        jid, _ = self.jobs["INV-26-1204_AtlasCycles.pdf"]
        seq = self.remit("INV-26-1204_AtlasCycles.pdf")[0]
        d = self.c.post("/mail/draft", json={"job_id": jid, "seq": seq}).json()
        s = self.c.post("/mail/send", json={"draft_id": d["draft_id"], "subject": d["subject"], "body": d["body"] + "\n고친 줄"}).json()
        self.assertEqual(s["status"], "sent")
        self.assertTrue(s["body"].endswith("고친 줄"))
        again = self.c.post("/mail/send", json={"draft_id": d["draft_id"]})
        self.assertEqual((again.status_code, again.json()["detail"]), (400, "이미 보낸 초안"))
        sent = self.c.get(f"/mail/sent/{jid}").json()["sent"]
        self.assertIn(d["draft_id"], [m["draft_id"] for m in sent])
        self.assertIsNotNone(self.c.post("/mail/draft", json={"job_id": jid, "seq": seq}).json()["already_sent"])


class PageImage(unittest.TestCase):
    """12-11: 본문에 원문 1쪽 이미지 (HTML + 인라인 JPEG). 허용 폴더 밖 경로는 거부."""

    def test_draft_has_image_and_message_inlines_it(self):
        with TestClient(app) as c:
            for _ in range(100):
                if c.get("/health").json()["ready"]:
                    break
                time.sleep(0.1)
            name = "INV-26-1204_AtlasCycles.pdf"
            jid = c.post("/analyze", files={"file": (name, (DOCS / name).read_bytes(), "application/pdf")}).json()["id"]
            for _ in range(300):
                if c.get(f"/status/{jid}").json()["done"]:
                    break
                time.sleep(0.05)
            seq = [i for i, x in enumerate(c.get(f"/result/{jid}").json()["checklist"]) if x.get("kind") == "remit"][0]
            d = c.post("/mail/draft", json={"job_id": jid, "seq": seq}).json()
        self.assertTrue(d["has_image"])
        import mail_server
        msg = mail_server.build_message("to@example.com", "제목", "첫 줄\n둘째 줄", mail.page_image(jid))
        kinds = [p.get_content_type() for p in msg.walk()]
        self.assertIn("text/plain", kinds)
        self.assertIn("text/html", kinds)
        self.assertIn("image/jpeg", kinds)
        jpg = next(p for p in msg.walk() if p.get_content_type() == "image/jpeg").get_payload(decode=True)
        self.assertLess(len(jpg), 1_500_000)

    def test_image_outside_roots_refused(self):
        with self.assertRaises(mail.MailError) as e:
            asyncio.run(mail.call("draft_email", {"job_id": "t", "seq": 0, "dept": "finance", "subject": "s", "body": "b",
                                                  "image_path": str(ROOT / "README.md")}))
        self.assertIn("허용되지 않은 위치", e.exception.detail)


class GmailGuards(unittest.TestCase):
    def setUp(self):
        self.old = {k: os.environ.get(k) for k in ("TP_MAIL_TRANSPORT", "TP_MAIL_USER", "TP_MAIL_APP_PASSWORD", "TP_MAIL_ALLOW", "TP_MAIL_TO_FINANCE")}

    def tearDown(self):
        for k, v in self.old.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)

    def test_recipient_must_be_allowed(self):
        """gmail 모드에서 허용 목록 밖 주소는 메일 서버에 붙기 전에 막는다 (가짜 계정이라 붙으면 실패함)."""
        os.environ.update({"TP_MAIL_TRANSPORT": "gmail", "TP_MAIL_USER": "demo@example.com", "TP_MAIL_APP_PASSWORD": "x" * 16,
                           "TP_MAIL_ALLOW": "allowed@example.com", "TP_MAIL_TO_FINANCE": "other@example.com"})
        d = asyncio.run(mail.call("draft_email", {"job_id": "t", "seq": 0, "dept": "finance", "subject": "s", "body": "b"}))
        with self.assertRaises(mail.MailError) as e:
            asyncio.run(mail.call("send_email", {"draft_id": d["draft_id"]}))
        self.assertIn("허용 목록", e.exception.detail)

    def test_non_demo_allowed_in_gmail_mode(self):
        """12-11 사용자 결정: 시연 문서가 아니어도 초안을 만든다 (보내기는 여전히 허용 목록 주소만)."""
        os.environ.update({"TP_MAIL_TRANSPORT": "gmail", "TP_MAIL_ALLOW": "allowed@example.com", "TP_MAIL_TO_FINANCE": ""})
        res = {"checklist": [{"kind": "remit", "dept": "finance", "text": "송금하기"}],
               "extraction": {"number": "X-1", "currency": "USD", "totals": {"total": "10"}}, "meta": {}}
        orig_l, orig_p = mail.load_result, mail.page_image
        mail.load_result, mail.page_image = (lambda job_id: (res, False)), (lambda job_id: None)
        try:
            d = asyncio.run(mail.draft("x", 0))
            self.assertEqual((d["status"], d["to"], d["transport"]), ("draft", "allowed@example.com", "gmail"))
        finally:
            mail.load_result, mail.page_image = orig_l, orig_p


if __name__ == "__main__":
    unittest.main()
