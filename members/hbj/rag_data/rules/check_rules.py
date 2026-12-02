"""knowledge/rules.yaml(대응 규칙) 검사.

- id 중복, 필수 칸(when·title·explain·todo·level·dept)
- when 조건 종류와 값: 칸 경로는 스키마 v0.2 번역표(schema_field_labels.yaml)에 있는지,
  flag는 김종호 후처리기(postprocess.py)에 있는 규칙 ID인지, glossary는 glossary_core.yaml에 있는 id인지,
  equals 값은 스키마 enum 값인지
- level·dept·doc_types 허용 값, explain·todo·level·dept가 문서 종류별 dict면 doc_types와 맞는지
  (관점: 송장 = 우리가 구매자, 발주서 = 우리가 판매자. 관점에 따라 다른 값은 {invoice: …, purchase_order: …})
- 묶음별 개수와 부서·등급 분포 출력

사용: python members/hbj/rag_data/rules/check_rules.py [rules.yaml]
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
RULES = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "knowledge" / "rules.yaml"
LABELS = HERE.parent / "glossary" / "schema_field_labels.yaml"
CORE = HERE.parent / "glossary" / "glossary_core.yaml"
POST = ROOT / "members" / "jongho" / "vlm_test" / "scripts" / "postprocess.py"

LEVELS = {"확인 필요", "주의", "참고"}
DEPTS = {"경리", "구매", "생산", "물류"}
DOC_TYPES = {"invoice", "purchase_order"}
WHEN_KEYS = {"flag", "path", "missing", "equals", "present", "glossary", "dday"}


def per_doc(v, dt):
    """문서 종류별 dict면 그 문서의 값, 아니면 그대로."""
    return v.get(dt) if isinstance(v, dict) else v


def main() -> int:
    rules = yaml.safe_load(RULES.read_text(encoding="utf-8"))["rules"]
    lab = yaml.safe_load(LABELS.read_text(encoding="utf-8"))
    paths = {x["path"] for x in lab["fields"]} | {f"other_fields.{x['key']}" for x in lab["other_fields_keys"]}
    enums = {x["path"]: set(x["values"]) for x in lab["fields"] if x.get("values")}
    core_ids = {t["id"] for t in yaml.safe_load(CORE.read_text(encoding="utf-8"))["terms"]}
    flags = set(re.findall(r'flags\.add\("(R-\d\d)"', POST.read_text(encoding="utf-8"))) if POST.exists() else set()

    def path_ok(p: str) -> bool:
        return re.sub(r"^parties\.(issuer|bill_to|ship_to|vendor|deliver_to)\.", "parties.*.", p) in paths

    errs, seen = [], set()
    for r in rules:
        rid = r.get("id", "?")
        e = lambda m: errs.append(f"{rid}: {m}")  # noqa: E731
        if rid in seen:
            e("id 중복")
        seen.add(rid)
        for k in ("when", "title", "explain", "todo", "level", "dept"):
            if k not in r:
                e(f"{k} 없음")
        w = r.get("when") or {}
        if set(w) - WHEN_KEYS:
            e(f"모르는 조건 {sorted(set(w) - WHEN_KEYS)}")
        if "flag" in w and flags and w["flag"] not in flags:
            e(f"후처리기에 없는 규칙 ID {w['flag']}")
        if "path" in w and not path_ok(w["path"]):
            e(f"flag path 칸 없음 {w['path']}")
        for p in w.get("missing") or []:
            if not path_ok(p):
                e(f"missing 칸 없음 {p}")
        if "present" in w and not path_ok(w["present"]):
            e(f"present 칸 없음 {w['present']}")
        for p, v in (w.get("equals") or {}).items():
            if p not in enums or v not in enums[p]:
                e(f"equals 값이 스키마 enum에 없음 {p}={v}")
        if "dday" in w and not path_ok(w["dday"].get("field", "")):
            e(f"dday 칸 없음 {w['dday']}")
        for g in (w.get("glossary") or []) + (r.get("glossary") or []):
            if g not in core_ids:
                e(f"용어집에 없는 id {g}")
        dts = set(r.get("doc_types") or DOC_TYPES)
        if dts - DOC_TYPES:
            e(f"문서 종류 {sorted(dts - DOC_TYPES)}")
        for k in ("explain", "todo", "level", "dept"):
            if isinstance(r.get(k), dict) and set(r[k]) != dts:
                e(f"{k} 문서 종류별 키 {sorted(r[k])} ≠ doc_types {sorted(dts)}")
        for dt in dts:
            lv, dp = per_doc(r.get("level"), dt), per_doc(r.get("dept"), dt)
            if lv not in LEVELS:
                e(f"등급 {dt}: {lv}")
            if not isinstance(dp, list) or set(dp) - DEPTS:
                e(f"부서 {dt}: {dp}")
            if not per_doc(r.get("todo"), dt) or not per_doc(r.get("explain"), dt):
                e(f"{dt} 설명·할 일 없음")

    group = collections.Counter(r["id"].split("-")[0] for r in rules)
    level, dept, per_dt = collections.Counter(), collections.Counter(), collections.Counter()
    for r in rules:
        for dt in r.get("doc_types") or DOC_TYPES:
            per_dt[dt] += 1
            level[f"{dt}:{per_doc(r.get('level'), dt)}"] += 1
            for d in per_doc(r.get("dept"), dt) or ["(공통)"]:
                dept[f"{dt}:{d}"] += 1
    used_flags = sorted({(r.get("when") or {}).get("flag") for r in rules} - {None})
    print(f"규칙 {len(rules)}개 {dict(group)}")
    print(f"문서 종류별 걸리는 규칙 {dict(per_dt)}")
    print(f"등급 {dict(sorted(level.items()))}")
    print(f"부서 {dict(sorted(dept.items()))}")
    print(f"검사 규칙 ID 연결 {used_flags} / 후처리기 검사·환각 규칙 중 연결 안 된 것 "
          f"{sorted(flags - set(used_flags) - {f'R-{i:02d}' for i in range(1, 9)} - {'R-15', 'R-16', 'R-17', 'R-21', 'R-22'})}")
    print(f"오류 {len(errs)}개")
    for x in errs:
        print("  -", x)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
