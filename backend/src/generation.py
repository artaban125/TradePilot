"""[6] LLM 2차 (W-08): 쉬운 해설 + 부서별 체크리스트.

- 해설: members/hbj/ux/LLM_출력규칙.md (3~4문단, 문단 사이 \\n\\n, 문서 → 금액 → 기한·송금 → 확인할 일).
  mock = backend/mock 의 llm2.explanation / model = LLM / LLM이 없으면 정해진 틀로 만든 문장(숫자는 코드 값만).
- 체크리스트: mock = llm2.checklist / 그 밖 = 키워드 RAG가 고른 대응 규칙(knowledge/rules.yaml)의 todo 를 그대로 씀
  (LLM이 할 일을 지어내지 않게, 설계서 P1).
"""
from __future__ import annotations

import json
import re

import llm
from translation import numbers

DEPT = {"경리": "finance", "재무": "finance", "구매": "purchasing", "생산": "production", "물류": "logistics"}
RULES_MD = ("해설 규칙: 3~4문단, 문단 사이는 빈 줄 하나. 문단 안에서 줄을 바꾸지 않는다. 순서는 ① 무슨 문서(누가 어느 나라에서 누구에게 무엇을) "
            "② 금액 구성 → 총액 ③ 기한·송금(발주서는 선적) ④ 확인할 일(확인 필요가 있으면 반드시 따로 한 문단, 단정하지 말고 확인 요청). "
            "문체는 '~입니다'. 금액은 '15,691.93파운드', 날짜는 '2024년 10월 21일'. 아래 사실에 없는 숫자는 쓰지 않는다. 마크다운을 쓰지 않는다.")


def _money(v):
    try:
        return f"{float(v):,.2f}"
    except (TypeError, ValueError):
        return None


def _date_ko(v):
    try:
        y, m, d = str(v).split("-")
        return f"{int(y)}년 {int(m)}월 {int(d)}일"
    except ValueError:
        return None


def facts(doc: dict, ko: dict, issues: list, kd: dict, cur_ko: str | None) -> dict:
    P, t = doc.get("parties") or {}, doc.get("totals") or {}
    is_po = doc.get("doc_type") == "purchase_order"
    frm, to = (P.get("issuer"), P.get("vendor")) if is_po else (P.get("issuer"), P.get("bill_to"))
    return {
        "문서": "발주서" if is_po else "송장",
        "보낸 곳": frm and {"이름": frm.get("name"), "나라": ko.get("parties.issuer.country") or frm.get("country"), "도시": frm.get("city")},
        "받는 곳": to and {"이름": to.get("name"), "나라": ko.get("parties.vendor.country" if is_po else "parties.bill_to.country") or to.get("country")},
        "통화": cur_ko or doc.get("currency"),
        "품목 수": len(doc.get("items") or []),
        "할인 전 합계": _money(t.get("gross")), "할인": _money(t.get("discount_total")), "소계": _money(t.get("subtotal")),
        "운송비": _money(t.get("freight")), "세금": _money(t.get("tax_total")), "총액": _money(t.get("total")),
        "결제 조건": ko.get("payment_terms") or doc.get("payment_terms"),
        kd["label"]: _date_ko(kd["value"]), "기한 추정": kd["estimated"],
        "은행": (doc.get("bank") or {}).get("bank_name"),
        "인도 조건": " ".join(x for x in [((doc.get("trade") or {}).get("incoterms") or {}).get("rule"), ((doc.get("trade") or {}).get("incoterms") or {}).get("place")] if x) or None,
        "확인 필요": [f"{i['title']}: {i['message']}" for i in issues],
    }


def _template(f: dict, kd: dict) -> str:
    """LLM이 없을 때: 숫자는 코드 값만 쓰는 정해진 틀 (해설 규칙과 같은 문단 순서)."""
    cur = f.get("통화") or ""
    frm, to = f.get("보낸 곳") or {}, f.get("받는 곳") or {}
    p1 = f"{frm.get('나라') or ''}의 {frm.get('이름') or '거래처'}가 {to.get('이름') or '우리 회사'}에 보낸 {f['문서']}입니다. 품목은 {f['품목 수']}가지입니다."
    parts = []
    if f.get("할인") and f.get("할인 전 합계"):
        parts.append(f"물건값 {f['할인 전 합계']}{cur}에서 할인 {f['할인']}{cur}을 빼고")
    if f.get("운송비"):
        parts.append(f"운송비 {f['운송비']}{cur}")
    if f.get("세금"):
        parts.append(f"세금 {f['세금']}{cur}")
    p2 = (", ".join(parts) + "를 더해 " if parts else "") + f"총액은 {f.get('총액') or '-'}{cur}입니다."
    when = f.get(kd["label"])
    if f["문서"] == "송장":
        p3 = (f"{kd['label']}은 {when}입니다" + (" (문서에 없어 결제 조건으로 계산한 날짜)" if f.get("기한 추정") else "") + (f". {f['은행']} 계좌로 송금합니다." if f.get("은행") else ".")) if when else "결제 기한이 문서에 없습니다."
    else:
        p3 = (f"{kd['label']}은 {when}입니다" + (f", 인도 조건은 {f['인도 조건']}입니다." if f.get("인도 조건") else ".")) if when else "선적 날짜가 문서에 없습니다."
    paras = [p1, p2, p3]
    if f["확인 필요"]:
        paras.append("확인이 필요한 곳이 있습니다. " + " ".join(f["확인 필요"]))
    return "\n\n".join(paras)


def wrong_numbers(text: str, f: dict) -> list[str]:
    """해설에 있지만 사실에 없는 숫자와 날짜."""
    src = json.dumps(f, ensure_ascii=False)
    have = numbers(src)
    bad = [n for n in numbers(text) if n not in have]
    dates = lambda s: {(m, d) for m, d in re.findall(r"(\d{1,2})월\s*(\d{1,2})일", s)}  # noqa: E731
    return bad + [f"{m}월 {d}일" for m, d in dates(text) - dates(src)]


def explanation(doc, ko, issues, kd, cur_ko, mock: dict | None) -> tuple[str, str]:
    """반환 (해설, 출처: mock|llm|template)."""
    if mock is not None and mock.get("explanation"):
        return mock["explanation"], "mock"
    f = facts(doc, ko, issues, kd, cur_ko)
    if llm.available():
        text = llm.generate(RULES_MD, "사실(JSON):\n" + json.dumps(f, ensure_ascii=False))
        paras = [re.sub(r"^[①-⑩]\s*", "", p.strip()) for p in text.replace("\r", "").split("\n\n") if p.strip()]
        if 2 <= len(paras) <= 5 and not wrong_numbers(text, f):   # 숫자를 지어냈으면 정해진 틀로 쓴다
            return "\n\n".join(p.replace("\n", " ") for p in paras), "llm"
    return _template(f, kd), "template"


AMOUNT_RULES = {"R-09", "R-10", "R-11"}      # 품목 금액·소계·총액·세금 검산


def pay_text(doc: dict, issues: list) -> str:
    """송장의 첫 할 일. 금액 검산에 걸렸으면 문서 총액을 그대로 송금하라고 하지 않고 먼저 확인하게 한다."""
    cur = doc.get("currency") or ""
    total = _money((doc.get("totals") or {}).get("total"))
    bad = [i for i in issues if i.get("rule") in AMOUNT_RULES]
    if not bad:
        return f"{total} {cur}를 결제 기한까지 송금하기".strip()
    calc = next((i["values"]["computed"] for i in bad if i.get("fields") == ["totals.total"] and i.get("values")), None)
    amounts = f"문서 총액 {total} {cur}" + (f", 계산한 총액 {_money(calc)} {cur}" if calc else "")
    return f"거래처에 정확한 금액을 확인한 뒤 결제 기한까지 송금하기 ({amounts.strip()})"


def checklist(doc: dict, rules: list, issues: list, kd: dict, mock: dict | None) -> list:
    if mock is not None and mock.get("checklist"):
        return mock["checklist"]
    out, seen = [], set()
    flagged = {p for i in issues for p in i["fields"]}
    is_inv = doc.get("doc_type") == "invoice"
    t = doc.get("totals") or {}
    if is_inv and t.get("total"):
        out.append({"dept": "finance", "text": pay_text(doc, issues),
                    "due": kd["value"], "important": True, "needs_check": bool(flagged & {"totals.total", "due_date"}),
                    "source_fields": ["totals.total", "due_date"], "rule_id": None})
    for r in rules:
        todo = r.get("todo") or []
        depts = [DEPT.get(d, "finance") for d in (r.get("dept") or ["경리"])]
        ev = [e.get("path") for e in r.get("evidence") or [] if e.get("path") and e.get("path") != "*"]
        for i, txt in enumerate(todo):
            if txt in seen:
                continue
            seen.add(txt)
            out.append({"dept": depts[min(i, len(depts) - 1)] if depts else "finance", "text": txt, "due": None,
                        "important": r.get("level") == "확인 필요", "needs_check": bool(set(ev) & flagged),
                        "source_fields": ev, "rule_id": r.get("id")})
    return out
