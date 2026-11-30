"""합성 PO 출력 폴더 → 팀 학습 목록 형식(jsonl) + 문서 폴더(링크).

형식은 data/train/tradepilot_ft_* · data/aihub_commercial_invoice/ft 와 같다:
  {"doc_dir", "type", "doc_id", "mode", "company", "layout", "target", "source", "split"}
문서 폴더 <out>/ft/docs/<doc_id>/ 는 run_eval.MODES 가 읽는 이름으로 만든다 (복사 없이 상대 링크):
  pdf.png       ← <id>_clean.png   (PDF를 그대로 그린 깨끗한 이미지)
  pdf_text.txt  ← <id>.pdf_text.txt (줄 배치를 유지한 PDF 글자)
  scan.jpg      ← <id>_scan.jpg | <id>_photo.jpg (없으면 깨끗한 이미지 = 글자 없는 PDF·이미지 문서)
  gold.json     ← <id>.gold.json

입력 방식 (팀 결정 11-30: 전자 PDF는 pdf_text, 스캔·사진은 scan)
  - 스캔·사진 이미지가 있는 문서: scan
  - 깨끗한 이미지만 있는 문서: pdf_text 2/3, pdf(이미지만) 1/3  ← HF 학습 목록(prepare_ft_data.py)과 같은 비율

분할: train → train.jsonl, dev → val.jsonl(=dev.jsonl), eval(평가 전용 양식) → test_unseen.jsonl

사용법 (저장소 최상위에서, 리눅스 서버 권장 — 링크를 만든다):
  python members/knlee/synth_po/make_ft.py --src data/synth_po_v1
"""
import argparse
import collections
import json
import os
import random
from pathlib import Path


def link(dst: Path, src: Path):
    if dst.is_symlink() or dst.exists():
        dst.unlink()
    os.symlink(os.path.relpath(src, dst.parent), dst)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="generate.py 출력 폴더 (저장소 최상위 기준 경로)")
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    src = Path(a.src)
    ft = src / "ft"
    docs = ft / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    rng = random.Random(a.seed)

    rows = collections.defaultdict(list)
    for line in open(src / "manifest.jsonl", encoding="utf-8"):
        m = json.loads(line)
        did = m["doc_id"]
        d = docs / did
        d.mkdir(exist_ok=True)
        clean, gold, text = src / f"{did}_clean.png", src / f"{did}.gold.json", src / f"{did}.pdf_text.txt"
        deg = next((p for p in (src / f"{did}_scan.jpg", src / f"{did}_photo.jpg") if p.exists()), None)
        for p in (clean, gold, text):
            if not p.exists():
                raise SystemExit(f"파일 없음: {p}")
        link(d / "pdf.png", clean)
        link(d / "pdf_text.txt", text)
        link(d / "scan.jpg", deg or clean)
        link(d / "gold.json", gold)
        mode = "scan" if deg else ("pdf_text" if rng.random() < 2 / 3 else "pdf")
        g = json.loads(gold.read_text(encoding="utf-8"))
        rows[m["split"]].append({
            "doc_dir": d.as_posix(), "type": "purchase_order", "doc_id": did, "mode": mode,
            "company": m["template"], "layout": m["template"],
            "target": json.dumps(g, ensure_ascii=False), "source": "synth_po", "split": m["split"],
        })

    names = {"train": ["train.jsonl"], "dev": ["val.jsonl", "dev.jsonl"], "eval": ["test_unseen.jsonl"]}
    for split, rs in rows.items():
        for name in names[split]:
            with open(ft / name, "w", encoding="utf-8") as fh:
                for r in rs:
                    fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(split, len(rs), dict(collections.Counter(r["mode"] for r in rs)))


if __name__ == "__main__":
    main()
