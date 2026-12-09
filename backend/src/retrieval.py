"""키워드 기반 RAG (W-07): 추출 JSON → 한글 칸·용어·대응 규칙. LLM을 쓰지 않는다.

입력  doc    후처리기를 거친 추출 JSON (스키마 v0.2)
      flags  후처리기 경고 목록 [{"rule": "R-10", "path": "totals.total", ...}]
      today  기준 날짜 (D-day 규칙)
출력  {"fields": [...], "terms": [...], "rules": [...], "unmatched": [...]}

  fields     칸마다 {path, group, label, raw, ko, method}
             method: format(숫자·날짜 형식만) / raw(원문 유지) / code_table(국가·통화·HS·enum)
                     / glossary(용어집만으로 끝남) / llm(LLM1이 번역, ko=None)
  terms      찾은 용어 {id, path, start, end, matched, ko, lock, same_as, explain, tier, category}. start·end는 raw 안의 위치
             category 가 product 인 것은 품목 용어다. 번역 고정에만 쓰고 무역 용어 해설에는 넣지 않는다
             lock: 문장 속 그 자리를 ko로 바꿔도 되는 용어(번역 때 고정). false면 해설·규칙에만 씀
             same_as: 규칙을 찾을 때 같은 것으로 보는 용어 id 목록
  rules      걸린 대응 규칙 {id, title, explain, todo, level, dept, glossary, evidence}
  unmatched  문장·조건 칸 중 용어가 하나도 없는 것 {path, raw}. 용어집 보강에 씀

사용: python backend/src/retrieval.py 추출.json [--today 2026-12-11]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import unicodedata
from decimal import Decimal, InvalidOperation
from pathlib import Path

import yaml

ROOT = Path(os.environ.get("TRADEPILOT_ROOT") or Path(__file__).resolve().parents[2])
GLOSSARY_DIR = Path(os.environ.get("TRADEPILOT_GLOSSARY") or ROOT / "members" / "hbj" / "rag_data" / "glossary")
ADDITIONS_FILE = ROOT / "knowledge" / "glossary_additions.yaml"
RULES_FILE = Path(os.environ.get("TRADEPILOT_RULES") or ROOT / "knowledge" / "rules.yaml")

# ---------------------------------------------------------------- 칸 분류 (경로의 번호는 [] 로 바꿔 비교)
MONEY = {"items[].unit_price", "items[].line_total", "totals.gross", "totals.discount_total", "totals.subtotal",
         "totals.freight", "totals.taxes[].amount", "totals.tax_total", "totals.total"}
RATE = {"items[].discount_rate", "items[].tax_rate", "totals.taxes[].rate"}
DATE = {"issue_date", "due_date", "delivery_date", "trade.latest_shipment_date"}
NUMBER = {"items[].quantity"}
COUNTRY = {"items[].country_of_origin", "other_fields.country_of_origin",
           "other_fields.country_of_final_destination"}
TERM_VALUE = {"payment_terms", "trade.payment_method", "other_fields.delivery_terms"}   # 값 전체가 용어면 LLM 없이 끝냄
COMPOSE = {"payment_terms", "trade.payment_method", "other_fields.payment_schedule"}      # 용어와 비율만으로 된 조건은 코드가 조립
FREE_TEXT = {"items[].description", "items[].details", "payment_instructions", "notes", "instructions", "other_text[]"}
HIDDEN = {"schema_version"}
# 회사·사람·배 이름, 주소가 들어가는 기타 칸: 원문 유지, 용어도 찾지 않음 (선사 MOL·CMA 가 무역 약어로 잡히는 것 방지)
NAME_KEY = re.compile(r"(?:^|_)(?:vessel|voyage|carrier|notify|buyer|seller|name|company|signed|signatory|salesperson|approved|"
                      r"email|e_mail|address|attn|contact|phone|tel|fax|website|web|bank)(?:_|$)")

# 용어집에 fields 가 없는 핵심 용어의 기본 칸 (members/hbj/rag_data/glossary/build_glossary.py 와 같은 표)
CATEGORY_FIELDS = {
    "field_label": ["other_fields", "other_text"],
    "payment_term": ["payment_terms", "payment_instructions", "notes", "other_text"],
    "payment_method": ["payment_instructions", "payment_terms", "trade.payment_method", "notes", "other_text"],
    "bank": ["bank.*", "payment_instructions", "other_fields", "other_text"],
    "tax_id": ["totals.taxes[].label", "other_fields", "notes", "other_text"],
    "unit": ["items[].unit"],
    "note_phrase": ["notes", "payment_instructions", "instructions", "other_text"],
    "incoterms": ["trade.incoterms.rule", "payment_terms", "notes", "other_fields", "other_text"],
    "trade_payment": ["trade.payment_method", "payment_terms", "payment_instructions", "notes", "other_text"],
    "trade_document": ["invoice_kind", "notes", "instructions", "other_fields", "other_text"],
    "transport": ["trade.*", "notes", "instructions", "other_fields", "other_text"],
}
FREE_TEXT_OK = {
    "paypal", "visa", "mastercard", "incoterms", "incoterms®", "transshipment", "transhipment", "demurrage",
    "usance", "consignee", "refund", "refunds", "warranty", "perishable", "perishables", "overdue",
    "refrigerated", "returnable", "beneficiary", "forwarder", "prepayment", "instalment", "installment",
    "unopened", "consignor", "subtotal", "sub-total", "dispatch", "guarantee", "defects",
    "escrow",                                                     # 12-09 TC-05b: 다른 뜻이 없는 결제 용어
}
# 코드표의 공식 명칭 대신 흔히 쓰는 이름, 코드표에 없는 영문 표기
COUNTRY_KO = {"미합중국": "미국"}
COUNTRY_ALIAS = {"turkey": "튀르키예", "türkiye": "튀르키예", "turkiye": "튀르키예", "uae": "아랍에미리트",
                 "us": "미국", "great britain": "영국", "england": "영국",
                 "deutschland": "독일", "pr china": "중국", "north korea": "북한", "republic of china": "대만",
                 "america": "미국", "rep korea": "대한민국"}     # 12-04 처음 보는 문서 적중률: 'America', 'Rep. Korea' 
COUNTRY_PREFIX = re.compile(r"^(?:(?:people'?s |federal |islamic |socialist )?(?:republic|rep) of|kingdom of|state of)\s+(?:the )?")
# 문장의 주제를 알려 주는 항목 (예: 'shipped within' → 출고·배송 조회). 그 자리를 ko로 바꾸면 문장이 깨지므로 고정하지 않음
LOCK_NOTES = {"note_admin_fee", "note_restocking_fee", "note_business_days", "note_proof_of_receipt",
              "note_delivery_note", "note_liquidated_damages"}
NO_LOCK = {"term_payment_due_within", "pay_quote_invoice_no", "bank_charges", "td_reason_for_export", "td_declaration",
           "tr_mode", "tr_packages", "tr_container", "tr_measurement", "tr_vessel"}
NO_LOCK_KEYS = {"deposit", "balance before shipment", "balance against", "balance against b/l copy",
                "balance against copy of b/l", "remaining balance", "down payment", "visa", "mastercard",
                "required documents", "documents required", "shipment no later than", "made in", "days after sight",
                "payment to bank account", "wire", "third-party inspection", "pre-shipment inspection", "export packing"}
# 앞뒤 문맥이 맞을 때만 인정하는 표현 ('5,000 units per month' 는 연체 이자가 아니고, 'made in two lots' 는 원산지가 아님)
LATE_WORDS = re.compile(r"\b(?:late|overdue|past due|unpaid|outstanding|interest|fees?|charged?|surcharge|penalt(?:y|ies))\b", re.I)
CARD_WORDS = re.compile(r"\b(?:cards?|pay|paid|payments?|accept(?:ed|s)?|master\s?card|amex|american express|paypal)\b", re.I)
# 참고 용어집의 한 단어 약어는 외국 기관 이름이 많아(CMA·OND 등) 무역 문서에 실제로 쓰는 것만 찾는다
REF_ACRONYMS = {"AWB", "BWT", "CAD", "CIF", "CTH", "CTSH", "CVD", "DES", "EDI", "FAS", "FOB", "GSP", "HSK", "ICAO", "ILC", "IMO",
                "OEM", "PSI", "TEU", "WTO"}
INCO_ALIAS = {"C&F": "CFR", "CNF": "CFR", "C+F": "CFR"}              # 옛 표기 → 규칙 조건에 쓰는 표준 표기
WORD_NUM = {"ten": "10", "fourteen": "14", "twenty": "20", "thirty": "30", "sixty": "60"}
AMOUNT_WORDS = re.compile(r"\b(?:hundred|thousand|million)\b.*\bonly\b", re.I | re.S)
LEVEL_ORDER = {"확인 필요": 0, "주의": 1, "참고": 2}


# ---------------------------------------------------------------- 작은 도구
def norm_path(path: str) -> str:
    """items[0].unit → items[].unit"""
    return re.sub(r"\[\d+\]", "[]", path)


def is_empty(v) -> bool:
    """null·빈 글자, 또는 안이 모두 빈 묶음."""
    if isinstance(v, dict):
        return all(is_empty(x) for x in v.values())
    if isinstance(v, list):
        return all(is_empty(x) for x in v)
    return v is None or (isinstance(v, str) and not v.strip())


def values_at(doc, path: str) -> list:
    """경로의 값 목록. [] 는 모든 원소."""
    cur = [doc]
    for key in path.split("."):
        name, many = (key[:-2], True) if key.endswith("[]") else (key, False)
        nxt = []
        for c in cur:
            v = c.get(name) if isinstance(c, dict) else None
            nxt.extend(v if many and isinstance(v, list) else [] if many else [v])
        cur = nxt
    return cur


def leaves(node, path=""):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from leaves(v, f"{path}.{k}" if path else k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from leaves(v, f"{path}[{i}]")
    elif not is_empty(node):
        yield path, node


def per_doc(v, doc_type):
    """문서 종류별 dict 면 그 문서의 값."""
    return v.get(doc_type) if isinstance(v, dict) else v


def parse_date(v):
    try:
        return dt.date.fromisoformat(str(v))
    except ValueError:
        return None


def fmt_number(v) -> str:
    """천 단위 쉼표. 소수 자릿수는 원래대로."""
    try:
        d = Decimal(str(v))
    except InvalidOperation:
        return str(v)
    if not d.is_finite():
        return str(v)
    return f"{d:,f}"


def fmt_rate(v) -> str:
    try:
        d = (Decimal(str(v)) * 100).normalize()
    except InvalidOperation:
        return str(v)
    return f"{d:f}%"


def fmt_date(v) -> str:
    d = parse_date(v)
    return f"{d.year}년 {d.month}월 {d.day}일" if d else str(v)


def is_acronym(key: str) -> bool:
    return bool(re.fullmatch(r"[A-Z0-9/&.\-]{2,8}", key)) and (
        len(re.sub(r"[^A-Za-z]", "", key)) <= 5 or bool(re.search(r"[/&.\-]", key)))


def split_keys(keys):
    """(자유 문장에서 찾는 키, 값 전체가 같을 때만 인정하는 키). build_glossary.py split_keys 와 같은 규칙에
    한 가지만 다르다: T/T·L/C·C&F 처럼 빗금이나 &가 든 약어는 일반 단어와 헷갈리지 않으므로 문장에서도 찾는다."""
    free, exact = [], []
    for k in keys:
        if not re.search(r"[A-Za-z]", k):
            continue
        acro = is_acronym(k.strip())
        short = acro and not re.search("[/&]", k) and len(re.sub(r"[^A-Za-z0-9]", "", k)) <= 2
        single = len(re.findall(r"[A-Za-z]+", k)) == 1 and not acro
        (exact if (short or single) and k.lower() not in FREE_TEXT_OK else free).append(k)
    return free, exact


def field_regex(pattern: str):
    """용어의 fields 한 개 → 경로 정규식. 'trade.*', 상위 칸(other_fields)도 포함."""
    body = re.escape(pattern).replace(r"\*", r"[^.]+(?:\.[^.]+)*" if pattern.endswith("*") else r"[^.]+")
    return re.compile("^" + body + r"(?:\[\])?(?:\..+)?$")


# ---------------------------------------------------------------- 용어집
class Term:
    __slots__ = ("id", "tier", "category", "ko", "display", "explain", "doc_types", "field_rx", "free", "exact",
                 "pattern", "status", "lock", "same_as")

    def __init__(self, e: dict, free, exact):
        self.id, self.tier, self.category = e["id"], e.get("tier") or "core", e["category"]
        self.ko, self.display, self.explain = e["ko"], e.get("display"), e.get("explain") or e.get("definition")
        self.status = e.get("status")
        same = e.get("same_as") or []
        self.same_as = [same] if isinstance(same, str) else list(same)
        self.lock = e.get("lock", e["id"] not in NO_LOCK and (e["category"] != "note_phrase" or e["id"] in LOCK_NOTES))
        self.doc_types = e.get("doc_types") or ["invoice", "purchase_order"]
        self.field_rx = [field_regex(f) for f in e.get("fields") or CATEGORY_FIELDS.get(e["category"], [])]
        self.exact = {re.sub(r"\s+", " ", k).strip().lower() for k in exact}
        self.free = [(k.split()[0].lower(), self._key_rx(k), k.isalpha() and k.isupper() and len(k) <= 4) for k in free]
        self.pattern = re.compile(e["pattern"], re.I) if e.get("pattern") else None

    @staticmethod
    def _key_rx(key: str):
        body = r"\s+".join(re.escape(w) for w in key.split())
        return re.compile(r"(?<![A-Za-z0-9])" + body + r"(?![A-Za-z0-9])", re.I)

    def allows(self, path: str, doc_type) -> bool:
        return doc_type in self.doc_types and any(rx.match(path) for rx in self.field_rx)

    def find(self, text: str, low: str):
        """(시작, 끝, 화면 표기, 숫자 패턴인지) 목록."""
        whole = re.sub(r"\s+", " ", text).strip().rstrip(":").strip().lower()
        if whole in self.exact:
            s = len(text) - len(text.lstrip())
            yield s, len(text.rstrip()), self.ko, False
        for first, rx, upper_only in self.free:
            if first not in low:
                continue
            for m in rx.finditer(text):
                # CIA·COD·OUR 같은 짧은 약어는 대문자로 적혔거나 값 전체일 때만 (our, cod 같은 일반 단어와 구분)
                if upper_only and not m.group(0).isupper() and m.group(0).lower() != whole:
                    continue
                yield m.start(), m.end(), self.ko, False
        if self.pattern:
            for m in self.pattern.finditer(text):
                end = m.end()
                if self.id == "term_within_days_of":          # 'of receipt' 같은 뒷말은 뜻이 남도록 번역에 맡김
                    end = m.start() + re.search(r"days", m.group(0), re.I).end()
                yield m.start(), end, self.render(m), True

    def lockable(self, matched: str, ko: str) -> bool:
        if not self.lock or re.sub(r"\s+", " ", matched).lower() in NO_LOCK_KEYS:
            return False
        return all(n in re.findall(r"\d+", ko) for n in re.findall(r"\d+", matched))   # 숫자가 사라지면 고정하지 않음

    def render(self, m) -> str:
        """display 의 {N}, {N1}.. 을 찾은 숫자로 채운다."""
        if not self.display or "{" not in self.display:
            return self.display or self.ko
        g = [WORD_NUM.get((x or "").lower(), x) for x in m.groups()]
        out = self.display.replace("{N}", str(g[0])) if g else self.display
        for i, x in enumerate(g, 1):
            out = out.replace(f"{{N{i}}}", str(x))
        return out


class Retriever:
    """용어집·코드표·규칙을 한 번 읽어 두고 문서마다 retrieve()를 부른다."""

    def __init__(self, glossary_dir: Path = GLOSSARY_DIR, rules_file: Path = RULES_FILE):
        g = Path(glossary_dir)
        read_yaml = lambda p: yaml.safe_load(Path(p).read_text(encoding="utf-8"))  # noqa: E731
        self.terms: list[Term] = []
        add = read_yaml(ADDITIONS_FILE) if ADDITIONS_FILE.exists() else {"terms": []}
        # 핵심 용어집에서 뺄 키 (뜻이 더 좁은 추가 용어로 옮김). 길이가 같으면 핵심 용어집이 이기므로 여기서 뺀다
        drop = {i: {k.lower() for k in ks} for i, ks in (add.get("core_key_removals") or {}).items()}
        for e in read_yaml(g / "glossary_core.yaml")["terms"]:      # 사람이 고치는 원본을 바로 읽음
            if e["id"] in drop:
                e = {**e, "keys": [k for k in e["keys"] if k.lower() not in drop[e["id"]]]}
            self.terms.append(Term(e, *split_keys(e["keys"])))
        for e in add["terms"]:
            self.terms.append(Term(e, *split_keys(e["keys"])))
        self.countries, self.currencies = {}, {}
        with open(g / "glossary_all.jsonl", encoding="utf-8") as f:
            for line in f:
                e = json.loads(line)
                if e["tier"] == "reference" and e.get("match_ok") and e.get("ko"):
                    keys = [k for k in e.get("match_keys") or [] if not re.fullmatch(r"[A-Z0-9]{2,5}", k) or k in REF_ACRONYMS]
                    self.terms.append(Term(e, keys, e.get("exact_keys") or []))
                elif e["category"] == "country" and e.get("ko"):
                    for k in e["keys"]:
                        self.countries.setdefault(k.lower(), COUNTRY_KO.get(e["ko"], e["ko"]))
                elif e["category"] == "currency" and e.get("ko"):
                    self.currencies[e["code"]["iso4217"]] = e["ko"]
        self.countries.update(COUNTRY_ALIAS)
        self.hs, self.hs6 = {}, {}
        with open(g / "hs_codes.jsonl", encoding="utf-8") as f:
            for line in f:
                e = json.loads(line)
                self.hs[e["code"]["hs"]] = e["ko"]
                if e.get("category_name"):
                    self.hs6.setdefault(e["code"]["hs6"], e["category_name"].strip("()"))
        lab = read_yaml(g / "schema_field_labels.yaml")
        self.labels = {x["path"]: x for x in lab["fields"]}
        self.other_keys = {x["key"]: x["ko"] for x in lab["other_fields_keys"]}
        self.rules = read_yaml(rules_file)["rules"]
        self._by_path: dict = {}

    # ------------------------------------------------------------ 칸 이름
    def label(self, path: str, doc_type) -> tuple[str | None, str]:
        """(묶음 이름, 칸 이름)"""
        p = norm_path(path)
        if p.startswith("other_fields."):
            key = p.split(".", 1)[1]
            return "기타 항목", self.other_keys.get(key) or self._key_label(key)
        if p == "other_text[]":
            return None, "기타 문구"
        e = self.labels.get(p) or self.labels.get(re.sub(r"^parties\.[^.]+", "parties.*", p))
        ko = per_doc(e["ko"], doc_type) if e else p.rsplit(".", 1)[-1]
        parent = re.sub(r"\[\]$", "", p.rpartition(".")[0])
        pe = self.labels.get(parent)
        group = per_doc(pe["ko"], doc_type) if pe else None
        m = re.match(r"items\[(\d+)\]", path)
        return (f"품목 {int(m.group(1)) + 1}" if m else group), ko

    def _key_label(self, key: str) -> str:
        words = key.replace("_", " ").strip().lower()
        for t in self.terms:
            if t.category == "field_label" and (
                    words in t.exact or any(rx.fullmatch(words) for _, rx, _ in t.free)):
                return t.ko
        return key.replace("_", " ")

    def country(self, text: str):
        """국가 영문 표기 → 한국어. 'Rep. of Korea', 'U.A.E.', 'Republic of India' 도 인식."""
        low = re.sub(r"\s+", " ", text.strip().lower().replace("’", "'"))
        plain = low.replace(".", "")
        bare = "".join(c for c in unicodedata.normalize("NFKD", plain) if not unicodedata.combining(c))   # México → mexico
        return (self.countries.get(low) or self.countries.get(plain)
                or self.countries.get(COUNTRY_PREFIX.sub("", plain)) or self.countries.get(bare))

    # ------------------------------------------------------------ 용어 찾기
    def _context_ok(self, text: str, s: int, e: int) -> bool:
        key = re.sub(r"\s+", " ", text[s:e]).lower()
        if key == "per month":
            return bool(LATE_WORDS.search(text))
        if key == "visa" and text.strip().lower() != "visa":         # 비자(입국 사증)와 구분
            return bool(CARD_WORDS.search(text))
        if key == "made in" and text[e:].strip(" :"):                # 뒤에 나라 이름이 와야 함
            words = re.findall(r"[^\s,;:()]+", text[e:])[:5]
            words = words[1:] if words and words[0].lower() == "the" else words
            return any(self.country(" ".join(words[:n]).rstrip(".")) for n in range(1, len(words) + 1))
        return True

    def find_terms(self, text: str, path: str, doc_type) -> list[dict]:
        """긴 표현 우선, 길이가 같으면 핵심 용어집 우선. 고정할 용어끼리, 고정하지 않는 용어끼리는 겹치지 않는다."""
        p = norm_path(path)
        cand = self._by_path.get((p, doc_type))
        if cand is None:
            cand = [t for t in self.terms if t.allows(p, doc_type)]
            if len(self._by_path) < 2000:
                self._by_path[p, doc_type] = cand
        low, hits = text.lower(), []
        for order, t in enumerate(cand):
            hits += [(s, e, ko, not pat, order, t) for s, e, ko, pat in t.find(text, low)
                     if e > s and self._context_ok(text, s, e)]
        hits.sort(key=lambda h: (-(h[1] - h[0]), h[5].tier != "core", h[3], h[4]))
        taken, out = {True: [], False: []}, []
        for s, e, ko, _, _, t in hits:
            lock = t.lockable(text[s:e], ko)
            if any(s < b and a < e for a, b in taken[lock]) or any(
                    o["id"] == t.id and s < o["end"] and o["start"] < e for o in out):
                continue
            taken[lock].append((s, e))
            out.append({"id": t.id, "path": path, "start": s, "end": e, "matched": text[s:e], "ko": ko,
                        "lock": lock, "same_as": t.same_as, "explain": t.explain, "tier": t.tier, "category": t.category})
        return sorted(out, key=lambda h: h["start"])

    # ------------------------------------------------------------ 칸 하나
    def field(self, path: str, value, doc_type) -> tuple[dict, list[dict]]:
        p = norm_path(path)
        group, label = self.label(path, doc_type)
        f = {"path": path, "group": group, "label": label, "raw": value, "ko": None, "method": "raw"}

        def done(ko, method, terms=()):
            f["ko"], f["method"] = ko, method
            return f, list(terms)

        if p in MONEY or p in NUMBER:
            return done(fmt_number(value), "format")
        if p in RATE:
            return done(fmt_rate(value), "format")
        if p in DATE:
            return done(fmt_date(value), "format")
        if not isinstance(value, str):
            return done(str(value), "raw")
        text = value.strip()
        enum = (self.labels.get(p) or {}).get("values")
        if enum and text in enum:
            return done(enum[text], "code_table", self.find_terms(value, path, doc_type))
        if p in COUNTRY or re.fullmatch(r"parties\.[^.]+\.country", p):
            ko = self.country(text)
            return done(ko or text, "code_table" if ko else "raw")
        if p == "currency":
            ko = self.currencies.get(text.upper())
            return done(f"{ko}({text})" if ko else text, "code_table" if ko else "raw")
        if p == "items[].hs_code":
            ko = self.hs_name(text)
            return done(f"{text} ({ko})" if ko else text, "code_table" if ko else "raw")

        if p.startswith("other_fields.") and NAME_KEY.search(p.split(".", 1)[1]):
            return done(text, "raw")
        if p == "other_text[]":                                      # 따로 떨어진 나라 이름 ('Korea', 'of Korea')
            ko = self.country(re.sub(r"^of\s+", "", text, flags=re.I))
            if ko:
                return done(ko, "code_table")
        terms = self.find_terms(value, path, doc_type)
        locked = [t for t in terms if t["lock"]]
        rest = cut(value, locked)
        # 'By D/P', 'CAD (Cash Against Documents)' 처럼 한 용어만 있는 값
        whole = len({t["id"] for t in locked}) == 1 and not re.search(r"\w", re.sub(r"^\s*by\b", "", rest, flags=re.I))
        if whole and (p in TERM_VALUE or p in FREE_TEXT or p in ("items[].unit", "totals.taxes[].label", "trade.incoterms.rule")):
            return done(locked[0]["ko"], "glossary", terms)
        if p in COMPOSE and locked:
            ko = compose(value, locked)
            if ko:
                return done(ko, "glossary", terms)
        if p == "other_fields.delivery_terms":                       # 조건만 바꾸고 지명은 원문 유지
            return done(replace_terms(value, locked), "glossary" if locked else "raw", terms)
        if p in TERM_VALUE and not locked and re.fullmatch(r"(?:by\s+)?\S+", text, re.I):
            return done(text, "raw", terms)                          # 모르는 약어·한 단어(A/P, CREDIT)는 LLM 이 뜻을 지어내므로 원문 유지
        if p in TERM_VALUE or p in FREE_TEXT:
            return done(None, "llm", terms) if needs_translation(text) else done(text, "raw", terms)
        if p.startswith("other_fields.") and is_sentence(text):
            return done(None, "llm", terms)
        return done(text, "raw", terms)

    def hs_name(self, code: str):
        digits = re.sub(r"\D", "", code)
        return self.hs.get(digits) or (self.hs6.get(digits[:6]) if len(digits) >= 6 else None)

    # ------------------------------------------------------------ 대응 규칙
    def match_rules(self, doc: dict, flags, term_ids: set, today: dt.date) -> list[dict]:
        doc_type, out = doc.get("doc_type"), []
        for r in self.rules:
            if doc_type not in (r.get("doc_types") or ["invoice", "purchase_order"]):
                continue
            ev = self._when(r["when"], doc, flags, term_ids, today)
            if ev is None:
                continue
            out.append({"id": r["id"], "title": r["title"], "explain": per_doc(r["explain"], doc_type),
                        "todo": per_doc(r["todo"], doc_type), "level": per_doc(r["level"], doc_type),
                        "dept": per_doc(r["dept"], doc_type), "glossary": r.get("glossary") or [], "evidence": ev})
        return sorted(out, key=lambda r: LEVEL_ORDER.get(r["level"], 9))

    @staticmethod
    def _when(w: dict, doc, flags, term_ids, today):
        """조건이 모두 맞으면 근거 목록, 아니면 None."""
        ev = []
        for k, v in w.items():
            if k == "flag":
                # 문서 전체 표시(path "*", 예: 스캔 문서라 인쇄 확인 불가)는 칸의 문제가 아니므로 path: "*" 로 적은 규칙만 받는다
                hit = [f for f in flags if f.get("rule") == v and (f.get("path") == w["path"] if "path" in w else f.get("path") != "*")]
                ev += [{"path": f.get("path"), "reason": f.get("reason")} for f in hit]
            elif k == "path":
                continue
            elif k == "missing":
                hit = all(is_empty(x) for p in v for x in values_at(doc, p))
                ev += [{"path": p, "reason": "값 없음"} for p in v]
            elif k == "present":
                hit = any(not is_empty(x) for x in values_at(doc, v))
                ev.append({"path": v, "reason": "값 있음"})
            elif k == "equals":
                hit = all(x in [INCO_ALIAS.get(y.upper(), y) if isinstance(y, str) and p == "trade.incoterms.rule" else y
                                for y in values_at(doc, p)] for p, x in v.items())
                ev += [{"path": p, "reason": f"값 = {x}"} for p, x in v.items()]
            elif k == "glossary":
                hit = [t for t in v if t in term_ids]
                ev += [{"term": t} for t in hit]
            elif k == "dday":
                d = parse_date(next(iter(values_at(doc, v["field"])), None))
                n = (d - today).days if d else None
                hit = n is not None and v.get("min", n) <= n <= v.get("max", n)
                ev.append({"path": v["field"], "reason": f"남은 날 {n}일", "days": n})
            else:
                raise ValueError(f"모르는 규칙 조건: {k}")
            if not hit:
                return None
        return ev

    # ------------------------------------------------------------ 전체
    def retrieve(self, doc: dict, flags=None, today: dt.date | None = None) -> dict:
        doc_type = doc.get("doc_type")
        fields, terms, unmatched = [], [], []
        for path, value in leaves(doc):
            if norm_path(path) in HIDDEN:
                continue
            f, ts = self.field(path, value, doc_type)
            fields.append(f)
            terms += ts
            # 품목명은 용어집 대상이 아님. 조건 칸의 모르는 약어는 원문으로 두지만 미등록으로 기록
            if not ts and not path.startswith("items[") and (f["method"] == "llm" or norm_path(path) in TERM_VALUE):
                unmatched.append({"path": path, "raw": value})
        rules = self.match_rules(doc, flags or [], {x for t in terms for x in (t["id"], *t["same_as"])},
                                 today or dt.date.today())
        return {"fields": fields, "terms": terms, "rules": rules, "unmatched": unmatched}


def cut(text: str, terms) -> str:
    """용어 자리를 지운 나머지."""
    for t in sorted(terms, key=lambda t: -t["start"]):
        text = text[:t["start"]] + " " + text[t["end"]:]
    return text


GLUE = re.compile(r"(?:\s|[,;:/().&+-]|\d+(?:\.\d+)?\s*%|\b\d{1,3}\s+days?\b|\bpayment(?=\s+by\b)|\b(?:by|at|via|and|the|of|in|on|with|USD|EUR|GBP|JPY|CNY|KRW)\b)*", re.I)


def compose(text: str, locked) -> str | None:
    """용어·비율·이음말만으로 된 조건을 원문 순서대로 조립한다. 다른 낱말이 있으면 None (LLM 이 번역).
    'T/T 30% in advance, 70% against copy of B/L' → '전신환 송금(T/T) 30% 선지급, 70% 선하증권(B/L) 사본을 받고 지급'"""
    out, pos, prev = "", 0, False
    for t in sorted(locked, key=lambda t: t["start"]) + [None]:
        gap = text[pos:t["start"]] if t else text[pos:]
        if not GLUE.fullmatch(gap):
            return None
        gap = re.sub(r"\b(?:by|at|via|and|the|of|in|on|with)\b", " ", gap, flags=re.I)
        gap = re.sub(r"(\d+)\s+days?\b", r"\1일", re.sub(r"\bpayment\b", " ", gap, flags=re.I), flags=re.I)
        gap = re.sub(r"(\d)\s+%", r"\1%", re.sub(r"\s+", " ", gap))
        glue = " " if out.endswith(("잔금", "선금")) else ", "            # 용어 둘이 바로 이어지면 쉼표로 나눔 ('잔금 선적 전 지급'은 한 덩어리)
        out += glue if prev and t and not gap.strip() else gap
        if t:
            out, pos, prev = out + t["ko"], t["end"], True
    out = re.sub(r"\s+([,;)])", r"\1", re.sub(r"\s+", " ", out))
    return re.sub(r"\(\s+", "(", out).strip(" ,;.")


def replace_terms(text: str, terms) -> str:
    for t in sorted(terms, key=lambda t: -t["start"]):
        text = text[:t["start"]] + t["ko"] + text[t["end"]:]
    return text.strip()


def needs_translation(text: str) -> bool:
    """영어 낱말이 없는 값(번호·전화·웹 주소)과 글자로 쓴 금액(SAY US DOLLARS ... ONLY)은 번역하지 않는다."""
    if AMOUNT_WORDS.search(text):
        return False
    if re.fullmatch(r"\S*(?:@|www\.|https?://)\S*", text, re.I):
        return False
    return bool(re.search(r"[A-Za-z]{2,}", text))


def is_sentence(text: str) -> bool:
    """정해 두지 않은 칸에 들어온 문장 (이름·번호는 원문 유지)."""
    words = re.findall(r"[A-Za-z][A-Za-z'\-]*", text)
    return len(words) >= 5 and sum(w[0].islower() for w in words) >= 3


def main():
    ap = argparse.ArgumentParser(description="키워드 RAG: 추출 JSON → 한글 칸·용어·규칙")
    ap.add_argument("json", help="추출 JSON. 후처리기 결과 {doc, flags} 도 됨")
    ap.add_argument("--today", type=dt.date.fromisoformat, default=None)
    a = ap.parse_args()
    d = json.loads(Path(a.json).read_text(encoding="utf-8"))
    doc, flags = (d["doc"], d.get("flags")) if "doc" in d else (d, [])
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(Retriever().retrieve(doc, flags, a.today), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
