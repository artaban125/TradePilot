"""팀 추출 스키마 v0.2 (schemas/, 커밋 01a9c4e) 기준 정답 만들기·형식 정리·검사·채점용 평탄화.

팀 공통 도구를 그대로 쓴다 (자체 변환기·스키마 사본 쓰지 않음):
  - 정답 구조·칸 순서: tools/gold_to_schema.convert
  - 형식 정리(금액 기호·퍼센트·빠진 칸): tools/normalize_extraction.normalize
  - 스키마 검사: tools/validate_json (저장소 최상위 schemas/)
이 파일이 덧붙이는 것은 학습·채점 정답용 '인쇄된 값만 남기기' 하나다 (스키마 규칙 "인쇄되지 않았으면 null"):
  - 입력은 gold_printed_v2.json (인쇄 확인을 거친 정답) → convert → 아래 보정
  - 합계 보조 칸(gross·discount·freight·tax)은 해당 줄 라벨이 인쇄된 경우만 (score.printed, 기존 채점과 같은 기준)
  - 문구 칸(notes·instructions·payment_instructions)은 score.text_printed
  - 품목 unit 은 단어 단위 인쇄 확인, tax_rate 는 품목 표에 세금 열이 있는 문서만
  - 비율은 인쇄된 자릿수대로 (README 값 규칙: 8.2% 로 인쇄 → "0.082")
  - 값이 없는 other_fields 키와, 값이 하나도 없는 bank·회사는 뺀다(null)
"""
import copy, json, re, sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]          # 저장소 최상위
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gold_to_schema  # noqa: E402
import normalize_extraction  # noqa: E402
import score  # noqa: E402

SCHEMA_VERSION = gold_to_schema.SCHEMA_VERSION      # "0.2"


def _word_printed(v, pdf_text):
    w, t = score._tokens(v or ""), score._tokens(pdf_text)
    return bool(w) and any(t[i:i + len(w)] == w for i in range(len(t) - len(w) + 1))


def printed_rate(v, pdf_text):
    """비율의 인쇄된 값: 정확한 값이 인쇄됐으면 그대로, 소수 첫째 자리로만 인쇄됐으면 그 값. 둘 다 없으면 null."""
    if v is None:
        return None
    try:
        pc = Decimal(str(v)) * 100
    except InvalidOperation:
        return None
    flat = " ".join(pdf_text.split())
    if any(c in flat for c in {f"{pc.normalize():f}%", f"{pc:.2f}%"}) or \
            (pc == pc.to_integral_value() and f"{int(pc)}%" in flat):
        return str(v)
    for mode in (ROUND_HALF_EVEN, ROUND_HALF_UP):
        r = pc.quantize(Decimal("0.1"), rounding=mode)
        if f"{r}%" in flat:
            return f"{(r / 100).normalize():f}"
    return None


def gold_v02(g_printed, pdf_text, meta):
    """gold_printed_v2.json → 스키마 v0.2 정답 (tools/gold_to_schema.convert + 인쇄된 값만)."""
    out = gold_to_schema.convert(copy.deepcopy(g_printed))
    tax_col = bool(((meta or {}).get("options") or {}).get("show_tax_column"))
    for it in out["items"]:
        if not _word_printed(it.get("unit"), pdf_text):
            it["unit"] = None
        it["tax_rate"] = printed_rate(it.get("tax_rate"), pdf_text) if tax_col else None
        if it.get("discount_rate") is None:
            it["discount_rate"] = "0.00"           # 프롬프트 규칙 "none -> 0.00" (기존 학습 정답과 같음)
    t = out["totals"]
    pr = lambda k: score.printed(f"totals.{k}", pdf_text)
    for k in ("gross", "discount_total", "freight", "tax_total"):
        if not pr(k):
            t[k] = None
    t["taxes"] = [{"label": x.get("label"), "rate": printed_rate(x.get("rate"), pdf_text), "amount": x["amount"]}
                  for x in t.get("taxes") or [] if x.get("amount")] if pr("tax_total") else []
    for k in ("notes", "instructions", "payment_instructions"):
        if k in out and not score.text_printed(out[k], pdf_text):
            out[k] = None
    for role, p in (out.get("parties") or {}).items():
        if isinstance(p, dict) and not any(v for v in p.values()):
            out["parties"][role] = None
    if isinstance(out.get("bank"), dict) and not any(out["bank"].values()):
        out["bank"] = None
    out["other_fields"] = {k: v for k, v in (out.get("other_fields") or {}).items() if v is not None}
    return out


def normalize(pred):
    """VLM 출력 → tools/normalize_extraction (형식만). 구조가 깨진 출력은 그대로 돌려준다."""
    if not isinstance(pred, dict):
        return pred
    try:
        return normalize_extraction.normalize(copy.deepcopy(pred))
    except Exception:  # noqa: BLE001 — 품목이 dict 가 아닌 경우 등: 검사에서 알리게 둔다
        return pred


_V = None


def validate(doc):
    """tools/validate_json.check 결과 (위반 목록)."""
    global _V
    import validate_json
    if _V is None:
        _V = validate_json.load_validators()
    if not isinstance(doc, dict):
        return [f"(top): JSON object 아님 ({type(doc).__name__})"]
    return validate_json.check(doc, _V)


# ---------------------------------------------------------------- 채점용 평탄화
PARTIES = normalize_extraction.PARTIES
SCALARS = {"invoice": ["doc_type", "number", "issue_date", "due_date", "currency", "payment_terms",
                       "payment_instructions", "notes"],
           "purchase_order": ["doc_type", "number", "issue_date", "delivery_date", "currency", "payment_terms",
                              "instructions", "carrier", "requested_by", "notes"]}
ITEM_KEYS = ["sku", "description", "details", "quantity", "unit", "unit_price", "discount_rate", "tax_rate",
             "line_total"]
BANK_KEYS = ["bank_name", "account_name", "account_number", "routing_number", "iban", "swift"]
MONEYISH = {"unit_price", "discount_rate", "tax_rate", "line_total", "rate", "amount"}
# v0.1 에 없던 칸 (새 칸 정확도 따로 집계)
NEW_V02 = ("items.details", "parties.issuer.tax_id", "bank.routing_number", "other_fields.order_date")


def flatten(d, dt):
    d = d if isinstance(d, dict) else {}
    f = {k: d.get(k) for k in SCALARS[dt]}
    parties = d.get("parties") if isinstance(d.get("parties"), dict) else {}
    for p in PARTIES[dt]:
        q = parties.get(p) if isinstance(parties.get(p), dict) else {}
        for k in ("name", "city", "country") + (("tax_id",) if p == "issuer" else ()):
            f[f"parties.{p}.{k}"] = q.get(k)
    t = d.get("totals") if isinstance(d.get("totals"), dict) else {}
    for k in ("gross", "discount_total", "subtotal", "freight", "tax_total", "total"):
        f[f"totals.{k}"] = t.get(k)
    b = d.get("bank") if isinstance(d.get("bank"), dict) else {}
    for k in BANK_KEYS:
        f[f"bank.{k}"] = b.get(k)
    of = d.get("other_fields") if isinstance(d.get("other_fields"), dict) else {}
    for k, v in of.items():
        f[f"other_fields.{k}"] = v
    items = [x for x in d.get("items") or [] if isinstance(x, dict)]
    taxes = [x for x in t.get("taxes") or [] if isinstance(x, dict)]
    return f, items, taxes


def norm(key, v):
    last = key.split(".")[-1]
    if key in ("bank.iban", "bank.account_number", "bank.routing_number", "parties.issuer.tax_id"):
        return re.sub(r"[\s\-]", "", str(v)).lower() if v else None
    if last == "quantity":
        return score.norm("items.quantity", v)
    if key.startswith("totals.") or last in MONEYISH:
        return score.norm("items.unit_price", v)
    return score.norm(key, v)


GROUP = [("items", "품목"), ("totals", "금액"), ("taxes", "금액"), ("parties", "당사자"), ("bank", "계좌"),
         ("other_fields", "기타 칸"), ("requested_by", "기타 칸"), ("payment_terms", "조건·문구"),
         ("payment_instructions", "조건·문구"), ("instructions", "조건·문구"), ("notes", "조건·문구"),
         ("carrier", "조건·문구")]


def group_of(key):
    for p, g in GROUP:
        if key == p or key.startswith(p + "."):
            return g
    return "기본정보"
