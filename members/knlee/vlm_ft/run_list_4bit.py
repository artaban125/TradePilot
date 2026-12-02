"""김종호 eval_v4/run_list.py 를 '서비스 조건(4비트)'으로 실행하는 연결 파일 (김종호 코드는 고치지 않음).

run_list.py 는 모델을 bf16 으로만 올린다. 여기서는 AutoModelForImageTextToText.from_pretrained 를 감싸
학습(QLoRA)과 같은 4비트 NF4 설정(이중 양자화, bf16 계산, 비전 인코더·lm_head 는 bf16)을 넣은 뒤 run_list.main() 을 그대로 부른다.

두 가지 방식:
  A) 4비트 원본 + 어댑터:   --adapter <어댑터>                        (QLoRA 와 같은 모양)
  B) 병합 후 4비트:         TP_BASE=<merge_adapter.py 로 만든 병합 모델 폴더>, --adapter 없이
     (bf16 로 학습한 어댑터는 bf16 원본에 먼저 병합하고 4비트로 줄이는 편이 맞을 수 있어 둘 다 잰다)

사용 (서버, 저장소 최상위):
  /data/dgu/miniconda3/envs/vlm-ft/bin/python members/knlee/vlm_ft/run_list_4bit.py \
      --list members/knlee/vlm_ft/logs/unseen100.jsonl --prompt s06 --adapter <어댑터> --out-dir <결과>
결과 폴더에 quant.json(4비트 설정·방식)을 남긴다.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EVAL_V4 = ROOT / "members/jongho/vlm_test/eval_v4"
sys.path[:0] = [str(ROOT / "members/jongho/vlm_test/scripts"), str(EVAL_V4)]

import torch  # noqa: E402
import transformers  # noqa: E402
from transformers import BitsAndBytesConfig  # noqa: E402

BNB = dict(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
           bnb_4bit_compute_dtype=torch.bfloat16, llm_int8_skip_modules=["visual", "lm_head"])
BASE = os.environ.get("TP_BASE")          # 병합 모델 폴더 (방식 B)
_orig = transformers.AutoModelForImageTextToText.from_pretrained.__func__


def _from_pretrained_4bit(cls, name, *args, **kw):
    kw["quantization_config"] = BitsAndBytesConfig(**BNB)
    if BASE:
        name = BASE
        kw.pop("revision", None)
    print(f"[4bit] {name} nf4+double_quant (skip visual, lm_head)", flush=True)
    return _orig(cls, name, *args, **kw)


transformers.AutoModelForImageTextToText.from_pretrained = classmethod(_from_pretrained_4bit)

import run_list  # noqa: E402

sys.argv = [str(EVAL_V4 / "run_list.py")] + sys.argv[1:]
if "--adapter" in sys.argv and BASE:
    sys.exit("TP_BASE(병합 모델)와 --adapter 는 함께 쓰지 않음")
run_list.main()

out = None
if "--out-dir" in sys.argv:
    out = ROOT / sys.argv[sys.argv.index("--out-dir") + 1]
if out:
    (out / "quant.json").write_text(json.dumps(
        {"mode": "merged+4bit" if BASE else ("4bit+adapter" if "--adapter" in sys.argv else "4bit base"),
         "base": BASE, "bnb": {k: str(v) for k, v in BNB.items()},
         "bitsandbytes": __import__("bitsandbytes").__version__}, ensure_ascii=False, indent=1), encoding="utf-8")
