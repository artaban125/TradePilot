# InternVL3-8B QLoRA 파인튜닝·경량화 결과 (2026-11-27 ~ 11-30)

> 담당: 김종호 (VLM) · 환경: RTX 4090 24GB 1장, RAM 62GB · 채점 기준: `gold_printed` 필드 정확도

## 1. 요약

- InternVL3-8B를 그대로 두고, RTX 4090 1장에서 **QLoRA**로 파인튜닝했다. 학습 시간은 14시간 13분이다.
- **원본보다 모든 방식에서 정확도가 올랐다.** 원본이 가장 약했던 pdf·scan 발주서는 93.4%에서 99.4~99.9%가 됐다.
- 결과물은 세 가지다.

| 형태 | 위치 (`/data/dgu/models/`) | 크기 | GPU 최대 | 용도 |
|---|---|---|---|---|
| ① 어댑터 | `internvl3-8b-qlora-v1/final` | 155MB | 6.6GB (4비트 원본 위에 얹음) | 백엔드 transformers+PEFT 방식 |
| ② bf16 병합 모델 | `internvl3-8b-qlora-v1-merged-bf16` | 15GB | 15.5GB | ③을 만드는 데 쓴 중간 결과물 |
| ③ **4비트 경량화 모델** | `internvl3-8b-qlora-v1-merged-4bit` | **5.4GB** | **6.0GB** | 폴더 하나로 바로 불러옴 |

- **추천: ③ 4비트 경량화 모델.** 정확도는 다른 형태와 같고(±0.1%p), GPU 메모리가 가장 적으며(6.0GB), 속도는 (가)보다 약 1.9배 빠르다(문서당 약 4초). JSON 파싱 실패도 0건이다.
- **주의:** 평가 문서는 학습에 쓰지 않은 발행사에서 골랐다. 하지만 레이아웃 4종은 학습 데이터와 같은 합성 데이터다. 그래서 99%대 수치는 이 데이터 안에서 나온 성능이고, **실제 무역 문서로 검증해야 한다.**

## 2. 진행 과정

| 날짜 | 한 일 |
|---|---|
| 11-26 | eval_v1(Cobalt 1곳, 100건): Qwen2.5-VL-7B와 InternVL3-8B 제로샷 비교 |
| 11-27 | 발주서 `instructions` 누락 원인 분석 → **v2 프롬프트** 작성 (자세한 과정은 2.1) |
| 11-27 | eval_v3(발행사 43곳 × 10건, 830건)에서 두 모델 × 3방식 평가 → InternVL3 우세, **InternVL3-8B 유지로 결정** |
| 11-27 | 파인튜닝 방법 검토(QLoRA, 비전 인코더 고정) → 파이프라인 작성, 시험 학습(3스텝)으로 시간·메모리 측정 |
| 11-27 17:58 ~ 11-28 13:28 | 파이프라인 실행: 기준선 → 데이터 생성 → 학습 → (나)·(가) 평가 → 채점 |
| 11-30 | ③ 4비트 경량화 모델 저장(병합 → NF4) → 같은 평가셋으로 다시 평가 |

### 2.1 발주서 `instructions` 개선 과정 (프롬프트 v1 → v2 → 파인튜닝)

`instructions`는 발주서에서 발행사가 공급사에게 요청하는 문장이다. 11-26 제로샷 평가에서 두 모델 모두 가장 많이 틀린 칸이었다. 아래 수치는 모두 pdf_text 방식이고 `gold_printed` 기준이다. 11-30에 서버 결과 파일을 다시 세어 확인했다.

#### ① 문제 발견 (11-26, eval_v1, 프롬프트 v1)

| 결과 (발주서 50건) | Qwen2.5-VL-7B | InternVL3-8B |
|---|---|---|
| `instructions`에 정확히 넣음 | **1** | **13** |
| `payment_instructions`(결제 안내)에 넣음 | 49 | 37 |

- 발주서 조건·문구 그룹 정확도는 Qwen 67.3%, InternVL3 75.3%였다.
- 모든 필드를 맞힌 발주서는 Qwen 1건, InternVL3 7건뿐이었다. 대부분 이 칸 때문이었다.
- Qwen은 49건 중 24건에서 `instructions` 칸에 맨 아래 꼬리말 감사 문장("Thank you for trusting Cobalt Wholesale Ltd…")을 넣었다.

#### ② 원인 분석 (11-27)

정답은 50건 모두 같은 문장이다: *"Please confirm this order and quote our PO number on all invoices and delivery notes."*

**결론: 모델이 문장을 못 읽은 것이 아니라, 읽은 문장을 다른 칸에 넣었다.**

1. **양식 위치:** 이 문장에는 제목이 없고, `PAYMENT TERMS / Net 45 days` 바로 아래 같은 블록에 붙어 있다. 그래서 모델이 결제 조건의 연장으로 읽었다.
   ```
   PAYMENT TERMS
   Net 45 days
   Please confirm this order and quote our PO number on all invoices
   and delivery notes.          ← 제목 없음, 결제 조건 블록 바로 아래
   ```
2. **프롬프트의 칸 설명이 애매함:** v1에는 두 칸의 설명이 한 줄씩뿐이었다.
   ```
   - payment_terms: the short terms line (e.g. "Net 30 days"). payment_instructions: the sentence about how to pay.
   - instructions: request sentences to the vendor (purchase orders). notes: the "Notes" text.
   ```
   - "인보이스에 PO 번호를 적어 달라"는 내용은 결제와도 관련 있어 보인다.
   - 꼬리말 감사 문장도 "공급사에게 하는 말"로 볼 수 있다.
3. **한 양식에서 반복:** eval_v1의 발주서 50건은 모두 Cobalt 1곳, 같은 양식이다. 그래서 한 번 잘못 판단하면 50건이 똑같이 틀렸다.

#### ③ 프롬프트 v2 작성 (11-27, `v2-20261127`)

v1 원문은 그대로 두고, `scripts/prompt.py`의 `_V2_REPLACE`로 필요한 줄만 바꿔 `PROMPTS["v2"]`를 만들었다. JSON 구조, 텍스트 힌트, 금액 규칙은 바꾸지 않았다.

`instructions` 관련 v2 문구:
```
- payment_terms: the short terms line (e.g. "Net 30 days").
- payment_instructions: only a sentence that tells how to pay (bank account, IBAN, transfer, cheque, payment method).
- instructions: a sentence that asks the vendor to do something (e.g. "Please send an order confirmation.",
  "Ship all items in one delivery."). It may be printed without a label, right below the payment terms;
  it is still instructions, not payment_instructions.
- notes: the text under a "Notes" label only.
- Do not put footer text (thank-you lines, website, e-mail, phone at the bottom of the page) in any field.
```

| 바꾼 점 | 고치려던 문제 |
|---|---|
| `payment_instructions`를 결제 방법 문장으로 한정 | 요청 문장이 결제 안내로 들어감 |
| `instructions`를 "무언가를 해 달라는 문장"으로 정의하고, 제목 없이 결제 조건 아래 있어도 `instructions`라고 명시 | 같은 문제 (위치가 아니라 내용으로 구분) |
| 꼬리말은 어느 칸에도 넣지 않음 | Qwen이 꼬리말을 `instructions`에 넣음 |
| `notes`는 "Notes" 제목 아래 글만 | `notes` 범위가 애매함 |

- **예시 문장 결정:** 처음 초안에는 정답 문장("Please confirm this order…")을 예시로 넣었다. 정답을 알려 주는 셈이라 점수가 실제보다 높게 나올 수 있어서, 뜻만 같은 문장으로 바꿨다. 새 예시 두 문장은 데이터 전체에 없는 것을 확인했다.
- **송장 영향 확인:** 송장 결제 안내("Pay invoices via BACS…")도 결제 조건 아래 제목 없이 있다. 그래서 위치가 아니라 내용으로 구분하도록 써서 송장 결제 안내가 흔들리지 않게 했다.
- **회귀 확인:** 코드를 고친 뒤 v1 프롬프트로 출력 4건을 다시 만들었고, 11-26 결과와 글자까지 같았다.
- 같은 v2에서 함께 고친 다른 칸
  - vendor는 `bill_to`에 넣지 않는다. 발주서에서는 `bill_to`/`ship_to`를 null로 둔다.
  - `deliver_to`는 issuer와 같아도 채운다.
  - 악센트 문자는 그대로 둔다.

#### ④ v2 결과 (11-27, eval_v3 발행사 43곳 / eval_v2 발행사 8곳)

| 발주서 `instructions` | Qwen v2 (eval_v3) | InternVL3 v2 (eval_v3) | InternVL3 v2 (eval_v2) |
|---|---|---|---|
| 정확히 넣음 | **166/167** | **155/167** | **99/100** |
| 결제 안내에 넣음 | 1 | 12 | 1 |

- 발주서 문제는 거의 해결됐다. 발주서 조건·문구 그룹은 Qwen 99.8%, InternVL3 99.6%다(eval_v3 pdf_text).
- **부작용: 송장 `notes`가 `instructions`로 옮겨 갔다.**

| 송장 `notes` (인쇄된 경우) | Qwen v2 (eval_v3) | InternVL3 v2 (eval_v3) | InternVL3 v2 (eval_v2) |
|---|---|---|---|
| `notes`에 정확히 넣음 | 106/111 | **60/111** | **23/45** |
| `instructions`로 옮겨 감 | 3 | **49** | **22** |
| 송장인데 `instructions`를 채운 문서 | 27/260 | **121/260** | 50/100 |

- 예를 들어 "Thank you for your order…", "request documentation…" 같은 notes 문장이 `instructions`에 들어갔다.
- `instructions`를 "해 달라는 문장"으로 넓게 정의한 것이 송장에도 적용된 것으로 보인다.
- 다만 InternVL3는 v1에서도 송장 notes 23건 중 12건을 `instructions`에 넣었다(eval_v1). 그래서 v2가 새로 만든 문제라기보다 원래 있던 경향이 양식이 다양해지면서 더 크게 드러난 것으로 보인다.
- C안(v2만 실행)으로 정했기 때문에 같은 평가셋에서 v1과 v2를 직접 비교하지는 않았다.

#### ⑤ 파인튜닝으로 해결 (11-28 ~ 11-30)

- 따로 v3 프롬프트를 만들지 않고, **v2 프롬프트 그대로 파인튜닝**했다.
- 학습 정답은 `gold_printed`에서 변환했다. 송장은 `notes`, 발주서는 `instructions`로, 정답 칸이 정해져 있다.

| 결과 (③ 4비트 저장 모델, pdf_text) | eval_v2 | eval_v3 |
|---|---|---|
| 발주서 `instructions` 정확 | **100/100** | **167/167** |
| 발주서 결제 안내로 들어감 | 0 | 0 |
| 송장 `notes` 정확 | **45/45** | **109/111** (2건은 비워 둠) |
| 송장 `notes` → `instructions` | 0 | 0 |
| 송장인데 `instructions`를 채운 문서 | 0/100 | 0/260 |

- 프롬프트만으로 남았던 부작용(송장 notes → instructions)도 0건이 됐다.
- 조건·문구 그룹 정확도(InternVL3, eval_v2 pdf_text)
  - 송장: 86.7% → 100%
  - 발주서: 99.6% → 100%
- **주의:** 데이터 전체(27,204건)의 정답 `instructions`는 발행사와 관계없이 모두 같은 한 문장이다. 그래서 파인튜닝 모델이 다른 요청 문장도 `instructions`로 잡는지는 이 데이터로 알 수 없다. 실제 발주서로 확인해야 한다.

### 2.2 원본 비교 (eval_v3, 프롬프트 v2, pdf_text)

| 종류 | Qwen2.5-VL-7B | InternVL3-8B |
|---|---|---|
| 송장 | 95.7% | **98.4%** |
| 발주서 | 94.6% | **98.0%** |

## 3. 파인튜닝 방법

### 3.1 학습 데이터 (`data/train/tradepilot_ft_v2`)

| 항목 | 값 |
|---|---|
| 원본 | `data/company_docs_v2_en` **train split만** 사용 |
| 뽑는 방법 | 발행사별 최대 800건, seed 7, **eval_v3 문서 제외** |
| 규모 | 26,665건 (학습 26,515 / 검증 150), 4.2GB |
| 입력 방식 | clean 문서: pdf_text 2/3, pdf 1/3 · scan 문서: scan |
| 정답 | `gold_printed` → 프롬프트 스키마의 한 줄 JSON (totals는 인쇄된 경우만) |
| 정답 검증 | 변환한 정답을 `score.py`로 채점해 100% 확인 (866,070칸 중 불일치 0) |

### 3.2 학습 설정 (`scripts/train_qlora.py`)

| 항목 | 값 |
|---|---|
| 기반 모델 | `OpenGVLab/InternVL3-8B-hf` (revision `259a3b64a14623c0ec91a045cb43f7c5af5fa6af`) |
| 양자화 | NF4 4비트 + double quant, 계산 bf16 |
| bf16 유지 | `vision_tower`, `multi_modal_projector`, `lm_head` (학습하지 않음) |
| LoRA | r 16, alpha 32, dropout 0.05, 학습 파라미터 40.4M |
| LoRA 대상 | 언어모델 전 층의 `q/k/v/o_proj`, `gate/up/down_proj` |
| 손실 | 마지막 assistant 응답 토큰에만 적용 |
| 최적화 | lr 1e-4 cosine, warmup 3%, 배치 1 × grad_acc 16, gradient checkpointing |
| 입력 해상도 | max_patches 6, max_pixels 1.6M (평가와 같음) |
| 학습량 | 1 epoch = 1,658스텝 |

### 3.3 학습 결과

| 항목 | 값 |
|---|---|
| 학습 시간 | 14시간 13분 (약 30~36초/스텝) |
| GPU 최대 | 15.4GB |
| 검증 손실 | 0.12 (시작) → **0.0006** (끝) |

## 4. 평가 결과

- 평가 형태는 세 가지다.
  - **(나)** bf16 원본 + 어댑터 병합(메모리에서만 병합, 저장하지 않음)
  - **(가)** 4비트 원본 + 어댑터
  - **③** 병합한 뒤 4비트로 저장한 모델
- 모든 형태에 프롬프트 v2, max_new_tokens 2000, greedy 생성을 똑같이 썼다.

### 4.1 eval_v2 (학습에 쓰지 않은 발행사 8곳, 300건) — 필드 정확도 % (모든 필드를 맞힌 문서 수)

| 방식 | 종류 | 원본 | (나) bf16 병합 | (가) 4비트 + 어댑터 | ③ 4비트 저장 |
|---|---|---|---|---|---|
| pdf | 송장 | 95.3 (16/100) | 99.5 (83) | 99.5 (85) | 99.4 (82) |
| pdf | 발주서 | 93.4 (28/100) | 99.8 (95) | 99.9 (97) | 99.9 (96) |
| pdf_text | 송장 | 98.0 (55/100) | 100.0 (99) | 99.9 (98) | 100.0 (99) |
| pdf_text | 발주서 | 98.9 (84/100) | 100.0 (100) | 100.0 (100) | 100.0 (100) |
| scan | 송장 | 96.4 (19/50) | 99.7 (46) | 99.6 (46) | 99.7 (46) |
| scan | 발주서 | 93.4 (17/50) | 99.6 (45) | 99.4 (43) | 99.6 (45) |

### 4.2 eval_v3 (발행사 43곳, pdf_text, 430건)

| 종류 | 원본 | (나) bf16 병합 | (가) 4비트 + 어댑터 | ③ 4비트 저장 |
|---|---|---|---|---|
| 송장 (260) | 98.4 | 99.6 (256) | 99.9 (255) | **99.96 (256)** |
| 발주서 (170) | 98.0 | 100.0 (170) | 100.0 (169) | **100.0 (170)** |

### 4.3 JSON 파싱 실패

| 원본 | (나) | (가) | ③ |
|---|---|---|---|
| 2건 (eval_v2 pdf 발주서 1, scan 발주서 1) | 1건 (eval_v3 송장) | 0건 | **0건** |

### 4.4 메모리·속도

| | 원본 bf16 | (나) bf16 병합 | (가) 4비트 + 어댑터 | ③ 4비트 저장 |
|---|---|---|---|---|
| 불러온 뒤 GPU | 약 15GB | 14.8GB | 5.5GB | **5.3GB** |
| 실행 중 최대 GPU | 15.5GB | 15.5GB | 6.6GB | **6.0GB** |
| 문서당 평균 | 8.5~9.0초 | 7.2~8.5초 | 7.4~8.7초 | **3.9~4.5초** |

- 파인튜닝 모델이 원본보다 빠른 이유는 출력이 짧아졌기 때문이다. 평균 출력은 465토큰에서 406토큰으로 줄었다.
- **③은 (가)보다 약 1.9배 빠르다.** 11-30에 같은 서버에서 eval_v2 pdf 10건으로 다시 쟀다.
  - 출력 토큰 수는 10건 모두 같았다.
  - 평균 시간: (가) 7.1초, ③ 3.7초
- (가)는 토큰을 만들 때마다 모든 층에서 LoRA 계산을 한 번 더 한다. ③은 그 계산이 가중치에 이미 합쳐져 있어 추가 계산이 없다.

### 4.5 좋아진 점과 남은 오류

- **좋아진 점:** 원본이 자주 틀리던 항목이 거의 다 맞게 나온다.
  - `notes` 누락(39회 → 0~3회)
  - 도시·국가 칸 혼동(`CO, USA`, `BS1 4DJ Bristol`)
  - 날짜 오독(`issue_date` 22회 → 2~3회)
  - 조건·문구 그룹 76.5% → 97.6~100%
- **남은 오류**
  - 품명·이름의 악센트 문자 혼동(Gutiérrez → Gutierrez, Canário → Cânaro)
  - 스캔 발주서 `carrier` 누락(최대 7회)
  - 품목 금액 숫자 순서 바뀜이 가끔 있음(981.07 → 898.07)

## 5. 사용 방법

① 어댑터 (4비트 원본 + 어댑터, 평가한 (가)와 같음)

```python
import torch
from transformers import AutoModelForImageTextToText, AutoProcessor, BitsAndBytesConfig
from peft import PeftModel

BASE, REV = "OpenGVLab/InternVL3-8B-hf", "259a3b64a14623c0ec91a045cb43f7c5af5fa6af"
q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                       bnb_4bit_compute_dtype=torch.bfloat16,
                       llm_int8_skip_modules=["vision_tower", "multi_modal_projector", "lm_head"])
model = AutoModelForImageTextToText.from_pretrained(BASE, revision=REV, dtype=torch.bfloat16,
                                                    device_map="cuda:0", quantization_config=q)
model = PeftModel.from_pretrained(model, "/data/dgu/models/internvl3-8b-qlora-v1/final").eval()
processor = AutoProcessor.from_pretrained(BASE, revision=REV, max_patches=6)
```

③ 4비트 경량화 모델 (양자화 설정이 폴더 `config.json`에 들어 있음)

```python
P = "/data/dgu/models/internvl3-8b-qlora-v1-merged-4bit"
model = AutoModelForImageTextToText.from_pretrained(P, dtype=torch.bfloat16, device_map="cuda:0").eval()
processor = AutoProcessor.from_pretrained(P, max_patches=6)
```

- 공통 설정
  - 이미지는 max_pixels 1.6M 이하로 줄인다.
  - 프롬프트는 `prompt.py`의 `PROMPTS["v2"]`를 쓴다. pdf_text 방식이면 `TEXT_HINT`를 붙인다.
  - 생성은 `do_sample=False`, `max_new_tokens=2000`으로 한다.
- 실행 환경: torch 2.6, transformers 5.20.2, peft 0.22.0, bitsandbytes 0.50.2 (conda `vlm-ft`)

## 6. 소요 시간

| 단계 | 시간 |
|---|---|
| 원본 기준선 평가 + 학습 데이터 생성 (병렬) | 1시간 10분 |
| QLoRA 학습 | 14시간 13분 |
| (나) 평가 730건 | 2시간 2분 |
| (가) 평가 730건 | 2시간 5분 |
| 파이프라인 합계 (11-27 17:58 → 11-28 13:28) | **19시간 30분** |
| ③ 저장 (병합 + 4비트) | 약 3분 |
| ③ 평가 730건 | 1시간 6분 |

## 7. 스크립트와 결과 위치 (`members/jongho/vlm_test/`)

| 파일 | 내용 |
|---|---|
| `scripts/prepare_ft_data.py` | 정답 → 학습용 한 줄 JSON 변환, 자기 채점 |
| `scripts/train_qlora.py` | QLoRA 학습 (status/history/train_config 기록) |
| `scripts/run_ft_pipeline.sh` | 기준선 → 데이터 → 학습 → 평가 → 채점 |
| `scripts/export_4bit.py` | 어댑터 병합 → bf16 저장 → 4비트 저장 |
| `scripts/run_export_4bit.sh` | ③ 저장 → 평가 → 채점 |
| `scripts/run_eval.py` | `--adapter`, `--load-4bit`, `--merge`, `--model-path` 옵션 추가 |
| `scripts/build_eval_set.py` | `--exclude` (평가 문서 제외) 추가 |
| `results/internvl3_ft_*_gold_printed.md` | 형태별 채점 보고서 (서버) |

## 8. 남은 일

- 실제 무역 문서(합성 데이터가 아닌 것)로 검증
- 백엔드에 넘길 형태 결정: ① 어댑터 또는 ③ 경량화 모델
- 남은 오류 보완: 악센트 문자, 스캔 `carrier`
- 실제 발주서에서 다른 요청 문장도 `instructions`로 잡는지 확인 (학습 데이터의 정답은 한 문장뿐)
- 미커밋 코드와 이 문서의 커밋 여부 결정
