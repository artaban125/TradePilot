"""AI Hub 상업송장 정답(gold_v02) → 파인튜닝·평가 목록 (members/jongho/vlm_test/scripts/train_qlora.py 형식).

지시문 4절 3번 "학습 형식 변환". 기존 data/train/tradepilot_ft_* 와 같은 한 줄 형식:
    {"doc_dir": ..., "type": "invoice", "doc_id": ..., "mode": "scan", "company": <양식>, "layout": <양식>,
     "target": "<정답 JSON 문자열>", "source": "aihub_ci", "split": ...}
- train_qlora.py 는 doc_dir/scan.jpg 를 읽는다 → 문서마다 폴더를 만들고 원본 PNG를 scan.jpg 로 링크한다 (복사 안 함).
  PIL 은 파일 내용으로 형식을 판별하므로 이름이 .jpg 여도 PNG 그대로 읽힌다.
- 이미지만 있고 PDF 텍스트가 없으므로 mode 는 항상 scan.
- 검수 필요 문서(needs_review.txt)와 misc 는 넣지 않는다.

출력 (<root>/ft/):
    train.jsonl  (splits/train)      ← 학습
    val.jsonl    (splits/dev)        ← 학습 중 검증 손실 (train_qlora --val-n 으로 일부만)
    dev.jsonl / test.jsonl / test_unseen.jsonl   ← 평가 목록 (같은 형식, 정답 포함)
    docs/<doc_id>/scan.jpg (링크), gold.json (링크)
    README.md

주의: other_fields 키는 B안(11-30 확정)을 따른다. 정답 규칙이 바뀌면 build_gold_v02.py 로 정답을 다시 만들고 이 스크립트를 다시 실행한다.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
from pathlib import Path

ROOT = "/data/dgu/DA1_TradePilot_LLM_V1/TradePilot/data/aihub_commercial_invoice"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--repo", default="/data/dgu/DA1_TradePilot_LLM_V1/TradePilot",
                    help="doc_dir 을 저장소 기준 상대 경로로 쓰기 위한 저장소 위치 (train_qlora.py 는 저장소에서 실행)")
    args = ap.parse_args()
    root, repo = Path(args.root), Path(args.repo)
    out = root / "ft"
    (out / "docs").mkdir(parents=True, exist_ok=True)

    man = json.loads((root / "splits" / "manifest.json").read_text(encoding="utf-8"))["docs"]
    review = {l.split("\t")[0] for l in (root / "gold_v02" / "needs_review.txt").read_text(encoding="utf-8").splitlines() if l.strip()}
    # 이규남 자동 전수 검사(audit/AUDIT_REPORT.md)가 위치 오류로 판정한 문서 → 학습·평가에서 제외
    ex_p = root / "audit" / "exclude.txt"
    audit_ex = {l.strip().split()[0] for l in ex_p.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")} if ex_p.exists() else set()
    files = {"train": "train", "dev": "val", "test": "test", "test_unseen": "test_unseen"}
    rows = collections.defaultdict(list)
    skipped = collections.Counter()
    for doc, v in sorted(man.items()):
        if v["template"] == "misc":
            skipped["misc"] += 1
            continue
        if doc in review:
            skipped["needs_review"] += 1
            continue
        if doc in audit_ex:
            skipped["audit_exclude"] += 1
            continue
        gold_p = root / "gold_v02" / f"{doc}.json"
        img_p = root / "images" / v["inv"] / f"{doc}.png"
        if not gold_p.exists() or not img_p.exists():
            skipped["missing"] += 1
            continue
        d = out / "docs" / doc
        d.mkdir(exist_ok=True)
        for name, src in (("scan.jpg", img_p), ("gold.json", gold_p)):
            link = d / name
            if link.is_symlink() or link.exists():
                link.unlink()
            os.symlink(os.path.relpath(src, d), link)
        gold = json.loads(gold_p.read_text(encoding="utf-8"))
        try:
            doc_dir = str(d.resolve().relative_to(repo.resolve()))
        except ValueError:
            doc_dir = str(d)
        rows[v["split"]].append({"doc_dir": doc_dir, "type": "invoice", "doc_id": doc, "mode": "scan",
                                 "company": v["template"], "layout": v["template"],
                                 "target": json.dumps(gold, ensure_ascii=False),
                                 "source": "aihub_ci", "split": v["split"]})
    for split, name in files.items():
        with open(out / f"{name}.jsonl", "w", encoding="utf-8") as f:
            for r in rows[split]:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    # dev 는 평가용 이름으로도 (val.jsonl 과 같은 내용)
    (out / "dev.jsonl").write_text((out / "val.jsonl").read_text(encoding="utf-8"), encoding="utf-8")

    cnt = {s: len(rows[s]) for s in files}
    L = ["# AI Hub 상업송장 학습·평가 목록 (train_qlora.py 형식)\n",
         "만든 스크립트: `members/hbj/aihub_split/build_ft_jsonl.py` (정답: `gold_v02/`, 분할: `splits/`)\n",
         "| 파일 | 문서 | 용도 |", "|---|---|---|",
         f"| train.jsonl | {cnt['train']} | 파인튜닝 학습 |",
         f"| val.jsonl (= dev.jsonl) | {cnt['dev']} | 학습 중 검증 손실 / 프롬프트·후처리 개선 평가 |",
         f"| test.jsonl | {cnt['test']} | 최종 평가 (1회) |",
         f"| test_unseen.jsonl | {cnt['test_unseen']} | 처음 보는 양식(T4) 일반화 평가 (1회) |", "",
         f"- 뺀 문서: {dict(skipped)} (misc는 사람 정답 필요, needs_review는 라벨에 글자가 빠진 문서, audit_exclude는 audit/exclude.txt 위치 오류)",
         "- mode는 모두 `scan` (PDF 텍스트 없음). `docs/<id>/scan.jpg`는 원본 PNG로의 링크.",
         "- target은 스키마 v0.2 정답 JSON 문자열(인쇄된 값만). 프롬프트는 같은 v0.2 프롬프트(s02 계열)와 짝을 맞춘다.",
         "- 금액 검산이 맞지 않는 합성 문서다 (gold_v02/*.meta.json의 arithmetic_consistent=false). 검산 평가에는 쓰지 않는다.",
         "- other_fields 키는 11-30 팀 확정 B안(정해 둔 키)을 따른다. 12-02: T3·T5 terms_of_delivery → delivery_terms 통일 (정답 키 37종 중 이름만 다르던 유일한 키).",
         "- 기존 데이터와 섞을 때: 이 파일들의 줄을 data/train/<새 폴더>/train.jsonl 에 이어 붙이면 된다 (doc_dir가 저장소 기준 경로)."]
    (out / "README.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
