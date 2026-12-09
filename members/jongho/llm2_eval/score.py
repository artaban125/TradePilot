"""해설·체크리스트 적절성 점수 다시 계산 (채점 페이지 결과 탭과 같은 식).

    python members/jongho/llm2_eval/score.py

- 입력: 같은 폴더의 ratings_*.json(채점표), keep_20261208.json(12-08에 줄인 목록)
- 점수 식은 members/knlee/llm2_eval/README.md 2장
  해설 = H1~H6 예 / (예+아니오), 해당 없음(x) 제외
  체크리스트 = (할 일 적절 + C0 예) / (할 일 적절+부적절 + C0 판정 수), 애매(m) 제외
  종합 = 모든 판정의 예·적절 비율 (기준 85%)
  엄격 = 애매를 부적절로 셈
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEEP = json.loads((HERE / "keep_20261208.json").read_text(encoding="utf-8"))
keep, action = KEEP["keep"], KEEP["action"]


def tally(docs):
    c = dict.fromkeys("hy hn hx ty tn tm cy cn ay an ky kn".split(), 0)
    for d, r in docs.items():
        for v in (r.get("h") or {}).values():
            if v in ("y", "n", "x"):
                c["h" + v] += 1
        for i, v in (r.get("t") or {}).items():
            if int(i) not in keep[d] or v not in ("y", "n", "m"):
                continue  # 12-08에 줄여서 빠진 항목은 점수에 넣지 않음
            c["t" + v] += 1
            if v != "m":
                c[("a" if int(i) in action.get(d, []) else "k") + v] += 1
        if r.get("miss") in ("y", "n"):
            c["c" + r["miss"]] += 1
    return c


def pct(a, b):
    return f"{100 * a / b:.1f}%" if b else "-"


def scores(c, strict=False):
    tn = c["tn"] + (c["tm"] if strict else 0)
    return {
        "해설": pct(c["hy"], c["hy"] + c["hn"]),
        "체크리스트": pct(c["ty"] + c["cy"], c["ty"] + tn + c["cy"] + c["cn"]),
        "종합": pct(c["hy"] + c["ty"] + c["cy"], c["hy"] + c["hn"] + c["ty"] + tn + c["cy"] + c["cn"]),
        "할 일만": pct(c["ay"], c["ay"] + c["an"]),
        "확인할 것만": pct(c["ky"], c["ky"] + c["kn"]),
    }


def main():
    raters = {}
    for f in sorted(HERE.glob("ratings_*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        raters[r["rater"]] = r["docs"]
    for name, docs in raters.items():
        c = tally(docs)
        print(f"[{name}] 문서 {len(docs)}건  {c}")
        print("  기본:", scores(c))
        print("  엄격:", scores(c, strict=True))

    # 두 사람이 같은 문서·같은 항목을 예/아니오로 판정한 곳의 일치율
    if len(raters) >= 2:
        a, b = list(raters.values())[:2]
        same = both = 0
        for d in set(a) & set(b):
            ra, rb = a[d], b[d]
            pairs = [(ra.get("h", {}).get(k), rb.get("h", {}).get(k)) for k in ("H1", "H2", "H3", "H4", "H5", "H6")]
            pairs += [(ra.get("t", {}).get(i), rb.get("t", {}).get(i)) for i in set(ra.get("t", {})) | set(rb.get("t", {}))]
            pairs.append((ra.get("miss"), rb.get("miss")))
            for x, y in pairs:
                if x in ("y", "n") and y in ("y", "n"):
                    both += 1
                    same += x == y
        print(f"일치율: {same}/{both} ({pct(same, both)})")


if __name__ == "__main__":
    main()
