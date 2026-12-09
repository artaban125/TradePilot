# 납기 날짜 이름: OCR로 원문 라벨 읽기 시험 (12-09, 김종호)

서비스 코드는 바꾸지 않았다. OCR(RapidOCR, `backend/src/ocr.py`와 같은 패키지·버전)을 서버의 임시 환경에서 돌려 시험만 했다.

## 왜 하나

- 지금은 `delivery_date` 값을 라벨과 상관없이 모두 **납기일**이라고 부른다.
- 원문에는 Delivery Date(납품일), Required by(납기일), Requested Delivery(희망 납품일)처럼 뜻이 다른 라벨이 섞여 있다. 김종호 채점에서 n12가 이 문제로 지적됐다.
- 추출 JSON에는 원문 라벨이 남지 않는다(0/28). 그래서 LLM이 JSON만 보고 이름을 고르는 방식은 쓰지 않았다.

## 방법

1. 발주서 그림(전자 PDF는 150dpi로 그림을 만듦)을 OCR한다.
2. 추출한 납기 날짜(ISO)를 여러 표기(2025-12-12, 12.12.2025, 12 Dec 2025, Sep. 8, 2026, 2025年12月12日 등)로 바꿔 OCR 글자에서 찾는다.
3. 날짜 바로 앞의 같은 상자 글 → 왼쪽 상자 → 위 상자 순서로 라벨을 잡는다. 날짜가 든 글이나 날짜 관련 말이 없는 글은 라벨로 쓰지 않는다.
4. 라벨에 따라 이름을 붙인다.

| 원문 라벨 | 이름 |
|---|---|
| Ship이 들어감 (Ship Date, Shipment by, Last Date of Shipment, Latest Ship Date) | 최종 선적일 |
| Requested Delivery | 희망 납품일 |
| Required by, Date Required, Need by, Deliver By, Delivery Required, Required (Delivery·Arrival) Date | 납기일 |
| Delivery Date, Delivery time, Liefertermin | 납품일 |
| 라벨을 못 찾음 | 납품 요청일 |

## 결과

| 세트 | 문서 | 맞음 | 틀린 이름 | 기본 이름(납품 요청일)으로 떨어짐 |
|---|---|---|---|---|
| 12-09 평가 60건 중 납기 날짜가 있는 발주서 (VLM 추출값 기준) | 28 | **28** | 0 | 0 |
| 정답에 납기 날짜가 있는 발주서 (eval_v4_dev 발주서 + v5 날짜 시험 200건) | 178 | **172** | 0 | 6 |

- 60건 세트는 날짜 주변을 잘라 원본과 하나씩 대조했다.
- 178건에서 나온 라벨: Delivery Date 37(+Liefertermin/Delivery Date 12), Delivery time 24, Requested Delivery 24, Required by 18, Date Required 14, Deliver By 11, Required Delivery Date 9, Need by Date 8, Delivery Required 7, Required Arrival Date 7.
- 첫 시험에서 n16("Sep. 8, 2026")을 놓쳤다. 시험 스크립트의 날짜 표기와 상자 위치 판단 문제였고 OCR 문제는 아니었다. 고친 뒤 위 결과가 나왔다.

### 기본 이름으로 떨어진 6건 (원본 확인)

| 원인 | 건수 | 원래 라벨 | 고칠 수 있나 |
|---|---|---|---|
| OCR이 "Delivery"를 "Delvery"로 읽음 | 2 | Delivery date | 고칠 수 있음. 철자가 조금 틀려도 맞게 판단 |
| 발행일과 납기일이 같은 날짜라 발행일 줄("Date")을 잡음 | 1 | Delivery date | 고칠 수 있음. 같은 날짜가 둘이면 "Date"만 있는 줄을 뺌 |
| 흐린 사진(라벨 못 읽음), 작은 글씨(날짜 못 읽음) | 3 | Delivery date 2, Required Arrival Date 1 | 못 고침. 기본 이름으로 둠 |

두 가지를 고치면 178건 중 175건이 맞고 3건은 기본 이름이다. **틀린 이름은 없다.**

## 시험하다 찾은 것: VLM이 선적일을 납기 칸에 넣음

평가 28건 중 4건(d23, d25, d26, n28)의 `delivery_date` 원문 라벨이 선적일이다.

| 문서 | 원문 라벨 |
|---|---|
| d23 | Shipment by (원문에 진짜 납기 "Required by"가 따로 있는데 VLM이 놓침) |
| d25 | Ship Date |
| d26 | Last Date of Shipment |
| n28 | Latest Ship Date |

지금은 화면에 "납기일"로 나온다. OCR 라벨을 쓰면 "최종 선적일"로 바로잡을 수 있다.

## 반영하려면

- **지금 OCR은 화면만 쓴다.** 사진·스캔에서 원문 위치 상자를 그릴 때만 부르고, 분석 과정(`pipeline.py`)은 부르지 않는다.
  - 사진·스캔: VLM이 도는 동안 CPU에서 OCR을 같이 돌린다. 한 장 3~5초(hbj 측정, PC CPU)이고 VLM이 약 10초라 분석 시간은 거의 늘지 않는다.
  - 전자 PDF: OCR 없이 PDF 글자 층에서 라벨을 읽는다.
- **고칠 곳:** 핵심 날짜 이름(`validation.py`), 해설에 넘기는 날짜 이름(`generation.py`). 거래정보 칸 이름도 함께 바꿀지 정해야 한다.
- **함께 정할 것:**
  - 화면이 같은 그림으로 OCR을 한 번 더 돌리게 되니 결과를 나눠 쓸지 (한병준)
  - `generation.py`는 이규남 담당
- **한계:** 시험 문서는 합성 발주서 8종과 HF 템플릿이 대부분이다. 실제 회사 문서의 라벨은 시험하지 못했다.

## 상태

- 시험만 했고 서비스 코드는 바꾸지 않았다. 반영은 확인을 받은 뒤 진행한다.
- 시험 스크립트와 결과(라벨 목록, 잘라 낸 그림)는 서버 임시 폴더에 있다. 문서 그림이 들어 있어 저장소에는 올리지 않는다. 반영이 끝나면 지운다.
