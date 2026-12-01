"""예측 other_fields 키 중 정답과 이름만 다른 것 찾기: 같은 문서에서 값이 같은데 키가 다른 쌍 (예측 키 → 정답 키).

  python members/knlee/vlm_ft/mine_keys.py <목록.jsonl> <results/run> [<목록> <run> ...]
"""
import json, re, sys, collections, pathlib
FIXED = {"order_id", "order_date", "customer_id", "po_number", "salesperson", "account_number", "approved_by",
         "notify_party", "vessel", "voyage_no", "lc_number", "lc_date", "lc_issuing_bank", "bl_number",
         "final_destination", "sailing_on_or_about", "shipping_marks", "signed_by", "delivery_terms", "country_of_origin"}
n = lambda v: re.sub(r"[\s,.:;]", "", str(v)).lower()
for lst, run in zip(sys.argv[1::2], sys.argv[2::2]):
    rows = [json.loads(l) for l in open(lst, encoding="utf-8")]
    pairs, miss_fixed, extra = collections.Counter(), collections.Counter(), collections.Counter()
    for r in rows:
        f = pathlib.Path(run) / r["source"] / (r["doc_id"] + ".json")
        if not f.exists(): continue
        p = (json.loads(f.read_text(encoding="utf-8")).get("pred") or {}).get("other_fields") or {}
        g = json.loads(r["target"]).get("other_fields") or {}
        if not isinstance(p, dict): continue
        for pk, pv in p.items():
            if pk in g: continue
            hit = [gk for gk, gv in g.items() if gk not in p and gv not in (None, "") and n(gv) == n(pv)]
            if hit: pairs[(r["source"], pk, hit[0])] += 1
            else: extra[(r["source"], pk)] += 1
        for gk in g:
            if gk in FIXED and gk not in p: miss_fixed[(r["source"], gk)] += 1
    print(f"##### {run}")
    print("이름만 다른 쌍 (예측 → 정답) [정답이 정해 둔 키인 것에 *]:")
    for (s, a, b), c in pairs.most_common(40): print(f"  {c:4d} {s:8s} {a} → {b}{' *' if b in FIXED else ''}")
    print("정해 둔 키가 정답에 있는데 예측에 없음:", ", ".join(f"{s}:{k} {c}" for (s, k), c in miss_fixed.most_common(12)))
    print("예측에만 있는 키 (값도 정답에 없음) 상위:", ", ".join(f"{s}:{k} {c}" for (s, k), c in extra.most_common(15)))
