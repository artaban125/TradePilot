"""VLM 출력 규칙 후처리기 (스키마 v0.2).

요건: 이규남 「VLM 출력 규칙 후처리기 요건」 v2 (2026-11-30), 규칙 R-01 ~ R-21. R-22 는 작업 지시 (2026-12-02).
순서: [A] 형식 정리 → [E] 환각 차단 → [B] 내용 보정 → [C] 칸 옮기기 → (검사는 tools/validate_json) → [D] 검산·일관성
  [A] R-01·R-02·최상위 빠진 칸: 팀 공용 tools/normalize_extraction.py 를 그대로 호출 (수정하지 않음)
      R-03·R-04(날짜), R-15(하위 빠진 키), R-16(계좌 별칭), R-17(스키마 밖 하위 칸 → other_fields),
      R-22(other_fields 키 동의어 → 정해 둔 키): 이 파일
  [E] R-18(프롬프트 예시 복사), R-19(인쇄 여부, 전자 PDF), R-20(인쇄 안 된 0 금액)
  [B] R-05·R-06(주 약자 → 나라), R-07(나라 표기 통일), R-08(공백), R-21(사업자 번호 → tax_id)
  [C] R-23(발주서: SPECIAL INSTRUCTIONS 제목 아래 요청 문장이 notes 에 있으면 instructions 로, 전자 PDF),
      R-24(발주서: 발행처·공급사 바뀜 → 서로 바꿈)
  [D] R-09 ~ R-14: 값은 바꾸지 않고 flags 만

원칙: 정답이 하나일 때만 고친다(애매하면 review) · 값을 지어내지 않는다 · 고친 칸은 flags 에 before/after 와 규칙 ID ·
      같은 입력이면 같은 출력 · 환각을 먼저 막는다.

사용:
    from postprocess import postprocess
    out = postprocess(pred, pdf_text=..., prompt_text=...)   # → {"doc": {...스키마 v0.2...}, "flags": [...]}
    python postprocess.py pred.json [--pdf-text pdf_text.txt] [--prompt s02] [-o out.json]

코드 위치: members/jongho (요건 문서는 tools/ 공용 모듈을 제안했지만, 담당 범위 안에 두고 팀 확정 후 옮긴다).
"""
from __future__ import annotations

import argparse, copy, datetime as dt, difflib, json, os, re, sys, unicodedata
from decimal import Decimal, InvalidOperation
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("TRADEPILOT_ROOT") or HERE.parents[3])      # 저장소 최상위
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE))
import normalize_extraction as NE  # noqa: E402  (팀 공용, R-01·R-02·최상위 빠진 칸)

# ---------------------------------------------------------------- 기준 데이터
PARTY_KEYS = ["name", "city", "country"]                       # tax_id 는 선택 칸이라 채우지 않음
PARTY_ALLOWED = set(PARTY_KEYS) | {"tax_id"}
BANK_KEYS = ["bank_name", "account_name", "account_number", "routing_number", "iban", "swift"]
TOTAL_KEYS = ["gross", "discount_total", "subtotal", "freight", "taxes", "tax_total", "total"]
ITEM_KEYS = ["sku", "description", "details", "quantity", "unit", "unit_price", "discount_rate", "tax_rate",
             "line_total", "hs_code", "country_of_origin"]
TAX_LINE_KEYS = ["label", "rate", "amount"]
TRADE_KEYS = ["incoterms", "payment_method", "port_of_loading", "port_of_discharge", "latest_shipment_date",
              "partial_shipment", "transshipment"]
TOP_KEYS = {
    "invoice": ["schema_version", "doc_type", "invoice_kind", "number", "issue_date", "due_date", "currency",
                "parties", "items", "totals", "payment_terms", "payment_instructions", "bank", "notes", "trade",
                "other_fields", "other_text"],
    "purchase_order": ["schema_version", "doc_type", "number", "issue_date", "delivery_date", "currency", "parties",
                       "items", "totals", "payment_terms", "instructions", "carrier", "requested_by", "bank", "notes",
                       "trade", "other_fields", "other_text"],
}
DATE_PATHS = ["issue_date", "due_date", "delivery_date", "trade.latest_shipment_date", "other_fields.order_date"]

# R-16 계좌 칸 별칭 → 정식 칸
BANK_ALIAS = {"account": "account_number", "account_no": "account_number", "acct_no": "account_number",
              "account_num": "account_number", "acct": "account_number", "account_no.": "account_number",
              "routing": "routing_number", "aba": "routing_number", "routing_no": "routing_number",
              "aba_number": "routing_number", "bic": "swift", "swift_code": "swift", "bic_swift": "swift",
              "swift_bic": "swift", "beneficiary": "account_name", "account_holder": "account_name",
              "bank": "bank_name"}

US_STATES = {"AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY",
             "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND",
             "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY", "DC"}
CA_PROVINCES = {"AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"}
# R-07 나라 표기 통일 (요건 예시: 미국·영국). 그 밖의 나라는 그대로 둔다(애매한 통일은 하지 않음).
COUNTRY_CANON = {"usa": "United States", "u.s.a.": "United States", "u.s.a": "United States", "us": "United States",
                 "u.s.": "United States", "united states": "United States",
                 "united states of america": "United States", "america": "United States",
                 "uk": "United Kingdom", "u.k.": "United Kingdom", "great britain": "United Kingdom",
                 "gb": "United Kingdom", "gbr": "United Kingdom", "united kingdom": "United Kingdom",
                 "england": "United Kingdom"}


# R-22 other_fields 키 동의어 → 정해 둔 키. 이규남 members/knlee/vlm_ft/key_synonyms.py SYNONYMS 와 같은 표
# (무역 라벨의 의미로 정함, 평가 정답을 보고 맞춘 것 아님). 정해 둔 키로만 바꾸고, 그 키가 이미 있으면 덮어쓰지 않는다.
# approved_by(승인자)와 signed_by(서명자)는 뜻이 달라 서로 바꾸지 않는다. 표를 고치면 두 파일을 같이 고칠 것.
KEY_SYNONYMS = {
    "signed_by": ["name_of_authorized_signatory", "authorized_signatory", "authorised_signatory",
                  "name_of_authorised_signatory", "signatory", "signatory_name", "signature", "signed"],
    "lc_number": ["letter_of_credit_no", "letter_of_credit_number", "lc_no", "l_c_no", "lc",
                  "documentary_credit_no", "documentary_credit_number", "credit_no", "credit_number"],
    "lc_date": ["letter_of_credit_date", "l_c_date", "date_of_lc", "date_of_issue_of_lc"],
    "lc_issuing_bank": ["issuing_bank", "opening_bank", "lc_opening_bank", "lc_issuing_bank_name"],
    "bl_number": ["bill_of_lading_no", "bill_of_lading_number", "bl_no", "b_l_no", "b_l_number"],
    "delivery_terms": ["terms_of_delivery", "delivery_term", "delivery_condition", "delivery_conditions"],
    "vessel": ["vessel_name", "name_of_vessel", "ocean_vessel", "carrying_vessel"],
    "voyage_no": ["voyage", "voyage_number", "voy_no"],
    "notify_party": ["notify", "notify_party_name", "notify_address"],
    "shipping_marks": ["shipping_mark", "marks_and_numbers", "marks_and_nos", "marks_nos", "marks"],
    "sailing_on_or_about": ["sailing_on_about", "on_or_about", "sailing_date_on_or_about"],
    "po_number": ["purchase_order_no", "purchase_order_number", "po_no", "p_o_no"],
    "country_of_origin": ["origin", "country_of_origin_of_goods", "made_in"],
    "buyer": ["buyer_if_not_consignee", "buyer_if_other_than_consignee", "buyer_other_than_consignee"],
}
KEY_ALIAS = {a: k for k, al in KEY_SYNONYMS.items() for a in al}


def _load_json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except OSError:
        return None


_CITIES = _load_json(HERE / "postprocess_data" / "us_ca_cities.json") or {"us": [], "ca": []}
US_CITIES = {c.casefold() for c in _CITIES["us"]}
CA_CITIES = {c.casefold() for c in _CITIES["ca"]}


def _glossary():
    """한병준 용어집(glossary_all.jsonl): ISO2 국가 코드(주 약자와 겹치는지 판단), tax_id 라벨."""
    iso2, tax_labels = set(), set()
    f = ROOT / "members" / "hbj" / "rag_data" / "glossary" / "glossary_all.jsonl"
    try:
        for line in f.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r.get("category") == "country" and (r.get("code") or {}).get("iso2"):
                iso2.add(r["code"]["iso2"].upper())
            if r.get("id") in ("tax_ein", "tax_eori", "tax_tax_id", "tax_vat_no", "tax_gst"):
                tax_labels |= {k for k in r.get("keys") or []}
    except OSError:
        pass
    return iso2, tax_labels


ISO2, _GLOSSARY_TAX = _glossary()
TAX_LABELS = sorted(_GLOSSARY_TAX | {"Company Registration Number", "Company Registration No", "Registration Number",
                                     "Business Registration Number", "Business Registration No", "M.S.D.N",
                                     "MSDN", "Tax ID", "Tax Code", "VAT", "EIN"}, key=len, reverse=True)
TOTAL_LABELS = {"discount_total": ["discount", "remise", "disc."], "freight": ["freight", "shipping"],
                "tax_total": ["tax", "vat", "tva", "gst"]}


# ---------------------------------------------------------------- 공통 도구
class Flags(list):
    def add(self, rule, path, action, before=None, after=None, reason=None):
        f = {"rule": rule, "path": path, "action": action}
        if before is not None or action == "fixed":
            f["before"] = before
        if action == "fixed":
            f["after"] = after
        if reason:
            f["reason"] = reason
        self.append(f)


def _get(d, path):
    cur = d
    for k in path.split("."):
        if isinstance(cur, list):
            k = int(k)
            cur = cur[k] if k < len(cur) else None
        elif isinstance(cur, dict):
            cur = cur.get(k)
        else:
            return None
        if cur is None:
            return None
    return cur


def _set(d, path, v):
    ks = path.split(".")
    cur = d
    for k in ks[:-1]:
        cur = cur[int(k)] if isinstance(cur, list) else cur[k]
    if isinstance(cur, list):
        cur[int(ks[-1])] = v
    else:
        cur[ks[-1]] = v


def _leaves(node, path=""):
    """(경로, 값) — 문자열·숫자 잎만."""
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _leaves(v, f"{path}.{k}" if path else k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _leaves(v, f"{path}.{i}")
    elif isinstance(node, (str, int, float)) and not isinstance(node, bool):
        yield path, node


def snake(s):
    s = unicodedata.normalize("NFKC", str(s)).strip()
    s = re.sub(r"(?<=\w)\.(?=\w)", "", s)                     # "M.S.D.N" → "MSDN"
    s = re.sub(r"[^\w]+", "_", s.lower(), flags=re.UNICODE).strip("_")
    return s or "field"


def _dec(v):
    try:
        return Decimal(str(v))
    except (InvalidOperation, ValueError):
        return None


# ---------------------------------------------------------------- [A] 형식 정리
MONTHS = {m.lower(): i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
                                              "nov", "dec"], 1)}
MONTHS |= {"sept": 9, "january": 1, "february": 2, "march": 3, "april": 4, "june": 6, "july": 7, "august": 8,
           "september": 9, "october": 10, "november": 11, "december": 12}
_MON = r"([A-Za-z]{3,9})\.?"


def _ymd(y, m, d):
    try:
        return dt.date(int(y), int(m), int(d)).isoformat()
    except ValueError:
        return None


def fix_date(v):
    """→ (새 값 또는 None, 규칙, review 이유 또는 None). 새 값이 None 이면 바꾸지 않는다."""
    if not isinstance(v, str):
        return None, None, None
    s = re.sub(r"\s+", " ", v.strip())
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return None, None, None
    # R-03 영어 월 이름
    pats = [(rf"(\d{{1,2}})[ \-]{_MON}[ \-,]+(\d{{4}})", "dmy"),          # 25 Jun 2014, 25-Jun-2014
            (rf"{_MON}[ \-](\d{{1,2}}),?[ \-]+(\d{{4}})", "mdy")]         # June 25, 2014 / Jun 25 2014
    for p, order in pats:
        m = re.fullmatch(p, s)
        if m:
            a, b, y = m.groups()
            mon, day = (b, a) if order == "dmy" else (a, b)
            mi = MONTHS.get(mon.lower())
            if mi:
                r = _ymd(y, mi, day)
                if r:
                    return r, "R-03", None
    # R-04 숫자 날짜
    m = re.fullmatch(r"(\d{4})[./-](\d{1,2})[./-](\d{1,2})", s)                # 2014/06/25, 2014.06.25
    if m:
        r = _ymd(*m.groups())
        return (r, "R-04", None) if r else (None, None, None)
    m = re.fullmatch(r"(\d{1,2})[./-](\d{1,2})[./-](\d{4})", s)
    if m:
        a, b, y = (int(x) for x in m.groups())
        if a > 12 and b <= 12:
            r = _ymd(y, b, a)                                                # 25/06/2014 → 일/월
            return (r, "R-04", None) if r else (None, None, None)
        if b > 12 and a <= 12:
            r = _ymd(y, a, b)                                                # 06/25/2014 → 월/일
            return (r, "R-04", None) if r else (None, None, None)
        if a <= 12 and b <= 12:
            return None, "R-04", "일·월 순서를 정할 수 없음"
    return None, None, None


def stage_a(d, flags, raw_dates):
    dtp = d.get("doc_type")
    # R-01·R-02·최상위 빠진 칸: 팀 공용 normalize (품목이 dict 가 아닌 출력은 잠시 빼고 호출)
    bad_items = [x for x in d.get("items") or [] if not isinstance(x, dict)] if isinstance(d.get("items"), list) else []
    if bad_items:
        d["items"] = [x for x in d["items"] if isinstance(x, dict)]
        flags.add("R-15", "items", "review", reason=f"품목이 객체가 아닌 값 {len(bad_items)}개를 뺌")
    before = copy.deepcopy(d)
    d = NE.normalize(d)
    for path, v in list(_leaves(before)):
        last = path.split(".")[-1]
        if last in ("unit_price", "line_total", "gross", "discount_total", "subtotal", "freight", "tax_total",
                    "total", "amount", "quantity") or last in ("discount_rate", "tax_rate", "rate"):
            nv = _get(d, path)
            if nv != v and not (isinstance(v, (int, float)) and _dec(nv) == _dec(v)):
                rule = "R-02" if last.endswith("rate") else "R-01"
                flags.add(rule, path, "fixed", before=v, after=nv)
    for k in TOP_KEYS.get(dtp, []):
        if k not in before:
            flags.add("R-15", k, "fixed", before=None, after=d.get(k), reason="빠진 최상위 칸을 null 로")
    if not isinstance(d.get("other_fields"), dict):
        flags.add("R-17", "other_fields", "fixed", before=d.get("other_fields"), after={})
        d["other_fields"] = {}
    # R-03·R-04 날짜
    for p in DATE_PATHS:
        v = _get(d, p)
        if v is None:
            continue
        raw_dates[p] = v
        nv, rule, why = fix_date(v)
        if nv:
            _set(d, p, nv)
            flags.add(rule, p, "fixed", before=v, after=nv)
        elif why:
            flags.add(rule, p, "review", before=v, reason=why)
    labels = {}
    # R-16 계좌 별칭 (R-17·R-15 보다 먼저)
    b = d.get("bank")
    if isinstance(b, dict):
        for k in list(b):
            canon = BANK_ALIAS.get(snake(k))
            if canon and k != canon:
                if b.get(canon) not in (None, ""):
                    flags.add("R-16", f"bank.{k}", "review", before=b[k], reason=f"정식 칸 {canon} 에 이미 값이 있음")
                else:
                    b[canon] = b.pop(k)
                    flags.add("R-16", f"bank.{k}", "fixed", before=k, after=canon)
    # R-17 스키마 밖 칸 → other_fields (키는 snake_case)
    of = d["other_fields"]

    def put_other(key, val, src_path, label):
        if isinstance(val, dict):
            for k2, v2 in val.items():
                put_other(f"{key}_{snake(k2)}", v2, f"{src_path}.{k2}", f"{label} {k2}")
            return
        if isinstance(val, list):
            val = "; ".join(str(x) for x in val if x is not None)
        val = None if val is None else str(val)
        k, n = key, 2
        while k in of and of[k] != val:
            k, n = f"{key}_{n}", n + 1
        of[k] = val
        labels[k] = label
        flags.add("R-17", src_path, "fixed", before=src_path, after=f"other_fields.{k}")

    for k in [k for k in list(d) if k not in TOP_KEYS.get(dtp, d.keys())]:
        put_other(snake(k), d.pop(k), k, k)
    if isinstance(b, dict):
        for k in [k for k in list(b) if k not in BANK_KEYS]:
            put_other(f"bank_{snake(k)}", b.pop(k), f"bank.{k}", f"bank {k}")
    for role, p in (d.get("parties") or {}).items():
        if isinstance(p, dict):
            for k in [k for k in list(p) if k not in PARTY_ALLOWED]:
                put_other(f"{role}_{snake(k)}", p.pop(k), f"parties.{role}.{k}", f"{role} {k}")
    t = d.get("totals")
    if isinstance(t, dict):
        for k in [k for k in list(t) if k not in TOTAL_KEYS]:
            put_other(f"totals_{snake(k)}", t.pop(k), f"totals.{k}", k)
    for i, it in enumerate(d.get("items") or []):
        for k in [k for k in list(it) if k not in ITEM_KEYS]:
            put_other(f"item{i + 1}_{snake(k)}", it.pop(k), f"items.{i}.{k}", k)
    tr = d.get("trade")
    if isinstance(tr, dict):
        for k in [k for k in list(tr) if k not in TRADE_KEYS]:
            put_other(f"trade_{snake(k)}", tr.pop(k), f"trade.{k}", k)
    for k in list(of):                                   # 이름 규칙(snake_case)·값(문자열) 맞추기
        v = of[k]
        sk = snake(k)
        if sk != k or isinstance(v, (dict, list, int, float)):
            del of[k]
            put_other(sk, v, f"other_fields.{k}", k)
        else:
            labels.setdefault(k, k)
    # R-22 other_fields 키 동의어 → 정해 둔 키 (R-17 의 snake_case 다음, R-21 보다 먼저)
    if any(k in KEY_ALIAS for k in of):
        new = {}
        for k, v in of.items():
            t = KEY_ALIAS.get(k)
            if t and t not in of and t not in new:
                new[t] = v
                labels[t] = labels.pop(k, k)
                flags.add("R-22", f"other_fields.{k}", "fixed", before=k, after=f"other_fields.{t}")
            else:
                new[k] = v
        of.clear(); of.update(new)                       # 같은 dict 를 유지 (순서도 그대로)
    # R-15 회사·계좌·합계·품목 안의 빠진 키
    for role, p in (d.get("parties") or {}).items():
        if isinstance(p, dict):
            for k in PARTY_KEYS:
                if k not in p:
                    p[k] = None
                    flags.add("R-15", f"parties.{role}.{k}", "fixed", before=None, after=None)
    if isinstance(d.get("bank"), dict):
        for k in BANK_KEYS:
            if k not in d["bank"]:
                d["bank"][k] = None
                flags.add("R-15", f"bank.{k}", "fixed", before=None, after=None)
    if isinstance(t, dict):
        for k in TOTAL_KEYS:
            if k not in t:
                t[k] = [] if k == "taxes" else None
                flags.add("R-15", f"totals.{k}", "fixed", before=None, after=t[k])
        for j, x in enumerate(t.get("taxes") or []):
            if isinstance(x, dict):
                for k in TAX_LINE_KEYS:
                    x.setdefault(k, None)
    for i, it in enumerate(d.get("items") or []):
        for k in ITEM_KEYS:
            if k not in it:
                it[k] = None
                flags.add("R-15", f"items.{i}.{k}", "fixed", before=None, after=None)
    return d, labels


# ---------------------------------------------------------------- [E] 환각 차단
def prompt_examples(prompt_text):
    """프롬프트 안 따옴표 예시 중 **문장 예시**(4단어 이상). "Net 30 days" 같은 형식 예시는 실제 값과 자주 같아서 제외
    (회귀 시험에서 정상 값 "Net 30 days"·"Net 60 days" 를 지운 오탐 293건 확인)."""
    out = []
    for s in re.findall(r'"([^"\n]{6,})"', prompt_text or ""):
        if s != s.strip():                         # 따옴표 사이의 일반 문장 조각 (예: '" label only. A sentence under "')
            continue
        if re.search(r"[A-Za-z]", s) and len(s.split()) >= 4 and not re.search(r"\b(string|decimal|YYYY|code)\b", s):
            out.append(s)
    return sorted(set(out))


def _sim_norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(s)).casefold()).strip(" .")


EXCLUDE_PRINT = {"schema_version", "doc_type", "invoice_kind", "currency", "trade.incoterms.rule",
                 "trade.partial_shipment", "trade.transshipment"}


def _norm_text(s):
    s = unicodedata.normalize("NFKC", str(s)).casefold()
    s = re.sub(r"[‐-―−]", "-", s)
    return re.sub(r"[\s,$£€¥₩]", "", s)


def _numbers_in(text):
    nums = set()
    for tok in re.findall(r"\d[\d.,']*\d|\d", text):
        p = NE.to_plain_number(tok)
        if p is not None:
            nums.add(Decimal(p))
    return nums


def _date_variants(iso):
    try:
        d = dt.date.fromisoformat(iso)
    except ValueError:
        return set()
    fm = ["%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%d.%m.%Y", "%d %b %Y", "%b %d, %Y", "%d %B %Y", "%B %d, %Y",
          "%d-%b-%Y", "%Y/%m/%d", "%b %d %Y", "%d %b, %Y", "%Y.%m.%d"]
    out = {d.strftime(f) for f in fm}
    out |= {f"{d.month}/{d.day}/{d.year}", f"{d.day}/{d.month}/{d.year}", f"{d.day}.{d.month}.{d.year}"}
    for mon in (d.strftime("%b"), d.strftime("%B")):
        out |= {f"{d.day} {mon} {d.year}", f"{mon} {d.day}, {d.year}", f"{d.day}-{mon}-{d.year}"}
    return out


def _interleaved(v, text, max_gap=8):
    try:
        import score
        return score.interleaved(v, text, max_gap)
    except Exception:  # noqa: BLE001
        return False


class PrintedIndex:
    def __init__(self, pdf_text):
        self.raw = pdf_text
        self.flat = _norm_text(pdf_text)
        self.nums = _numbers_in(pdf_text)
        self.words = {w for w in re.findall(r"[A-Za-zÀ-ÿ]{3,}", pdf_text)}

    def has_text(self, v):
        n = _norm_text(v)
        if not n:
            return False
        if n in self.flat or _interleaved(str(v), self.raw):
            return True
        # 하이픈에서 줄이 나뉜 경우 ("Nuß-Nougat-" / "Creme"): 하이픈을 띄어쓰기로 보고 단어 순서 확인
        v2 = re.sub(r"[‐-―−-]", " ", str(v))
        return len(v2.split()) >= 2 and _interleaved(v2, re.sub(r"[‐-―−-]", " ", self.raw))

    def has_number(self, v, pct=False):
        x = _dec(v)
        if x is None:
            return self.has_text(v)
        return (x * 100 if pct else x) in self.nums or x in self.nums

    def has_date(self, iso, raw):
        if raw and self.has_text(raw):
            return True
        vs = _date_variants(iso or "")
        # 표기가 그대로 있거나, 좁은 칸에서 줄이 나뉘어 단어 사이에 다른 글자가 낀 경우 ("Aug 14," / "2013")
        return any(_norm_text(c) in self.flat for c in vs) or any(_interleaved(c, self.raw) for c in vs)

    def country_like(self, v):
        m = difflib.get_close_matches(str(v), list(self.words), n=1, cutoff=0.8)
        return m[0] if m else None


MONEY_LAST = {"unit_price", "line_total", "gross", "discount_total", "subtotal", "freight", "tax_total", "total",
              "amount", "quantity"}


def stage_e(d, flags, pdf_text, prompt_text, raw_dates):
    # R-18 프롬프트 예시 복사
    ex = [(_sim_norm(e), e) for e in prompt_examples(prompt_text)]
    if ex:
        for path, v in list(_leaves(d)):
            if not isinstance(v, str) or path in EXCLUDE_PRINT or len(v) < 6:
                continue
            nv = _sim_norm(v)
            for ne, e in ex:
                if difflib.SequenceMatcher(None, nv, ne).ratio() >= 0.9:
                    _set(d, path, None)
                    flags.add("R-18", path, "fixed", before=v, after=None, reason=f"프롬프트 예시 문장과 같음: {e!r}")
                    flags.add("R-18", path, "review", reason="문서에 실제로 있는지 확인 필요")
                    break
    # R-19·R-20 인쇄 여부 (전자 PDF 텍스트가 있을 때만)
    if not pdf_text or not pdf_text.strip():
        flags.add("R-19", "*", "review", reason="인쇄 확인 불가 (텍스트 레이어 없음)")
        return d
    ix = PrintedIndex(pdf_text)
    t = d.get("totals") if isinstance(d.get("totals"), dict) else {}
    for k, labs in TOTAL_LABELS.items():                           # R-20
        v = t.get(k)
        if v is not None and _dec(v) == 0 and not any(l in pdf_text.lower() for l in labs):
            t[k] = None
            flags.add("R-20", f"totals.{k}", "fixed", before=v, after=None, reason="0 금액인데 라벨이 문서에 없음")
    inc = (d.get("trade") or {}).get("incoterms") if isinstance(d.get("trade"), dict) else None
    if isinstance(inc, dict) and inc.get("rule") and inc.get("place"):    # R-19 (문맥): 인코텀즈 장소는 조건 바로 뒤에 인쇄됨
        near = re.search(rf"\b{re.escape(str(inc['rule']))}\b[\s:,\-]*(.{{0,60}})", pdf_text, re.I | re.S)
        if not near or _norm_text(inc["place"])[:12] not in _norm_text(near.group(1)):
            flags.add("R-19", "trade.incoterms.place", "review", before=inc["place"],
                      reason=f"장소가 '{inc['rule']}' 조건 옆에 인쇄돼 있지 않음 (다른 곳의 글자를 가져온 것일 수 있음)")
    for path, v in list(_leaves(d)):                                # R-19
        if path in EXCLUDE_PRINT or path.startswith("other_text") or v in ("", None) or path == "trade.incoterms.place":
            continue
        last = path.split(".")[-1]
        if path in DATE_PATHS:
            ok = ix.has_date(v, raw_dates.get(path))
        elif last in MONEY_LAST:
            if _dec(v) == 0:                                        # 0 금액은 R-20 소관 ("—" 로 인쇄되는 경우 많음)
                continue
            ok = ix.has_number(v)
        elif last in ("discount_rate", "tax_rate", "rate"):
            if _dec(v) == 0:                                        # "none -> 0.00" 규칙 값
                continue
            ok = ix.has_number(v, pct=True)
        elif last == "country":
            ok = ix.has_text(v)
            if not ok:
                like = ix.country_like(v)
                flags.add("R-19", path, "review", before=v,
                          reason=f"나라 표기가 문서와 다름 (문서: {like!r})" if like else "나라 이름이 문서에 없음")
                continue
        else:
            ok = ix.has_text(v)
        if not ok:
            flags.add("R-19", path, "review", before=v, reason="문서 텍스트에 없는 값 (환각 가능)")
    return d


# ---------------------------------------------------------------- [B] 내용 보정
def canon_country(v):
    """R-07 표기 통일 (미국·영국). 목록에 없으면 그대로."""
    if not isinstance(v, str):
        return v
    return COUNTRY_CANON.get(re.sub(r"\s+", " ", v.strip()).casefold(), v)


def canon_doc(doc):
    """채점용: 표기만 같게 (R-07 나라 이름, R-08 공백). 정답·예측 양쪽에 똑같이 적용해 표기 차이를 오답으로 보지 않게 한다."""
    if not isinstance(doc, dict):
        return doc
    for path, v in list(_leaves(doc)):
        if isinstance(v, str):
            nv = re.sub(r"\s+([,;])", r"\1", re.sub(r"\s+", " ", v).strip())
            if path.endswith(".country"):
                nv = canon_country(nv)
            if nv != v:
                _set(doc, path, nv)
    return doc


def canon_keys(doc):
    """채점용: 정답의 other_fields 키에 R-22 와 같은 동의어 정리 (syn_list.py 와 같음). 바꾼 (원래 키, 새 키) 목록.
    정답 수정 완료 (AI Hub T3·T5 terms_of_delivery 12-02, 합성 PO origin 12-01). 안전용으로 유지."""
    of = doc.get("other_fields") if isinstance(doc, dict) else None
    if not isinstance(of, dict):
        return []
    changed, new = [], {}
    for k, v in of.items():
        t = KEY_ALIAS.get(snake(k))
        if t and t not in of and t not in new:
            new[t] = v; changed.append((k, t))
        else:
            new[k] = v
    doc["other_fields"] = new
    return changed


def stage_b(d, flags, labels):
    parties = d.get("parties") if isinstance(d.get("parties"), dict) else {}
    for role, p in parties.items():
        if not isinstance(p, dict) or not isinstance(p.get("country"), str):
            continue
        v = p["country"].strip()
        code = v.upper().rstrip(".")
        city = (p.get("city") or "").strip().casefold()
        for codes, cities, name, rule in ((US_STATES, US_CITIES, "United States", "R-05"),
                                          (CA_PROVINCES, CA_CITIES, "Canada", "R-06")):
            if re.fullmatch(r"[A-Z]{2}", code) and code in codes:
                ambiguous = code in ISO2 or (code in US_STATES and code in CA_PROVINCES)
                if not ambiguous or city in cities:
                    p["country"] = name
                    flags.add(rule, f"parties.{role}.country", "fixed", before=v, after=name)
                else:
                    flags.add(rule, f"parties.{role}.country", "review", before=v,
                              reason=f"'{code}' 는 나라 코드와 겹치고 도시가 목록에 없음")
                break
        else:
            nv = canon_country(v)
            if nv != v:
                p["country"] = nv
                flags.add("R-07", f"parties.{role}.country", "fixed", before=v, after=nv)
    # R-08 공백 정리 (글자 칸)
    for path, v in list(_leaves(d)):
        if isinstance(v, str):
            nv = re.sub(r"\s+", " ", v).strip()
            nv = re.sub(r"\s+([,;])", r"\1", nv)
            if nv != v:
                _set(d, path, nv)
                flags.add("R-08", path, "fixed", before=v, after=nv)
    # R-21 사업자 번호 → 발행사 tax_id
    of = d.get("other_fields") or {}
    issuer = parties.get("issuer")

    def tax_label(key):
        lab = labels.get(key, key)
        cand = _sim_norm(lab.replace("_", " "))
        for L in TAX_LABELS:
            ln = _sim_norm(L)
            if re.search(rf"(?<![a-z0-9]){re.escape(ln)}(?![a-z0-9])", cand) or \
                    re.sub(r"[^a-z0-9]", "", ln) == re.sub(r"[^a-z0-9]", "", cand):
                return lab, L
        return None

    hits = [(k, tax_label(k)) for k in list(of) if of[k] and tax_label(k)]
    if hits:
        whose = lambda k: re.search(r"vendor|buyer|consignee|customer|bill_to|ship_to|deliver", k)
        if not isinstance(issuer, dict):
            for k, _ in hits:
                flags.add("R-21", f"other_fields.{k}", "review", before=of[k], reason="발행사(issuer)가 없음")
        elif issuer.get("tax_id"):
            for k, _ in hits:
                flags.add("R-21", f"other_fields.{k}", "review", before=of[k], reason="발행사 tax_id 에 이미 값이 있음")
        elif len(hits) > 1 or whose(hits[0][0]):
            for k, _ in hits:
                flags.add("R-21", f"other_fields.{k}", "review", before=of[k],
                          reason="여러 개이거나 누구의 번호인지 알 수 없음")
        else:
            k, (lab, _) = hits[0]
            val = of.pop(k)
            label = re.sub(r"_", " ", lab).strip()
            label = label if re.search(r"[A-Z]", label) else label.title()
            new = val if _sim_norm(val).startswith(_sim_norm(label)) else f"{label} {val}"
            issuer["tax_id"] = new
            flags.add("R-21", f"other_fields.{k}", "fixed", before=val, after=f"parties.issuer.tax_id={new}")
    return d


# ---------------------------------------------------------------- [D] 검산·일관성 (flags 만)
_TOL = Decimal("0.01")


def _gross_explains_subtotal(t, line_sum, sub):
    """품목 금액이 할인 전이고 할인을 소계 줄 아래에서 빼는 문서: 품목 합 = gross 이고 gross − 할인 = subtotal 이면 소계가 맞다.
    (12-07 작업지시 할 일 2, 한병준. 합성 발주서 정답 11건의 잘못된 소계 경고. 백엔드 discount_explains_subtotal 과 같은 조건)"""
    gross, disc = _dec(t.get("gross")), _dec(t.get("discount_total"))
    if gross is None or not disc:
        return False
    return abs(line_sum - gross) <= _TOL and abs(gross - abs(disc) - sub) <= _TOL


# 스키마 합계(totals)에 칸이 없는 부가 비용: VLM 은 other_fields 에 넣는다 (12-09, 한병준)
# 예) CIF 송장의 'Insurance 96.40' → other_fields.insurance = "96.40". 검산이 이를 모르면 총액 오류를 잘못 낸다.
_CHARGE_KEY = re.compile(r"insur|handling|packing|packaging|crating|surcharge|charge|fee|commission|freight|shipping|"
                         r"postage|courier|carriage|delivery_cost|transport|duty|duties|levy|bank_?cost|documentation|"
                         r"inspection|certificate|adjust|rounding", re.I)
_MONEY_ONLY = re.compile(r"^\s*[-−]?\s*(?:[A-Z]{3}|[$€£¥₩])?\s*[-−]?\s*\d[\d,]*(?:\.\d{1,2})?\s*(?:[A-Z]{3})?\s*$")


def _extra_charges(d):
    """other_fields 에서 '비용 이름 + 금액만 있는 값'을 찾는다 → [(키, Decimal)]. 문장('110% of invoice value')은 뺀다."""
    of = d.get("other_fields") if isinstance(d.get("other_fields"), dict) else {}
    out = []
    for k, v in of.items():
        if not _CHARGE_KEY.search(str(k)) or isinstance(v, (dict, list, bool)) or v is None:
            continue
        sv = str(v)
        if not _MONEY_ONLY.match(sv):
            continue
        neg = "-" in sv or "−" in sv
        num = re.sub(r"[^\d.]", "", sv)
        try:
            x = Decimal(num)
        except Exception:
            continue
        if x:
            out.append((k, -x if neg else x))
    return out


def _charges_explain(diff, charges):
    """차이(문서 총액 − 계산값)를 부가 비용 몇 개의 합이 정확히 설명하는가 → 설명하는 키 목록 | None (최대 4개 조합)"""
    from itertools import combinations
    for n in range(1, min(4, len(charges)) + 1):
        for combo in combinations(charges, n):
            if abs(sum(x for _, x in combo) - diff) <= _TOL:
                return [k for k, _ in combo]
    return None


_NUM = re.compile(r"(?<![\d.,])(-|−|\()?\s*(?:[A-Z]{3}\s*|[$€£¥₩]\s*)?(\d{1,3}(?:,\d{3})+\.\d{2}|\d{1,3}(?:\.\d{3})+,\d{2}|\d+[.,]\d{2})(?![\d])")
_MINUS_WORD = re.compile(r"\bless\b|deduct|deposit|advance|credit|rebate|discount|paid|prepaid|refund|공제|선금|차감", re.I)
_SUB_LINE = re.compile(r"sub[-\s]?total|소\s*계|zwischensumme", re.I)


def _money(s):
    s = s.replace(" ", "")
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+,\d{2}|\d+,\d{2}", s):      # 1.234,56 (유럽식)
        s = s.replace(".", "").replace(",", ".")
    return Decimal(s.replace(",", ""))


def _text_charges(pdf_text, t, sub, tot):
    """PDF 글자에서 소계 줄과 총액 사이에 인쇄된 금액 → [(라벨, Decimal)]. 이미 칸에 들어간 운송비·세금은 뺀다.
    VLM 이 스키마에 없는 줄(보험료·수수료·공제 등)을 아예 버린 경우를 메운다 (12-09 시험: 10건 중 9건이 버림)"""
    if not pdf_text:
        return []
    lines = [ln for ln in pdf_text.splitlines() if ln.strip()]
    subs = [i for i, ln in enumerate(lines) if _SUB_LINE.search(ln)]
    if not subs:
        return []
    out, label, seen_sub = [], "", False
    for ln in lines[subs[-1]:]:
        nums = list(_NUM.finditer(ln))
        words = _NUM.sub(" ", ln).strip()
        if words:
            label = words
        for m in nums:
            try:
                v = _money(m.group(2))
            except InvalidOperation:
                continue
            if not seen_sub and abs(v - sub) <= _TOL:
                seen_sub = True
                continue
            if abs(v - tot) <= _TOL:
                return _drop_used(out, t)
            neg = bool(m.group(1)) or bool(_MINUS_WORD.search(label))
            out.append((label[:40], -v if neg else v))
    return []                                                                  # 총액 줄을 못 찾으면 쓰지 않음


def _drop_used(cands, t):
    used = [_dec(t.get("freight"))] + [_dec(x.get("amount")) for x in t.get("taxes") or [] if isinstance(x, dict)]
    used += [_dec(t.get("tax_total"))] if not t.get("taxes") else []
    rest = list(cands)
    for u in (u for u in used if u):
        for i, (_, v) in enumerate(rest):
            if abs(abs(v) - u) <= _TOL:
                rest.pop(i)
                break
    return rest


def _check_total(d, flags, calc, tot, reason, pdf_text=None, sub=None):
    """총액 검산: 맞지 않아도 ① other_fields 의 부가 비용 ② PDF 글자에서 소계~총액 사이에 인쇄된 금액이
    차이를 정확히 메우면 오류 대신 기록(note)만 남긴다 (12-09, 한병준)"""
    if abs(calc - tot) <= _TOL:
        return
    diff = tot - calc
    charges = _extra_charges(d)
    keys = _charges_explain(diff, charges) if charges else None
    if keys:
        flags.add("R-10", "totals.total", "note",
                  reason=f"{reason} → 차이 {diff} 는 부가 비용 {', '.join(f'other_fields.{k}' for k in keys)} 로 맞음")
        return
    tc = _text_charges(pdf_text, d.get("totals") or {}, sub if sub is not None else calc, tot)
    keys = _charges_explain(diff, tc) if tc else None
    if keys:
        flags.add("R-10", "totals.total", "note", reason=f"{reason} → 차이 {diff} 는 문서에 인쇄된 줄 {keys} 로 맞음")
        return
    flags.add("R-10", "totals.total", "error", reason=reason)


def stage_d(d, flags, pdf_text=None):
    items = [x for x in d.get("items") or [] if isinstance(x, dict)]
    for i, it in enumerate(items):                                                    # R-09
        q, up, lt = _dec(it.get("quantity")), _dec(it.get("unit_price")), _dec(it.get("line_total"))
        dr = _dec(it.get("discount_rate")) or Decimal(0)
        if None not in (q, up, lt):
            calc = (q * up * (1 - dr)).quantize(Decimal("0.01"))
            if abs(calc - lt) > _TOL:
                flags.add("R-09", f"items.{i}.line_total", "error",
                          reason=f"수량×단가×(1−할인율) = {calc}, 문서 금액 = {lt}")
    t = d.get("totals") if isinstance(d.get("totals"), dict) else {}
    sub, tot = _dec(t.get("subtotal")), _dec(t.get("total"))
    lts = [_dec(it.get("line_total")) for it in items]
    if sub is not None and lts and None not in lts and abs(sum(lts) - sub) > _TOL \
            and not _gross_explains_subtotal(t, sum(lts), sub):                       # R-10
        flags.add("R-10", "totals.subtotal", "error", reason=f"품목 금액 합계 = {sum(lts)}, 소계 = {sub}")
    taxes = [_dec(x.get("amount")) for x in t.get("taxes") or [] if isinstance(x, dict)]
    taxes = [x for x in taxes if x is not None]
    tax = _dec(t.get("tax_total"))
    tax_sum = tax if tax is not None else (sum(taxes) if taxes else Decimal(0))
    if sub is not None and tot is not None:
        calc = sub + (_dec(t.get("freight")) or 0) + tax_sum
        _check_total(d, flags, calc, tot, f"소계+운송비+세금 = {calc}, 문서 총액 = {tot}", pdf_text, sub)
    elif sub is None and tot is not None and lts and None not in lts and not _dec(t.get("discount_total")):
        # 소계가 없으면 품목 금액 합으로 총액 검산 (합계 줄이 품목에 섞이고 소계가 빠진 경우를 잡음).
        # 문서 할인(discount_total)이 있으면 품목 합과 총액 관계를 정할 수 없어 건너뜀.
        calc = sum(lts) + (_dec(t.get("freight")) or 0) + tax_sum
        _check_total(d, flags, calc, tot, f"소계 없음: 품목 금액 합계+운송비+세금 = {calc}, 문서 총액 = {tot}", pdf_text, sum(lts))
    if taxes and tax is not None and abs(sum(taxes) - tax) > _TOL:                        # R-11
        flags.add("R-11", "totals.tax_total", "error", reason=f"세금 줄 합계 = {sum(taxes)}, 세금 합계 = {tax}")
    iss = d.get("issue_date")
    for k in ("due_date", "delivery_date"):                                             # R-12
        v = d.get(k)
        if iss and v and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(iss)) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v)) \
                and v < iss:
            flags.add("R-12", k, "review", reason=f"{k} {v} 이 발행일 {iss} 보다 이름")
    m = re.search(r"\bnet\s*(\d{1,3})\b", str(d.get("payment_terms") or ""), re.I)           # R-13
    due = d.get("due_date")
    if m and iss and due:
        try:
            exp = dt.date.fromisoformat(iss) + dt.timedelta(days=int(m.group(1)))
            if abs((dt.date.fromisoformat(due) - exp).days) > 1:
                flags.add("R-13", "due_date", "review",
                          reason=f"Net {m.group(1)} → 발행일+{m.group(1)}일 = {exp}, 지급 기한 = {due}")
        except ValueError:
            pass
    cur = d.get("currency")                                                             # R-14
    if pdf_text and cur:
        sym = {"£": "GBP", "€": "EUR", "¥": None, "₩": "KRW"}
        for s, c in sym.items():
            if s in pdf_text and c and cur != c:
                flags.add("R-14", "currency", "review", before=cur, reason=f"문서에 '{s}' 가 있는데 통화가 {cur}")
        if "$" in pdf_text and cur not in ("USD", "CAD", "AUD", "NZD", "SGD", "HKD", "MXN", "TWD"):
            flags.add("R-14", "currency", "review", before=cur, reason="문서에 '$' 가 있는데 달러 통화가 아님")
    return d


# ---------------------------------------------------------------- [C] 칸 옮기기
# 발주서 요청 사항 제목. 제목 줄 전체가 이것이어야 한다 ("Please follow instructions" 같은 문장은 아님)
INSTR_HEAD = re.compile(r"(?:special|shipping|delivery|packing|additional)?\s*(?:instructions?|requirements?)\s*[:：]?",
                        re.I)
# 요청 문장 (스키마: instructions = 공급사에게 요청하는 문장). "Goods subject to inspection" 같은 조건 문장은 비고로 둔다
INSTR_REQUEST = re.compile(r"\b(?:please|kindly)\b|^\s*(?:send|ship|pack|mark|label|provide|advise|confirm|ensure|deliver|"
                           r"include|attach|quote|notify|inform|submit|arrange|state|show|use)\b", re.I)


def _heading_before(pdf_text, v):
    """PDF 글자에서 값 v 가 시작하는 곳 바로 앞의 제목 (같은 줄 앞부분, 없으면 위 줄). 못 찾으면 None."""
    words = re.findall(r"\S+", v)[:12]
    if len(words) < 3:
        return None
    m = re.search(r"\s+".join(map(re.escape, words)), pdf_text)
    if not m:
        return None
    before = pdf_text[: m.start()].split("\n")
    head = before[-1].strip()
    if not head:
        head = next((l.strip() for l in reversed(before[:-1]) if l.strip()), "")
    return head


BUYER_LABELS = re.compile(r"(?:buyer|purchaser|bill\s*to|invoice\s*to|sold\s*to|ordered\s*by|käufer|besteller)\s*[:：]?", re.I)
VENDOR_LABELS = re.compile(r"(?:vendor|supplier|seller|to|to\s+company|messrs\.?|lieferant(?:\s*/\s*supplier)?)\s*[:：]?", re.I)
_GENERIC = {"the", "and", "pt", "pte", "ltd", "llc", "inc", "co", "corp", "gmbh", "spa", "srl", "fzco", "fze", "plc"}


def _stem(name):
    """회사 이름의 첫 고유 낱말 (Al·Dai 처럼 짧은 낱말과 회사 형태는 건너뜀). 'Lion City Trading Pte. Ltd.' → 'lion'."""
    for w in re.findall(r"[^\W\d_]+", str(name or "").casefold()):
        if len(w) > 3 and w not in _GENERIC:
            return w
    return None


def _heads(pdf_text, name):
    """PDF 글자에서 name 이 나오는 모든 곳의 바로 앞 제목 후보. 두 단 배치(SELLER ... BUYER 가 한 줄)도 보도록
    같은 줄 앞 조각, 위 줄에서 같은 열에 있는 조각, 위 줄 전체를 모은다."""
    words = re.findall(r"\S+", str(name or ""))[:6]
    if not words:
        return []
    out = []
    for m in re.finditer(r"\s+".join(map(re.escape, words)), pdf_text):
        before = pdf_text[: m.start()].split("\n")
        prefix = before[-1]
        if prefix.strip() and not re.search(r"\s{2}$", prefix):            # 같은 줄 "Buyer: 이름"
            out.append(re.split(r"\s{2,}", prefix.strip())[-1])
            continue
        # 줄 맨 앞이거나 왼쪽 단 글자 뒤 큰 빈칸 (오른쪽 단): 위 줄의 같은 열을 본다
        col = len(prefix)
        up = next((l for l in reversed(before[:-1]) if l.strip()), "")
        out.append(up.strip())
        for seg in re.finditer(r"\S+(?: \S+)*", up):                       # 위 줄에서 같은 열 (±3칸)
            if abs(seg.start() - col) <= 3:
                out.append(seg.group())
    return out


def _swap_roles(d, flags, why, review):
    p = d["parties"]
    a, b = p.get("issuer"), p.get("vendor")
    p["issuer"], p["vendor"] = b, a
    flags.add("R-24", "parties.issuer", "fixed", before=(a or {}).get("name"), after=(b or {}).get("name"), reason=why)
    flags.add("R-24", "parties.vendor", "fixed", before=(b or {}).get("name"), after=(a or {}).get("name"), reason=why)
    if review:
        flags.add("R-24", "parties.issuer", "review", reason="발행처(구매자)와 공급사를 바꿨음, 확인 필요")


def fix_po_roles(d, flags, pdf_text):
    """R-24: 발주서에서 발행처(issuer = 구매자)와 공급사(vendor)가 바뀐 경우 (12-07 작업지시 할 일 5, 한병준).
    처음 보는 양식 P03 처럼 위쪽 머리말 없이 왼쪽 칸이 Vendor, 오른쪽 칸이 Buyer 이면 VLM 이 왼쪽을 발행처로 읽는다.
      (1) 전자 PDF: 발행처 이름이 Vendor·Supplier 제목 아래에만 있고, 공급사 이름이 Buyer·Purchaser 제목 아래에 있으면 바꿈
      (2) 글자 없음(스캔): 배송지 회사가 공급사와 같은 회사이고 발행처와는 다르면 바꿈 (발주서의 배송지는 구매자 쪽).
          글자로 확인하지 못했으므로 review 도 남긴다."""
    if d.get("doc_type") != "purchase_order" or not isinstance(d.get("parties"), dict):
        return d
    p = d["parties"]
    iss, ven = p.get("issuer"), p.get("vendor")
    if not (isinstance(iss, dict) and isinstance(ven, dict) and iss.get("name") and ven.get("name")):
        return d
    if pdf_text and pdf_text.strip():
        hi, hv = _heads(pdf_text, iss["name"]), _heads(pdf_text, ven["name"])
        if hi and hv and any(VENDOR_LABELS.fullmatch(h) for h in hi) and not any(BUYER_LABELS.fullmatch(h) for h in hi) \
                and any(BUYER_LABELS.fullmatch(h) for h in hv) and not any(VENDOR_LABELS.fullmatch(h) for h in hv):
            _swap_roles(d, flags, "문서에서 발행처 이름이 공급사 제목 아래, 공급사 이름이 구매자 제목 아래에 있음", review=False)
        return d
    dl = p.get("deliver_to")
    sd, si, sv = _stem((dl or {}).get("name") if isinstance(dl, dict) else None), _stem(iss["name"]), _stem(ven["name"])
    if sd and sv and si and sd == sv and sd != si:
        _swap_roles(d, flags, f"배송지 '{dl['name']}' 가 공급사와 같은 회사 (발주서의 배송지는 구매자 쪽)", review=True)
    return d


def stage_c(d, flags, pdf_text):
    """R-23: 발주서의 요청 사항이 비고(notes)에 들어간 경우 instructions 로 옮긴다 (12-07 작업지시 할 일 4, 한병준).
    PDF 글자에서 그 글 바로 앞 제목이 SPECIAL INSTRUCTIONS·REQUIREMENTS 같은 말이고, 글이 요청 문장(Please…, Send… 등)일 때만.
    합성 발주서 정답은 'Special Instructions:' 아래 조건 문장("Goods subject to inspection on arrival.")을 notes 로 두므로
    요청 문장이 아니면 옮기지 않는다. 스캔·이미지는 PDF 글자가 없어 그대로 둔다."""
    if d.get("doc_type") != "purchase_order" or not pdf_text or d.get("instructions") not in (None, ""):
        return d
    v = d.get("notes")
    if not isinstance(v, str) or not v.strip() or not INSTR_REQUEST.search(v):
        return d
    head = _heading_before(pdf_text, v)
    if head and INSTR_HEAD.fullmatch(head):
        d["instructions"], d["notes"] = v, None
        flags.add("R-23", "instructions", "fixed", before=None, after=v, reason=f"문서 제목 '{head}' 아래 글이라 비고에서 옮김")
        flags.add("R-23", "notes", "fixed", before=v, after=None, reason="요청 사항(instructions)으로 옮김")
    return d


# ---------------------------------------------------------------- 전체
def postprocess(pred, pdf_text=None, prompt_text=None):
    flags = Flags()
    if not isinstance(pred, dict):
        flags.add("R-15", "*", "review", reason=f"JSON 객체가 아님 ({type(pred).__name__})")
        return {"doc": pred, "flags": list(flags)}
    d = copy.deepcopy(pred)
    raw_dates = {}
    d, labels = stage_a(d, flags, raw_dates)          # [A]
    d = fix_po_roles(d, flags, pdf_text)              # [C] 발행처·공급사 바뀜 (R-24). 인쇄 확인·R-21 보다 먼저
    d = stage_e(d, flags, pdf_text, prompt_text, raw_dates)   # [E] (나라 통일 전의 원래 값으로 인쇄 확인)
    d = stage_b(d, flags, labels)                     # [B]
    d = stage_c(d, flags, pdf_text)                   # [C] 비고 → 요청 사항 (R-23)
    d = stage_d(d, flags, pdf_text)                   # [D] (값은 바꾸지 않음)
    order = TOP_KEYS.get(d.get("doc_type"))
    if order:
        d = {k: d[k] for k in order if k in d} | {k: v for k, v in d.items() if k not in order}
    return {"doc": d, "flags": list(flags)}


def main():
    ap = argparse.ArgumentParser(description="VLM 출력 규칙 후처리 (스키마 v0.2)")
    ap.add_argument("pred", type=Path, help="VLM 출력 JSON (run_eval 결과 파일이면 pred 를 꺼내 씀)")
    ap.add_argument("--pdf-text", type=Path)
    ap.add_argument("--prompt", default="s02", help="사용한 프롬프트 이름 (prompt.py PROMPTS)")
    ap.add_argument("-o", "--out", type=Path)
    a = ap.parse_args()
    from prompt import PROMPTS
    obj = json.loads(a.pred.read_text(encoding="utf-8"))
    pred = obj.get("pred", obj) if isinstance(obj, dict) and "raw" in obj else obj
    res = postprocess(pred, a.pdf_text.read_text(encoding="utf-8") if a.pdf_text else None, PROMPTS[a.prompt][1])
    s = json.dumps(res, ensure_ascii=False, indent=2)
    if a.out:
        a.out.write_text(s, encoding="utf-8")
    else:
        print(s)


if __name__ == "__main__":
    main()
