"""새 시험 문서 2건(송장·발주서) → 전자 PDF + 스캔 JPG + 사진 JPG (12-09)
가상 회사·가상 값. 시연 문서(Atlas Cycles·Global Bike Retailers)와 다른 양식·거래처·통화·인코텀즈.
사용: .venv/Scripts/python sample_gen/make_samples.py <출력 폴더>"""
import sys, random, pathlib
import pymupdf as fitz
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance, ImageDraw

OUT = pathlib.Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
CSS = """
* { font-family: sans-serif; }
body { font-size: 9.5pt; color: #222; }
h1 { font-size: 20pt; margin: 0; letter-spacing: 2px; }
.co { font-size: 14pt; font-weight: bold; }
.muted { color: #555; }
table { border-collapse: collapse; width: 100%; }
td, th { padding: 3px 5px; vertical-align: top; }
th { background: #e8e8e8; text-align: left; font-size: 8.5pt; }
.items td { border-bottom: 0.5px solid #bbb; }
.r { text-align: right; }
.lbl { color: #555; width: 85pt; }
.v { width: 170pt; }
.box { border: 0.8px solid #444; padding: 6px; }
.tot td { font-weight: bold; }
"""

def money(x): return f"{x:,.2f}"

def items_html(items, cur, disc=False):
    rows, sub = [], 0
    for code, desc, hs, q, unit, up in items:
        amt = round(q * up, 2); sub += amt
        rows.append(f"<tr><td>{code}</td><td>{desc}</td><td>{hs}</td><td class='r'>{q}</td><td>{unit}</td>"
                    f"<td class='r'>{money(up)}</td><td class='r'>{money(amt)}</td></tr>")
    head = "<tr><th>Code</th><th>Description</th><th>HS Code</th><th class='r'>Qty</th><th>Unit</th>" \
           f"<th class='r'>Unit Price ({cur})</th><th class='r'>Amount ({cur})</th></tr>"
    return f"<table class='items'>{head}{''.join(rows)}</table>", round(sub, 2)

# ---------- 1. 상업 송장: 대만 부품사 → 한빛바이크, USD, CIF Busan ----------
inv_items = [
    ("FR-AL29", "Aluminium MTB Frame 29in, Matte Black", "8714.91", 40, "PCS", 86.50),
    ("FK-SUS120", "Suspension Fork 120mm Travel", "8714.91", 40, "PCS", 112.00),
    ("WS-29DB", "Wheelset 29in Disc Brake", "8714.92", 40, "SETS", 74.80),
    ("BR-HD2", "Hydraulic Disc Brake Set (Front+Rear)", "8714.94", 80, "SETS", 23.40),
    ("CH-11S", "11-Speed Chain, 116 Links", "8714.96", 200, "PCS", 6.15),
]
tbl, sub = items_html(inv_items, "USD")
freight, ins = 1250.00, 96.40
total = round(sub + freight + ins, 2)
inv = f"""
<table><tr><td><div class='co'>FORMOSA RIDE COMPONENTS CO., LTD.</div>
<div class='muted'>No. 218, Gongye 3rd Rd, Xitun Dist., Taichung 40767, Taiwan<br/>Tel +886-4-2359-0418 · VAT No. 53927716</div></td>
<td class='r'><h1>COMMERCIAL INVOICE</h1></td></tr></table>
<br/>
<table class='kv'><tr><td class='lbl'>Invoice No.</td><td class='v'><b>FRC-2612-0088</b></td><td class='lbl'>Incoterms</td><td class='v'><b>CIF Busan</b> (Incoterms® 2020)</td></tr><tr><td class='lbl'>Invoice Date</td><td class='v'><b>December 11, 2026</b></td><td class='lbl'>Port of Loading</td><td class='v'>Taichung, Taiwan</td></tr><tr><td class='lbl'>Customer PO</td><td class='v'>HB-PO-26-1142</td><td class='lbl'>Port of Discharge</td><td class='v'>Busan, Korea</td></tr><tr><td class='lbl'>Payment Terms</td><td class='v'>L/C at 60 days sight</td><td class='lbl'>Vessel / Voyage</td><td class='v'>WAN HAI 316 / N142</td></tr><tr><td class='lbl'>Currency</td><td class='v'>USD</td><td class='lbl'>Shipment Date</td><td class='v'>December 18, 2026</td></tr></table>
<br/>
<table><tr>
<td class='box' style='width:50%'><b>SOLD TO</b><br/>Hanbit Bike Co., Ltd.<br/>88 Jungang-daero, Dong-gu<br/>Busan 48731, Republic of Korea<br/>Attn: Purchasing Team</td>
<td class='box' style='width:50%'><b>CONSIGNEE</b><br/>Hanbit Bike Logistics Center<br/>45 Sinhang-ro, Gangseo-gu<br/>Busan 46762, Republic of Korea</td>
</tr></table>
<br/>{tbl}
<table style='margin-top:6px'>
<tr><td style='width:60%'></td><td>Subtotal</td><td class='r'>{money(sub)}</td></tr>
<tr><td></td><td>Ocean Freight</td><td class='r'>{money(freight)}</td></tr>
<tr><td></td><td>Insurance</td><td class='r'>{money(ins)}</td></tr>
<tr class='tot'><td></td><td>TOTAL (USD)</td><td class='r'>{money(total)}</td></tr></table>
<br/>
<table><tr><td class='box'><b>BANK DETAILS</b><br/>Beneficiary: Formosa Ride Components Co., Ltd.<br/>
Bank: Taichung Commercial Bank, Head Office<br/>SWIFT: TCBBTWTH · Account No. 018-22-0047731<br/><br/>
<b>Packing:</b> 52 cartons, G.W. 1,684.0 kg, N.W. 1,512.5 kg, 9.8 CBM<br/>
<b>Country of Origin:</b> Taiwan<br/>
<b>Remarks:</b> Partial shipment not allowed. Transshipment allowed. Please quote invoice number on all remittances.</td></tr></table>
<br/><div class='r'>For and on behalf of Formosa Ride Components Co., Ltd.<br/><br/><i>Lin Wei-Ting</i><br/>Export Sales Manager</div>
"""

# ---------- 2. 발주서: 호주 소매상 → 한빛바이크, AUD, FCA Incheon Airport ----------
po_items = [
    ("HB-E700", "E-Bike City Commuter E700, 48V", "8711.60", 12, "UNITS", 1480.00),
    ("HB-BAT48", "Spare Battery Pack 48V 14Ah", "8507.60", 12, "UNITS", 265.00),
    ("HB-CHG4A", "Fast Charger 4A, AU Plug", "8504.40", 24, "UNITS", 38.50),
    ("HB-LCK-U", "Heavy-duty U-Lock with Bracket", "8301.40", 30, "UNITS", 22.90),
]
tbl2, sub2 = items_html(po_items, "AUD")
gst_note = 0.0
total2 = sub2
po = f"""
<table><tr><td><h1>PURCHASE ORDER</h1><div class='muted'>PO Number: <b>PTS-PO-27-0031</b></div></td>
<td class='r'><div class='co'>Pacific Trail Sports Pty Ltd</div>
<div class='muted'>Unit 7, 41 Bourke Road, Alexandria NSW 2015, Australia<br/>ABN 62 614 380 925 · orders@pacifictrail.example</div></td></tr></table>
<br/>
<table><tr>
<td class='box' style='width:50%'><b>SUPPLIER</b><br/>Hanbit Bike Co., Ltd.<br/>88 Jungang-daero, Dong-gu<br/>Busan 48731, Republic of Korea</td>
<td class='box' style='width:50%'><b>SHIP TO</b><br/>Pacific Trail Sports – Sydney DC<br/>12 Coal Pier Road, Port Botany NSW 2036<br/>Australia</td>
</tr></table>
<br/>
<table class='kv'><tr><td class='lbl'>PO Date</td><td class='v'><b>08/12/2026</b></td><td class='lbl'>Delivery Terms</td><td class='v'><b>FCA Incheon Airport</b></td></tr><tr><td class='lbl'>Required Delivery</td><td class='v'><b>15/01/2027</b></td><td class='lbl'>Ship Via</td><td class='v'>Air freight – Qantas Freight</td></tr><tr><td class='lbl'>Currency</td><td class='v'>AUD</td><td class='lbl'>Buyer Contact</td><td class='v'>Olivia Grant</td></tr><tr><td class='lbl'>Payment Terms</td><td class='v'>Net 45 days from invoice date</td><td class='lbl'>Approved By</td><td class='v'>Daniel Hughes</td></tr></table>
<br/>{tbl2}
<table style='margin-top:6px'>
<tr><td style='width:60%'></td><td>Subtotal</td><td class='r'>{money(sub2)}</td></tr>
<tr><td></td><td>Freight</td><td class='r'>Buyer's account</td></tr>
<tr class='tot'><td></td><td>ORDER TOTAL (AUD)</td><td class='r'>{money(total2)}</td></tr></table>
<br/>
<table><tr><td class='box'><b>SPECIAL INSTRUCTIONS</b><br/>
1. Lithium batteries must be shipped under UN3480 with a valid MSDS and UN38.3 test summary.<br/>
2. Chargers must carry RCM marking for the Australian market.<br/>
3. Send pre-shipment photos and packing list to orders@pacifictrail.example before dispatch.<br/>
4. Partial shipment allowed. Quote PO number on invoice and every carton.</td></tr></table>
<br/><div class='muted'>This order is subject to Pacific Trail Sports standard purchase terms. Please confirm acceptance within 5 business days.</div>
"""

def to_pdf(html, path):
    story = fitz.Story(html=html, user_css=CSS)
    w = fitz.DocumentWriter(str(path)); mb = fitz.paper_rect("a4"); where = mb + (40, 40, -40, -40)
    more = True
    while more:
        dev = w.begin_page(mb); more, _ = story.place(where); story.draw(dev); w.end_page()
    w.close()

def render(path, dpi=200):
    pg = fitz.open(path)[0]; pix = pg.get_pixmap(dpi=dpi)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)

def scan(img, seed):
    r = random.Random(seed)
    g = img.convert("L").rotate(r.uniform(-1.2, 1.2), resample=Image.BICUBIC, expand=False, fillcolor=255)
    a = np.asarray(g).astype(np.float32)
    a = a * 0.93 + 12 + np.random.default_rng(seed).normal(0, 7, a.shape)       # 종이 회색·잡음
    g = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
    return ImageEnhance.Contrast(g).enhance(1.15).convert("RGB")

def photo(img, seed):
    r = random.Random(seed); W, H = img.size
    bg = Image.new("RGB", (int(W * 1.18), int(H * 1.12)), (92, 74, 58))              # 나무 책상
    d = ImageDraw.Draw(bg)
    for y in range(0, bg.height, 18): d.line([(0, y), (bg.width, y + r.randint(-6, 6))], fill=(86 + r.randint(-6, 6), 68, 52), width=3)
    bg.paste(img, ((bg.width - W) // 2, (bg.height - H) // 2))
    # 비스듬히 찍힌 원근
    BW, BH = bg.size; j = lambda k: r.uniform(-k, k)
    quad = (int(BW*.03+j(20)), int(BH*.02+j(20)), int(BW*.01+j(20)), int(BH*.98+j(20)),
            int(BW*.99+j(20)), int(BH*.97+j(20)), int(BW*.96+j(20)), int(BH*.04+j(20)))
    im = bg.transform((BW, BH), Image.QUAD, quad, resample=Image.BICUBIC)
    # 조명: 한쪽이 어둡고 따뜻한 색
    a = np.asarray(im).astype(np.float32)
    yy, xx = np.mgrid[0:BH, 0:BW]
    light = 0.78 + 0.27 * (1 - np.hypot((xx - BW*.35)/BW, (yy - BH*.3)/BH))
    a = a * light[..., None] * np.array([1.03, 1.0, 0.92])
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.9))
    return im.resize((int(BW * .8), int(BH * .8)), Image.LANCZOS)

for name, html, seed in (("FRC-2612-0088_송장", inv, 11), ("PTS-PO-27-0031_발주서", po, 23)):
    pdf = OUT / f"{name}.pdf"; to_pdf(html, pdf)
    pg = render(pdf)
    scan(pg, seed).save(OUT / f"{name}_스캔.jpg", quality=82)
    photo(pg, seed).save(OUT / f"{name}_사진.jpg", quality=85)
    print(name, "ok", fitz.open(pdf).page_count, "쪽")
print("송장 합계", money(sub), money(total), "| 발주서 합계", money(sub2))
