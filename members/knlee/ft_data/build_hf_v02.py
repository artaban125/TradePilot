"""HF 학습 목록(tradepilot_ft_v2, 정답이 v0.2 이전 형식) → 스키마 v0.2 정답 학습 목록.

- 정답: 김종호 schema_v02.gold_v02 (tools/gold_to_schema.convert + 인쇄된 값만) 를 그대로 쓴다.
- 덧붙이는 규칙 1가지 (세 데이터 통일, 팀 결정 11-30 "인쇄된 값만"):
    할인 열이 인쇄되지 않은 문서(meta.options.show_discount = false)는 items[].discount_rate = null.
    (gold_v02 는 프롬프트 s02/s03 규칙 "none -> 0.00" 에 맞춰 항상 "0.00" 을 채운다. AI Hub·합성 PO 는 null.)
- 평가셋과 겹치는 문서는 학습·검증 목록에서 뺀다 (data/eval/* 의 doc_id).
- 입력 방식(mode)·문서 폴더는 tradepilot_ft_v2 그대로 (scan / pdf / pdf_text).

사용법 (서버, 저장소 최상위에서):
  /data/dgu/miniconda3/envs/vlm-eval/bin/python members/knlee/ft_data/build_hf_v02.py \
      --src data/train/tradepilot_ft_v2 --out data/train/tradepilot_ft_hf_v02
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "members/jongho/vlm_test/scripts"))
import schema_v02  # noqa: E402

HEX = re.compile(r"^[0-9a-f]{16}$")


def eval_ids(eval_root: Path):
    ids = set()
    for p in eval_root.rglob("*"):
        if p.is_dir() and HEX.match(p.name):
            ids.add(p.name)
        elif p.name in ("manifest.jsonl", "manifest.json") and p.is_file():
            txt = p.read_text(encoding="utf-8")
            ids |= set(re.findall(r'"doc_id"\s*:\s*"([0-9a-f]{16})"', txt))
    return ids


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="data/train/tradepilot_ft_v2")
    ap.add_argument("--out", default="data/train/tradepilot_ft_hf_v02")
    ap.add_argument("--eval-root", default="data/eval")
    a = ap.parse_args()
    src, out = ROOT / a.src, ROOT / a.out
    out.mkdir(parents=True, exist_ok=True)
    banned = eval_ids(ROOT / a.eval_root)
    print(f"평가셋 문서 {len(banned)}개")

    report = {}
    for split in ("train", "val"):
        stat = collections.Counter()
        bad_examples = []
        rows_out = []
        for line in open(src / f"{split}.jsonl", encoding="utf-8"):
            r = json.loads(line)
            stat["in"] += 1
            if r["doc_id"] in banned:
                stat["drop_eval_overlap"] += 1
                continue
            d = ROOT / r["doc_dir"]
            gp = json.loads((d / "gold_printed_v2.json").read_text(encoding="utf-8"))
            pdf_text = (d / "pdf_text.txt").read_text(encoding="utf-8")
            meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
            tgt = schema_v02.gold_v02(gp, pdf_text, meta)
            if not (meta.get("options") or {}).get("show_discount"):
                for it in tgt.get("items") or []:
                    if it.get("discount_rate") is not None:
                        stat["discount_to_null"] += 1
                    it["discount_rate"] = None
            errs = schema_v02.validate(tgt)
            if errs:
                stat["drop_schema_error"] += 1
                if len(bad_examples) < 5:
                    bad_examples.append((r["doc_id"], [str(e)[:160] for e in errs[:2]]))
                continue
            r = dict(r, target=json.dumps(tgt, ensure_ascii=False), source="hf", split=split)
            rows_out.append(r)
            stat[f"mode={r['mode']}"] += 1
            stat[f"type={r['type']}"] += 1
        with open(out / f"{split}.jsonl", "w", encoding="utf-8") as fh:
            for r in rows_out:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        stat["out"] = len(rows_out)
        report[split] = dict(stat) | {"schema_error_examples": bad_examples}
        print(split, dict(stat))
        for b in bad_examples:
            print("   ", b)
    (out / "build_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
