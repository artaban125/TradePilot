# TradePilot API (v0.1)

설계서 6장의 API 4개(`/analyze` `/status` `/result` `/health`)에 화면에 필요한 3개(`/page` `/cancel` `/jobs`)를 더했습니다.
서버는 한 번에 문서 한 건씩 처리합니다(GPU 하나에 VLM·LLM 상주). 다른 요청은 줄을 서고, `queue_position`으로 순서를 알려 줍니다.

## 실행

팀 GPU 서버는 12.08부터 Docker로 운영합니다 ([deploy/README.md](deploy/README.md)). 컨테이너 안에서도 아래 환경 변수를 그대로 쓰고, 경로는 `backend/deploy/.env`에서 정합니다. 화면은 nginx가 `/api/…`를 백엔드 `/…`로 넘깁니다.
내 PC에서 목업으로 띄울 때:

```bash
pip install -r backend/requirements.txt
# 저장소 맨 위에서
TP_MODE=mock TP_TODAY=2024-10-14 uvicorn app:app --app-dir backend --port 8000
```

| 환경 변수 | 기본값 | 뜻 |
| --- | --- | --- |
| `TP_MODE` | `mock` | `mock`: 모델 없이 `backend/mock/demo_*.json`으로 결과를 만듦 / `model`: VLM·LLM을 불러 실제로 처리 |
| `TP_TODAY` | 오늘 | 기한까지 남은 날(D-day) 계산 기준일. 시연 문서(2024년)에 맞추려면 `2024-10-14` |
| `TP_DATA_DIR` | `backend/_runs` | 올린 파일·원문 이미지·결과 JSON 저장 위치 (ws157에서는 `/data` 아래로) |
| `VLM_MODEL` | (없음) | `model` 모드의 VLM 경로 (Qwen2.5-VL 병합 모델, 4bit로 불러옴). `VLM_PROMPT`(기본 `s06`), `VLM_MAX_PIXELS`, `VLM_MAX_NEW_TOKENS` |
| `LLM_MODEL` | (없음) | `model` 모드의 LLM 경로 (A.X 4.0 Light). 없으면 번역은 "확인 필요", 해설은 정해진 틀 문장 |
| `TP_CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | 화면(React 개발 서버) 주소. 쉼표로 여러 개 |
| `TP_MAX_MB` · `TP_TIMEOUT_SEC` · `TP_MOCK_STAGE_SEC` | 20 · 120 · 0.9 | 용량 한도, 처리 시간 한도, 목업 단계당 대기 |
| `TP_ARCHIVE_DIR` | `backend/_archive` | 문서 보관함(SQLite `archive.db` + 원본·1쪽 이미지 사본) 위치. **시연 문서(허용 목록 SHA-256)만 저장**하고 실제 회사 문서는 저장하지 않음. 폴더는 git에 올리지 않음 |
| `TRADEPILOT_GLOSSARY` · `TRADEPILOT_RULES` | `members/hbj/rag_data/glossary` · `knowledge/rules.yaml` | 용어집·대응 규칙 위치 |

`mock` 모드에서 어떤 목업을 쓸지는 **파일 이름**으로 정합니다: `po`로 시작하거나 `order`·`_po`가 들어가면 발주서, `rev`·`err`가 들어가면 확인 필요 송장, `net15`·`cond`가 들어가면 조건 확인 송장, 나머지는 정상 송장. 원문 이미지는 올린 파일에서 실제로 만듭니다. 시연용 PDF: `backend/mock/docs/2026/`.

## 처리 단계

`queued → ingest → extract → validate → retrieve → translate → generate → done`

| stage | 하는 일 | 모듈 | 화면 단계 |
| --- | --- | --- | --- |
| `ingest` | 형식·용량·페이지 검사, PDF → PNG(200dpi), 전자 PDF 글자 꺼내기 | `src/ingest.py` | ① |
| `extract` | VLM 추출 → 스키마 v0.2 JSON | `src/extraction.py` | ① |
| `validate` | 후처리·검산 (R-09~R-14, R-19), 결제 기한 계산 | `src/validation.py` | ② |
| `retrieve` | 키워드 RAG: 칸 한국어 표기, 용어, 대응 규칙 | `src/retrieval.py` | ③ |
| `translate` | LLM 1차: 품명·비고 등 자유 글 번역 (용어 고정) | `src/translation.py` | ③ |
| `generate` | LLM 2차: 쉬운 해설, 부서별 할 일 | `src/generation.py` | ④ |

## 엔드포인트

### `GET /health`
```json
{"ready": true, "loading": false, "mode": "mock", "error": null, "today": "2024-10-14"}
```
`ready`가 `false`이면 `/analyze`는 503을 돌려줍니다. 화면은 `loading`이면 "준비 중", `error`가 있으면 "서버 문제"를 보여 줍니다.

### `POST /analyze` (multipart, 필드 이름 `file`)
PDF·PNG·JPG, 20MB 이하, PDF는 1페이지만.
```json
{"id": "35b533c4bbbd", "file_name": "INV-24-0917_rev.pdf", "queue_position": 1}
```
바로 거절되는 경우 (400): `ERR_UNSUPPORTED_FILE`, `ERR_EMPTY`, `ERR_TOO_LARGE`. 본문은 `{"code", "detail"}`.

### `GET /status/{id}`
```json
{"id": "...", "stage": "validate", "step": 3, "steps": 7, "done": false, "cancelled": false,
 "error": null, "queue_position": 0, "elapsed_ms": 2140,
 "chips": ["INV-24-0917", "Atlas Cycles Ltd.", "GBP 15,961.93", "Net 30"]}
```
- `chips`: 추출이 끝나면 찾은 값 몇 개 (처리 중 화면에 보여 줌)
- `error`: `{"code", "detail", ...}`. 처리 중 오류 코드는 아래 표

화면은 0.5~1초마다 부르고, `done`이면 `/result`, `error`면 오류 화면으로 갑니다.

### `GET /result/{id}`
끝나기 전에는 409 `{"code": "NOT_READY", "stage": "..."}`. 형식은 아래 **결과 JSON**.

### `GET /page/{id}`
원문 1페이지 PNG (200dpi). 결과 화면 왼쪽 원문 보기에 씁니다.

### `POST /ocr` (본문: PNG·JPG 바이트) — 12-09
사진·스캔 원문 위치 표시용 글자 인식(RapidOCR, CPU). 분석과는 상관없고 화면이 `/page` 그림을 그대로 보낸다.
→ `{"ms": 인식 시간, "w": 폭, "h": 높이, "items": [{"str", "x", "y", "w", "h", "score"}]}` 좌표는 그림 대비 0~1.
OCR 패키지가 없는 환경(mock 등)은 503 → 화면은 원문 위치 표시만 생략.

### `POST /cancel/{id}` → `{"cancelled": true}`
처리 중이거나 줄 서 있는 작업을 멈춥니다. 지금 돌고 있는 단계가 끝난 뒤 멈춥니다.

### `DELETE /jobs/{id}` → `{"deleted": true}`
올린 파일과 결과를 서버에서 지웁니다 (시연 뒤 삭제). 문서 보관함에 저장된 사본은 따로 남습니다.

### 문서 보관함 (12-07)
분석이 끝나면(`done`) 서버가 **시연 문서(허용 목록 SHA-256)만** 자동으로 보관함에 저장합니다. 저장이 실패해도 분석 결과는 그대로입니다(훅을 try/except로 감쌈). 저장은 결과가 나온 직후라, 화면은 `by-job`을 0.3초 간격으로 몇 번 묻습니다.

| 메서드·경로 | 응답 |
| --- | --- |
| `GET /documents` | 문서 목록(최근 분석순). 각 항목 `{id, jobId, fileName, analyzedAt, updatedAt, docType, result, checks}` — 시연용으로 결과 JSON을 통째로 줌 |
| `GET /documents/by-job/{job_id}` | 그 작업이 저장된 문서 하나. 저장 안 됐으면 404 `{"detail": "문서 없음"}` |
| `GET /documents/{id}` | 문서 하나(목록 항목과 같은 모양). `checks`: `{"0": {"done": true, "at": "..."}}`, 키는 `checklist` 순서 |
| `GET /documents/{id}/page` | 저장된 1쪽 PNG |
| `GET /documents/{id}/original` | 저장된 원본 파일 |
| `PATCH /documents/{id}/checklist/{seq}` | 본문 `{"done": true}` → `{seq, done, at}`. 없는 `seq`는 404. 체크·해제 기록이 남음 |
| `DELETE /documents/{id}` | `{"deleted": true}` (목록에서 숨김) |
| `DELETE /documents` | 보관함 비우기 → `{"deleted": 지운 수}` |
| `GET /tasks` | 남은 할 일(체크 안 한 것) 목록 |

할 일 출처(`origin`): 결과 `checklist`의 `source`가 있으면 그 값(`llm`), 없으면 `rule_id`가 있으면 `rule`, 둘 다 없으면 `system`(송금 할 일).

### 할 일 → 담당 부서 메일 (12-11)
백엔드가 MCP 클라이언트가 되어 메일 MCP 서버(`src/mail_server.py`, stdio)의 도구 `draft_email`·`send_email`·`list_mail`을 부른다 (`src/mail.py`).
LLM 은 도구를 부르지 않고, 금액·계좌·기한은 결과 JSON 에서 코드가 채운다. **보내기는 사람이 화면에서 [전송]을 눌렀을 때만.**
지금은 송금 할 일(`checklist[].kind == "remit"`)만: 송장 · 총액 있음 · 이미 결제된 송장 아님 · 금액 검산 문제(R-09·R-10·R-11·V-03) 없음일 때 붙는다 (`generation.mark_remit`). 금액이 맞지 않는 송장은 아직 버튼이 없다.

| 요청 | 응답 |
| --- | --- |
| `POST /mail/draft` `{"job_id", "seq"}` | 초안 `{draft_id, seq, dept, dept_label, to, subject, body, status:"draft", transport, warnings[], todo, already_sent}` |
| `POST /mail/send` `{"draft_id", "subject"?, "body"?}` | 보낸 메일 `{…, status:"sent", sent_at}`. 사람이 고친 제목·본문으로 보낸다. 같은 초안 두 번은 400 `이미 보낸 초안` |
| `GET /mail/sent/{job_id}` | `{transport, sent:[…]}` (화면의 '보냄 · 시각' 표시용) |

- `transport`: `gmail`(Gmail SMTP 앱 비밀번호로 실제 발송) / `outbox`(보낸 메일함 SQLite `<보관함 폴더>/mail.db` 에만 기록). 설정은 `deploy/.env.example` 의 `TP_MAIL_*`.
- 안전장치: 받는 주소는 `TP_MAIL_ALLOW` 안에서만(화면에서 못 바꿈), 보내기는 사람이 [전송]을 눌렀을 때만. 12-11 사용자 결정으로 **모든 문서**(시연 문서가 아닌 것도) 보낼 수 있다 — gmail 모드에서는 회사 문서도 외부 메일로 나간다.
- 메일 본문에는 원문 1쪽 이미지가 함께 들어간다 (HTML 본문, `has_image`). 이미지는 실행 기록·보관함 폴더 안의 파일만.
- 오류: 400 `MAIL_NOT_ALLOWED`(송금 할 일이 아님) · 404 `NOT_FOUND` · 400/502 `MAIL_TOOL_ERROR`(`detail`: 이미 보낸 초안 · 허용 목록에 없는 받는 주소 · 메일 서버 전송 실패 …).

## 오류 코드

| code | 언제 | 화면 문구 (frontend `ERROR_MAP`) |
| --- | --- | --- |
| `ERR_UNSUPPORTED_FILE` | PDF·PNG·JPG가 아님 | 지원하지 않는 파일 |
| `ERR_EMPTY` | 0바이트 | 빈 파일 |
| `ERR_TOO_LARGE` | 20MB 넘음 | 파일이 너무 큼 |
| `ERR_FILE_BROKEN` | 열 수 없음, 암호, 페이지 없음 | 파일이 손상됨 |
| `ERR_MULTI_PAGE` | PDF 2페이지 이상 (`pages` 함께 옴) | 1페이지만 |
| `ERR_UNREADABLE` | 추출 결과가 비어 있음, 또는 사진·스캔의 선명도가 15 미만 (model 모드, `detail`에 점수, `sharpness` 칸) | 글자를 읽을 수 없음 |
| `ERR_UNSUPPORTED_DOC` | 송장·발주서가 아님 | 지원하지 않는 문서 |
| `ERR_TIMEOUT` | 120초 넘김 | 시간 초과 |
| `ERR_INTERNAL` | 그 밖 (모델 오류, JSON 파싱 실패 등) | 서버 오류 |

## 결과 JSON (`version` "0.1")

화면은 **`extraction`으로 칸 배치를 정하고**, 칸마다 `fields[path]`의 한국어 값과 `issues`·`terms`를 얹습니다 (`frontend/src/adapters/fromResult.js`).

```jsonc
{
 "version": "0.1",
 "meta": {"job_id", "file_name", "mode": "mock|model", "doc_type": "invoice|purchase_order",
          "input_kind": "pdf_text|pdf_scan|image", "pages": 1, "processing_ms", "stage_ms": {"ingest": 90, ...},
          "page_image": "/page/{id}", "explain_source": "mock|llm|template"},
 "extraction": { /* 스키마 v0.2 그대로 (영문 원본, 후처리 반영) */ },
 "key_date": {"kind": "due_date|latest_shipment_date|delivery_date", "label": "결제 기한", "value": "2024-10-21",
              "estimated": true, "basis": "Net 30", "d_day": 7},
 "issues": [{"id": "R-10:totals.total", "rule": "R-10", "severity": "error|warning", "title": "총액이 맞지 않아요",
             "message": "...", "fields": ["totals.total"], "values": {"computed": "15691.93", "document": "15961.93"}}],
 "fields": [{"path": "items[0].description", "group": "품목 1", "label": "품명", "raw": "Touring Bike TR-900",
             "ko": "여행용 자전거", "source": "format|raw|code_table|glossary|llm|needs_review|pending",
             "review_reason": null}],
 "terms": [{"id": "term_net_days", "ko": "30일 이내 지급 (Net 30)", "matched": "Net 30", "explain": "...",
            "category": "payment_term", "tier": "core", "paths": ["payment_terms"]}],   // 품목 용어(category product)는 뺌
 "explanation": {"text": "문단\n\n문단...", "term_spans": [{"start": 120, "end": 129, "term_id": "term_net_days"}]},
 "checklist": [{"dept": "finance|purchasing|production|logistics", "text": "...", "due": "2024-10-21",
                "due_text": null, "important": true, "needs_check": true, "source_fields": ["totals.total"],
                "rule_id": "CHK-03", "source": "llm", "evidence": "비고·요청 원문 문장 (source가 llm일 때)",
                "type": "action|check"}],
 "rules": [{"id": "CHK-03", "title": "...", "level": "확인 필요", "dept": ["경리"]}],
 "flags": [{"rule": "R-19", "path": "totals.subtotal", "action": "review", "reason": "..."}],
 "unmatched": ["처음 보는 표현 (용어집 보강용)"]
}
```

- `fields[].source`: `format` 숫자·날짜 형식만 바꿈 / `raw` 원문 그대로 / `code_table` 코드표(통화·나라 등) / `glossary` 용어집 / `llm` LLM 번역 / `needs_review` 번역했지만 확인 필요(`review_reason`) / `pending` 번역 못 함(LLM 없음)
- `issues`는 사람이 확인해야 할 것만 (후처리 flag 중 error·review, 문서 전체 `*` 제외) + 결제 기한 없음(V-01) + VLM 출력 JSON 을 고쳐 읽음(V-04, `fields` 빈 목록: 문서 끝부분 값이 빠졌을 수 있음) + 스캔·사진 발주서에서 최종 선적일·납기일이 둘 다 빔(V-06) + 비고·요청 사항에 프로그램에 내리는 듯한 지시 문구(V-07, 이 문구는 해설·할 일에 쓰지 않음). 원본 flag는 `flags`
- `key_date.estimated`: 문서에 날짜가 없어 결제 조건(Net N)으로 계산한 값
- `term_spans`: 해설 글에서 용어가 나온 위치 (화면 밑줄·설명 팝업용)
- `checklist`: `mock`은 목업, 그 밖은 송금 할 일(`rule_id` null) + 비고·요청 문장에서 LLM이 뽑은 할 일(`source: "llm"`, `evidence`: 원문 문장). 12-10 결정: 실제로 처리할 일만 내고 `type`은 모두 `action`. 대응 규칙 문장과 LLM의 확인·대조·비교·유의 문장(예전 `check` 확인할 것)은 내지 않는다(핵심 업무를 가림). 이미 결제된 송장은 송금 대신 "이미 결제된 송장이라 송금하지 않기 …" 한 줄. 화면은 12-10 전 결과의 `check` 항목도 걸러 보여 준다
