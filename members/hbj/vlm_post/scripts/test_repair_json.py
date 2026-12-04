"""repair_json 시험 (12-07 작업지시 할 일 1).  python test_repair_json.py"""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from repair_json import repair_json  # noqa: E402

OK = {"doc_type": "invoice", "number": "A-1", "items": [{"description": "Bolt {M8}", "qty": 2}, {"description": "Nut", "qty": 3}],
      "totals": {"total": "10.00"}, "notes": "see [annex] }"}
FULL = json.dumps(OK, ensure_ascii=False)
CASES = []


def case(fn):
    CASES.append(fn)
    return fn


@case
def real_p06_in_import_0037():
    raw = (HERE / "repair_json_data" / "P06_in_import_0037_raw.txt").read_text(encoding="utf-8")
    doc, note = repair_json(raw)
    assert note == "닫는 괄호 1개 추가", note
    assert doc["other_fields"]["approved_by"] == "Anita Gupta" and doc["number"] == "SGSH-46283"


@case
def normal_unchanged():
    doc, note = repair_json(FULL)
    assert note is None and doc == OK
    doc, note = repair_json("```json\n" + FULL + "\n```")
    assert note is None and doc == OK


@case
def two_brackets_missing():
    raw = json.dumps({"a": 1, "parties": {"issuer": {"name": "X"}}})[:-2]
    doc, note = repair_json(raw)
    assert doc == {"a": 1, "parties": {"issuer": {"name": "X"}}} and note == "닫는 괄호 2개 추가", note


@case
def brace_inside_string():
    raw = FULL[:-1]                                  # 문자열 안의 } { [ ] 는 세지 않아야 함
    doc, note = repair_json(raw)
    assert doc == OK and note == "닫는 괄호 1개 추가", note


@case
def trailing_comma():
    doc, note = repair_json('{"a": 1, "b": [1, 2,], }')
    assert doc == {"a": 1, "b": [1, 2]} and "끝 쉼표 2개 지움" in note, note
    doc, note = repair_json('{"a": 1, "b": 2,')
    assert doc == {"a": 1, "b": 2} and "맨 끝 쉼표" in note and "닫는 괄호 1개" in note, note


@case
def cut_in_string():
    raw = '{"a": 1, "notes": "Payment within 30 da'
    doc, note = repair_json(raw)
    assert doc == {"a": 1} and "잘린 항목 1개" in note, note          # 반쯤 잘린 값은 버림 (지어내지 않음)


@case
def cut_after_key():
    doc, note = repair_json('{"a": 1, "b": ')
    assert doc == {"a": 1}, doc
    doc, note = repair_json('{"a": 1, "b"')
    assert doc == {"a": 1}, doc


@case
def cut_inside_item():
    raw = '{"a": 1, "items": [{"d": "x", "q": 1}, {"d": "y", "q'
    doc, note = repair_json(raw)
    assert doc == {"a": 1, "items": [{"d": "x", "q": 1}, {"d": "y"}]}, doc
    raw = '{"a": 1, "items": [{"d": "x", "q": 1}, {"d": "y'
    doc, note = repair_json(raw)
    assert doc == {"a": 1, "items": [{"d": "x", "q": 1}]}, doc      # 빈 {} 를 넣지 않음


@case
def cut_nested_object_start():
    doc, note = repair_json('{"a": 1, "totals": {"to')
    assert doc == {"a": 1}, doc                                     # 빈 totals {} 를 지어 넣지 않음


@case
def unrepairable_raises():
    mid = '{"a": 1, "b": [\n  // comment\n  "x"\n], "c": 2, "d": 3, "e": 4}'   # 끝이 아니라 가운데가 깨짐
    for raw in ["", "no json here", '{"a": 1]', '{"a', '{', mid, mid[:-1]]:
        try:
            repair_json(raw)
        except json.JSONDecodeError:
            continue
        raise AssertionError(f"예외가 나야 함: {raw!r}")


if __name__ == "__main__":
    bad = 0
    for fn in CASES:
        try:
            fn()
            print("PASS", fn.__name__)
        except Exception as e:  # noqa: BLE001
            bad += 1
            print("FAIL", fn.__name__, type(e).__name__, e)
    print(f"{len(CASES) - bad}/{len(CASES)} passed")
    sys.exit(bool(bad))
