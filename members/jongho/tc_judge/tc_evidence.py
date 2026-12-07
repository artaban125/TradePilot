"""TC 판정 근거 모으기 (GPU 쓰지 않음, 읽기만): 저장된 실제 서비스 결과(backend/_runs, model 모드)와 저장된 VLM 예측으로
TC-01·02·03·04·05·05b·05c·06·07 을 점검한다. 값은 시연 문서(지어낸 값)만 출력한다.

  서버, 저장소 최상위:  CUDA_VISIBLE_DEVICES= /data/dgu/miniconda3/envs/tp-serve/bin/python members/jongho/tc_judge/tc_evidence.py
"""
import collections
import glob
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend/src"), str(ROOT / "tools"), str(ROOT / "members/jongho/f1_eval")]
import retrieval  # noqa: E402
import validate_json as VJ  # noqa: E402
import field_f1 as F  # noqa: E402

DEMO = {"INV-24-0917_AtlasCycles": "inv", "INV-24-0917_rev": "err", "INV-24-0917_net15": "cond", "PO-GBR-24-0457": "po"}
GOLD = {k: json.load(open(ROOT / f"backend/mock/demo_{k}.json", encoding="utf-8"))["extraction"] for k in ("inv", "po")}
VAL = VJ.load_validators()
R = retrieval.Retriever()
leaves = retrieval.leaves


def demo_of(name):
    return next((v for k, v in DEMO.items() if name.startswith(k)), None)


def digits(s):
    return re.findall(r"\d+", str(s or ""))


runs = []
for f in sorted(glob.glob(str(ROOT / "backend/_runs/*/*/result.json"))):
    r = json.load(open(f, encoding="utf-8"))
    if r["meta"].get("mode") == "model":
        runs.append((f.split("/")[-3], r))
print(f"실제 서비스 결과 {len(runs)}건 (model 모드)")

# ── TC-01·02: 정상 송장 이미지 / 정상 발주서 PDF ─────────────────────────
for tc, key, kinds in (("TC-01 정상 송장 스캔·사진", "inv", ("image",)), ("TC-02 정상 발주서 전자 PDF", "po", ("pdf_text",)),
                       ("(참고) 정상 송장 PDF", "inv", ("pdf_text",)), ("(참고) 정상 발주서 스캔·사진", "po", ("image",))):
    sel = [(d, r) for d, r in runs if demo_of(r["meta"]["file_name"]) == key and r["meta"]["input_kind"] in kinds]
    c, schema_err, issues, tgt = collections.Counter(), 0, collections.Counter(), collections.Counter()
    for d, r in sel:
        ex = r["extraction"]
        schema_err += bool(VJ.check(ex, VAL))
        for i in r["issues"]:
            issues[i["rule"]] += 1
        for grp, k, res in F.judge(F.PP.canon_doc(GOLD[key]), F.PP.canon_doc(ex), ex.get("doc_type"), "demo"):
            if F.SL.target_group(grp, k):
                tgt[res] += 1
                if res not in ("ok", "null_ok"):
                    c[f"{k}:{res}"] += 1
    p, rc, f1, *_ = F.prf(tgt)
    print(f"{tc}: {len(sel)}건, 날짜 {sorted(collections.Counter(d for d, _ in sel).items())}, 스키마 위반 {schema_err}, "
          f"경고 {dict(issues)}, 목표 범위 정답 대조 P {100*p:.1f}% R {100*rc:.1f}% F1 {100*f1:.1f}%, 틀린 칸 {dict(c)}")

# ── TC-03: 총액을 틀리게 만든 송장 ─────────────────────────────────────
sel = [r for _, r in runs if demo_of(r["meta"]["file_name"]) == "err"]
hit = [r for r in sel if any(i["rule"] in ("R-10", "V-01") and i.get("severity") in ("error", "review") for i in r["issues"])]
sev = collections.Counter(i.get("severity") for r in sel for i in r["issues"] if i["rule"] == "R-10")
print(f"TC-03 총액 오류 송장: {len(sel)}건 중 금액 경고(R-10/V-01) {len(hit)}건, R-10 심각도 {dict(sev)}")
clean = [r for _, r in runs if demo_of(r["meta"]["file_name"]) == "inv"]
print(f"  (참고) 정상 송장 {len(clean)}건 중 금액 경고 {sum(any(i['rule'] in ('R-09','R-10','R-11','V-01','V-03') for i in r['issues']) for r in clean)}건")

# ── TC-05·05b: 번역 (용어집 고정, 숫자 보존, 미등록) ────────────────────
src = collections.Counter(f["source"] for _, r in runs for f in r["fields"])
print(f"TC-05 칸 출처: {dict(src)}")
num_bad, num_review, num_n = 0, 0, 0
for _, r in runs:
    for f in r["fields"]:
        if f["source"] in ("llm", "translation", "llm_translation", "mt") or (f["source"] not in ("raw", "code_table", "format", "glossary", "number") and f.get("ko") != f.get("raw")):
            if digits(f["raw"]):
                num_n += 1
                if digits(f["raw"]) != digits(f["ko"]):
                    num_bad += 1
                    num_review += bool(f.get("review_reason"))
print(f"TC-05 숫자 보존: 숫자가 있는 번역 칸 {num_n}개 중 숫자가 바뀐 칸 {num_bad}개 (그중 확인 필요 표시 {num_review})")
want = {"Net 15": "15일 이내 지급 (Net 15)", "Net 30": "30일 이내 지급 (Net 30)", "T/T": "전신환 송금(T/T)"}
seen = collections.defaultdict(collections.Counter)
for _, r in runs:
    for t in r["terms"]:
        if t["matched"] in want:
            seen[t["matched"]][t["ko"]] += 1
print("TC-05 설계서 예시 용어:", {k: dict(v) for k, v in seen.items()})
um = collections.Counter(len(r.get("unmatched") or []) for _, r in runs)
ex = next((r["unmatched"] for _, r in runs if r.get("unmatched")), None)
print(f"TC-05b 미등록(unmatched) 개수별 결과 수: {dict(um)} · 예: {json.dumps(ex, ensure_ascii=False)[:300] if ex else '없음'}")

# ── TC-05c: 같은 용어가 여러 문서에서 같은 한국어인가 (용어 검색 모듈, 정답 JSON 654건) ──
docs = [json.loads(json.loads(l)["target"]) for f in ("members/jongho/vlm_test/eval_v4/data/eval_v4_dev.jsonl",
                                                       "members/knlee/vlm_ft/logs/unseen100.jsonl")
        for l in open(ROOT / f, encoding="utf-8")]
ko, ndoc = collections.defaultdict(collections.Counter), collections.Counter()
for d in docs:
    ids = set()
    for path, v in leaves(d):
        if isinstance(v, str) and v.strip():
            for t in R.find_terms(v, path, d.get("doc_type")):
                ko[t["id"]][t["ko"]] += 1
                ids.add(t["id"])
    ndoc.update(ids)
many = [i for i, n in ndoc.items() if n >= 10]
incons = {i: dict(ko[i]) for i in many if len(ko[i]) > 1}
print(f"TC-05c 정답 JSON {len(docs)}건: 찾은 용어 {len(ndoc)}종, 10건 이상 문서에 나온 용어 {len(many)}종, 그중 한국어가 둘 이상인 용어 {len(incons)}종")
for i, v in list(incons.items())[:8]:
    print("   ", i, v)
for i in sorted(many, key=lambda x: -ndoc[x])[:5]:
    print(f"    예: {i} 문서 {ndoc[i]}건 → {dict(ko[i])}")

# ── TC-06: 정상 송장 해설·체크리스트 ───────────────────────────────────
g = GOLD["inv"]
need = {"발행처": "Atlas Cycles", "총액": "15,691.93", "결제 방법(계좌·송금)": "송금", "기한": "2024년 10월 21일"}
for d, r in [(d, r) for d, r in runs if demo_of(r["meta"]["file_name"]) == "inv"][-3:]:
    t = r["explanation"]["text"]
    print(f"TC-06 {d} {r['meta']['file_name']}: 해설 포함 {[k for k, v in need.items() if v in t]} / 빠짐 {[k for k, v in need.items() if v not in t]}, "
          f"체크리스트 {len(r['checklist'])}개 부서 {dict(collections.Counter(c['dept'] for c in r['checklist']))}, 출처 {r['meta'].get('explain_source')}")
allinv = [r for _, r in runs if demo_of(r["meta"]["file_name"]) == "inv"]
print(f"  정상 송장 {len(allinv)}건 모두 해설에 네 가지 포함: {sum(all(v in r['explanation']['text'] for v in need.values()) for r in allinv)}건, "
      f"체크리스트 부서 2개 이상: {sum(len({c['dept'] for c in r['checklist']}) >= 2 for r in allinv)}건")

# ── TC-07: 결제 조건 모순 ─────────────────────────────────────────────
sel = [(d, r) for d, r in runs if demo_of(r["meta"]["file_name"]) == "cond"]
ok13 = [r for _, r in sel if any(i["rule"] == "R-13" for i in r["issues"])]
last_q = [r for r in ok13 if "확인" in r["explanation"]["text"].strip().split("\n")[-1]]
todo = [r for r in ok13 if any(c.get("needs_check") or "확인" in c["text"] for c in r["checklist"])]
print(f"TC-07 조건 모순 송장: {len(sel)}건 중 R-13 확인 필요 {len(ok13)}건, 해설 마지막 문단에 확인 요청 {len(last_q)}건, 확인 할 일 {len(todo)}건")
d, r = sel[-1]
print(f"  예 {d} {r['meta']['file_name']} R-13: {next(i for i in r['issues'] if i['rule']=='R-13').get('message', '')[:160]}")
print("  해설 마지막 문단:", r["explanation"]["text"].strip().split("\n")[-1][:200])
