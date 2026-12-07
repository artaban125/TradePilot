"""2024년 시연 값 → 2026~2027년 값. 문서 사이의 관계(Net 30, Net 15 모순, 선적일)는 그대로 둔다."""
import re

DATES = {  # 옛 (년, 월, 일) → 새 (년, 월, 일)
    (2024, 9, 21): (2026, 12, 4),    # 송장 발행일
    (2024, 10, 21): (2027, 1, 3),    # 송장 결제 기한 (발행 + 30일)
    (2024, 10, 6): (2026, 12, 19),   # Net 15 로 계산한 날 (발행 + 15일)
    (2024, 10, 2): (2026, 12, 7),    # 발주일
    (2024, 11, 15): (2027, 1, 20),   # 최종 선적일
}
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
PAIRS = [("24-0917", "26-1204"), ("24-0457", "26-0457")]
for (y, m, d), (Y, M, D) in DATES.items():
    PAIRS += [(f"{y}-{m:02d}-{d:02d}", f"{Y}-{M:02d}-{D:02d}"), (f"{y}.{m:02d}.{d:02d}", f"{Y}.{M:02d}.{D:02d}"),
              (f"{d:02d} {MON[m-1]} {y}", f"{D:02d} {MON[M-1]} {Y}"), (f"{y}년 {m}월 {d}일", f"{Y}년 {M}월 {D}일"),
              (f"{m}월 {d}일", f"{M}월 {D}일"), (f"{m:02d}/{d:02d}", f"{M:02d}/{D:02d}")]
NEW = dict(PAIRS)
RX = re.compile("|".join(re.escape(a) for a in sorted(NEW, key=len, reverse=True)))


def redate(s: str) -> str:
    return RX.sub(lambda m: NEW[m.group(0)], s)


def moved(old: str, pos: int) -> int:
    """redate 로 글 길이가 바뀔 때 old 의 위치 pos 가 새 글에서 어디인지."""
    return pos + sum(len(NEW[m.group(0)]) - len(m.group(0)) for m in RX.finditer(old) if m.end() <= pos)
