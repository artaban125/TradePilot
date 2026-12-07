"""TC 판정 근거 모으기 (GPU 쓰지 않음, 읽기만): 저장된 실제 서비스 결과(backend/_runs, model 모드)와 저장된 VLM 예측으로
TC-01·02·03·04·05·05b·05c·06·07 을 점검한다. 값은 시연 문서(지어낸 값)만 출력한다.

시연 문서는 두 판이 있다 (12-07 15:29 `270dc05`에서 바뀜). 문서 번호로 판을 가리고, 정답도 판에 맞춰 쓴다.
  2024판 INV-24-0917·PO-GBR-24-0457 → 바뀌기 전 커밋 OLD_GOLD_REV 의 backend/mock/demo_*.json (git 에서 읽음)
  2026판 INV-26-1204·PO-GBR-26-0457 → 지금 backend/mock/demo_*.json

  서버, 저장소 최상위:  CUDA_VISIBLE_DEVICES= /data/dgu/miniconda3/envs/tp-serve/bin/python members/jongho/tc_judge/tc_evidence.py
"""
import collections
import datetime
import glob
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend/src"), str(ROOT / "tools"), str(ROOT / "members/jongho/f1_eval")]
import retrieval  # noqa: E402
import translation as T  # noqa: E402
import validate_json as VJ  # noqa: E402
import field_f1 as F  # noqa: E402

OLD_GOLD_REV = "75d93cc"   # 시연 문서가 2026판으로 바뀌기 직전 커밋 (2024판 정답)
DEMO = {}
for _ver, _inv, _po in (("2024", "INV-24-0917", "PO-GBR-24-0457"), ("2026", "INV-26-1204", "PO-GBR-26-0457")):
    DEMO.update({f"{_inv}_AtlasCycles": ("inv", _ver), f"{_inv}_rev": ("err", _ver), f"{_inv}_net15": ("cond", _ver), _po: ("po", _ver)})


def _gold(key, ver):
    if ver == "2026":
        return json.load(open(ROOT / f"backend/mock/demo_{key}.json", encoding="utf-8"))["extraction"]
    out = subprocess.run(["git", "show", f"{OLD_GOLD_REV}:backend/mock/demo_{key}.json"], cwd=ROOT, capture_output=True, text=True, check=True)
    return json.loads(out.stdout)["extraction"]


GOLD = {(k, v): _gold(k, v) for k in ("inv", "po") for v in ("2024", "2026")}
# TC-06 해설에 들어가야 할 결제 기한 (판마다 다름)
DUE_KO = {"2024": "2024년 10월 21일", "2026": "2027년 1월 3일"}
VAL = VJ.load_validators()
R = retrieval.Retriever()
leaves = retrieval.leaves


def demo_info(name):
    """(문서 종류 inv|err|cond|po, 판 2024|2026) 또는 (None, None)."""
    return next((v for k, v in DEMO.items() if name.startswith(k)), (None, None))


def demo_of(name):
    return demo_info(name)[0]


def number_changed(raw, ko):
    """서비스의 숫자 검사(translation.numbers·word_numbers)와 같은 기준. 원문 숫자가 번역에서 빠졌거나,
    원문에 없던 숫자가 생겼으면 True. 'Net 30' → '30일 이내 지급 (Net 30)'처럼 같은 수가 두 번 나오는 것과
    'seven days' → '7일'처럼 글자로 쓴 수는 바뀐 것이 아니다."""
    a, b = set(T.numbers(str(raw or ""))), set(T.numbers(str(ko or "")))
    return bool(a - b) or bool(b - a - T.word_numbers(str(raw or "")))


# 시연 문서 이름으로 올린 결과 중 정식 입력만 TC 근거로 쓴다. 흐림 실험(한병준 12-07: 스캔 재제작 '__a'~'__d', 선명도 기준
# '_b0'~'_b6')은 일부러 망가뜨린 이미지라 뺀다. 2024판 해상도 변형(__clean150 등, 12-04)은 정상 입력이라 둔다.
OFFICIAL = ("", "_스캔", "_사진", "__clean150", "__real200", "__real300")
# 2026판 정상·Net 15 송장 스캔은 12-07 15:42에 흐림을 줄여 다시 만들었다 (46cf5af). 그 전 결과는 옛 스캔이라 뺀다.
RESCANNED = {("INV-26-1204_AtlasCycles", "_스캔"), ("INV-26-1204_net15", "_스캔")}
RESCAN_AT = "20261207 15:42"


def official(name, mtime):
    pre = next((k for k in DEMO if name.startswith(k)), None)
    if pre is None:
        return True                      # 시연 문서가 아님 (TC-05 등에서 쓴다)
    suffix = name[len(pre):].rsplit(".", 1)[0]
    if suffix not in OFFICIAL:
        return False
    return (pre, suffix) not in RESCANNED or mtime >= RESCAN_AT


runs, skipped = [], collections.Counter()
for f in sorted(glob.glob(str(ROOT / "backend/_runs/*/*/result.json"))):
    r = json.load(open(f, encoding="utf-8"))
    if r["meta"].get("mode") != "model":
        continue
    mtime = datetime.datetime.fromtimestamp(Path(f).stat().st_mtime).strftime("%Y%m%d %H:%M")
    if official(r["meta"]["file_name"], mtime):
        runs.append((f.split("/")[-3], r))
    else:
        skipped[r["meta"]["file_name"]] += 1
print(f"실제 서비스 결과 {len(runs)}건 (model 모드) · 뺀 시연 문서 실험 {sum(skipped.values())}건 {dict(sorted(skipped.items()))}")

# ── TC-01·02: 정상 송장 이미지 / 정상 발주서 PDF ─────────────────────────
for tc, key, kinds in (("TC-01 정상 송장 스캔·사진", "inv", ("image",)), ("TC-02 정상 발주서 전자 PDF", "po", ("pdf_text",)),
                       ("(참고) 정상 송장 PDF", "inv", ("pdf_text",)), ("(참고) 정상 발주서 스캔·사진", "po", ("image",))):
    for ver in ("2024", "2026"):
        sel = [(d, r) for d, r in runs if demo_info(r["meta"]["file_name"]) == (key, ver) and r["meta"]["input_kind"] in kinds]
        if not sel:
            print(f"{tc} [{ver}판]: 결과 없음")
            continue
        c, schema_err, issues, tgt = collections.Counter(), 0, collections.Counter(), collections.Counter()
        for d, r in sel:
            ex = r["extraction"]
            schema_err += bool(VJ.check(ex, VAL))
            for i in r["issues"]:
                issues[i["rule"]] += 1
            for grp, k, res in F.judge(F.PP.canon_doc(GOLD[(key, ver)]), F.PP.canon_doc(ex), ex.get("doc_type"), "demo"):
                if F.SL.target_group(grp, k):
                    tgt[res] += 1
                    if res not in ("ok", "null_ok"):
                        c[f"{k}:{res}"] += 1
        p, rc, f1, *_ = F.prf(tgt)
        print(f"{tc} [{ver}판]: {len(sel)}건, 날짜 {sorted(collections.Counter(d for d, _ in sel).items())}, 스키마 위반 {schema_err}, "
              f"경고 {dict(issues)}, 목표 범위 정답 대조 P {100*p:.1f}% R {100*rc:.1f}% F1 {100*f1:.1f}%, 틀린 칸 {dict(c)}")

# ── TC-03: 총액을 틀리게 만든 송장 ─────────────────────────────────────
for ver in ("2024", "2026"):
    sel = [r for _, r in runs if demo_info(r["meta"]["file_name"]) == ("err", ver)]
    hit = [r for r in sel if any(i["rule"] in ("R-10", "V-01") and i.get("severity") in ("error", "review") for i in r["issues"])]
    sev = collections.Counter(i.get("severity") for r in sel for i in r["issues"] if i["rule"] == "R-10")
    print(f"TC-03 [{ver}판] 총액 오류 송장: {len(sel)}건 중 금액 경고(R-10/V-01) {len(hit)}건, R-10 심각도 {dict(sev)}")
    clean = [(d, r) for d, r in runs if demo_info(r["meta"]["file_name"]) == ("inv", ver)]
    bad = [d for d, r in clean if any(i["rule"] in ("R-09", "R-10", "R-11", "V-01", "V-03") for i in r["issues"])]
    print(f"  (참고) [{ver}판] 정상 송장 {len(clean)}건 중 금액 경고 {len(bad)}건 {sorted(collections.Counter(bad).items())}")

# ── TC-05·05b: 번역 (용어집 고정, 숫자 보존, 미등록) ────────────────────
src = collections.Counter(f["source"] for _, r in runs for f in r["fields"])
print(f"TC-05 칸 출처: {dict(src)}")
num_bad, num_review, num_n, num_ex = 0, 0, 0, []
for _, r in runs:
    for f in r["fields"]:
        if f["source"] in ("llm", "translation", "llm_translation", "mt") or (f["source"] not in ("raw", "code_table", "format", "glossary", "number") and f.get("ko") != f.get("raw")):
            if T.numbers(str(f["raw"] or "")):
                num_n += 1
                if number_changed(f["raw"], f["ko"]):
                    num_bad += 1
                    num_review += bool(f.get("review_reason"))
                    num_ex.append((r["meta"]["file_name"], f["path"], f["source"], str(f["raw"])[:70], str(f["ko"])[:70], f.get("review_reason")))
print(f"TC-05 숫자 보존: 숫자가 있는 번역 칸 {num_n}개 중 숫자가 바뀐 칸 {num_bad}개 (그중 확인 필요 표시 {num_review})")
for e in num_ex:
    print("   ", e)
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
for ver in ("2024", "2026"):
    need = {"발행처": "Atlas Cycles", "총액": "15,691.93", "결제 방법(계좌·송금)": "송금", "기한": DUE_KO[ver]}
    allinv = [(d, r) for d, r in runs if demo_info(r["meta"]["file_name"]) == ("inv", ver)]
    for d, r in allinv[-3:]:
        t = r["explanation"]["text"]
        print(f"TC-06 [{ver}판] {d} {r['meta']['file_name']}: 해설 포함 {[k for k, v in need.items() if v in t]} / 빠짐 {[k for k, v in need.items() if v not in t]}, "
              f"체크리스트 {len(r['checklist'])}개 부서 {dict(collections.Counter(c['dept'] for c in r['checklist']))}, 출처 {r['meta'].get('explain_source')}")
    print(f"  [{ver}판] 정상 송장 {len(allinv)}건 중 해설에 네 가지 모두 포함: {sum(all(v in r['explanation']['text'] for v in need.values()) for _, r in allinv)}건, "
          f"체크리스트 부서 2개 이상: {sum(len({c['dept'] for c in r['checklist']}) >= 2 for _, r in allinv)}건")

# ── TC-07: 결제 조건 모순 ─────────────────────────────────────────────
for ver in ("2024", "2026"):
    sel = [(d, r) for d, r in runs if demo_info(r["meta"]["file_name"]) == ("cond", ver)]
    ok13 = [r for _, r in sel if any(i["rule"] == "R-13" for i in r["issues"])]
    last_q = [r for r in ok13 if "확인" in r["explanation"]["text"].strip().split("\n")[-1]]
    todo = [r for r in ok13 if any(c.get("needs_check") or "확인" in c["text"] for c in r["checklist"])]
    print(f"TC-07 [{ver}판] 조건 모순 송장: {len(sel)}건 중 R-13 확인 필요 {len(ok13)}건, 해설 마지막 문단에 확인 요청 {len(last_q)}건, 확인 할 일 {len(todo)}건")
d, r = [(d, r) for d, r in runs if demo_of(r["meta"]["file_name"]) == "cond"][-1]
print(f"  예 {d} {r['meta']['file_name']} R-13: {next(i for i in r['issues'] if i['rule']=='R-13').get('message', '')[:160]}")
print("  해설 마지막 문단:", r["explanation"]["text"].strip().split("\n")[-1][:200])
