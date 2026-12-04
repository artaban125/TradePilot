"""날짜 배치별 최종 선적일·납기일 결과 (합성 발주서 v2 시험 세트, VLM 원래 출력 기준).

run_list_4bit.py 결과 폴더(<pred-dir>/synth_po/<doc_id>.json)를 정답과 비교해, 날짜 배치(date_plan)마다
최종 선적일을 맞힘·빠뜨림·틀림, 선적일을 납기일 칸에 넣음, 납기일 맞음·환각을 센다.
  python members/knlee/vlm_ft/date_breakdown.py --pred-dir data/eval/v5_dates_test/pred_v4B
기준점(12-04, v4 서비스 모델): 머리말에 선적일만 69건 중 맞음 24, 납기일 칸으로 43 / 전체 선적일 88/148
작성: 이규남 2026-12-04
"""
import argparse
import collections as C
import glob
import json

PLANS = ("hdr_lsd", "hdr_both", "hdr_del", "terms_lsd", "none")
NAMES = {"hdr_lsd": "머리말에 선적일만", "hdr_both": "머리말에 둘 다", "hdr_del": "머리말에 납기일만",
         "terms_lsd": "무역 조건 칸에 선적일", "none": "날짜 없음"}


def load_pred(path):
    o = json.load(open(path, encoding="utf-8"))
    p = o.get("pred") if isinstance(o, dict) and "pred" in o else o
    if isinstance(p, str):
        try:
            p = json.loads(p)
        except Exception:
            p = {}
    return p if isinstance(p, dict) else {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pred-dir", required=True)
    ap.add_argument("--list", default="data/synth_po_v2_dates/ft/test_unseen.jsonl")
    ap.add_argument("--manifest", default="data/synth_po_v2_dates/manifest.jsonl")
    a = ap.parse_args()
    plan = {json.loads(line)["doc_id"]: json.loads(line)["date_plan"] for line in open(a.manifest, encoding="utf-8")}
    res = C.defaultdict(C.Counter)
    for line in open(a.list, encoding="utf-8"):
        r = json.loads(line)
        g, did = json.loads(r["target"]), r["doc_id"]
        c = res[plan[did]]
        c["문서"] += 1
        f = glob.glob(f"{a.pred_dir}/synth_po/{did}.json")
        if not f:
            c["예측 없음"] += 1
            continue
        p = load_pred(f[0])
        tr = p.get("trade") if isinstance(p.get("trade"), dict) else {}
        gl, gd = (g.get("trade") or {}).get("latest_shipment_date"), g.get("delivery_date")
        pl, pd = tr.get("latest_shipment_date"), p.get("delivery_date")
        if gl:
            c["선적일 있음"] += 1
            c["선적일 맞음" if pl == gl else "선적일 빠짐" if not pl else "선적일 틀림"] += 1
            if pd == gl and gd != gl:
                c["선적일→납기일 칸"] += 1
        if gd:
            c["납기일 있음"] += 1
            c["납기일 맞음"] += pd == gd
        elif pd:
            c["납기일 환각"] += 1
    tot = C.Counter()
    print("| 배치 | 문서 | 선적일 맞음 | 선적일 빠짐 | 선적일 틀림 | 선적일→납기일 칸 | 납기일 맞음 | 납기일 환각 |")
    print("|---|---|---|---|---|---|---|---|")
    for k in PLANS + ("전체",):
        c = tot if k == "전체" else res[k]
        if k != "전체":
            tot.update(c)
        lsd = f"{c['선적일 맞음']}/{c['선적일 있음']}" if c["선적일 있음"] else "-"
        dd = f"{c['납기일 맞음']}/{c['납기일 있음']}" if c["납기일 있음"] else "-"
        print(f"| {NAMES.get(k, k)} | {c['문서']} | {lsd} | {c['선적일 빠짐']} | {c['선적일 틀림']} | "
              f"{c['선적일→납기일 칸']} | {dd} | {c['납기일 환각']} |")


if __name__ == "__main__":
    main()
