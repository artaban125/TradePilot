# 합성 발주서(PO) 생성기 — synth_po

스키마 v0.2 정답이 붙은 **무역 발주서** 이미지를 코드로 만든다(VLM 사용 안 함).
학습·평가용 VLM 데이터에 없던 **무역 칸**(인코텀즈·결제 방식·선적항·도착항·선적 기한·분할선적·환적)을 채우는 것이 목적이다.

- 작성: 이규남 · 2026-11-30
- 참고: 팀원 PO 샘플(양식 10종 × 3건) 검토 결과를 반영해 새로 작성

## 1. 핵심 원칙

| 원칙 | 구현 |
| --- | --- |
| **인쇄된 칸만 정답** | 값은 `F(경로, 정답, 인쇄문자열)`로 템플릿에 넘기고, 템플릿이 `P()`로 인쇄할 때만 정답에 기록한다. 인쇄되지 않은 칸은 구조적으로 `null`이 된다 ("인쇄 안 된 0.00" 문제가 생길 수 없음) |
| **정답 = 표준형, 이미지 = 다양한 표기** | 금액 `1.234,56`/`1,23,456.78` → `"1234.56"`, 날짜 `21.02.2025`/`2024年7月18日` → `"2025-02-21"`, 비율 `8.25%` → `"0.0825"` (인쇄 자릿수 유지) |
| **검산이 맞음** | 수량 × 단가 × (1-할인) = 금액, 소계·할인·운임·세금·합계 모두 일치 (해설·검산 시연에도 사용 가능) |
| **양식 단위 분할** | 기본 평가 전용 양식: `P03_grid_form`, `P07_jp_simple` (학습에 안 씀) |
| **값 목록 분리** | 회사 어간·품목·사람 이름을 해시로 학습용/평가용으로 나눔. 평가 문서에는 학습에 없던 값만 나온다 |
| **자동 검사** | 문서마다 ① 1쪽인지 ② 스키마 ③ 검산 ④ 정답의 모든 인쇄 문자열이 PDF 글자 레이어에 있는지 확인. 실패하면 다른 seed로 최대 4번 다시 만든다 |
| **재현 가능** | `--seed`와 양식·번호로 문서별 seed가 정해진다. 같은 명령이면 같은 데이터 |

## 2. 양식 8종

| ID | 발행국 | 특징 |
| --- | --- | --- |
| P01_kr_classic | 한국 | 가운데 정렬 레터헤드, 격자 표, 합계가 표 안, 조건 표, 금액 영문 표기 |
| P02_us_erp | 미국 | ERP 스타일, 색 머리글, 품목 코드·할인·세금 열, 판매세·운임 |
| **P03_grid_form** (평가) | 싱가포르·영국 등 | UN 서식처럼 칸마다 작은 라벨이 붙은 격자 양식 |
| P04_vn_letter | 베트남 | 편지형("Dear Sir/Madam"), `*라벨: 값` 조건, 양측 서명·원형 도장 |
| P05_de_bilingual | 독일 | 독/영 이중 라벨, 독일식 숫자(1.234,56), 창봉투 주소, 하단 은행 정보 |
| P06_in_import | 인도 | 수입 PO, 인도식 숫자(1,23,456.78), IEC, 번호 매긴 조건, 원산지 열 |
| **P07_jp_simple** (평가) | 일본 | 간결한 일본식, `注文書`, 날짜 2024/07/18·2024年7月18日, 인감 |
| P08_ae_lpo | UAE | LPO, 색 띠 머리글, TRN, 아랍어 문구, 할인 |

라벨은 양식마다 후보 중에서 고른다(예: `Terms of Delivery`/`Price Basis`/`Incoterms`, `Port of Loading`/`Shipment From`).
글꼴·크기·색·여백도 문서마다 바뀐다.

## 3. 실행

필요: Python 3.10+, `jinja2`, `pymupdf`, `pillow`, `numpy`, Chrome/Chromium(또는 Edge).
스키마 검사에는 `jsonschema`(없으면 경고만 내고 건너뜀).

```bash
cd members/knlee/synth_po
python generate.py --out <출력폴더> --per-template 100 --workers 6
# 일부 양식만
python generate.py --out out_test --per-template 2 --templates P01_kr_classic,P05_de_bilingual
# 만든 뒤 다시 검사
python check.py <출력폴더>
```

| 옵션 | 기본값 | 설명 |
| --- | --- | --- |
| `--per-template` | 10 | 양식당 문서 수 |
| `--eval-templates` | P03_grid_form,P07_jp_simple | 평가 전용 양식 |
| `--dev-ratio` | 0.1 | 학습 양식 안에서 dev로 뗄 비율 |
| `--render-mix` | clean:0.3,scan:0.45,photo:0.25 | 추가 이미지 종류 비율 |
| `--seed` | 42 | 전체 seed |
| `--workers` | 4 | 동시에 띄울 Chrome 수 |

- Chrome 경로를 못 찾으면 `CHROME_PATH` 환경변수로 지정한다.
- 리눅스 서버에서는 Chromium과 글꼴(`fonts-noto-cjk`, `fonts-liberation`, `fonts-dejavu`)이 필요하다. 없으면 일본어·한국어 글자가 깨져서 인쇄 검사에서 걸러진다.
- 속도: 노트북(Windows)에서 160건 약 40초.

## 4. 출력

문서마다:

| 파일 | 내용 |
| --- | --- |
| `<id>.gold.json` | 스키마 v0.2 정답 |
| `<id>_clean.png` | 150 dpi 깨끗한 이미지 (항상) |
| `<id>_scan.jpg` 또는 `<id>_photo.jpg` | 스캔·사진 효과 이미지 (비율대로) |
| `<id>.pdf`, `<id>.html` | 원본 (PDF 글자 레이어는 `pdf_text` 방식·R-19 시험에 사용 가능) |
| `<id>.meta.json` | 인쇄된 칸과 인쇄 문자열, 고른 라벨, 숫자·날짜 표기, seed |

전체: `manifest.jsonl`(doc_id, template, render, seed, split, pool), `summary.json`(분할·양식·이미지 종류 수, 칸별 채움 수, 실패 목록).

## 5. 정답 규칙 (팀 확인 필요)

- `tax_id`: 라벨 + 번호, 콜론 제거 (`"TRN 549651691801131"`, `"사업자등록번호 418-79-17428"`). 스키마 예시(`"VAT GB656081621"`)와 팀원 샘플을 따름.
- `other_fields` 키: 스키마의 정해 둔 키(`approved_by`, `account_number`=거래처 번호)가 아니면 **인쇄 라벨을 snake_case로** 쓴다. 그래서 같은 뜻이라도 라벨에 따라 `attn`/`attention`/`contact`, `quotation_no`/`your_ref`처럼 키가 달라진다(스키마 규칙 그대로).
- `payment_terms`는 인쇄 문구 전체, `trade.payment_method`는 문구 안에 약어(T/T, L/C, D/P, D/A, CAD)가 인쇄됐을 때만.
- `trade.incoterms.place`는 조건 바로 옆에 인쇄된 장소 그대로 (`"Sharjah Port, U.A.E."`). 뒤의 `Incoterms 2020`은 넣지 않음.
- 할인율(`Discount 5%`)은 스키마에 칸이 없어 정답에 없음. `discount_total`은 양수.
- 금액 영문 표기(`SAY: ...ONLY`)는 `other_text`.

## 6. 한계

- 모든 양식이 같은 방식(HTML → PDF)으로 만들어져 실제 문서와의 차이가 남는다. 기존 데이터(Company-document-dataset-v2), AI Hub 상업송장과 섞어 쓰고, 평가는 평가 전용 양식과 실제 문서로 따로 본다.
- 거리 이름과 도시가 서로 맞지 않을 수 있다(가상 값).
- 평가용 품목은 목록의 약 1/5(현재 7~12종)이다. 평가 다양성을 늘리려면 `pools.ITEMS`를 늘린다.
- 여러 쪽 문서, 손글씨 수정, 표가 잘린 문서는 아직 없다.
