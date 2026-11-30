# 용어집 통합 빌드 검증 결과 (자동 생성)

`build_glossary.py`가 생성한 파일입니다. 수치는 빌드할 때마다 다시 계산됩니다.

## 1. 원천 파일

- core: glossary_core.yaml (59,391 bytes, md5 641808c8e8ac)
- schema_labels: schema_field_labels.yaml (9,993 bytes, md5 1938af0968fb)
- motie: motie_tradecommission_dict_20240831.csv (168,650 bytes, md5 63f9d272ff91)
- ksure: ksure_glossary_20200907.csv (1,212,185 bytes, md5 ecebb1f5e94b)
- kotra: kotra_intl_business_terms_20230101.hwp (293,888 bytes, md5 c3e95b30ad30)
- motie2013: motie_trade_policy_terms_2013.pdf (3,530,661 bytes, md5 e1fb7be42893)
- mofa: mofa_country_codes_20260715.csv (8,111 bytes, md5 a4567cdfd86f)
- kf: kf_country_codes_20241231.csv (9,151 bytes, md5 ad72a7f12909)
- gobiz: gobiz_currency_codes.csv (8,335 bytes, md5 bee5c464bf02)
- en16931: en16931_codelists_v18.xlsx (186,110 bytes, md5 ece149f03ee9)
- peppol: peppol_uncl4461.html (31,051 bytes, md5 fb7a7a3f9564)
- kcs_hs: kcs_hs_codes_2026.xlsx (1,419,595 bytes, md5 f547e69ab7ee)
- kotra_qa: kotra_trade_qa_20251113.csv (543,220 bytes, md5 9364f41d0ea2)
- corpus: tradepilot_ft_v2_corpus_terms.json (87,583 bytes, md5 a26820f82707)
- schema: schemas/common.schema.json (5,911 bytes, md5 d8d6e079cc6a)
- schema: schemas/invoice.schema.json (1,365 bytes, md5 009bc5a5f16b)
- schema: schemas/purchase_order.schema.json (1,377 bytes, md5 4094a66a3d30)

## 2. 핵심 용어집 (glossary_core.yaml)

- 항목 205개, 카테고리별 {'field_label': 52, 'payment_term': 12, 'payment_method': 16, 'bank': 7, 'tax_id': 9, 'unit': 7, 'note_phrase': 27, 'incoterms': 17, 'trade_payment': 16, 'trade_document': 14, 'transport': 28}
- 상태별 {'corpus': 94, 'trade': 106, 'deprecated': 5}

## 3. 무역위원회 단어사전

- 인코딩 utf-8-sig, 컬럼 ['순번', '약자', '단어', '영단어', '설명'], 행 457
- 순번 1~457, 누락 0개
- 컬럼 수 이상 행 0개
- 빈 값: 약자 2개
- 빈 값: 단어 39개
- 빈 값: 영단어 2개
- 약자 중복 3개 ['rta', 'tnc', ''], 한글 단어 중복 2개 ['', '지역무역협정']

## 4. 무역보험용어집

- 인코딩 cp949 (UTF-8 아님), 컬럼 ['순번', '용어명', '용어설명'], 행 2056
- 컬럼 수 이상 행 0개
- 표제어 완전 중복 1개 ['ECGD (영국수출보험청[英國輸出保險廳], Export Credits Guarantee Department)']
- 표제어 한자 병기 1341개 (제거), 설명에 HTML 엔티티 65개 (복원)
- 설명 길이 중앙값 279자, 최대 3522자, 20자 미만 8개
- 영문 키가 없는 항목 1956개 / 2056개 → 키워드 매칭 불가, ko·definition 참고용
- 한자 제거 후 한글 표제어 중복 1개 [None]

## 5. KOTRA 국제비즈니스 용어정리

- 파일 서명 d0cf11e0a1b11ae1 → HWP5(OLE) 바이너리, 확장자 .hwpx와 불일치
- 문단 2048개
- 목차 번호 603개, 본문 파싱 항목 602개
- 설명 비어 있는 항목 3개, 한글 용어 없는 항목 61개
- 한글 표제어 중복 124개 ['가격위험', '가격인하', '가격조건', '가격증감약관', '가격표', '가공무역', '가축약관', '가치장', '가트', '각서']
- 중복 원인: 같은 용어가 국문 섹션([가]~[하])과 영문 섹션([A]~[W])에 두 번 실림 → 두 항목 모두 보존, ko로 묶어 사용

## 6. 통상관련 용어집 (2013 PDF)

- 페이지 159쪽
- 색인 표제어: 국문 621개, 영문 656개
- 본문 파싱 항목 626개 (색인 대비 누락 9개 ['덤핑마진 산정방식', '공지예외적용기간', '아시아․태평양 경제사회 이사회', '우호․통상․항해조약', '실연자, 음반제작자 및 방송사업자의  보호를 위한 국제협약', '남미․카리브 연안 국가군', '온라인서비스제공자', '작업장에서의 기본원칙 및 권리에 관한 국제노동기구 선언'])

## 7. 국가 코드 (외교부 + 국제교류재단 + EN16931)

- 외교부 231개국 (utf-8-sig), 국제교류재단 196개국 (cp949), EN16931 251개 코드
- ISO2 기준 통합 255개, 한글명 없음 23개, 외교부·재단 한글명 불일치 14개 ["BA: 외교부 '보스니아헤르체고비나' / 재단 '보스니아·헤르체고비나'", "CF: 외교부 '중앙아프리카' / 재단 '중앙아프리카공화국'", "CG: 외교부 '콩고' / 재단 '콩고공화국'", "ER: 외교부 '에리트레아' / 재단 '에리트리아'", "FM: 외교부 '마이크로네시아연방' / 재단 '미크로네시아'", "KG: 외교부 '키르기즈공화국' / 재단 '키르기스스탄'"]
- 문서 데이터 국가 표기 31종 중 매핑 실패 0종 []

## 8. 통화 코드 (고비즈 + EN16931)

- 고비즈 통화 216행 (utf-8-sig), 컬럼 ['통화코드', '통화한글명', '통화영문명', '사용여부']
- 통화코드 중복 0개 [], 사용여부 Y 2개, '통화한글명'이 실제로는 영문인 행 8개
- EN16931(ISO 4217 현행) 178개 대비 고비즈에만 있는 코드 66개 (폐지 통화 가능) ['ADP', 'AFA', 'ANG', 'AOK', 'ARA', 'ATS', 'AZM', 'BEF', 'BGL', 'BGN', 'BRC', 'BUK']
- 문서 데이터 통화: USD→미국 달러, GBP→영국 파운드

## 9. EN16931 코드 목록

- 시트 20개: ['Index', 'Country', 'Currency', 'ICD', '1001', '1153', 'VAT ID', 'FISCAL ID', 'VAT CAT', 'Time', 'Text', 'Payment', '5305', 'Allowance', 'Item', 'Charge', 'MIME', 'EAS', 'VATEX', 'Unit']
- Payment (payment_means_code): 84개, 코드 중복 0개, 이름 없음 0개
- 1001 (document_type_code): 62개, 코드 중복 0개, 이름 없음 0개
- 5305 (vat_category_code): 9개, 코드 중복 0개, 이름 없음 0개
- Allowance (allowance_reason_code): 19개, 코드 중복 0개, 이름 없음 0개
- Charge (charge_reason_code): 178개, 코드 중복 0개, 이름 없음 0개
- VATEX (vat_exemption_code): 106개, 코드 중복 0개, 이름 없음 0개
- Text (text_subject_code): 401개, 코드 중복 0개, 이름 없음 0개
- 1153 (reference_qualifier_code): 818개, 코드 중복 0개, 이름 없음 0개
- Item (item_id_scheme_code): 185개, 코드 중복 0개, 이름 없음 0개
- Unit (unit_code): 2162개, 코드 중복 0개, 이름 없음 0개
- ICD (identifier_scheme_code): 246개, 코드 중복 0개, 이름 없음 0개
- EAS (electronic_address_scheme): 103개, 코드 중복 0개, 이름 없음 0개
- UNCL4461 결제수단: EN16931 84개 / Peppol 84개, 한쪽에만 있음 []

## 10. 관세청 HS부호

- 컬럼 20개 ['HS부호', '적용시작일자', '적용종료일자', '한글품목명', '영문품목명', 'HS부호내용']…, 행 12469
- 코드 길이 분포 {7: 52, 8: 918, 9: 172, 10: 11327}: 10자리 11327개(실제 신고 코드) + 7~9자리 1142개(하위 코드를 묶는 중간 분류 제목). 하위 10자리가 없는 중간 코드 0개
- 주의: 짧은 코드는 앞자리 0 손실이 아님 (예: 01029090 '기타' 아래에 0102909010 '젖소'). 0으로 채우면 안 됨
- 코드 중복 0개, 한글품목명 빈 값 0개, 영문품목명 빈 값 0개
- 한글품목명이 '기타'로 시작하는 행 3174개 → 단독으로는 뜻이 없어 상위 분류 이름을 context로 붙임
- '기타' 중 상위·형제 분류에도 '기타'만 있어 문맥을 붙일 수 없는 행은 context_ko=null
- 적용종료일자 분포 {'2026-12-31': 12469} → 연 1회 갱신 필요

## 11. KOTRA 무역투자 질의응답

- KOTRA 질의응답 291건 (cp949), 컬럼 ['질의', '답변', '답변 유형', '질의 목적', '국가', '추천 질의', '질의일자']
- 질의·답변 빈 값 0건, 질의 중복 0건, 유형 {'Information Retrieval': 286, 'Document Creation': 5}
- 질의 목적 상위 [('Trade Export Information', 123), ('Overseas Certification Information', 76), ('Trade/Regulation', 52), ('Trend', 25), ('Economy/Trade', 15)]
- 질의일자 [('2025-01', 22), ('2025-02', 32), ('2025-03', 83), ('2025-04', 35), ('2025-05', 32), ('2025-06', 43), ('2025-07', 44)]

## 12. 통합 결과

- motie: 457개, tier {'low': 258, 'reference': 199}, match_ok 183개, 분류 {'customs': 87, 'general': 75, 'intl_org_agreement': 71, 'finance': 53, 'insurance': 46, 'trade_payment': 37, 'trade_remedy': 30, 'contract': 22, 'transport': 14, 'trade_document': 12, 'legal': 7, 'incoterms': 3}
- ksure: 2056개, tier {'low': 1149, 'reference': 907}, match_ok 43개, 분류 {'finance': 460, 'general': 404, 'trade_payment': 283, 'insurance': 250, 'trade_document': 139, 'transport': 135, 'contract': 119, 'customs': 80, 'intl_org_agreement': 78, 'legal': 66, 'trade_remedy': 22, 'incoterms': 20}
- kotra: 602개, tier {'low': 344, 'reference': 258}, match_ok 131개, 분류 {'transport': 112, 'general': 94, 'contract': 87, 'finance': 64, 'intl_org_agreement': 64, 'trade_payment': 49, 'customs': 34, 'legal': 33, 'trade_document': 30, 'insurance': 19, 'incoterms': 14, 'trade_remedy': 2}
- motie2013: 626개, tier {'reference': 231, 'low': 395}, match_ok 202개, 분류 {'customs': 184, 'general': 153, 'intl_org_agreement': 151, 'trade_remedy': 38, 'finance': 31, 'transport': 22, 'insurance': 14, 'contract': 13, 'legal': 9, 'trade_payment': 5, 'trade_document': 5, 'incoterms': 1}
- glossary_all 항목 8894개, id 중복 0개 []
- tier별 {'core': 281, 'low': 2146, 'reference': 1595, 'code_table': 4872}
- 키워드 매칭 사용(match_ok) 1019개
- 품질 플래그 {'no_korean_name': 4418, 'no_english_key': 2201, 'long_definition': 1162, 'dated_2013': 626, 'single_common_word': 203, 'no_korean_term': 126, 'not_in_iso4217_current': 66, 'short_acronym': 55, 'outdated_incoterms': 4, 'empty_definition': 3, 'no_latin': 2}

## 13. 출처 간 번역 일관성

- 같은 영문 키에 한국어가 2개 이상인 경우 74개 (출처 간 번역 불일치)
  - 'beneficiary': 수취인(core) / 보험금수익자(motie) / 수익자(kotra)  → 핵심 용어집 채택: 수취인
  - 'free on board': 본선인도(FOB)(core) / 본선인도조건(motie) / 본선인도가격(kotra)  → 핵심 용어집 채택: 본선인도(FOB)
  - 'd/p': 지급인도조건(D/P)(core) / 지급도(motie) / 지급인도(kotra)  → 핵심 용어집 채택: 지급인도조건(D/P)
  - 'documents against payment': 지급인도조건(D/P)(core) / 지급도(motie) / 지급인도(kotra)  → 핵심 용어집 채택: 지급인도조건(D/P)
  - 'd/a': 인수인도조건(D/A)(core) / 인수도(ksure,motie) / 인수도조건(kotra)  → 핵심 용어집 채택: 인수인도조건(D/A)
  - 'documents against acceptance': 인수인도조건(D/A)(core) / 인수도(motie) / 인수도조건(kotra)  → 핵심 용어집 채택: 인수인도조건(D/A)
  - 'terms of payment': 결제 조건(core) / 결제조건(kotra)  → 핵심 용어집 채택: 결제 조건
  - 'quotation': 견적서(core) / 견적(kotra)  → 핵심 용어집 채택: 견적서
  - 'telegraphic transfer': 전신환 송금(T/T)(core) / 전신환(motie)  → 핵심 용어집 채택: 전신환 송금(T/T)
  - 'guarantee': 품질 보증(core) / 보증(motie)  → 핵심 용어집 채택: 품질 보증
  - 'fas': 선측인도(FAS)(core) / 선측인도조건(ksure)  → 핵심 용어집 채택: 선측인도(FAS)
  - 'fob': 본선인도(FOB)(core) / 본선인도조건(motie)  → 핵심 용어집 채택: 본선인도(FOB)
  - 'cif': 운임·보험료포함인도(CIF)(core) / 운임, 보험료 포함가격(motie)  → 핵심 용어집 채택: 운임·보험료포함인도(CIF)
  - 'cost, insurance and freight': 운임·보험료포함인도(CIF)(core) / 운임, 보험료 포함가격(motie)  → 핵심 용어집 채택: 운임·보험료포함인도(CIF)
  - 'des': 착선인도(DES, 구 조건)(core) / 착선인도가격(ksure)  → 핵심 용어집 채택: 착선인도(DES, 구 조건)
  - 'l/c': 신용장(L/C)(core) / 신용장(ksure,motie)  → 핵심 용어집 채택: 신용장(L/C)
  - 'letter of credit': 신용장(L/C)(core) / 신용장(motie)  → 핵심 용어집 채택: 신용장(L/C)
  - 'documentary credit': 신용장(L/C)(core) / 화환신용장(kotra)  → 핵심 용어집 채택: 신용장(L/C)
  - 'at sight l/c': 일람불(일람출급)(core) / 일람불신용장(motie)  → 핵심 용어집 채택: 일람불(일람출급)
  - 'usance l/c': 기한부(유전스)(core) / 기한부신용장(motie)  → 핵심 용어집 채택: 기한부(유전스)
  - 'stand-by l/c': 보증신용장(core) / 스탠드바이신용장(motie)  → 핵심 용어집 채택: 보증신용장
  - 'cad': 서류상환지급(CAD)(core) / 선적서류교환도조건(motie)  → 핵심 용어집 채택: 서류상환지급(CAD)
  - 'cash against documents': 서류상환지급(CAD)(core) / 선적서류교환도조건(motie)  → 핵심 용어집 채택: 서류상환지급(CAD)
  - 'negotiation': 매입(네고)(core) / 선적서류 매입(motie)  → 핵심 용어집 채택: 매입(네고)
  - 'nego': 매입(네고)(core) / 선적서류 매입(motie)  → 핵심 용어집 채택: 매입(네고)

## 14. 문서 데이터 대비 적중률 (tradepilot_ft_v2, 스키마 칸별)

- `payment_terms` (결제조건): 문장 5종 중 이 칸에 허용된 핵심 용어 매칭 5종 (등장 빈도 가중 100.0%)
- `payment_instructions` (결제 안내): 문장 11종 중 이 칸에 허용된 핵심 용어 매칭 11종 (등장 빈도 가중 100.0%)
  - 칸 제한(fields)으로 걸러진 매칭: lbl_paid_stamp 668회, lbl_date 91회
- `notes` (비고): 문장 100종 중 이 칸에 허용된 핵심 용어 매칭 70종 (등장 빈도 가중 73.5%), 미매칭 ['Annual maintenance kits included with full sets.', 'Clean your bike after each ride, lubricate the chain, and check tire pressure regularly.', 'Keep your bike clean, lubricate the chain regularly, and store it indoors to prolong its life.', 'Regular maintenance advised: check tyre pressure and bolt tightness monthly.', 'Adjustment services compatible with most bike frames.', 'Thank you for choosing Delta Sports; we value your business and trust.']
  - 칸 제한(fields)으로 걸러진 매칭: lbl_due_date 261회
- `instructions` (발주서 요청 사항): 문장 1종 중 이 칸에 허용된 핵심 용어 매칭 1종 (등장 빈도 가중 100.0%)
- 전체(빈도 가중) 칸별 핵심 용어 매칭 96.1%
- 빈도 1,000 이상 라벨·문구 90종 중 미매칭 37종: Bank: Northern Trust Bank(1807), Union Foods Corp.(1600), GM(1589), SP(1522), Iris Distribution Inc.(1468), ID(1468), www.irisdistribution.com(1468), JM(1448), Juniper Merchants Inc.(1448), your customers(1448), Federal Shipping(1357), Bank: First Commerce Bank(1344), United Package(1334), Speedy Express(1309), RequestedCarrier(1299), QF(1172), Quarry Foods PLC(1172), www.unionfoods.com(1103), Iris Wheelworks LLC(1071), www.iriswheelworks.com(1071), IW(1071), all.(1071), Delta Sports & Co. Ltd(1056), www.deltasports.co.uk(1056), DS(1056), Boreal Components Co.(1055), Components.(1055), BC(1055), VO(1054), Vantage Outdoor Corp.(1054)
- 참고 용어집(match_ok) 키가 문서 데이터에서 걸린 경우 0종 (오매칭 후보 포함):

## 15. 추출 JSON 스키마(v0.1) 정합성

- 스키마 v0.1 칸 75개 (송장 63, 발주서 58), enum 칸 ['doc_type', 'invoice_kind', 'trade.incoterms.rule', 'trade.partial_shipment', 'trade.transshipment']
- 칸 이름 번역표 63칸: 스키마에 있는데 번역표에 없는 칸 0개 [], 번역표에만 있는 칸 0개 []
- 문서 종류 표시 불일치 0개 []
- enum `doc_type` 2개 값: 번역 누락 [], 스키마에 없는 값 []
- enum `invoice_kind` 2개 값: 번역 누락 [], 스키마에 없는 값 []
- enum `trade.incoterms.rule` 11개 값: 번역 누락 [], 스키마에 없는 값 []
- enum `trade.partial_shipment` 2개 값: 번역 누락 [], 스키마에 없는 값 []
- enum `trade.transshipment` 2개 값: 번역 누락 [], 스키마에 없는 값 []
- 번역표가 가리키는 핵심 용어 id 중 없는 것 0개 []
- 핵심 용어 fields 경로 오류 0개 [], schema_field/schema_value 오류 0개 []
- 칸 이름(field_label) 52개 중 스키마 칸 연결 52개, other_fields 키로 가는 라벨 17개
- 인코텀즈 enum 11개 모두 핵심 용어와 1:1 연결. 구 조건 5개(inco_dat_old, inco_ddu_old, inco_des_old, inco_deq_old, inco_daf_old)는 enum 밖 → 경고용

## 16. 스키마 v0.1 검토 사항 (W-02 참고)

- 송장 계좌번호: gold 키는 `bank.account`(2,536건)인데 변환기는 `bank.get("account_number")`를 읽어 bank.account_number가 항상 null이 됨 → tools/gold_to_schema.py 수정 필요 (담당: 이규남)
- 라우팅 번호: gold `bank.routing` 송장 2,536건·발주서 1,012건 인쇄, 스키마 bank에 칸이 없고 변환기도 버림 → bank.routing 칸 추가 또는 other_fields.routing 제안
- 발주서 은행 정보: 발주서 2,530건에 은행명이 인쇄돼 있으나 스키마 bank가 송장 전용이라 버려짐 → 발주서에도 bank 허용할지 W-02에서 결정
- 주문일: 송장 6,654건에 인쇄(gold `dates.order_date`), 변환기가 버림 → other_fields.order_date 제안
- 품목 상세 설명: 송장 8,278개 품목 줄에 인쇄(gold `items[].extra.details`), 변환기가 버림 → items[].description에 붙이거나 other_text 제안
- other_fields로 가는 gold refs 키 ['account_number', 'customer_id', 'order_id', 'po_number', 'salesperson'] 중 번역표(other_fields_keys)에 없는 키 []
