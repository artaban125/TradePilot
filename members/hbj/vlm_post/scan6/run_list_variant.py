"""할 일 6: 스캔 이미지의 밝은 배경·잡음을 흰색으로 바꾼 뒤(밝기 190 넘으면 255) 평가 목록을 다시 추론한다.

이규남 run_list_4bit.py 와 같은 4비트 NF4 설정(방식 B: 병합 모델)으로 김종호 run_list.main() 을 그대로 부르고,
run_list.load_image 만 감싸 scan.jpg 일 때 흰 배경 처리를 넣는다 (pdf.png 는 그대로). 원본 코드는 고치지 않는다.

  cd <저장소 또는 /tmp/hbj_eval>; TP_BASE=<병합 모델> /data/dgu/miniconda3/envs/tp-serve/bin/python \
      members/hbj/vlm_post/scan6/run_list_white.py --list <스캔만 모은 목록> --prompt s06 --out-dir <결과>
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVAL_V4 = ROOT / "members/jongho/vlm_test/eval_v4"
sys.path[:0] = [str(ROOT / "members/jongho/vlm_test/scripts"), str(EVAL_V4)]

import torch  # noqa: E402
import transformers  # noqa: E402
from transformers import BitsAndBytesConfig  # noqa: E402

BNB = dict(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
           bnb_4bit_compute_dtype=torch.bfloat16, llm_int8_skip_modules=["visual", "lm_head"])
BASE = os.environ["TP_BASE"]
_orig = transformers.AutoModelForImageTextToText.from_pretrained.__func__


def _from_pretrained_4bit(cls, name, *args, **kw):
    kw["quantization_config"] = BitsAndBytesConfig(**BNB)
    kw.pop("revision", None)
    return _orig(cls, BASE, *args, **kw)


transformers.AutoModelForImageTextToText.from_pretrained = classmethod(_from_pretrained_4bit)

import run_list  # noqa: E402

_load = run_list.load_image


def whiten(img):
    g = img.convert("L").point(lambda v: 255 if v > 190 else v)
    return g.convert("RGB")


def load_image(path, max_pixels):
    """run_eval.load_image 과 같고, scan.jpg 는 줄이기 전에 흰 배경 처리 (run_variants.py scan_white 와 같은 순서)."""
    if Path(path).name != "scan.jpg":
        return _load(path, max_pixels)
    import math
    from PIL import Image
    img = whiten(Image.open(path))
    w, h = img.size
    if w * h > max_pixels:
        s = math.sqrt(max_pixels / (w * h))
        img = img.resize((int(w * s), int(h * s)), Image.LANCZOS)
    return img


if os.environ.get("TP_WHITE") == "1":
    run_list.load_image = load_image
if os.environ.get("TP_EXTRA_RULE"):
    p = run_list.ALL_PROMPTS["s06"]
    run_list.ALL_PROMPTS["s06x"] = (p[0] + " + " + os.environ["TP_EXTRA_RULE"][:40], p[1] + chr(10) + os.environ["TP_EXTRA_RULE"])
sys.argv = [str(EVAL_V4 / "run_list.py")] + sys.argv[1:]
run_list.main()
