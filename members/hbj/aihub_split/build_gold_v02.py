"""AI Hub 상업송장 라벨(단어 글자·위치) → 스키마 v0.2 송장 정답 자동 생성.

지시문: 이규남 「AI Hub 상업송장 … 지시문」 4절 1번 (양식별 칸 구역 정의 → 정답 자동 생성).
입력: split_commercial_invoice.py 가 만든 splits/manifest.json (문서별 양식 T1~T5)
출력: <root>/gold_v02/<doc_id>.json      스키마 v0.2 정답 (인쇄된 값만)
      <root>/gold_v02/<doc_id>.meta.json 칸별 신뢰도(auto / heuristic)·구역 밖 단어
      <root>/gold_v02/GOLD_REPORT.md      양식별 채움률·구역 밖 단어 비율

구역 좌표는 이미지 크기에 대한 % (x0, y0, x1, y1). 단어 중심이 구역 안에 있으면 그 칸의 단어다.
라벨에는 채워 넣은 값과 일부 고정 문구(예: 'ZIP CODE:', 'Total', T3 결제 문장)가 함께 들어 있다.

정답 규칙 (스키마 v0.2 + 팀 규칙)
- 인쇄된 값만. 없는 칸은 null. 금액은 숫자 문자열, 날짜는 YYYY-MM-DD.
- issuer = Shipper/Exporter/Seller, bill_to = Consignee (T5는 Buyer), ship_to = null.
- 통화: 'USD'가 인쇄된 양식만 USD, '$'만 있으면 null (달러 종류를 알 수 없음).
- 스키마에 없는 칸은 other_fields 에. 키는 팀 확정 목록(B안, 11-30)을 쓴다. 'Vessel / Voy.'는 vessel + voyage_no 로 나눈다.
- party.city 는 모두 null (팀 결정 11-30). country 는 주소 끝에서 알려진 나라 이름을 찾아 인쇄 표기 그대로, 못 찾으면 null.
  country 는 meta 에 heuristic 으로 표시 → 채점에서 따로 볼 수 있게.
- T4 'Currency' 칸이 통화 코드(대문자 3글자)면 정식 칸 currency, 아니면 원문을 other_fields.currency.
- T5 서명란은 줄 위치로 나눔: 직함 → other_fields.signatory_title, 이름 → signed_by, 맨 위 잘린 조각 → other_text.
- 날짜를 YYYY-MM-DD로 바꾸는 것은 스키마 정식 날짜 칸(issue_date 등)만. other_fields 의 날짜는 인쇄 원문 그대로.
- 2020 이전 인코텀즈(DEQ·DES·DAF·DDU)는 trade.incoterms 에 넣지 않고 other_fields.delivery_terms 로.
- T3의 인도 조건 칸은 인코텀즈가 아니라 컨테이너 조건(CY/CY 등)+장소라 other_fields.delivery_terms 로 (라벨이 "Terms of Delivery"여도 정해 둔 키, 12-02).
- meta.arithmetic_consistent: 수량×단가=금액, 품목 합=합계 여부 (AI Hub는 대부분 false → 검산 평가에서 제외).
"""
from __future__ import annotations

import argparse
import collections
import json
import re
from pathlib import Path

INCOTERMS = {"EXW", "FCA", "CPT", "CIP", "DAP", "DPU", "DDP", "FAS", "FOB", "CFR", "CIF"}
MON = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}

# ───────────────────────── 양식별 구역 (x0, y0, x1, y1 : %) ─────────────────────────
Z = {
    "T1": dict(
        title="COMMERCIAL INVOICE", currency=None, mdy=False,
        shipper=(9, 21, 53, 29.5), consignee=(9, 29.6, 53, 38.9), notify=(9, 38.9, 53, 47.5),
        no_date=(53, 21, 93, 25.8), lc=(53, 26, 93, 30.7), lc_bank=(53, 31.3, 93, 36), remarks=(53, 37, 93, 55.5),
        pol=(9, 48, 30.6, 52), final_dest=(30.6, 48, 53, 52), carrier=(9, 52.3, 30.6, 56), sailing=(30.6, 52.3, 53, 56),
        table=(9, 57.2, 93, 69), cols=dict(marks=(9, 30.6), desc=(30.6, 52.5), qty_unit=(52.5, 65.6), price=(65.6, 78.9), amount=(78.9, 93)),
        total=(9, 69, 45, 73), signer=(45, 74, 93, 84),
    ),
    "T2": dict(
        title="COMMERCIAL INVOICE", currency=None, mdy=False,
        shipper=(8, 13, 55, 24.5), consignee=(8, 25.5, 55, 36.5),
        no_date=(55, 13.5, 91, 17), lc=(55, 18, 91, 21.5), other_ref=(55, 26.5, 91, 35.5),
        vessel=(8, 38, 31.2, 42.8), departure=(31.2, 38, 55, 42.8), pol=(8, 44, 31.2, 47.6), final_dest=(31.2, 44, 55, 47.6),
        terms=(55, 37.5, 91, 47.6),
        table=(8, 49.5, 91, 71), cols=dict(marks=(8, 19.4), desc=(19.4, 39.9), qty_unit=(39.9, 49.1), hs=(49.1, 59.9), price=(59.9, 70.2), amount=(70.2, 80.6), po=(80.6, 91)),
        total=(70, 71.2, 81, 74), signer=(49, 77, 91, 90.5),
    ),
    "T3": dict(
        title=None, currency="if_printed", mdy=False,
        shipper=(9, 12, 54, 22.5), consignee=(9, 23, 54, 33.6),
        number=(66.5, 12, 91, 15.4), issue_date=(66.5, 15.6, 91, 19), buyers_ref=(66.5, 19.2, 91, 22.6),
        dispatch=(66.5, 22.7, 91, 26.7), dest_country=(66.5, 26.7, 91, 30.3), origin=(66.5, 30.3, 91, 33.8),
        vessel=(9, 36.6, 32.5, 40.6), sailing=(32.5, 36.6, 48, 40.6), pod=(48, 36.6, 66.5, 40.6),
        delivery_terms=(66.5, 36.6, 85.5, 40.6), pay_method=(85.5, 36.6, 91, 40.6),
        table=(9, 44, 91, 65), cols=dict(desc=(9, 44.3), hs=(44.3, 52.2), qty=(52.2, 57.9), unit=(57.9, 66.5), price=(66.5, 78.8), amount=(78.8, 91)),
        total=(78.8, 65.5, 91, 68.6), pay_text=(22, 77.8, 61, 83), lc_bank=(22, 84.5, 61, 91.5), signer=(61, 78.5, 91, 88),
    ),
    "T4": dict(
        title="COMMERCIAL INVOICE", currency=None, mdy=False,
        shipper=(2, 8.6, 50, 17.6), consignee=(2, 18, 50, 26.6), buyer=(50, 18, 97.5, 26.6), pages=(80, 8.4, 97.5, 10.8),
        number=(50, 12.4, 73.5, 14.6), bl=(73.5, 12.4, 97.5, 14.6), reference=(50, 15.3, 73.5, 17.4), buyers_ref=(73.5, 15.3, 97.5, 17.4),
        dispatch_method=(2, 27.4, 26, 29.6), shipment_type=(26, 27.4, 50, 29.6), origin=(50, 27.4, 73.5, 29.8), dest_country=(73.5, 27.4, 97.5, 29.8),
        vessel=(2, 30.4, 26, 32.6), voyage=(26, 30.4, 50, 32.6), pay=(50, 30.4, 97.5, 34.8),
        pol=(2, 32.7, 26, 35.6), departure=(26, 32.7, 50, 35.6),
        pod=(2, 36.3, 26, 38.4), final_dest=(26, 36.3, 50, 38.4), marine=(50, 36.3, 73.5, 38.4), lc_no=(73.5, 36.3, 97.5, 38.4),
        table=(2, 40, 97.5, 72.5), cols=dict(sku=(2, 14), desc=(14, 40.5), hs=(40.5, 50), qty=(50, 61.6), unit=(61.6, 73.5), price=(73.5, 85.4), amount=(85.4, 97.5)),
        total_page=(15, 72.8, 50, 74.6), consignment_total=(15, 74.8, 50, 76.6), total=(50, 76.6, 83, 78.6), currency_box=(83, 79.3, 100, 81.6),
        sign_company=(50, 82.3, 97.5, 84.3), sign_name=(50, 85, 97.5, 86.8), sign_title=(50, 88.2, 97.5, 91),
    ),
    "T5": dict(
        title="COMMERCIAL INVOICE", currency="USD", mdy=True,
        pi_no=(13, 8.6, 50, 11.4), no_date=(59, 8.6, 93, 11.4),
        buyer_name=(12.5, 12, 50, 15), seller_name=(54.5, 12, 93, 15),
        buyer_addr=(7, 16, 50, 21.8), seller_addr=(50, 16, 93, 21.8),
        buyer_email=(13, 22.6, 50, 25.4), seller_email=(55, 22.6, 93, 25.4),
        pol=(7, 27, 29, 30), vessel=(29, 27, 50, 30), pod=(7, 31, 29, 34), voyage=(29, 31, 50, 34),
        sailing=(7, 35, 29, 38.5), final_dest=(29, 35, 50, 38.5),
        lc=(50, 27.3, 93, 30.2), origin=(50, 31, 93, 33), terms=(50, 34.3, 93, 38.8),
        table=(7, 44, 93, 63.3), cols=dict(hs=(7, 20.6), desc=(20.6, 56.5), qty_unit=(56.5, 67), price=(67, 78.5), amount=(78.5, 93)),
        total=(78.5, 63.4, 93, 67.3), signer=(55, 76, 85, 92),
    ),
}


# ───────────────────────── 글자 도구 ─────────────────────────
class Page:
    def __init__(self, j: dict):
        W, H = j["Images"]["width"], j["Images"]["height"]
        self.words = []
        for b in j["bbox"]:
            x = sum(b["x"]) / 4 / W * 100
            y = sum(b["y"]) / 4 / H * 100
            h = (max(b["y"]) - min(b["y"])) / H * 100
            self.words.append(dict(x=x, y=y, h=h, t=b["data"].strip(), used=False))

    def align_t5(self) -> str | None:
        """T5(휴대폰 촬영본)는 문서마다 위아래로 밀리고 크기가 달라서, 기준점 두 개로 y를 맞춘다.
        위: P/I 번호(dd-dd-dd-dddd, 기대 y=10.0, x=21) / 아래: 표 아래 합계 금액(가장 아래 금액, 기대 y=65.4)."""
        top = next((w for w in sorted(self.words, key=lambda w: w["y"])
                    if re.fullmatch(r"\d{2}-\d{2}-\d{2}-\d{4}", w["t"]) and w["y"] < 30), None)
        bots = [w for w in self.words if w["x"] > 76 and 50 < w["y"] < 85 and re.fullmatch(r"\$?\d[\d,]*\.\d{2}", w["t"])]
        if top is None:
            return "no_top_anchor"
        if bots:
            bot = max(bots, key=lambda w: w["y"])
            a = (65.4 - 10.0) / max(1e-6, bot["y"] - top["y"])
            if not 0.85 < a < 1.15:
                a = 1.0
        else:
            a = 1.0
        b = 10.0 - a * top["y"]
        dx = 21.0 - top["x"] if abs(21.0 - top["x"]) < 6 else 0.0
        for w in self.words:
            w["y"] = a * w["y"] + b
            w["x"] = w["x"] + dx
        return None

    def take(self, r) -> list[dict]:
        x0, y0, x1, y1 = r
        out = [w for w in self.words if x0 <= w["x"] <= x1 and y0 <= w["y"] <= y1 and w["t"]]
        for w in out:
            w["used"] = True
        return out


def lines(ws: list[dict], tol: float = 0.9) -> list[str]:
    ws = sorted(ws, key=lambda w: w["y"])
    rows: list[list[dict]] = []
    for w in ws:
        if rows and abs(w["y"] - sum(v["y"] for v in rows[-1]) / len(rows[-1])) <= tol:
            rows[-1].append(w)
        else:
            rows.append([w])
    return [" ".join(v["t"] for v in sorted(r, key=lambda v: v["x"])) for r in rows]


def text(ws) -> str | None:
    s = " ".join(lines(ws)).strip()
    return s or None


def money(s: str | None) -> str | None:
    if not s:
        return None
    m = re.search(r"-?\d[\d,]*(?:\.\d+)?", s.replace(" ", ""))
    if not m:
        return None
    v = m.group().replace(",", "")
    return v if re.fullmatch(r"-?\d+(\.\d+)?", v) else None


def number(s: str | None):
    v = money(s)
    if v is None:
        return None
    f = float(v)
    return int(f) if f.is_integer() else f


def iso_date(s: str | None, mdy: bool) -> str | None:
    if not s:
        return None
    s = s.strip().rstrip(".,")
    m = re.fullmatch(r"(\d{4})[-./](\d{1,2})[-./](\d{1,2})", s)
    if m:
        y, a, b = map(int, m.groups())
        return _ok(y, a, b)
    m = re.fullmatch(r"(\d{1,2})[-./ ]([A-Za-z]{3})[A-Za-z]*[-./ ,]+(\d{4})", s)
    if m:
        d, mo, y = m.groups()
        return _ok(int(y), MON.get(mo.lower()), int(d))
    m = re.fullmatch(r"([A-Za-z]{3})[A-Za-z]*\.? (\d{1,2}),? (\d{4})", s)
    if m:
        mo, d, y = m.groups()
        return _ok(int(y), MON.get(mo.lower()), int(d))
    m = re.fullmatch(r"(\d{1,2})[-./](\d{1,2})[-./](\d{4})", s)
    if m:
        a, b, y = map(int, m.groups())
        if a > 12:
            return _ok(y, b, a)
        if b > 12:
            return _ok(y, a, b)
        return _ok(y, a, b) if mdy else _ok(y, b, a)
    return None


def _ok(y, mo, d):
    import datetime as dt
    try:
        return dt.date(y, mo, d).isoformat()
    except (TypeError, ValueError):
        return None


# 나라 이름 목록 (주소 끝에서 찾음). AI Hub에 나온 표기 + 흔한 나라·별칭. 정답에는 인쇄된 표기 그대로 넣는다.
COUNTRIES = sorted({
    "Rep. of Korea", "Republic of Korea", "Rep. Korea", "South Korea", "Korea", "United States", "United States of America",
    "America", "USA", "U.S.A.", "U.S.", "Australia", "South Africa", "China", "P.R. China", "PRC", "Canada", "Japan",
    "New Zealand", "Rep. of Singapore", "Republic of Singapore", "Singapore", "Taiwan", "Pakistan", "Poland", "Turkey",
    "Luxembourg", "Austria", "Israel", "United Kingdom", "UK", "England", "India", "Iraq", "Libya", "Chile", "Swiss",
    "Switzerland", "Norway", "Hong Kong", "Saudi Arabia", "Brazil", "Kuwait", "Philippines", "Cuba", "Iran", "Mexico",
    "Germany", "France", "Italy", "Spain", "Portugal", "Netherlands", "Belgium", "Denmark", "Sweden", "Finland", "Ireland",
    "Greece", "Czech Republic", "Hungary", "Romania", "Bulgaria", "Russia", "Ukraine", "Belarus", "Kazakhstan", "Uzbekistan",
    "Vietnam", "Viet Nam", "Thailand", "Malaysia", "Indonesia", "Cambodia", "Myanmar", "Laos", "Bangladesh", "Sri Lanka",
    "Nepal", "Mongolia", "Egypt", "Nigeria", "Kenya", "Ghana", "Morocco", "Algeria", "Tunisia", "Ethiopia", "Tanzania",
    "Argentina", "Colombia", "Peru", "Venezuela", "Ecuador", "Uruguay", "Paraguay", "Bolivia", "Panama", "Costa Rica",
    "United Arab Emirates", "UAE", "Qatar", "Oman", "Bahrain", "Jordan", "Lebanon", "Syria", "Yemen", "Afghanistan",
}, key=len, reverse=True)
_POSTAL = re.compile(r"\b(?:C\.?P\.?|ZIP\s*CODE|ZIP|P\.?\s*O\.?\s*BOX|POSTAL\s*CODE)\b\.?:?", re.I)


def _clean_seg(seg: str) -> str:
    seg = re.sub(r"\([^)]*\)", " ", seg)                  # 'Iran (21014-1014)' → 'Iran'
    seg = re.sub(r"\b(?:TEL|FAX|T|F)\)\S*", " ", seg, flags=re.I)   # 'TEL)+7-8497…' 조각
    seg = _POSTAL.sub(" ", seg)                             # CP·ZIP CODE·P.O. Box 표시
    seg = re.sub(r"[\d][\d\s/-]*", " ", seg)                 # 숫자(우편번호·번지)
    return re.sub(r"\s+", " ", seg).strip(" ,.;:-")


def guess_country(segs: list[str]) -> str | None:
    """주소 조각(쉼표 단위)의 끝에서부터 나라 이름을 찾는다. 인쇄된 표기 그대로 돌려주고, 못 찾으면 None.
    예) 'GRO, Mexico, CP 13315' → 'Mexico' / '110099 India' → 'India' / 'Yuen Long Hong Kong' → 'Hong Kong'"""
    for seg in reversed(segs[-3:]):
        c = _clean_seg(seg)
        if not c:
            continue
        low = re.sub(r"\s+", " ", c.lower())
        for name in COUNTRIES:
            n = name.lower()
            if low == n or low.endswith(" " + n):
                return c[len(c) - len(name):]
        return None                                          # 끝 조각에 나라가 없으면 확실하지 않음 → None
    return None


VOYAGE_RE = re.compile(r"(?:V(?:OY(?:AGE)?)?\.?\s*[-.]?\s*\d[\w-]*|\d{2,}[A-Z]?)", re.I)


def split_vessel(ws: list[dict]) -> tuple[str | None, str | None, bool]:
    """'Vessel / Voy.' 칸 → (선박명, 항차, 나눔 성공). 값은 인쇄된 그대로.
    보통 두 줄(선박명 / 'V.738'). 한 줄이면 끝의 'V.', 'V-', 'VOY', 숫자 덩어리를 항차로 본다."""
    ls = lines(ws)
    if not ls:
        return None, None, True
    if len(ls) >= 2 and VOYAGE_RE.fullmatch(ls[-1].strip()):
        return " ".join(ls[:-1]).strip(), ls[-1].strip(), True
    one = " ".join(ls)
    m = re.fullmatch(r"(.+?)\s+(V(?:OY(?:AGE)?)?\.?\s*[-.]?\s*\d[\w-]*)", one, flags=re.I)
    if m:
        return m.group(1).strip(), m.group(2).strip(), True
    return one, None, False


def party(ws: list[dict], drop_head: str | None = None) -> tuple[dict | None, dict]:
    """회사 블록 → {name, city, country}. 첫 줄 = 이름, 전화·우편·메일 줄 앞까지 = 주소."""
    ls = lines(ws)
    if drop_head:
        ls = [l for l in ls if not re.fullmatch(drop_head, l, flags=re.I)]
    if not ls:
        return None, {}
    name = ls[0]
    addr_lines = []
    for l in ls[1:]:
        if re.match(r"(TEL|FAX|ZIP|E-?mail|T\)|F\))", l, flags=re.I):
            break
        addr_lines.append(l)
    addr = " ".join(addr_lines).strip().rstrip(",")
    country = None
    if addr:
        country = guess_country([x.strip() for x in addr.split(",") if x.strip()])
    # 도시는 비움 (팀 결정 11-30: AI Hub 주소는 도시·거리 구분이 안 돼 틀린 도시를 배우느니 null)
    return {"name": name, "city": None, "country": country, "tax_id": None}, {"address": addr}


# ───────────────────────── 품목 표 ─────────────────────────
def table_rows(pg: Page, cfg: dict) -> list[dict]:
    tb = cfg["table"]
    cols = cfg["cols"]
    ws = pg.take(tb)
    anchors = sorted(w["y"] for w in ws if cols["amount"][0] <= w["x"] < cols["amount"][1] and money(w["t"]))
    # 같은 줄에 금액 조각이 둘 이상이면 하나로
    starts = []
    for y in anchors:
        if not starts or y - starts[-1] > 1.0:
            starts.append(y)
    rows = [collections.defaultdict(list) for _ in starts]
    for w in ws:
        if not starts:
            break
        k = max([i for i, s in enumerate(starts) if s <= w["y"] + 1.2] or [0])
        col = next((c for c, (a, b) in cols.items() if a <= w["x"] < b), None)
        if col:
            rows[k][col].append(w)
    items, extra = [], collections.defaultdict(list)
    for r in rows:
        qty = unit = None
        if "qty_unit" in r:
            ls = lines(r["qty_unit"])
            qty = number(ls[0]) if ls else None
            unit = " ".join(ls[1:]).strip() or None
            if unit is None and ls and not re.fullmatch(r"[\d,.]+", ls[0]):
                m = re.fullmatch(r"([\d,.]+)\s*(.+)", ls[0])
                if m:
                    qty, unit = number(m.group(1)), m.group(2)
        if "qty" in r:
            qty = number(text(r["qty"]))
        if "unit" in r:
            unit = text(r["unit"])
        items.append({
            "sku": text(r.get("sku", [])), "description": text(r.get("desc", [])), "details": None,
            "quantity": qty, "unit": unit, "unit_price": money(text(r.get("price", []))),
            "discount_rate": None, "tax_rate": None, "line_total": money(text(r.get("amount", []))),
            "hs_code": text(r.get("hs", [])), "country_of_origin": None,
        })
        if r.get("marks"):
            extra["shipping_marks"].append(" ".join(lines(r["marks"])))
        if r.get("po"):
            extra["po_number"].append(text(r["po"]))
    return items, {k: ", ".join(v) for k, v in extra.items()}


# ───────────────────────── 양식별 조립 ─────────────────────────
def empty() -> dict:
    return {"schema_version": "0.2", "doc_type": "invoice", "invoice_kind": None, "number": None, "issue_date": None,
            "due_date": None, "currency": None, "parties": {"issuer": None, "bill_to": None, "ship_to": None},
            "items": [], "totals": {"gross": None, "discount_total": None, "subtotal": None, "freight": None, "taxes": [],
                                    "tax_total": None, "total": None},
            "payment_terms": None, "payment_instructions": None, "bank": None, "notes": None, "trade": None,
            "other_fields": {}, "other_text": []}


def build(tname: str, j: dict) -> tuple[dict, dict]:
    cfg = Z[tname]
    pg = Page(j)
    g = empty()
    meta = {"template": tname, "heuristic": [], "notes": []}
    of = g["other_fields"]
    mdy = cfg["mdy"]

    def T(key):
        return text(pg.take(cfg[key])) if key in cfg else None

    def setp(role, key, head=None):
        p, info = party(pg.take(cfg[key]), head)
        g["parties"][role] = p
        if p:
            meta["heuristic"] += [f"parties.{role}.country"]
            meta.setdefault("address", {})[role] = info.get("address")

    def trade(k, v):
        if v is None:
            return
        if g["trade"] is None:
            g["trade"] = {}
        g["trade"][k] = v

    def two(key, split_x=None):
        """'번호 ... 날짜' 한 칸. split_x 가 있으면 왼쪽=번호, 오른쪽=날짜 (같은 줄에 나란히 인쇄된 양식).
        없으면 위 줄=번호, 아래 줄=날짜 (T1)."""
        ws = sorted(pg.take(cfg[key]), key=lambda w: (round(w["y"]), w["x"]))
        if not ws:
            return None, None
        if split_x is not None:
            a = " ".join(w["t"] for w in sorted([w for w in ws if w["x"] < split_x], key=lambda w: w["x"])) or None
            b = " ".join(w["t"] for w in sorted([w for w in ws if w["x"] >= split_x], key=lambda w: (w["x"]))) or None
            return a, b
        ls = lines(ws)
        if len(ls) >= 2:
            return ls[0], " ".join(ls[1:])
        parts = ls[0].split()
        return parts[0], " ".join(parts[1:]) or None

    if cfg["title"]:
        g["invoice_kind"] = "commercial"

    if tname == "T1":
        setp("issuer", "shipper"); setp("bill_to", "consignee")
        n = T("notify")
        if n:
            of["notify_party"] = n
        no, dt_ = two("no_date"); g["number"] = no; g["issue_date"] = iso_date(dt_, mdy)
        lc, lcd = two("lc")
        if lc:
            of["lc_number"] = lc
        if lcd:
            of["lc_date"] = lcd
        b = T("lc_bank")
        if b:
            of["lc_issuing_bank"] = b
        g["notes"] = T("remarks")
        trade("port_of_loading", T("pol"))
        for k, f in (("final_dest", "final_destination"), ("carrier", "carrier"), ("sailing", "sailing_on_or_about")):
            v = T(k)
            if v:
                of[f] = v
        items, extra = table_rows(pg, cfg)
        g["totals"]["total"] = money(" ".join(w["t"] for w in pg.take(cfg["total"]) if w["t"].lower() != "total"))
        s = lines(pg.take(cfg["signer"]))
        if s:
            of["signatory_company"] = s[0]
            if len(s) >= 3:
                of["signatory_title"], of["signed_by"] = s[1], " ".join(s[2:])
            elif len(s) == 2:
                of["signed_by"] = s[1]

    elif tname == "T2":
        setp("issuer", "shipper"); setp("bill_to", "consignee")
        no, dt_ = two("no_date", 70); g["number"] = no; g["issue_date"] = iso_date(dt_, mdy)
        lc, lcd = two("lc", 70)
        if lc:
            of["lc_number"] = lc
        if lcd:
            of["lc_date"] = lcd
        r = T("other_ref")
        if r:
            of["other_reference"] = r
        vs, vn, ok = split_vessel(pg.take(cfg["vessel"]))
        if vs:
            of["vessel"] = vs
        if vn:
            of["voyage_no"] = vn
        if not ok:
            meta["notes"].append("vessel_split")
        d = T("departure")
        if d:
            of["date_of_departure"] = d
        trade("port_of_loading", T("pol"))
        f = T("final_dest")
        if f:
            of["final_destination"] = f
        # 'DEQ , Payment term : By T/T' / '8 % : Upon …' / '51 % : …' / '86 % : After inspection within 39 days …'
        # 같은 줄 단어를 정렬 순서가 아니라 위치로 나눈다: 왼쪽(x<65) = 인도 조건, 오른쪽 = 결제 방식·일수
        tw = pg.take(cfg["terms"])
        rows = []
        for w in sorted(tw, key=lambda w: w["y"]):
            if rows and abs(w["y"] - rows[-1][0]["y"]) <= 0.9:
                rows[-1].append(w)
            else:
                rows.append([w])
        rows = [sorted(r, key=lambda w: w["x"]) for r in rows]
        if rows:
            left = [w["t"] for w in rows[0] if w["x"] < 65]
            right = [w["t"] for w in rows[0] if w["x"] >= 65]
            if left:
                rule = left[0].upper()
                if rule in INCOTERMS:
                    trade("incoterms", {"rule": rule, "place": None})
                else:                      # DEQ·DES·DAF·DDU 등 2020 이전 조건: 스키마 enum 밖
                    of["delivery_terms"] = left[0]
            if right:
                g["payment_terms"] = f"By {right[0]}"
                trade("payment_method", right[0])
            pct = [next((w["t"] for w in r if w["x"] < 65), None) for r in rows[1:4]]
            days = next((w["t"] for w in rows[3] if w["x"] >= 65), None) if len(rows) >= 4 else None
            if len(rows) >= 4 and all(pct) and days:
                of["payment_schedule"] = (f"{pct[0]} % : Upon signing the contract / {pct[1]} % : Upon cargo arrival at the discharge port / "
                                          f"{pct[2]} % : After inspection within {days} days from cargo arrival at the discharging port")
        items, extra = table_rows(pg, cfg)
        g["totals"]["total"] = money(T("total"))
        s = lines(pg.take(cfg["signer"]))
        if s:
            of["signatory_company"] = s[0]
            if len(s) >= 3:
                of["signatory_title"], of["signed_by"] = s[1], " ".join(s[2:])
            elif len(s) == 2:
                of["signed_by"] = s[1]

    elif tname == "T3":
        setp("issuer", "shipper"); setp("bill_to", "consignee")
        g["number"] = T("number"); g["issue_date"] = iso_date(T("issue_date"), mdy)
        for k, f in (("buyers_ref", "buyers_ref"), ("dispatch", "port_and_country_of_dispatch"), ("dest_country", "country_of_destination"),
                     ("origin", "country_of_origin")):
            v = T(k)
            if v:
                of[f] = v
        vs, vn, ok = split_vessel(pg.take(cfg["vessel"]))
        if vs:
            of["vessel"] = vs
        if vn:
            of["voyage_no"] = vn
        if not ok:
            meta["notes"].append("vessel_split")
        s = T("sailing")
        if s:
            of["sailing_on_or_about"] = s
        trade("port_of_discharge", T("pod"))
        dterm = T("delivery_terms")
        if dterm:
            of["delivery_terms"] = dterm
            first = dterm.split()[0].upper()
            if first in INCOTERMS:
                trade("incoterms", {"rule": first, "place": dterm.split(" ", 1)[1] if " " in dterm else None})
        pm = T("pay_method")
        if pm:
            trade("payment_method", pm)
        items, extra = table_rows(pg, cfg)
        g["totals"]["total"] = money(T("total"))
        pt = T("pay_text")
        if pt:
            g["payment_terms"] = pt
            if "USD" in pt and cfg["currency"] == "if_printed":
                g["currency"] = "USD"
        bw = lines(pg.take(cfg["lc_bank"]))
        nm = next((re.sub(r"^-?\s*Name\s*:?\s*", "", l) for l in bw if re.match(r"-?\s*Name", l)), None)
        br = next((re.sub(r"^-?\s*Branch\s*:?\s*", "", l) for l in bw if re.match(r"-?\s*Branch", l)), None)
        if nm:
            of["lc_issuing_bank"] = nm
        if br:
            of["lc_issuing_bank_branch"] = br
        s = lines(pg.take(cfg["signer"]))
        if s:
            of["signatory_company"] = s[0]
            if len(s) >= 3:
                of["signatory_title"], of["signed_by"] = s[1], " ".join(s[2:])
            elif len(s) == 2:
                of["signed_by"] = s[1]

    elif tname == "T4":
        setp("issuer", "shipper"); setp("bill_to", "consignee")
        b, _ = party(pg.take(cfg["buyer"]))
        if b:
            of["buyer"] = b["name"]
        for k, f in (("pages", "pages"), ("bl", "bl_number"), ("reference", "reference"), ("buyers_ref", "buyer_reference"),
                     ("dispatch_method", "method_of_dispatch"), ("shipment_type", "type_of_shipment"), ("origin", "country_of_origin"),
                     ("dest_country", "country_of_final_destination"), ("vessel", "vessel"), ("voyage", "voyage_no"),
                     ("final_dest", "final_destination"), ("marine", "marine_cover_policy_no"), ("lc_no", "lc_number"),
                     ("total_page", "total_this_page"), ("consignment_total", "consignment_total"),
                     ("sign_company", "signatory_company"), ("sign_name", "signed_by"), ("sign_title", "signatory_title")):
            v = T(k)
            if v:
                of[f] = v
        cur = T("currency_box")                 # 'Currency' 칸: 통화 코드면 정식 칸, 아니면 원문을 other_fields
        if cur and re.fullmatch(r"[A-Z]{3}", cur.strip()):
            g["currency"] = cur.strip()
        elif cur:
            of["currency"] = cur
        g["number"] = T("number")
        d = T("departure")
        if d:
            of["date_of_departure"] = d
        trade("port_of_loading", T("pol")); trade("port_of_discharge", T("pod"))
        pay = T("pay")
        if pay:
            g["payment_terms"] = pay
            # 'Terms / Method of Payment' 칸(DEBIT·CASH·CHECK·CREDIT): T2·T5 처럼 결제 방식 칸에도 같은 값
            # (12-07 작업지시 할 일 3, 한병준: 정답에도 값을 넣는 쪽 (나). 김종호 님과 확정 전)
            trade("payment_method", pay)
        items, extra = table_rows(pg, cfg)
        g["totals"]["total"] = money(T("total"))

    elif tname == "T5":
        warn = pg.align_t5()
        if warn:
            meta["notes"].append(warn)
        g["currency"] = "USD"  # 품목 표 머리에 'USD' 인쇄
        g["parties"]["bill_to"], ib = party([{"t": T("buyer_name") or "", "x": 0, "y": 0, "h": 1}] + pg.take(cfg["buyer_addr"]))
        g["parties"]["issuer"], ii = party([{"t": T("seller_name") or "", "x": 0, "y": 0, "h": 1}] + pg.take(cfg["seller_addr"]))
        for role, info in (("bill_to", ib), ("issuer", ii)):
            if g["parties"][role]:
                meta["heuristic"] += [f"parties.{role}.country"]
                meta.setdefault("address", {})[role] = info.get("address")
        pi = T("pi_no")
        if pi:
            of["pi_number"] = pi
        no, dt_ = two("no_date", 67); g["number"] = no; g["issue_date"] = iso_date(dt_, mdy)
        for k, f in (("buyer_email", "buyer_email"), ("seller_email", "seller_email"), ("vessel", "vessel"), ("voyage", "voyage_no"),
                     ("final_dest", "final_destination"), ("origin", "country_of_origin")):
            v = T(k)
            if v:
                of[f] = v
        s = T("sailing")
        if s:
            of["sailing_on_or_about"] = s
        trade("port_of_loading", T("pol")); trade("port_of_discharge", T("pod"))
        lc, lcd = two("lc", 67)
        if lc:
            of["lc_number"] = lc
        if lcd:
            of["lc_date"] = lcd
        tl = lines(pg.take(cfg["terms"]))
        if tl:
            first = tl[0].split()
            if first and first[0].upper() in INCOTERMS:
                trade("incoterms", {"rule": first[0].upper(), "place": " ".join(first[1:]) or None})
            else:
                of["delivery_terms"] = tl[0]
            if len(tl) >= 2:
                g["payment_terms"] = " ".join(tl[1:])
                trade("payment_method", " ".join(tl[1:]))
        items, extra = table_rows(pg, cfg)
        g["totals"]["total"] = money(T("total"))
        # 서명란: 맨 위 잘린 글자 조각(y<79.6, 예 '. of Korea') / 직함(79.6~86) / 이름(86 이상)
        sw = pg.take(cfg["signer"])
        frag = text([w for w in sw if w["y"] < 79.6])
        title = text([w for w in sw if 79.6 <= w["y"] < 86])
        name = text([w for w in sw if w["y"] >= 86])
        if frag:
            g["other_text"].append(frag)
        if title:
            of["signatory_title"] = title
        if name:
            of["signed_by"] = name

    g["items"] = items
    of.update(extra)
    if g["trade"] is not None:
        t = g["trade"]
        g["trade"] = {k: t.get(k) for k in ("incoterms", "payment_method", "port_of_loading", "port_of_discharge",
                                             "latest_shipment_date", "partial_shipment", "transshipment")}
    meta["unused_words"] = [w["t"] for w in pg.words if not w["used"] and w["t"]]
    meta["n_words"] = len(pg.words)
    # 자동 생성이 의심스러운 문서 → 사람 검수 대상 (채점에서 빼거나 고쳐서 씀)
    why = []
    if not g["items"] or not all(i["description"] and i["quantity"] is not None and i["line_total"] for i in g["items"]):
        why.append("item_incomplete")
    if tname != "T4" and g["issue_date"] is None:
        why.append("no_issue_date")
    if g["number"] is None:
        why.append("no_number")
    if g["totals"]["total"] is None:
        why.append("no_total")
    if meta["unused_words"]:
        why.append("words_outside_zones")
    if "vessel_split" in meta["notes"]:
        why.append("vessel_split")
    meta["needs_review"] = why
    # AI Hub는 금액을 무작위로 넣은 합성 문서 → 검산 평가(R-09~R-14, W-06)에서 뺄 수 있게 표시
    from decimal import Decimal as _D
    it = g["items"]
    line_ok = all(abs(_D(str(i["quantity"])) * _D(i["unit_price"]) - _D(i["line_total"])) <= _D("0.01")
                  for i in it if i["quantity"] is not None and i["unit_price"] and i["line_total"])
    sum_ok = None
    if g["totals"]["total"] and it and all(i["line_total"] for i in it):
        sum_ok = abs(sum(_D(i["line_total"]) for i in it) - _D(g["totals"]["total"])) <= _D("0.01")
    meta["arithmetic_consistent"] = bool(line_ok and sum_ok)
    return g, meta


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/data/dgu/DA1_TradePilot_LLM_V1/TradePilot/data/aihub_commercial_invoice")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    root = Path(args.root)
    out = Path(args.out) if args.out else root / "gold_v02"
    out.mkdir(parents=True, exist_ok=True)
    man = json.loads((root / "splits" / "manifest.json").read_text(encoding="utf-8"))
    stat = collections.defaultdict(lambda: collections.Counter())
    unused = collections.defaultdict(list)
    n_items = collections.defaultdict(list)
    review = []
    n_vessel_fail = 0
    countries = collections.Counter()
    chg = collections.Counter()
    for doc, v in sorted(man["docs"].items()):
        t = v["template"]
        if t not in Z:
            continue
        j = json.loads((root / "labels" / v["inv"] / f"{doc}.json").read_text(encoding="utf-8"))
        g, meta = build(t, j)
        meta.update(split=v["split"], inv=v["inv"])
        (out / f"{doc}.json").write_text(json.dumps(g, ensure_ascii=False, indent=1), encoding="utf-8")
        (out / f"{doc}.meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        s = stat[t]
        s["docs"] += 1
        for k in ("number", "issue_date", "currency", "payment_terms"):
            s[k] += g[k] is not None
        s["total"] += g["totals"]["total"] is not None
        s["issuer"] += g["parties"]["issuer"] is not None
        s["bill_to"] += g["parties"]["bill_to"] is not None
        s["trade"] += g["trade"] is not None
        s["arith_ok"] += meta["arithmetic_consistent"]
        s["items>0"] += len(g["items"]) > 0
        s["items_complete"] += bool(g["items"]) and all(i["description"] and i["quantity"] is not None and i["line_total"] for i in g["items"])
        unused[t].append(len(meta["unused_words"]) / max(1, meta["n_words"]))
        n_vessel_fail += "vessel_split" in meta["notes"]
        for role in ("issuer", "bill_to"):
            p = g["parties"][role]
            if p:
                countries[p["country"]] += 1
        if t == "T4":
            chg["t4_currency"] += g["currency"] is not None
            chg["t4_other_currency"] += "currency" in g["other_fields"]
        if t == "T5":
            chg["t5_title"] += "signatory_title" in g["other_fields"]
            chg["t5_fragment"] += bool(g["other_text"])
        if meta["needs_review"]:
            review.append((doc, t, v["split"], ",".join(meta["needs_review"])))
        n_items[t].append(len(g["items"]))
    keys = ["docs", "number", "issue_date", "currency", "issuer", "bill_to", "items>0", "items_complete", "total", "payment_terms", "trade", "arith_ok"]
    L = ["# AI Hub 상업송장 → 스키마 v0.2 정답 자동 생성 결과\n",
         "스크립트 `members/hbj/aihub_split/build_gold_v02.py`. 칸별 채움 수(문서 수 대비)와 구역 밖 단어 비율.\n",
         "| 양식 | " + " | ".join(keys) + " | 구역 밖 단어(평균) | 품목 수(평균) |", "|" + "---|" * (len(keys) + 3)]
    for t in sorted(stat):
        s = stat[t]
        L.append(f"| {t} | " + " | ".join(str(s[k]) for k in keys) + f" | {sum(unused[t]) / len(unused[t]):.1%} | {sum(n_items[t]) / len(n_items[t]):.1f} |")
    L += ["", f"## 검수 필요 문서 {len(review)}건 (`*.meta.json`의 needs_review, 목록 `needs_review.txt`)", ""]
    L += [f"- {d} ({t}, {s}): {w}" for d, t, s, w in review]
    (out / "needs_review.txt").write_text("".join("\t".join((d, t, s, w)) + "\n" for d, t, s, w in review), encoding="utf-8")
    L += ["", "## 참고", "", "- misc(마스킹된 실제 문서 68건)는 양식이 제각각이라 자동 생성 대상이 아니다. 사람이 정답을 달아야 한다.",
          "- party.city 는 모두 null (팀 결정). country 는 주소 끝에서 알려진 나라 이름을 찾아 인쇄 표기 그대로 (`*.meta.json`의 heuristic). 채점할 때 따로 보거나 빼는 것을 권장.",
          "- 금액·날짜가 무작위인 합성 문서라 금액 검산은 맞지 않는다 (추출 채점에는 문제없음).",
          "- 라벨에 없는 글자는 정답에도 없다 (예: T4 'Dlack & Decker'의 '&'는 라벨에 빠져 있음). 정답은 '라벨에 있는 인쇄 글자' 기준이다.",
          "- '$'만 인쇄된 양식(T1·T2·T4)은 currency=null. T3는 결제 문장에 'USD'가 있어 USD, T5는 품목 표 머리의 'USD'로 USD.",
          "- other_fields 정해 둔 키는 11-30 팀 확정 목록(B안)을 따른다: notify_party, vessel, voyage_no, lc_number, lc_date, "
          "lc_issuing_bank, bl_number, final_destination, sailing_on_or_about, shipping_marks, signed_by, delivery_terms "
          "(+ order_id, order_date, customer_id, po_number, salesperson, account_number, approved_by). 그 밖은 라벨 snake_case.",
          f"- 11-30 키 확정 반영: T2·T3의 vessel_voyage → vessel + voyage_no 로 나눔. 나누지 못한 문서 {n_vessel_fail}건 (needs_review: vessel_split).",
          "",
          "## 11-30 수정 (이규남 「도시·통화 수정 지시문」)",
          "",
          f"- [1] 도시: issuer·bill_to 의 city 를 모두 null. 나라: 주소 끝에서 나라 이름을 찾음 (우편번호 표시 CP·ZIP CODE·P.O. Box, 숫자, 괄호, TEL 조각 제거). "
          f"찾지 못한 회사 {countries[None]}곳은 country=null.",
          f"- [2] T4 통화: 'Currency' 칸이 대문자 3글자면 정식 칸 currency ({chg['t4_currency']}건), 아니면 원문을 other_fields.currency ({chg['t4_other_currency']}건).",
          f"- [3] T5 서명란을 줄 위치로 나눔: 직함 → other_fields.signatory_title ({chg['t5_title']}건), 이름 → signed_by, "
          f"맨 위 잘린 글자 조각(예 '. of Korea') → other_text ({chg['t5_fragment']}건).",
          "- 나라별 회사 수: " + ", ".join(f"{k}: {c}" for k, c in countries.most_common())]
    (out / "GOLD_REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
