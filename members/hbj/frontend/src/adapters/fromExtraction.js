/* 추출 JSON(스키마 v0.2) → 화면 데이터의 뼈대 (칸 배치)
 *
 * - 칸 이름(f)은 스키마 경로를 그대로 쓴다 (예: "totals.total", "bank.iban", "parties.issuer").
 *   백엔드 결과의 fields[].path · issues[].fields · checklist[].source_fields 와 같은 이름이라 그대로 이어진다.
 * - 이 단계는 영문 원본 값만 채운다. 한국어 값·검산·용어·해설·할 일은 fromResult.js 가 얹는다.
 * - 화면에 보이지 않는 스키마 칸은 unshown 으로 돌려준다 (스키마 대조용, scripts/check_adapter.mjs).
 *
 * React와 Node(검사 스크립트) 둘 다에서 쓰도록 순수 함수로만 썼다.
 */

/* 코드표가 없을 때 쓰는 이름 (백엔드 결과에 한국어 값이 있으면 그걸 씀) */
export const CURRENCY_KO = { GBP: "영국 파운드", EUR: "유로", USD: "미국 달러", KRW: "원", JPY: "엔", CNY: "위안", CHF: "스위스 프랑", CAD: "캐나다 달러", AUD: "호주 달러" };
export const COUNTRY_KO = {
  "United Kingdom": "영국", UK: "영국", England: "영국", Germany: "독일", France: "프랑스", "United States": "미국", USA: "미국",
  "Republic of Korea": "대한민국", "South Korea": "대한민국", Korea: "대한민국", Japan: "일본", China: "중국", Italy: "이탈리아",
  Spain: "스페인", Netherlands: "네덜란드", Canada: "캐나다", Australia: "호주"
};

/* ---------- 형식 바꾸기 ---------- */
export const fmtMoney = (s) => {
  if (s == null || s === "") return null;
  const n = Number(s);
  return Number.isFinite(n) ? n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : String(s);
};
export const fmtDate = (s) => (s && /^\d{4}-\d{2}-\d{2}$/.test(s) ? s.replace(/-/g, ".") : s ?? null);
export const fmtRate = (s) => {
  if (s == null || s === "") return null;
  const n = Number(s);
  if (!Number.isFinite(n) || n === 0) return null;
  return `${+(n * 100).toFixed(4)}%`;
};
export const countryKo = (c) => (c ? COUNTRY_KO[c] || c : null);
const placeOf = (p) => (p ? [countryKo(p.country), p.city].filter(Boolean).join(" · ") || null : null);
const nonEmpty = (v) => v != null && v !== "" && !(Array.isArray(v) && !v.length);

/* 지급 안내 글에 결제 방식이 적혀 있는지 */
const PAY_METHOD_RE = /method|transfer|wire|remit|T\/T|telegraphic|SWIFT|cheque|check|L\/C|letter of credit|D\/P|D\/A|cash|card|paypal|이체|송금|신용장/i;

/* ---------- 칸 하나 ---------- */
function row(f, l, v, extra = {}) {
  return { f, l, v: nonEmpty(v) ? String(v) : null, raw: nonEmpty(v) ? String(v) : null, ...extra };
}
function partyRow(f, l, p) {
  return row(f, l, p && p.name, { r: placeOf(p), party: p || null });
}

/* ---------- 본체 ---------- */
export function fromExtraction(x, { fileName = "" } = {}) {
  const isPO = x.doc_type === "purchase_order";
  const P = x.parties || {};
  const t = x.totals || {};
  const tr = x.trade || {};
  const inc = tr.incoterms || null;
  const bank = x.bank || {};
  const cur = x.currency || null;

  const docKind = isPO ? "발주서" : x.invoice_kind === "proforma" ? "견적 송장" : x.invoice_kind === "commercial" ? "상업 송장" : "송장";
  const incoText = inc && (inc.rule || inc.place) ? [inc.rule, inc.place].filter(Boolean).join(" ") : null;

  const docInfo = { title: "문서 정보", rows: [
    row("number", isPO ? "발주 번호" : "송장 번호", x.number),
    row("issue_date", "발행일", fmtDate(x.issue_date), { date: true }),
    row("currency", "통화", cur ? CURRENCY_KO[cur] || cur : null, { r: cur }),
    row(isPO ? "doc_type" : "invoice_kind", "문서 종류", docKind)
  ]};

  const parties = { title: "당사자", cols: 3, rows: isPO
    ? [partyRow("parties.issuer", "발주처", P.issuer), partyRow("parties.vendor", "공급사", P.vendor), partyRow("parties.deliver_to", "납품처", P.deliver_to)]
    : [partyRow("parties.issuer", "발행사", P.issuer), partyRow("parties.bill_to", "청구처", P.bill_to), partyRow("parties.ship_to", "배송지", P.ship_to)] };

  /* 계좌: IBAN 방식(유럽)과 계좌번호·라우팅 방식(미국)을 둘 다 받는다. 인쇄된 것만 보인다 */
  const bankRows = [
    row("bank.bank_name", "받는 은행", bank.bank_name),
    row("bank.account_name", "예금주", bank.account_name),
    row("bank.iban", "IBAN", bank.iban, { mono: true }),
    row("bank.account_number", "계좌 번호", bank.account_number, { mono: true }),
    row("bank.routing_number", "라우팅 번호", bank.routing_number, { mono: true }),
    row("bank.swift", "SWIFT", bank.swift, { mono: true })
  ].filter((r) => r.v != null || ["bank.bank_name", "bank.iban", "bank.swift"].includes(r.f));

  const pay = isPO
    ? { title: "선적·결제 조건", route: true, rows: [
        row("trade.latest_shipment_date", "최종 선적일", fmtDate(tr.latest_shipment_date), { date: true }),
        row("delivery_date", "납기일", fmtDate(x.delivery_date), { date: true }),
        row("trade.incoterms", "인도 조건", incoText),
        row("carrier", "운송사", x.carrier),
        row("payment_terms", "결제 조건", x.payment_terms),
        row("trade.payment_method", "결제 방식", tr.payment_method),
        ...(x.bank ? bankRows : [])
      ]}
    : { title: "결제·인도 조건", rows: [
        row("due_date", "결제 기한", fmtDate(x.due_date), { date: true }),
        row("payment_terms", "결제 조건", x.payment_terms),
        // 결제 방식 칸이 비어 있어도 지급 안내 글에 방식이 적혀 있으면 "문서에 없음"을 띄우지 않는다 (12.03 통합화면 8번)
        ...(!nonEmpty(tr.payment_method) && PAY_METHOD_RE.test(String(x.payment_instructions || "")) ? [] : [row("trade.payment_method", "결제 방식", tr.payment_method)]),
        ...(nonEmpty(x.payment_instructions) ? [row("payment_instructions", "지급 안내", x.payment_instructions)] : []),
        ...bankRows,
        row("trade.incoterms", "인도 조건", incoText)
      ]};

  const notes = { title: "전달 사항", rows: isPO   // 12-09: 칸 이름(요청 사항·비고)과 겹치지 않게
    ? [row("instructions", "요청 사항", x.instructions), ...(nonEmpty(x.notes) ? [row("notes", "비고", x.notes)] : []), ...(nonEmpty(x.requested_by) ? [row("requested_by", "요청자", x.requested_by)] : [])]
    : [row("notes", "비고", x.notes)] };

  /* 스키마에 없는 '이름: 값' 칸: 있으면 따로 묶어서 보여 준다 */
  const of = x.other_fields || {};
  const OTHER_KO = { customer_id: "고객 번호", order_id: "주문 번호", order_date: "주문일", po_number: "발주 번호", salesperson: "영업 담당", account_number: "거래처 번호", approved_by: "승인자" };
  const others = Object.keys(of).length ? [{ title: "그 밖의 항목", rows: Object.entries(of).map(([k, v]) => row("other_fields." + k, OTHER_KO[k] || k, v)) }] : [];
  /* 무역 조건 중 값이 있을 때만 보이는 칸 */
  const tradeExtra = [
    nonEmpty(tr.partial_shipment) && row("trade.partial_shipment", "분할 선적", tr.partial_shipment === true ? "허용" : tr.partial_shipment === false ? "불가" : tr.partial_shipment),
    nonEmpty(tr.transshipment) && row("trade.transshipment", "환적", tr.transshipment === true ? "허용" : tr.transshipment === false ? "불가" : tr.transshipment),
    !isPO && nonEmpty(tr.port_of_loading) && row("trade.port_of_loading", "선적항", tr.port_of_loading),
    !isPO && nonEmpty(tr.port_of_discharge) && row("trade.port_of_discharge", "도착항", tr.port_of_discharge),
    !isPO && nonEmpty(tr.latest_shipment_date) && row("trade.latest_shipment_date", "최종 선적일", fmtDate(tr.latest_shipment_date), { date: true })
  ].filter(Boolean);
  if (tradeExtra.length) pay.rows.push(...tradeExtra);
  const otherText = nonEmpty(x.other_text) ? [{ title: "그 밖의 글", rows: x.other_text.map((s, i) => row(`other_text[${i}]`, `글 ${i + 1}`, s)) }] : [];

  const items = (x.items || []).map((it, i) => ({
    f: `items[${i}]`, code: it.sku ?? "", raw: it.description ?? "", details: it.details || null,
    ko: null, src: "raw", why: null,
    qty: it.quantity, unit: it.unit || "", price: it.unit_price == null ? null : Number(it.unit_price),
    disc: fmtRate(it.discount_rate), tax: fmtRate(it.tax_rate),
    total: it.line_total == null ? null : Number(it.line_total),
    hs: it.hs_code || null, origin: it.country_of_origin || null
  }));

  const taxes = Array.isArray(t.taxes) ? t.taxes : [];
  const taxLabel = (tx) => `세금${tx && tx.label ? ` (${tx.label})` : ""}${tx && tx.rate ? ` ${fmtRate(tx.rate)}` : ""}`;
  const taxRows = taxes.length > 1
    ? taxes.map((tx, i) => row(`totals.taxes[${i}].amount`, taxLabel(tx), fmtMoney(tx.amount), { taxLabel: tx.label || null, taxPath: `totals.taxes[${i}].label` }))
    : [row("totals.tax_total", taxLabel(taxes[0]), fmtMoney(t.tax_total ?? (taxes[0] && taxes[0].amount)), { taxLabel: (taxes[0] && taxes[0].label) || null, taxPath: "totals.taxes[0].label" })];
  const hasDisc = nonEmpty(t.discount_total) && Number(t.discount_total) !== 0;
  const totals = [
    ...(hasDisc ? [row("totals.gross", "소계 (할인 전)", fmtMoney(t.gross)), row("totals.discount_total", "할인", "−" + fmtMoney(t.discount_total))] : []),
    row("totals.subtotal", hasDisc ? "소계 (할인 후)" : "소계", fmtMoney(t.subtotal)),
    row("totals.freight", "운송비", fmtMoney(t.freight)),
    ...taxRows,
    { ...row("totals.total", isPO ? "발주 총액" : "총액", fmtMoney(t.total)), total: true }
  ].filter((r) => r.v != null || ["totals.subtotal", "totals.total"].includes(r.f));

  const from = P.issuer;
  const to = isPO ? P.vendor : P.bill_to;
  const keyDate = isPO ? (tr.latest_shipment_date ? ["최종 선적일", tr.latest_shipment_date] : ["납기일", x.delivery_date]) : ["결제 기한", x.due_date];

  const view = {
    kind: isPO ? "po" : "invoice",
    file: fileName,
    docBadge: docKind,
    currency: cur,
    groups: [docInfo, parties, pay, notes, ...others, ...otherText],
    items,
    totals,
    route: isPO && (tr.port_of_loading || tr.port_of_discharge) ? { from: tr.port_of_loading, to: tr.port_of_discharge, mark: inc && inc.rule } : null,
    summary: {
      total: t.total == null ? null : Number(t.total),
      key: { label: keyDate[0], value: fmtDate(keyDate[1]), dday: null },
      from: from ? { name: from.name, c: placeOf(from), role: "보낸 곳" } : null,
      to: to ? { name: to.name, c: placeOf(to), role: "받는 곳" } : null
    },
    /* 아래는 백엔드 결과(fromResult)에서 채움 */
    issues: [], explain: [], terms: {}, checklist: []
  };
  return { view, unshown: unshownPaths(x) };
}

/* 값이 있는데 화면 어디에도 안 나오는 스키마 칸 */
function unshownPaths(x) {
  const shownTop = new Set(["schema_version", "doc_type", "invoice_kind", "number", "issue_date", "currency", "parties", "items", "totals",
    "due_date", "payment_terms", "payment_instructions", "bank", "notes", "trade", "other_fields", "other_text", "delivery_date", "instructions", "carrier", "requested_by"]);
  return Object.entries(x).filter(([k, v]) => !shownTop.has(k) && nonEmpty(v)).map(([k]) => k);
}
