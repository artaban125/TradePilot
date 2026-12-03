"""로컬 LLM (A.X 4.0 Light, 4-bit). 번역(LLM1)과 해설(LLM2)이 같은 모델을 함께 쓴다.

- LocalLLM: 모델 하나. 여러 글을 한꺼번에 처리한다 (번역).
- load_model / model_ready / available / get / generate: 서버가 쓰는 함수. 모델을 한 번만 올려 두고 함께 쓴다.

모델 위치: 서버는 LLM_MODEL (config.py), 따로 실행할 때는 TRADEPILOT_LLM (없으면 저장소 옆 models/A.X-4.0-Light).
인터넷에 연결하지 않고 서버에 받아 둔 파일만 읽는다.
"""
from __future__ import annotations

import os
import threading
from pathlib import Path

import config

MODEL_DIR = Path(os.environ.get("TRADEPILOT_LLM") or config.LLM_MODEL or Path(__file__).resolve().parents[3] / "models" / "A.X-4.0-Light")


class LocalLLM:
    def __init__(self, model_dir: Path | str = MODEL_DIR, batch_size: int = 16):
        import torch
        from tokenizers import Tokenizer
        from transformers import AutoModelForCausalLM, BitsAndBytesConfig, PreTrainedTokenizerFast
        self.torch, self.batch_size = torch, batch_size
        # AutoTokenizer 를 쓰면 안 된다. transformers 5 가 A.X 토크나이저를 Qwen 방식으로 바꿔 읽어 '200' 을 '2','0','0' 으로 쪼개고,
        # 모델이 숫자를 틀린다 (200 → 2000). tokenizer.json 을 그대로 읽는 PreTrainedTokenizerFast 를 쓴다.
        self.tok = PreTrainedTokenizerFast.from_pretrained(model_dir, local_files_only=True, padding_side="left")
        probe = "Mountain-200 15,691.93 USD 전신환 송금 30일"
        if self.tok.encode(probe, add_special_tokens=False) != Tokenizer.from_file(str(Path(model_dir) / "tokenizer.json")).encode(
                probe, add_special_tokens=False).ids:
            raise RuntimeError("토크나이저가 원본과 다르게 읽혔습니다. 숫자가 바뀔 수 있어 중단합니다.")
        if self.tok.pad_token is None:
            self.tok.pad_token = self.tok.eos_token
        self.model = AutoModelForCausalLM.from_pretrained(
            model_dir, local_files_only=True, device_map={"": 0}, dtype=torch.bfloat16,
            quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                                                   bnb_4bit_compute_dtype=torch.bfloat16)).eval()

    def generate(self, chats: list[list[dict]], max_new_tokens: int = 256, temperature: float = 0.0) -> list[str]:
        """대화 여러 개를 한꺼번에 처리해 답만 돌려준다. 길이가 비슷한 것끼리 묶는다."""
        texts = [self.tok.apply_chat_template(c, add_generation_prompt=True, tokenize=False) for c in chats]
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
        out = [""] * len(texts)
        opt = {"do_sample": True, "temperature": temperature} if temperature > 0 else {"do_sample": False}
        for b in range(0, len(order), self.batch_size):
            idx = order[b:b + self.batch_size]
            enc = self.tok([texts[i] for i in idx], return_tensors="pt", padding=True, add_special_tokens=False).to(0)
            with self.torch.inference_mode():
                gen = self.model.generate(input_ids=enc["input_ids"], attention_mask=enc["attention_mask"],
                                          max_new_tokens=max_new_tokens, pad_token_id=self.tok.pad_token_id, **opt)
            for i, g in zip(idx, gen[:, enc["input_ids"].shape[1]:]):
                out[i] = self.tok.decode(g, skip_special_tokens=True).strip()
        return out


# ---------------------------------------------------------------- 서버용: 모델 하나를 올려 두고 함께 쓴다
MAX_NEW_TOKENS = int(os.environ.get("LLM_MAX_NEW_TOKENS", "1200"))
_lock = threading.Lock()
_shared: LocalLLM | None = None


def available() -> bool:
    return config.MODE == "model" and bool(config.LLM_MODEL)


def get() -> LocalLLM:
    global _shared
    with _lock:
        if _shared is None:
            _shared = LocalLLM(config.LLM_MODEL)
        return _shared


def load_model() -> None:
    if available():
        get()


def model_ready() -> bool:
    return not available() or _shared is not None


def generate(system: str, user: str, max_new_tokens: int = MAX_NEW_TOKENS) -> str:
    """한 번 묻고 답을 받는다 (해설)."""
    return get().generate([[{"role": "system", "content": system}, {"role": "user", "content": user}]], max_new_tokens)[0]
