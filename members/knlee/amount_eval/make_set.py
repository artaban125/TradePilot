"""금액 검산 평가 세트 만들기: 글자가 있는 PDF 에서 인쇄된 금액 하나를 틀린 값으로 바꿔 다시 인쇄한다.

왜: 검산 코드가 틀린 금액을 잡는지뿐 아니라, VLM 이 인쇄된 틀린 숫자를 '고쳐 읽지' 않고 그대로 읽는지 봐야 한다.
AI Hub 송장은 인쇄된 금액이 원래 맞지 않아 쓰지 않는다 (12-04 결정).

입력  합성 발주서 PDF (data/synth_po_v1/<id>.pdf + ft/docs/<id>/gold.json) 와 시연 문서 (backend/mock/docs, demo_*.json)
출력  <out>/<case>/ doc.pdf, pdf.png(150dpi), pdf_text.txt, scan.jpg, gold.json(인쇄된 대로), label.json
      case = <원본 id>__clean (그대로) 또는 <원본 id>__<틀린 종류>

틀린 종류 (문서마다 하나)
  line   품목 한 줄의 금액        → 기대 경고 R-09 (품목 금액), R-10 소계
  qty    품목 한 줄의 수량        → R-09
  sub    소계 (소계 칸에 할인 전 금액이 찍힌 문서는 그 값) → R-10 소계·총액 또는 V-03
  tax    세금 합계 (세금이 있을 때) → R-10 총액 (세금 줄이 있으면 R-11)
  total  총액                     → R-10 총액
바꾸는 방법: 이웃한 두 숫자 자리 바꾸기(15,691.93 → 15,961.93) 또는 한 자리 바꾸기. 인쇄 형식(1.234,56 / 1,23,456.78 …)은 그대로.

사용 (서버, 저장소 최상위):
  python members/knlee/amount_eval/make_set.py --out data/eval/amount_v1 --per-template 6
"""
from __future__ import annotations

import argparse
import copy
import json
import random
import re
import sys
from decimal import Decimal
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "members/knlee/synth_po"))
import degrade  # noqa: E402

KINDS = ["line", "qty", "sub", "tax", "total"]
EXPECT = {"line": ["R-09", "R-10"], "qty": ["R-09"], "sub": ["R-10", "V-03"], "tax": ["R-10", "R-11"], "total": ["R-10"]}
STYLES = {"en": (",", "."), "de": (".", ","), "ch": ("'", "."), "fr": (" ", ","), "plain": ("", ".")}


# ---------------------------------------------------------------- 인쇄 형식
def fmt(v: Decimal, places: int, style: str) -> str:
    s = f"{v:,.{places}f}"
    if style == "in":
        ip, _, fp = s.replace(",", "").partition(".")
        head, last = ip[:-3], ip[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        ip = ",".join(([head] if head else []) + groups + [last]) if len(ip) > 3 else ip
        return ip + ("." + fp if fp else "")
    th, dp = STYLES[style]
    return s.replace(",", "#").replace(".", dp).replace("#", th)


def printed_form(page_text: str, value: str) -> str | None:
    """정답 값('12814.65')이 PDF 에 어떤 모양으로 찍혔는지 찾는다. 한 번만 나오는 모양만 쓴다."""
    v = Decimal(value)
    places = len(value.split(".")[1]) if "." in value else 0
    for style in ("en", "de", "in", "ch", "fr", "plain"):
        s = fmt(v, places, style)
        if len(re.findall(r"(?<![\d.,'])" + re.escape(s) + r"(?![\d])", page_text)) == 1:
            return s
    return None


def mutate(s: str, rng: random.Random) -> str:
    """인쇄 문자열의 숫자만 바꾼다. 이웃한 두 자리 바꾸기를 먼저, 안 되면 한 자리를 바꾼다."""
    idx = [i for i, c in enumerate(s) if c.isdigit()]
    pairs = [(a, b) for a, b in zip(idx, idx[1:]) if b == a + 1 and s[a] != s[b] and not (a == idx[0] and s[b] == "0")]
    if pairs and rng.random() < 0.6:
        a, b = rng.choice(pairs)
        return s[:a] + s[b] + s[a] + s[b + 1:]
    i = rng.choice(idx[1:] if len(idx) > 1 else idx)
    d = str((int(s[i]) + rng.randint(1, 8)) % 10)
    return s[:i] + d + s[i + 1:]


def to_gold(s: str, like: str) -> str:
    """바꾼 인쇄 문자열 → 정답 표준형 (원래 정답의 소수 자릿수 유지)."""
    digits = re.sub(r"\D", "", s)
    places = len(like.split(".")[1]) if "." in like else 0
    return f"{Decimal(digits) / (10 ** places):.{places}f}" if places else str(int(digits))


# ---------------------------------------------------------------- PDF 고치기
def rewrite(pdf: Path, old: str, new: str, out: Path) -> bool:
    """old 가 한 번만 있는 자리를 지우고 new 를 같은 글꼴 크기·색으로 오른쪽 맞춰 다시 쓴다."""
    doc = pymupdf.open(pdf)
    page = doc[0]
    hits = page.search_for(old)
    if len(hits) != 1:
        return False
    r = hits[0]
    span = None
    for b in page.get_text("dict")["blocks"]:
        for line in b.get("lines", []):
            for sp in line["spans"]:
                if old in sp["text"] and pymupdf.Rect(sp["bbox"]).intersects(r):
                    span = sp
    if span is None:
        return False
    bold = bool(re.search(r"bold|black|heavy|semibold", span["font"], re.I)) or bool(span["flags"] & 16)
    font = "hebo" if bold else "helv"
    size = span["size"]
    c = span["color"]
    color = ((c >> 16) & 255) / 255, ((c >> 8) & 255) / 255, (c & 255) / 255
    page.add_redact_annot(r, fill=None)
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE, graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)
    width = pymupdf.get_text_length(new, fontname=font, fontsize=size)
    page.insert_text((r.x1 - width, span["origin"][1]), new, fontname=font, fontsize=size, color=color)
    doc.save(out)
    check = pymupdf.open(out)[0].get_text()
    return new in check and old not in check.replace(new, "")


def render(pdf: Path, case: Path, rng: random.Random):
    page = pymupdf.open(pdf)[0]
    (case / "pdf_text.txt").write_text(page.get_text("text").strip(), encoding="utf-8")
    pix = page.get_pixmap(dpi=150)
    pix.save(case / "pdf.png")
    from PIL import Image
    img = Image.open(case / "pdf.png").convert("RGB")
    degrade.scan(img, rng).save(case / "scan.jpg", quality=80)


# ---------------------------------------------------------------- 문서 하나
def targets(gold: dict) -> dict:
    """틀린 종류 → (정답 경로, 값)"""
    t, items = gold.get("totals") or {}, gold.get("items") or []
    out = {}
    lines = [(i, it) for i, it in enumerate(items) if it.get("line_total") and it.get("quantity")]
    if lines:
        i, it = lines[len(lines) // 2]
        out["line"] = (f"items.{i}.line_total", str(it["line_total"]))
        out["qty"] = (f"items.{i}.quantity", str(it["quantity"]))
    if t.get("subtotal") or t.get("gross"):          # 소계 칸에 할인 전 금액이 찍힌 문서는 gross 를 바꾼다
        out["sub"] = [("totals.subtotal", str(t["subtotal"]))] * bool(t.get("subtotal")) + [("totals.gross", str(t["gross"]))] * bool(t.get("gross"))
    if t.get("tax_total"):
        out["tax"] = ("totals.tax_total", str(t["tax_total"]))
    if t.get("total"):
        out["total"] = ("totals.total", str(t["total"]))
    return out


def set_path(d: dict, path: str, value):
    keys = path.split(".")
    for k in keys[:-1]:
        d = d[int(k)] if isinstance(d, list) else d[k]
    k = keys[-1]
    if isinstance(d, list):
        d[int(k)] = value
    else:
        d[k] = int(value) if isinstance(d.get(k), int) else value


def make(src_id: str, pdf: Path, gold: dict, kind_order: list[str], out: Path, rng: random.Random, doc_type: str) -> list[str]:
    made = []
    text = pymupdf.open(pdf)[0].get_text()
    clean = out / f"{src_id}__clean"
    clean.mkdir(parents=True, exist_ok=True)
    (clean / "doc.pdf").write_bytes(pdf.read_bytes())
    render(pdf, clean, rng)
    (clean / "gold.json").write_text(json.dumps(gold, ensure_ascii=False, indent=1), encoding="utf-8")
    (clean / "label.json").write_text(json.dumps({"source": src_id, "doc_type": doc_type, "kind": "clean", "expect": []}, ensure_ascii=False), encoding="utf-8")
    made.append(clean.name)
    tg = targets(gold)
    for kind in kind_order:
        if kind not in tg:
            continue
        cands = tg[kind] if isinstance(tg[kind], list) else [tg[kind]]
        found = [(p, v, printed_form(text, v)) for p, v in cands]
        found = [x for x in found if x[2]]
        if not found:
            continue
        path, value, old = found[0]
        for _ in range(6):
            new = mutate(old, rng)
            if new != old and printed_form(text, to_gold(new, value)) is None:
                break
        case = out / f"{src_id}__{kind}"
        case.mkdir(parents=True, exist_ok=True)
        if not rewrite(pdf, old, new, case / "doc.pdf"):
            case.rename(case.with_name(case.name + "_실패"))
            continue
        render(case / "doc.pdf", case, rng)
        g = copy.deepcopy(gold)
        set_path(g, path, to_gold(new, value))
        (case / "gold.json").write_text(json.dumps(g, ensure_ascii=False, indent=1), encoding="utf-8")
        (case / "label.json").write_text(json.dumps({"source": src_id, "doc_type": doc_type, "kind": kind, "path": path,
                                                      "printed_before": old, "printed_after": new, "gold_before": value,
                                                      "gold_after": to_gold(new, value), "expect": EXPECT[kind]},
                                                     ensure_ascii=False, indent=1), encoding="utf-8")
        made.append(case.name)
        break                                            # 문서마다 틀린 곳은 하나
    return made


def main():
    ap = argparse.ArgumentParser(description="금액 검산 평가 세트 만들기")
    ap.add_argument("--out", required=True)
    ap.add_argument("--per-template", type=int, default=6, help="합성 발주서 양식마다 원본 문서 수")
    ap.add_argument("--seed", type=int, default=1204)
    ap.add_argument("--demo-only", action="store_true", help="시연 문서만 (서버 데이터 없이 시험할 때)")
    a = ap.parse_args()
    out = ROOT / a.out if not Path(a.out).is_absolute() else Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(a.seed)
    made = []
    # 시연 송장·발주서: 틀린 종류마다 하나씩
    for name, demo in (("INV-24-0917_AtlasCycles", "inv"), ("PO-GBR-24-0457", "po")):
        gold = json.loads((ROOT / f"backend/mock/demo_{demo}.json").read_text(encoding="utf-8"))["extraction"]
        pdf = ROOT / f"backend/mock/docs/{name}.pdf"
        made += make(f"demo_{name}", pdf, gold, [], out, rng, gold["doc_type"])
        for kind in KINDS:
            made += [m for m in make(f"demo_{name}", pdf, gold, [kind], out, rng, gold["doc_type"]) if not m.endswith("__clean")]
    if not a.demo_only:
        # 합성 발주서: 평가 목록(dev·처음 보는 양식)에 있는 문서만. 양식마다 per-template 건, 틀린 종류를 돌아가며
        rows = []
        for f in ("members/jongho/vlm_test/eval_v4/data/eval_v4_dev.jsonl", "members/knlee/vlm_ft/logs/unseen100.jsonl"):
            rows += [json.loads(x) for x in open(ROOT / f, encoding="utf-8") if x.strip()]
        rows = [r for r in rows if r["source"] == "synth_po"]
        by = {}
        for r in sorted(rows, key=lambda r: r["doc_id"]):
            by.setdefault(r["template"], []).append(r)
        k = 0
        for tpl, rs in sorted(by.items()):
            rng.shuffle(rs)
            for r in rs[:a.per_template]:
                pdf = ROOT / "data/synth_po_v1" / f"{r['doc_id']}.pdf"
                gold = json.loads((ROOT / r["doc_dir"] / "gold.json").read_text(encoding="utf-8"))
                order = KINDS[k % len(KINDS):] + KINDS[:k % len(KINDS)]
                made += make(r["doc_id"], pdf, gold, order, out, rng, "purchase_order")
                k += 1
    (out / "cases.json").write_text(json.dumps(sorted(made), ensure_ascii=False, indent=1), encoding="utf-8")
    kinds = {}
    for m in made:
        kinds[m.split("__")[1]] = kinds.get(m.split("__")[1], 0) + 1
    print("만든 사례", len(made), kinds, "실패", len(list(out.glob("*_실패"))))


if __name__ == "__main__":
    main()
