"""원본 후처리기(members/jongho)와 hbj 복사본의 flag 를 문서마다 비교한다 (12-07 할 일 2 확인용, CPU).

  python compare_flags.py --list <eval_v4_dev.jsonl> [--pred-dir <results>] --prompt s06
  --pred-dir 를 빼면 정답(target)을 넣어 본다.

출력: (규칙, 경로, action) 별 원본 → 복사본 건수, 그리고 달라진 문서 목록. 추출 결과(doc)가 달라졌는지도 센다.
"""
import argparse, collections, importlib.util, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
from prompt_s05 import ALL_PROMPTS  # noqa: E402  (복사본 prompt, 원본과 같음)


def load_pp(path: Path, name: str):
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    sys.path.pop(0)
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", required=True)
    ap.add_argument("--pred-dir")
    ap.add_argument("--prompt", default="s06")
    ap.add_argument("--orig", default="members/jongho/vlm_test/scripts/postprocess.py")
    a = ap.parse_args()
    old = load_pp(ROOT / a.orig, "pp_orig")
    new = load_pp(HERE.parent / "scripts" / "postprocess.py", "pp_hbj")
    prompt = ALL_PROMPTS[a.prompt][1]
    cnt = collections.defaultdict(lambda: [0, 0])
    diff_docs, doc_changed, n = [], 0, 0
    for line in open(ROOT / a.list, encoding="utf-8"):
        r = json.loads(line)
        if a.pred_dir:
            f = ROOT / a.pred_dir / r["source"] / f"{r['doc_id']}.json"
            if not f.exists():
                continue
            raw = json.loads(f.read_text(encoding="utf-8")).get("pred")
            if raw is None:
                continue
        else:
            raw = json.loads(r["target"])
        pdf_text = None
        pt = ROOT / r["doc_dir"] / "pdf_text.txt"
        if r.get("mode") in ("pdf", "pdf_text") and pt.exists():
            pdf_text = pt.read_text(encoding="utf-8")
        n += 1
        o = old.postprocess(json.loads(json.dumps(raw)), pdf_text, prompt)
        w = new.postprocess(json.loads(json.dumps(raw)), pdf_text, prompt)
        ko = collections.Counter((f["rule"], f["path"], f["action"]) for f in o["flags"])
        kw = collections.Counter((f["rule"], f["path"], f["action"]) for f in w["flags"])
        for k in ko | kw:
            cnt[k][0] += ko[k]
            cnt[k][1] += kw[k]
        if ko != kw:
            diff_docs.append((r["doc_id"], sorted((ko - kw).elements()), sorted((kw - ko).elements())))
        doc_changed += o["doc"] != w["doc"]
    print(f"문서 {n}건 ({'예측 ' + a.pred_dir if a.pred_dir else '정답'})")
    print(f"추출 결과가 달라진 문서: {doc_changed}건")
    print("달라진 flag (규칙, 경로, action): 원본 → 복사본")
    for k, (x, y) in sorted(cnt.items(), key=lambda kv: str(kv[0])):
        if x != y:
            print(f"  {k}: {x} → {y}")
    print(f"flag 가 달라진 문서 {len(diff_docs)}건")
    for d, gone, added in diff_docs:
        print(f"  {d}  사라짐 {gone}  생김 {added}")


if __name__ == "__main__":
    main()
