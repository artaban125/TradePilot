"""InternVL3-8B-hf / Qwen2.5-VL-7B QLoRA 파인튜닝 (RTX 4090 24GB 1장, --model 로 선택).

- 4비트 NF4(이중 양자화)로 언어 모델을 올리고, 비전 인코더·연결층·lm_head는 bf16 그대로 둔다.
- LoRA: 언어 모델 attention(q,k,v,o)·MLP(gate,up,down)만. 비전 인코더·연결층은 학습하지 않는다.
- 입력: run_eval.py 와 같은 프롬프트(prompt.py)·같은 이미지 축소(max_pixels)·같은 타일 수.
- 손실: 정답(assistant) 토큰에만 건다.
- 출력: <out>/checkpoint-<step>/ (PEFT 어댑터), <out>/final/, <out>/train_config.json, <out>/status.json

사용법 (저장소 최상위에서):
  python members/jongho/vlm_test/scripts/train_qlora.py --data data/train/tradepilot_ft_v1 \
         --out /data/dgu/models/internvl3-8b-qlora-v1 [--max-steps 20]   # 시험 학습
"""
import argparse, json, math, os, random, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prompt import PROMPTS, TEXT_HINT  # noqa: E402
from run_eval import MODELS, MODES, load_image  # noqa: E402

TARGET_MODULES = r"model\.language_model\.layers\.\d+\.(self_attn\.(q|k|v|o)_proj|mlp\.(gate|up|down)_proj)"
SKIP_QUANT = {  # 4비트로 바꾸지 않고 bf16 으로 두는 모듈 (비전 인코더·연결층·출력층)
    "internvl3": ["vision_tower", "multi_modal_projector", "lm_head"],
    "qwen25vl": ["visual", "lm_head"],          # Qwen 은 연결층(merger)이 visual 안에 있다
}


def build_example(row, processor, schema_prompt, max_pixels, assistant_ids):
    fname, use_text = MODES[row["mode"]]
    d = Path(row["doc_dir"])
    prompt = schema_prompt + (TEXT_HINT.format(text=(d / "pdf_text.txt").read_text(encoding="utf-8")) if use_text else "")
    img = load_image(d / fname, max_pixels)
    messages = [{"role": "user", "content": [{"type": "image", "image": img}, {"type": "text", "text": prompt}]},
                {"role": "assistant", "content": [{"type": "text", "text": row["target"]}]}]
    enc = processor.apply_chat_template(messages, tokenize=True, return_dict=True, return_tensors="pt")
    ids = enc["input_ids"][0].tolist()
    # 마지막 "<|im_start|>assistant\n" 뒤부터가 정답 → 그 앞은 손실에서 제외
    n = len(assistant_ids)
    start = max(i for i in range(len(ids) - n + 1) if ids[i:i + n] == assistant_ids) + n
    labels = enc["input_ids"].clone()
    labels[:, :start] = -100
    enc["labels"] = labels
    return dict(enc)


class Rows:
    def __init__(self, rows, processor, schema_prompt, max_pixels, assistant_ids):
        self.rows, self.args = rows, (processor, schema_prompt, max_pixels, assistant_ids)

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        return build_example(self.rows[i], *self.args)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, help="train.jsonl / val.jsonl 이 있는 폴더")
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="internvl3", choices=SKIP_QUANT)
    ap.add_argument("--prompt", default="v2", choices=PROMPTS)
    ap.add_argument("--epochs", type=float, default=2)
    ap.add_argument("--max-steps", type=int, default=0, help="옵티마이저 스텝 상한 (시험 학습용, 0=epochs 기준)")
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--grad-acc", type=int, default=16)
    ap.add_argument("--r", type=int, default=16)
    ap.add_argument("--alpha", type=int, default=32)
    ap.add_argument("--dropout", type=float, default=0.05)
    ap.add_argument("--warmup", type=float, default=0.03)
    ap.add_argument("--max-pixels", type=int, default=1_600_000)
    ap.add_argument("--max-patches", type=int, default=6)
    ap.add_argument("--eval-every", type=int, default=50)
    ap.add_argument("--save-every", type=int, default=50)
    ap.add_argument("--val-n", type=int, default=100)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()

    import torch
    from torch.utils.data import DataLoader
    from transformers import AutoModelForImageTextToText, AutoProcessor, BitsAndBytesConfig, get_cosine_schedule_with_warmup
    from peft import LoraConfig, get_peft_model

    random.seed(a.seed); torch.manual_seed(a.seed)
    spec = MODELS[a.model]
    skip = SKIP_QUANT[a.model]
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    version, schema_prompt = PROMPTS[a.prompt]

    pkw = {"max_patches": a.max_patches} if a.model == "internvl3" else {}
    processor = AutoProcessor.from_pretrained(spec["id"], revision=spec["revision"], **pkw)
    assistant_ids = processor.tokenizer.encode("<|im_start|>assistant\n", add_special_tokens=False)
    load = lambda name: [json.loads(l) for l in open(Path(a.data) / name, encoding="utf-8")]
    train_rows, val_rows = load("train.jsonl"), load("val.jsonl")[: a.val_n]

    # 손실 마스크 확인: 정답 토큰을 디코딩하면 정답 JSON + 종료 토큰이어야 한다
    ex = build_example(train_rows[0], processor, schema_prompt, a.max_pixels, assistant_ids)
    lab = ex["labels"][0]; tgt = processor.tokenizer.decode(lab[lab != -100])
    assert tgt.startswith(train_rows[0]["target"][:50]), tgt[:120]
    print(f"[check] seq={ex['input_ids'].shape[1]} target_tokens={(lab != -100).sum().item()} tail={tgt[-30:]!r}", flush=True)

    bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                             bnb_4bit_compute_dtype=torch.bfloat16, llm_int8_skip_modules=skip)
    t0 = time.time()
    model = AutoModelForImageTextToText.from_pretrained(
        spec["id"], revision=spec["revision"], quantization_config=bnb, dtype=torch.bfloat16,
        device_map="cuda:0", attn_implementation="sdpa")
    for p in model.parameters():
        p.requires_grad_(False)
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.enable_input_require_grads()
    model.config.use_cache = False
    model = get_peft_model(model, LoraConfig(r=a.r, lora_alpha=a.alpha, lora_dropout=a.dropout,
                                             target_modules=TARGET_MODULES, bias="none", task_type="CAUSAL_LM"))
    n_train = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"[load] {time.time() - t0:.1f}s, GPU {torch.cuda.memory_allocated() / 2**30:.2f} GiB, "
          f"trainable {n_train / 1e6:.1f}M", flush=True)

    steps_per_epoch = math.ceil(len(train_rows) / a.grad_acc)
    total_steps = a.max_steps or math.ceil(steps_per_epoch * a.epochs)
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=a.lr, weight_decay=0.0)
    sched = get_cosine_schedule_with_warmup(opt, max(1, int(total_steps * a.warmup)), total_steps)

    cfg = vars(a) | {"model_id": spec["id"], "revision": spec["revision"], "prompt_version": version,
                     "target_modules": TARGET_MODULES, "skip_quant": skip, "quant": "nf4+double_quant, bf16 compute",
                     "train_docs": len(train_rows), "val_docs": len(val_rows), "total_steps": total_steps,
                     "generation": {"do_sample": False, "max_new_tokens": 2000},
                     "torch": torch.__version__, "transformers": __import__("transformers").__version__,
                     "peft": __import__("peft").__version__, "bitsandbytes": __import__("bitsandbytes").__version__}
    (out / "train_config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")

    def loader(rows, shuffle):
        return DataLoader(Rows(rows, processor, schema_prompt, a.max_pixels, assistant_ids), batch_size=None,
                          shuffle=shuffle, num_workers=a.workers, persistent_workers=False)

    def to_dev(b):
        b = {k: v.to(model.device) for k, v in b.items()}
        if "pixel_values" in b:
            b["pixel_values"] = b["pixel_values"].to(torch.bfloat16)
        return b

    @torch.no_grad()
    def val_loss():
        model.eval(); tot = n = 0
        for b in loader(val_rows, False):
            tot += model(**to_dev(b)).loss.item(); n += 1
        model.train()
        return tot / max(n, 1)

    def status(**kw):
        (out / "status.json").write_text(json.dumps(kw, ensure_ascii=False), encoding="utf-8")

    model.train()
    step, micro, acc_loss, t_step = 0, 0, 0.0, time.time()
    history = []
    v0 = val_loss()
    print(f"[val] step 0 loss {v0:.4f}", flush=True)
    history.append({"step": 0, "val_loss": v0})
    epoch = 0
    while step < total_steps:
        for b in loader(train_rows, True):
            loss = model(**to_dev(b)).loss / a.grad_acc
            loss.backward()
            acc_loss += loss.item(); micro += 1
            if micro % a.grad_acc:
                continue
            torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad], 1.0)
            opt.step(); sched.step(); opt.zero_grad(set_to_none=True)
            step += 1
            dt = time.time() - t_step; t_step = time.time()
            mem = torch.cuda.max_memory_allocated() / 2**30
            print(f"[train] step {step}/{total_steps} ep {epoch + micro / len(train_rows):.2f} loss {acc_loss:.4f} "
                  f"lr {sched.get_last_lr()[0]:.2e} {dt:.1f}s/step peak {mem:.1f}GiB", flush=True)
            history.append({"step": step, "loss": acc_loss})
            status(step=step, total=total_steps, loss=acc_loss, sec_per_step=round(dt, 1), peak_gib=round(mem, 1),
                   eta_min=round((total_steps - step) * dt / 60), time=time.strftime("%H:%M:%S"))
            acc_loss = 0.0
            if step % a.eval_every == 0 or step == total_steps:
                v = val_loss(); history.append({"step": step, "val_loss": v})
                print(f"[val] step {step} loss {v:.4f}", flush=True)
            if step % a.save_every == 0 or step == total_steps:
                model.save_pretrained(out / (f"checkpoint-{step}" if step < total_steps else "final"))
                (out / "history.json").write_text(json.dumps(history), encoding="utf-8")
            if step >= total_steps:
                break
        epoch += 1
        micro = 0
    print("TRAIN_DONE", flush=True)


if __name__ == "__main__":
    main()
