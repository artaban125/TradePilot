"""키워드 RAG 단위 테스트. 실행: python -m unittest discover -s tests  (저장소 최상위에서)"""
import datetime as dt
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "src"))
from retrieval import Retriever  # noqa: E402

R = Retriever()
TODAY = dt.date(2024, 10, 19)


def terms(text, path="notes", dt_="invoice"):
    return [(t["id"], t["matched"], t["ko"], t["lock"]) for t in R.find_terms(text, path, dt_)]


def field(path, value, dt_="invoice"):
    f, _ = R.field(path, value, dt_)
    return f["method"], f["ko"]


class Terms(unittest.TestCase):
    def test_number_pattern(self):
        self.assertEqual(field("payment_terms", "Net 15 days"), ("glossary", "15일 이내 지급 (Net 15)"))
        self.assertEqual(field("payment_terms", "Net 37"), ("glossary", "37일 이내 지급 (Net 37)"))
        self.assertEqual(field("payment_terms", "2/10 Net 30"), ("glossary", "10일 안에 내면 2% 할인, 늦어도 30일 이내 지급"))

    def test_design_example(self):
        got = terms("Payment by T/T within 30 days, balance against B/L copy.", "payment_instructions")
        self.assertIn(("pay_tt", "T/T", "전신환 송금(T/T)", True), got)
        self.assertIn(("term_within_days_of", "within 30 days", "30일 이내", True), got)

    def test_position(self):
        s = "Please pay by T/T. A 15% restocking fee applies."
        for t in R.find_terms(s, "notes", "invoice"):
            self.assertEqual(s[t["start"]:t["end"]], t["matched"])
        self.assertIn(("note_restocking_fee", "restocking fee", "반품 수수료", True), terms(s))

    def test_unit_codes(self):
        for u, ko in (("CT", "상자"), ("SM", "제곱미터"), ("ST", "쇼트톤(ST)"), ("MT", "톤"),
                      ("M/T", "톤"), ("LT", "롱톤(LT)")):
            self.assertEqual(field("items[0].unit", u), ("glossary", ko))
        self.assertEqual(terms("ST MT LT CT SM"), [])          # 단위 칸이 아니면 바꾸지 않음

    def test_longest_first_no_overlap(self):
        got = terms("Irrevocable L/C at sight", "payment_terms")
        self.assertEqual([g[0] for g in got], ["tp_irrevocable_lc", "tp_sight_lc"])

    def test_word_boundary_and_field_scope(self):
        self.assertEqual(terms("The profobia network 30th"), [])
        self.assertNotIn("pay_check", [g[0] for g in terms("check tire pressure regularly")])
        self.assertEqual(field("trade.payment_method", "CHECK"), ("glossary", "수표"))

    def test_short_acronym_needs_uppercase(self):
        self.assertEqual(terms("fresh cod and cad drawings", "payment_instructions"), [])
        self.assertEqual([g[0] for g in terms("Terms: COD only", "payment_instructions")], ["term_cod"])

    def test_topic_terms_are_not_locked(self):
        got = {g[0]: g[3] for g in terms("Goods shipped within 2 business days")}
        self.assertEqual(got, {"note_dispatch_tracking": False, "note_business_days": True})

    def test_number_never_lost_by_lock(self):
        self.assertEqual(field("payment_terms", "Net 30 EOM")[0], "llm")
        got = terms("within 30 days of receipt", "payment_instructions")
        self.assertEqual(got[0][1:3], ("within 30 days", "30일 이내"))


    def test_names_are_not_terms(self):
        for p, v in [("other_fields.vessel", "MOL CREATION"), ("other_fields.carrier", "CMA CGM"),
                     ("other_fields.signatory_title", "COO"), ("other_fields.seller_email", "a.b-c@mail.example.com")]:
            self.assertEqual(R.field(p, v, "invoice")[1], [], v)
            self.assertEqual(field(p, v), ("raw", v))


class Fields(unittest.TestCase):
    def test_condition_values(self):
        self.assertEqual(field("payment_terms", "By D/P"), ("glossary", "지급인도조건(D/P)"))
        self.assertEqual(field("payment_terms", "CAD (Cash Against Documents)"), ("glossary", "서류상환지급(CAD)"))
        self.assertEqual(field("trade.payment_method", "X/Z"), ("raw", "X/Z"))
        self.assertEqual(field("payment_terms", "BARTER"), ("raw", "BARTER"))
        self.assertEqual(field("payment_terms", "By A/P"), ("glossary", "선지급(A/P)"))
        self.assertEqual(field("trade.payment_method", "C/P"), ("glossary", "동시지급(C/P)"))
        self.assertEqual(field("trade.payment_method", "R/C"), ("glossary", "선지급 신용장(R/C)"))
        self.assertEqual(field("payment_terms", "CREDIT"), ("glossary", "신용카드 결제(CREDIT)"))
        self.assertEqual(terms("credit note and A/P ledger", "notes"), [("td_credit_note", "credit note", "대변표(금액 차감 통지서)", True)])
        self.assertEqual(field("other_text[0]", "of Korea"), ("code_table", "대한민국"))
        for raw, ko in [                                              # 용어와 비율만으로 된 조건은 LLM 없이 순서대로 조립
                ("T/T 30% in advance, 70% against copy of B/L", "전신환 송금(T/T) 30% 선지급, 70% 선하증권(B/L) 사본을 받고 지급"),
                ("Irrevocable L/C at 60 days sight", "취소불능신용장, 일람 후 60일 지급"),
                ("Net 60 days from invoice date", "송장 발행일부터 60일 이내 지급"),
                ("T/T within 30 days after B/L date", "전신환 송금(T/T), 선하증권(B/L) 발행 후 30일 이내"),
                ("30% advanced USD (with order) 70% balance USD (within 3 days after B/L issued)",
                 "30% 선금 USD (주문 시) 70% 잔금 USD (선하증권(B/L) 발행 후 3일 이내)")]:
            self.assertEqual(field("payment_terms", raw), ("glossary", ko))
        self.assertEqual(field("other_fields.payment_schedule", "9 % : Upon signing the contract / 82 % : Upon cargo arrival at the discharge port / "
                               "60 % : After inspection within 71 days from cargo arrival at the discharging port"),
                         ("glossary", "9% : 계약 체결 시 / 82% : 화물이 도착항에 도착했을 때 / 60% : 화물이 도착항에 도착한 날부터 71일 이내 검사 후"))
        self.assertEqual(field("payment_terms", "T/T 30% in advance unless agreed otherwise")[0], "llm")
        self.assertEqual(field("other_fields.delivery_terms", "CY/CY BUSAN, KOREA"),
                         ("glossary", "컨테이너 야적장 간 운송(CY/CY) BUSAN, KOREA"))

    def test_country_forms(self):
        for v, ko in [("Rep. of Korea", "대한민국"), ("U.A.E.", "아랍에미리트"), ("Republic of India", "인도"),
                      ("People's Republic of China", "중국"), ("Republic of China", "대만"), ("U.S.A.", "미국"),
                      ("Federal Republic of Germany", "독일")]:
            self.assertEqual(field("parties.vendor.country", v, "purchase_order"), ("code_table", ko))

    def test_format(self):
        self.assertEqual(field("totals.total", "15691.93"), ("format", "15,691.93"))
        self.assertEqual(field("totals.total", "100.00"), ("format", "100.00"))
        self.assertEqual(field("items[0].quantity", 1200), ("format", "1,200"))
        self.assertEqual(field("items[0].discount_rate", "0.02"), ("format", "2%"))
        self.assertEqual(field("items[0].tax_rate", "0.10"), ("format", "10%"))
        self.assertEqual(field("due_date", "2024-10-21"), ("format", "2024년 10월 21일"))
        self.assertEqual(field("due_date", "Oct 21"), ("format", "Oct 21"))

    def test_code_table(self):
        self.assertEqual(field("parties.issuer.country", "United States"), ("code_table", "미국"))
        self.assertEqual(field("parties.vendor.country", "Turkey", "purchase_order"), ("code_table", "튀르키예"))
        self.assertEqual(field("parties.issuer.country", "Narnia"), ("raw", "Narnia"))
        self.assertEqual(field("currency", "GBP"), ("code_table", "영국 파운드(GBP)"))
        self.assertEqual(field("trade.incoterms.rule", "FOB"), ("code_table", "본선인도(FOB)"))
        self.assertEqual(field("items[0].hs_code", "7318.15.2000"), ("code_table", "7318.15.2000 (볼트(bolt))"))

    def test_raw(self):
        for p, v in [("parties.issuer.name", "Net Cash Trading Ltd."), ("number", "INV-1"), ("bank.iban", "GB29 NWBK"),
                     ("other_fields.vessel", "WAN HAI 509"), ("other_text[0]", "www.shop.com"), ("other_text[0]", "010-1234"),
                     ("other_text[0]", "SAY US DOLLARS TWO HUNDRED AND FOUR ONLY")]:
            self.assertEqual(field(p, v), ("raw", v))

    def test_llm(self):
        for p, v in [("items[0].description", "Hex Bolt M8"), ("notes", "Handle with care."),
                     ("other_fields.memo", "Please send the goods to our new warehouse.")]:
            self.assertEqual(field(p, v), ("llm", None))

    def test_labels(self):
        self.assertEqual(R.label("parties.issuer.name", "purchase_order"), ("구매자(발주처)", "회사명"))
        self.assertEqual(R.label("items[1].unit", "invoice"), ("품목 2", "단위"))
        self.assertEqual(R.label("other_fields.buyer", "invoice")[1], "구매자(수하인과 다를 때)")
        self.assertEqual(R.label("other_fields.quote_no", "invoice")[1], "견적 번호")
        self.assertEqual(R.label("other_fields.xyz_code", "invoice")[1], "xyz code")


class Rules(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads((ROOT / "schemas/examples/invoice.example.json").read_text(encoding="utf-8"))

    def ids(self, flags=(), today=TODAY, **change):
        return [r["id"] for r in R.retrieve({**self.doc, **change}, flags, today)["rules"]]

    def test_flag_and_path(self):
        self.assertIn("CHK-03", self.ids([{"rule": "R-10", "path": "totals.total"}]))
        self.assertNotIn("CHK-02", self.ids([{"rule": "R-10", "path": "totals.total"}]))
        self.assertNotIn("CHK-03", self.ids())

    def test_dday(self):
        self.assertIn("DDY-01", self.ids())
        self.assertIn("DDY-02", self.ids(today=dt.date(2024, 10, 22)))
        self.assertFalse({"DDY-01", "DDY-02"} & set(self.ids(today=dt.date(2024, 10, 1))))

    def test_missing(self):
        empty_bank = {k: None for k in self.doc["bank"]}
        self.assertIn("MIS-06", self.ids(bank=empty_bank))
        self.assertNotIn("MIS-06", self.ids())
        self.assertNotIn("MIS-08", self.ids())                                   # trade 가 없으면 무역 문서가 아님
        self.assertIn("MIS-08", self.ids(trade={"incoterms": None, "port_of_loading": "BUSAN"}))

    def test_equals_glossary_and_perspective(self):
        t = {"incoterms": {"rule": "CIF", "place": "BUSAN"}, "payment_method": "L/C"}
        inv = {r["id"]: r for r in R.retrieve({**self.doc, "trade": t}, [], TODAY)["rules"]}
        po = {r["id"]: r for r in R.retrieve({**self.doc, "doc_type": "purchase_order", "trade": t}, [], TODAY)["rules"]}
        self.assertTrue({"INC-CIF", "PAY-03"} <= set(inv) and "INC-CIF" in po)
        self.assertNotEqual(inv["INC-CIF"]["todo"], po["INC-CIF"]["todo"])

    def test_same_as_links_rule(self):
        self.assertIn("PAY-10", self.ids(payment_terms="By COW"))
        self.assertIn("PAY-10", self.ids(payment_terms="By A/P"))
        self.assertIn("PAY-03", self.ids(payment_terms="By R/C"))
        self.assertIn("PAY-10", self.ids(payment_terms="Advanced Payment"))
        self.assertIn("PAY-14", self.ids(payment_terms="CREDIT"))

    def test_todo_sentences_not_split(self):
        for r in R.rules:
            for lst in (r["todo"].values() if isinstance(r["todo"], dict) else [r["todo"]]):
                for x in lst:
                    self.assertEqual(x.count("("), x.count(")"), (r["id"], x))

    def test_bad_input_does_not_crash(self):
        for d in ({"doc_type": "invoice"}, {"doc_type": "invoice", "items": None, "totals": "x", "parties": []},
                  {"doc_type": None, "notes": "hi there"}, {"doc_type": "invoice", "due_date": "soon", "items": [None, "x"]}):
            R.retrieve(d, None, TODAY)


class Server(unittest.TestCase):
    def test_product_terms_hidden_on_screen(self):
        from result import unique_terms
        o = R.retrieve({"doc_type": "invoice", "payment_terms": "Net 30", "items": [{"description": "Green Coffee Beans"}]})
        self.assertIn("item_green_coffee", [t["id"] for t in o["terms"]])
        self.assertEqual({t["category"] for t in unique_terms(o["terms"])}, {"payment_term"})

    def test_balance_phrase(self):
        f, _ = R.field("payment_terms", "T/T 30% in advance, balance against B/L copy", "invoice")
        self.assertEqual(f["ko"], "전신환 송금(T/T) 30% 선지급, 잔금 선하증권(B/L) 사본을 받고 지급")


class EscrowConsignment(unittest.TestCase):
    """12-09 TC-05b: 에스크로·위탁 거래 표현. 화물 뜻의 consignment, 회사 이름의 Escrow 에는 걸리지 않음"""

    def ids(self, text, path):
        return [t["id"] for t in R.find_terms(text, path, "invoice")]

    def test_hits(self):
        self.assertIn("add_escrow", self.ids("Payment via escrow, released upon delivery", "payment_terms"))
        self.assertIn("add_escrow_lc", self.ids("Escrow L/C at sight", "payment_terms"))
        self.assertIn("add_consignment_ledger", self.ids("Seller retains title until the consignment ledger is reconciled.", "notes"))
        self.assertIn("add_on_consignment", self.ids("Goods are sent on consignment basis.", "notes"))

    def test_no_hits(self):
        self.assertFalse([i for i in self.ids("This consignment is shipped by sea.", "notes") if "consign" in i])
        self.assertEqual(self.ids("Houndation Escrow Co., Ltd.", "other_text[]"), [])
        self.assertEqual(self.ids("Houndation Escrow", "other_fields.signatory_company"), [])


if __name__ == "__main__":
    unittest.main()
