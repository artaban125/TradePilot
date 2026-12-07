"""데이터 명세(데이터명세_v1.md)에 적은 건수가 실제 목록 파일과 맞는지 확인한다. 하나라도 다르면 종료 코드 1.

  서버, 저장소 최상위:  /data/dgu/miniconda3/envs/tp-serve/bin/python members/jongho/data_spec/count_check.py
  (용어집 건수는 저장소 파일이라 내 PC 에서도 확인된다. 서버 data/ 가 없으면 그 항목은 '없음'으로 건너뛴다)
"""
import collections
import json
import os
import sys

C = collections.Counter
bad = 0


def J(f):
    return [json.loads(l) for l in open(f, encoding="utf-8")]


def lines(f):
    return sum(1 for l in open(f, encoding="utf-8") if l.strip())


def check(name, got, want):
    global bad
    ok = got == want
    bad += not ok
    print(f"{'OK ' if ok else 'NG '} {name}: {got}" + ("" if ok else f"  (명세 {want})"))


def need(path):
    if os.path.exists(path):
        return True
    print(f"없음 {path} (건너뜀)")
    return False


A = "data/aihub_commercial_invoice"
if need(A):
    check("AI Hub 이미지", sum(len(os.listdir(f"{A}/images/{d}")) for d in os.listdir(f"{A}/images")), 2604)
    m = json.load(open(f"{A}/splits/manifest.json", encoding="utf-8"))
    check("AI Hub 분할 seed", m["rule"]["seed"], 42)
    check("AI Hub 양식별", {t: v["n"] for t, v in m["templates"].items()},
          {"T1": 549, "T2": 543, "T3": 491, "T4": 483, "T5": 470, "misc": 68})
    check("AI Hub 분할 파일", {s: lines(f"{A}/splits/{s}.txt") for s in ("train", "dev", "test", "test_unseen")},
          {"train": 1232, "dev": 411, "test": 410, "test_unseen": 551})
    check("AI Hub ft 목록", {s: lines(f"{A}/ft/{s}.jsonl") for s in ("train", "val", "dev", "test", "test_unseen")},
          {"train": 1231, "val": 411, "dev": 411, "test": 408, "test_unseen": 482})

H0, H = "data/train/tradepilot_ft_v2", "data/train/tradepilot_ft_hf_v02"
if need(H0):
    s = json.load(open(f"{H0}/summary.json", encoding="utf-8"))
    check("HF 선택 seed·조건", (s["seed"], s["criteria"]), (7, "en, 1-page, train, 800 per issuer"))
    check("HF 선택 목록 (ft_v2)", {x: lines(f"{H0}/{x}.jsonl") for x in ("train", "val")}, {"train": 26515, "val": 150})
if need(H):
    tr = J(f"{H}/train.jsonl")
    check("HF v0.2 train", (len(tr), dict(C(r["type"] for r in tr)), dict(C(r["mode"] for r in tr))),
          (26515, {"invoice": 13623, "purchase_order": 12892}, {"pdf_text": 11377, "pdf": 5662, "scan": 9476}))
    check("HF v0.2 val", lines(f"{H}/val.jsonl"), 50)

P = "data/synth_po_v1"
if need(P):
    man = J(f"{P}/manifest.jsonl")
    check("합성 발주서 manifest", (len(man), dict(C(r["split"] for r in man)), dict(C(r["render"] for r in man))),
          (1200, {"train": 807, "dev": 93, "eval": 300}, {"clean": 360, "photo": 292, "scan": 548}))
    check("합성 발주서 양식별", dict(sorted(C(r["template"] for r in man).items())),
          {t: 150 for t in ("P01_kr_classic", "P02_us_erp", "P03_grid_form", "P04_vn_letter", "P05_de_bilingual",
                             "P06_in_import", "P07_jp_simple", "P08_ae_lpo")})
    check("합성 발주서 ft 목록", {x: lines(f"{P}/ft/{x}.jsonl") for x in ("train", "val", "dev", "test_unseen")},
          {"train": 807, "val": 93, "dev": 93, "test_unseen": 300})

V = "data/train/tradepilot_ft_v4_full5k"
if need(V):
    tr, va = J(f"{V}/train.jsonl"), J(f"{V}/val.jsonl")
    s = json.load(open(f"{V}/summary.json", encoding="utf-8"))
    check("v4 학습 seed·검사", (s["seed"], s["checks"]),
          (42, {"eval_docs_banned": 2474, "overlap": 0, "schema_errors": 0, "missing_files": 0}))
    check("v4 train 출처", (len(tr), dict(sorted(C(r["source"] for r in tr).items()))),
          (5000, {"aihub": 1231, "hf": 2962, "synth_po": 807}))
    check("v4 train 입력", dict(sorted(C(r["mode"] for r in tr).items())), {"pdf": 1066, "pdf_text": 1154, "scan": 2780})
    check("v4 val 출처", (len(va), dict(sorted(C(r["source"] for r in va).items()))),
          (150, {"aihub": 50, "hf": 50, "synth_po": 50}))

D = "members/jongho/vlm_test/eval_v4/data/eval_v4_dev.jsonl"
if need(D):
    d = J(D)
    check("평가 dev", (len(d), dict(sorted(C(r["source"] for r in d).items())), dict(sorted(C(r["doc_type"] for r in d).items()))),
          (554, {"aihub": 411, "hf": 50, "synth_po": 93}, {"invoice": 430, "purchase_order": 124}))
U = "members/knlee/vlm_ft/logs/unseen100.jsonl"
if need(U):
    u = J(U)
    check("평가 처음 보는 양식", (len(u), dict(sorted(C(r["template"] for r in u).items()))),
          (100, {"P03_grid_form": 25, "P07_jp_simple": 25, "T4": 50}))
if need("data/eval/amount_v1/cases.json"):
    check("평가 금액 검산", len(json.load(open("data/eval/amount_v1/cases.json", encoding="utf-8"))), 102)
for e, n in (("tradepilot_eval_v2", 300), ("tradepilot_eval_v3", 830)):
    if need(f"data/eval/{e}/manifest.jsonl"):
        check(f"HF 평가 {e}", lines(f"data/eval/{e}/manifest.jsonl"), n)

G = "members/hbj/rag_data/glossary"
if need(G):
    import yaml
    core = yaml.safe_load(open(f"{G}/glossary_core.yaml", encoding="utf-8"))
    core_n = len(core.get("terms", core) if isinstance(core, dict) else core)
    check("용어집", {"core": core_n, "all": lines(f"{G}/glossary_all.jsonl"), "hs": lines(f"{G}/hs_codes.jsonl"),
                    "trade_qa": lines(f"{G}/trade_qa.jsonl")}, {"core": 233, "all": 8937, "hs": 12469, "trade_qa": 291})

print("\n결과:", "모두 맞음" if not bad else f"{bad}개 다름")
sys.exit(1 if bad else 0)
