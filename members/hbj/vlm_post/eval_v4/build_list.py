"""통합 평가 목록 (dev) 만들기: HF v0.2 val + AI Hub dev + 합성 PO dev.

세 목록은 학습 목록(ft_v4)과 같은 형식·같은 정답 규칙(스키마 v0.2)이다. 파일은 옮기지 않고 목록만 합친다.
  hf        data/train/tradepilot_ft_hf_v02/val.jsonl   (학습에 쓰지 않은 HF 검증 문서)
  aihub     data/aihub_commercial_invoice/ft/dev.jsonl  (양식 T1·T2·T3·T5)
  synth_po  data/synth_po_v1/ft/dev.jsonl               (학습 양식 6종)
test·test_unseen·평가 전용 양식 목록은 열지 않는다 (겹침 검사는 학습 목록과만).

출력: <out>/eval_v4_dev.jsonl, <out>/summary.json
  python build_list.py --out members/jongho/vlm_test/eval_v4/data      (서버, 저장소 최상위에서)
"""
import argparse, collections, json, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))

SRC = [("hf", "data/train/tradepilot_ft_hf_v02/val.jsonl"),
       ("aihub", "data/aihub_commercial_invoice/ft/dev.jsonl"),
       ("synth_po", "data/synth_po_v1/ft/dev.jsonl")]
TRAIN_LISTS = ["data/train/tradepilot_ft_v4_pilot2k/train.jsonl", "data/train/tradepilot_ft_v4/train.jsonl",
               "data/train/tradepilot_ft_hf_v02/train.jsonl", "data/aihub_commercial_invoice/ft/train.jsonl",
               "data/synth_po_v1/ft/train.jsonl"]
MODE_FILE = {"scan": "scan.jpg", "pdf": "pdf.png", "pdf_text": "pdf.png"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    import validate_json
    V = validate_json.load_validators()
    rows, bad = [], collections.Counter()
    for src, p in SRC:
        for line in open(ROOT / p, encoding="utf-8"):
            r = json.loads(line)
            d = ROOT / r["doc_dir"]
            g = json.loads(r["target"])
            meta = {}
            if src == "aihub":
                mf = ROOT / "data/aihub_commercial_invoice/gold_v02" / f"{r['doc_id']}.meta.json"
                meta = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else {}
                if meta.get("needs_review"):
                    bad["aihub_needs_review"] += 1
                    continue
            if not (d / MODE_FILE[r["mode"]]).exists() or (r["mode"] == "pdf_text" and not (d / "pdf_text.txt").exists()):
                bad["missing_file"] += 1
                continue
            if validate_json.check(g, V):
                bad["schema_error"] += 1
                continue
            rows.append({"doc_id": r["doc_id"], "doc_dir": r["doc_dir"], "mode": r["mode"], "source": src,
                         "doc_type": g["doc_type"], "template": r.get("template") or r.get("layout"),
                         "split": r.get("split"), "arithmetic_consistent": meta.get("arithmetic_consistent", src != "aihub"),
                         "target": r["target"]})
    ids = {r["doc_id"] for r in rows}
    overlap = collections.Counter()
    for p in TRAIN_LISTS:
        if (ROOT / p).exists():
            for line in open(ROOT / p, encoding="utf-8"):
                if json.loads(line)["doc_id"] in ids:
                    overlap[p] += 1
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    with open(out / "eval_v4_dev.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    summary = {"n": len(rows), "by_source": collections.Counter(r["source"] for r in rows),
               "by_source_type_mode": collections.Counter(f"{r['source']}/{r['doc_type']}/{r['mode']}" for r in rows),
               "by_template": collections.Counter(f"{r['source']}/{r['template']}" for r in rows),
               "excluded": bad, "overlap_with_train_lists": overlap, "inputs": dict(SRC)}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    if sum(overlap.values()):
        sys.exit("학습 목록과 겹치는 문서가 있음 — 중단")


if __name__ == "__main__":
    main()
