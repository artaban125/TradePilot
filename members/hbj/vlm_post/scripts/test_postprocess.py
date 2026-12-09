"""postprocess.py 단위 테스트 — 요건 문서 5절 표의 예시 (실제 문서 원문 대신 같은 유형의 가짜 값).

    python members/jongho/vlm_test/scripts/test_postprocess.py      # pytest 없이 실행 가능
"""
import copy, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from postprocess import fix_date, postprocess, snake  # noqa: E402

PROMPT = 'instructions: e.g. "Please send an order confirmation.", "Ship all items in one delivery."'


def base(dt="purchase_order"):
    d = {"schema_version": "0.2", "doc_type": dt, "number": "PO-1", "issue_date": "2025-04-28", "currency": "USD",
         "parties": {"issuer": {"name": "Acme Ltd", "city": "Leeds", "country": "United Kingdom"},
                     ("vendor" if dt == "purchase_order" else "bill_to"): {"name": "Beta Co", "city": "Paris",
                                                                             "country": "France"},
                     ("deliver_to" if dt == "purchase_order" else "ship_to"): None},
         "items": [{"sku": "A1", "description": "Widget", "details": None, "quantity": 2, "unit": None,
                    "unit_price": "10.00", "discount_rate": "0.00", "tax_rate": None, "line_total": "20.00",
                    "hs_code": None, "country_of_origin": None}],
         "totals": {"gross": None, "discount_total": None, "subtotal": "20.00", "freight": None, "taxes": [],
                    "tax_total": None, "total": "20.00"},
         "payment_terms": "Net 30 days", "bank": None, "notes": None, "trade": None, "other_fields": {},
         "other_text": []}
    if dt == "purchase_order":
        d |= {"delivery_date": None, "instructions": None, "carrier": None, "requested_by": None}
    else:
        d |= {"invoice_kind": None, "due_date": None, "payment_instructions": None}
    return d


def flag(res, rule, action=None, path=None):
    return [f for f in res["flags"] if f["rule"] == rule and (action is None or f["action"] == action)
            and (path is None or f["path"] == path)]


CASES = []


def case(fn):
    CASES.append(fn)
    return fn


@case
def r01_money():
    d = base()
    d["items"][0] |= {"unit_price": "$1,234.50", "line_total": "889,20"}
    d["totals"] |= {"subtotal": "1.234,56", "total": "€ 1 234,50", "discount_total": "(243.01)"}
    r = postprocess(d)["doc"]
    assert r["items"][0]["unit_price"] == "1234.50" and r["items"][0]["line_total"] == "889.20"
    assert r["totals"]["subtotal"] == "1234.56" and r["totals"]["total"] == "1234.50"
    assert r["totals"]["discount_total"] == "243.01"        # 할인 합계는 양수


@case
def r02_rate():
    d = base(); d["items"][0]["tax_rate"] = "8.25%"; d["items"][0]["discount_rate"] = "8.2%"
    r = postprocess(d)["doc"]["items"][0]
    assert r["tax_rate"] == "0.0825" and r["discount_rate"] == "0.082"


@case
def r03_month_dates():
    for s in ("25 Jun 2014", "June 25, 2014", "25-Jun-2014", "Jun 25 2014"):
        assert fix_date(s)[:2] == ("2014-06-25", "R-03"), s
    d = base(); d["issue_date"] = "25 Jun 2014"
    res = postprocess(d)
    assert res["doc"]["issue_date"] == "2014-06-25" and flag(res, "R-03", "fixed", "issue_date")


@case
def r04_numeric_dates():
    assert fix_date("2014/06/25")[:2] == ("2014-06-25", "R-04")
    assert fix_date("2014.06.25")[:2] == ("2014-06-25", "R-04")
    assert fix_date("25/06/2014")[:2] == ("2014-06-25", "R-04")
    d = base(); d["delivery_date"] = "06/10/2024"
    res = postprocess(d)
    assert res["doc"]["delivery_date"] == "06/10/2024"       # 애매하면 그대로
    assert flag(res, "R-04", "review", "delivery_date")


@case
def r15_nested_missing():
    d = base(); d["parties"]["vendor"] = {"name": "AAA CO.,LTD"}
    res = postprocess(d)
    assert res["doc"]["parties"]["vendor"] == {"name": "AAA CO.,LTD", "city": None, "country": None}
    assert flag(res, "R-15", "fixed", "parties.vendor.city")


@case
def r16_bank_alias():
    d = base("invoice"); d["bank"] = {"bank_name": "Test Bank", "account": "ACC-1", "bic": "TESTKRSE", "aba": "0123"}
    b = postprocess(d)["doc"]["bank"]
    assert b["account_number"] == "ACC-1" and b["swift"] == "TESTKRSE" and b["routing_number"] == "0123"
    assert "account" not in b and b["account_name"] is None and b["iban"] is None
    d = base("invoice"); d["bank"] = {"account_number": "X", "account": "Y"}
    res = postprocess(d)
    assert res["doc"]["bank"]["account_number"] == "X" and flag(res, "R-16", "review")


@case
def r17_other_fields():
    d = base("invoice"); d["bank"] = {"bank_name": "Test Bank", "branch": "Main BR.", "address": "1 Test Road"}
    d["other_fields"] = {"M.S.D.N Registration Number": "123", "bank_details": {"bank_name": "X"}}
    r = postprocess(d)["doc"]
    assert r["other_fields"]["bank_branch"] == "Main BR." and r["other_fields"]["bank_address"] == "1 Test Road"
    assert "branch" not in r["bank"]
    assert "msdn_registration_number" in r["other_fields"] or r["parties"]["issuer"].get("tax_id")
    assert r["other_fields"].get("bank_details_bank_name") == "X"
    assert snake("M.S.D.N Registration Number") == "msdn_registration_number"


@case
def r05_us_states():
    d = base(); d["parties"]["issuer"] = {"name": "X", "city": "Portland", "country": "OR"}      # 겹치지 않는 약자
    d["parties"]["vendor"] = {"name": "Y", "city": "Denver", "country": "CO"}                   # CO=콜롬비아와 겹침, 도시 목록 O
    d["parties"]["deliver_to"] = {"name": "Z", "city": "Bogota", "country": "CO"}                # 도시 목록 X
    res = postprocess(d); p = res["doc"]["parties"]
    assert p["issuer"]["country"] == "United States" and p["vendor"]["country"] == "United States"
    assert p["deliver_to"]["country"] == "CO" and flag(res, "R-05", "review", "parties.deliver_to.country")


@case
def r06_canada():
    d = base(); d["parties"]["issuer"] = {"name": "X", "city": "Vancouver", "country": "BC"}
    assert postprocess(d)["doc"]["parties"]["issuer"]["country"] == "Canada"


@case
def r07_country_names():
    for v, want in (("USA", "United States"), ("U.S.", "United States"), ("US", "United States"),
                    ("UK", "United Kingdom"), ("Great Britain", "United Kingdom"), ("Vietnam", "Vietnam")):
        d = base(); d["parties"]["vendor"]["country"] = v
        assert postprocess(d)["doc"]["parties"]["vendor"]["country"] == want, v


@case
def r08_spaces():
    d = base(); d["items"][0]["details"] = "  Universal fit , light   weight "
    assert postprocess(d)["doc"]["items"][0]["details"] == "Universal fit, light weight"


@case
def r21_tax_id():
    d = base("invoice"); d["other_fields"] = {"Company Registration Number": "609-00-00000"}
    res = postprocess(d)
    assert res["doc"]["parties"]["issuer"]["tax_id"] == "Company Registration Number 609-00-00000"
    assert "company_registration_number" not in res["doc"]["other_fields"]
    d = base("invoice"); d["parties"]["issuer"]["tax_id"] = "VAT GB1"; d["other_fields"] = {"ein": "12-3"}
    res = postprocess(d)
    assert res["doc"]["parties"]["issuer"]["tax_id"] == "VAT GB1" and flag(res, "R-21", "review")


@case
def r18_prompt_example():
    d = base(); d["instructions"] = "Please send an order confirmation."
    res = postprocess(d, prompt_text=PROMPT)
    assert res["doc"]["instructions"] is None
    assert flag(res, "R-18", "fixed", "instructions") and flag(res, "R-18", "review", "instructions")
    d = base(); d["instructions"] = "Please confirm this order and quote our PO number."      # 다른 문장은 유지
    assert postprocess(d, prompt_text=PROMPT)["doc"]["instructions"] == d["instructions"]


PDF = """PURCHASE ORDER   Ref. No. : PO-1   Date : 2025/04/28
Acme Ltd   Leeds   United Kingdom      To: Beta Co  Paris  France
Item  Widget   2   10.00   20.00      TOTAL 20.00
Payment terms: Net 30 days    Delivery term: FOB"""


@case
def r19_printed():
    d = base(); d["issue_date"] = "2025/04/28"
    d["trade"] = {"incoterms": {"rule": "FOB", "place": "Some Industrial Park"}}
    res = postprocess(d, pdf_text=PDF)
    assert res["doc"]["issue_date"] == "2025-04-28"                       # R-04, 원래 표기로 인쇄 확인
    assert not flag(res, "R-19", path="issue_date")
    assert flag(res, "R-19", "review", "trade.incoterms.place")          # 인쇄 안 된 FOB 장소
    d2 = base(); d2["trade"] = {"incoterms": {"rule": "FOB", "place": "Leeds"}}   # 문서에 있는 글자지만 FOB 옆이 아님
    assert flag(postprocess(d2, pdf_text=PDF), "R-19", "review", "trade.incoterms.place")
    d3 = base(); d3["trade"] = {"incoterms": {"rule": "CIF", "place": "Hanoi Airport"}}
    assert not flag(postprocess(d3, pdf_text=PDF + "\nTerms of Delivery  CIF HANOI AIRPORT"), "R-19",
                    path="trade.incoterms.place")
    assert not flag(res, "R-19", path="trade.incoterms.rule")
    assert not flag(res, "R-19", path="parties.issuer.name") and not flag(res, "R-19", path="items.0.line_total")
    assert flag(postprocess(base()), "R-19", "review", "*")              # 텍스트 레이어 없음


@case
def r20_zero_not_printed():
    d = base(); d["totals"] |= {"discount_total": "0.00", "freight": "0.00", "tax_total": "0.00"}
    res = postprocess(d, pdf_text=PDF)
    t = res["doc"]["totals"]
    assert t["discount_total"] is None and t["freight"] is None and t["tax_total"] is None
    assert len(flag(res, "R-20", "fixed")) == 3
    t2 = postprocess(d, pdf_text=PDF + "\nFreight 0.00")["doc"]["totals"]
    assert t2["freight"] == "0.00"                                       # 라벨이 있으면 그대로


@case
def r09_to_r14_checks():
    d = base("invoice"); d["items"][0]["line_total"] = "21.00"; d["totals"] |= {"subtotal": "20.00", "total": "25.00"}
    d["totals"]["taxes"] = [{"label": None, "rate": "0.1", "amount": "2.00"}]; d["totals"]["tax_total"] = "3.00"
    d["due_date"] = "2025-04-01"
    res = postprocess(d, pdf_text=PDF + " £")
    assert flag(res, "R-09", "error") and flag(res, "R-10", "error") and flag(res, "R-11", "error")
    assert flag(res, "R-12", "review", "due_date") and flag(res, "R-13", "review") and flag(res, "R-14", "review")
    assert res["doc"]["items"][0]["line_total"] == "21.00"               # [D] 는 값을 바꾸지 않음


@case
def r10_no_subtotal():
    d = base("invoice")
    it = d["items"][0]
    d["items"] = [dict(it, description="TOTAL", quantity=None, unit_price=None, line_total="300.00"),
                  dict(it, quantity=10, unit_price="10.00", line_total="100.00"),
                  dict(it, quantity=5, unit_price="40.00", line_total="200.00")]
    d["totals"] |= {"subtotal": None, "total": "300.00"}
    res = postprocess(d)
    assert flag(res, "R-10", "error", "totals.total"), "합계 줄이 품목에 섞이고 소계가 없으면 총액 검산으로 잡아야 함"
    d["items"] = d["items"][1:]
    assert not flag(postprocess(d), "R-10"), "품목 합 = 총액이면 경고 없음"
    d["totals"]["freight"] = "15.00"; d["totals"]["total"] = "315.00"
    assert not flag(postprocess(d), "R-10"), "운송비 포함"
    d["totals"] |= {"discount_total": "30.00", "total": "285.00"}
    assert not flag(postprocess(d), "R-10"), "문서 할인이 있으면 건너뜀"


@case
def r10_subtotal_after_discount():
    """품목 금액이 할인 전이고 할인을 소계 아래에서 빼는 문서 (12-07 할 일 2, P02_us_erp_0005 꼴)"""
    d = base()
    d["items"][0] |= {"quantity": 2, "unit_price": "50.00", "line_total": "100.00"}
    d["totals"] |= {"gross": "100.00", "discount_total": "-10.00", "subtotal": "90.00", "total": "90.00"}
    assert not flag(postprocess(copy.deepcopy(d)), "R-10", path="totals.subtotal")
    d["totals"]["subtotal"] = d["totals"]["total"] = "85.00"                # gross − 할인 ≠ 소계 → 경고
    assert flag(postprocess(copy.deepcopy(d)), "R-10", path="totals.subtotal")
    d["totals"] |= {"gross": None, "subtotal": "90.00", "total": "90.00"}  # gross 없으면 지금처럼 경고
    assert flag(postprocess(copy.deepcopy(d)), "R-10", path="totals.subtotal")
    d["totals"] |= {"gross": "100.00", "discount_total": None, "subtotal": "90.00"}   # 할인 없음 → 경고
    assert flag(postprocess(copy.deepcopy(d)), "R-10", path="totals.subtotal")


@case
def r22_key_synonyms():
    d = base("invoice")
    d["other_fields"] = {"Name of Authorized Signatory": "J. DOE", "letter_of_credit_no": "LC-0001",
                         "terms_of_delivery": "FOB", "approved_by": "K. LEE", "bl_no": "B-1", "bl_number": "B-2"}
    res = postprocess(d)
    of = res["doc"]["other_fields"]
    assert of["signed_by"] == "J. DOE" and of["lc_number"] == "LC-0001" and of["delivery_terms"] == "FOB"
    assert of["approved_by"] == "K. LEE"                                     # 승인자는 서명자로 바꾸지 않음
    assert of["bl_no"] == "B-1" and of["bl_number"] == "B-2"                 # 정해 둔 키가 이미 있으면 덮어쓰지 않음
    assert flag(res, "R-22", "fixed", "other_fields.name_of_authorized_signatory")   # R-17 snake_case 다음에 적용
    assert not flag(res, "R-22", path="other_fields.bl_no")
    assert list(of)[:2] == ["lc_number", "delivery_terms"]                   # 바꾼 키는 제자리 유지


@case
def r22_table_matches_knlee():
    ks = Path(__file__).resolve().parents[3] / "knlee" / "vlm_ft" / "key_synonyms.py"
    if not ks.exists():
        return
    import importlib.util
    spec = importlib.util.spec_from_file_location("key_synonyms", ks); m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    from postprocess import KEY_SYNONYMS
    assert m.SYNONYMS == KEY_SYNONYMS, "key_synonyms.py 의 SYNONYMS 와 표가 다름"


@case
def gold_unchanged():
    d = base("invoice")
    res = postprocess(copy.deepcopy(d), pdf_text=PDF)
    assert res["doc"] == d, "이미 맞는 형식은 바뀌면 안 됨"
    assert not [f for f in res["flags"] if f["action"] == "fixed"]


@case
def r23_notes_to_instructions():
    """할 일 4: 시연 발주서 PO-GBR-24-0457 처럼 SPECIAL INSTRUCTIONS 제목 아래 글이 notes 에 들어간 경우."""
    txt = "Please pack each bicycle individually and mark the PO number on every carton. Send photos before shipment."
    pdf = ("Subtotal\n20,995.00\nSPECIAL INSTRUCTIONS\nPlease pack each bicycle individually and mark the PO number on"
           " every carton. Send photos before\nshipment.\nAuthorized by: M. Weber")
    d = base(); d["notes"] = txt
    res = postprocess(copy.deepcopy(d), pdf_text=pdf)
    assert res["doc"]["instructions"] == txt and res["doc"]["notes"] is None, res["doc"]
    assert flag(res, "R-23", "fixed", "instructions") and flag(res, "R-23", "fixed", "notes")
    same_line = "Delivery Instructions: " + txt                     # 제목과 글이 한 줄
    assert postprocess(copy.deepcopy(d), pdf_text=same_line)["doc"]["instructions"] == txt
    # 그대로 두는 경우: 제목이 비고·문장 / 송장 / 이미 instructions 있음 / PDF 글자 없음(스캔)
    cond = "Goods subject to inspection on arrival."                # 합성 발주서 P07 정답: 조건 문장은 notes 로 둠
    r = postprocess(base() | {"notes": cond}, pdf_text="Special Instructions: " + cond)
    assert r["doc"]["notes"] == cond and not flag(r, "R-23"), r["doc"].get("instructions")
    for pdf_x, dd in (("NOTES\n" + txt, d), ("Please follow these instructions\n" + txt, d),
                      ("SPECIAL INSTRUCTIONS\n" + txt, d | {"instructions": "Ship in one lot."}),
                      ("SPECIAL INSTRUCTIONS\n" + txt, base("invoice") | {"notes": txt}), (None, d)):
        r = postprocess(copy.deepcopy(dd), pdf_text=pdf_x)
        assert r["doc"]["notes"] == txt and not flag(r, "R-23"), (pdf_x, r["doc"].get("instructions"))


@case
def r24_po_roles_swapped():
    """할 일 5: 처음 보는 양식 P03 (왼쪽 Vendor 칸, 오른쪽 Buyer 칸, 머리말 없음) 에서 발행처·공급사가 바뀜."""
    d = base()
    d["parties"]["issuer"] = {"name": "Redwood Cosmetics Corp.", "city": "Austin", "country": "United States"}
    d["parties"]["vendor"] = {"name": "Thamesbridge Electric Ltd", "city": "Leeds", "country": "United Kingdom"}
    pdf = "PURCHASE ORDER\nPO No.: PO-1\nSupplier\nRedwood Cosmetics Corp.\nAustin, United States\nBuyer\nThamesbridge Electric Ltd\nLeeds"
    r = postprocess(copy.deepcopy(d), pdf_text=pdf)
    assert r["doc"]["parties"]["issuer"]["name"] == "Thamesbridge Electric Ltd", r["doc"]["parties"]
    assert r["doc"]["parties"]["vendor"]["city"] == "Austin" and not flag(r, "R-24", "review")
    # 스캔(글자 없음): 배송지가 공급사와 같은 회사면 바꾸고 review
    d2 = copy.deepcopy(d); d2["parties"]["deliver_to"] = {"name": "Thamesbridge Logistics Center", "city": "Leeds",
                                                          "country": "United Kingdom"}
    r2 = postprocess(d2)
    assert r2["doc"]["parties"]["issuer"]["name"] == "Thamesbridge Electric Ltd" and flag(r2, "R-24", "review")
    # 그대로 두는 경우: 제목이 맞음 / 배송지가 발행처 쪽 / 송장
    ok = "Buyer\nRedwood Cosmetics Corp.\nVendor\nThamesbridge Electric Ltd"
    assert not flag(postprocess(copy.deepcopy(d), pdf_text=ok), "R-24")
    d3 = copy.deepcopy(d); d3["parties"]["deliver_to"] = {"name": "Redwood Warehouse", "city": None, "country": None}
    assert not flag(postprocess(d3), "R-24")
    inv = base("invoice"); inv["parties"]["ship_to"] = {"name": "Beta Co Depot", "city": None, "country": None}
    assert not flag(postprocess(inv), "R-24")

@case
def r10_extra_charges():
    """스키마에 칸이 없는 부가 비용(보험료·수수료·공제 등) 때문에 총액 오류가 잘못 나지 않게 (12-09, 한병준)"""
    def inv():
        d = base("invoice")
        d["items"][0] |= {"quantity": 2, "unit_price": "500.00", "line_total": "1000.00"}
        d["totals"] |= {"subtotal": "1000.00", "freight": "50.00", "total": "1062.50"}
        return d
    d = inv()
    assert flag(postprocess(copy.deepcopy(d)), "R-10", "error", "totals.total"), "설명할 것이 없으면 지금처럼 오류"
    d["other_fields"] = {"insurance": "USD 12.50"}                               # ① other_fields
    r = postprocess(copy.deepcopy(d))
    assert not flag(r, "R-10", "error") and flag(r, "R-10", "note", "totals.total")
    d["other_fields"] = {"insurance": "110% of invoice value"}                  # 문장은 금액이 아님
    assert flag(postprocess(copy.deepcopy(d)), "R-10", "error", "totals.total")
    d["other_fields"] = {"insurance": "12.40"}                                  # 정확히 맞지 않으면 오류
    assert flag(postprocess(copy.deepcopy(d)), "R-10", "error", "totals.total")

    text = "Widget 2 500.00 1,000.00\nSubtotal 1,000.00\nOcean Freight 50.00\nMarine Insurance 12.50\nTOTAL USD 1,062.50"
    d = inv()                                                                   # ② PDF 글자 (VLM 이 줄을 버림)
    r = postprocess(copy.deepcopy(d), pdf_text=text)
    assert not flag(r, "R-10", "error") and flag(r, "R-10", "note", "totals.total")
    d["totals"]["total"] = "1072.50"                                           # 총액을 바꾸면 여전히 오류
    assert flag(postprocess(copy.deepcopy(d), pdf_text=text.replace("1,062.50", "1,072.50")), "R-10", "error")
    assert flag(postprocess(copy.deepcopy(d), pdf_text=text), "R-10", "error"), "인쇄된 총액 줄을 못 찾으면 쓰지 않음"

    d = inv(); d["totals"]["total"] = "750.00"                                  # 공제 줄은 빼기
    text = "Subtotal 1,000.00\nFreight 50.00\nLess: 30% Deposit Received 300.00\nBALANCE DUE 750.00"
    r = postprocess(copy.deepcopy(d), pdf_text=text)
    assert not flag(r, "R-10", "error") and flag(r, "R-10", "note")
    assert flag(postprocess(copy.deepcopy(d), pdf_text=text.replace("Less: 30% Deposit Received", "Handling")),
                "R-10", "error"), "더하는 줄로 읽히면 맞지 않음"


@case
def deterministic_and_fast():
    d = base("invoice"); d["parties"]["bill_to"]["country"] = "WA"
    t0 = time.perf_counter(); a = postprocess(d, pdf_text=PDF * 20, prompt_text=PROMPT)
    ms = (time.perf_counter() - t0) * 1000
    assert a == postprocess(d, pdf_text=PDF * 20, prompt_text=PROMPT)
    assert ms < 50, f"{ms:.1f}ms"


if __name__ == "__main__":
    bad = 0
    for fn in CASES:
        try:
            fn(); print(f"PASS {fn.__name__}")
        except AssertionError as e:
            bad += 1; print(f"FAIL {fn.__name__}: {e}")
    print(f"{len(CASES) - bad}/{len(CASES)} passed")
    sys.exit(1 if bad else 0)
