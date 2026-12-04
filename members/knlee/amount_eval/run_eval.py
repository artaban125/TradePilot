"""금액 검산 평가: make_set.py 로 만든 사례를 VLM → 검증(후처리·검산)에 넣어, 틀린 금액을 잡는지 본다.

재는 것
  검산만    정답(인쇄된 대로)을 바로 검증에 넣었을 때 잡는가 → 검산 코드의 능력
  VLM+검산  글자 있는 PDF(pdf_text: 이미지 + PDF 글자) / 스캔 이미지(scan) 를 VLM 으로 읽고 검증 → 실제 서비스
  그대로 읽음  VLM 이 바꾼 칸을 인쇄된 틀린 값 그대로 읽었나, 원래 맞는 값으로 '고쳐' 읽었나
  잘못된 경고  틀린 곳이 없는 원본(clean)에 금액 경고가 났나

사용 (서버, 저장소 최상위, GPU 6.5GB):
  VLM_MODEL=<병합 모델> python members/knlee/amount_eval/run_eval.py --set data/eval/amount_v1 --report members/knlee/amount_eval/report_amount_v1.md
"""
from __future__ import annotations

import argparse
import collections as C
import datetime as dt
import json
import os
import sys
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
os.environ.setdefault("TP_MODE", "model")
sys.path.insert(0, str(ROOT / "backend/src"))
import extraction  # noqa: E402
import validation  # noqa: E402

AMOUNT = {"R-09", "R-10", "R-11", "V-03"}
TODAY = dt.date(2024, 10, 14)


def get(d, path):
    for k in path.split("."):
        d = d[int(k)] if isinstance(d, list) and k.isdigit() and int(k) < len(d) else (d or {}).get(k) if isinstance(d, dict) else None
    return d


def num(v):
    try:
        return Decimal(str(v).replace(",", ""))
    except (InvalidOperation, ValueError):
        return None


def amount_issues(doc, pdf_text):
    v = validation.validate(json.loads(json.dumps(doc)), pdf_text, TODAY)
    return sorted({(i["rule"], i["fields"][0]) for i in v["issues"] if i["rule"] in AMOUNT}), v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True)
    ap.add_argument("--modes", nargs="+", default=["pdf_text", "scan"])
    ap.add_argument("--report", required=True)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    S = ROOT / a.set
    cases = json.loads((S / "cases.json").read_text(encoding="utf-8"))[: a.limit or None]
    res_dir = S / "_results"
    res_dir.mkdir(exist_ok=True)
    t0 = time.time()
    extraction.load_model()
    print(f"[load] {time.time() - t0:.0f}s, 사례 {len(cases)}", flush=True)
    rows = []
    for c in cases:
        d = S / c
        lab = json.loads((d / "label.json").read_text(encoding="utf-8"))
        gold = json.loads((d / "gold.json").read_text(encoding="utf-8"))
        text = (d / "pdf_text.txt").read_text(encoding="utf-8")
        row = {"case": c, **lab, "gold_issues": amount_issues(gold, None)[0]}
        for mode in a.modes:
            f = res_dir / f"{c}__{mode}.json"
            if f.exists():
                rec = json.loads(f.read_text(encoding="utf-8"))
            else:
                t = time.time()
                try:
                    pred, _ = extraction.extract(d / ("pdf.png" if mode == "pdf_text" else "scan.jpg"), text if mode == "pdf_text" else None, c)
                    err = None
                except Exception as e:  # noqa: BLE001  JSON 실패 등
                    pred, err = None, f"{type(e).__name__}: {e}"
                rec = {"pred": pred, "error": err, "seconds": round(time.time() - t, 1)}
                f.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
            if rec["pred"] is None:
                row[mode] = {"error": rec["error"]}
                continue
            iss, v = amount_issues(rec["pred"], text if mode == "pdf_text" else None)
            got = get(v["doc"], lab["path"]) if lab.get("path") else None
            read = None
            if lab.get("path"):
                g = num(got)
                read = "그대로" if g == num(lab["gold_after"]) else "고쳐 읽음" if g == num(lab["gold_before"]) else f"다른 값({got})"
            row[mode] = {"issues": iss, "read": read, "seconds": rec["seconds"]}
        rows.append(row)
        print(c, {m: row.get(m) for m in a.modes}, flush=True)
    (res_dir / "rows.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    report(rows, a.modes, ROOT / a.report)


def report(rows, modes, out: Path):
    L = ["# 금액 검산 평가 (amount_v1)", "",
         f"- 만든 날: {dt.date.today()} · 사례 {len(rows)}건 (원본 {sum(r['kind'] == 'clean' for r in rows)}, 금액을 바꾼 것 {sum(r['kind'] != 'clean' for r in rows)})",
         "- 만든 방법: 글자가 있는 PDF 에서 인쇄된 금액 하나를 틀린 값으로 다시 인쇄 (`make_set.py`). AI Hub 는 쓰지 않음",
         "- 잡음 = 금액 경고(R-09 품목 금액, R-10 소계·총액, R-11 세금, V-03 할인 전 합계)가 하나라도 남. 잘못된 경고 = 원본에 금액 경고가 남", ""]
    hdr = "| 틀린 종류 | 사례 | 검산만 (정답) | " + " | ".join(f"{m}: 잡음 | {m}: 그대로 읽음" for m in modes) + " |"
    L += [hdr, "|" + "---|" * (2 + 1 + 2 * len(modes))]
    kinds = ["line", "qty", "sub", "tax", "total"]
    for k in kinds + ["(합계)"]:
        rs = [r for r in rows if r["kind"] != "clean" and (k == "(합계)" or r["kind"] == k)]
        if not rs:
            continue
        cells = [k, str(len(rs)), f"{sum(bool(r['gold_issues']) for r in rs)}/{len(rs)}"]
        for m in modes:
            ok = [r for r in rs if "issues" in r.get(m, {})]
            cells += [f"{sum(bool(r[m]['issues']) for r in ok)}/{len(ok)}", f"{sum(r[m]['read'] == '그대로' for r in ok)}/{len(ok)}"]
        L.append("| " + " | ".join(cells) + " |")
    cl = [r for r in rows if r["kind"] == "clean"]
    L += ["", "| 원본 (틀린 곳 없음) | 사례 | 검산만: 잘못된 경고 | " + " | ".join(f"{m}: 잘못된 경고" for m in modes) + " |", "|---|---|---|" + "---|" * len(modes)]
    cells = ["clean", str(len(cl)), f"{sum(bool(r['gold_issues']) for r in cl)}/{len(cl)}"]
    for m in modes:
        ok = [r for r in cl if "issues" in r.get(m, {})]
        cells.append(f"{sum(bool(r[m]['issues']) for r in ok)}/{len(ok)}")
    L.append("| " + " | ".join(cells) + " |")
    L += ["", "## 놓친 사례와 잘못된 경고", ""]
    for r in rows:
        for m in modes:
            x = r.get(m, {})
            if "error" in x:
                L.append(f"- `{r['case']}` {m}: 읽기 실패 ({x['error'][:80]})")
            elif r["kind"] != "clean" and not x.get("issues"):
                L.append(f"- 놓침 `{r['case']}` {m}: {r['printed_before']} → {r['printed_after']}, VLM 은 {x.get('read')}")
            elif r["kind"] == "clean" and x.get("issues"):
                L.append(f"- 잘못된 경고 `{r['case']}` {m}: {x['issues']}")
    sec = [x["seconds"] for r in rows for m in modes for x in [r.get(m, {})] if "seconds" in x]
    if sec:
        L += ["", f"VLM 추출 평균 {sum(sec) / len(sec):.1f}초 (사례 {len(sec)}회)"]
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
