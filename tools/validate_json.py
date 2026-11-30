"""추출 JSON이 TradePilot 스키마(v0.2)에 맞는지 검사합니다.

사용법:
    pip install jsonschema
    python tools/validate_json.py schemas/examples/invoice.example.json
    python tools/validate_json.py results/*.json          # 여러 파일
문서 종류(doc_type)를 보고 invoice / purchase_order 스키마를 골라 검사합니다.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

SCHEMA_DIR = Path(__file__).resolve().parents[1] / "schemas"


def load_validators() -> dict[str, Draft202012Validator]:
    resources = []
    for name in ("common", "invoice", "purchase_order"):
        s = json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
        resources.append((s["$id"], Resource.from_contents(s)))
    reg = Registry().with_resources(resources)
    out = {}
    for name in ("invoice", "purchase_order"):
        s = json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
        out[name] = Draft202012Validator(s, registry=reg)
    return out


def allowed_keys(doc_type: str) -> set[str]:
    keys = set()
    for name in ("common", doc_type):
        keys |= set(json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text(encoding="utf-8")).get("properties", {}))
    return keys


def check(doc: dict, validators: dict) -> list[str]:
    v = validators.get(doc.get("doc_type"))
    if v is None:
        return [f"doc_type 값이 올바르지 않음: {doc.get('doc_type')!r}"]
    errs = []
    for e in v.iter_errors(doc):
        # 'Unevaluated properties' 오류는 다른 오류가 있으면 정상 칸까지 잘못 나열하므로, 아래에서 직접 계산한다
        if e.validator == "unevaluatedProperties":
            continue
        errs.append(f"{'/'.join(map(str, e.absolute_path)) or '(최상위)'}: {e.message}")
    unknown = sorted(set(doc) - allowed_keys(doc["doc_type"]))
    if unknown:
        errs.append(f"(최상위): 스키마에 없는 칸 {unknown} → other_fields / other_text 에 넣으세요")
    return errs


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    validators = load_validators()
    bad = 0
    for p in sys.argv[1:]:
        errs = check(json.loads(Path(p).read_text(encoding="utf-8")), validators)
        print(f"{'OK  ' if not errs else 'FAIL'} {p}")
        for e in errs[:20]:
            print(f"     - {e}")
        bad += bool(errs)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
