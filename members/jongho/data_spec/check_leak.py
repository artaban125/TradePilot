"""누수 점검 (데이터 명세용, 12-07): 평가 데이터가 v4 서비스 모델 학습 목록(ft_v4_full5k)에 없는지 확인한다.

  1. 처음 보는 양식 100건 ↔ 학습 목록 (문서 ID, 정답 내용)
  2. HF 비슷한 문서 (회사·배치, 회사·번호·발행일)
  3. AI Hub 같은 이미지 (md5, 256비트 dHash) ↔ 분할
  4. 합성 PO 양식 (학습 양식 ↔ 평가 전용 양식), 금액 검산 평가 원본
  5. dev 554 ↔ 학습 train / 검증 val 나눠 보기
  --write-dev404 <폴더>: dev 554 에서 v4 검증 목록(val) 150건을 뺀 dev404.jsonl 과 dev150_val.jsonl 을 만든다
                         (프로젝트 폴더 안, 예: data/eval/dev404_20261207)

값은 출력하지 않고 건수만 출력한다. 서버, 저장소 최상위에서:
  /data/dgu/miniconda3/envs/tp-serve/bin/python members/jongho/data_spec/check_leak.py [--write-dev404 data/eval/dev404_20261207]
"""
import argparse
import collections
import glob
import hashlib
import json
import os
import re
from pathlib import Path

from PIL import Image

TRAIN = "data/train/tradepilot_ft_v4_full5k"
DEV = "members/jongho/vlm_test/eval_v4/data/eval_v4_dev.jsonl"
UNSEEN = "members/knlee/vlm_ft/logs/unseen100.jsonl"


def J(f):
    return [json.loads(l) for l in open(f, encoding="utf-8")]


def th(t):
    """정답 내용 해시 (정답 JSON 전체가 같으면 같은 문서로 봄)"""
    d = json.loads(t) if isinstance(t, str) else t
    return hashlib.md5(json.dumps(d, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def hf_key(r):
    d = json.loads(r["target"])
    return (r.get("company"), d.get("doc_type"), d.get("number"), d.get("issue_date"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write-dev404")
    a = ap.parse_args()
    tr, va, dev = J(f"{TRAIN}/train.jsonl"), J(f"{TRAIN}/val.jsonl"), J(DEV)
    ids = {r["doc_id"] for r in tr + va}
    T, V = {th(r["target"]) for r in tr}, {th(r["target"]) for r in va}

    print("== 1. 처음 보는 양식 100건", UNSEEN)
    u = J(UNSEEN)
    print(" 건수", len(u), "| 구성", dict(collections.Counter(f"{r['source']}/{r.get('template')}" for r in u)))
    print(" 문서 ID 겹침", len({r["doc_id"] for r in u} & ids),
          "| 정답 내용 같은 학습·검증 문서", sum(th(r["target"]) in (T | V) for r in u))
    seen_t = {r.get("template") for r in tr + va if r["source"] != "hf"}
    print(" 양식이 학습에 있음", sorted({r.get("template") for r in u} & seen_t))

    print("== 2. HF 비슷한 문서")
    hf_tr = [r for r in tr if r["source"] == "hf"]
    hfv = {r["doc_id"]: r for r in J("data/train/tradepilot_ft_hf_v02/val.jsonl")}
    hd = [hfv[r["doc_id"]] for r in dev if r["source"] == "hf" and r["doc_id"] in hfv]
    co = {r.get("company") for r in hf_tr}
    cl = {(r.get("company"), r.get("layout"), r.get("type")) for r in hf_tr}
    kk = {hf_key(r) for r in hf_tr}
    print(" 학습 HF", len(hf_tr), "회사", len(co), "| dev HF", len(hd))
    print(" dev HF 중 같은 회사", sum(r.get("company") in co for r in hd),
          "| 같은 회사·배치·종류", sum((r.get("company"), r.get("layout"), r.get("type")) in cl for r in hd),
          "| 같은 회사·번호·발행일", sum(hf_key(r) in kk for r in hd))

    print("== 3. AI Hub 같은 이미지")
    split = {}
    for s in ("train", "dev", "test", "test_unseen"):
        for l in open(f"data/aihub_commercial_invoice/splits/{s}.txt"):
            split[l.strip()] = s
    md5s, dh = collections.defaultdict(list), collections.defaultdict(list)
    for p in glob.glob("data/aihub_commercial_invoice/images/*/*"):
        s = split.get(Path(p).stem, "분할 없음")
        md5s[hashlib.md5(open(p, "rb").read()).hexdigest()].append(s)
        px = list(Image.open(p).convert("L").resize((17, 16)).getdata())
        dh["".join("1" if px[r * 17 + c] > px[r * 17 + c + 1] else "0" for r in range(16) for c in range(16))].append(s)
    print(" 이미지", sum(map(len, md5s.values())), "| 분할 없음", sum(s == "분할 없음" for v in md5s.values() for s in v))
    for name, g in (("md5 같음", md5s), ("dHash 같음", dh)):
        grp = [v for v in g.values() if len(v) > 1]
        cross = [v for v in grp if "train" in v and set(v) & {"dev", "test", "test_unseen"}]
        print(f" {name}: 묶음 {len(grp)}개({sum(map(len, grp))}장), train↔평가 {len(cross)}개")

    print("== 4. 합성 PO 양식")
    tp = lambda d: re.sub(r"_\d{4}.*", "", d)  # noqa: E731
    trt = sorted({tp(r["doc_id"]) for r in tr if r["source"] == "synth_po"})
    print(" 학습 양식", trt)
    for f in ("data/synth_po_v1/ft/test_unseen.jsonl", "data/synth_po_v1/ft/dev.jsonl"):
        c = collections.Counter(tp(r["doc_id"]) for r in J(f))
        print(" ", f, dict(c), "| 평가 전용 양식" if not set(c) & set(trt) else "| 학습 양식")
    if os.path.isdir("data/eval/amount_v1"):
        base = {re.sub(r"__.*", "", d) for d in os.listdir("data/eval/amount_v1") if "__" in d}
        print(" amount_v1 원본", len(base), "| 학습 문서 ID 겹침", len(base & ids))

    print("== 5. dev 554 ↔ 학습 train / 검증 val")
    c = collections.Counter((r["source"], th(r["target"]) in T, th(r["target"]) in V) for r in dev)
    for (src, it, iv), n in sorted(c.items()):
        print(f" {src}: train 같음={it} val 같음={iv} → {n}")
    valid = {r["doc_id"] for r in va}
    print(" dev 문서 ID 가 val 에 있음", len({r["doc_id"] for r in dev} & valid))
    if a.write_dev404:
        o = Path(a.write_dev404)
        o.mkdir(parents=True, exist_ok=True)
        rows = open(DEV, encoding="utf-8").readlines()
        (o / "dev404.jsonl").write_text("".join(l for l in rows if json.loads(l)["doc_id"] not in valid), encoding="utf-8")
        (o / "dev150_val.jsonl").write_text("".join(l for l in rows if json.loads(l)["doc_id"] in valid), encoding="utf-8")
        print(" 목록 저장:", o)


if __name__ == "__main__":
    main()
