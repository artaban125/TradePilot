"""학습 목록 v5 (v4 5,000건 + 날짜 배치를 바꾼 합성 발주서 v2) 와 클라우드 추가 묶음 파일 목록을 만든다.

- v4: data/train/tradepilot_ft_v4_full5k/{train,val}.jsonl (A100 bf16 서비스 모델이 배운 목록, 그대로 둔다)
- 추가: data/synth_po_v2_dates/ft/train.jsonl (generate.py --date-mix v2 --tag d2_, 학습 양식 6종)
- v5 train = v4 train + 추가 train (seed 로 섞음), val = v4 val 150건 그대로 (best 고르는 기준을 v4 와 같게)
- 평가 전용 양식(P03·P07)으로 만든 data/synth_po_v2_dates/ft/test_unseen.jsonl 은 학습에 쓰지 않는다

클라우드에는 이미 올린 v4 묶음에 더해, 이 목록과 추가 문서 파일만 담은 작은 묶음을 따로 올린다.
  python members/knlee/vlm_ft/build_v5_dates.py          # 저장소 최상위에서 (서버)
  tar chf data/bundles/tradepilot_ft_v5_dates_add.tar -T data/bundles/v5_dates_add_files.txt
작성: 이규남 2026-12-04
"""
import json
import random
from pathlib import Path

V4 = Path("data/train/tradepilot_ft_v4_full5k")
ADD = Path("data/synth_po_v2_dates/ft")
OUT = Path("data/train/tradepilot_ft_v5_dates")
LIST = Path("data/bundles/v5_dates_add_files.txt")
FILES = {"scan": ["scan.jpg"], "pdf": ["pdf.png"], "pdf_text": ["pdf.png", "pdf_text.txt"]}   # v4 묶음과 같은 규칙


def rows(p):
    return [json.loads(line) for line in open(p, encoding="utf-8") if line.strip()]


def main():
    v4, add, val = rows(V4 / "train.jsonl"), rows(ADD / "train.jsonl"), rows(V4 / "val.jsonl")
    ids = {r["doc_id"] for r in v4}
    assert not ids & {r["doc_id"] for r in add}, "v4 와 추가 문서 이름이 겹침"
    held = {r["doc_id"] for r in rows(ADD / "test_unseen.jsonl")}
    assert not held & {r["doc_id"] for r in add}
    train = v4 + add
    random.Random(20261204).shuffle(train)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, rs in (("train.jsonl", train), ("val.jsonl", val)):
        with open(OUT / name, "w", encoding="utf-8") as f:
            for r in rs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    files = [f"{OUT}/train.jsonl", f"{OUT}/val.jsonl", f"{OUT}/summary.json"]
    for r in add:
        for name in FILES[r["mode"]]:
            p = Path(r["doc_dir"]) / name
            assert p.exists(), p
            files.append(p.as_posix())
    summary = {"train": len(train), "val": len(val), "v4_train": len(v4), "added": len(add),
               "added_modes": {m: sum(r["mode"] == m for r in add) for m in FILES}}
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    LIST.write_text("\n".join(files) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False), "| 묶음 파일", len(files))


if __name__ == "__main__":
    main()
