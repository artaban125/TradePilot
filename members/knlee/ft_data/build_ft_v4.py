"""세 데이터(HF · AI Hub 상업송장 · 합성 PO)를 합친 학습 목록 ft_v4.

결정안: C:\\myWork\\Invoice\\Docs\\VLM_학습방식_결정안.md (한 번에 섞어 하나의 모델, 파일은 옮기지 않고 목록만 합침)

입력 (모두 스키마 v0.2 정답, 형식은 train_qlora.py 가 읽는 jsonl)
  hf        data/train/tradepilot_ft_hf_v02/{train,val}.jsonl      (build_hf_v02.py)
  aihub     data/aihub_commercial_invoice/ft/{train,val}.jsonl     (한병준 build_ft_jsonl.py)
  synth_po  data/synth_po_v1/ft/{train,val}.jsonl                  (synth_po/make_ft.py)

출력 --out 폴더
  train.jsonl   --n 건. 비율은 AI Hub·합성 PO 각 --share (있는 만큼까지), 나머지는 HF
                HF 는 송장·발주서 반반, 입력 방식(scan / pdf / pdf_text) 비율 유지
                AI Hub·합성 PO 는 양식(template)별로 고르게
  val.jsonl     데이터마다 --val-per 건씩 (학습 중 검증 손실용). train_qlora 는 앞 --val-n 건만 쓰므로 섞어 둔다
  summary.json  데이터·양식·입력 방식·문서 종류별 건수, 검사 결과

같은 --seed 면 작은 목록(예: 2,000)은 큰 목록(예: 5,000)의 앞부분과 같은 문서로 고른다 (데이터별 순서 고정).

검사 (하나라도 걸리면 중단)
  - 문서 폴더·입력 파일(scan.jpg / pdf.png / pdf_text.txt) 존재
  - 정답 JSON 이 스키마 v0.2 통과
  - train·val 사이, 그리고 평가 목록(AI Hub test·test_unseen, 합성 PO test_unseen, HF data/eval)과 문서 겹침 0

사용법 (서버, 저장소 최상위):
  PY=/data/dgu/miniconda3/envs/vlm-eval/bin/python
  $PY members/knlee/ft_data/build_ft_v4.py --n 2000 --out data/train/tradepilot_ft_v4_pilot2k
  $PY members/knlee/ft_data/build_ft_v4.py --n 5000 --out data/train/tradepilot_ft_v4
"""
import argparse
import collections
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import validate_json  # noqa: E402

SRC = {
    "hf": "data/train/tradepilot_ft_hf_v02",
    "aihub": "data/aihub_commercial_invoice/ft",
    "synth_po": "data/synth_po_v1/ft",
}
HOLDOUT = [  # 학습·검증에 들어가면 안 되는 평가 목록
    "data/aihub_commercial_invoice/ft/test.jsonl",
    "data/aihub_commercial_invoice/ft/test_unseen.jsonl",
    "data/synth_po_v1/ft/test_unseen.jsonl",
]
MODE_FILE = {"scan": "scan.jpg", "pdf": "pdf.png", "pdf_text": "pdf.png"}


def load(p):
    return [json.loads(l) for l in open(ROOT / p, encoding="utf-8")]


def norm_row(r, source):
    r = dict(r)
    r["source"] = source
    r["template"] = r.get("template") or r.get("layout")
    r["doc_type"] = r.get("type")
    return r


def round_robin(groups, rng):
    """그룹별로 섞은 뒤 번갈아 꺼내 하나의 순서로 (앞부분만 잘라도 그룹이 고르게)."""
    keys = sorted(groups)
    for k in keys:
        rng.shuffle(groups[k])
    out, i = [], 0
    while any(groups[k] for k in keys):
        k = keys[i % len(keys)]
        if groups[k]:
            out.append(groups[k].pop())
        i += 1
    return out


def ordered(rows, key, seed):
    g = collections.defaultdict(list)
    for r in rows:
        g[key(r)].append(r)
    return round_robin(g, random.Random(seed))


def eval_ids():
    ids = set()
    for p in HOLDOUT:
        ids |= {r["doc_id"] for r in load(p)}
    for p in (ROOT / "data/eval").rglob("*"):
        if p.is_dir() and re.fullmatch(r"[0-9a-f]{16}", p.name):
            ids.add(p.name)
        elif p.name in ("manifest.jsonl", "manifest.json") and p.is_file():
            ids |= set(re.findall(r'"doc_id"\s*:\s*"([0-9a-f]{16})"', p.read_text(encoding="utf-8")))
    return ids


def check(rows, vals, banned):
    errs = []
    seen = set()
    for r in rows:
        if r["doc_id"] in seen:
            errs.append(f"중복 {r['doc_id']}")
        seen.add(r["doc_id"])
        if r["doc_id"] in banned:
            errs.append(f"평가 목록과 겹침 {r['doc_id']}")
        d = ROOT / r["doc_dir"]
        need = [MODE_FILE[r["mode"]]] + (["pdf_text.txt"] if r["mode"] == "pdf_text" else [])
        for f in need:
            if not (d / f).exists():
                errs.append(f"파일 없음 {d / f}")
        e = validate_json.check(json.loads(r["target"]), vals)
        if e:
            errs.append(f"스키마 {r['doc_id']}: {str(e[0])[:120]}")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=2000, help="학습 건수")
    ap.add_argument("--share", type=float, default=0.275, help="AI Hub·합성 PO 각각의 비율 (있는 만큼까지)")
    ap.add_argument("--val-per", type=int, default=50, help="데이터마다 검증 건수")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()

    tr = {s: [norm_row(r, s) for r in load(f"{p}/train.jsonl")] for s, p in SRC.items()}
    va = {s: [norm_row(r, s) for r in load(f"{p}/val.jsonl")] for s, p in SRC.items()}

    # 데이터별 고정 순서 (seed 고정 → 작은 목록은 큰 목록의 앞부분)
    order = {
        "hf": ordered(tr["hf"], lambda r: (r["doc_type"], r["mode"]), a.seed),
        "aihub": ordered(tr["aihub"], lambda r: r["template"], a.seed + 1),
        "synth_po": ordered(tr["synth_po"], lambda r: r["template"], a.seed + 2),
    }
    k_ai = min(len(order["aihub"]), round(a.n * a.share))
    k_sp = min(len(order["synth_po"]), round(a.n * a.share))
    k_hf = a.n - k_ai - k_sp
    if k_hf > len(order["hf"]):
        raise SystemExit("HF 학습 문서가 모자랍니다")
    train = order["hf"][:k_hf] + order["aihub"][:k_ai] + order["synth_po"][:k_sp]
    random.Random(a.seed + 10).shuffle(train)

    val = []
    for s in SRC:
        key = (lambda r: (r["doc_type"], r["mode"])) if s == "hf" else (lambda r: r["template"])
        val += ordered(va[s], key, a.seed + 20)[: a.val_per]
    val = round_robin({s: [r for r in val if r["source"] == s] for s in SRC}, random.Random(a.seed + 30))

    banned = eval_ids()
    vals = validate_json.load_validators()
    errs = check(train + val, vals, banned)
    if errs:
        print("\n".join(errs[:30]))
        raise SystemExit(f"검사 실패 {len(errs)}건 — 목록을 쓰지 않았습니다")

    out = ROOT / a.out
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("train.jsonl", train), ("val.jsonl", val)):
        with open(out / name, "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    C = lambda rows, f: dict(sorted(collections.Counter(f(r) for r in rows).items(), key=str))
    summary = {
        "n_train": len(train), "n_val": len(val), "seed": a.seed, "share": a.share,
        "train_by_source": C(train, lambda r: r["source"]),
        "train_by_source_mode": C(train, lambda r: f"{r['source']}/{r['mode']}"),
        "train_by_source_type": C(train, lambda r: f"{r['source']}/{r['doc_type']}"),
        "train_by_template": C(train, lambda r: f"{r['source']}/{r['template']}" if r["source"] != "hf" else "hf"),
        "train_by_mode": C(train, lambda r: r["mode"]),
        "val_by_source": C(val, lambda r: r["source"]),
        "val_first100_by_source": C(val[:100], lambda r: r["source"]),
        "checks": {"eval_docs_banned": len(banned), "overlap": 0, "schema_errors": 0, "missing_files": 0},
        "inputs": SRC,
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
