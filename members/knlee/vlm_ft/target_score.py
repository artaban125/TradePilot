"""설계서 목표 범위(기본·당사자·품목·금액·무역) 정확도. 김종호 score_list 의 compare/후처리를 그대로 쓰고 묶음만 다시 모은다.
금액 = totals.* (subtotal·total·taxes 등).

  python members/knlee/vlm_ft/target_score.py <목록.jsonl> <results/run> [<목록> <run> ...]
"""
import json, sys, collections
from pathlib import Path
sys.argv, args = sys.argv[:1], sys.argv[1:]
sys.path.insert(0, "members/jongho/vlm_test/eval_v4")
import score_list as SL
PP, S = SL.PP, SL.S
prompt_text = SL.ALL_PROMPTS["s05"][1]
for lst, run in zip(args[::2], args[1::2]):
    acc = collections.defaultdict(collections.Counter)
    for l in open(lst, encoding="utf-8"):
        r = json.loads(l); f = Path(run) / r["source"] / (r["doc_id"] + ".json")
        if not f.exists(): continue
        raw = json.loads(f.read_text(encoding="utf-8")).get("pred")
        if raw is None:
            pred = {}
        else:
            pt = None
            if r["mode"] in ("pdf", "pdf_text") and (Path(r["doc_dir"]) / "pdf_text.txt").exists():
                pt = (Path(r["doc_dir"]) / "pdf_text.txt").read_text(encoding="utf-8")
            pred = PP.postprocess(raw, pt, prompt_text)["doc"]
        gold = PP.canon_doc(json.loads(r["target"])); pred = PP.canon_doc(pred if isinstance(pred, dict) else {})
        for grp, k, res in SL.compare(gold, pred, r["doc_type"], r["source"]):
            g = "금액" if k.startswith("totals.") else grp
            if g in ("기본", "당사자", "품목", "금액", "무역"):
                acc[r["source"]][res] += 1; acc["전체"][res] += 1
    print("##", run)
    for s, c in acc.items():
        n = c["ok"] + c["wrong"]; h = c["halluc"] + c["null_ok"]
        print(f"  {s:9s} 정확도 {100*c['ok']/n:5.1f}% ({c['ok']}/{n})  환각률 {100*c['halluc']/max(h,1):4.1f}%")
