"""[7] 화면용 결과 JSON (GET /result/{id}). 형식 설명: backend/API.md

추출 JSON(영문 원본)을 그대로 담고, 칸마다 한국어 값(fields)·용어(terms)·확인 필요(issues)·해설·할 일을 덧붙인다.
화면은 extraction 으로 칸 배치를 정하고 fields[path] 로 한국어 값을 얹는다 (frontend/src/adapters/fromResult.js).
"""
from __future__ import annotations

RESULT_VERSION = "0.1"


def term_spans(text: str, terms: list[dict]) -> list[dict]:
    """해설 글에서 용어의 한국어 표기를 찾아 위치를 붙인다 (겹치면 앞의 것)."""
    import re

    cands = []   # (찾을 글, 용어 id): 한국어 표기 → 괄호 뺀 표기 → 원문 표현
    for t in terms:
        ko = t.get("ko") or ""
        for k in dict.fromkeys([ko, re.sub(r"\s*\([^)]*\)", "", ko).strip(), t.get("matched") or ""]):
            if len(k) >= 2:
                cands.append((k, t["id"]))
    spans, taken, done = [], [], set()
    for k, tid in sorted(cands, key=lambda c: -len(c[0])):
        if tid in done:
            continue
        i = text.find(k)
        while i >= 0:
            if not any(a < i + len(k) and i < b for a, b in taken):
                spans.append({"start": i, "end": i + len(k), "term_id": tid})
                taken.append((i, i + len(k)))
                done.add(tid)
                break
            i = text.find(k, i + 1)
    return sorted(spans, key=lambda s: s["start"])


def unique_terms(terms: list[dict]) -> list[dict]:
    out = {}
    for t in terms:
        if t.get("category") == "product":      # 품목 용어는 번역을 고정하는 데만 쓰고 해설에는 보이지 않는다
            continue
        e = out.setdefault(t["id"], {"id": t["id"], "ko": t.get("ko"), "matched": t.get("matched"), "explain": t.get("explain"),
                                     "category": t.get("category"), "tier": t.get("tier"), "paths": []})
        if t["path"] not in e["paths"]:
            e["paths"].append(t["path"])
    return list(out.values())


def build(*, job_id, file_name, mode, ingest_info, val, rag, trans, explain, explain_src, checklist, timings) -> dict:
    doc = val["doc"]
    fields = []
    for f in rag["fields"]:
        tr = trans.get(f["path"])
        ko, source, reason = f.get("ko"), f["method"], None
        if tr:
            ko, source, reason = tr["ko"], tr["source"], tr["reason"]
        fields.append({"path": f["path"], "group": f.get("group"), "label": f.get("label"), "raw": f.get("raw"),
                       "ko": ko, "source": source, "review_reason": reason})
    terms = unique_terms(rag["terms"])
    kd = val["key_date"]
    return {
        "version": RESULT_VERSION,
        "meta": {"job_id": job_id, "file_name": file_name, "mode": mode, "doc_type": doc.get("doc_type"),
                 "input_kind": ingest_info.get("kind"), "pages": ingest_info.get("pages"),
                 "processing_ms": int(sum(timings.values()) * 1000), "stage_ms": {k: int(v * 1000) for k, v in timings.items()},
                 "page_image": f"/page/{job_id}", "explain_source": explain_src},
        "extraction": doc,
        "key_date": kd,
        "issues": val["issues"],
        "fields": fields,
        "terms": terms,
        "explanation": {"text": explain, "term_spans": term_spans(explain, terms)},
        "checklist": checklist,
        "rules": [{k: r.get(k) for k in ("id", "title", "level", "dept")} for r in rag["rules"]],
        "flags": val["flags"],
        "unmatched": rag["unmatched"],
    }
