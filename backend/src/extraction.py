"""[2] VLM 추출 (W-04·W-05): 문서 이미지(+전자 PDF 텍스트 힌트) → 영문 추출 JSON (스키마 v0.2).

- mock 모드: backend/mock/demo_*.json 의 extraction 을 돌려준다. 파일 이름으로 시나리오를 고른다.
- model 모드: 김종호 님 평가 코드(members/jongho/vlm_test)의 입력 만들기·JSON 파싱·프롬프트를 그대로 쓰고,
  이규남 님 run_list_4bit.py 와 같은 4비트 NF4 설정으로 모델을 한 번만 올려 둔다 (설계서 6장 "GPU 상주").
  최종 모델(12-03 확정): models/qwen25vl-ft-v4-full5k-s06-bf16gc-merged, 프롬프트 s06.
"""
from __future__ import annotations

import json
import os
import sys
import threading
from pathlib import Path

from config import BACKEND, MODE, ROOT, VLM_MODEL
from errors import PipelineError

MOCK_DIR = BACKEND / "mock"
VLM_PROMPT = os.environ.get("VLM_PROMPT", "s06")
MAX_PIXELS = int(os.environ.get("VLM_MAX_PIXELS", "1600000"))
MAX_NEW_TOKENS = int(os.environ.get("VLM_MAX_NEW_TOKENS", "2000"))


# ------------------------------------------------------------------ 목업
def mock_name(file_name: str) -> str:
    """파일 이름으로 시연 시나리오 고르기: po/order → 발주서, rev/err → 금액 오류, net15/cond → 조건 모순, 나머지 → 정상 송장."""
    n = file_name.lower()
    if n.startswith("po") or "order" in n or "_po" in n:
        return "po"
    if "rev" in n or "err" in n:
        return "err"
    if "net15" in n or "cond" in n:
        return "cond"
    return "inv"


def load_mock(file_name: str) -> dict:
    return json.loads((MOCK_DIR / f"demo_{mock_name(file_name)}.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------------ 실제 모델
class _Vlm:
    _lock = threading.Lock()
    model = processor = None

    @classmethod
    def load(cls):
        with cls._lock:
            if cls.model is not None:
                return
            import torch
            from transformers import AutoModelForImageTextToText, AutoProcessor, BitsAndBytesConfig

            if not VLM_MODEL:
                raise PipelineError("ERR_INTERNAL", "VLM_MODEL 이 비어 있음 (.env)")
            bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                                     bnb_4bit_compute_dtype=torch.bfloat16, llm_int8_skip_modules=["visual", "lm_head"])
            cls.processor = AutoProcessor.from_pretrained(VLM_MODEL)
            cls.model = AutoModelForImageTextToText.from_pretrained(
                VLM_MODEL, dtype=torch.bfloat16, quantization_config=bnb, device_map="cuda:0", attn_implementation="sdpa").eval()

    @classmethod
    def ready(cls) -> bool:
        return cls.model is not None


def _jongho():
    p = [str(ROOT / "members/jongho/vlm_test/scripts"), str(ROOT / "members/jongho/vlm_test/eval_v4")]
    for x in p:
        if x not in sys.path:
            sys.path.insert(0, x)
    from run_eval import build_inputs, load_image, parse_json  # noqa: PLC0415
    from prompt_s05 import ALL_PROMPTS, TEXT_HINT  # noqa: PLC0415
    return build_inputs, load_image, parse_json, ALL_PROMPTS, TEXT_HINT


def _repair():
    """VLM 출력 JSON 복구 (한병준, 12-07 할 일 1). 경로로 직접 불러 sys.path 를 건드리지 않는다
    (그 폴더에는 후처리기 복사본도 있어, 원본 대신 불리면 안 됨)."""
    import importlib.util  # noqa: PLC0415
    if "repair_json" not in sys.modules:
        spec = importlib.util.spec_from_file_location("repair_json", ROOT / "members/hbj/vlm_post/scripts/repair_json.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        sys.modules["repair_json"] = mod
    return sys.modules["repair_json"].repair_json


def prompt_text() -> str | None:
    """후처리기가 '프롬프트 예시를 베낀 값'을 찾을 때 쓰는 프롬프트 글. 평가(score_list.py)와 같게 넘긴다."""
    return _jongho()[3][VLM_PROMPT][1] if MODE == "model" else None


def load_model() -> None:
    """서버 시작 때 한 번 (model 모드)."""
    if MODE == "model":
        _Vlm.load()


def model_ready() -> bool:
    return MODE != "model" or _Vlm.ready()


def extract(page_image: Path, pdf_text: str | None, file_name: str) -> tuple[dict, str | None]:
    """(추출 결과, 복구 설명). 복구 설명은 VLM 출력 JSON 을 고쳐 읽었을 때만 있다 (예: "닫는 괄호 1개 추가")."""
    if MODE != "model":
        return load_mock(file_name)["extraction"], None
    import torch

    build_inputs, load_image, _, prompts, text_hint = _jongho()
    _Vlm.load()
    prompt = prompts[VLM_PROMPT][1] + (text_hint.format(text=pdf_text) if pdf_text else "")
    inputs = build_inputs(_Vlm.processor, load_image(page_image, MAX_PIXELS), prompt).to(_Vlm.model.device)
    if "pixel_values" in inputs:
        inputs["pixel_values"] = inputs["pixel_values"].to(torch.bfloat16)
    with torch.inference_mode():
        gen = _Vlm.model.generate(**inputs, max_new_tokens=MAX_NEW_TOKENS, do_sample=False)
    raw = _Vlm.processor.batch_decode(gen[:, int(inputs["input_ids"].shape[1]):], skip_special_tokens=True)[0]
    return _read(raw)


def _read(raw: str) -> tuple[dict, str | None]:
    try:
        doc, note = _repair()(raw)       # 그대로 읽히면 note 는 None, 결과는 parse_json 과 같다
    except Exception as e:  # noqa: BLE001  복구도 못 함 → 화면에는 서버 오류와 같게 (UX 정의서 S4)
        raise PipelineError("ERR_INTERNAL", f"VLM JSON 파싱 실패: {e}") from e
    if not isinstance(doc, dict) or not any(str(v).strip() for v in doc.values() if v not in (None, [], {})):
        raise PipelineError("ERR_UNREADABLE", "추출한 값이 없음")
    return doc, note
