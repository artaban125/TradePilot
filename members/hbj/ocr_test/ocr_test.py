"""사진·스캔 문서의 원문 위치 표시 시험 (hbj 12-09).

전자 PDF 는 화면(frontend/src/adapters/pdfBoxes.js)이 PDF 글자 층에서 추출 값을 찾아 상자를 그린다.
사진·스캔에는 글자 층이 없으니, OCR(RapidOCR, CPU)로 '글자 + 위치'를 만든 뒤 같은 방식으로 값을 찾는다.
  - 값 후보 만들기(variants)·찾기 규칙은 pdfBoxes.js 를 그대로 옮김
  - 비교 기준: 같은 문서의 전자 PDF 를 PDF 글자 층(pymupdf)으로 찾은 결과

입력: data/docs.json, data/<id>.png|pdf|json  (보관함 API 에서 받은 시연 문서)
출력: out/results.json  → viewer.html 로 확인
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).parent
DATA, OUT = HERE / "data", HERE / "out"
MON = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
MONTH = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", str(s).lower()).strip()


def variants(val) -> list[str]:
    if val is None or val == "":
        return []
    s = str(val).strip()
    out = {s}
    d = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", s)
    if d:
        y, m, dd = d.groups()
        mi, di = int(m) - 1, int(dd)
        out |= {f"{dd}/{m}/{y}", f"{m}/{dd}/{y}", f"{dd}.{m}.{y}", f"{y}.{m}.{dd}", f"{y}/{m}/{dd}",
                f"{di} {MON[mi]} {y}", f"{dd} {MON[mi]} {y}", f"{di} {MONTH[mi]} {y}", f"{dd} {MONTH[mi]} {y}",
                f"{MON[mi]} {di}, {y}", f"{MONTH[mi]} {di}, {y}", f"{di}-{MON[mi]}-{y}", f"{dd}-{MON[mi]}-{y}", f"{di} {MON[mi]}. {y}"}
        return list(out)
    if re.fullmatch(r"-?\d+(\.\d+)?", s):
        n = float(s)
        if "." not in s and abs(n) < 1000:
            return []
        out.add(f"{n:,.2f}" if "." in s else f"{int(n):,}")
        return list(out)
    if len(s) > 28:
        out.add(s[:28])
    if len(s) > 20:                     # 두 줄로 나뉜 긴 글: 앞 16자만으로도 찾는다 (시험에서 추가, pdfBoxes 에는 없음)
        out.add(s[:16])
    return [x for x in out if len(x) >= 2]


def pick(x, f):
    v = x
    for p in re.sub(r"\[(\d+)\]", r".\1", f).split("."):
        if v is None:
            return None
        v = v[int(p)] if isinstance(v, list) and p.isdigit() and int(p) < len(v) else (v.get(p) if isinstance(v, dict) else None)
    if isinstance(v, dict):
        if v.get("rule"):   # 인코텀즈 {rule: FOB, place: Busan} → 'FOB Busan', 'FOB' (12-09)
            return [f"{v['rule']} {v['place']}", v["rule"]] if v.get("place") else [v["rule"]]
        return [t for t in (v.get("name"), v.get("description"), v.get("sku")) if t] or None
    return None if isinstance(v, list) or v is None else [v]


def paths(ex: dict) -> list[str]:
    """화면 칸 경로와 비슷하게: 맨 위 값, 묶음 안 값, 당사자·품목은 통째로"""
    out = []
    for k, v in ex.items():
        if k in ("schema_version", "doc_type", "invoice_kind", "currency", "other_fields"):
            continue
        if k == "parties" and isinstance(v, dict):
            out += [f"parties.{r}" for r, p in v.items() if isinstance(p, dict) and p.get("name")]
        elif k == "items" and isinstance(v, list):
            out += [f"items[{i}]" for i in range(len(v))]
            for i, it in enumerate(v):
                out += [f"items[{i}].{c}" for c in ("unit_price", "amount") if isinstance(it, dict) and it.get(c) is not None]
        elif isinstance(v, dict):
            out += [f"{k}.{c}" for c, w in v.items() if w not in (None, "", []) and not isinstance(w, (dict, list))]
        elif v not in (None, "", []) and not isinstance(v, list):
            out.append(k)
    return out


# ---------------------------------------------------------------- 글자 줄 만들기 (좌표는 페이지 대비 비율)
def lines_from_ocr(img: Image.Image, engine):
    W, H = img.size
    t0 = time.perf_counter()
    res, _ = engine(np.array(img))
    ms = (time.perf_counter() - t0) * 1000
    items = []
    for quad, text, score in res or []:
        xs, ys = [p[0] for p in quad], [p[1] for p in quad]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        items.append({"str": text, "x": x0 / W, "y": y0 / H, "w": (x1 - x0) / W, "h": (y1 - y0) / H, "score": float(score)})
    return group(items), items, ms


def lines_from_pdf(pdf: Path):
    import fitz
    doc = fitz.open(pdf)
    pg = doc[0]
    W, H = pg.rect.width, pg.rect.height
    items = [{"str": w[4], "x": w[0] / W, "y": w[1] / H, "w": (w[2] - w[0]) / W, "h": (w[3] - w[1]) / H} for w in pg.get_text("words")]
    return group(items), items


def group(items):
    """같은 높이의 조각을 한 줄로 (pdfBoxes.readLines 와 같은 생각)"""
    items = sorted(items, key=lambda i: (i["y"] + i["h"] / 2, i["x"]))
    lines = []
    for it in items:
        cy = it["y"] + it["h"] / 2
        ln = next((l for l in lines if abs(l["cy"] - cy) < max(0.004, it["h"] * 0.45)), None)
        (ln["items"].append(it) if ln else lines.append({"cy": cy, "items": [it]}))
    out = []
    for l in lines:
        l["items"].sort(key=lambda i: i["x"])
        text, spans, prev = "", [], None
        for it in l["items"]:
            if prev and not text.endswith(" "):
                text += " "
            a = len(text)
            text += it["str"].lower()
            spans.append({"a": a, "b": len(text), **{k: it[k] for k in ("x", "y", "w", "h")}})
            prev = it
        out.append({"text": text, "spans": spans})
    return out


def box_of(line, a, b):
    x0 = y0 = 9.0
    x1 = y1 = -9.0
    for s in line["spans"]:
        if s["b"] <= a or s["a"] >= b:
            continue
        n = max(1, s["b"] - s["a"])
        ca, cb = max(a, s["a"]) - s["a"], min(b, s["b"]) - s["a"]
        x0, x1 = min(x0, s["x"] + s["w"] * ca / n), max(x1, s["x"] + s["w"] * cb / n)
        y0, y1 = min(y0, s["y"]), max(y1, s["y"] + s["h"])
    if x1 < 0:
        return None
    pad = 0.003
    return {"x": x0 - pad, "y": y0 - pad / 2, "w": x1 - x0 + pad * 2, "h": y1 - y0 + pad}


def compact(text: str):
    """띄어쓰기를 뺀 글자와, 뺀 글자 위치 → 원래 위치 표 (OCR 은 띄어쓰기를 자주 빼먹는다: '07Dec2026')"""
    keep = [i for i, ch in enumerate(text) if ch != " "]
    return "".join(text[i] for i in keep), keep


def locate(lines, ex, fields, loose=True):
    out, miss = {}, {}
    packed = [compact(ln["text"]) if loose else (ln["text"], list(range(len(ln["text"])))) for ln in lines]
    for f in fields:
        vals = pick(ex, f)
        if not vals:
            continue
        cands = sorted({norm(c).replace(" ", "") if loose else norm(c) for v in vals for c in variants(v)}, key=len, reverse=True)
        if not cands:
            continue
        for c in cands:
            boxes = []
            for ln, (t, keep) in zip(lines, packed):
                i = t.find(c)
                while i >= 0:
                    a0, b0 = keep[i], keep[i + len(c) - 1] + 1          # 원래 글자 위치
                    raw = ln["text"]
                    before, after = raw[a0 - 1] if a0 else "", raw[b0] if b0 < len(raw) else ""
                    is_num = re.fullmatch(r"[\d.,-]+", c)
                    if not is_num or (not re.match(r"[\d.,]", before) and not re.match(r"\d", after)):
                        bx = box_of(ln, a0, b0)
                        if bx:
                            boxes.append(bx)
                    i = t.find(c, i + len(c))
            if boxes:
                out[f] = boxes[:4]
                break
        else:
            miss[f] = [str(v) for v in vals]
    return out, miss


def main():
    from rapidocr_onnxruntime import RapidOCR
    engine = RapidOCR()
    docs, seen = [], set()
    for d in json.load(open(DATA / "docs.json", encoding="utf8")):
        if d["fileName"] in seen:
            continue
        seen.add(d["fileName"])
        docs.append(d)
    engine(np.array(Image.open(DATA / f"{docs[0]['id']}.png").convert("RGB")))   # 첫 실행 준비(모델 올리기)는 시간에서 뺌
    OUT.mkdir(exist_ok=True)
    results = []
    for d in docs:
        ex = json.load(open(DATA / f"{d['id']}.json", encoding="utf8"))["extraction"]
        sp = DATA / "screen_paths.json"   # 화면이 실제로 찾는 칸 (fromResult 로 뽑음). 없으면 추출 JSON 에서 만든 목록
        base = [x["f"] for x in json.load(open(sp, encoding="utf8"))[d["id"]]] if sp.exists() else paths(ex)
        fields = [f for f in dict.fromkeys(base) if pick(ex, f) and any(variants(v) for v in pick(ex, f))]
        skipped = [f for f in dict.fromkeys(base) if f not in fields]
        img = Image.open(DATA / f"{d['id']}.png").convert("RGB")
        if d["kind"] == "pdf":
            lines, items = lines_from_pdf(DATA / f"{d['id']}.pdf")
            ms = None
        else:
            lines, items, ms = lines_from_ocr(img, engine)
        found, miss = locate(lines, ex, fields)
        r = {**d, "size": img.size, "ocr_ms": ms, "fields": fields, "found": found, "missing": miss, "skipped": skipped,
             "rate": round(len(found) / max(1, len(fields)) * 100, 1), "items": items}
        results.append(r)
        print(f"{d['fileName']:<38} {d['kind']:<5} 찾음 {len(found):>2}/{len(fields):<2} ({r['rate']:>5}%)  "
              + (f"OCR {ms:,.0f} ms" if ms else "PDF 글자 층"))
    json.dump(results, open(OUT / "results.json", "w", encoding="utf8"), ensure_ascii=False)


if __name__ == "__main__":
    main()
