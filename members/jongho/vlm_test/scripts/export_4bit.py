"""LoRA 어댑터를 원본(bf16, InternVL3-8B 또는 Qwen2.5-VL-7B)에 병합해 저장하고, 그 병합 모델을 4비트(NF4)로 다시 저장한다.

  python export_4bit.py --adapter /data/dgu/models/internvl3-8b-qlora-v1/final \
      --merged-out /data/dgu/models/internvl3-8b-qlora-v1-merged-bf16 \
      --q4-out /data/dgu/models/internvl3-8b-qlora-v1-merged-4bit
4비트 설정은 학습(QLoRA)과 같다: NF4 + double quant, 계산 bf16, 비전 인코더·연결층·lm_head는 bf16 유지.
저장한 4비트 폴더는 config에 quantization_config가 들어 있어 BitsAndBytesConfig 없이 그대로 불러온다.
"""
import argparse, gc, json, sys, time
from pathlib import Path

import torch
from transformers import AutoModelForImageTextToText, AutoProcessor, BitsAndBytesConfig

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_eval import MODELS  # noqa: E402
SKIP = {"internvl3": ["vision_tower", "multi_modal_projector", "lm_head"], "qwen25vl": ["visual", "lm_head"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="internvl3", choices=SKIP)
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--merged-out", required=True)
    ap.add_argument("--q4-out", required=True)
    a = ap.parse_args()
    merged, q4 = Path(a.merged_out), Path(a.q4_out)
    BASE, REV = MODELS[a.model]["id"], MODELS[a.model]["revision"]
    cfg_f = Path(a.adapter).parent / "train_config.json"
    info = json.loads(cfg_f.read_text(encoding="utf-8")) if cfg_f.exists() else {}
    processor = AutoProcessor.from_pretrained(BASE, revision=REV)

    if not (merged / "config.json").exists():
        from peft import PeftModel
        t0 = time.time()
        model = AutoModelForImageTextToText.from_pretrained(BASE, revision=REV, dtype=torch.bfloat16, device_map="cuda:0")
        model = PeftModel.from_pretrained(model, a.adapter).merge_and_unload()
        model.save_pretrained(merged, max_shard_size="5GB")
        processor.save_pretrained(merged)
        print(f"[merged] saved {merged} ({time.time() - t0:.0f}s)", flush=True)
        del model; gc.collect(); torch.cuda.empty_cache()

    t0 = time.time()
    qcfg = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                              bnb_4bit_compute_dtype=torch.bfloat16,
                              llm_int8_skip_modules=SKIP[a.model])
    model = AutoModelForImageTextToText.from_pretrained(merged, dtype=torch.bfloat16, device_map="cuda:0",
                                                        quantization_config=qcfg)
    print(f"[4bit] loaded, GPU {torch.cuda.memory_allocated() / 2**30:.2f} GiB", flush=True)
    model.save_pretrained(q4, max_shard_size="5GB")
    processor.save_pretrained(q4)
    (q4 / "export_info.json").write_text(json.dumps({
        "base_model": BASE, "base_revision": REV, "adapter": a.adapter,
        "method": "LoRA merge into bf16 base -> bitsandbytes NF4 4bit (double quant, compute bf16)",
        "bf16_modules": SKIP[a.model],
        "prompt_version": info.get("prompt_version", "v2-20261127"), "max_pixels": 1_600_000,
        **({"max_patches": 6} if a.model == "internvl3" else {}),
        "torch": torch.__version__, "transformers": __import__("transformers").__version__,
        "bitsandbytes": __import__("bitsandbytes").__version__}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[4bit] saved {q4} ({time.time() - t0:.0f}s)", flush=True)


if __name__ == "__main__":
    main()
