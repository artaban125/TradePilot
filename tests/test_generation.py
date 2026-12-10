"""LLM 2차 시험 (GPU 없이 가짜 LLM): 쉬운 해설(수정할 내용 4번), 요청 사항에서 뽑는 할 일(6번), 규칙 근거 칸(13번)."""
import copy
import datetime as dt
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "src"))
import generation as G  # noqa: E402
import llm  # noqa: E402
from retrieval import Retriever  # noqa: E402
from validation import validate  # noqa: E402

TODAY = dt.date(2026, 12, 7)
R = Retriever()


def demo(name):
    return json.loads((ROOT / "backend" / "mock" / f"demo_{name}.json").read_text(encoding="utf-8"))["extraction"]


def prepared(name):
    v = validate(copy.deepcopy(demo(name)), None, TODAY)
    rag = R.retrieve(v["doc"], v["flags"], TODAY)
    ko = {f["path"]: f["ko"] for f in rag["fields"] if f.get("ko")}
    return v, rag, ko


class Fake:
    def __init__(self, answers):
        self.answers, self.calls = list(answers), []

    def generate(self, chats, max_new_tokens=0, temperature=0.0):
        self.calls.append(chats)
        return [self.answers.pop(0) for _ in chats]


def run(name, answers):
    v, rag, ko = prepared(name)
    fake = Fake(answers)
    with mock.patch.object(llm, "available", lambda: True), mock.patch.object(llm, "get", lambda: fake):
        out = G.generate(v["doc"], ko, v["issues"], v["key_date"], ko.get("currency"), None)
    return out, fake, v, rag


GOOD_PO = ("독일 Hamburg의 Global Bike Retailers GmbH가 우리 회사(Hanbit Bike Co., Ltd.)에 자전거 20대와 헬멧, 페달을 주문한 발주서입니다.\n\n"
           "주문 금액은 모두 **20,995.00유로**이고, 대금은 전신환 송금으로 30%를 먼저 받고 잔금은 선하증권 사본을 보낸 뒤 받습니다.\n\n"
           "2027년 1월 20일까지 부산항에서 배에 실으면 됩니다.")
GOOD_INV = ("영국 Manchester의 Atlas Cycles Ltd.가 우리 회사(Hanbit Bike Co., Ltd.)에 자전거와 용품을 팔고 보낸 송장입니다.\n\n"
            "물건값 12,814.65파운드에서 할인 243.01파운드를 빼고 운송비와 세금을 더해 **총 15,691.93파운드**입니다.\n\n"
            "이 금액을 2027년 1월 3일까지 NatWest 계좌로 송금하면 됩니다.")


class Facts(unittest.TestCase):
    def test_only_values_in_korean(self):
        v, rag, ko = prepared("inv")
        f = G.facts(v["doc"], ko, v["issues"], v["key_date"], ko.get("currency"))
        self.assertNotIn(None, f.values())
        self.assertFalse(any(isinstance(x, bool) for x in f.values()))
        self.assertNotIn("인도 조건", f)                         # 값이 없으면 넣지 않음
        self.assertIn("Hanbit Bike", f["구매한 회사(우리 회사)"])
        self.assertIn("Atlas Cycles", f["판매한 회사(보낸 곳)"])
        self.assertEqual(f["할인"], "243.01")
        self.assertTrue(any("11" in x for x in f["품목"]))

    def test_estimated_date_in_words(self):
        v, rag, ko = prepared("err")
        f = G.facts(v["doc"], ko, v["issues"], v["key_date"], None)
        self.assertIn("문서에 없어 결제 조건 30일 이내 지급으로 계산한 날짜", f["결제 기한"])   # 쉬운 말 (12-08)
        self.assertTrue(f["확인 필요"])
        self.assertNotIn("비고", f)                              # 확인할 문제가 있으면 비고는 체크리스트에 맡긴다

    def test_po_roles(self):
        v, rag, ko = prepared("po")
        f = G.facts(v["doc"], ko, v["issues"], v["key_date"], None)
        self.assertIn("Global Bike", f["주문한 회사(발주처)"])
        self.assertIn("Hanbit", f["주문받은 회사(우리 회사, 공급사)"])

    def test_bold(self):
        self.assertEqual(G.tidy("**송금하기 전에 확인하세요.**\n\n둘째 문단."), ["**송금하기 전에 확인하세요.**", "둘째 문단."])
        self.assertEqual(G.tidy("*2027년 1월 20일**까지 선적합니다."), ["2027년 1월 20일까지 선적합니다."])   # 짝이 안 맞으면 지움
        self.assertEqual(G.tidy("- 첫째\n\n1. 둘째"), ["첫째", "둘째"])


class ExplanationCheck(unittest.TestCase):
    def setUp(self):
        v, rag, ko = prepared("inv")
        self.f = G.facts(v["doc"], ko, v["issues"], v["key_date"], ko.get("currency"))

    def test_good(self):
        self.assertEqual(G.explanation_problems(GOOD_INV, self.f), [])

    def test_bad(self):
        for text, word in [(GOOD_INV + "\n\n결제 기한은 false로 되어 있습니다.", "false"),
                           (GOOD_INV + "\n\n기한 추정 여부도 확인했습니다.", "추정 여부"),
                           (GOOD_INV.replace("1월 3일", "1월 21일"), "날짜"),
                           (GOOD_INV + "\n\n인도 조건은 명시되지 않았습니다.", "명시"),
                           ("한 문단만 씁니다.", "문단")]:
            self.assertTrue(any(word in b for b in G.explanation_problems(text, self.f)), text)


class WrongTotal(unittest.TestCase):
    """수정할 내용 남은 일 1번: 문서 총액이 틀린 송장에서 문서 총액을 더한 결과처럼 쓰지 않는다."""

    def setUp(self):
        v, rag, ko = prepared("err")
        self.f = G.facts(v["doc"], ko, v["issues"], v["key_date"], ko.get("currency"))

    def test_facts(self):
        self.assertEqual((self.f["총액"], self.f["계산한 총액"]), ("15,961.93 (문서에 적힌 값)", "15,691.93"))

    def test_mixup_caught(self):
        bad = "운송비 1,902.10파운드와 세금 1,218.19파운드를 더해 총액은 15,961.93파운드입니다."
        self.assertTrue(any("더한 결과처럼" in b for b in G.total_mixup(bad, self.f)))
        good = "운송비와 세금을 더하면 15,691.93파운드인데, 문서에는 총액이 15,961.93파운드로 적혀 있습니다."
        self.assertEqual(G.total_mixup(good, self.f), [])
        self.assertTrue(G.total_mixup("문서에는 총액이 15,961.93파운드로 적혀 있습니다.", self.f))   # 계산한 총액이 없음

    def test_template(self):
        t = G._template(self.f, {"label": "결제 기한"})
        self.assertIn("더하면 15,691.93파운드인데, 문서에는 총액이 15,961.93파운드로 적혀 있습니다", t)
        self.assertEqual(G.total_mixup(t, self.f), [])

    def test_normal_invoice_unchanged(self):
        v, rag, ko = prepared("inv")
        f = G.facts(v["doc"], ko, v["issues"], v["key_date"], None)
        self.assertEqual(f["총액"], "15,691.93")
        self.assertNotIn("계산한 총액", f)


class Flow(unittest.TestCase):
    def test_retry_then_ok(self):
        (text, src, todos), fake, _, _ = run("inv", [GOOD_INV + "\n\n결제 기한은 false입니다.", "[]", GOOD_INV])
        self.assertEqual((src, text), ("llm", GOOD_INV))
        self.assertIn("false", fake.calls[1][0][-1]["content"])

    def test_two_bad_answers_use_template(self):
        (text, src, _), _, _, _ = run("inv", ["한 문단.", "[]", "또 한 문단."])
        self.assertEqual(src, "template")
        self.assertIn("15,691.93", text)

    def test_request_todos(self):
        ans = ('[{"문장": 1, "할 일": "자전거를 한 대씩 포장하고 상자마다 발주 번호 적기"}, {"문장": 2, "할 일": "선적 전 사진 보내기"},'
               ' {"문장": 2, "할 일": "선적 3일 전 사진 보내기"}, {"문장": 9, "할 일": "없는 문장"}]')
        (text, src, todos), fake, v, rag = run("po", [GOOD_PO, ans])
        self.assertEqual(src, "llm")
        self.assertEqual([t["text"] for t in todos], ["자전거를 한 대씩 포장하고 상자마다 발주 번호 적기", "선적 전 사진 보내기"])
        self.assertEqual({t["source"] for t in todos}, {"llm"})
        self.assertIn("Please pack each bicycle", todos[0]["evidence"])
        cl = G.checklist(v["doc"], rag["rules"], v["issues"], v["key_date"], None, todos, rag["terms"])
        self.assertEqual(cl[0]["text"], todos[0]["text"])          # 발주서는 송금 할 일이 없어 맨 위
        self.assertIn("1", json.dumps(fake.calls[0][1][-1], ensure_ascii=False))

    def test_word_numbers_allowed(self):
        ss = [("notes", "Late payments incur a fee of four percent per month."), ("instructions", "Do not ship before 1 March 2025.")]
        got = G.parse_todos('[{"문장": 1, "할 일": "기한 안에 결제해 월 4% 연체료 피하기"}, {"문장": 2, "할 일": "2025년 3월 1일 전에 선적하지 않기"},'
                            ' {"문장": 2, "할 일": "2025년 3월 5일 전에 선적하지 않기"}]', ss)
        self.assertEqual([t["text"] for t in got], ["기한 안에 결제해 월 4% 연체료 피하기", "2025년 3월 1일 전에 선적하지 않기"])

    def test_third_person(self):
        self.assertEqual(G.third_person("Payment will be made by us. Labels must show our item code.", True),
                         "Payment will be made by the buyer. Labels must show the buyer's item code.")
        self.assertEqual(G.third_person("We will send the documents. Made in the US.", False),
                         "the seller will send the documents. Made in the US.")

    def test_bad_json(self):
        (_, _, todos), _, _, _ = run("po", [GOOD_PO, "할 일이 없습니다"])
        self.assertEqual(todos, [])


class RuleEvidence(unittest.TestCase):
    def test_scan_does_not_trigger_missing_value_rule(self):   # 스캔·사진: 인쇄 확인 불가(R-19 *)만으로 CHK-08 을 걸지 않음
        v, rag, ko = prepared("inv")
        self.assertIn(("R-19", "*"), [(f["rule"], f["path"]) for f in v["flags"]])
        self.assertNotIn("CHK-08", [r["id"] for r in rag["rules"]])

    def test_rules_not_in_checklist(self):                     # 12-10: 규칙에서 나온 확인 문장은 체크리스트에 내지 않음
        v, rag, ko = prepared("inv")
        self.assertTrue(rag["rules"])
        cl = G.checklist(v["doc"], rag["rules"], v["issues"], v["key_date"], None, [], rag["terms"])
        self.assertEqual([c["rule_id"] for c in cl if c["rule_id"]], [], cl)
        self.assertTrue(cl and all(c["type"] == "action" and c["source_fields"] for c in cl), cl)


if __name__ == "__main__":
    unittest.main()


class WrongActor(unittest.TestCase):
    """할 일의 주어가 바뀐 것(상대가 하는 일)과 끝난 일을 거른다 (12-04 할 일 관점 시험)"""

    def test_cases(self):
        from generation import wrong_actor
        self.assertTrue(wrong_actor("25kg 초과 패키지는 거절하기", "Packages exceeding 25 kg will be refused."))
        self.assertTrue(wrong_actor("오후 5시 이후 배송 받지 않기", "Deliveries made after 5 pm will not be accepted."))
        self.assertTrue(wrong_actor("PO 번호 없는 송장은 돌려보내기", "Invoices without our PO number will be returned unpaid."))
        self.assertTrue(wrong_actor("예치금 받기", "We have received your deposit of USD 2,000."))
        self.assertFalse(wrong_actor("상자 무게를 25kg 이하로 맞추기", "Packages exceeding 25 kg will be refused."))
        self.assertFalse(wrong_actor("포장명세서 없이 도착하면 거절될 수 있으니 포장명세서 보내기", "Shipments arriving without a packing list will be rejected."))
        self.assertTrue(wrong_actor("25kg 초과 패키지는 받지 않도록 하기", "Packages exceeding 25 kg will be refused."))
        self.assertFalse(wrong_actor("발주서에 서명해 돌려보내기", "Kindly countersign this order and send it back to us."))
        self.assertFalse(wrong_actor("손상 사진 보내기", "The goods were damaged in transit; please send photos."))
        self.assertTrue(wrong_actor("송장 수령 후 90일 내 결제하기", "Payment terms are 90 days from receipt of invoice.", is_po=True))
        self.assertFalse(wrong_actor("송장 수령 후 90일 내 결제하기", "Payment terms are 90 days from receipt of invoice."))


class MissingSay(unittest.TestCase):
    """'명시되어 있지 않'은 확인 필요의 '○○이 문서에 없어요'를 말할 때만 허용 (12-04 실제 송장)"""

    def test_allowed_only_for_missing_issue(self):
        f = {"문서": "송장", "확인 필요": ["결제 기한이 문서에 없어요: 결제 조건으로도 기한을 계산할 수 없어요. 거래처에 확인하세요."]}
        ok = "가가 나나에게 보낸 송장입니다.\n\n총액은 100.00달러입니다.\n\n결제 기한은 문서에 명시되어 있지 않아 거래처에 확인해야 합니다."
        self.assertFalse([b for b in G.explanation_problems(ok, f) if "쓰면 안 되는 말" in b])
        bad = "가가 나나에게 보낸 송장입니다.\n\n운송비는 명시되어 있지 않습니다.\n\n결제 기한을 거래처에 확인하세요."
        self.assertTrue([b for b in G.explanation_problems(bad, f) if "쓰면 안 되는 말" in b])
        self.assertTrue([b for b in G.explanation_problems(ok, {"문서": "송장"}) if "쓰면 안 되는 말" in b])


class Review1209(unittest.TestCase):
    """12-09 적절성 평가: 일람 후 N일 풀이, 발주서 은행 역할, V-06 과 MIS-04 중복"""

    def test_sight_plain(self):
        self.assertEqual(G.plain("취소불능신용장, 일람 후 60일 지급"), "취소불능신용장, 서류가 은행에 제시된 날(일람)부터 60일 뒤 지급")
        self.assertIn("바로 지급", G.plain("일람불 신용장"))

    def test_bank_label(self):
        po = {"doc_type": "purchase_order", "bank": {"bank_name": "B"}, "payment_terms": "Irrevocable L/C at 60 days sight"}
        self.assertTrue(G.bank_label(po).startswith("신용장 개설은행"))
        po["bank"]["iban"] = "DE00"
        self.assertTrue(G.bank_label(po).startswith("대금 받을 은행"))
        self.assertEqual(G.bank_label({"doc_type": "purchase_order", "bank": {"bank_name": "B"}, "payment_terms": "Net 30"}), "발주서에 적힌 은행")
        self.assertEqual(G.bank_label({"doc_type": "invoice", "bank": {"bank_name": "B"}}), "송금 은행")

    def test_v06_drops_mis04(self):
        po = copy.deepcopy(demo("po"))
        po["delivery_date"] = None
        po.setdefault("trade", {})["latest_shipment_date"] = None
        v = validate(po, None, TODAY)
        rag = R.retrieve(v["doc"], v["flags"], TODAY)
        self.assertTrue(any(i["rule"] == "V-06" for i in v["issues"]))
        self.assertTrue(any(r["id"] == "MIS-04" for r in rag["rules"]))
        cl = G.checklist(v["doc"], rag["rules"], v["issues"], v["key_date"], None)
        self.assertFalse([c for c in cl if c.get("rule_id") == "MIS-04"])

    def test_ask_buyer(self):
        t = "**발주처는 최종 선적일과 납기일을 확인해 주세요.** 발주처는 주문서에 서명해 달라고 요청했습니다."
        self.assertEqual(G.ASK_BUYER.sub(r"발주처에 \1확인해 주세요", t),
                         "**발주처에 최종 선적일과 납기일을 확인해 주세요.** 발주처는 주문서에 서명해 달라고 요청했습니다.")

    def test_pay_base(self):
        self.assertEqual(G.pay_base("45일 이내 지급"), "송장 날짜부터 45일 이내 지급")
        self.assertEqual(G.pay_base("송장 발행일부터 60일 이내 지급"), "송장 발행일부터 60일 이내 지급")
        self.assertEqual(G.pay_base("선하증권 발행 후 30일 이내 지급"), "선하증권 발행 후 30일 이내 지급")

    def test_incoterms_place(self):
        f = lambda r, p=None: G.plain_incoterms({"trade": {"incoterms": {"rule": r, "place": p}}})  # noqa: E731
        self.assertEqual(f("CIF", "Chennai, India"), "판매자가 도착항(Chennai, India)까지 운임과 보험료를 내는 조건(CIF)")
        self.assertEqual(f("FOB", "Busan"), "판매자가 선적항(Busan)에서 배에 물건을 실어 주면 끝나고, 그 뒤 운임·보험은 구매자가 맡는 조건(FOB)")
        self.assertEqual(f("EXW", "Busan, Incoterms 2020"), "판매자의 공장·창고(Busan)에서 물건을 넘기면 판매자 책임이 끝나는 조건(EXW)")
        self.assertNotIn("{p}", f("DAP"))
        self.assertIsNone(f("DAF"))
