"""스키마 v0.1 형식 출력 채점: 정답은 gold_printed_v2.json 을 schema_v01.to_v01 로 바꾼 것 (인쇄된 값만).

score.py 와 같은 규칙: 정답에 값이 있는 칸만 채점, 품목은 sku 로 짝지음, 금액은 숫자 값 비교.
추가로 보는 것: 스키마 위반 문서 수(tools/validate_json.py 와 같은 검사), 새 칸(unit·tax_rate·taxes·bank·
requested_by·other_fields) 정확도, 기존 형식에도 있던 '공통 칸' 정확도(이전 결과와 비교용).

  python score_v01.py --eval-dir data/eval/tradepilot_eval_v2/clean --out-dir <결과> --report report.md
"""
import argparse, collections, json, statistics, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score  # noqa: E402
import schema_v01 as S  # noqa: E402

NEW_PREFIX = ("items.unit", "items.tax_rate", "taxes.", "bank.", "requested_by", "other_fields.")


def is_new(k):
    return k.startswith(NEW_PREFIX)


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
    a = ap.parse_args()
    ed, od = Path(a.eval_dir), Path(a.out_dir)
    lines, summary = [], []
    for mdir in sorted(p for p in od.iterdir() if p.is_dir()):
        for tdir in sorted(p for p in mdir.iterdir() if p.is_dir()):
            dt = tdir.name
            tot = collections.Counter(); ok = collections.Counter(); wrong = collections.Counter(); ex = {}
            n = perfect = parse_fail = schema_bad = 0; secs = []
            for rf in sorted(tdir.glob("*.json")):
                d = ed / dt / rf.stem
                if not (d / a.gold_file).exists():
                    continue
                r = json.loads(rf.read_text(encoding="utf-8"))
                pdf_text = (d / "pdf_text.txt").read_text(encoding="utf-8")
                meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
                gold = S.to_v01(json.loads((d / a.gold_file).read_text(encoding="utf-8")), pdf_text, meta)
                pred = r.get("pred")
                n += 1; secs.append(r.get("seconds", 0))
                if pred is None:
                    parse_fail += 1
                else:
                    errs = S.validate(pred)
                    schema_bad += bool(errs)
                cs = checks_for(gold, pred or {}, dt)
                for k, gv, pv, good in cs:
                    for bucket in ("전체", S.group_of(k), "새 칸" if is_new(k) else "공통 칸"):
                        tot[bucket] += 1; ok[bucket] += good
                    if not good:
                        wrong[k] += 1; ex.setdefault(k, (gv, pv))
                perfect += all(c[3] for c in cs)
            if not n:
                continue
            pct = lambda b: f"{100 * ok[b] / tot[b]:.1f}% ({ok[b]}/{tot[b]})" if tot[b] else "-"
            lines.append(f"\n## {mdir.name} / {dt} — {n}건, 전체 {pct('전체')}, 완전일치 {perfect}/{n}, "
                         f"JSON 실패 {parse_fail}, 스키마 위반 {schema_bad}, 평균 {statistics.mean(secs):.1f}s")
            lines.append("| 그룹 | 정확도 |\n|---|---|")
            for b in ("기본정보", "당사자", "품목", "금액", "조건·문구", "계좌", "기타 칸", "공통 칸", "새 칸"):
                lines.append(f"| {b} | {pct(b)} |")
            lines.append("\n자주 틀린 칸 (상위 8):")
            for k, c in wrong.most_common(8):
                lines.append(f"- {k}: {c}회  예) 정답={ex[k][0]!r} 예측={ex[k][1]!r}")
            summary.append((mdir.name, dt, pct("전체"), pct("공통 칸"), pct("새 칸"), f"{perfect}/{n}", parse_fail,
                            schema_bad, f"{statistics.mean(secs):.1f}s"))
    head = ["\n## 요약", "| 방식 | 종류 | 전체 | 공통 칸 | 새 칸 | 완전일치 | JSON 실패 | 스키마 위반 | 평균 시간 |",
            "|---|---|---|---|---|---|---|---|---|"]
    head += ["| " + " | ".join(map(str, s)) + " |" for s in summary]
    text = "\n".join(lines + head)
    print(text)
    if a.report:
        Path(a.report).write_text(f"# 채점 (스키마 v0.1, {a.gold_file})\n" + text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
