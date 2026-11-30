"""숫자·날짜·금액 영문 표기. 인쇄용 문자열을 만든다 (정답은 항상 표준형)."""
from decimal import Decimal, ROUND_HALF_UP

ZERO_DEC = {"JPY", "KRW"}
FX = {"USD": 1, "EUR": 0.92, "GBP": 0.79, "JPY": 150, "KRW": 1350, "CNY": 7.2, "AED": 3.67, "SGD": 1.35}


def dec_places(cur):
    return 0 if cur in ZERO_DEC else 2


def q(x, places):
    return Decimal(x).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def gold_money(x, places):
    return f"{q(x, places):.{places}f}"


def _indian(int_str):
    if len(int_str) <= 3:
        return int_str
    head, last3 = int_str[:-3], int_str[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join(groups + [last3])


def fmt_num(x, places, style="en"):
    """style: en 1,234.56 / de 1.234,56 / ch 1'234.56 / fr 1 234,56 / in 1,23,456.78 / plain 1234.56"""
    s = f"{q(x, places):,.{places}f}"
    if style == "en":
        return s
    if style == "plain":
        return s.replace(",", "")
    if style == "de":
        return s.replace(",", "#").replace(".", ",").replace("#", ".")
    if style == "ch":
        return s.replace(",", "'")
    if style == "fr":
        return s.replace(",", " ").replace(".", ",")
    if style == "in":
        ip, _, fp = s.replace(",", "").partition(".")
        return _indian(ip) + ("." + fp if fp else "")
    raise ValueError(style)


def fmt_qty(qv, style):
    d = Decimal(str(qv))
    places = 0 if d == d.to_integral_value() else 1
    return fmt_num(d, places, style)


def rate_gold(pct: str) -> str:
    """인쇄 '8.25' (%) → '0.0825', '19' → '0.19', '10' → '0.10' (인쇄 자릿수 + 2)."""
    k = len(pct.split(".")[1]) if "." in pct else 0
    return f"{Decimal(pct) / 100:.{k + 2}f}"


def rate_disp(pct: str, style):
    return (pct.replace(".", ",") if style in ("de", "fr") else pct) + "%"


MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTH = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
         "October", "November", "December"]


def fmt_date(d, f):
    m3, mf = MON[d.month - 1], MONTH[d.month - 1]
    return {
        "iso": d.isoformat(),
        "dmy_dot": f"{d.day:02d}.{d.month:02d}.{d.year}",
        "dmy_slash": f"{d.day:02d}/{d.month:02d}/{d.year}",
        "mdy_slash": f"{d.month:02d}/{d.day:02d}/{d.year}",
        "d_mon_y": f"{d.day:02d}-{m3}-{d.year}",
        "d_mon_y_sp": f"{d.day} {m3} {d.year}",
        "mon_d_y": f"{mf} {d.day}, {d.year}",
        "mon_d_y_short": f"{m3}. {d.day}, {d.year}",
        "d_month_y": f"{d.day} {mf} {d.year}",
        "ymd_slash": f"{d.year}/{d.month:02d}/{d.day:02d}",
        "ymd_dot": f"{d.year}.{d.month:02d}.{d.day:02d}",
        "jp": f"{d.year}年{d.month}月{d.day}日",
    }[f]


_ONES = ["ZERO", "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE", "TEN", "ELEVEN",
         "TWELVE", "THIRTEEN", "FOURTEEN", "FIFTEEN", "SIXTEEN", "SEVENTEEN", "EIGHTEEN", "NINETEEN"]
_TENS = ["", "", "TWENTY", "THIRTY", "FORTY", "FIFTY", "SIXTY", "SEVENTY", "EIGHTY", "NINETY"]


def _words(n):
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + ("-" + _ONES[n % 10] if n % 10 else "")
    if n < 1000:
        r = n % 100
        return _ONES[n // 100] + " HUNDRED" + (" AND " + _words(r) if r else "")
    for div, name in ((10**9, "BILLION"), (10**6, "MILLION"), (1000, "THOUSAND")):
        if n >= div:
            r = n % div
            return _words(n // div) + " " + name + ((" AND " if r < 100 else " ") + _words(r) if r else "")
    return ""


CUR_WORDS = {"USD": ("US DOLLARS", "CENTS"), "EUR": ("EURO", "CENTS"), "GBP": ("POUNDS STERLING", "PENCE"),
             "JPY": ("JAPANESE YEN", None), "KRW": ("KOREAN WON", None), "CNY": ("CHINESE YUAN", "FEN"),
             "AED": ("UAE DIRHAMS", "FILS"), "SGD": ("SINGAPORE DOLLARS", "CENTS")}


def amount_words(x, cur, rng):
    big, small = CUR_WORDS[cur]
    xq = q(x, dec_places(cur))
    whole = int(xq)
    frac = int((xq - whole) * 100)
    s = f"{big} {_words(whole)}"
    if small and frac:
        s += f" AND {small} {_words(frac)}"
    s += " ONLY"
    prefix = rng.choice(["SAY: ", "SAY ", "Amount in words: ", "TOTAL: "])
    if rng.random() < 0.3:
        s = s.title().replace(" And ", " and ")
        for a, b in (("Us ", "US "), ("Uae ", "UAE "), ("Fils", "Fils")):
            s = s.replace(a, b)
    return prefix + s
