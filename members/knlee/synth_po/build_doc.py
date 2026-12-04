"""발주서 1건의 값 생성 → 템플릿용 데이터 → (렌더링 후) 정답 조립.

핵심 원칙: 정답은 '템플릿이 실제로 인쇄한 칸'만으로 만든다.
값은 F(경로, 정답값, 인쇄문자열) 객체로 템플릿에 넘기고, 템플릿이 P(f)로 인쇄할 때 Recorder가 기록한다.
인쇄되지 않은 칸은 정답에서 null로 남는다 → '인쇄 안 된 0.00' 같은 정답 오류가 구조적으로 생길 수 없다.
"""
import re
from datetime import date, timedelta
from decimal import Decimal as D

import fmt
import pools
import profiles as PR


class F:
    """인쇄 가능한 값. path=정답 경로, gold=정답 값, disp=인쇄 문자열, links=함께 기록할 값."""
    __slots__ = ("path", "gold", "disp", "links")

    def __init__(self, path, gold, disp=None, links=None):
        self.path, self.gold = path, gold
        self.disp = str(gold) if disp is None else disp
        self.links = links or []

    def __str__(self):
        return self.disp


class Row:
    __slots__ = ("label", "value")

    def __init__(self, label, value):
        self.label, self.value = label, value


class Recorder:
    def __init__(self):
        self.printed = {}

    def __call__(self, x):
        if x is None:
            return ""
        if isinstance(x, F):
            self.printed[x.path] = (x.gold, x.disp)
            for l in x.links:
                self.printed[l.path] = (l.gold, l.disp)
            return x.disp
        return str(x)


def snake(label):
    s = re.sub(r"[^0-9a-zA-Z]+", "_", label).strip("_").lower()
    return s or "field"


_PH = re.compile(r"\{([dA])(\d+)\}|\{(n|n1|n2|n3|y|y2|m2|abbr)\}")


def fill(pat, rng, ctx=None):
    ctx = ctx or {}

    def rep(m):
        if m.group(1) == "d":
            return "".join(rng.choice("0123456789") for _ in range(int(m.group(2))))
        if m.group(1) == "A":
            return "".join(rng.choice("ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(int(m.group(2))))
        k = m.group(3)
        if k == "n":
            return str(rng.randint(1, 999))
        if k == "n1":
            return str(rng.randint(1, 9))
        if k in ("n2", "n3"):
            return str(rng.randint(1, 99))
        return str(ctx.get(k, ""))

    return _PH.sub(rep, pat)


def wchoice(rng, pairs):
    tot = sum(w for _, w in pairs)
    r = rng.uniform(0, tot)
    for v, w in pairs:
        r -= w
        if r <= 0:
            return v
    return pairs[-1][0]


PO_NUMBER_PATTERNS = ["PO-{y}-{d5}", "{y2}{m2}-{d3}", "{abbr}/PO/{y}/{d3}", "4500{d6}", "P{d7}",
                      "{A2}-{y}{d4}", "PO{y2}{m2}{d4}", "{abbr}-{d5}"]
SKU_PATTERNS = ["{A3}{d4}", "{d6}", "{A2}-{d4}", "{d3}-{d3}", "{A1}{d5}-{A1}"]
PALETTE = ["#0f5c4d", "#1d3f72", "#7a1f2b", "#333333", "#2f4f2f", "#5b3a8c", "#8a5a00", "#00577a"]
EQUIV_UNITS = {"PCS", "UNITS", "SETS"}
TITLES = ["Purchasing Manager", "Director", "General Manager", "Head of Procurement", "Managing Director"]


class Builder:
    def __init__(self, rng, tid, pool, date_mix=None):
        self.rng, self.tid, self.pool = rng, tid, pool
        self.date_mix = date_mix      # None = v1 (기존 데이터와 같은 결과), "v2" = 최종 선적일을 머리말에도
        self.date_plan = None
        self.prof = PR.TEMPLATES[tid]
        self.L = {}
        self.cur_f = None
        self.cur_printed = False

    # ---- 라벨 -------------------------------------------------------------
    def lab(self, key):
        if key not in self.L:
            if key in PR.DATE_V2_LABELS:
                opts = PR.DATE_V2_LABELS[key] + (PR.DATE_V2_HOLDOUT[key] if self.pool == "eval" else [])
            else:
                opts = self.prof.get("labels", {}).get(key) or PR.LABELS[key]
            self.L[key] = self.rng.choice(opts)
        text = self.L[key]
        if "{cur}" in text:
            a, b = text.split("{cur}", 1)
            self.cur_printed = True
            return [a, self.cur_f, b]
        return [text]

    def ltext(self, key):
        self.lab(key)
        return self.L[key].replace("{cur}", self.cur_f.disp)

    # ---- 사람·회사 -----------------------------------------------------------
    def person(self, cc):
        C = pools.COUNTRIES[cc]
        f = self.rng.choice(pools.split_list(C["first"], self.pool))
        l = self.rng.choice(pools.split_list(C["last"], self.pool))
        return f"{l} {f}" if C["order"] == "lf" else f"{f} {l}"

    def company(self, cc):
        r, C = self.rng, pools.COUNTRIES[cc]
        stem = r.choice(pools.split_list(C["stems"], self.pool))
        name = stem + (" " + r.choice(pools.INDUSTRIES) if r.random() < 0.65 else "") + " " + r.choice(C["suffixes"])
        city, pc, state = r.choice(C["cities"])
        tl, tp = r.choice(C["tax"])
        slug = re.sub(r"[^a-z]", "", stem.lower())[:10] or "corp"
        return dict(cc=cc, C=C, stem=stem, name=name, city=city, pc=pc, state=state,
                    street=fill(r.choice(C["streets"]), r), country=r.choice(C["names"]),
                    tax=(tl, fill(tp, r)), phone=fill(C["phone"], r),
                    email=f"{r.choice(['info', 'sales', 'purchasing', 'export', 'order'])}@{slug}.{C['tld']}")

    def party(self, co, role, with_tax=False, with_contact=True, attn=None):
        r, p = self.rng, f"parties.{role}"
        name = F(p + ".name", co["name"])
        city = F(p + ".city", co["city"])
        country = F(p + ".country", co["country"])
        cc = co["cc"]
        if co["state"] and cc == "US":
            cline = [city, f", {co['state']} {co['pc']}"]
        elif co["state"]:
            cline = [city, f", {co['state']}"]
        elif co["pc"] and cc in ("DE", "IT", "MX", "TH", "CN"):
            cline = [co["pc"] + " ", city]
        elif co["pc"]:
            cline = [city, " " + co["pc"]]
        else:
            cline = [city]
        lines = [[co["street"]]]
        if r.random() < 0.5:
            lines.append(cline + [", ", country])
        else:
            lines += [cline, [country]]
        if with_contact and r.random() < 0.8:
            lines.append([f"Tel: {co['phone']}" + (f"  |  E-mail: {co['email']}" if r.random() < 0.6 else "")])
        if with_tax:
            tl, tn = co["tax"]
            lines.append([F(p + ".tax_id", f"{tl} {tn}", disp=r.choice([f"{tl}: {tn}", f"{tl} {tn}"]))])
        if attn:
            lab = self.L.setdefault("attn", r.choice(PR.LABELS["attn"]))
            lines.append([f"{lab}: ", F("other_fields." + snake(lab), attn)])
        return dict(name=name, lines=lines, raw=co)

    def _approver_row(self, name):
        """서명란 이름. 정해 둔 키(팀 확정 11-30): 승인자 라벨이면 approved_by, 서명자 라벨이면 signed_by.
        P04처럼 라벨 없이 'FOR AND ON BEHALF OF BUYER' 서명 아래 이름만 인쇄되면 서명자(signed_by)."""
        label = self.lab("approved_by")
        signer = self.tid == "P04_vn_letter" or "Signatory" in self.L["approved_by"]
        return Row(label, [F("other_fields." + ("signed_by" if signer else "approved_by"), name)])

    # ---- 본체 -------------------------------------------------------------
    def build(self):
        r, prof = self.rng, self.prof
        cur = wchoice(r, prof["currencies"])
        places = fmt.dec_places(cur)
        fx = D(str(fmt.FX[cur]))
        cur_disp = {"USD": ["USD", "USD", "US$"], "EUR": ["EUR", "EUR", "€"]}.get(cur, [cur])
        self.cur_f = F("currency", cur, disp=r.choice(cur_disp))
        num_style = r.choice(prof["num"])
        dfmt = r.choice(prof["dates"])
        money = lambda x: fmt.fmt_num(x, places, num_style)

        bcc = r.choice(prof["issuer"])
        vcc = r.choice([c for c in prof["vendors"] if c != bcc])
        buyer_co, vendor_co = self.company(bcc), self.company(vcc)
        abbr = "".join(w[0] for w in buyer_co["stem"].split())[:3].upper() + buyer_co["stem"][:2].upper()
        abbr = abbr[:4]

        issue = date(2023, 1, 1) + timedelta(days=r.randint(0, 1400))
        ctxp = dict(y=issue.year, y2=f"{issue.year % 100:02d}", m2=f"{issue.month:02d}", abbr=abbr)
        dd = lambda path, d: F(path, d.isoformat(), disp=fmt.fmt_date(d, dfmt))

        d = dict(title=r.choice(prof.get("labels", {}).get("title") or PR.LABELS["title"]))
        d["buyer"] = self.party(buyer_co, "issuer", with_tax=True)
        attn = self.person(vcc) if r.random() < 0.5 else None
        d["vendor"] = self.party(vendor_co, "vendor", with_tax=r.random() < 0.15, attn=attn)
        d["vendor_label"] = self.lab("vendor")

        # 납품처
        d["deliver_to"] = None
        if r.random() < prof["p_deliver_to"]:
            dco = dict(buyer_co)
            if r.random() < 0.5:
                dco = self.company(bcc)
                dco["name"] = dco["stem"] + " " + r.choice(["Logistics Center", "Warehouse", "Distribution Center"])
            else:
                city, pc, state = r.choice(buyer_co["C"]["cities"])
                dco.update(city=city, pc=pc, state=state, street=fill(r.choice(buyer_co["C"]["streets"]), r))
            d["deliver_to"] = self.party(dco, "deliver_to", with_contact=False)
            d["deliver_label"] = self.lab("deliver_to")

        # 헤더 칸
        hdr = [Row(self.lab("number"), [F("number", fill(r.choice(PO_NUMBER_PATTERNS), r, ctxp))]),
               Row(self.lab("issue_date"), [dd("issue_date", issue)])]
        if self.date_mix == "v2":
            self.date_plan = plan = wchoice(r, PR.DATE_V2_PLANS)
            if plan == "terms_lsd" and r.random() >= prof["p_trade"]:
                plan = self.date_plan = "hdr_lsd"            # 무역 조건 칸이 없는 문서
            lsd = issue + timedelta(days=r.randint(15, 90))
            pre = lambda: r.choice(["", "", "Not later than ", "On or before "])  # noqa: E731
            rows = []
            if plan in ("hdr_lsd", "hdr_both"):
                rows.append(Row(self.lab("lsd_v2"), [pre(), dd("trade.latest_shipment_date", lsd)]))
            if plan in ("hdr_del", "hdr_both"):
                dl = lsd + timedelta(days=r.randint(7, 45)) if plan == "hdr_both" else issue + timedelta(days=r.randint(20, 120))
                rows.append(Row(self.lab("delivery_v2"), [dd("delivery_date", dl)]))
            hdr += rows if r.random() < 0.6 else rows[::-1]
            self.v2_lsd = lsd if plan == "terms_lsd" else None
        elif r.random() < prof["p_delivery"]:
            hdr.append(Row(self.lab("delivery_date"), [dd("delivery_date", issue + timedelta(days=r.randint(20, 120)))]))
        if r.random() < 0.4:
            hdr.append(Row(self.lab("quotation"), [F("other_fields." + snake(self.L["quotation"]),
                                                    fill(r.choice(["Q-{d5}", "OFFER-{d5}", "PI-{y}-{d3}", "QT{d6}"]), r, ctxp))]))
        if r.random() < 0.15:
            hdr.append(Row(self.lab("contract"), [F("other_fields." + snake(self.L["contract"]), fill("SC{y}{d4}", r, ctxp))]))
        if r.random() < prof.get("p_vendor_no", 0):
            hdr.append(Row(self.lab("vendor_no"), [F("other_fields.account_number", fill("V{d5}", r))]))
        if r.random() < prof.get("p_iec", 0):
            hdr.append(Row(self.lab("iec"), [F("other_fields." + snake(self.L["iec"]), fill("{d10}", r))]))
        if r.random() < 0.15:
            hdr.append(Row(["Page"], ["1 of 1"]))

        # 품목
        cols = list(r.choice(prof["cols"]))
        n = r.randint(*prof["n_items"])
        cand = pools.split_list(pools.ITEMS, self.pool)
        chosen = r.sample(cand, min(n, len(cand)))
        doc_tax_pct = None
        if "tax" in cols or r.random() < prof["p_tax"]:
            doc_tax_pct = r.choice(PR.TAX_RATES[bcc])
        hs_style = r.choice(["as", "nodot", "dot00"])
        items, gross = [], D(0)
        for i, (desc, dets, units, pr, qr, hs) in enumerate(chosen):
            p = f"items[{i}]"
            # 단가는 첫 단위 기준 → 같은 계열(개수형) 단위만 바꿔 쓴다 (예: MT 단가에 BAGS가 붙지 않게)
            same = [u for u in units if u in EQUIV_UNITS] if units[0] in EQUIV_UNITS else [units[0]]
            unit = r.choice(same or [units[0]])
            qv = r.randint(*qr)
            qv = (qv // 100 * 100 or qv) if qv > 2000 else (qv // 10 * 10 or qv) if qv > 200 else qv
            if unit == "MT" and r.random() < 0.3:
                qv = D(str(round(r.uniform(*qr), 1)))
            price = fmt.q(D(str(round(r.uniform(*pr), 4))) * fx, places)
            if price <= 0:
                price = D(1).scaleb(-places)
            disc = D(0)
            it = dict(no=str(i + 1))
            if "disc" in cols:
                dp = r.choice(["0", "0", "5", "10", "2.5"])
                disc = D(dp) / 100
                it["disc"] = F(p + ".discount_rate", fmt.rate_gold(dp), disp=fmt.rate_disp(dp, num_style))
            if "tax" in cols:
                it["tax"] = F(p + ".tax_rate", fmt.rate_gold(doc_tax_pct), disp=fmt.rate_disp(doc_tax_pct, num_style))
            line = fmt.q(D(str(qv)) * price * (1 - disc), places)
            gross += line
            qgold = int(qv) if D(str(qv)) == D(str(qv)).to_integral_value() else float(qv)
            hsd = {"as": hs, "nodot": hs.replace(".", ""), "dot00": hs + ".00"}[hs_style]
            it.update(
                sku=F(p + ".sku", fill(r.choice(SKU_PATTERNS), r)),
                description=F(p + ".description", desc),
                details=F(p + ".details", r.choice(dets)) if dets and r.random() < 0.55 else None,
                hs=F(p + ".hs_code", hsd),
                origin=F(p + ".country_of_origin", r.choice(vendor_co["C"]["names"])),
                qty=F(p + ".quantity", qgold, disp=fmt.fmt_qty(qv, num_style)),
                unit=F(p + ".unit", unit),
                price=F(p + ".unit_price", fmt.gold_money(price, places), disp=money(price)),
                amount=F(p + ".line_total", fmt.gold_money(line, places), disp=money(line)),
            )
            items.append(it)
        d["lines"] = items
        d["cols"] = [dict(key=c, label=self.lab("col_" + c), align="r" if c in ("qty", "price", "amount", "disc", "tax") else "c" if c in ("no", "unit", "hs") else "l")
                     for c in cols]

        # 합계
        tot = []
        base = gross
        disc_amt = D(0)
        if r.random() < prof["p_disc"]:
            dp = r.choice(["2", "3", "5", "10"])
            disc_amt = fmt.q(gross * D(dp) / 100, places)
            base = gross - disc_amt
            tot.append(Row(self.lab("gross"), [F("totals.gross", fmt.gold_money(gross, places), disp=money(gross))]))
            ds = money(disc_amt)
            tot.append(Row(self.lab("discount") + [f" {fmt.rate_disp(dp, num_style)}" if r.random() < 0.8 else ""],
                           [F("totals.discount_total", fmt.gold_money(disc_amt, places),
                              disp=r.choice([ds, "-" + ds, "- " + ds, "(" + ds + ")"]))]))
        freight = D(0)
        if r.random() < prof["p_freight"]:
            freight = fmt.q(D(str(round(r.uniform(150, 2500), 2))) * fx, places)
        tax_amt = D(0)
        if doc_tax_pct:
            tax_amt = fmt.q(base * D(doc_tax_pct) / 100, places)
        if (freight or doc_tax_pct) and (disc_amt or r.random() < 0.85) or (disc_amt and r.random() < 0.5):
            tot.append(Row(self.lab("subtotal"), [F("totals.subtotal", fmt.gold_money(base, places), disp=money(base))]))
        if freight:
            tot.append(Row(self.lab("freight"), [F("totals.freight", fmt.gold_money(freight, places), disp=money(freight))]))
        if doc_tax_pct:
            tname = r.choice(PR.TAX_NAMES[bcc])
            g = fmt.gold_money(tax_amt, places)
            tot.append(Row([F("totals.taxes[0].label", tname), " ",
                            F("totals.taxes[0].rate", fmt.rate_gold(doc_tax_pct), disp=fmt.rate_disp(doc_tax_pct, num_style))],
                           [F("totals.taxes[0].amount", g, disp=money(tax_amt), links=[F("totals.tax_total", g, disp=money(tax_amt))])]))
        total = base + freight + tax_amt
        tot.append(Row(self.lab("total"), [F("totals.total", fmt.gold_money(total, places), disp=money(total))]))
        d["totals"] = tot

        # 조건 (무역 블록)
        terms = []
        pm, ptxt = r.choice(pools.PAYMENT_TERMS)
        pay_row = Row(self.lab("payment"), [F("payment_terms", ptxt, links=[F("trade.payment_method", pm)] if pm else [])])
        if r.random() < prof["p_trade"]:
            rule = wchoice(r, PR.INCOTERMS_W)
            pol = r.choice(vendor_co["C"]["ports"])
            pod = r.choice(buyer_co["C"]["ports"])
            if rule == "EXW" and r.random() < 0.6:
                place = vendor_co["city"]
            elif rule in ("DAP", "DDP") and r.random() < 0.5:
                place = (d["deliver_to"]["raw"]["city"] if d["deliver_to"] else buyer_co["city"])
            else:
                place = pol if rule in ("EXW", "FCA", "FOB") else pod
            inc = Row(self.lab("incoterms"), [F("trade.incoterms.rule", rule), " ", F("trade.incoterms.place", place)]
                      + ([r.choice([" (Incoterms® 2020)", ", Incoterms 2020"])] if r.random() < 0.3 else []))
            terms += [inc, pay_row] if r.random() < 0.7 else [pay_row, inc]
            if r.random() < 0.7:
                terms.append(Row(self.lab("pol"), [F("trade.port_of_loading", pol)]))
            if r.random() < 0.8:
                terms.append(Row(self.lab("pod"), [F("trade.port_of_discharge", pod)]))
            if self.date_mix == "v2":
                if self.v2_lsd:
                    terms.append(Row(self.lab("lsd"), [r.choice(["", "Not later than ", "On or before "]),
                                                       dd("trade.latest_shipment_date", self.v2_lsd)]))
            elif r.random() < 0.45:
                lsd = issue + timedelta(days=r.randint(15, 90))
                terms.append(Row(self.lab("lsd"), [r.choice(["", "Not later than ", "On or before "]), dd("trade.latest_shipment_date", lsd)]))
            for key, path, p_ in (("partial", "trade.partial_shipment", 0.35), ("transship", "trade.transshipment", 0.25)):
                if r.random() < p_:
                    v = r.choice(["allowed", "not_allowed"])
                    terms.append(Row(self.lab(key), [F(path, v, disp=r.choice(PR.PARTIAL_DISP[v]))]))
            if r.random() < (0.3 if rule in ("CIF", "CIP") else 0.1):
                terms.append(Row(self.lab("insurance"), [F("other_fields.insurance", r.choice(pools.INSURANCE))]))
            if r.random() < 0.2:
                # 정해 둔 키 (팀 확정 11-30): 라벨이 Shipping Mark / Marks 어느 쪽이든 shipping_marks
                terms.append(Row(self.lab("shipping_mark"), [F("other_fields.shipping_marks", f"{abbr} / {hdr[0].value[0].disp}")]))
            if r.random() < 0.2:
                # 정해 둔 키: 라벨이 Origin / Country of Origin 어느 쪽이든 country_of_origin (12-01 수정, 전에는 라벨대로 origin)
                terms.append(Row(self.lab("origin"), [F("other_fields.country_of_origin", vendor_co["country"])]))
            if r.random() < prof.get("p_docs", 0.1):
                terms.append(Row(self.lab("documents"), [F("other_fields.documents_required", r.choice(pools.DOCS_REQUIRED))]))
        else:
            terms.append(pay_row)
        if r.random() < 0.35:
            terms.append(Row(self.lab("carrier"), [F("carrier", r.choice(pools.CARRIERS))]))
        if r.random() < 0.4:
            terms.append(Row(self.lab("packing"), [F("other_fields.packing", r.choice(pools.PACKING))]))
        if r.random() < 0.2:
            terms.append(Row(self.lab("inspection"), [F("other_fields.inspection", r.choice(pools.INSPECTION))]))
        d["terms"] = terms

        # 은행
        d["bank"] = None
        if r.random() < prof["p_bank"]:
            lc = pm == "L/C" or "credit" in ptxt
            bco = buyer_co if lc else vendor_co
            bname, swift = r.choice(bco["C"]["banks"])
            rows = [Row(self.lab("bank_name"), [F("bank.bank_name", bname)])]
            if not lc:
                if r.random() < 0.6:
                    rows.append(Row(self.lab("account_name"), [F("bank.account_name", vendor_co["name"])]))
                ib = bco["C"].get("iban")
                if ib and r.random() < 0.8:
                    raw = ib[0] + fill("{d2}", r) + fill("{d%d}" % ib[1], r)
                    if ib[0] == "GB":
                        raw = "GB" + fill("{d2}{A4}{d14}", r)
                    disp = " ".join(raw[i:i + 4] for i in range(0, len(raw), 4)) if r.random() < 0.7 else raw
                    rows.append(Row(self.lab("iban"), [F("bank.iban", disp)]))
                else:
                    rows.append(Row(self.lab("account_number"), [F("bank.account_number", fill(bco["C"]["account"], r))]))
                if bco["C"].get("routing") and r.random() < 0.6:
                    rows.append(Row(self.lab("routing"), [F("bank.routing_number", fill(bco["C"]["routing"], r))]))
            rows.append(Row(self.lab("swift"), [F("bank.swift", swift + (r.choice(["XXX", ""]) if r.random() < 0.3 else ""))]))
            d["bank"] = dict(header=self.lab("bank_hdr") if not lc else ["Opening Bank"], rows=rows)

        # 문장류
        d["instructions"] = F("instructions", r.choice(pools.INSTRUCTIONS)) if r.random() < prof["p_instr"] else None
        d["notes"] = Row(self.lab("notes"), [F("notes", r.choice(pools.NOTES))]) if r.random() < prof["p_notes"] else None
        ot = []
        if r.random() < prof["p_words"]:
            ot.append(fmt.amount_words(total, cur, r))
        if r.random() < 0.15:
            ot.append(r.choice(["This is a computer-generated purchase order.", "E. & O.E.",
                                "All disputes subject to local jurisdiction only."]))
        d["other_text"] = [F(f"other_text[{i}]", t) for i, t in enumerate(ot)]

        # 서명
        appr = self.person(bcc)
        d["sign"] = dict(company=buyer_co["name"], cursive=appr, title=r.choice(TITLES),
                         approver=self._approver_row(appr) if r.random() < prof["p_appr"] else None,
                         stamp=r.random() < 0.5, stamp_text=r.choice(["APPROVED", "ORIGINAL", buyer_co["stem"].upper()]))
        d["requested"] = Row(self.lab("requested_by"), [F("requested_by", self.person(bcc))]) if r.random() < prof["p_req"] else None

        # 통화가 어디에도 인쇄되지 않으면 헤더에 넣는다
        if not self.cur_printed:
            hdr.append(Row(self.lab("currency"), [self.cur_f]))
        d["hdr"] = hdr
        d["cur"] = self.cur_f

        S = dict(font=r.choice(prof["fonts"]), fs=r.choice([10.5, 11, 11.5, 12]), accent=r.choice(PALETTE),
                 pad=r.choice([12, 14, 16]), line=r.choice(["#222", "#555", "#888"]))
        meta = dict(issuer_cc=bcc, vendor_cc=vcc, currency=cur, num_style=num_style, date_fmt=dfmt,
                    cols=cols, n_items=len(items), labels=dict(self.L), date_plan=self.date_plan)
        return d, S, meta


# ---- 정답 조립 -------------------------------------------------------------
def skeleton(n_items):
    party = lambda: {"name": None, "city": None, "country": None, "tax_id": None}
    return {
        "schema_version": "0.2", "doc_type": "purchase_order",
        "number": None, "issue_date": None, "delivery_date": None, "currency": None,
        "parties": {"issuer": party(), "vendor": party(), "deliver_to": {"name": None, "city": None, "country": None}},
        "items": [{k: None for k in ("sku", "description", "details", "quantity", "unit", "unit_price",
                                     "discount_rate", "tax_rate", "line_total", "hs_code", "country_of_origin")}
                  for _ in range(n_items)],
        "totals": {"gross": None, "discount_total": None, "subtotal": None, "freight": None, "taxes": [],
                   "tax_total": None, "total": None},
        "payment_terms": None, "instructions": None, "carrier": None, "requested_by": None,
        "bank": {"bank_name": None, "account_name": None, "account_number": None, "routing_number": None,
                 "iban": None, "swift": None},
        "notes": None,
        "trade": {"incoterms": {"rule": None, "place": None}, "payment_method": None, "port_of_loading": None,
                  "port_of_discharge": None, "latest_shipment_date": None, "partial_shipment": None,
                  "transshipment": None},
        "other_fields": {}, "other_text": [],
    }


_TOK = re.compile(r"[^.\[\]]+|\[\d+\]")


def set_path(obj, path, value):
    toks = _TOK.findall(path)
    cur = obj
    for i, t in enumerate(toks):
        last = i == len(toks) - 1
        if t.startswith("["):
            idx = int(t[1:-1])
            while len(cur) <= idx:
                cur.append({"label": None, "rate": None, "amount": None} if toks[i - 1] == "taxes" else None)
            if last:
                cur[idx] = value
            else:
                cur = cur[idx]
        else:
            if last:
                cur[t] = value
            else:
                cur = cur[t]


def _all_none(d):
    return all((_all_none(v) if isinstance(v, dict) else v is None) for v in d.values())


def assemble(printed, n_items):
    g = skeleton(n_items)
    for path, (gold, _disp) in printed.items():
        set_path(g, path, gold)
    if _all_none(g["parties"]["deliver_to"]):
        g["parties"]["deliver_to"] = None
    if _all_none(g["bank"]):
        g["bank"] = None
    if _all_none(g["trade"]):
        g["trade"] = None
    elif _all_none(g["trade"]["incoterms"]):
        g["trade"]["incoterms"] = None
    return g
