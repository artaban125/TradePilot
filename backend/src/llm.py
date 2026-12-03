"""로컬 LLM (A.X 4.0 Light, 4비트) 하나를 올려 두고 번역(LLM 1차)·해설(LLM 2차)이 같이 쓴다 (설계서 1장).
※ 12.03 ws157 model 모드에서 실행 확인. 이규남 님 LLM 1차 코드가 나오면 generate() 안만 바꾼다.
"""
from __future__ import annotations

import os
import threading

from config import LLM_MODEL, MODE

MAX_NEW_TOKENS = int(os.environ.get("LLM_MAX_NEW_TOKENS", "1200"))


class _Llm:
    _lock = threading.Lock()
    model = tok = None

    @classmethod
    def load(cls):
        with cls._lock:
            if cls.model is not None:
                return
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

            bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16)
            cls.tok = AutoTokenizer.from_pretrained(LLM_MODEL)
            cls.model = AutoModelForCausalLM.from_pretrained(LLM_MODEL, quantization_config=bnb, device_map="cuda:0").eval()


def load_model() -> None:
    if MODE == "model" and LLM_MODEL:
        _Llm.load()


def model_ready() -> bool:
    return MODE != "model" or not LLM_MODEL or _Llm.model is not None


def available() -> bool:
    return MODE == "model" and bool(LLM_MODEL)


def generate(system: str, user: str, max_new_tokens: int = MAX_NEW_TOKENS) -> str:
    import torch

    _Llm.load()
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    # transformers 5.x 는 apply_chat_template 이 dict(BatchEncoding)를 돌려준다 → return_dict=True 로 고정
    enc = _Llm.tok.apply_chat_template(msgs, add_generation_prompt=True, return_tensors="pt", return_dict=True).to(_Llm.model.device)
    with torch.inference_mode():
        out = _Llm.model.generate(**enc, max_new_tokens=max_new_tokens, do_sample=False)
    return _Llm.tok.decode(out[0, enc["input_ids"].shape[1]:], skip_special_tokens=True).strip()
