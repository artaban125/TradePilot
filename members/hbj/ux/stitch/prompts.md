# Google Stitch 프롬프트 묶음

> 기능 기준: [../TradePilot_UX정의서.md](../TradePilot_UX정의서.md) v0.3 / 진행 관리: [../TASK_UXUI.md](../TASK_UXUI.md)
> 예시 데이터: 초기 프로토타입 시나리오(정상 송장, Atlas Cycles, 15,691.93 GBP). 회사·계좌는 모두 가상 정보다.
> 프롬프트 본문은 Stitch가 잘 따르도록 영어로 쓰고, 화면에 보일 글자는 한국어로 지정했다.

---

## A. 디자인 방향 탐색 (TASK 2단계) — v2

**목적**: 디자인 방향을 미리 정하지 않고 Stitch에게 3안을 추천받는다. 가장 중요한 화면인 **결과 화면(정상 송장)** 하나로 비교한다.

**v1이 실패한 이유 (12.03)**: v1은 결과 화면을 "왼쪽 원문 / 오른쪽 1~5번 영역을 이 순서로"처럼 초기 프로토타입의 배치와 문구를 그대로 적었다. 그래서 Stitch에게 바꿀 여지가 색과 글꼴밖에 없었고, 3안 모두 초안과 같은 구조에 색만 다르게 나왔다.
**v2에서 바꾼 점**
- 배치·순서·영역 이름을 지정하지 않는다. "사용자가 답을 얻어야 하는 질문"과 "반드시 보여야 하는 정보"만 준다.
- 3안이 **화면 구조와 정보 위계부터 달라야 한다**고 명시하고, 색만 바꾼 안은 받지 않는다고 적는다.
- 지켜야 할 원칙(숫자 그대로, AI 글 표시, 원문 대조 가능 등)은 유지한다. 원칙이지 배치가 아니다.
- 정확한 한국어 문구는 핵심 값(금액·날짜·회사명)만 주고, 나머지 문구는 Stitch가 한국어로 쓰게 둔다. 문구는 3단계에서 맞춘다.

**사용법**
1. Stitch에서 새 프로젝트를 만들고 **웹(데스크톱)**을 고른다. v1과 섞이지 않게 새 프로젝트로 한다.
2. 아래 「프롬프트 A v2」를 붙여 넣는다.
3. 3안이 한 번에 나오지 않으면 「이어서 보낼 문장」으로 나머지 안을 요청한다.
4. 3안 캡처를 `stitch/A2_direction_1.png`~`3.png`로 저장한다.

### 프롬프트 A v2

```text
I need you to act as a senior product designer and propose THREE fundamentally different design concepts for the main screen of a web app. Do not give me one layout in three color schemes. Each concept must differ in page structure, information hierarchy, navigation/interaction model and visual language. If two concepts share the same layout, replace one.

PRODUCT
"TradePilot" — an on-premise AI service (desktop web, 1440px) for staff at small Korean companies with no trade specialist. They receive English commercial invoices and purchase orders and struggle with three things: finding the key deal information, understanding trade terms (Incoterms, Net 30, T/T…), and knowing what each department must do next. The user uploads one document; the service reads it, checks the arithmetic, translates trade terms with a fixed glossary, and writes a plain-Korean explanation plus a to-do list per department.

SCREEN TO DESIGN: the result screen after analysing one commercial invoice. The user must quickly answer, in roughly this priority:
1) What is this document? (who sends what to whom, total amount, deadline)
2) Is anything wrong? (arithmetic mismatches or missing fields — none in this example, so show the "all checks passed" state)
3) What does it mean? (plain explanation, trade terms explained in place)
4) Are the values right? (every extracted value must be verifiable against the original document image)
5) Who has to do what? (checklist by department: 재무, 구매, 생산, 물류)

MUST BE PRESENT (arrangement is up to you)
- The original document image, available for side-by-side verification (you decide how: split view, overlay, drawer, tab, etc.)
- Key facts: 총액 15,691.93 GBP / 결제 기한 2024.10.21 (D-7) / Atlas Cycles Ltd. (영국) → Hanbit Bike Co., Ltd. (대한민국, 우리 회사) / 검산 통과
- A 3–5 sentence plain-Korean explanation written by AI
- All extracted fields: document info, parties, 5 line items (e.g. 여행용 자전거 11대, 1,050.05, 할인 2%, 11,319.54), amount breakdown (소계 12,814.65 / 할인 −243.01 / 운송비 1,902.10 / 세금 1,218.19 / 총액 15,691.93), payment & delivery terms (30일 이내 지급 (Net 30), 전신환 송금 (T/T), bank NatWest, IBAN, SWIFT; 인도 조건 not in document), notes
- Department checklist: 재무 3 items, 구매 2, 생산 0 (empty state), 물류 3; items can link to the field they came from; deadline chips
- Where each value came from: values read from the document vs. text written by AI must be distinguishable; trade terms translated by the glossary appear as "한국어 (원문)" and can be explained on hover/tap; one phrase is not in the glossary ("재입고 수수료", literally translated); one translated sentence can be compared with its English original

PRINCIPLES (not layout rules)
Numbers are shown exactly as in the document. Problems, when present, must be impossible to miss. AI-written text is visibly marked. One primary action per screen. Never rely on color alone for status. Korean text must be comfortable to read (supports Pretendard or Noto Sans KR). All visible UI text in Korean.

OUTPUT
For each concept: a name, the core idea in one sentence (what makes its structure different), mood and color palette, typography, and why it suits non-expert office workers. Then render the full screen for Concept 1, Concept 2 and Concept 3.
```

### 이어서 보낼 문장 (3안이 한 번에 나오지 않을 때)

```text
Now create Concept 2. It must use a different page structure and information hierarchy from Concept 1, not just different colors or fonts. State in one sentence how its structure differs.
```

```text
Now create Concept 3, structurally different from both Concept 1 and Concept 2. State in one sentence how its structure differs.
```

---

## B. 화면별 프롬프트 (TASK 3단계, 방향 선택 후 작성)

- [ ] 공통 스타일 지시문 (선택한 방향)
- [ ] S1 시작·업로드 (기본 / 파일 선택됨 / 형식·용량 오류)
- [ ] S2 처리 중
- [ ] S3 결과 ② 금액 오류 송장 ③ 발주서 ④ 번역 상태가 섞인 화면 ⑤ 용어 설명 카드 열린 상태
- [ ] S4 오류 (판독 불가)
