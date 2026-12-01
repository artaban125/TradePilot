"""김종호 train_qlora.py 를 프롬프트 s05 로 실행하는 연결 파일 (김종호 코드는 고치지 않음).

- train_qlora.py 는 scripts/prompt.py 의 PROMPTS 만 안다. s05 는 김종호 eval_v4/prompt_s05.py 에 있으므로
  prompt.PROMPTS 에 s05 를 넣은 뒤 train_qlora.main() 을 그대로 실행한다 (인자도 그대로 넘김).
- 메모리 부족 방지 (11-30 밤 4090 메모리 부족으로 11스텝째 멈춤. 학습 목록 최대 6,590토큰):
  입력이 MAX_SEQ 토큰을 넘으면 그 문서만 이미지 크기를 줄여 다시 만든다 (문서는 빼지 않음).
  환경변수 TP_MAX_SEQ 로 바꿀 수 있다 (0 이면 끔).

사용법 (서버, 저장소 최상위):
  PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  /data/dgu/miniconda3/envs/vlm-ft/bin/python members/knlee/vlm_ft/train_s05.py --model qwen25vl --prompt s05 ...
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "members/jongho/vlm_test/scripts"
EVAL_V4 = ROOT / "members/jongho/vlm_test/eval_v4"
sys.path[:0] = [str(SCRIPTS), str(EVAL_V4)]

import prompt  # noqa: E402
import prompt_s05  # noqa: E402

prompt.PROMPTS["s05"] = prompt_s05.ALL_PROMPTS["s05"]
print(f"[train_s05] prompt s05 = {prompt.PROMPTS['s05'][0]} ({len(prompt.PROMPTS['s05'][1])} chars)", flush=True)

import train_qlora  # noqa: E402

MAX_SEQ = int(os.environ.get("TP_MAX_SEQ", "5800"))
MIN_PIXELS = 600_000
_orig = train_qlora.build_example


def build_example_capped(row, processor, schema_prompt, max_pixels, assistant_ids):
    ex = _orig(row, processor, schema_prompt, max_pixels, assistant_ids)
    seq0 = n = ex["input_ids"].shape[1]
    mp = max_pixels
    while MAX_SEQ and n > MAX_SEQ and mp > MIN_PIXELS:
        # 이미지 토큰 ≈ 픽셀/784. 넘친 만큼(+여유 100) 픽셀을 줄인다.
        mp = max(MIN_PIXELS, int(mp - (n - MAX_SEQ + 100) * 784))
        ex = _orig(row, processor, schema_prompt, mp, assistant_ids)
        n = ex["input_ids"].shape[1]
    if n != seq0:
        print(f"[cap] {Path(row['doc_dir']).name} seq {seq0}->{n} max_pixels {max_pixels}->{mp}", flush=True)
    return ex


train_qlora.build_example = build_example_capped  # Rows.__getitem__ 과 [check] 가 이 이름을 찾아 쓴다

sys.argv = [str(SCRIPTS / "train_qlora.py")] + sys.argv[1:]
train_qlora.main()
