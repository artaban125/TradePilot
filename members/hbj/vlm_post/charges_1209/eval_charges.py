"""총액 부가 비용 제안(12-09) 원본 ↔ 복사본 비교.

    python members/hbj/vlm_post/charges_1209/eval_charges.py [--amount-dir data/eval/amount_v1]

A. 부가 비용 시험 문서 10건 + FRC 사진: 팀 서버 VLM 결과(vlm_results/*.json)와 PDF 글자(*.pdf_text.txt)
B. 금액 검산 평가 세트 amount_v1 (서버 data/eval/amount_v1, _results 포함): 일부러 틀린 금액을 여전히 잡는지
저장소 맨 위에서 실행. 원본은 members/jongho, 제안은 members/hbj/vlm_post 후처리기.
"""
import argparse, collections, glob, importlib.util, json, os, sys

R = os.getcwd() + "/"
H = os.path.dirname(os.path.abspath(__file__)) + "/"


def load(name, path):
    sys.path.insert(0, os.path.dirname(path)); spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); sys.path.pop(0); return m


OLD = load("pp_old", R + "members/jongho/vlm_test/scripts/postprocess.py")
NEW = load("pp_new", R + "members/hbj/vlm_post/scripts/postprocess.py")


def r10(mod, pred, txt):
    out = mod.postprocess(json.loads(json.dumps(pred)), pdf_text=txt)
    fl = [f for f in out["flags"] if f["rule"] == "R-10" and f["path"] == "totals.total"]
    act = "error" if any(f["action"] == "error" for f in fl) else "note" if fl else "-"
    return act, [f.get("reason") for f in fl if f["action"] == "note"]


ap = argparse.ArgumentParser(); ap.add_argument("--amount-dir", default="data/eval/amount_v1"); a = ap.parse_args()
print("== A. 부가 비용 시험 문서 (서버 VLM 결과)")
for f in sorted(glob.glob(H + "vlm_results/C*.json")):
    cid = os.path.basename(f)[:-5]; pred = json.load(open(f, encoding="utf8"))["extraction"]
    txt = open(H + f"vlm_results/{cid}.pdf_text.txt", encoding="utf8").read()
    o, _ = r10(OLD, pred, txt); n, why = r10(NEW, pred, txt); ni, _ = r10(NEW, pred, None)
    print(f"  {cid:22s} 지금 {o:5s} → 제안(PDF) {n:5s} | 제안(사진·스캔, 글자 없음) {ni:5s}  {why[0][-60:] if why else ''}")
pred = json.load(open(H + "vlm_results/FRC_photo.json", encoding="utf8"))["extraction"]
print(f"  {'FRC 사진(보험료)':22s} 지금 {r10(OLD, pred, None)[0]:5s} → 제안(사진) {r10(NEW, pred, None)[0]}")

A = a.amount_dir.rstrip("/") + "/"
if not os.path.isdir(A + "_results"):
    sys.exit(f"== B. 건너뜀: {A}_results 없음 (ws157 에서 실행하거나 --amount-dir 지정)")
print("== B. 금액 검산 평가 세트 amount_v1 (일부러 틀린 금액을 잡는지)")
cnt = collections.Counter(); changed = []
for f in sorted(g for g in glob.glob(A + "_results/*.json") if os.path.basename(g).count("__") == 2):
    b = os.path.basename(f)[:-5]; case, mode = b.rsplit("__", 1); kind = case.rsplit("__", 1)[1]
    pred = json.load(open(f, encoding="utf8")).get("pred")
    if not isinstance(pred, dict):
        continue
    tp = A + f"{case}/pdf_text.txt"
    txt = open(tp, encoding="utf8").read() if mode == "pdf_text" and os.path.exists(tp) else None
    o, _ = r10(OLD, pred, txt); n, why = r10(NEW, pred, txt)
    cnt[(kind, mode, o, n)] += 1
    if o != n:
        changed.append((b, o, n, why))
print("  (변조 종류, 입력, 지금, 제안): 건수")
for k, v in sorted(cnt.items()):
    print("  ", k, v)
print("  바뀐 문서", len(changed))
for c in changed:
    print("   ", c)
