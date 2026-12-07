"""필드 F1 (정밀도·재현율·F1): 서비스 모델 예측 → 후처리기 → 칸별 비교. 기존 채점(eval_v4/score_list.py)을 그대로 쓴다.

칸 판정 (score_list.compare 와 같은 칸·같은 표기 통일·같은 품목 짝짓기, 빈칸만 둘로 나눔)
  ok       정답 있음, 예측 같음                 → TP
  wrong    정답 있음, 예측이 다른 값            → FP 1 + FN 1
  missing  정답 있음, 예측 비움                 → FN
  halluc   정답 비어 있음, 예측이 값을 씀       → FP
  null_ok  둘 다 비어 있음                      → 세지 않음 (TN)
  품목: 정답 품목마다 SKU 가 같은 예측 품목, 없으면 같은 순번과 짝짓는다 (score.match_items).
        짝이 없는 남는 예측 품목의 값은 halluc(FP)로 센다 (score_list 정확도에는 없던 것).
정밀도 = TP / (TP + FP),  재현율 = TP / (TP + FN),  F1 = 2PR / (P + R).  문서·칸 전체를 모아 센다 (micro).
범위
  목표 범위 = 설계서 "필드 F1 (기본정보·기업명·품목·금액·무역 조건)" = score_list 목표 범위와 같음 (기본·당사자·품목·금액·무역)
  전체 칸  = 새 칸·기타까지 모두

  python members/jongho/f1_eval/field_f1.py --set dev554 members/jongho/vlm_test/eval_v4/data/eval_v4_dev.jsonl members/knlee/vlm_ft/results/dev_final_s06_4bitB \
      --set unseen100 members/knlee/vlm_ft/logs/unseen100.jsonl members/knlee/vlm_ft/results/unseen_final_s06_4bitB --out <md>
(서버, 저장소 최상위. GPU 쓰지 않음. 값은 출력하지 않고 칸 이름과 건수만 쓴다)
"""
import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "members/jongho/vlm_test/eval_v4"))
import score_list as SL  # noqa: E402  (score_list 가 postprocess·schema_v02·score 경로를 잡는다)

PP, S, score = SL.PP, SL.S, SL.score


def _empty(v):
    return v in (None, "", [], {})


def cmp4(k, gv, pv):
    if _empty(gv):
        return "null_ok" if _empty(pv) or SL.norm(k, pv) == SL.norm(k, gv) else "halluc"
    if _empty(pv):
        return "missing"
    return "ok" if SL.norm(k, gv) == SL.norm(k, pv) else "wrong"


SL._cmp = cmp4   # compare() 가 부르는 판정만 바꾼다


def judge(gold, pred, dt, src):
    res = [(grp, k, "missing" if k == "other_text" and r == "wrong" else r) for grp, k, r in SL.compare(gold, pred, dt, src)]
    gi = [x for x in gold.get("items") or [] if isinstance(x, dict)]
    pi = [x for x in (pred.get("items") if isinstance(pred, dict) else None) or [] if isinstance(x, dict)]
    used = {id(b) for _, b in score.match_items(gi, pi)}
    for b in pi:
        if id(b) in used:
            continue
        for k in SL.ITEM_MAIN + SL.ITEM_NEW + SL.ITEM_ETC:
            if not _empty(b.get(k)):
                grp = "품목" if k in SL.ITEM_MAIN else "새 칸" if k in SL.ITEM_NEW else "기타"
                res.append((grp, f"items.{k}", "halluc"))
    return res


def prf(c):
    tp, fp, fn = c["ok"], c["wrong"] + c["halluc"], c["wrong"] + c["missing"]
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0), tp, fp, fn


def fmt(c):
    p, r, f, *_ = prf(c)
    return f"{100 * p:.1f}% | {100 * r:.1f}% | **{100 * f:.1f}%**"


def run(lst, pred_dir, prompt_text):
    rows = [json.loads(l) for l in open(ROOT / lst, encoding="utf-8")]
    tgt, allc, grp_c, fld = (collections.defaultdict(collections.Counter) for _ in range(4))
    ndoc, jfail = collections.Counter(), collections.Counter()
    for r in rows:
        f = ROOT / pred_dir / r["source"] / f"{r['doc_id']}.json"
        if not f.exists():
            continue
        src, dt = r["source"], r["doc_type"]
        raw = json.loads(f.read_text(encoding="utf-8")).get("pred")
        ndoc[src] += 1
        if raw is None:
            jfail[src] += 1
            pred = {}
        else:
            pdf_text = None
            if r["mode"] in ("pdf", "pdf_text") and (ROOT / r["doc_dir"] / "pdf_text.txt").exists():
                pdf_text = (ROOT / r["doc_dir"] / "pdf_text.txt").read_text(encoding="utf-8")
            pred = PP.postprocess(raw, pdf_text, prompt_text)["doc"]
        gold = PP.canon_doc(json.loads(r["target"]))
        pred = PP.canon_doc(pred if isinstance(pred, dict) else {})
        for grp, k, res in judge(gold, pred, dt, src):
            for s in (src, "전체"):
                allc[s][res] += 1
                tg = SL.target_group(grp, k)
                if tg:
                    tgt[s][res] += 1
                    grp_c[(s, tg)][res] += 1
                    fld[(s, k)][res] += 1
    ndoc["전체"], jfail["전체"] = sum(ndoc.values()), sum(jfail.values())
    return ndoc, jfail, tgt, allc, grp_c, fld


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", nargs=3, action="append", metavar=("NAME", "LIST", "PRED_DIR"), required=True)
    ap.add_argument("--prompt", default="s06")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    prompt_text = SL.ALL_PROMPTS[a.prompt][1]
    L = ["# 필드 F1 결과 (field_f1.py 자동 생성)", ""]
    for name, lst, pdir in a.set:
        ndoc, jfail, tgt, allc, grp_c, fld = run(lst, pdir, prompt_text)
        srcs = [s for s in ("aihub", "hf", "synth_po") if ndoc[s]] + ["전체"]
        L += [f"## {name}", "", f"- 목록 `{lst}` · 예측 `{pdir}` · 프롬프트 {a.prompt} · 후처리 뒤", "",
              "| 데이터 | 문서 | JSON 실패 | 목표 범위 정밀도 | 재현율 | F1 | 전체 칸 정밀도 | 재현율 | F1 | TP | FP | FN |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for s in srcs:
            _, _, _, tp, fp, fn = prf(tgt[s])
            L.append(f"| {s} | {ndoc[s]} | {jfail[s]} | {fmt(tgt[s])} | {fmt(allc[s])} | {tp} | {fp} | {fn} |")
        L += ["", "**목표 범위 묶음별 F1**", "", "| 데이터 | " + " | ".join(SL.TARGET_GROUPS) + " |", "|---|" + "---|" * len(SL.TARGET_GROUPS)]
        for s in srcs:
            L.append(f"| {s} | " + " | ".join(f"{100 * prf(grp_c[(s, g)])[2]:.1f}%" if sum(prf(grp_c[(s, g)])[3:]) else "-"
                                             for g in SL.TARGET_GROUPS) + " |")   # 정답·예측 모두 빈 칸뿐이면 '-'
        L += ["", "**목표 범위에서 틀린 칸 (FP+FN 많은 순, 데이터별 상위 6)**", "",
              "| 데이터 | 칸 | 맞음 | 틀린 값 | 빠짐 | 환각 | 칸 F1 |", "|---|---|---|---|---|---|---|"]
        for s in srcs[:-1]:
            ks = sorted((k for (s2, k) in fld if s2 == s), key=lambda k: -(sum(prf(fld[(s, k)])[4:6])))[:6]
            for k in ks:
                c = fld[(s, k)]
                if c["wrong"] + c["missing"] + c["halluc"]:
                    L.append(f"| {s} | `{k}` | {c['ok']} | {c['wrong']} | {c['missing']} | {c['halluc']} | {100 * prf(c)[2]:.1f}% |")
        L.append("")
    Path(a.out).write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
