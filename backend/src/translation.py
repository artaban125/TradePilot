"""[5] LLM 1차 번역 (W-08): 키워드 RAG가 'llm'으로 남긴 칸(품명·비고·지급 안내 등)을 한국어로.

순서 (설계서 6장): 용어 자리 고정(마스킹) → LLM 번역 → 고정한 자리를 용어집 번역으로 복원 → 숫자·고정 자리 검사.
- mock 모드: backend/mock/demo_*.json 의 llm1 (칸 경로 → 한국어)
- model 모드: llm.generate. 검사에 걸리면 번역을 버리고 '번역 확인 필요'로 (UX 정의서 4.5)
- LLM이 없으면: 원문 유지 (source = "pending")
반환 {path: {"ko": str|None, "source": "llm"|"needs_review"|"pending", "reason": str|None}}
"""
from __future__ import annotations

import re

import llm

NUM = re.compile(r"\d+(?:[.,]\d+)*")
SYSTEM = ("너는 무역 서류의 영어 문장을 한국어로 옮기는 번역가다. 뜻만 자연스러운 한국어로 옮기고, "
          "숫자·날짜·회사명·[[T0]] 같은 자리 표시는 그대로 둔다. 설명이나 따옴표 없이 번역문만 출력한다.")


def _mask(text: str, terms: list[dict]):
    keep = []
    for t in sorted([t for t in terms if t.get("lock")], key=lambda t: -t["start"]):
        tag = f"[[T{len(keep)}]]"
        keep.append((tag, t["ko"]))
        text = text[:t["start"]] + tag + text[t["end"]:]
    return text, keep


def _check(src: str, out: str, keep) -> str | None:
    nums_src = sorted(n.replace(",", "") for n in NUM.findall(src))
    nums_out = sorted(n.replace(",", "") for n in NUM.findall(re.sub(r"\[\[T\d+\]\]", "", out)))
    if nums_src != nums_out:
        return "숫자가 원문과 달라짐"
    if any(tag not in out for tag, _ in keep):
        return "용어 자리가 빠짐"
    return None


def translate(fields: list[dict], terms: list[dict], mock: dict | None) -> dict:
    todo = [f for f in fields if f["method"] == "llm" and isinstance(f.get("raw"), str) and f["raw"].strip()]
    out = {}
    for f in todo:
        p = f["path"]
        if mock is not None:
            v = mock.get(p)
            if isinstance(v, dict) and v.get("needs_review"):
                out[p] = {"ko": None, "source": "needs_review", "reason": v.get("reason")}
            elif v:
                out[p] = {"ko": v, "source": "llm", "reason": None}
            else:
                out[p] = {"ko": None, "source": "pending", "reason": None}
            continue
        if not llm.available():
            out[p] = {"ko": None, "source": "pending", "reason": None}
            continue
        masked, keep = _mask(f["raw"], [t for t in terms if t["path"] == p])
        res = llm.generate(SYSTEM, masked, max_new_tokens=400)
        bad = _check(masked, res, keep)
        if bad:
            out[p] = {"ko": None, "source": "needs_review", "reason": bad}
            continue
        for tag, ko in keep:
            res = res.replace(tag, ko)
        out[p] = {"ko": res, "source": "llm", "reason": None}
    return out
