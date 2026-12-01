"""학습에 안 쓴 양식 100건 평가 목록: AI Hub T4 50 + 합성 PO P03 25 + P07 25 (seed 42). eval_v4 목록 형식으로 바꾼다.

  python members/knlee/vlm_ft/make_unseen.py members/knlee/vlm_ft/logs/unseen100.jsonl
"""
import json, random, collections, sys
out = sys.argv[1]
rnd = random.Random(42)
ai = [json.loads(l) for l in open("data/aihub_commercial_invoice/ft/test_unseen.jsonl", encoding="utf-8")]
po = [json.loads(l) for l in open("data/synth_po_v1/ft/test_unseen.jsonl", encoding="utf-8")]
train = set()
for l in open("data/train/tradepilot_ft_v4_pilot2k/train.jsonl", encoding="utf-8"):
    train.add(json.loads(l)["doc_dir"])
pick = rnd.sample([r for r in ai if r["layout"] == "T4"], 50)
for t in ("P03_grid_form", "P07_jp_simple"):
    pick += rnd.sample([r for r in po if r["layout"] == t], 25)
rows = []
for r in pick:
    assert r["doc_dir"] not in train
    src = "aihub" if r["source"] == "aihub_ci" else "synth_po"
    rows.append({"doc_id": r["doc_id"], "doc_dir": r["doc_dir"], "mode": r["mode"], "source": src,
                 "doc_type": r["type"], "template": r["layout"], "split": r["split"],
                 "arithmetic_consistent": src != "aihub", "target": r["target"]})
with open(out, "w", encoding="utf-8") as f:
    f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
print(len(rows), collections.Counter((r["template"], r["mode"]) for r in rows))
