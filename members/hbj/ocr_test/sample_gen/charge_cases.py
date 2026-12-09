"""총액에 들어가지만 스키마 합계(totals)에 칸이 없는 금액 유형 시험 문서 (12-09)
각 경우: 같은 송장 양식 + 합계 아래 줄만 다름. 전자 PDF 로 만들고, 정답(경우·줄·금액)을 cases.json 에 적는다.
사용: .venv/Scripts/python sample_gen/charge_cases.py <출력 폴더>"""
import sys, json, pathlib
import pymupdf as fitz

OUT = pathlib.Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
CSS = """* { font-family: sans-serif; } body { font-size: 9.5pt; color: #222; }
h1 { font-size: 20pt; margin: 0; } .co { font-size: 14pt; font-weight: bold; } .muted { color: #555; }
table { border-collapse: collapse; width: 100%; } td, th { padding: 3px 5px; vertical-align: top; }
th { background: #e8e8e8; text-align: left; font-size: 8.5pt; } .items td { border-bottom: 0.5px solid #bbb; }
.r { text-align: right; } .lbl { color: #555; width: 85pt; } .v { width: 170pt; } .box { border: 0.8px solid #444; padding: 6px; }
.tot td { font-weight: bold; }"""
ITEMS = [("SP-200", "Steel Spoke Set 2.0mm", "7318.15", 500, "SETS", 3.20),
         ("RM-700", "Alloy Rim 700C Double Wall", "8714.92", 120, "PCS", 18.75),
         ("HB-31", "Front Hub 32H Sealed Bearing", "8714.93", 120, "PCS", 14.10)]
SUB = round(sum(q * p for *_, q, _u, p in [(a, b, c, q, u, p) for a, b, c, q, u, p in ITEMS]), 2)
m = lambda x: f"{x:,.2f}" if x >= 0 else f"-{abs(x):,.2f}"

# (id, 설명, incoterms, 합계 아래 줄들 [(라벨, 금액)], 총액 라벨, 덧붙는 줄(총액 뒤, 총액에 안 들어감))
CASES = [
    ("C01_insurance", "보험료 (CIF)", "CIF Busan", [("Ocean Freight", 980.00), ("Insurance", 41.25)], "TOTAL", []),
    ("C02_handling_packing", "취급·포장비", "FOB Kaohsiung", [("Handling Charge", 85.00), ("Export Packing (Wooden Crate)", 160.00)], "TOTAL", []),
    ("C03_bank_doc_fee", "은행 수수료·서류 발급비", "FOB Kaohsiung", [("Bank Charges", 35.00), ("Certificate of Origin Fee", 25.00), ("Documentation Fee", 40.00)], "TOTAL", []),
    ("C04_two_freight", "운임 두 줄 (해상+내륙)", "CIF Busan", [("Ocean Freight", 980.00), ("Inland Freight (Factory → Port)", 210.00)], "TOTAL", []),
    ("C05_surcharge", "유류 할증·택배", "CPT Seoul", [("Air Freight", 640.00), ("Fuel Surcharge", 96.00), ("Courier (Documents)", 45.00)], "TOTAL", []),
    ("C06_ddp_duty", "관세·통관 (DDP)", "DDP Busan", [("Freight", 980.00), ("Import Duty 8%", round(SUB * 0.08, 2)), ("Customs Clearance Fee", 120.00)], "TOTAL", []),
    ("C07_deposit_less", "선금 공제 (Less deposit)", "FOB Kaohsiung", [("Less: 30% Deposit Received", -round(SUB * 0.3, 2))], "BALANCE DUE", []),
    ("C08_rounding", "끝전 조정", "EXW Taichung", [("Rounding Adjustment", -0.40)], "TOTAL", []),
    ("C09_credit_note", "이전 거래 차감 (Credit note)", "FOB Kaohsiung", [("Credit Note CN-2611-004", -150.00)], "TOTAL", []),
    ("C10_other_charges", "이름 없는 기타 비용", "FOB Kaohsiung", [("Other Charges", 72.50)], "TOTAL", []),
]

def html(cid, inc, extra, tot_label):
    rows = "".join(f"<tr><td>{a}</td><td>{b}</td><td>{c}</td><td class='r'>{q}</td><td>{u}</td><td class='r'>{m(p)}</td><td class='r'>{m(q*p)}</td></tr>"
                   for a, b, c, q, u, p in ITEMS)
    total = round(SUB + sum(x for _, x in extra), 2)
    lines = "".join(f"<tr><td style='width:60%'></td><td>{l}</td><td class='r'>{m(x)}</td></tr>" for l, x in extra)
    no = f"KRW-INV-{cid[:3]}"
    return f"""<table><tr><td><div class='co'>KAOHSIUNG WHEELWORKS LTD.</div><div class='muted'>No. 66, Chenggong 2nd Rd, Qianzhen Dist., Kaohsiung 806, Taiwan</div></td>
<td class='r'><h1>INVOICE</h1></td></tr></table><br/>
<table class='kv'><tr><td class='lbl'>Invoice No.</td><td class='v'><b>KWW-2612-{cid[1:3]}7</b></td><td class='lbl'>Terms of Delivery</td><td class='v'><b>{inc}</b></td></tr>
<tr><td class='lbl'>Date</td><td class='v'>December 10, 2026</td><td class='lbl'>Payment</td><td class='v'>T/T 30 days after B/L date</td></tr>
<tr><td class='lbl'>Currency</td><td class='v'>USD</td><td class='lbl'>Your Ref.</td><td class='v'>HB-PO-26-1190</td></tr></table><br/>
<table><tr><td class='box' style='width:50%'><b>BILL TO</b><br/>Hanbit Bike Co., Ltd.<br/>88 Jungang-daero, Dong-gu<br/>Busan 48731, Republic of Korea</td>
<td class='box' style='width:50%'><b>SHIP TO</b><br/>Hanbit Bike Logistics Center<br/>45 Sinhang-ro, Gangseo-gu<br/>Busan 46762, Republic of Korea</td></tr></table><br/>
<table class='items'><tr><th>Code</th><th>Description</th><th>HS Code</th><th class='r'>Qty</th><th>Unit</th><th class='r'>Unit Price</th><th class='r'>Amount</th></tr>{rows}</table>
<table style='margin-top:6px'><tr><td style='width:60%'></td><td>Subtotal</td><td class='r'>{m(SUB)}</td></tr>{lines}
<tr class='tot'><td></td><td>{tot_label} (USD)</td><td class='r'>{m(total)}</td></tr></table><br/>
<table><tr><td class='box'><b>BANK</b>: First Commercial Bank, Kaohsiung Branch · SWIFT FCBKTWTP · A/C 502-10-118833</td></tr></table>""", total

meta = []
for cid, desc, inc, extra, tl, _ in CASES:
    h, total = html(cid, inc, extra, tl)
    path = OUT / f"{cid}.pdf"
    story = fitz.Story(html=h, user_css=CSS); w = fitz.DocumentWriter(str(path)); mb = fitz.paper_rect("a4")
    more = True
    while more:
        dev = w.begin_page(mb); more, _ = story.place(mb + (40, 40, -40, -40)); story.draw(dev); w.end_page()
    w.close()
    meta.append({"id": cid, "desc": desc, "subtotal": SUB, "extra": extra, "total": total, "total_label": tl})
json.dump(meta, open(OUT / "cases.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
print(len(meta), "건, 소계", SUB)
