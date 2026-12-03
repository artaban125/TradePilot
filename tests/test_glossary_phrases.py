"""용어집 시험: 학습·평가 데이터에 없는 실무 표현으로 못 찾는 것과 잘못 찾는 것을 확인한다.
(칸, 값, 나와야 할 한국어 정규식 목록, 나오면 안 되는 한국어 목록)"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "src"))
from retrieval import Retriever  # noqa: E402

R = Retriever()
PO_ONLY = {"Liquidated damages of 0.5% per week for late delivery"}      # 발주서에만 쓰는 용어
CASES = [
    ('payment_terms', '30% deposit by T/T, 70% balance against copy of B/L', ['전신환', '선금·잔금'], []),
    ('payment_terms', '100% irrevocable L/C at sight', ['취소불능', '일람'], []),
    ('payment_terms', 'Sight L/C', ['신용장'], []),
    ('payment_terms', 'Usance L/C 90 days', ['신용장'], []),
    ('payment_terms', 'L/C 120 days after B/L date', ['신용장'], []),
    ('payment_terms', 'O/A 60 days', ['외상|사후|청산'], []),
    ('payment_terms', 'Open account 45 days from invoice date', ['외상|사후|청산'], []),
    ('payment_terms', 'D/P at sight', ['지급인도'], ['신용장']),
    ('payment_terms', 'Due upon receipt', ['수령|받'], []),
    ('payment_terms', 'Net 30 EOM', ['30일'], []),
    ('payment_terms', '2% 10, Net 30', ['30일'], []),
    ('payment_terms', 'COD', ['인도 시'], []),
    ('payment_terms', 'Letter of credit, 30 days usance', ['신용장', '기한부'], []),
    ('payment_terms', 'Payment by check within 15 days', ['수표', '15일'], []),
    ('payment_terms', 'Store credit applied', [], ['신용카드']),
    ('payment_terms', 'Credit 30 days', [], ['신용카드']),
    ('items[0].unit', 'PCS.', ['개'], []),
    ('items[0].unit', 'KGS', ['킬로'], []),
    ('items[0].unit', 'M2', ['제곱미터'], []),
    ('items[0].unit', 'm²', ['제곱미터'], []),
    ('items[0].unit', 'M3', ['세제곱'], []),
    ('items[0].unit', 'M', ['미터'], []),
    ('items[0].unit', 'MTR', ['미터'], []),
    ('items[0].unit', 'L', ['리터'], []),
    ('items[0].unit', 'Liters', ['리터'], []),
    ('items[0].unit', 'G', ['그램'], []),
    ('items[0].unit', 'PKG', ['포장|짐|꾸러미|개'], []),
    ('items[0].unit', 'PKGS', ['포장|짐|꾸러미|개'], []),
    ('items[0].unit', 'Sheets', ['장'], []),
    ('items[0].unit', 'Bottles', ['병'], []),
    ('items[0].unit', 'Hours', ['시간'], []),
    ('items[0].unit', 'hrs', ['시간'], []),
    ('items[0].unit', 'EA', ['개'], []),
    ('items[0].unit', 'Nos', ['개'], []),
    ('items[0].unit', 'Lot', ['로트|묶음|식'], []),
    ('items[0].unit', 'Cans', ['캔|통'], []),
    ('items[0].unit', 'PLTS', ['팔레트'], []),
    ('trade.payment_method', 'Wire Transfer', ['송금|이체'], []),
    ('trade.incoterms.rule', 'FOB', ['본선인도'], []),
    ('notes', 'Our plant produces 5,000 units per month.', [], ['연체']),
    ('notes', 'Please check the goods on arrival.', [], ['수표']),
    ('notes', 'Delivery will be made in two lots.', [], ['원산지']),
    ('notes', 'Made in Korea', ['원산지'], []),
    ('notes', 'Our sales manager is in charge of this order.', [], ['요금', '비용']),
    ('notes', 'Please keep the balance of the goods in stock.', [], ['잔금']),
    ('notes', 'Partial shipment not allowed. Transhipment allowed.', ['분할', '환적'], []),
    ('notes', 'Latest shipment date: 31 Dec 2026', ['선적'], []),
    ('notes', 'A late fee of 1.5% per month will be charged on overdue invoices.', ['연체'], []),
    ('notes', 'All bank charges outside Korea are for account of beneficiary.', ['은행 수수료|은행수수료'], []),
    ('notes', 'Goods remain the property of the seller until paid in full.', ['소유권'], []),
    ('notes', 'Inspection certificate issued by SGS required.', ['검사'], []),
    ('notes', 'Please send the pro forma invoice by email.', ['견적송장'], []),
    ('notes', 'Country of origin: Vietnam', ['원산지'], []),
    ('notes', 'No commercial value, for customs purposes only.', ['통관|세관|상업'], []),
    ('notes', 'Shipment within 45 days after receipt of L/C', ['45일', '신용장'], []),
    ('notes', 'Liquidated damages of 0.5% per week for late delivery', ['지체|손해'], []),
    ('notes', 'ETD Busan 12 Dec, ETA Hamburg 20 Jan', ['출항|출발', '입항|도착'], []),
    ('notes', 'The des moines office will cover it.', [], ['착선']),
    ('other_fields.remarks', 'Full set of clean on board ocean bills of lading', ['선하증권'], []),
    ('other_fields.packing', 'Export standard carton packing', ['포장'], []),
    ('other_fields.delivery_terms', 'CIF Busan (Incoterms 2020)', ['보험료'], []),
    ('other_fields.delivery_terms', 'CNF Busan', ['운임'], []),
    ('other_fields.delivery_terms', 'C&F Busan', ['운임'], []),
    ('notes', 'Capacity: 20 tons per month, 3% tolerance', [], ['연체']),
    ('notes', 'Visa support letters are available on request.', [], ['신용카드']),
    ('notes', 'We accept Visa and Mastercard.', ['신용카드'], []),
    ('notes', 'Deliver to our CMA warehouse near the OND gate.', [], ['시장접근', '벨기에']),
    ('notes', 'Please send MSDS and COA.', ['분석증명서', '물질안전'], []),
    ('instructions', 'Ship complete; no partial shipments.', ['분할선적'], []),
    ('trade.payment_method', 'TT', ['전신환 송금'], []),
    ('trade.payment_method', 'T.T.', ['전신환 송금'], []),
    ('payment_terms', 'LC at sight', ['신용장', '일람'], []),
    ('items[0].unit', '㎡', ['제곱미터'], []),
    ('items[0].unit', '㎥', ['세제곱'], []),
    ('trade.incoterms.rule', 'C&F', ['운임포함인도'], []),
    ('notes', 'Made in the Republic of Korea.', ['원산지'], []),
    ('notes', 'Made in China', ['원산지'], []),
    ('notes', 'Interest of 2% per month on unpaid amounts', ['연체'], []),
]


class Phrases(unittest.TestCase):
    def test_phrases(self):
        for path, text, must, never in CASES:
            with self.subTest(path=path, text=text):
                dt_ = "purchase_order" if text in PO_ONLY else "invoice"
                f, _ = R.field(path, text, dt_)
                got = [t["ko"] for t in R.find_terms(text, path, dt_)] + ([f["ko"]] if f["ko"] and f["method"] != "raw" else [])
                got = " ; ".join(got)
                for m in must:
                    self.assertRegex(got, m)
                for n in never:
                    self.assertNotIn(n, got)

    def test_old_incoterms_rule(self):
        for v in ("CFR", "C&F", "CNF"):
            o = R.retrieve({"doc_type": "invoice", "trade": {"incoterms": {"rule": v}}})
            self.assertIn("INC-CFR", [r["id"] for r in o["rules"]])

    def test_sight_lc_rules(self):
        ids = [r["id"] for r in R.retrieve({"doc_type": "invoice", "payment_terms": "Sight L/C"})["rules"]]
        self.assertIn("PAY-03", ids)
        self.assertIn("PAY-04", ids)


if __name__ == "__main__":
    unittest.main()
