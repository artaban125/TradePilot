# 용어 적중률 — 처음 보는 문서 (2026-12-04, 이규남)

계획서 W-07 기준: 키워드 적중률 95% 이상, 오매칭률 확인. 기존 96.1%는 HF 문서로만 잰 값이라 AI Hub 송장과 합성 발주서로 다시 쟀다.

## 무엇을 쟀나

- **문서**: 평가(dev 554, 처음 보는 양식 100)에도, 용어집 보강에도 쓰지 않은 정답 JSON 1,090건
  | 묶음 | 건수 | 성격 |
  |---|---|---|
  | AI Hub 송장 test | 408 | 학습한 양식, 처음 보는 문서 |
  | AI Hub 송장 test_unseen (평가 100건에 쓴 50건 제외) | 432 | 처음 보는 양식 |
  | 합성 발주서 test_unseen (평가 100건에 쓴 50건 제외) | 250 | 처음 보는 양식 (P03, P07) |
- **적중률**: 조건 칸(결제 조건·결제 방식·인코텀즈·인도 조건), 단위, 국가의 값이 용어집이나 코드표로 풀리는 비율. VLM 오류가 섞이지 않게 정답 JSON으로 잰다 (검색만의 성능).
- **오매칭률**: 찾은 용어 173종(단위 제외, 3,893회)을 문맥과 함께 하나씩 보고 뜻이 틀린 것을 셌다.
- 스크립트: `hit_rate.py` (CPU, 문서당 평균 4.8ms)

## 결과

| 묶음 | 고치기 전 | 고친 뒤 |
|---|---|---|
| AI Hub test | 2513/2514 = 100.0% | 2514/2514 = 100.0% |
| AI Hub test_unseen | 2578/2592 = 99.5% | 2592/2592 = 100.0% |
| 합성 발주서 test_unseen | 1828/1836 = 99.6% | 1836/1836 = 100.0% |
| **오매칭** | 47/3,893회 = 1.2% (2종) | 0 |

### 고친 것

| 문제 | 문맥 | 원인 | 고침 |
|---|---|---|---|
| 국가를 못 찾음 | `Rep. Korea`, `America`, `México` | 별칭·악센트 | `retrieval.py` 국가 별칭 2개, 악센트를 뗀 이름으로도 찾기 |
| 오매칭 25회 | Third-party inspection at loading port → 검사증명서 | 핵심 용어집 `td_inspection` 키에 third-party·pre-shipment inspection 이 들어 있음 | 새 용어 `add_third_party_inspection`(제3자 검사), `add_pre_shipment_inspection`(선적 전 검사) |
| 오매칭 22회 | Seaworthy export packing → 포장 지시 | 핵심 용어집 `tr_packing_instructions` 키에 export packing | 새 용어 `add_seaworthy_packing`(수출 포장) |

- 핵심 용어집(`members/hbj/rag_data/glossary/glossary_core.yaml`)은 고치지 않았다. 길이가 같으면 핵심 용어집이 이기므로, `knowledge/glossary_additions.yaml` 의 `core_key_removals` 에 뺄 키를 적고 `retrieval.py` 가 읽을 때 뺀다.
- 대응 규칙 TRN-09(검사 조건)가 `td_inspection` 에 걸려 있어 새 용어 2개를 조건에 더했다 (규칙 결과 그대로).
- 기존 평가 문서 654건 + 시연 문서 4건: 바뀐 문서 11건, 모두 위 두 용어가 맞는 뜻으로 바뀐 것. 대응 규칙·칸 번역은 같음.

### 오매칭으로 세지 않은 것

- 겹쳐 잡힘: `Net 60 days from invoice date` 안의 `net 60 days`(외상 지급 기한), `full set of clean on board B/L` 을 두 용어가 잡음. 번역에 고정하는 용어와 설명만 붙이는 용어를 따로 두는 설계라 생긴다 (`find_terms`).
- `CREDIT` → 신용카드 결제(CREDIT): AI Hub T4 'Terms / Method of Payment' 의 DEBIT·CASH·CHECK 와 나란한 값이라 그대로 둠.

### 처음 보는 표현 (용어 없음)

합성 발주서의 비고 문장 4종 (예: `Delivery after the agreed date may be refused.`, `To be covered by buyer`). 무역 용어가 아니라 문장이라 LLM 번역이 맡는다. AI Hub 는 0종.

## 한계

- AI Hub 송장과 합성 발주서는 표현 종류가 적다. 합성 발주서는 생성기 문구 목록에서 고르므로 문서는 처음 보는 것이어도 표현은 이미 본 것일 수 있다. 100%는 이 데이터에서의 값이고, 실제 거래 문서에서는 더 낮을 수 있다.
- 실제 회사 문서는 2건뿐이라 적중률을 내지 않았다 (12-04 시험에서 처음 보는 표현은 송장 1개, 발주서 0개).
- 적중은 '그 칸에서 용어를 하나 이상 찾음'으로 센다. 한 칸에 용어가 여럿일 때 일부를 놓친 것은 적중률에 드러나지 않고, 오매칭 확인에서만 본다.
