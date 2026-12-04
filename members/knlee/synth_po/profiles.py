"""양식(템플릿)별 설정과 라벨 후보.

라벨 안의 {cur}는 통화 코드 자리다(인쇄되면 정답 currency로 기록).
"""

LABELS = {
    # 헤더
    "number": ["PO No.", "P.O. No.", "Order No.", "PO Number", "Purchase Order No.", "Ref. No.", "Order Number"],
    "issue_date": ["Date", "PO Date", "Order Date", "Date of Issue", "Issue Date"],
    "delivery_date": ["Delivery Date", "Required by", "Delivery time", "Requested Delivery", "Date Required"],
    "quotation": ["Supplier Quote", "Quotation No.", "Your Ref.", "Offer No.", "Proforma Ref."],
    "contract": ["Contract No.", "Agreement No."],
    "vendor_no": ["Vendor No.", "Supplier Code", "Vendor ID"],
    "attn": ["Attn", "Attention", "Contact"],
    "currency": ["Currency"],
    # 당사자
    "vendor": ["Vendor", "Supplier", "To", "Messrs.", "Seller", "To Company"],
    "deliver_to": ["Ship To", "Deliver To", "Consignee", "Delivery Address", "Ship-to Address"],
    "buyer": ["Buyer", "Purchaser", "Bill To", "Invoice To"],
    # 품목 열
    "col_no": ["No.", "#", "Item", "S/N", "Sr."],
    "col_sku": ["Item Code", "Part No.", "SKU", "Code", "Art. No.", "Material No."],
    "col_desc": ["Description", "Description of Goods", "Item Description", "Commodity", "Product"],
    "col_hs": ["HS Code", "H.S. Code", "HS No.", "Tariff No."],
    "col_origin": ["Origin", "Country of Origin", "COO"],
    "col_qty": ["Qty", "Quantity", "Q'ty", "QTY"],
    "col_unit": ["Unit", "UOM", "U/M"],
    "col_qty_unit": ["Quantity", "Qty / Unit"],
    "col_price": ["Unit Price", "Price", "Unit Price ({cur})", "Rate ({cur})", "U/Price ({cur})"],
    "col_disc": ["Disc.", "Discount"],
    "col_tax": ["Tax", "VAT"],
    "col_amount": ["Amount", "Total", "Amount ({cur})", "Total ({cur})", "Line Total", "Value ({cur})"],
    # 합계
    "gross": ["Gross Amount", "Gross", "Goods Value", "Total before discount"],
    "discount": ["Less: Discount", "Discount", "Trade Discount"],
    "subtotal": ["Subtotal", "Net Amount", "Sub-total"],
    "freight": ["Freight", "Shipping & Handling", "Freight Charges", "Inland Freight"],
    "total": ["TOTAL", "Grand Total", "TOTAL ({cur})", "NET AMOUNT ({cur})", "Total Amount ({cur})", "Total Order Value"],
    # 조건
    "incoterms": ["Terms of Delivery", "Delivery Term", "Price Term", "Incoterms", "Trade Terms", "Price Basis"],
    "payment": ["Payment", "Terms of Payment", "Payment Terms", "Payment Term"],
    "pol": ["Port of Loading", "Loading Port", "Shipment From", "Port of Shipment"],
    "pod": ["Port of Discharge", "Destination Port", "Shipment To", "Port of Destination", "Final Destination"],
    "lsd": ["Latest Shipment Date", "Shipment", "Time of Shipment", "Latest Date of Shipment"],
    "partial": ["Partial Shipment", "Partial Shipments"],
    "transship": ["Transshipment", "Trans-shipment"],
    "carrier": ["Ship Via", "Shipping Line", "Forwarder", "Carrier", "Shipping Line / Forwarder"],
    "packing": ["Packing"],
    "insurance": ["Insurance"],
    "inspection": ["Inspection"],
    "shipping_mark": ["Shipping Mark", "Marks"],
    "origin": ["Origin", "Country of Origin"],
    "documents": ["Documents Required"],
    "iec": ["IEC No.", "IEC Code"],
    # 은행
    "bank_hdr": ["Bank Details", "Beneficiary Bank", "Remittance Information", "Supplier Bank Details"],
    "bank_name": ["Bank", "Bank Name"],
    "account_name": ["Account Name", "Beneficiary"],
    "account_number": ["Account No.", "A/C No."],
    "iban": ["IBAN"],
    "swift": ["SWIFT", "SWIFT Code", "BIC", "SWIFT/BIC"],
    "routing": ["ABA Routing No.", "Routing No."],
    # 기타
    "notes": ["Note", "Remarks", "Notes", "Special Instructions"],
    "requested_by": ["Requested by", "Buyer", "Purchaser", "Contact Person", "Prepared by"],
    "approved_by": ["Approved by", "Authorized by", "Authorised Signatory"],
    "title": ["PURCHASE ORDER"],
}

# --date-mix v2 (12-04): 최종 선적일을 머리말(발주일 옆)에도 둔다.
# v1 은 납기일을 머리말에만, 최종 선적일을 무역 조건 칸에만 두어서, 모델이 머리말의 'Latest Shipment' 를
# 납기일로 읽거나 스캔에서 빠뜨렸다 (한병준 할 일 6). HOLDOUT 라벨은 평가 전용 양식(eval 값 목록)에만 나온다.
DATE_V2_LABELS = {
    "lsd_v2": ["Latest Shipment", "Latest Shipment Date", "Ship By", "Ship Date", "Shipment Date",
               "Last Shipment Date", "Latest Ship Date", "Shipment by", "Time of Shipment"],
    "delivery_v2": ["Delivery Date", "Required Delivery Date", "Deliver By", "Required by", "Requested Delivery",
                    "Date Required", "Delivery time", "Delivery Required"],
}
DATE_V2_HOLDOUT = {
    "lsd_v2": ["Ship Not Later Than", "Last Date of Shipment"],
    "delivery_v2": ["Need By Date", "Required Arrival Date"],
}
# 날짜 배치: (이름, 가중치). hdr_* 는 머리말, terms_lsd 는 v1 처럼 무역 조건 칸
DATE_V2_PLANS = [("hdr_lsd", 30), ("hdr_both", 30), ("hdr_del", 15), ("terms_lsd", 15), ("none", 10)]

PARTIAL_DISP = {"allowed": ["Allowed", "Permitted"], "not_allowed": ["Not allowed", "Prohibited", "Not permitted"]}

INCOTERMS_W = [("FOB", 25), ("CIF", 20), ("CFR", 10), ("EXW", 8), ("FCA", 12), ("CIP", 5), ("DAP", 10),
               ("DDP", 5), ("CPT", 5)]

ALL = ["KR", "JP", "CN", "VN", "TH", "IN", "AE", "DE", "US", "IT", "GB", "SG", "MX"]

TAX_RATES = {"US": ["8.25", "7", "6.5"], "DE": ["19", "7"], "IN": ["18", "12"], "AE": ["5"], "GB": ["20"],
             "SG": ["9"], "MX": ["16"], "JP": ["10"], "KR": ["10"], "TH": ["7"], "VN": ["10"], "CN": ["13"],
             "IT": ["22"]}
TAX_NAMES = {"US": ["Sales Tax"], "DE": ["MwSt.", "VAT"], "IN": ["IGST", "GST"], "AE": ["VAT"], "GB": ["VAT"],
             "SG": ["GST"], "MX": ["IVA"], "JP": ["Consumption Tax"], "KR": ["VAT"], "TH": ["VAT"], "VN": ["VAT"],
             "CN": ["VAT"], "IT": ["IVA"]}

# p_*: 해당 요소가 문서에 나올 확률
TEMPLATES = {
    "P01_kr_classic": dict(
        issuer=["KR"], vendors=["CN", "JP", "VN", "US", "DE", "IT", "TH", "IN"],
        currencies=[("USD", 80), ("EUR", 10), ("JPY", 10)], num=["en"],
        dates=["iso", "d_mon_y", "ymd_dot", "mon_d_y_short"],
        cols=[["no", "desc", "hs", "qty", "unit", "price", "amount"], ["no", "desc", "qty_unit", "price", "amount"],
              ["no", "sku", "desc", "qty", "unit", "price", "amount"]],
        n_items=(1, 5), p_tax=0.0, p_disc=0.1, p_line_disc=0.0, p_freight=0.05, p_deliver_to=0.2, p_bank=0.5,
        p_words=0.6, p_trade=0.9, p_delivery=0.5, p_notes=0.4, p_instr=0.7, p_req=0.5, p_appr=0.8,
        fonts=['"Malgun Gothic", "Noto Sans KR", Arial, sans-serif', 'Arial, "Liberation Sans", sans-serif',
               '"Times New Roman", "Liberation Serif", serif'],
    ),
    "P02_us_erp": dict(
        issuer=["US"], vendors=["CN", "MX", "VN", "IN", "DE", "KR", "JP", "TH"],
        currencies=[("USD", 100)], num=["en"], dates=["mdy_slash", "mon_d_y", "mon_d_y_short"],
        cols=[["no", "sku", "desc", "qty", "unit", "price", "amount"], ["sku", "desc", "qty", "price", "disc", "amount"],
              ["no", "sku", "desc", "qty", "unit", "price", "tax", "amount"]],
        n_items=(2, 7), p_tax=0.4, p_disc=0.15, p_line_disc=1.0, p_freight=0.5, p_deliver_to=0.8, p_bank=0.15,
        p_words=0.0, p_trade=0.5, p_delivery=0.8, p_notes=0.5, p_instr=0.7, p_req=0.8, p_appr=0.6, p_vendor_no=0.6,
        fonts=['"Segoe UI", "DejaVu Sans", sans-serif', 'Calibri, Carlito, sans-serif', 'Arial, "Liberation Sans", sans-serif'],
    ),
    "P03_grid_form": dict(
        issuer=["SG", "GB", "KR", "AE", "IT"], vendors=ALL,
        currencies=[("USD", 70), ("EUR", 15), ("GBP", 10), ("SGD", 5)], num=["en", "plain"],
        dates=["d_mon_y", "dmy_slash", "iso", "d_month_y"],
        cols=[["no", "sku", "desc", "hs", "origin", "qty", "unit", "price", "amount"],
              ["no", "desc", "hs", "qty", "unit", "price", "amount"]],
        n_items=(1, 5), p_tax=0.1, p_disc=0.1, p_line_disc=0.0, p_freight=0.25, p_deliver_to=0.7, p_bank=0.4,
        p_words=0.3, p_trade=1.0, p_delivery=0.6, p_notes=0.4, p_instr=0.5, p_req=0.5, p_appr=0.6,
        fonts=['Arial, "Liberation Sans", sans-serif', 'Tahoma, "DejaVu Sans", sans-serif', 'Verdana, "DejaVu Sans", sans-serif'],
    ),
    "P04_vn_letter": dict(
        issuer=["VN"], vendors=["JP", "KR", "CN", "TH", "SG", "DE", "US"],
        currencies=[("USD", 85), ("JPY", 10), ("EUR", 5)], num=["en", "de"], dates=["dmy_dot", "dmy_slash", "d_mon_y"],
        cols=[["no", "desc", "unit", "qty", "price", "amount"], ["no", "desc", "qty_unit", "price", "amount"]],
        n_items=(1, 4), p_tax=0.0, p_disc=0.05, p_line_disc=0.0, p_freight=0.1, p_deliver_to=0.15, p_bank=0.3,
        p_words=0.4, p_trade=0.9, p_delivery=0.7, p_notes=0.3, p_instr=0.8, p_req=0.2, p_appr=1.0,
        fonts=['"Times New Roman", "Liberation Serif", serif', 'Georgia, "DejaVu Serif", serif'],
    ),
    "P05_de_bilingual": dict(
        issuer=["DE"], vendors=["KR", "CN", "JP", "IN", "TH", "VN", "US", "IT"],
        currencies=[("EUR", 70), ("USD", 30)], num=["de"], dates=["dmy_dot"],
        cols=[["no", "sku", "desc", "qty", "unit", "price", "amount"], ["no", "desc", "hs", "qty", "unit", "price", "amount"]],
        n_items=(1, 5), p_tax=0.35, p_disc=0.15, p_line_disc=0.0, p_freight=0.3, p_deliver_to=0.5, p_bank=0.9,
        p_words=0.0, p_trade=0.8, p_delivery=0.8, p_notes=0.4, p_instr=0.6, p_req=0.7, p_appr=0.5,
        fonts=['Arial, "Liberation Sans", sans-serif', '"Segoe UI", "DejaVu Sans", sans-serif'],
        labels={
            "title": ["Bestellung / Purchase Order"],
            "number": ["Bestell-Nr. / PO No.", "Bestellnummer / Order No."],
            "issue_date": ["Datum / Date", "Bestelldatum / Order Date"],
            "delivery_date": ["Liefertermin / Delivery Date"],
            "incoterms": ["Lieferbedingung / Delivery Terms", "Incoterms"],
            "payment": ["Zahlungsbedingung / Payment Terms"],
            "vendor": ["Lieferant / Supplier"], "deliver_to": ["Lieferanschrift / Delivery Address"],
            "col_no": ["Pos."], "col_sku": ["Art.-Nr."], "col_desc": ["Bezeichnung / Description"],
            "col_qty": ["Menge / Qty"], "col_unit": ["Einheit / Unit"], "col_price": ["Einzelpreis ({cur})", "Preis / Price"],
            "col_amount": ["Gesamt ({cur})", "Betrag / Amount"],
            "total": ["Gesamtbetrag / Total ({cur})", "Endbetrag ({cur})"], "subtotal": ["Zwischensumme / Subtotal"],
            "requested_by": ["Sachbearbeiter / Contact", "Einkäufer / Buyer"],
        },
    ),
    "P06_in_import": dict(
        issuer=["IN"], vendors=["CN", "KR", "JP", "DE", "US", "AE", "SG", "IT"],
        currencies=[("USD", 85), ("EUR", 15)], num=["en", "in"], dates=["dmy_slash", "d_mon_y", "dmy_dot"],
        cols=[["no", "desc", "hs", "origin", "qty", "unit", "price", "amount"], ["no", "desc", "hs", "qty", "unit", "price", "amount"]],
        n_items=(1, 4), p_tax=0.0, p_disc=0.05, p_line_disc=0.0, p_freight=0.15, p_deliver_to=0.6, p_bank=0.6,
        p_words=0.8, p_trade=1.0, p_delivery=0.4, p_notes=0.3, p_instr=0.5, p_req=0.4, p_appr=0.9, p_iec=0.7, p_docs=0.6,
        fonts=['Arial, "Liberation Sans", sans-serif', 'Cambria, "Caladea", serif', 'Verdana, "DejaVu Sans", sans-serif'],
        labels={"title": ["IMPORT PURCHASE ORDER", "PURCHASE ORDER (IMPORT)"]},
    ),
    "P07_jp_simple": dict(
        issuer=["JP"], vendors=["CN", "KR", "VN", "TH", "US", "DE", "IT", "SG"],
        currencies=[("USD", 50), ("JPY", 40), ("EUR", 10)], num=["en"], dates=["ymd_slash", "jp", "iso", "mon_d_y"],
        cols=[["no", "desc", "qty", "unit", "price", "amount"], ["no", "sku", "desc", "qty", "price", "amount"]],
        n_items=(1, 6), p_tax=0.15, p_disc=0.05, p_line_disc=0.0, p_freight=0.2, p_deliver_to=0.3, p_bank=0.3,
        p_words=0.0, p_trade=0.7, p_delivery=0.7, p_notes=0.4, p_instr=0.6, p_req=0.6, p_appr=0.7,
        fonts=['"Yu Gothic", "Meiryo", "Noto Sans JP", sans-serif', '"MS Mincho", "Noto Serif JP", serif'],
        labels={"title": ["PURCHASE ORDER 注文書", "注文書 / PURCHASE ORDER", "PURCHASE ORDER"]},
    ),
    "P08_ae_lpo": dict(
        issuer=["AE"], vendors=["KR", "CN", "IN", "DE", "IT", "GB", "US", "TH"],
        currencies=[("USD", 75), ("AED", 15), ("EUR", 10)], num=["en"], dates=["d_mon_y", "dmy_slash", "d_mon_y_sp"],
        cols=[["no", "sku", "desc", "qty", "unit", "price", "amount"], ["no", "desc", "qty", "unit", "price", "amount"]],
        n_items=(1, 5), p_tax=0.2, p_disc=0.35, p_line_disc=0.0, p_freight=0.2, p_deliver_to=0.4, p_bank=0.2,
        p_words=0.3, p_trade=0.9, p_delivery=0.8, p_notes=0.6, p_instr=0.3, p_req=0.8, p_appr=0.9,
        fonts=['Tahoma, "DejaVu Sans", sans-serif', '"Segoe UI", "DejaVu Sans", sans-serif', 'Arial, "Liberation Sans", sans-serif'],
        labels={"title": ["LOCAL / IMPORT PURCHASE ORDER", "LOCAL PURCHASE ORDER", "IMPORT PURCHASE ORDER"],
                "number": ["LPO No.", "PO No."]},
    ),
}

DEFAULT_EVAL_TEMPLATES = ["P03_grid_form", "P07_jp_simple"]
