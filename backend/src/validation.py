"""[3] 데이터 검증 (W-06): 김종호 님 후처리기(R-01~R-22, members/jongho/vlm_test/scripts/postprocess.py)를 그대로 부르고,
화면이 쓰는 '확인 필요' 목록과 핵심 기한(D-day·추정 기한)을 덧붙인다. 값은 바꾸지 않는다.

반환 {"doc": 후처리된 추출 JSON, "flags": 후처리 경고, "issues": [...], "key_date": {...}}
"""
from __future__ import annotations

import datetime as dt
import re
import sys
from decimal import Decimal, InvalidOperation

import extraction
import guard
from config import ROOT

_PP = str(ROOT / "members/jongho/vlm_test/scripts")
if _PP not in sys.path:
    sys.path.insert(0, _PP)
from postprocess import postprocess  # noqa: E402

NUM = re.compile(r"=\s*(-?[\d.]+)")
NET = re.compile(r"\bnet\s*(\d{1,3})\b", re.I)

# 후처리 경고 → 화면 '확인 필요' 문구 (UX 정의서 R3). path 별로 고름
TITLES = {
    ("R-10", "totals.total"): "총액이 맞지 않아요",
    ("R-10", "totals.subtotal"): "소계가 품목 금액 합과 달라요",
    ("R-09", None): "품목 금액이 수량×단가와 달라요",
    ("R-11", None): "세금 합계가 세금 줄의 합과 달라요",
    ("R-12", None): "기한이 발행일보다 빨라요",
    ("R-13", None): "결제 조건과 결제 기한이 서로 맞지 않아요",
    ("R-14", None): "통화가 문서의 기호와 달라요",
    ("V-03", None): "할인 전 합계가 품목 금액·소계와 맞지 않아요",
    ("V-05", None): "세율과 세금 금액이 맞지 않아요",
    ("R-24", None): "구매자와 공급사를 바꿔 읽었어요",
}


def _title(rule: str, path: str) -> str | None:
    return TITLES.get((rule, path)) or TITLES.get((rule, None))


def _money(v) -> str:
    try:
        return f"{float(v):,.2f}"
    except (TypeError, ValueError):
        return str(v)


def _date_ko(v) -> str:
    d = _iso(v)
    return f"{d.year}년 {d.month}월 {d.day}일" if d else str(v)


def _message(rule: str, path: str, vals: dict | None, doc: dict) -> str | None:
    """화면 문구 (UX 정의서 R3: 무엇이 다른지 + 무엇을 하면 되는지). 원래 계산 문장은 detail 에 남긴다."""
    cur = doc.get("currency") or ""
    if vals and rule == "R-10" and path == "totals.total":
        # 발주서에서 우리 회사는 대금을 받는 쪽이라 '송금' 이 아니다 (12-08 적절성 평가 d22)
        then = "주문을 확정하기 전에 발주처에 정확한 금액을 확인하세요." if doc.get("doc_type") == "purchase_order"             else "송금하기 전에 거래처에 정확한 금액을 확인하세요."
        return f"품목·운송비·세금을 더하면 {_money(vals['computed'])} {cur}인데 문서에는 {_money(vals['document'])} {cur}로 적혀 있어요. " + then
    if vals and rule == "V-03":
        return (f"계산하면 {_money(vals['computed'])} {cur}인데 문서에는 {_money(vals['document'])} {cur}로 적혀 있어요. "
                "할인 전 합계·할인·소계를 거래처에 확인하세요.")
    if vals and rule in ("R-09", "R-10", "R-11"):
        return f"계산하면 {_money(vals['computed'])} {cur}인데 문서에는 {_money(vals['document'])} {cur}로 적혀 있어요. 거래처에 확인하세요."
    if rule == "R-24":
        return "스캔 문서라 글자로 확인하지 못해, 배송지를 보고 발주한 회사와 공급사를 서로 바꿨어요. 원본에서 두 회사가 맞는지 확인하세요."
    if rule == "V-05":
        return "문서에 적힌 세율로 계산한 세금이 문서의 세금 금액과 달라요. 세율과 세금을 거래처에 확인하세요."
    if rule == "R-13":
        return (f"결제 조건은 {doc.get('payment_terms')}인데 문서의 결제 기한은 {_date_ko(doc.get('due_date'))}이에요. "
                "어느 쪽이 맞는지 거래처에 확인하세요.")
    return None


def _iso(v):
    try:
        return dt.date.fromisoformat(str(v))
    except (TypeError, ValueError):
        return None


def key_date(doc: dict, today: dt.date) -> dict:
    """요약에 보이는 핵심 날짜: 송장 = 결제 기한(없으면 Net N 으로 추정), 발주서 = 최종 선적일(없으면 납기일)."""
    is_po = doc.get("doc_type") == "purchase_order"
    est, basis = False, None
    if is_po:
        tr = doc.get("trade") or {}
        kind, v = ("latest_shipment_date", tr.get("latest_shipment_date")) if tr.get("latest_shipment_date") else ("delivery_date", doc.get("delivery_date"))
        label = "최종 선적일" if kind == "latest_shipment_date" else "납기일"
    else:
        kind, label, v = "due_date", "결제 기한", doc.get("due_date")
        m = NET.search(str(doc.get("payment_terms") or ""))
        iss = _iso(doc.get("issue_date"))
        if not v and m and iss:
            v, est, basis = (iss + dt.timedelta(days=int(m.group(1)))).isoformat(), True, f"Net {m.group(1)}"
    d = _iso(v)
    return {"kind": kind, "label": label, "value": v, "estimated": est, "basis": basis,
            "d_day": (d - today).days if d else None}


def _dec(v):
    try:
        return Decimal(str(v)) if v not in (None, "") else None
    except InvalidOperation:
        return None


TOL = Decimal("0.01")


def fix_discounted_subtotal(d: dict) -> dict | None:
    """할인 전 금액이 소계(subtotal) 칸에 들어간 것을 바로잡는다. 고쳤으면 기록(flag), 아니면 None.

    스키마는 gross = 할인 전 합계, subtotal = 할인 뒤 물건값이다. 송장에 'Subtotal 12,814.65 / Discount -243.01'처럼
    할인 전 금액이 Subtotal 로 찍혀 있으면 VLM 이 그 값을 subtotal 에 넣고 gross 는 비운다. 그러면 검산(R-10)이
    소계와 총액을 둘 다 틀렸다고 본다. 품목 금액의 합이 '소계 − 할인'과 맞을 때만 옮긴다 (총액은 보지 않으므로
    총액이 정말 틀린 문서의 경고는 그대로 남는다)."""
    t = d.get("totals")
    if not isinstance(t, dict) or _dec(t.get("gross")) is not None:
        return None
    sub, disc = _dec(t.get("subtotal")), _dec(t.get("discount_total"))
    lts = [_dec(x.get("line_total")) for x in d.get("items") or [] if isinstance(x, dict)]
    if sub is None or not disc or not lts or None in lts:
        return None
    disc = abs(disc)
    if abs(sum(lts) - sub) <= TOL or abs(sum(lts) - (sub - disc)) > TOL:
        return None
    t["gross"], t["subtotal"] = t["subtotal"], str(sub - disc)
    return {"rule": "V-02", "path": "totals.subtotal", "action": "fixed", "before": str(sub), "after": t["subtotal"],
            "reason": f"할인 전 금액({sub})을 할인 전 합계(gross)로 옮기고, 소계는 할인({disc})을 뺀 값으로 고침"}


def check_gross(d: dict) -> list[dict]:
    """할인 전 합계(gross)가 들어간 검산. 후처리기는 gross 를 보지 않고, 소계가 없고 할인이 있으면 총액 검산도 건너뛴다.
    그래서 할인 전 합계나 총액이 틀리게 찍혀도 경고가 없었다 (12-04 금액 검산 평가 세트에서 찾음).
      V-03  할인 전 합계 − 할인 ≠ 소계, 또는 할인 전 합계 ≠ 품목 금액의 합 (할인 전 금액 합과도 다를 때)
      R-10  소계가 없을 때: 할인 전 합계 − 할인 + 운송비 + 세금 ≠ 총액 (후처리기의 총액 검산과 같은 이름)"""
    t = d.get("totals") if isinstance(d.get("totals"), dict) else {}
    gross, sub, disc, tot = _dec(t.get("gross")), _dec(t.get("subtotal")), _dec(t.get("discount_total")), _dec(t.get("total"))
    disc = abs(disc or 0)
    out = items_without_amounts(d, t, disc, tot) if gross is None and sub is None else []
    if gross is None:
        return out
    if sub is not None and disc and abs(gross - disc - sub) > TOL:
        out.append({"rule": "V-03", "path": "totals.gross", "action": "error",
                    "reason": f"할인 전 합계 − 할인 = {gross - disc}, 소계 = {sub}"})
    items = [x for x in d.get("items") or [] if isinstance(x, dict)]
    lts = [_dec(x.get("line_total")) for x in items]
    if items and None not in lts:
        before = [(_dec(x.get("quantity")), _dec(x.get("unit_price"))) for x in items]
        sums = [sum(lts)] + ([sum(q * p for q, p in before)] if all(q is not None and p is not None for q, p in before) else [])
        if all(abs(s - gross) > TOL for s in sums):
            out.append({"rule": "V-03", "path": "totals.gross", "action": "error",
                        "reason": f"품목 금액 합계 = {sum(lts)}, 할인 전 합계 = {gross}"})
    if sub is None and tot is not None:
        calc = gross - disc + (_dec(t.get("freight")) or 0) + _tax(t)
        if abs(calc - tot) > TOL:
            out.append({"rule": "R-10", "path": "totals.total", "action": "error",
                        "reason": f"할인 전 합계−할인+운송비+세금 = {calc}, 문서 총액 = {tot}"})
    return out


def _tax(t: dict):
    taxes = [_dec(x.get("amount")) for x in t.get("taxes") or [] if isinstance(x, dict)]
    tax = _dec(t.get("tax_total"))
    return tax if tax is not None else sum(x for x in taxes if x is not None)


def items_without_amounts(d: dict, t: dict, disc, tot) -> list[dict]:
    """품목 금액이 모두 비어 있고 소계도 없으면 검산할 것이 없어 경고가 사라진다. 그럴 때 수량 × 단가로 총액을 다시 본다.
    (12-04 금액 검산 평가: 처음 보는 양식을 스캔으로 읽은 VLM 이 품목 금액 4줄을 모두 빼먹어, 수량을 바꾼 것을 놓침)"""
    items = [x for x in d.get("items") or [] if isinstance(x, dict)]
    if not items or tot is None or any(_dec(x.get("line_total")) is not None for x in items):
        return []
    parts = [(_dec(x.get("quantity")), _dec(x.get("unit_price")), _dec(x.get("discount_rate")) or 0) for x in items]
    if any(q is None or p is None for q, p, _ in parts):
        return []
    calc = sum((q * p * (1 - r)).quantize(Decimal("0.01")) for q, p, r in parts) - disc + (_dec(t.get("freight")) or 0) + _tax(t)
    if abs(calc - tot) <= TOL:
        return []
    return [{"rule": "R-10", "path": "totals.total", "action": "error",
             "reason": f"품목 금액이 없어 수량×단가로 계산: 품목+운송비+세금−할인 = {calc}, 문서 총액 = {tot}"}]


TAX_WORD = r"(?<![a-z])(?:vat|tax|gst|hst|pst|qst|[cis]gst|mwst|ust|iva|tva|btw|moms|igv|ppn|sst)|부가세|부가가치세|세금|세율|消費税|税"


def _rate_printed(rate: Decimal, pdf_text: str | None, label: str | None = None) -> bool:
    """세율이 PDF 글자에 세금 이름 가까이(앞 40자, 뒤 20자) % 로 인쇄되어 있는가 (VAT 15%, Tax 8.25 %, MwSt 19,0%).
    세금과 상관없는 % 는 세지 않는다: 시연 송장의 'A 15% restocking fee'를 VLM 이 세율로 가져왔다."""
    if not pdf_text:
        return False
    flat = re.sub(r"\s+%", "%", " ".join(pdf_text.split()))
    pc = rate * 100
    forms = {f"{pc.normalize():f}", f"{pc:.1f}", f"{pc:.2f}"} | ({f"{int(pc)}"} if pc == pc.to_integral_value() else set())
    forms |= {x.replace(".", ",") for x in forms}
    word = re.compile(TAX_WORD + (("|" + re.escape(label)) if label and label.strip() else ""), re.I)
    for x in forms:
        for m in re.finditer(r"(?<![\d.,])" + re.escape(x) + "%", flat):
            if word.search(flat[max(0, m.start() - 40): m.end() + 20]):
                return True
    return False


def check_tax_rate(d: dict, pdf_text: str | None) -> list[dict]:
    """세금 줄의 세율 × 과세 금액 = 세금 인지 (V-05). 과세 금액은 문서마다 달라 후보 중 하나라도 맞으면 통과.
    시연 송장에는 세율이 인쇄되어 있지 않은데 VLM 이 PDF 에서는 15%, 스캔에서는 0% 를 지어냈다 (12-04 스캔·사진 시험).
      - 금액과 맞지 않고 PDF 글자에 그 세율이 인쇄되어 있으면 → 문서가 틀림, 확인 필요(review)
      - 인쇄 확인이 안 되면(PDF 에 없음, 스캔·사진) → 지어낸 값으로 보고 세율을 비움(fixed)"""
    t = d.get("totals") if isinstance(d.get("totals"), dict) else {}
    taxes = [x for x in t.get("taxes") or [] if isinstance(x, dict)]
    if not taxes:
        return []
    g, disc, sub, fr, tot = (_dec(t.get(k)) for k in ("gross", "discount_total", "subtotal", "freight", "total"))
    tax = _tax(t)
    lts = [_dec(x.get("line_total")) for x in d.get("items") or [] if isinstance(x, dict)]
    bases = {b for b in (sub, g, (g - abs(disc)) if g is not None and disc else None,
                         sum(lts) if lts and None not in lts else None,
                         (tot - tax) if tot is not None else None, (tot - tax - fr) if tot is not None and fr else None) if b}
    bases |= {b + fr for b in list(bases) if fr}
    out = []
    for i, x in enumerate(taxes):
        rate, amt = _dec(x.get("rate")), _dec(x.get("amount"))
        if rate is None or amt is None or not bases:
            continue
        if any(abs(rate * b - amt) <= b * Decimal("0.0006") + TOL for b in bases):
            continue
        path = f"totals.taxes[{i}].rate"
        reason = f"세율 {rate} × 과세 금액이 세금 {amt} 과 맞지 않음 (가능한 과세 금액 {', '.join(str(b) for b in sorted(bases))})"
        if _rate_printed(rate, pdf_text, x.get("label")):
            out.append({"rule": "V-05", "path": path, "action": "review", "reason": reason})
        else:
            x["rate"] = None
            out.append({"rule": "V-05", "path": path, "action": "fixed", "before": str(rate), "after": None,
                        "reason": reason + ", 문서에 인쇄된 세율도 없어 비움"})
    return out


def validate(doc: dict, pdf_text: str | None, today: dt.date, repaired: str | None = None) -> dict:
    """repaired: VLM 출력 JSON 을 고쳐 읽었을 때의 설명 (extraction.extract). 있으면 V-04 로 알린다."""
    out = postprocess(doc, pdf_text=pdf_text, prompt_text=extraction.prompt_text())
    fixed = fix_discounted_subtotal(out["doc"])
    if fixed:                                  # 고친 값으로 검산을 다시 한다
        out = postprocess(out["doc"], pdf_text=pdf_text, prompt_text=extraction.prompt_text())
        # 새 소계는 계산한 값이라 PDF 에 인쇄되어 있지 않다. '문서에서 찾을 수 없는 값'(R-19)으로 보지 않는다
        out["flags"] = [f for f in out["flags"] if (f.get("rule"), f.get("path")) != ("R-19", "totals.subtotal")]
        out["flags"].insert(0, fixed)
    have = {(f.get("rule"), f.get("path")) for f in out["flags"]}
    out["flags"] += [f for f in check_gross(out["doc"]) if (f["rule"], f["path"]) not in have]
    rate = check_tax_rate(out["doc"], pdf_text)
    gone = {f["path"] for f in rate if f["action"] == "fixed"}       # 비운 칸의 다른 경고(R-19 등)는 뺀다
    out["flags"] = [f for f in out["flags"] if f.get("path") not in gone] + rate
    d, flags = out["doc"], out["flags"]
    issues = []
    for f in flags:
        if f.get("action") not in ("error", "review") or f.get("path") in (None, "*"):
            continue      # 고친 것(fixed)과 문서 전체 경고(R-19 인쇄 확인 불가 등)는 배너에 올리지 않음
        title = _title(f["rule"], f["path"])
        if not title:
            continue
        nums = NUM.findall(f.get("reason") or "")
        iss = {"id": f"{f['rule']}:{f['path']}", "rule": f["rule"], "severity": "error" if f["action"] == "error" else "warning",
               "title": title, "message": f.get("reason") or "", "detail": f.get("reason") or "", "fields": [f["path"]]}
        if f["rule"] in ("R-09", "R-10", "R-11", "V-03") and len(nums) >= 2:
            iss["values"] = {"computed": nums[0], "document": nums[-1]}
        iss["message"] = _message(f["rule"], f["path"], iss.get("values"), d) or iss["message"]
        if f["rule"] == "R-13":
            iss["fields"] = ["payment_terms", "due_date"]
        issues.append(iss)
    # 송장인데 결제 기한이 없으면 (후처리기는 빈 칸을 오류로 보지 않으므로 화면용으로 추가)
    kd = key_date(d, today)
    if d.get("doc_type") == "invoice" and not d.get("due_date") and not guard.paid(d):   # 이미 결제된 송장은 기한이 필요 없음
        msg = f"결제 조건({kd['basis']})으로 계산하면 {_date_ko(kd['value'])}이에요. 거래처에 기한을 확인하세요." if kd["estimated"] else "결제 조건으로도 기한을 계산할 수 없어요. 거래처에 확인하세요."
        issues.append({"id": "V-01:due_date", "rule": "V-01", "severity": "warning", "title": "결제 기한이 문서에 없어요",
                       "message": msg, "fields": ["due_date"]})
    # 스캔·사진 발주서에서 최종 선적일·납기일이 둘 다 비었으면 (12-04 한병준 6번: 'Latest Shipment' 는 학습에 없던 라벨이라
    # 스캔에서 날짜를 통째로 빠뜨린다. 글자가 있는 PDF 는 문서에 정말 없는 것이므로 알리지 않는다)
    if d.get("doc_type") == "purchase_order" and not pdf_text and not d.get("delivery_date") \
            and not (d.get("trade") or {}).get("latest_shipment_date"):
        # 12-09 적절성 평가 n13·n14·n22: 원문에 날짜가 정말 없는 문서도 많다. '못 읽었다'고만 하면 해설이 '발주처는 날짜를
        # 확인해 주세요'로 옮겨 헷갈렸다. 원본 확인과 발주처 문의를 한 줄로 (같은 뜻의 MIS-04 할 일은 checklist 에서 뺀다)
        issues.append({"id": "V-06:delivery_date", "rule": "V-06", "severity": "warning", "title": "선적일·납기일을 찾지 못했어요",
                       "message": "문서에서 최종 선적일(Latest Shipment)이나 납기일을 찾지 못했어요. 원본에 날짜가 없으면 발주처에 희망 납기를 확인하세요.",
                       "fields": ["delivery_date", "trade.latest_shipment_date"]})
    bad_text = guard.suspicious_paths(d)
    if bad_text:
        # 비고·요청 사항에 시스템에 보내는 듯한 지시 문구 (TC-09). 해설·할 일에는 쓰지 않는다 (guard.py)
        issues.append({"id": "V-07:" + ",".join(bad_text), "rule": "V-07", "severity": "warning", "title": "문서에 이상한 지시 문구가 있어요",
                       "message": "비고나 요청 사항에 프로그램에 내리는 듯한 지시(예: 이전 지시를 무시하라)가 적혀 있어요. 이 문구는 해설과 할 일에 반영하지 않았어요. "
                                  "원본의 금액·결제 조건을 직접 확인하고, 거래처가 보낸 문서가 맞는지 확인하세요.",
                       "fields": bad_text})
    if repaired:
        # VLM 출력이 끝에서 잘려 고쳐 읽음 → 문서 끝부분(요청 사항, 기타 항목 등) 값이 빠졌을 수 있다
        flags.append({"rule": "V-04", "path": "*", "action": "review", "reason": f"VLM 출력 JSON 복구: {repaired}"})
        issues.append({"id": "V-04:*", "rule": "V-04", "severity": "warning", "title": "문서를 끝까지 읽지 못했을 수 있어요",
                       "message": "읽은 결과의 끝부분이 잘려 있어 고쳐 읽었어요. 문서 아래쪽 내용(요청 사항, 기타 항목 등)이 빠졌을 수 있으니 원본과 비교해 확인하세요.",
                       "detail": f"VLM 출력 JSON 복구: {repaired}", "fields": []})
    issues.sort(key=lambda x: x["severity"] != "error")
    return {"doc": d, "flags": flags, "issues": issues, "key_date": kd}
