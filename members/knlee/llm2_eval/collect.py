"""적절성 평가 30건: 실제 서비스(8000)로 처리해 해설·할 일·확인 필요·핵심 값·쪽 이미지를 모은다. 12-08 이규남
AI Hub(공개 불가)·실제 회사 문서는 넣지 않는다. 보관함에 안 쌓이게 끝에 1바이트를 붙여 올린다."""
import glob, io, json, random, time, urllib.request, uuid
from pathlib import Path
from PIL import Image
R = Path("/data/dgu/DA1_TradePilot_LLM_V1/TradePilot")
OUT = Path("/data/dgu/DA1_TradePilot_LLM_V1/TradePilot/data/eval/llm2_eval_20261208"); (OUT / "img").mkdir(parents=True, exist_ok=True)
B = "http://127.0.0.1:8000"
rnd = random.Random(20261208)
pick = []
for f in sorted(glob.glob(str(R / "backend/mock/docs/2026/*.pdf"))):
    pick.append(("시연 문서", f))
dev = [json.loads(l) for l in open(R / "members/jongho/vlm_test/eval_v4/data/eval_v4_dev.jsonl")]
for dt_, n in (("invoice", 10), ("purchase_order", 4)):
    rows = sorted([r for r in dev if r["source"] == "hf" and r["doc_type"] == dt_], key=lambda r: r["doc_id"])
    pick += [("HF 공개 " + ("송장" if dt_ == "invoice" else "발주서"), str(R / r["doc_dir"] / "scan.jpg")) for r in rnd.sample(rows, n)]
amt = sorted(d for d in glob.glob(str(R / "data/eval/amount_v1/*")) if not d.endswith("__clean"))
pick += [("금액 오류 합성", d + "/doc.pdf") for d in rnd.sample(amt, 4)]
t200 = sorted([json.loads(l) for l in open(R / "data/eval/v5_dates_test/test200.jsonl")], key=lambda r: r["doc_id"])
pick += [("합성 발주서(처음 보는 양식)", str(R / r["doc_dir"] / "scan.jpg")) for r in rnd.sample(t200, 8)]
assert len(pick) == 30, len(pick)

def post(name, data):
    bd = uuid.uuid4().hex
    body = (f"--{bd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{name}\"\r\nContent-Type: application/octet-stream\r\n\r\n").encode() + data + f"\r\n--{bd}--\r\n".encode()
    return json.load(urllib.request.urlopen(urllib.request.Request(B + "/analyze", body, {"Content-Type": f"multipart/form-data; boundary={bd}"})))
def get(p, raw=False):
    r = urllib.request.urlopen(B + p)
    return r.read() if raw else json.load(r)

docs = []
for i, (group, f) in enumerate(pick, 1):
    p = Path(f); t = time.time()
    j = post(p.name, p.read_bytes() + b"\n")
    while True:
        s = get(f"/status/{j['id']}")
        if s.get("done") or s.get("error"): break
        time.sleep(1)
    if s.get("error"):
        print(i, group, p, "오류", s["error"]); continue
    r = get(f"/result/{j['id']}")
    im = Image.open(io.BytesIO(get(f"/page/{j['id']}", raw=True))).convert("RGB")
    im.thumbnail((1100, 1500))
    did = f"d{i:02d}"
    im.save(OUT / "img" / f"{did}.jpg", quality=80)
    e = r["extraction"]; P = e.get("parties") or {}
    nm = lambda k: (P.get(k) or {}).get("name")  # noqa: E731
    docs.append({
        "id": did, "group": group, "file": p.parent.name if p.name in ("scan.jpg", "doc.pdf") else p.name,
        "input": r["meta"]["input_kind"], "doc_type": e.get("doc_type"), "seconds": round(time.time() - t, 1),
        "summary": {"번호": e.get("number"), "발행처": nm("issuer"), "구매처/공급사": nm("bill_to") or nm("vendor"),
                    "통화": e.get("currency"), "총액": (e.get("totals") or {}).get("total"), "결제 조건": e.get("payment_terms"),
                    "핵심 날짜": f"{r['key_date']['label']} {r['key_date'].get('value') or '없음'}" + (" (계산)" if r["key_date"].get("estimated") else "")},
        "issues": [{"rule": x["rule"], "title": x["title"], "message": x["message"]} for x in r["issues"]],
        "explanation": r["explanation"]["text"], "explain_source": r["meta"]["explain_source"],
        "todos": [{"text": c["text"], "kind": "llm" if c.get("source") == "llm" else ("rule" if c.get("rule_id") else "pay"),
                   "rule_id": c.get("rule_id"), "dept": c.get("dept"), "evidence": c.get("evidence")} for c in r["checklist"]],
    })
    print(i, group, docs[-1]["file"], r["meta"]["input_kind"], f"{docs[-1]['seconds']}s", "할 일", len(r["checklist"]), "경고", [x["rule"] for x in r["issues"]])
json.dump({"made": "2026-12-08", "commit": "f3deeea", "model": "v4 + A.X 4.0 Light", "docs": docs}, open(OUT / "docs.json", "w"), ensure_ascii=False, indent=1)
print("저장", OUT, len(docs))
