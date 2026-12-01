"""실제 문서 추출 결과를 인쇄 텍스트(pdf_text.txt)와 대조한다 (정답 없음). 값은 출력하지 않고 칸 이름과 숫자만 출력한다.

실제 기업 문서는 민감 자료라 문서 목록(<목록.jsonl>)과 결과는 서버의 logs/·results/ 에만 두고 커밋하지 않는다.
결과 위치: <K>/results/{real_base_s05,real_ft_s05}/real/<doc_id>.json (run_list.py --out-dir)

  python members/knlee/vlm_ft/real_check.py members/knlee/vlm_ft <목록.jsonl>
"""
import json, re, sys, pathlib
K, L = sys.argv[1], sys.argv[2]
DATE_KEYS = {"issue_date", "due_date", "delivery_date", "order_date", "latest_shipment_date", "expiry_date"}
rows = [json.loads(l) for l in open(L, encoding="utf-8")]

def leaves(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from leaves(v, f"{p}.{k}" if p else k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from leaves(v, f"{p}[]")
    elif o not in (None, "", []):
        yield p, o

def norm(s):
    return re.sub(r"[\s,]", "", str(s)).lower()

def found(v, text, tn):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        cands = {str(v), f"{v:.2f}", f"{v:.0f}" if float(v).is_integer() else str(v), f"{v:.3f}"}
        return any(c.lower() in tn for c in cands)
    s = norm(v)
    if not s:
        return None
    if s in tn:
        return True
    # 긴 문장은 단어 80% 이상 있으면 인정
    w = [x for x in re.findall(r"[a-z0-9]+", str(v).lower()) if len(x) > 2]
    return bool(w) and sum(x in tn for x in w) / len(w) >= 0.8

for tag in ("real_base_s05", "real_ft_s05"):
    print(f"=== {tag}")
    for r in rows:
        f = pathlib.Path(K) / "results" / tag / "real" / (r["doc_id"] + ".json")
        if not f.exists():
            print(f"  {r['doc_id'][:8]}… {r['mode']}: 결과 없음"); continue
        rec = json.loads(f.read_text(encoding="utf-8"))
        pred = rec.get("pred")
        name = ("송장" if r["doc_type"] == "invoice" else "발주서") + "/" + r["mode"]
        if not isinstance(pred, dict):
            print(f"  {name}: JSON 실패 ({rec['seconds']}s)"); continue
        text = (pathlib.Path(r["doc_dir"]) / "pdf_text.txt").read_text(encoding="utf-8")
        tn = norm(text)
        ok, miss, skip = 0, [], 0
        for p, v in leaves({k: v for k, v in pred.items() if k not in ("schema_version", "doc_type")}):
            leaf = p.split(".")[-1].replace("[]", "")
            if leaf in DATE_KEYS or leaf in ("currency", "rule", "invoice_kind", "partial_shipment", "transshipment", "unit_price_basis"):
                skip += 1; continue
            res = found(v, text, tn)
            if res is None: skip += 1
            elif res: ok += 1
            else: miss.append(p)
        n_items = len(pred.get("items") or [])
        of = sorted((pred.get("other_fields") or {}).keys())
        filled = sum(1 for _ in leaves(pred))
        print(f"  {name}: 채운 값 {filled}, 품목 {n_items}줄, 인쇄 확인 {ok}/{ok+len(miss)} (날짜·코드 {skip} 제외), {rec['seconds']}s")
        if miss: print(f"     인쇄 안 보임: {', '.join(sorted(set(miss)))}")
        print(f"     other_fields 키: {', '.join(of) or '-'} / other_text {len(pred.get('other_text') or [])}개 / trade 칸: {', '.join(k for k, v in (pred.get('trade') or {}).items() if v not in (None, '', [], {}))}")
