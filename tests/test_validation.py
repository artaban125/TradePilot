"""검증 단계 시험: 할인 전 금액이 소계 칸에 들어간 송장 (통합 화면 수정할 내용 1번, 12-03).

시연 송장의 추출 결과를 VLM 이 실제로 낸 모양(gross 비움, 할인 전 금액이 subtotal)으로 바꿔 넣는다.
실행: python -m unittest discover -s tests (저장소 최상위에서)
"""
import copy
import datetime as dt
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "src"))
from generation import checklist  # noqa: E402
from validation import fix_discounted_subtotal, validate  # noqa: E402

TODAY = dt.date(2026, 12, 7)


def demo(name: str) -> dict:
    return json.loads((ROOT / "backend" / "mock" / f"demo_{name}.json").read_text(encoding="utf-8"))["extraction"]


def like_vlm(doc: dict) -> dict:
    """VLM 출력 모양: 인쇄된 Subtotal(할인 전)을 subtotal 에 넣고 gross 는 비움."""
    d = copy.deepcopy(doc)
    d["totals"]["subtotal"], d["totals"]["gross"] = d["totals"]["gross"], None
    return d


def issues(doc: dict) -> list:
    return [(i["rule"], i["fields"][0], i.get("values")) for i in validate(doc, None, TODAY)["issues"]]


class DiscountedSubtotal(unittest.TestCase):
    def test_normal_invoice_has_no_false_alarm(self):
        r = validate(like_vlm(demo("inv")), None, TODAY)
        self.assertEqual(r["issues"], [])
        self.assertEqual((r["doc"]["totals"]["gross"], r["doc"]["totals"]["subtotal"]), ("12814.65", "12571.64"))
        self.assertEqual(r["flags"][0]["rule"], "V-02")

    def test_wrong_total_still_found_with_right_numbers(self):
        got = issues(like_vlm(demo("err")))
        self.assertEqual(got[0], ("R-10", "totals.total", {"computed": "15691.93", "document": "15961.93"}))
        self.assertEqual([g[0] for g in got], ["R-10", "V-01"])

    def test_condition_conflict_only(self):
        self.assertEqual([g[0] for g in issues(like_vlm(demo("cond")))], ["R-13"])

    def test_left_alone(self):
        for d in (demo("inv"), demo("po")):                       # 이미 맞는 값, 할인 없는 발주서
            self.assertIsNone(fix_discounted_subtotal(copy.deepcopy(d)))
        d = like_vlm(demo("inv"))
        d["items"][0]["line_total"] = "11000.00"                   # 품목 합이 어느 쪽과도 안 맞으면 그대로 두고 경고
        self.assertIsNone(fix_discounted_subtotal(copy.deepcopy(d)))
        self.assertIn(("R-10", "totals.subtotal"), [g[:2] for g in issues(d)])

    def test_gross_already_right(self):
        """정답처럼 gross 가 채워져 있고 품목 금액이 할인 전이면 소계 경고를 내지 않는다 (합성 발주서 11건)."""
        d = demo("inv")
        d["items"][0]["line_total"], d["items"][0]["discount_rate"] = "11550.55", None      # 품목은 할인 전 금액
        d["items"][1]["line_total"], d["items"][1]["discount_rate"] = "599.95", None
        d["totals"]["gross"] = "12814.65"
        self.assertEqual(issues(d), [])
        d["totals"]["subtotal"] = "12600.00"                        # 할인과 맞지 않으면 경고
        self.assertIn(("R-10", "totals.subtotal"), [g[:2] for g in issues(d)])

    def test_with_pdf_text(self):
        """전자 PDF 는 글자를 함께 넘긴다. 계산해 넣은 소계가 '인쇄되지 않은 값'(R-19)으로 잡히면 안 된다 (12-04 서버 시험)."""
        import pymupdf
        for name, doc in (("INV-26-1204_AtlasCycles.pdf", "inv"), ("INV-26-1204_rev.pdf", "err")):
            with pymupdf.open(ROOT / "backend" / "mock" / "docs" / "2026" / name) as p:
                text = p[0].get_text()
            r = validate(like_vlm(demo(doc)), text, TODAY)
            self.assertNotIn("R-19", [f["rule"] for f in r["flags"] if f.get("path", "").startswith("totals")], name)

    def test_wrong_gross(self):
        """V-03: 할인 전 합계가 틀리게 찍히면 경고 (그 전에는 아무 경고도 없었음)"""
        d = demo("inv")
        d["totals"]["gross"] = "12814.61"
        got = issues(d)
        self.assertEqual(got[0][:2], ("V-03", "totals.gross"))
        self.assertEqual(issues(demo("inv")), [])                 # 맞는 문서는 그대로

    def test_no_subtotal_with_discount(self):
        """소계 칸 없이 '할인 전 합계 − 할인 = 총액'인 발주서 (P01). 할인 전 합계나 총액이 틀리면 잡는다"""
        d = demo("po")
        lts = [x["line_total"] for x in d["items"]]
        d["totals"] = {"gross": "20995.00", "discount_total": "995.00", "subtotal": None, "freight": None, "taxes": [], "tax_total": None, "total": "20000.00"}
        self.assertEqual(issues(d), [])
        d["totals"]["gross"] = "29995.00"                          # 할인 전 합계가 틀림 → 품목 합과 다르고 총액도 안 맞음
        self.assertEqual({g[0] for g in issues(d)}, {"V-03", "R-10"})
        d["totals"]["gross"], d["totals"]["total"] = "20995.00", "20900.00"     # 총액만 틀림
        self.assertEqual([g[:2] for g in issues(d)], [("R-10", "totals.total")])
        self.assertEqual(sum(float(x) for x in lts), 20995.0)

    def test_items_without_amounts(self):
        """VLM 이 품목 금액을 모두 빼먹어도 수량 × 단가로 총액을 본다"""
        d = demo("po")
        for x in d["items"]:
            x["line_total"] = None
        d["totals"].update({"subtotal": None})
        self.assertEqual(issues(d), [])
        d["items"][1]["quantity"] = 31                              # 30 → 31
        self.assertEqual([g[:2] for g in issues(d)], [("R-10", "totals.total")])

    def test_negative_discount_printed(self):
        d = like_vlm(demo("inv"))
        d["totals"]["discount_total"] = "-243.01"
        self.assertIsNotNone(fix_discounted_subtotal(d))
        self.assertEqual(d["totals"]["subtotal"], "12571.64")



class PayTodo(unittest.TestCase):
    """송장의 첫 할 일 (수정할 내용 2번): 금액이 틀리면 문서 총액을 그대로 송금하라고 하지 않는다."""

    def first(self, doc):
        r = validate(doc, None, TODAY)
        return checklist(r["doc"], [], r["issues"], r["key_date"], None)[0]

    def test_normal(self):
        c = self.first(like_vlm(demo("inv")))
        self.assertEqual((c["text"], c["needs_check"]), ("15,691.93 GBP를 결제 기한까지 송금하기", False))

    def test_wrong_total(self):
        c = self.first(like_vlm(demo("err")))
        self.assertEqual(c["text"], "거래처에 정확한 금액을 확인한 뒤 결제 기한까지 송금하기 "
                                    "(문서 총액 15,961.93 GBP, 계산한 총액 15,691.93 GBP)")
        self.assertTrue(c["needs_check"])

    def test_wrong_line_amount(self):
        d = demo("inv")
        d["items"][2]["line_total"] = "269.96"                    # 4 × 64.99 = 259.96
        self.assertTrue(self.first(d)["text"].startswith("거래처에 정확한 금액을 확인한 뒤"))

    def test_condition_conflict_keeps_amount(self):           # 금액은 맞고 기한만 문제
        self.assertEqual(self.first(like_vlm(demo("cond")))["text"], "15,691.93 GBP를 결제 기한까지 송금하기")


if __name__ == "__main__":
    unittest.main()


class PoDatesOnScan(unittest.TestCase):
    """스캔·사진 발주서에서 최종 선적일·납기일이 둘 다 비면 V-06"""

    def setUp(self):
        self.po = demo("po")
        self.po["delivery_date"] = None
        self.po.setdefault("trade", {})["latest_shipment_date"] = None

    def v6(self, doc, text):
        return [i for i in validate(doc, text, TODAY)["issues"] if i["rule"] == "V-06"]

    def test_scan_without_dates(self):
        self.assertEqual(len(self.v6(self.po, None)), 1)

    def test_pdf_text_not_warned(self):
        self.assertEqual(self.v6(self.po, "PURCHASE ORDER ..."), [])

    def test_one_date_is_enough(self):
        self.po["trade"]["latest_shipment_date"] = "2027-01-20"
        self.assertEqual(self.v6(self.po, None), [])
        self.assertEqual(self.v6(demo("inv"), None), [])


class RepairedJson(unittest.TestCase):
    """VLM 출력 JSON 복구 (한병준 repair_json) 연결과 V-04 경고"""

    def test_real_case(self):
        import extraction
        raw = (ROOT / "members/hbj/vlm_post/scripts/repair_json_data/P06_in_import_0037_raw.txt").read_text(encoding="utf-8")
        doc, note = extraction._read(raw)
        self.assertEqual(doc["doc_type"], "purchase_order")
        self.assertIn("괄호", note)
        ok, none = extraction._read(json.dumps(demo("inv")))
        self.assertIsNone(none)
        self.assertEqual(ok, demo("inv"))

    def test_unrepairable(self):
        import extraction
        from errors import PipelineError
        with self.assertRaises(PipelineError):
            extraction._read('{"a": 1,, "b": }}} xx {')

    def test_warning(self):
        got = validate(demo("inv"), None, TODAY, "닫는 괄호 1개 추가")["issues"]
        v4 = [i for i in got if i["rule"] == "V-04"]
        self.assertEqual(len(v4), 1)
        self.assertEqual(v4[0]["fields"], [])
        self.assertNotIn("V-04", [i["rule"] for i in validate(demo("inv"), None, TODAY)["issues"]])


class TaxRate(unittest.TestCase):
    """V-05: 세율 × 과세 금액 = 세금. 시연 송장(세율 인쇄 없음, VAT 1,218.19 = (소계 + 운송비) × 약 8.4%)"""

    def run_rate(self, rate, pdf_text=None):
        d = demo("inv")
        d["totals"]["taxes"][0]["rate"] = rate
        return validate(d, pdf_text, TODAY)

    def test_made_up_rate_cleared(self):
        for rate in ("0.15", "0.00"):                      # PDF 에서 15%, 스캔에서 0% 를 지어냄
            r = self.run_rate(rate)
            self.assertIsNone(r["doc"]["totals"]["taxes"][0]["rate"])
            self.assertIn(("V-05", "totals.taxes[0].rate", "fixed"), [(f["rule"], f["path"], f["action"]) for f in r["flags"]])
            self.assertNotIn("V-05", [i["rule"] for i in r["issues"]])

    def test_right_rate_kept(self):
        r = self.run_rate("0.0842")
        self.assertEqual(r["doc"]["totals"]["taxes"][0]["rate"], "0.0842")
        self.assertNotIn("V-05", [f["rule"] for f in r["flags"]])

    def test_printed_wrong_rate_warns(self):
        r = self.run_rate("0.15", "Subtotal 12,571.64  VAT 15 %  1,218.19  Total 15,691.93")
        self.assertEqual(r["doc"]["totals"]["taxes"][0]["rate"], "0.15")
        self.assertIn("V-05", [i["rule"] for i in r["issues"]])

    def test_printed_check(self):
        from validation import _rate_printed
        D = __import__("decimal").Decimal
        self.assertTrue(_rate_printed(D("0.15"), "VAT 15%"))
        self.assertTrue(_rate_printed(D("0.0825"), "Tax 8.25 %"))
        self.assertTrue(_rate_printed(D("0.19"), "MwSt 19,0%"))
        self.assertFalse(_rate_printed(D("0.15"), "Net 15 days, 115%"))
        self.assertFalse(_rate_printed(D("0.15"), "Tracking number will be sent by email. A 15% restocking fee applies"))   # 시연 송장
        self.assertTrue(_rate_printed(D("0.07"), "Sales 7% 70.00", "Sales"))
        self.assertFalse(_rate_printed(D("0.15"), "You must pay 15% deposit"))
        self.assertFalse(_rate_printed(D("0.05"), "Discount 0.05% "))
