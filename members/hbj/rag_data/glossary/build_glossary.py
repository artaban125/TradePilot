"""TradePilot 용어집 통합 빌드 + 정합성 검증.

원천(members/hbj/rag_data/raw/, git 제외) 12종을 하나의 스키마로 합쳐 아래 파일을 만든다.
  glossary_all.jsonl    용어 전체 (핵심 + 스키마 칸 이름 + 기존 용어집 4종 + 코드표)
  hs_codes.jsonl        관세청 HS부호 2026 (12,469건, 용량 때문에 분리)
  trade_qa.jsonl        KOTRA 무역투자 질의응답 (용어가 아닌 참고 지식)
  validation_report.md  원천별 정합성 검증 + 추출 JSON 스키마(v0.1) 정합성 + 문서 데이터 대비 적중률

추출 JSON 스키마(schemas/*.schema.json, v0.1)를 기준으로
  - 핵심 용어마다 찾을 칸(fields)을 정하고 (칸별 매칭),
  - schema_field_labels.yaml(칸 이름 번역표)이 스키마의 모든 칸을 덮는지 검사한다.

실행 (저장소 루트에서):
  pip install pyyaml openpyxl pypdf olefile
  python members/hbj/rag_data/glossary/build_glossary.py
"""
from __future__ import annotations

import collections
import csv
import hashlib
import html
import io
import json
import re
import struct
import sys
import zlib
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
RAW = HERE.parent / "raw"          # members/hbj/rag_data/raw (git 제외, rag_data/.gitignore)
SCHEMA_DIR = ROOT / "schemas"      # 읽기만 함
OUT = HERE

# 핵심 용어가 fields를 따로 적지 않았을 때 찾는 칸 (스키마 v0.1 경로, '*'는 아무 칸)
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
CODE_TABLE_FIELDS = {
    "country": ["parties.*.country", "items[].country_of_origin"],
    "currency": ["currency"],
    "payment_means_code": ["payment_instructions", "trade.payment_method"],
    "unit_code": ["items[].unit"],
    "hs_code": ["items[].hs_code"],
}

SOURCES = {
    "core": {"name": "TradePilot 핵심 용어집 (팀 작성)", "file": "glossary_core.yaml", "url": None, "license": "팀 작성"},
    "schema_labels": {"name": "추출 JSON 스키마 v0.1 칸 이름 번역표 (팀 작성)", "file": "schema_field_labels.yaml", "url": None,
                      "license": "팀 작성"},
    "motie": {"name": "산업통상부_무역위원회홈페이지_단어사전 (2024-08-31)", "file": "motie_tradecommission_dict_20240831.csv",
              "url": "https://www.data.go.kr/data/15134089/fileData.do", "license": "이용허락범위 제한 없음"},
    "ksure": {"name": "한국무역보험공사_무역보험용어집 (2020-09-07)", "file": "ksure_glossary_20200907.csv",
              "url": "https://www.data.go.kr/data/15064534/fileData.do", "license": "이용허락범위 제한 없음"},
    "kotra": {"name": "대한무역투자진흥공사_국제비즈니스관련 용어정리 (2023-01-01)", "file": "kotra_intl_business_terms_20230101.hwp",
              "url": "https://www.data.go.kr/data/15004095/fileData.do", "license": "이용허락범위 제한 없음"},
    "motie2013": {"name": "산업통상부_통상 용어 정보 (통상관련 용어집, 2013-06-11, PDF)", "file": "motie_trade_policy_terms_2013.pdf",
                  "url": "https://www.data.go.kr/data/3077130/fileData.do", "license": "공공누리 제3유형 (출처표시, 변경금지)"},
    "mofa": {"name": "외교부_국가_지역별 표준코드 (2026-07-15)", "file": "mofa_country_codes_20260715.csv",
             "url": "https://www.data.go.kr/data/15076566/fileData.do", "license": "이용허락범위 제한 없음"},
    "kf": {"name": "한국국제교류재단_국가코드 (2024-12-31)", "file": "kf_country_codes_20241231.csv",
           "url": "https://www.data.go.kr/data/15147101/fileData.do", "license": "이용허락범위 제한 없음"},
    "gobiz": {"name": "중소벤처기업진흥공단_고비즈코리아 통화정보", "file": "gobiz_currency_codes.csv",
              "url": "https://www.data.go.kr/data/15132493/fileData.do", "license": "이용허락범위 제한 없음"},
    "en16931": {"name": "EN16931 code lists values v18 (EU, 2026-11-15 적용)", "file": "en16931_codelists_v18.xlsx",
                "url": "https://ec.europa.eu/digital-building-blocks/sites/spaces/DIGITAL/pages/467108974/Registry+of+supporting+artefacts+to+implement+EN16931",
                "license": "EU 공개 코드 목록 (원 코드표는 UN/CEFACT·ISO)"},
    "peppol": {"name": "Peppol BIS Billing 3.0 UNCL4461 (검증 대조용)", "file": "peppol_uncl4461.html",
               "url": "https://docs.peppol.eu/poacc/billing/3.0/codelist/UNCL4461/", "license": "공개 문서"},
    "kcs_hs": {"name": "관세청_HS부호 (2026-01-01)", "file": "kcs_hs_codes_2026.xlsx",
               "url": "https://www.data.go.kr/data/15049722/fileData.do", "license": "공공누리 제1유형 (출처표시)"},
    "kotra_qa": {"name": "대한무역투자진흥공사_무역투자 질의응답 데이터셋 (2025-11-13)", "file": "kotra_trade_qa_20251113.csv",
                 "url": "https://www.data.go.kr/data/15151938/fileData.do", "license": "이용허락범위 제한 없음"},
    "corpus": {"name": "서버 문서 데이터 tradepilot_ft_v2/clean 표현 추출 (17,139건)", "file": "tradepilot_ft_v2_corpus_terms.json",
               "url": "ws157:/data/dgu/DA1_TradePilot_LLM_V1/TradePilot/data/train/tradepilot_ft_v2/", "license": "팀 데이터"},
}

REPORT: dict[str, list[str]] = collections.defaultdict(list)


def note(section: str, line: str) -> None:
    REPORT[section].append(line)


def src(key: str, row=None) -> dict:
    s = SOURCES[key]
    d = {"dataset": key, "name": s["name"], "url": s["url"], "license": s["license"]}
    if row is not None:
        d["row"] = row
    return d


def read_text(path: Path) -> tuple[str, str]:
    b = path.read_bytes()
    for enc in ("utf-8-sig", "cp949"):
        try:
            return b.decode(enc), enc
        except UnicodeDecodeError:
            continue
    raise ValueError(f"인코딩 판별 실패: {path}")


def md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


HANGUL = re.compile(r"[가-힣]")
HANJA_BRACKET = re.compile(r"\s*\[[^\]]*[一-鿿][^\]]*\]")
LATIN_KEY = re.compile(r"[A-Za-z]")


def clean_ws(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(s or "")).strip()


# ──────────────────────────────────────────────
# 분류·매칭 가능 여부 판정
# ──────────────────────────────────────────────
CATEGORY_RULES = [
    ("incoterms", r"\b(EXW|FCA|FAS|FOB|CFR|CIF|CPT|CIP|DAP|DPU|DDP|DDU|DAT|DES|DEQ|DAF|C&F|Incoterms?)\b|인도조건|인도가격|인코텀즈|정형거래"),
    ("trade_document", r"선하증권|B/L|송장|증명서|운송장|선적서류|포장명세|Invoice|Certificate|Waybill|Packing"),
    ("trade_payment", r"신용장|L/C|추심|환어음|송금|결제|D/P|D/A|매입은행|네고|Collection|Credit\b|Usance|유산스|일람"),
    ("transport", r"선적|운송|선박|항구|컨테이너|하역|양하|화물|용선|해운|항공|본선|선복|운임|Freight|Cargo|Shipment|Charter"),
    ("customs", r"관세|통관|보세|세관|\bHS\b|원산지|환급|Customs|Tariff|Duty|Origin"),
    ("insurance", r"보험|해손|보상|Insurance|Average"),
    ("trade_remedy", r"덤핑|상계관세|세이프가드|긴급수입|보조금|산업피해|무역구제|재심|Dumping|Safeguard|Subsid"),
    ("contract", r"계약|입찰|청약|승낙|Contract|Bid|Offer"),
    ("legal", r"소송|법원|가압류|가처분|파산|중재|소구|저당|질권|채권자|채무자|명령|Arbitration|Bankrupt"),
    ("finance", r"금리|이자|대출|채권|채무|금융|자본|증권|투자|환율|외환|Loan|Interest|Finance|Bond"),
    ("intl_org_agreement", r"WTO|GATT|FTA|협정|기구|라운드|OECD|APEC|\bUN|회의|협약|기금|원조|ODA|Agreement|Organization|Round"),
]
RELEVANT = {"incoterms", "trade_document", "trade_payment", "transport", "customs", "insurance"}


def classify(text: str) -> str:
    for cat, pat in CATEGORY_RULES:
        if re.search(pat, text, re.I):
            return cat
    return "general"


FREE_TEXT_OK = {  # 한 단어지만 자유 문장에서 매칭해도 뜻이 분명한 키
    "paypal", "visa", "mastercard", "incoterms", "incoterms®", "transshipment", "transhipment", "demurrage",
    "usance", "consignee", "refund", "refunds", "warranty", "perishable", "perishables", "overdue",
    "refrigerated", "returnable", "beneficiary", "forwarder", "prepayment", "instalment", "installment",
    "unopened", "consignor", "subtotal", "sub-total", "dispatch", "guarantee", "defects",
}


def split_keys(keys: list[str]) -> tuple[list[str], list[str]]:
    """match_keys: 자유 문장에서 매칭 / exact_keys: 칸 이름·값 전체가 같을 때만 매칭."""
    mk, ek = [], []
    for k in keys:
        f = set(key_flags(k))
        if "no_latin" in f:
            continue
        if ({"short_acronym", "single_common_word"} & f) and k.lower() not in FREE_TEXT_OK:
            ek.append(k)
        else:
            mk.append(k)
    return mk, ek


def key_flags(key: str) -> list[str]:
    flags = []
    k = key.strip()
    if not LATIN_KEY.search(k):
        flags.append("no_latin")
    words = re.findall(r"[A-Za-z]+", k)
    is_acronym = bool(re.fullmatch(r"[A-Z0-9/&.\-]{2,8}", k)) and (
        len(re.sub(r"[^A-Za-z]", "", k)) <= 5 or bool(re.search(r"[/&.\-]", k)))
    if is_acronym and len(re.sub(r"[^A-Za-z0-9]", "", k)) <= 2:
        flags.append("short_acronym")
    if len(words) == 1 and not is_acronym:
        flags.append("single_common_word")
    return flags


# ──────────────────────────────────────────────
# 원천별 로더
# ──────────────────────────────────────────────
def load_core() -> list[dict]:
    d = yaml.safe_load((HERE / SOURCES["core"]["file"]).read_text(encoding="utf-8"))
    out = []
    ids = collections.Counter(t["id"] for t in d["terms"])
    for k, c in ids.items():
        if c > 1:
            note("core", f"중복 id: {k} ({c}회)")
    for t in d["terms"]:
        missing = [f for f in ("id", "category", "keys", "ko", "explain") if not t.get(f)]
        if missing:
            note("core", f"{t.get('id')}: 필수 칸 누락 {missing}")
        if t.get("pattern"):
            try:
                re.compile(t["pattern"], re.I)
            except re.error as e:
                note("core", f"{t['id']}: pattern 오류 {e}")
        out.append({
            "id": t["id"], "tier": "core", "category": t["category"], "status": t.get("status"),
            "keys": t["keys"], "pattern": t.get("pattern"), "ko": t["ko"], "display": t.get("display"),
            "explain": t["explain"], "definition": None, "doc_types": t.get("doc_types") or ["invoice", "purchase_order"],
            "fields": t.get("fields") or CATEGORY_FIELDS.get(t["category"], []),
            "schema_field": t.get("schema_field"), "schema_value": t.get("schema_value"),
            "code": t.get("code"), "note": t.get("note"), "refs": t.get("refs") or [],
            "match_ok": True, "flags": [], "source": src("core"),
        })
        out[-1]["match_keys"], out[-1]["exact_keys"] = split_keys(t["keys"])
    note("core", f"항목 {len(out)}개, 카테고리별 {dict(collections.Counter(e['category'] for e in out))}")
    note("core", f"상태별 {dict(collections.Counter(e['status'] for e in out))}")
    return out


def load_motie() -> list[dict]:
    p = RAW / SOURCES["motie"]["file"]
    text, enc = read_text(p)
    rows = list(csv.reader(io.StringIO(text)))
    head, body = rows[0], rows[1:]
    note("motie", f"인코딩 {enc}, 컬럼 {head}, 행 {len(body)}")
    seqs = [int(r[0]) for r in body if r[0].isdigit()]
    gaps = sorted(set(range(1, max(seqs) + 1)) - set(seqs))
    note("motie", f"순번 1~{max(seqs)}, 누락 {len(gaps)}개{(' ' + str(gaps[:10])) if gaps else ''}")
    bad = [r for r in body if len(r) != 5]
    note("motie", f"컬럼 수 이상 행 {len(bad)}개")
    for i, name in enumerate(head):
        n = sum(1 for r in body if len(r) > i and not r[i].strip())
        if n:
            note("motie", f"빈 값: {name} {n}개")
    dup_abbr = [k for k, c in collections.Counter(r[1].strip().lower() for r in body).items() if c > 1]
    dup_ko = [k for k, c in collections.Counter(r[2].strip() for r in body).items() if c > 1]
    note("motie", f"약자 중복 {len(dup_abbr)}개 {dup_abbr[:8]}, 한글 단어 중복 {len(dup_ko)}개 {dup_ko[:8]}")
    out = []
    for r in body:
        seq, abbr, ko, en, desc = [clean_ws(x) for x in r[:5]]
        keys = list(dict.fromkeys([k for k in (abbr, en) if k]))
        cat = classify(f"{ko} {en} {abbr} {desc[:150]}")
        flags = sorted({f for k in keys for f in key_flags(k)})
        out.append(mk_ref("motie", seq, keys, ko, desc, cat, flags, abbr=abbr if abbr != en else None, en=en))
    return out


def mk_ref(srckey, row, keys, ko, desc, cat, flags, abbr=None, en=None) -> dict:
    tier = "reference" if cat in RELEVANT else "low"
    if ko and not HANGUL.search(ko):  # 한글 없는 표제어(영문만)는 ko로 쓰지 않음
        keys = list(dict.fromkeys(keys + [ko]))
        ko = None
        flags = sorted(set(flags) | {"no_korean_term"})
    mk, ek = split_keys(keys)
    match_ok = tier == "reference" and bool(mk)
    if desc and len(desc) > 300:
        flags = sorted(set(flags) | {"long_definition"})
    if re.search(r"\b(DES|DEQ|DAF|DDU|DAT)\b|Incoterms\s*(19|20[01])\d", f"{' '.join(keys)} {desc}"):
        flags = sorted(set(flags) | {"outdated_incoterms"})
    return {
        "id": f"{srckey}_{int(row):04d}" if str(row).isdigit() else f"{srckey}_{row}",
        "tier": tier, "category": cat, "status": None, "keys": keys, "pattern": None,
        "ko": ko, "display": None, "explain": None, "definition": desc or None,
        "abbr": abbr, "en": en, "doc_types": None, "code": None, "refs": [],
        "match_ok": match_ok, "match_keys": mk if match_ok else [], "exact_keys": ek if tier == "reference" else [],
        "flags": flags, "source": src(srckey, row),
    }


PAREN = re.compile(r"\(([^()]*)\)")


def split_ko_en(raw: str) -> tuple[str, list[str]]:
    """'선측인도조건 [船側引渡條件] (FAS)' -> ('선측인도조건', ['FAS'])"""
    s = HANJA_BRACKET.sub("", raw).strip()
    keys = []
    for m in PAREN.finditer(s):
        inner = m.group(1)
        for part in re.split(r"[,;]| or ", inner):
            part = part.strip(" :")
            if LATIN_KEY.search(part) and not HANGUL.search(part):
                keys.append(part)
    ko = PAREN.sub("", s).strip()
    ko = re.sub(r"\s+", " ", ko)
    if not HANGUL.search(ko) and LATIN_KEY.search(ko):  # 영문 표제어 자체
        keys.insert(0, ko.split(" (")[0].strip())
    return ko, list(dict.fromkeys(keys))


def load_ksure() -> list[dict]:
    p = RAW / SOURCES["ksure"]["file"]
    text, enc = read_text(p)
    rows = list(csv.reader(io.StringIO(text)))
    head, body = rows[0], rows[1:]
    note("ksure", f"인코딩 {enc} (UTF-8 아님), 컬럼 {head}, 행 {len(body)}")
    note("ksure", f"컬럼 수 이상 행 {sum(1 for r in body if len(r) != 3)}개")
    heads = [r[1].strip() for r in body]
    dups = [k for k, c in collections.Counter(heads).items() if c > 1]
    note("ksure", f"표제어 완전 중복 {len(dups)}개 {dups}")
    hanja = sum(1 for h in heads if HANJA_BRACKET.search(h))
    ent = sum(1 for r in body if re.search(r"&#?\w+;", r[2]))
    note("ksure", f"표제어 한자 병기 {hanja}개 (제거), 설명에 HTML 엔티티 {ent}개 (복원)")
    lens = sorted(len(r[2]) for r in body)
    note("ksure", f"설명 길이 중앙값 {lens[len(lens)//2]}자, 최대 {lens[-1]}자, 20자 미만 {sum(1 for x in lens if x < 20)}개")
    out, nokey = [], 0
    for r in body:
        seq, head_, desc = r[0].strip(), r[1], clean_ws(r[2])
        ko, keys = split_ko_en(head_)
        if not keys:
            nokey += 1
        cat = classify(f"{ko} {' '.join(keys)} {desc[:150]}")
        flags = sorted({f for k in keys for f in key_flags(k)} | ({"no_english_key"} if not keys else set()))
        e = mk_ref("ksure", seq, keys, ko, desc, cat, flags)
        out.append(e)
    note("ksure", f"영문 키가 없는 항목 {nokey}개 / {len(body)}개 → 키워드 매칭 불가, ko·definition 참고용")
    ko_dup = [k for k, c in collections.Counter(e["ko"] for e in out).items() if c > 1]
    note("ksure", f"한자 제거 후 한글 표제어 중복 {len(ko_dup)}개 {ko_dup[:10]}")
    return out


def hwp5_paragraphs(path: Path) -> list[str]:
    import olefile
    f = olefile.OleFileIO(str(path))
    hdr = f.openstream("FileHeader").read()
    compressed = hdr[36] & 1
    secs = sorted([e for e in f.listdir() if e[0] == "BodyText"], key=lambda e: int(e[1][7:]))
    paras = []
    for s in secs:
        d = f.openstream(s).read()
        if compressed:
            d = zlib.decompress(d, -15)
        i = 0
        while i < len(d):
            h = struct.unpack_from("<I", d, i)[0]
            tag, size = h & 0x3FF, (h >> 20) & 0xFFF
            i += 4
            if size == 0xFFF:
                size = struct.unpack_from("<I", d, i)[0]
                i += 4
            if tag == 67:  # HWPTAG_PARA_TEXT
                raw, chars, j = d[i:i + size], [], 0
                while j < len(raw):
                    c = struct.unpack_from("<H", raw, j)[0]
                    if c < 32:
                        if c in (0, 10, 13, 24, 25, 26, 27, 28, 29, 30, 31):
                            j += 2
                        else:
                            j += 16
                        continue
                    chars.append(chr(c))
                    j += 2
                paras.append("".join(chars))
            i += size
    return paras


def load_kotra() -> list[dict]:
    p = RAW / SOURCES["kotra"]["file"]
    sig = p.read_bytes()[:8]
    note("kotra", f"파일 서명 {sig.hex()} → {'HWP5(OLE) 바이너리, 확장자 .hwpx와 불일치' if sig.startswith(bytes.fromhex('d0cf11e0')) else '기타'}")
    paras = [x.strip() for x in hwp5_paragraphs(p)]
    note("kotra", f"문단 {len(paras)}개")
    # 목차(앞부분)와 본문 분리: 본문 첫 섹션 '[가]' 단독 줄
    starts = [i for i, x in enumerate(paras) if x == "[가]"]
    body_start = starts[-1] if starts else 0
    toc = paras[:body_start]
    toc_n = 0
    for x in toc:
        toc_n += len(re.findall(r"(?:^|\s)(\d+)\.\S", x))
    body = paras[body_start:]
    entries, cur, section = [], None, None
    for x in body:
        if not x:
            continue
        m_sec = re.fullmatch(r"\[([가-힣A-Z])\]", x)
        if m_sec:
            section = m_sec.group(1)
            continue
        m = re.fullmatch(r"(\d+)\.\s*(.+)", x)
        if m and len(x) < 120:
            cur = {"no": int(m.group(1)), "section": section, "head": m.group(2).strip(), "lines": []}
            entries.append(cur)
            continue
        if cur is not None:
            cur["lines"].append(x)
    note("kotra", f"목차 번호 {toc_n}개, 본문 파싱 항목 {len(entries)}개")
    out = []
    for n, e in enumerate(entries, 1):
        head = e["head"]
        lines = e["lines"]
        ko, keys = split_ko_en(head)
        # 두 번째 줄이 '한글   English' 형태면 대역어
        if lines and re.search(r"\S\s{2,}\S", lines[0]) and len(lines[0]) < 120:
            left, right = re.split(r"\s{2,}", lines[0], maxsplit=1)
            if HANGUL.search(left) and LATIN_KEY.search(right):
                ko = HANJA_BRACKET.sub("", left).strip()
                keys = list(dict.fromkeys(keys + [right.strip()]))
                lines = lines[1:]
            elif HANGUL.search(left) and not right.strip():
                lines = lines[1:]
        elif lines and HANGUL.search(lines[0]) and not LATIN_KEY.search(lines[0]) and len(lines[0]) < 25 and not HANGUL.search(head):
            ko = lines[0].strip()
            lines = lines[1:]
        if not HANGUL.search(ko):
            ko = None
        desc = clean_ws(" ".join(lines))
        for lead in filter(None, (ko, head)):
            if desc.startswith(lead):
                desc = desc[len(lead):].strip()
        cat = classify(f"{ko or ''} {' '.join(keys)} {desc[:150]}")
        flags = sorted({f for k in keys for f in key_flags(k)} | ({"no_english_key"} if not keys else set())
                       | ({"no_korean_term"} if not ko else set()) | ({"empty_definition"} if not desc else set()))
        out.append(mk_ref("kotra", n, keys, ko, desc, cat, flags))
    empty = sum(1 for e in out if not e["definition"])
    note("kotra", f"설명 비어 있는 항목 {empty}개, 한글 용어 없는 항목 {sum(1 for e in out if not e['ko'])}개")
    kd = [k for k, c in collections.Counter((e["ko"] or "") for e in out).items() if c > 1 and k]
    note("kotra", f"한글 표제어 중복 {len(kd)}개 {kd[:10]}")
    note("kotra", "중복 원인: 같은 용어가 국문 섹션([가]~[하])과 영문 섹션([A]~[W])에 두 번 실림 → 두 항목 모두 보존, ko로 묶어 사용")
    return out


def load_motie2013() -> list[dict]:
    from pypdf import PdfReader
    p = RAW / SOURCES["motie2013"]["file"]
    r = PdfReader(str(p))
    pages = {i + 1: (pg.extract_text() or "") for i, pg in enumerate(r.pages)}
    note("motie2013", f"페이지 {len(pages)}쪽")
    idx_ko, idx_en = [], []
    for pno in range(130, len(pages) + 1):
        pend = ""
        for ln in pages[pno].splitlines():
            ln = (pend + " " + ln).strip() if pend else ln
            m = re.match(r"^(.*?)\s*[·․]{3,}\s*(\d+)\s*$", ln)
            if m:
                (idx_ko if HANGUL.search(m.group(1)[:1] or "") or HANGUL.search(m.group(1)) and not re.match(r"[A-Za-z]", m.group(1)) else idx_en).append(m.group(1).strip())
                pend = ""
            elif ln.strip() and not re.fullmatch(r"[ㄱ-ㅎ]|[A-Z]|찾아보기.*|\d+|.*Dictionary of Trade.*|통상\s*관련\s*용어집|.*\d+\s*$", ln.strip()) and len(ln) < 60:
                pend = ln.strip()
            else:
                pend = ""
    note("motie2013", f"색인 표제어: 국문 {len(idx_ko)}개, 영문 {len(idx_en)}개")
    anchors = sorted(set(idx_ko), key=len, reverse=True)
    body_lines = []
    for pno in range(4, 124):
        for ln in pages[pno].splitlines():
            s = ln.strip()
            if not s or re.fullmatch(r"\d+|[ㄱ-ㅎ]|Dictionary of Trade Policy Terms|통상\s*관련\s*용어집|\d+\s+통상\s*관련\s*용어집", s):
                continue
            if re.fullmatch(r"\d+\s*", s) or s.startswith("Dictionary of Trade"):
                continue
            body_lines.append(s)
    entries, cur = [], None
    anchor_set = set(anchors)
    for s in body_lines:
        hit = None
        for a in anchors:
            if s.startswith(a) and (len(s) == len(a) or not HANGUL.search(s[len(a):len(a) + 1])):
                rest = s[len(a):].strip()
                if not rest or (LATIN_KEY.search(rest) and not HANGUL.search(rest)) or rest.startswith("("):
                    hit = (a, rest)
                break
        if hit:
            cur = {"ko": hit[0], "en": hit[1], "lines": []}
            entries.append(cur)
        elif cur is not None:
            cur["lines"].append(s)
    found = {e["ko"] for e in entries}
    missing = [a for a in anchor_set if a not in found]
    note("motie2013", f"본문 파싱 항목 {len(entries)}개 (색인 대비 누락 {len(missing)}개 {missing[:8]})")
    out = []
    for n, e in enumerate(entries, 1):
        ko, keys = split_ko_en(e["ko"])
        en = e["en"].strip()
        if en:
            keys = list(dict.fromkeys(keys + [x.strip() for x in re.split(r"\s*[;]\s*", en) if x.strip()]))
        desc = clean_ws(" ".join(e["lines"]))
        cat = classify(f"{ko} {' '.join(keys)} {desc[:150]}")
        flags = sorted({f for k in keys for f in key_flags(k)} | ({"no_english_key"} if not keys else set()) | {"dated_2013"})
        out.append(mk_ref("motie2013", n, keys, ko, desc, cat, flags))
    return out


def load_countries(corpus) -> list[dict]:
    import openpyxl
    t, enc1 = read_text(RAW / SOURCES["mofa"]["file"])
    mofa = list(csv.DictReader(io.StringIO(t)))
    t, enc2 = read_text(RAW / SOURCES["kf"]["file"])
    kf = list(csv.DictReader(io.StringIO(t)))
    wb = openpyxl.load_workbook(RAW / SOURCES["en16931"]["file"], read_only=True)
    eu = [r for r in wb["Country"].iter_rows(values_only=True)][1:]
    eu = {r[1]: r[0] for r in eu if r and r[1]}
    note("country", f"외교부 {len(mofa)}개국 ({enc1}), 국제교류재단 {len(kf)}개국 ({enc2}), EN16931 {len(eu)}개 코드")
    by = {}
    for r in mofa:
        by.setdefault(r["ISO2자리"].strip(), {}).update(mofa=r)
    for r in kf:
        by.setdefault(r["ISO코드알파벳2자리"].strip(), {}).update(kf=r)
    for c, n in eu.items():
        by.setdefault(c, {}).update(eu=n)
    mism, out = [], []
    for code, d in sorted(by.items()):
        ko_m = d.get("mofa", {}).get("한글국가명", "").strip()
        ko_k = d.get("kf", {}).get("한글명", "").strip()
        if ko_m and ko_k and ko_m.replace(" ", "") != ko_k.replace(" ", ""):
            mism.append(f"{code}: 외교부 '{ko_m}' / 재단 '{ko_k}'")
        names = [d.get("mofa", {}).get("영문국가명", ""), d.get("kf", {}).get("영문명", "").title(),
                 re.sub(r"\s*\(the\)\s*", "", d.get("eu", "") or "")]
        keys = list(dict.fromkeys(n.strip() for n in names if n and n.strip()))
        iso3 = d.get("mofa", {}).get("ISO3자리") or d.get("kf", {}).get("ISO코드알파벳3자리")
        num = d.get("mofa", {}).get("ISO숫자") or d.get("kf", {}).get("ISO코드숫자")
        srcs = [k for k in ("mofa", "kf", "eu") if k in d]
        out.append({
            "id": f"country_{code}", "tier": "code_table", "category": "country", "status": None,
            "keys": keys, "pattern": None, "ko": ko_m or ko_k or None, "display": None, "explain": None,
            "definition": None, "doc_types": None, "code": {"iso2": code, "iso3": iso3, "iso_num": num},
            "refs": srcs, "match_ok": True, "match_keys": None, "exact_keys": None,
            "flags": [] if (ko_m or ko_k) else ["no_korean_name"],
            "source": src("mofa" if "mofa" in d else ("kf" if "kf" in d else "en16931")),
        })
    note("country", f"ISO2 기준 통합 {len(out)}개, 한글명 없음 {sum(1 for e in out if not e['ko'])}개, "
                    f"외교부·재단 한글명 불일치 {len(mism)}개 {mism[:6]}")
    # 문서 데이터의 별칭 추가 (USA, UK 등)
    alias = {"US": ["USA", "U.S.A.", "United States", "U.S."], "GB": ["UK", "U.K.", "United Kingdom", "Great Britain", "England"],
             "CZ": ["Czech Republic"], "KR": ["Korea", "South Korea", "Republic of Korea"], "NL": ["Holland"]}
    idx = {e["code"]["iso2"]: e for e in out}
    for c, al in alias.items():
        if c in idx:
            idx[c]["keys"] = list(dict.fromkeys(idx[c]["keys"] + al))
    for e in out:  # 국가명은 고유명사라 한 단어여도 자유 문장 매칭 허용, 2글자 약칭만 exact
        e["match_keys"] = [k for k in e["keys"] if len(k.replace(".", "")) > 2]
        e["exact_keys"] = [k for k in e["keys"] if len(k.replace(".", "")) <= 2]
    keymap = {k.lower(): e for e in out for k in e["keys"]}
    cc = collections.Counter()
    for x in corpus["country"]:
        cc[x["text"]] += x["count"]
    unmatched = [c for c in cc if c.lower() not in keymap]
    note("country", f"문서 데이터 국가 표기 {len(cc)}종 중 매핑 실패 {len(unmatched)}종 {unmatched}")
    return out


def load_currencies(corpus) -> list[dict]:
    import openpyxl
    t, enc = read_text(RAW / SOURCES["gobiz"]["file"])
    rows = list(csv.reader(io.StringIO(t)))
    head, body = rows[0], rows[1:]
    note("currency", f"고비즈 통화 {len(body)}행 ({enc}), 컬럼 {head}")
    wb = openpyxl.load_workbook(RAW / SOURCES["en16931"]["file"], read_only=True)
    eu = {r[1]: r[0] for r in list(wb["Currency"].iter_rows(values_only=True))[1:] if r and r[1]}
    gb = {}
    dupc = [k for k, c in collections.Counter(r[0] for r in body).items() if c > 1]
    for r in body:
        gb.setdefault(r[0].strip(), r)
    not_ko = [r[0] for r in body if not HANGUL.search(r[1])]
    note("currency", f"통화코드 중복 {len(dupc)}개 {dupc[:6]}, 사용여부 Y {sum(1 for r in body if r[3].strip()=='Y')}개, "
                     f"'통화한글명'이 실제로는 영문인 행 {len(not_ko)}개")
    legacy = sorted(set(gb) - set(eu))
    note("currency", f"EN16931(ISO 4217 현행) {len(eu)}개 대비 고비즈에만 있는 코드 {len(legacy)}개 (폐지 통화 가능) {legacy[:12]}")
    out = []
    for code in sorted(set(gb) | set(eu)):
        g = gb.get(code)
        ko = g[1].strip() if g and HANGUL.search(g[1]) else None
        keys = [code] + [n for n in {(g[2].strip() if g else None), eu.get(code)} if n]
        flags = []
        if code not in eu:
            flags.append("not_in_iso4217_current")
        if not ko:
            flags.append("no_korean_name")
        out.append({
            "id": f"currency_{code}", "tier": "code_table", "category": "currency", "status": None,
            "keys": list(dict.fromkeys(keys)), "pattern": None, "ko": ko, "display": None, "explain": None,
            "definition": None, "doc_types": None, "code": {"iso4217": code, "in_use_gobiz": g[3].strip() if g else None},
            "refs": [k for k, ok in (("gobiz", bool(g)), ("en16931", code in eu)) if ok],
            "match_ok": False, "match_keys": [], "exact_keys": [code],
            "flags": flags, "source": src("gobiz" if g else "en16931"),
        })
    cur = collections.Counter(x["text"] for x in corpus["currency"])
    idx = {e["code"]["iso4217"]: e for e in out}
    note("currency", "문서 데이터 통화: " + ", ".join(f"{c}→{idx[c]['ko'] if c in idx else '없음'}" for c in cur))
    return out


EU_SHEETS = {  # 시트명: (카테고리, 코드 열, 이름 열, 헤더 행 수)
    "Payment": ("payment_means_code", 0, 1, 1), "1001": ("document_type_code", 0, 1, 1),
    "5305": ("vat_category_code", 0, 1, 1), "Allowance": ("allowance_reason_code", 0, 1, 1),
    "Charge": ("charge_reason_code", 0, 1, 1), "VATEX": ("vat_exemption_code", 0, 1, 1),
    "Text": ("text_subject_code", 0, 1, 1), "1153": ("reference_qualifier_code", 0, 1, 1),
    "Item": ("item_id_scheme_code", 0, 1, 1), "Unit": ("unit_code", 1, 2, 1),
    "ICD": ("identifier_scheme_code", 0, 1, 1), "EAS": ("electronic_address_scheme", 0, 1, 1),
}


def load_en16931(core) -> list[dict]:
    import openpyxl
    wb = openpyxl.load_workbook(RAW / SOURCES["en16931"]["file"], read_only=True)
    note("en16931", f"시트 {len(wb.sheetnames)}개: {wb.sheetnames}")
    core_codes = {}
    for e in core:
        for sys_, val in (e.get("code") or {}).items():
            core_codes[(sys_, str(val))] = e
    out = []
    for sheet, (cat, ci, ni, hdr) in EU_SHEETS.items():
        rows = [r for r in list(wb[sheet].iter_rows(values_only=True))[hdr:] if r and r[ci] is not None]
        codes = [str(r[ci]).strip() for r in rows]
        dup = [k for k, c in collections.Counter(codes).items() if c > 1]
        noname = sum(1 for r in rows if not (r[ni] and str(r[ni]).strip()))
        note("en16931", f"{sheet} ({cat}): {len(rows)}개, 코드 중복 {len(dup)}개, 이름 없음 {noname}개")
        for r in rows:
            code, name = str(r[ci]).strip(), clean_ws(str(r[ni] or ""))
            sysname = {"Payment": "UNCL4461", "Unit": "Rec20"}.get(sheet)
            linked = core_codes.get((sysname, code)) if sysname else None
            out.append({
                "id": f"en16931_{sheet.lower()}_{re.sub(r'[^A-Za-z0-9]', '_', code)}", "tier": "code_table",
                "category": cat, "status": None, "keys": [name] if name else [], "pattern": None,
                "ko": linked["ko"] if linked else None, "display": None, "explain": linked["explain"] if linked else None,
                "definition": clean_ws(" ".join(str(x) for x in r[ni + 1:] if x)) or None, "doc_types": None,
                "code": {sheet: code, **({"source_list": str(r[0])} if sheet == "Unit" else {})},
                "refs": [linked["id"]] if linked else [], "match_ok": False, "match_keys": [], "exact_keys": [],
                "flags": [] if linked else ["no_korean_name"], "source": src("en16931", f"{sheet}:{code}"),
            })
    # Peppol 대조
    html_ = (RAW / SOURCES["peppol"]["file"]).read_text(encoding="utf-8", errors="replace")
    peppol = set(re.findall(r"<td[^>]*>\s*<code>([0-9A-Z]{1,3})</code>", html_)) or set(re.findall(r'id="([0-9]{1,2}|ZZZ)"', html_))
    eu_pay = {e["code"]["Payment"] for e in out if "Payment" in e["code"]}
    if peppol:
        note("en16931", f"UNCL4461 결제수단: EN16931 {len(eu_pay)}개 / Peppol {len(peppol)}개, "
                        f"한쪽에만 있음 {sorted(eu_pay ^ peppol)[:10]}")
    else:
        note("en16931", f"UNCL4461 결제수단: EN16931 {len(eu_pay)}개 (Peppol HTML 코드 추출 실패, 수동 확인 필요)")
    return out


def load_hs() -> list[dict]:
    import openpyxl
    wb = openpyxl.load_workbook(RAW / SOURCES["kcs_hs"]["file"], read_only=True)
    rows = list(wb.active.iter_rows(values_only=True))
    head = [h for h in rows[0] if h]
    body = rows[1:]
    note("hs", f"컬럼 {len(head)}개 {head[:6]}…, 행 {len(body)}")
    codes = [str(r[0]).strip() for r in body]
    lens = collections.Counter(len(c) for c in codes)
    leaf = {c for c in codes if len(c) == 10}
    inter = [c for c in codes if len(c) != 10]
    orphan = [c for c in inter if not any(x.startswith(c) for x in leaf)]
    note("hs", f"코드 길이 분포 {dict(sorted(lens.items()))}: 10자리 {len(leaf)}개(실제 신고 코드) + "
               f"7~9자리 {len(inter)}개(하위 코드를 묶는 중간 분류 제목). 하위 10자리가 없는 중간 코드 {len(orphan)}개")
    note("hs", "주의: 짧은 코드는 앞자리 0 손실이 아님 (예: 01029090 '기타' 아래에 0102909010 '젖소'). 0으로 채우면 안 됨")
    dup = [k for k, c in collections.Counter(codes).items() if c > 1]
    note("hs", f"코드 중복 {len(dup)}개, 한글품목명 빈 값 {sum(1 for r in body if not r[3])}개, "
               f"영문품목명 빈 값 {sum(1 for r in body if not r[4])}개")
    generic_names = ("기타", "기타의 것")
    is_generic = lambda name: (name or "").strip() in generic_names or (name or "").strip().startswith("기타(")
    generic = sum(1 for r in body if is_generic(r[3]))
    note("hs", f"한글품목명이 '기타'로 시작하는 행 {generic}개 → 단독으로는 뜻이 없어 상위 분류 이름을 context로 붙임")
    ends = collections.Counter(str(r[2])[:10] for r in body)
    note("hs", "'기타' 중 상위·형제 분류에도 '기타'만 있어 문맥을 붙일 수 없는 행은 context_ko=null")
    note("hs", f"적용종료일자 분포 {dict(ends.most_common(3))} → 연 1회 갱신 필요")
    names = {c: (r[3] or "").strip() for c, r in zip(codes, body)}
    out = []
    for c, r in zip(codes, body):
        ko, en = (r[3] or "").strip(), (r[4] or "").strip()
        flags = []
        if len(c) != 10:
            flags.append("intermediate_heading")
        ctx = None
        if is_generic(ko):
            flags.append("generic_name")
            anc = [names[c[:n]] for n in range(len(c) - 1, 5, -1) if c[:n] in names and not is_generic(names[c[:n]])]
            if not anc:  # 같은 6단위 안의 '기타'가 아닌 형제 품목
                anc = [v for k, v in names.items() if k[:6] == c[:6] and k != c and not is_generic(v)][:3]
                ctx = {"siblings": anc} if anc else None
            else:
                ctx = {"ancestors": anc}
        out.append({
            "id": f"hs_{c}", "tier": "code_table", "category": "hs_code", "keys": [c],
            "ko": ko, "en": en, "context_ko": ctx,
            "code": {"hs": c, "level": len(c), "hs6": c[:6], "hs4": c[:4], "hs2": c[:2]},
            "quantity_unit": r[9], "weight_unit": r[10], "category_name": r[19],
            "valid": [str(r[1])[:10], str(r[2])[:10]], "match_ok": False, "flags": flags, "source": src("kcs_hs"),
        })
    return out


def load_qa() -> list[dict]:
    t, enc = read_text(RAW / SOURCES["kotra_qa"]["file"])
    rows = list(csv.DictReader(io.StringIO(t)))
    note("qa", f"KOTRA 질의응답 {len(rows)}건 ({enc}), 컬럼 {list(rows[0].keys())}")
    empty = sum(1 for r in rows if not r["질의"].strip() or not r["답변"].strip())
    dupq = sum(c - 1 for c in collections.Counter(r["질의"].strip() for r in rows).values() if c > 1)
    note("qa", f"질의·답변 빈 값 {empty}건, 질의 중복 {dupq}건, 유형 {dict(collections.Counter(r['답변 유형'] for r in rows))}")
    note("qa", f"질의 목적 상위 {collections.Counter(r['질의 목적'] for r in rows).most_common(5)}")
    note("qa", f"질의일자 {sorted(collections.Counter(r['질의일자'] for r in rows).items())}")
    out = []
    for i, r in enumerate(rows, 1):
        out.append({
            "id": f"kotra_qa_{i:04d}", "question": r["질의"].strip(), "answer": r["답변"].strip(),
            "answer_type": r["답변 유형"], "purpose": r["질의 목적"],
            "countries": [x.strip().strip('"') for x in r["국가"].strip("{}").split(",") if x.strip()],
            "date": r["질의일자"], "source": src("kotra_qa", i),
        })
    return out


# ──────────────────────────────────────────────
# 매칭 엔진(검증용) — 단어 경계, 대소문자 무시, 긴 키 우선
# ──────────────────────────────────────────────
def build_matcher(entries, exact=False):
    keys = []
    for e in entries:
        if not e.get("match_ok"):
            continue
        for k in (e.get("match_keys") or []) + ((e.get("exact_keys") or []) if exact else []):
            if k and len(k) >= 2:
                keys.append((k, e["id"], k in (e.get("exact_keys") or [])))
    keys.sort(key=lambda x: -len(x[0]))
    pats = []
    for k, eid, is_exact in keys:
        body = re.escape(k)
        rx = (r"^\s*" + body + r"\s*:?\s*$") if is_exact else (r"(?<![A-Za-z0-9])" + body + r"(?![A-Za-z0-9])")
        pats.append((re.compile(rx, re.I), eid, k))
    regex = [(re.compile(e["pattern"], re.I), e["id"], "pattern") for e in entries if e.get("match_ok") and e.get("pattern")]
    return pats + regex


def match(text, matcher):
    taken = [False] * len(text)
    hits = []
    for rx, eid, k in matcher:
        for m in rx.finditer(text):
            if any(taken[m.start():m.end()]):
                continue
            for i in range(m.start(), m.end()):
                taken[i] = True
            hits.append((eid, m.group(0)))
    return hits


# ──────────────────────────────────────────────
# 추출 JSON 스키마(v0.1) 연동
# ──────────────────────────────────────────────
def field_match(patterns, path: str) -> bool:
    """용어의 fields 목록이 path 칸을 포함하는지. 'trade.*'·'parties.*.country' 같은 와일드카드, 상위 칸 포함."""
    for p in patterns or []:
        rx = "^" + re.escape(p).replace(r"\*", r"[^.]+(?:\.[^.]+)*" if p.endswith("*") else r"[^.]+") + r"(\..+)?$"
        if re.match(rx, path):
            return True
    return False


def load_schema():
    """schemas/*.schema.json → {칸 경로: {문서 종류}}, {칸 경로: enum 값}."""
    docs = {n: json.loads((SCHEMA_DIR / f"{n}.schema.json").read_text(encoding="utf-8"))
            for n in ("common", "invoice", "purchase_order")}
    defs = docs["common"]["$defs"]
    paths, enums = collections.defaultdict(set), {}

    def resolve(node):
        while isinstance(node, dict) and "$ref" in node:
            ref = node["$ref"].split("#/$defs/")
            if len(ref) == 2:
                extra = {k: v for k, v in node.items() if k not in ("$ref",)}
                node = {**defs[ref[1]], **{k: v for k, v in extra.items() if k == "description"}}
            else:
                return {}
        return node

    def walk(node, prefix, dt):
        node = resolve(node)
        if not isinstance(node, dict):
            return
        if "enum" in node:
            enums[prefix] = [v for v in node["enum"] if v is not None]
        if "const" in node and prefix == "doc_type":
            enums.setdefault("doc_type", [])
        for k, v in (node.get("properties") or {}).items():
            p = f"{prefix}.{k}" if prefix else k
            paths[p].add(dt)
            walk(v, p, dt)
        if isinstance(node.get("items"), dict):
            walk(node["items"], prefix + "[]", dt)

    for dt in ("invoice", "purchase_order"):
        walk(docs["common"], "", dt)
        walk(docs[dt], "", dt)
    enums["doc_type"] = ["invoice", "purchase_order"]
    note("schema", f"스키마 v{docs['common']['properties']['schema_version']['const']} 칸 {len(paths)}개 "
                   f"(송장 {sum(1 for v in paths.values() if 'invoice' in v)}, 발주서 {sum(1 for v in paths.values() if 'purchase_order' in v)}), "
                   f"enum 칸 {sorted(enums)}")
    return paths, enums


def norm_path(p: str) -> str:
    return re.sub(r"^parties\.(issuer|bill_to|ship_to|vendor|deliver_to)\.", "parties.*.", p)


def load_schema_labels(paths, enums, core):
    d = yaml.safe_load((HERE / SOURCES["schema_labels"]["file"]).read_text(encoding="utf-8"))
    labels = d["fields"]
    okeys = d.get("other_fields_keys") or []
    core_ids = {e["id"] for e in core}
    lab_paths = {x["path"] for x in labels}
    schema_norm = {norm_path(p) for p in paths}
    missing = sorted(schema_norm - lab_paths)
    extra = sorted(lab_paths - schema_norm)
    note("schema", f"칸 이름 번역표 {len(labels)}칸: 스키마에 있는데 번역표에 없는 칸 {len(missing)}개 {missing}, "
                   f"번역표에만 있는 칸 {len(extra)}개 {extra}")
    dtmis = []
    for x in labels:
        sch_dt = set().union(*[paths[p] for p in paths if norm_path(p) == x["path"]]) if x["path"] in schema_norm else set()
        lab_dt = set(x.get("doc_types") or ["invoice", "purchase_order"])
        if isinstance(x["ko"], dict):
            lab_dt = set(x["ko"])
        if sch_dt and lab_dt != sch_dt:
            dtmis.append(f"{x['path']} 번역표 {sorted(lab_dt)} / 스키마 {sorted(sch_dt)}")
    note("schema", f"문서 종류 표시 불일치 {len(dtmis)}개 {dtmis[:6]}")
    for p, vals in sorted(enums.items()):
        lab = next((x for x in labels if x["path"] == p), None)
        have = set((lab or {}).get("values") or {})
        lack, over = sorted(set(vals) - have), sorted(have - set(vals))
        note("schema", f"enum `{p}` {len(vals)}개 값: 번역 누락 {lack}, 스키마에 없는 값 {over}")
    bad_refs = sorted({g for x in labels + okeys for g in (x.get("glossary") or []) if g not in core_ids})
    note("schema", f"번역표가 가리키는 핵심 용어 id 중 없는 것 {len(bad_refs)}개 {bad_refs}")
    # 핵심 용어 fields·schema_field·schema_value 검사
    valid = set(paths) | {"other_fields", "other_text"}
    okey_names = {x["key"] for x in okeys}
    badf, bads = [], []
    for e in core:
        for f in e["fields"]:
            if not any(field_match([f], p) for p in valid) and not f.startswith("other_fields"):
                badf.append(f"{e['id']}:{f}")
        sf = e.get("schema_field")
        if sf:
            if "=" in sf:
                p, v = sf.split("=", 1)
                ok = v in enums.get(p, [])
            elif sf.startswith("other_fields."):
                ok = sf.split(".", 1)[1] in okey_names or sf.split(".", 1)[1] in ("ship_date",)
            else:
                ok = sf in valid or norm_path(sf) in schema_norm
            if not ok:
                bads.append(f"{e['id']}:{sf}")
        for p, v in (e.get("schema_value") or {}).items():
            if str(v) not in enums.get(p, []):
                bads.append(f"{e['id']}:{p}={v}")
    note("schema", f"핵심 용어 fields 경로 오류 {len(badf)}개 {badf[:8]}, schema_field/schema_value 오류 {len(bads)}개 {bads[:8]}")
    linked = collections.Counter(e["schema_field"].split("=")[0].split(".")[0] for e in core if e.get("schema_field"))
    note("schema", f"칸 이름(field_label) {sum(1 for e in core if e['category'] == 'field_label')}개 중 스키마 칸 연결 "
                   f"{sum(1 for e in core if e.get('schema_field'))}개, other_fields 키로 가는 라벨 {linked.get('other_fields', 0)}개")
    for rule in enums.get("trade.incoterms.rule", []):
        if not any((e.get("schema_value") or {}).get("trade.incoterms.rule") == rule for e in core):
            note("schema", f"인코텀즈 enum '{rule}'에 연결된 핵심 용어 없음")
    dep = [e["id"] for e in core if e["category"] == "incoterms" and e["status"] == "deprecated"]
    note("schema", f"인코텀즈 enum 11개 모두 핵심 용어와 1:1 연결. 구 조건 {len(dep)}개({', '.join(dep)})는 enum 밖 → 경고용")
    # 스키마 칸 이름 항목 (glossary_all에 함께 넣음)
    out = []
    for x in labels:
        out.append({
            "id": "schema_" + re.sub(r"[^A-Za-z0-9]+", "_", x["path"]).strip("_"), "tier": "core", "category": "schema_field",
            "status": None, "keys": [x["path"]], "pattern": None, "ko": x["ko"], "display": None, "explain": x.get("note"),
            "definition": None, "doc_types": x.get("doc_types") or ["invoice", "purchase_order"], "fields": [x["path"]],
            "schema_field": x["path"], "schema_value": None, "values": x.get("values"), "code": None,
            "refs": x.get("glossary") or [], "match_ok": False, "match_keys": [], "exact_keys": [], "flags": [],
            "source": src("schema_labels"),
        })
    for x in okeys:
        out.append({
            "id": f"schema_other_fields_{x['key']}", "tier": "core", "category": "schema_field", "status": None,
            "keys": [x["key"]], "pattern": None, "ko": x["ko"], "display": None, "explain": x.get("note"), "definition": None,
            "doc_types": x.get("doc_types") or ["invoice", "purchase_order"], "fields": [f"other_fields.{x['key']}"],
            "schema_field": f"other_fields.{x['key']}", "schema_value": None, "values": None, "code": None,
            "refs": x.get("glossary") or [], "match_ok": False, "match_keys": [], "exact_keys": [x["key"]], "flags": [],
            "source": src("schema_labels"),
        })
    return out, okeys


def schema_gaps(corpus, okeys):
    """서버 정답(gold)에는 인쇄돼 있는데 v0.1 변환(tools/gold_to_schema.py)에서 빠지는 값."""
    g = corpus.get("gold_key_counts") or {}
    conv = (ROOT / "tools" / "gold_to_schema.py").read_text(encoding="utf-8")
    bank, refs, dates, item = g.get("bank", {}), g.get("refs", {}), g.get("dates", {}), g.get("item_extra", {})
    n = lambda d, k: d.get(k, 0)
    if 'get("account")' not in conv and n(bank, "invoice|account"):
        note("gap", f"송장 계좌번호: gold 키는 `bank.account`({n(bank, 'invoice|account'):,}건)인데 변환기가 이 키를 읽지 않아 "
                    "bank.account_number가 항상 null이 됨 → tools/gold_to_schema.py 수정 필요")
    elif n(bank, "invoice|account"):
        note("gap", f"(해결됨) 송장 계좌번호 {n(bank, 'invoice|account'):,}건: 변환기가 gold `bank.account`를 읽도록 수정됨 (7687647)")
    if "routing_number" in conv:
        note("gap", f"(해결됨, v0.2) 라우팅 번호 송장 {n(bank, 'invoice|routing'):,}건·발주서 {n(bank, 'purchase_order|routing'):,}건: "
                    "스키마 bank.routing_number 칸 추가, 변환기가 이 칸으로 옮김 (other_fields.bank_routing 폐지)")
    elif "routing" not in conv:
        note("gap", f"라우팅 번호: gold `bank.routing` 송장 {n(bank, 'invoice|routing'):,}건·발주서 {n(bank, 'purchase_order|routing'):,}건 인쇄, "
                    "스키마 bank에 칸이 없고 변환기도 버림 → bank.routing 칸 추가 또는 other_fields 보관 제안")
    else:
        rk = re.search(r'other\["(\w+)"\]\s*=\s*str\(routing\)', conv)
        note("gap", f"(부분 해결) 라우팅 번호 송장 {n(bank, 'invoice|routing'):,}건·발주서 {n(bank, 'purchase_order|routing'):,}건: "
                    f"변환기가 other_fields.{rk.group(1) if rk else '?'}로 보관. 스키마 bank.routing 칸 추가 여부는 W-02에서 결정")
        if rk and rk.group(1) not in {x['key'] for x in okeys}:
            note("gap", f"  - 번역표 other_fields_keys에 `{rk.group(1)}` 키 없음 → schema_field_labels.yaml에 추가 필요")
    common_props = json.loads((SCHEMA_DIR / "common.schema.json").read_text(encoding="utf-8")).get("properties", {})
    if "bank" in common_props and n(bank, "purchase_order|bank_name"):
        note("gap", f"(해결됨, v0.2) 발주서 은행 정보 {n(bank, 'purchase_order|bank_name'):,}건: bank를 공통 칸으로 옮겨 발주서에서도 씀")
    elif n(bank, "purchase_order|bank_name"):
        note("gap", f"발주서 은행 정보: 발주서 {n(bank, 'purchase_order|bank_name'):,}건에 은행명이 인쇄돼 있으나 "
                    "스키마 bank가 송장 전용이라 버려짐 → 발주서에도 bank 허용할지 W-02에서 결정")
    if "order_date" not in conv and n(dates, "invoice|order_date"):
        note("gap", f"주문일: 송장 {n(dates, 'invoice|order_date'):,}건에 인쇄(gold `dates.order_date`), 변환기가 버림 → other_fields.order_date 제안")
    if "details" not in conv and n(item, "invoice|details"):
        note("gap", f"품목 상세 설명: 송장 {n(item, 'invoice|details'):,}개 품목 줄에 인쇄(gold `items[].extra.details`), 변환기가 버림 "
                    "→ items[].description에 붙이거나 other_text 제안")
    known = {x["key"] for x in okeys}
    conv_refs = {k.split("|")[1] for k in refs} - {"carrier", "requested_by"}
    note("gap", f"other_fields로 가는 gold refs 키 {sorted(conv_refs)} 중 번역표(other_fields_keys)에 없는 키 {sorted(conv_refs - known)}")


def validate_corpus(core, refs, corpus, countries):
    mc = build_matcher(core)
    mce = build_matcher(core, exact=True)
    mr = build_matcher(refs)
    mcountry = build_matcher(countries, exact=True)
    # 서버 정답의 칸 → 스키마 v0.1 칸
    groups = {"payment_terms": ("payment_terms", "결제조건"), "payment_instructions": ("payment_instructions", "결제 안내"),
              "notes": ("notes", "비고"), "po_instructions": ("instructions", "발주서 요청 사항")}
    total_hit = total = 0
    for g, (field, label) in groups.items():
        scoped = build_matcher([e for e in core if field_match(e["fields"], field)])
        rows = collections.Counter()
        for x in corpus[g]:
            rows[x["text"]] += x["count"]
        miss, w_hit, w_tot, dropped = [], 0, 0, collections.Counter()
        for t, c in rows.items():
            h = match(t, scoped)
            w_tot += c
            if h:
                w_hit += c
            else:
                miss.append(t)
            free = {eid for eid, _ in match(t, mc)} - {eid for eid, _ in h}
            for eid in free:
                dropped[eid] += c
        total_hit += w_hit
        total += w_tot
        note("corpus", f"`{field}` ({label}): 문장 {len(rows)}종 중 이 칸에 허용된 핵심 용어 매칭 {len(rows) - len(miss)}종 "
                       f"(등장 빈도 가중 {w_hit / max(w_tot, 1):.1%})" + (f", 미매칭 {miss[:6]}" if miss else ""))
        if dropped:
            note("corpus", f"  - 칸 제한(fields)으로 걸러진 매칭: " + ", ".join(f"{k} {v}회" for k, v in dropped.most_common(6)))
    note("corpus", f"전체(빈도 가중) 칸별 핵심 용어 매칭 {total_hit / max(total, 1):.1%}")
    # 라벨: 핵심 용어집 또는 국가표에 걸리지 않는 상위 라벨(사람 확인용)
    lab = collections.Counter()
    for x in corpus["labels"]:
        lab[x["text"]] += x["count"]
    unl = [(t, c) for t, c in lab.most_common() if c >= 1000 and not match(t, mce) and not match(t, mcountry)]
    note("corpus", f"빈도 1,000 이상 라벨·문구 {sum(1 for t, c in lab.items() if c >= 1000)}종 중 미매칭 {len(unl)}종: "
                   + ", ".join(f"{t}({c})" for t, c in unl[:30]))
    # 참고 용어집(reference)이 문서 데이터에서 걸리는 키 = 오매칭 후보
    allt = collections.Counter()
    for g in list(groups) + ["labels"]:
        for x in corpus[g]:
            allt[x["text"]] += x["count"]
    fp = collections.Counter()
    ex = {}
    for t, c in allt.items():
        for eid, s in match(t, mr):
            fp[(eid, s.lower())] += c
            ex.setdefault((eid, s.lower()), t)
    note("corpus", f"참고 용어집(match_ok) 키가 문서 데이터에서 걸린 경우 {len(fp)}종 (오매칭 후보 포함):")
    for (eid, s), c in fp.most_common(25):
        note("corpus", f"  - {eid} '{s}' {c}회 예: \"{ex[(eid, s)][:70]}\"")


def consistency(entries):
    by = collections.defaultdict(lambda: collections.defaultdict(set))
    for e in entries:
        if e["tier"] in ("code_table",) or e["category"] == "schema_field" or not isinstance(e.get("ko"), str):
            continue
        for k in e["keys"]:
            if LATIN_KEY.search(k):
                by[k.lower().strip(". ")][e["ko"]].add(e["source"]["dataset"])
    multi = {k: v for k, v in by.items() if len(v) > 1}
    note("consistency", f"같은 영문 키에 한국어가 2개 이상인 경우 {len(multi)}개 (출처 간 번역 불일치)")
    core_ko = {}
    for e in entries:
        if e["tier"] == "core":
            for k in e["keys"]:
                core_ko[k.lower().strip(". ")] = e["ko"]
    shown = 0
    for k, v in sorted(multi.items(), key=lambda kv: -len(kv[1])):
        if k in core_ko and shown < 25:
            note("consistency", f"  - '{k}': " + " / ".join(f"{ko}({','.join(sorted(s))})" for ko, s in v.items())
                 + f"  → 핵심 용어집 채택: {core_ko[k]}")
            shown += 1


def main() -> int:
    for k, s in SOURCES.items():
        p = (HERE / s["file"]) if k in ("core", "schema_labels") else (RAW / s["file"])
        if not p.exists():
            print(f"[오류] 원천 파일 없음: {p}", file=sys.stderr)
            return 1
        note("files", f"{k}: {s['file']} ({p.stat().st_size:,} bytes, md5 {md5(p)[:12]})")
    corpus = json.loads((RAW / SOURCES["corpus"]["file"]).read_text(encoding="utf-8"))

    for n in ("common", "invoice", "purchase_order"):
        p = SCHEMA_DIR / f"{n}.schema.json"
        note("files", f"schema: schemas/{p.name} ({p.stat().st_size:,} bytes, md5 {md5(p)[:12]})")
    core = load_core()
    paths, enums = load_schema()
    schema_labels, okeys = load_schema_labels(paths, enums, core)
    schema_gaps(corpus, okeys)
    motie = load_motie()
    ksure = load_ksure()
    kotra = load_kotra()
    motie2013 = load_motie2013()
    countries = load_countries(corpus)
    currencies = load_currencies(corpus)
    eu = load_en16931(core)
    hs = load_hs()
    qa = load_qa()

    refs = motie + ksure + kotra + motie2013
    for name, lst in (("motie", motie), ("ksure", ksure), ("kotra", kotra), ("motie2013", motie2013)):
        cats = collections.Counter(e["category"] for e in lst)
        tiers = collections.Counter(e["tier"] for e in lst)
        note("summary", f"{name}: {len(lst)}개, tier {dict(tiers)}, match_ok {sum(e['match_ok'] for e in lst)}개, "
                        f"분류 {dict(cats.most_common())}")
    for e in refs:  # 기존 용어집 항목도 같은 분류면 같은 칸에서 찾음 (분류가 다르면 자유 문장 칸 전체)
        e["fields"] = CATEGORY_FIELDS.get(e["category"]) or ["notes", "payment_terms", "payment_instructions",
                                                              "instructions", "trade.*", "other_fields", "other_text"]
    for e in countries + currencies + eu + hs:
        e["fields"] = CODE_TABLE_FIELDS.get(e["category"], [])
    allents = core + schema_labels + refs + countries + currencies + eu
    ids = collections.Counter(e["id"] for e in allents)
    dupids = [k for k, c in ids.items() if c > 1]
    note("summary", f"glossary_all 항목 {len(allents)}개, id 중복 {len(dupids)}개 {dupids[:5]}")
    note("summary", f"tier별 {dict(collections.Counter(e['tier'] for e in allents))}")
    note("summary", f"키워드 매칭 사용(match_ok) {sum(1 for e in allents if e['match_ok'])}개")
    flags = collections.Counter(f for e in allents for f in e["flags"])
    note("summary", f"품질 플래그 {dict(flags.most_common())}")

    consistency(allents)
    validate_corpus(core, refs, corpus, countries)

    order = {"core": 0, "reference": 1, "code_table": 2, "low": 3}
    allents.sort(key=lambda e: (order[e["tier"]], e["category"], e["id"]))
    with open(OUT / "glossary_all.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for e in allents:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    with open(OUT / "hs_codes.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for e in hs:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    with open(OUT / "trade_qa.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for e in qa:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")

    titles = {
        "files": "1. 원천 파일", "core": "2. 핵심 용어집 (glossary_core.yaml)", "motie": "3. 무역위원회 단어사전",
        "ksure": "4. 무역보험용어집", "kotra": "5. KOTRA 국제비즈니스 용어정리", "motie2013": "6. 통상관련 용어집 (2013 PDF)",
        "country": "7. 국가 코드 (외교부 + 국제교류재단 + EN16931)", "currency": "8. 통화 코드 (고비즈 + EN16931)",
        "en16931": "9. EN16931 코드 목록", "hs": "10. 관세청 HS부호", "qa": "11. KOTRA 무역투자 질의응답",
        "summary": "12. 통합 결과", "consistency": "13. 출처 간 번역 일관성", "corpus": "14. 문서 데이터 대비 적중률 (tradepilot_ft_v2, 스키마 칸별)",
        "schema": "15. 추출 JSON 스키마 정합성", "gap": "16. 스키마 검토 사항 (v0.1 시험에서 나온 것, v0.2 반영 여부 표시)",
    }
    lines = ["# 용어집 통합 빌드 검증 결과 (자동 생성)", "",
             "`build_glossary.py`가 생성한 파일입니다. 수치는 빌드할 때마다 다시 계산됩니다.", ""]
    for k, t in titles.items():
        lines += [f"## {t}", ""] + [f"- {x}" if not x.startswith("  - ") else x for x in REPORT.get(k, [])] + [""]
    (OUT / "validation_report.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
