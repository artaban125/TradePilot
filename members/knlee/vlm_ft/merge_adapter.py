"""LoRA 어댑터를 bf16 원본 Qwen2.5-VL-7B 에 병합해 새 모델 폴더로 저장 (4비트 '병합 후 양자화' 평가용).

  /data/dgu/miniconda3/envs/vlm-ft/bin/python members/knlee/vlm_ft/merge_adapter.py <어댑터 폴더> <저장 폴더>
- CPU 에서 병합한다 (GPU 를 쓰지 않음, RAM 약 20 GB). 저장 크기 약 16 GB.
- 원본 revision 은 cloud/model_revision.txt 와 같은 판을 쓴다.
"""
import sys
import time
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForImageTextToText, AutoProcessor

MODEL = "Qwen/Qwen2.5-VL-7B-Instruct"
REV = [l for l in (Path(__file__).parent / "cloud/model_revision.txt").read_text().splitlines()
       if l and not l.startswith("#")][0]

adapter, dst = sys.argv[1], Path(sys.argv[2])
t0 = time.time()
model = AutoModelForImageTextToText.from_pretrained(MODEL, revision=REV, dtype=torch.bfloat16, device_map="cpu")
model = PeftModel.from_pretrained(model, adapter).merge_and_unload()
dst.mkdir(parents=True, exist_ok=True)
model.save_pretrained(dst, safe_serialization=True)
AutoProcessor.from_pretrained(MODEL, revision=REV).save_pretrained(dst)
(dst / "MERGED_FROM.txt").write_text(f"base {MODEL}@{REV}\nadapter {adapter}\n", encoding="utf-8")
print(f"[merge] {adapter} -> {dst} ({time.time() - t0:.0f}s)", flush=True)
