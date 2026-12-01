"""실제 송장 추출 결과의 품목 검산 (정답 없음): 품목 줄 수, 수량×단가=금액, 품목 합계와 소계(또는 총액) 차이. 숫자만 출력한다.

문서 목록과 결과는 서버 logs/·results/ 에만 둔다 (real_check.py 와 같은 위치·형식).

  python members/knlee/vlm_ft/real_arith.py members/knlee/vlm_ft <목록.jsonl>
"""
import json, sys, pathlib, re
def num(v):
    if isinstance(v,(int,float)) and not isinstance(v,bool): return float(v)
    try: return float(re.sub(r'[^0-9.\-]','',str(v)))
    except Exception: return None

K, L = sys.argv[1], sys.argv[2]
rows = [json.loads(l) for l in open(L, encoding="utf-8")]
for tag in ("real_base_s05", "real_ft_s05"):
    for r in rows:
        if r["doc_type"] != "invoice": continue
        p = json.loads((pathlib.Path(K) / "results" / tag / "real" / (r["doc_id"] + ".json")).read_text(encoding="utf-8"))["pred"]
        it = p.get("items") or []
        desc = [x.get("description") for x in it]
        amt = [num(x.get("line_total")) for x in it]
        s = sum(a for a in amt if a is not None)
        t = p.get("totals") or {}
        dup = len(desc) - len(set(map(str, desc)))
        q=[(num(x.get("quantity")),num(x.get("unit_price")),num(x.get("line_total"))) for x in it]
        bad = sum(1 for a,b,c in q if None not in (a,b,c) and abs(a*b-c) > 0.02*max(1,abs(c)))
        empty_amt = sum(1 for a in amt if a is None)
        sub, tot = num(t.get("subtotal")), num(t.get("total"))
        ref = sub if sub is not None else tot
        print(f"{tag} {r['mode']}: 품목 {len(it)}줄, 중복 설명 {dup}, 금액 빈 줄 {empty_amt}, 수량×단가≠금액 {bad}줄, 품목합/소계(또는 총액) 차이 {'-' if ref is None else round(s - ref, 2)}")
