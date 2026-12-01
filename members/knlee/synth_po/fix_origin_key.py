"""이미 만든 합성 PO 정답의 other_fields.origin 을 정해 둔 키 country_of_origin 으로 바꾼다 (12-01).

build_doc.py 수정(문서 단위 Origin 라벨 → country_of_origin)과 같은 결과를 기존 데이터에 반영한다.
키 이름만 바뀌므로 다시 생성하지 않는다. 값과 키 순서는 그대로 둔다.

대상: <폴더> 아래 *.gold.json, gold.json, 그리고 줄마다 "target"(정답 JSON 문자열)이 있는 *.jsonl
  python members/knlee/synth_po/fix_origin_key.py data/synth_po_v1 [다른 폴더 ...] [--dry-run]
"""
import json
import sys
from pathlib import Path

OLD, NEW = "origin", "country_of_origin"


def fix(gold):
    """바꿨으면 True. 같은 문서에 두 키가 함께 있으면 멈춘다."""
    of = gold.get("other_fields")
    if not isinstance(of, dict) or OLD not in of:
        return False
    if NEW in of:
        raise SystemExit(f"두 키가 함께 있음: {of}")
    gold["other_fields"] = {(NEW if k == OLD else k): v for k, v in of.items()}
    return True


def main():
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    dry = "--dry-run" in sys.argv
    for root in map(Path, args):
        n_json = n_line = n_files = 0
        for f in sorted(root.rglob("*.json")):
            if not (f.name.endswith(".gold.json") or f.name == "gold.json"):
                continue
            g = json.loads(f.read_text(encoding="utf-8"))
            if fix(g):
                n_json += 1
                if not dry:
                    f.write_text(json.dumps(g, ensure_ascii=False, indent=2), encoding="utf-8")
        for f in sorted(root.rglob("*.jsonl")):
            lines, changed = [], 0
            for l in f.read_text(encoding="utf-8").splitlines():
                r = json.loads(l)
                if isinstance(r.get("target"), str):
                    g = json.loads(r["target"])
                    if fix(g):
                        r["target"] = json.dumps(g, ensure_ascii=False)
                        changed += 1
                lines.append(json.dumps(r, ensure_ascii=False))
            if changed:
                n_line += changed
                n_files += 1
                if not dry:
                    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"{root}: gold 파일 {n_json}개, jsonl {n_files}개 파일 {n_line}줄 {'(시험, 쓰지 않음)' if dry else '수정'}")


if __name__ == "__main__":
    main()
