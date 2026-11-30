"""TradePilot 추출 스키마 v0.1 (schemas/, 커밋 6b7fa60) 형식의 정답 만들기·평탄화·형식 검사.

정답 구조는 팀 변환 도구 tools/gold_to_schema.py 의 convert() 와 같다 (칸 이름·순서·other_fields 규칙).
다른 점은 하나: 학습·채점 정답이므로 **문서에 인쇄된 값만** 남기고 나머지는 null 로 둔다 (스키마 규칙 "없는 값은 null").
  - 입력은 gold_printed_v2.json (인쇄 확인을 거친 정답)
  - 합계 보조 칸(gross·discount·freight·tax)은 해당 줄 라벨이 인쇄된 경우만 (score.printed, 기존 채점과 같은 기준)
  - 문구 칸(notes·instructions·payment_instructions)은 score.text_printed 기준
  - 품목 unit 은 단어 단위로 인쇄 확인 ("EA" 가 다른 단어 안에 섞여 잡히지 않게)
  - 품목 tax_rate 는 품목 표에 세금 열이 있는 문서(meta.options.show_tax_column)만
"""
import json, re
from pathlib import Path

import score

SCHEMA_VERSION = "0.1"
SCHEMA_DIR = Path(__file__).resolve().parents[1] / "schemas_v0_1"   # origin/main schemas/ 사본 (6b7fa60)


def _word_printed(v, pdf_text):
    if not v:
        return False
    w = score._tokens(v)
    t = score._tokens(pdf_text)
    return bool(w) and any(t[i:i + len(w)] == w for i in range(len(t) - len(w) + 1))


def to_v01(g, pdf_text, meta):
    """gold_printed(_v2).json → 스키마 v0.1 JSON (인쇄되지 않은 값은 null)."""
    dt = g["doc_type"]
    P = g.get("parties") or {}
    dates, refs, extra = g.get("dates") or {}, g.get("refs") or {}, g.get("extra") or {}
    opts = (meta or {}).get("options") or {}
    tax_col = bool(opts.get("show_tax_column"))

    def party(p):
        if not p or not p.get("name"):
            return None
        a = p.get("address") or {}
        return {"name": p.get("name"), "city": a.get("city"), "country": a.get("country")}

    def text(v):
        return v if score.text_printed(v, pdf_text) else None

    def item(i):
        return {"sku": i.get("sku"), "description": i.get("description"), "quantity": i.get("quantity"),
                "unit": i.get("unit") if _word_printed(i.get("unit"), pdf_text) else None,
                "unit_price": i.get("unit_price"),
                "discount_rate": i.get("discount_rate") if i.get("discount_rate") is not None else "0.00",
                "tax_rate": i.get("tax_rate") if tax_col else None,
                "line_total": i.get("line_total"), "hs_code": None, "country_of_origin": None}

    t = g.get("totals") or {}
    pr = lambda k: score.printed(f"totals.{k}", pdf_text)
    taxes = [{"label": x.get("label"), "rate": x.get("rate"), "amount": x.get("amount")}
             for x in t.get("taxes") or [] if x.get("amount")] if pr("tax_total") else []
    totals = {"gross": t.get("gross") if pr("gross") else None,
              "discount_total": t.get("discount_total") if pr("discount_total") else None,
              "subtotal": t.get("subtotal"), "freight": t.get("freight") if pr("freight") else None,
              "taxes": taxes, "tax_total": t.get("tax_total") if pr("tax_total") else None, "total": t.get("total")}
    out = {"schema_version": SCHEMA_VERSION, "doc_type": dt, "number": g.get("number"),
           "issue_date": g.get("issue_date"), "currency": g.get("currency"),
           "items": [item(i) for i in g.get("items") or []], "totals": totals,
           "payment_terms": extra.get("payment_terms"), "notes": text(g.get("notes") or extra.get("notes")),
           "trade": None}
    used = set()
    if dt == "invoice":
        b = (P.get("issuer") or {}).get("bank") or {}
        bank = {"bank_name": b.get("bank_name"), "account_name": None, "account_number": b.get("account_number"),
                "iban": b.get("iban"), "swift": b.get("bic") or b.get("swift")}
        out |= {"invoice_kind": None,
                "parties": {"issuer": party(P.get("issuer")), "bill_to": party(P.get("bill_to")),
                            "ship_to": party(P.get("ship_to"))},
                "due_date": dates.get("due_date"),
                "payment_instructions": text(extra.get("payment_instructions")),
                "bank": bank if any(bank.values()) else None}
    else:
        out |= {"parties": {"issuer": party(P.get("issuer")), "vendor": party(P.get("vendor")),
                            "deliver_to": party(P.get("deliver_to"))},
                "delivery_date": dates.get("delivery_date"),
                "instructions": text(extra.get("instructions")),
                "carrier": refs.get("carrier"), "requested_by": refs.get("requested_by")}
        used = {"carrier", "requested_by"}
    out["other_fields"] = {k: str(v) for k, v in refs.items() if k not in used and v is not None}
    out["other_text"] = []
    return out


# ---------------------------------------------------------------- 채점용 평탄화
GROUP = [("items", "품목"), ("totals", "금액"), ("parties", "당사자"), ("bank", "계좌"), ("other_fields", "기타 칸"),
         ("payment_terms", "조건·문구"), ("payment_instructions", "조건·문구"), ("instructions", "조건·문구"),
         ("notes", "조건·문구"), ("carrier", "조건·문구"), ("requested_by", "기타 칸")]


def group_of(key):
    for p, g in GROUP:
        if key == p or key.startswith(p + "."):
            return g
    return "기본정보"


SCALARS = {"invoice": ["doc_type", "number", "issue_date", "currency", "due_date", "payment_terms", "notes",
                       "payment_instructions"],
           "purchase_order": ["doc_type", "number", "issue_date", "currency", "delivery_date", "payment_terms",
                              "notes", "instructions", "carrier", "requested_by"]}
PARTIES = {"invoice": ["issuer", "bill_to", "ship_to"], "purchase_order": ["issuer", "vendor", "deliver_to"]}
ITEM_KEYS = ["sku", "description", "quantity", "unit", "unit_price", "discount_rate", "tax_rate", "line_total"]
MONEYISH = {"quantity", "unit_price", "discount_rate", "tax_rate", "line_total", "rate", "amount"}


def flatten(d, dt):
    """v0.1 JSON → ({칸: 값}, 품목 목록, 세금 줄 목록). 칸 이름은 문서 종류별로 고정."""
    d = d if isinstance(d, dict) else {}
    f = {k: d.get(k) for k in SCALARS[dt]}
    parties = d.get("parties") or {}
    for p in PARTIES[dt]:
        for k in ("name", "city", "country"):
            f[f"parties.{p}.{k}"] = (parties.get(p) or {}).get(k)
    t = d.get("totals") or {}
    for k in ("gross", "discount_total", "subtotal", "freight", "tax_total", "total"):
        f[f"totals.{k}"] = t.get(k)
    if dt == "invoice":
        b = d.get("bank") or {}
        for k in ("bank_name", "account_name", "account_number", "iban", "swift"):
            f[f"bank.{k}"] = b.get(k)
    for k, v in (d.get("other_fields") or {}).items():
        f[f"other_fields.{k}"] = v
    items = [x for x in d.get("items") or [] if isinstance(x, dict)]
    return f, items, [x for x in t.get("taxes") or [] if isinstance(x, dict)]


def norm(key, v):
    """score.norm 과 같은 규칙 (금액은 숫자 값으로, 글자는 대소문자·공백·하이픈 무시). IBAN·계좌번호는 공백 무시."""
    last = key.split(".")[-1]
    if key in ("bank.iban", "bank.account_number"):
        return re.sub(r"\s", "", str(v)).lower() if v else None
    if last == "quantity":
        return score.norm("items.quantity", v)
    if key.startswith("totals.") or last in MONEYISH:
        return score.norm("items.unit_price", v)       # 금액·비율: 없으면 "0"
    return score.norm(key, v)


# ---------------------------------------------------------------- 형식 검사 (jsonschema 있으면)
_VALIDATORS = None


def validate(doc):
    """스키마 위반 목록 (tools/validate_json.py 와 같은 방식). jsonschema 가 없으면 None."""
    global _VALIDATORS
    try:
        from jsonschema import Draft202012Validator
        from referencing import Registry, Resource
    except ImportError:
        return None
    if _VALIDATORS is None:
        load = lambda n: json.loads((SCHEMA_DIR / f"{n}.schema.json").read_text(encoding="utf-8"))
        reg = Registry().with_resources([(load(n)["$id"], Resource.from_contents(load(n)))
                                         for n in ("common", "invoice", "purchase_order")])
        _VALIDATORS = {n: (Draft202012Validator(load(n), registry=reg),
                           set(load("common").get("properties", {})) | set(load(n).get("properties", {})))
                       for n in ("invoice", "purchase_order")}
    if not isinstance(doc, dict) or doc.get("doc_type") not in _VALIDATORS:
        return [f"doc_type: {doc.get('doc_type') if isinstance(doc, dict) else type(doc).__name__!r}"]
    v, allowed = _VALIDATORS[doc["doc_type"]]
    errs = [f"{'/'.join(map(str, e.absolute_path)) or '(top)'}: {e.message[:120]}"
            for e in v.iter_errors(doc) if e.validator != "unevaluatedProperties"]
    unknown = sorted(set(doc) - allowed)
    if unknown:
        errs.append(f"(top): unknown keys {unknown}")
    return errs
