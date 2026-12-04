"""VLM 출력 JSON 복구 (12-07 작업지시 할 일 1, 한병준).

백엔드(backend/src/extraction.py)는 run_eval.parse_json 으로 VLM 출력을 읽는다. 읽지 못하면 화면에 '서버 오류'가 뜨고
문서 전체를 잃는다. 실제 사례: dev_final_s06_4bitB/synth_po/P06_in_import_0037.json (맨 끝 최상위 } 하나 빠짐).

    from repair_json import repair_json
    doc, note = repair_json(raw)     # note: None(그대로 읽힘) 또는 "닫는 괄호 1개 추가" 같은 설명

복구 범위 (값을 지어내지 않는다)
  1. 끝에 빠진 } ] 채우기 (따옴표 안의 괄호는 세지 않음)
  2. } ] 앞의 쉼표 지우기
  3. 끝에서 잘린 마지막 항목 버리기 (문자열 중간에서 끊김, "키": 뒤에 값 없음, 키만 있음)
복구가 안 되면 parse_json 과 같은 예외(json.JSONDecodeError)를 낸다.
"""
from __future__ import annotations

import json
import re
from pathlib import Path


def parse_json(text):
    """run_eval.parse_json 과 같은 동작 (그대로 옮김). 이 파일은 다른 모듈을 import 하지 않는다:
    백엔드가 sys.path 에 이 폴더를 넣어도 원본 postprocess·run_eval 대신 hbj 복사본이 불리는 일이 없게."""
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    return json.loads(text[text.find("{"): text.rfind("}") + 1])


def _strip_fence(text: str) -> str:
    """parse_json 과 같게 ``` 울타리를 걷고 첫 { 부터 본다."""
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    i = text.find("{")
    if i < 0:
        raise json.JSONDecodeError("JSON 객체 시작 '{' 없음", text, 0)
    return text[i:]


def _scan(s: str):
    """따옴표 밖의 열린 괄호 스택, 문자열이 열린 채 끝났는지, 각 위치가 문자열 안인지."""
    stack, in_str, esc, inside = [], False, False, [False] * len(s)
    for i, ch in enumerate(s):
        if in_str:
            inside[i] = True
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str, inside[i] = True, True
        elif ch in "{[":
            stack.append(ch)
        elif ch in "}]":
            if stack and ((ch == "}" and stack[-1] == "{") or (ch == "]" and stack[-1] == "[")):
                stack.pop()
            else:
                return None, in_str, inside          # 짝이 안 맞는 닫는 괄호: 끝이 잘린 문제가 아님
    return stack, in_str, inside


def _drop_trailing_commas(s: str, inside) -> tuple[str, int]:
    out, n, i = [], 0, 0
    while i < len(s):
        ch = s[i]
        if ch == "," and not inside[i]:
            j = i + 1
            while j < len(s) and s[j] in " \t\r\n":
                j += 1
            if j < len(s) and s[j] in "}]":
                n += 1
                i += 1
                continue
        out.append(ch)
        i += 1
    return "".join(out), n


def _close(s: str) -> tuple[str, int, bool] | None:
    """열린 괄호를 닫은 글, 닫은 개수, 맨 끝 쉼표를 지웠는지."""
    stack, in_str, _ = _scan(s)
    if stack is None or in_str:
        return None
    s2 = s.rstrip()
    comma = s2.endswith(",")
    s2 = s2[:-1] if comma else s2
    closers = "".join("}" if c == "{" else "]" for c in reversed(stack))
    return s2 + closers, len(closers), comma


def _cut_last_item(s: str) -> str | None:
    """끝에서 잘린 마지막 항목을 버린다. 따옴표 밖의 마지막 , 앞까지 남긴다. 마지막이 { [ (잘린 객체·목록의 시작)이면
    그 객체·목록을 값으로 가진 항목째 버린다 (빈 {} [] 를 지어 넣지 않음). 최상위 { 만 남으면 None."""
    st = _scan(s)
    if st[0] is None:
        return None
    inside = st[2]
    for i in range(len(s) - 1, -1, -1):
        if inside[i] or s[i] not in ",{[":
            continue
        if s[i] == ",":
            return s[:i]
        if i == 0:
            return None
        return _cut_last_item(s[:i]) if s[:i].rstrip()[-1:] == ":" else s[: i]   # "키": { → 키째, 목록 안 { → 그 원소만
    return None


def repair_json(raw: str):
    """(doc, note). note 가 None 이면 고친 것 없음. 복구 못 하면 json.JSONDecodeError."""
    try:
        return parse_json(raw), None
    except (json.JSONDecodeError, ValueError):
        pass
    s = _strip_fence(raw).rstrip()
    notes = []
    # 1) 따옴표 밖의 } ] 앞 쉼표
    st = _scan(s)
    if st[0] is not None:
        s, n = _drop_trailing_commas(s, st[2])
        if n:
            notes.append(f"끝 쉼표 {n}개 지움")
    # 2) 닫는 괄호 채우기 → 3) 안 되면 마지막 항목을 하나씩 버리며 다시
    cur, dropped = s, 0
    for _ in range(50):
        closed, err_at = _close(cur), None
        if closed:
            text, n, comma = closed
            try:
                doc = json.loads(text)
            except json.JSONDecodeError as e:
                doc, err_at = None, e.pos
            if isinstance(doc, dict) and doc:
                if comma:
                    notes.append("맨 끝 쉼표 지움")
                if dropped:
                    notes.append(f"끝에서 잘린 항목 {dropped}개 버림")
                if n:
                    notes.append(f"닫는 괄호 {n}개 추가")
                if not notes:                       # 고친 것 없이 읽혔다면 parse_json 이 실패했을 리 없음
                    notes.append("형식 정리")
                return doc, ", ".join(notes)
        nxt = _cut_last_item(cur)
        if nxt is None or nxt == cur:
            break
        # 오류가 버릴 마지막 항목보다 앞에 있으면 끝이 잘린 문제가 아니다 (문서 가운데 문법 오류).
        # 그대로 잘라 나가면 멀쩡한 항목을 수십 개 버리게 되므로 복구하지 않는다.
        if err_at is not None and err_at < len(nxt):
            break
        cur, dropped = nxt.rstrip(), dropped + 1
    raise json.JSONDecodeError("VLM 출력 JSON 복구 실패", raw, 0)


if __name__ == "__main__":                          # 결과 폴더에서 pred 가 null 인 파일을 모아 복구율을 잰다
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+", help="결과 폴더 (예: members/knlee/vlm_ft/results/*)")
    ap.add_argument("--raw-key", default="raw", help="원래 출력 글이 든 키")
    a = ap.parse_args()
    tot = ok = 0
    for d in a.dirs:
        for f in sorted(Path(d).rglob("*.json")):
            try:
                rec = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            if not isinstance(rec, dict) or rec.get("pred") is not None or not isinstance(rec.get(a.raw_key), str):
                continue
            tot += 1
            try:
                _, note = repair_json(rec[a.raw_key])
                ok += 1
                print(f"복구\t{f}\t{note}")
            except json.JSONDecodeError:
                print(f"실패\t{f}")
    print(f"\npred=null {tot}건 중 복구 {ok}건")
