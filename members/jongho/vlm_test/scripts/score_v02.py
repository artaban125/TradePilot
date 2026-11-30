"""스키마 v0.2 형식 출력 채점 (schemas/ README '사용 순서': VLM 출력 → normalize_extraction → 검사).

정답: gold_printed_v2.json → schema_v02.gold_v02 (tools/gold_to_schema.convert + 인쇄된 값만)
채점: score.py 와 같은 규칙 (정답에 값이 있는 칸만, 품목은 sku 로 짝, 금액은 숫자 값 비교). 형식 정리한 출력으로 채점한다.
추가로 보는 것: 스키마 위반 문서 수 (정리 전 / 정리 후), 기존 형식에 있던 칸 / 스키마에서 생긴 칸 정확도

  python score_v02.py --eval-dir data/eval/tradepilot_dev_qwen --out-dir <결과> --report report.md [--postprocess]

--postprocess: tools/normalize_extraction 대신 규칙 후처리기(postprocess.py, R-01~R-21)를 적용한다.
  나라 표기 통일(R-07)은 정답에도 똑같이 적용해 표기 차이("USA"/"United States")가 오답이 되지 않게 한다.
  인쇄 확인(R-19·R-20)은 pdf·pdf_text 방식에서만 PDF 텍스트로 하고, scan 방식은 텍스트 레이어가 없는 것으로 본다.
--canon-country: 후처리 없이 표기 통일(나라 이름·공백)만 정답·예측 양쪽에 적용 (후처리 효과와 표기 통일 효과를 나눠 보기 위함)
"""
import argparse, collections, json, statistics, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import schema_v02 as S  # noqa: E402
import score  # noqa: E402

OLD_KEYS = set(score.ITEM_KEYS) | {"doc_type", "number", "issue_date", "due_date", "delivery_date", "currency",
                                   "payment_terms", "payment_instructions", "instructions", "carrier", "notes"}


def is_old(k):
    """기존 VLM 테스트 형식에도 있던 칸 (이전 결과와 비교용)."""
    if k.startswith("items."):
        return k.split(".")[1] in score.ITEM_KEYS
    if k.startswith("parties."):
        return not k.endswith(".tax_id")
    if k.startswith("totals."):
        return True
    return k in OLD_KEYS


def checks_for(gold, pred, dt):
    gf, gi, gt = S.flatten(gold, dt)
    pf, pi, pt = S.flatten(pred, dt)
    out = [(k, gv, pf.get(k)) for k, gv in gf.items() if gv is not None]
    for a, b in score.match_items(gi, pi):
        for k in S.ITEM_KEYS:
            if a.get(k) is not None:
                out.append((f"items.{k}", a.get(k), (b or {}).get(k)))
    for i, x in enumerate(gt):
        y = pt[i] if i < len(pt) else {}
        for k in ("rate", "amount"):
            if x.get(k) is not None:
                out.append((f"taxes.{k}", x.get(k), y.get(k)))
    return [(k, gv, pv, S.norm(k, gv) == S.norm(k, pv)) for k, gv, pv in out]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--gold-file", default="gold_printed_v2.json")
    ap.add_argument("--report")
    ap.add_argument("--postprocess", action="store_true")
    ap.add_argument("--canon-country", action="store_true")
    ap.add_argument("--prompt", default="s02", help="R-18 예시 문장 대조에 쓸 프롬프트 (prompt.py PROMPTS)")
    a = ap.parse_args()
    if a.postprocess or a.canon_country:
        import postprocess as PP
        from prompt import PROMPTS
        prompt_text = PROMPTS[a.prompt][1]
    flag_count = collections.Counter()
    ed, od = Path(a.eval_dir), Path(a.out_dir)
    lines, summary = [], []
    for mdir in sorted(p for p in od.iterdir() if p.is_dir()):
        for tdir in sorted(p for p in mdir.iterdir() if p.is_dir()):
            dt = tdir.name
            tot, ok, wrong, ex = collections.Counter(), collections.Counter(), collections.Counter(), {}
            viol_raw, viol_norm = collections.Counter(), collections.Counter()
            n = perfect = parse_fail = bad_raw = bad_norm = 0; secs = []
            for rf in sorted(tdir.glob("*.json")):
                d = ed / dt / rf.stem
                if not (d / a.gold_file).exists():
                    continue
                r = json.loads(rf.read_text(encoding="utf-8"))
                pdf_text = (d / "pdf_text.txt").read_text(encoding="utf-8")
                meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
                gold = S.gold_v02(json.loads((d / a.gold_file).read_text(encoding="utf-8")), pdf_text, meta)
                n += 1; secs.append(r.get("seconds", 0))
                raw = r.get("pred")
                if raw is None:
                    parse_fail += 1
                if a.postprocess:
                    res = PP.postprocess(raw, pdf_text if mdir.name != "scan" else None, prompt_text) \
                        if raw is not None else {"doc": None, "flags": []}
                    pred = res["doc"]
                    for f in res["flags"]:
                        flag_count[(f["action"], f["rule"])] += 1
                else:
                    pred = S.normalize(raw)
                if a.postprocess or a.canon_country:
                    gold, pred = PP.canon_doc(gold), PP.canon_doc(pred)   # 표기만 통일 (R-07 나라, R-08 공백)
                if raw is not None:
                    e1, e2 = S.validate(raw), S.validate(pred)
                    bad_raw += bool(e1); bad_norm += bool(e2)
                    for e in e2:
                        viol_norm[e.split(":")[0]] += 1
                cs = checks_for(gold, pred or {}, dt)
                for k, gv, pv, good in cs:
                    for b in ("전체", S.group_of(k), "기존 칸" if is_old(k) else "스키마 추가 칸"):
                        tot[b] += 1; ok[b] += good
                    if not good:
                        wrong[k] += 1; ex.setdefault(k, (gv, pv))
                perfect += all(c[3] for c in cs)
            if not n:
                continue
            pct = lambda b: f"{100 * ok[b] / tot[b]:.1f}% ({ok[b]}/{tot[b]})" if tot[b] else "-"
            lines.append(f"\n## {mdir.name} / {dt} — {n}건, 전체 {pct('전체')}, 완전일치 {perfect}/{n}, "
                         f"JSON 실패 {parse_fail}, 스키마 위반 정리 전 {bad_raw} → 정리 후 {bad_norm}, "
                         f"평균 {statistics.mean(secs):.1f}s")
            lines.append("| 그룹 | 정확도 |\n|---|---|")
            for b in ("기본정보", "당사자", "품목", "금액", "조건·문구", "계좌", "기타 칸", "기존 칸", "스키마 추가 칸"):
                lines.append(f"| {b} | {pct(b)} |")
            lines.append("\n자주 틀린 칸 (상위 10):")
            for k, c in wrong.most_common(10):
                lines.append(f"- {k}: {c}회  예) 정답={ex[k][0]!r} 예측={ex[k][1]!r}")
            if viol_norm:
                lines.append("\n정리 후 남은 스키마 위반 (위치별):")
                for k, c in viol_norm.most_common(8):
                    lines.append(f"- {k}: {c}")
            summary.append((mdir.name, dt, pct("전체"), pct("기존 칸"), pct("스키마 추가 칸"), f"{perfect}/{n}",
                            parse_fail, f"{bad_raw} → {bad_norm}", f"{statistics.mean(secs):.1f}s"))
    head = ["\n## 요약", "| 방식 | 종류 | 전체 | 기존 칸 | 스키마 추가 칸 | 완전일치 | JSON 실패 | 스키마 위반 (정리 전 → 후) | 평균 시간 |",
            "|---|---|---|---|---|---|---|---|---|"]
    head += ["| " + " | ".join(map(str, s)) + " |" for s in summary]
    if a.postprocess:
        acts = collections.Counter()
        for (act, _), c in flag_count.items():
            acts[act] += c
        head += ["\n## 후처리 flags", f"fixed {acts['fixed']} / review {acts['review']} / error {acts['error']}",
                 "| 규칙 | fixed | review | error |", "|---|---|---|---|"]
        for rule in sorted({r for _, r in flag_count}):
            head.append(f"| {rule} | {flag_count[('fixed', rule)]} | {flag_count[('review', rule)]} | "
                        f"{flag_count[('error', rule)]} |")
    text = "\n".join(lines + head)
    print(text)
    if a.report:
        Path(a.report).write_text(f"# 채점 (스키마 v{S.SCHEMA_VERSION}, {a.gold_file}, normalize_extraction 적용)\n"
                                  + text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
