"""김종호 train_qlora.py 의 학습 반복을 그대로 옮기고 '가장 좋은 시점 저장 + 조기 종료'를 더한 사본 (A100 최종 학습용).

김종호 원본(members/jongho/vlm_test/scripts/train_qlora.py)은 고치지 않는다. 모델 적재·LoRA·손실 마스크·
학습률 일정·한 스텝 계산은 원본과 같고, 아래만 다르다.

- 검증: --eval-every 스텝마다 val 손실을 잰다 (원본과 같음). 걸린 시간도 출력한다.
- best/: 지금까지 가장 낮은 val 손실일 때 어댑터를 <out>/best 에 덮어 저장하고 best.json 에 스텝을 남긴다.
- 조기 종료: val 손실이 가장 좋은 값보다 --es-tol(기본 2%) 넘게 높은 검증이 --es-patience(기본 3)번 쌓이면 멈춘다.
  best 가 새로 나오면 0으로 되돌린다. 2% 안쪽으로 오르내리는 검증은 세지도 되돌리지도 않는다
  (마지막 구간은 손실이 거의 줄지 않으므로 작은 흔들림에 멈추지 않게).
  멈추면 그 시점 어댑터를 <out>/final 에 저장하고 status.json 에 stopped_early=true 를 남긴다.
- 평가·서비스에는 <out>/best 를 쓴다. final 은 비교용.
- --keep-ckpt N: checkpoint-<step> 을 최근 N개만 남긴다 (0 = 모두, A100 휘발성 디스크 용량 대비).

train_s05.py 가 프롬프트(s05·s06)와 긴 문서 이미지 축소를 먼저 설정한 뒤 이 파일의 main() 을 부른다:
  python members/knlee/vlm_ft/train_s05.py --trainer es --model qwen25vl --prompt s06 --data ... --out ... \
         --epochs 1 --eval-every 25 --save-every 25 --val-n 150
"""
import argparse, json, math, random, shutil, time
from pathlib import Path

import train_qlora  # train_s05.py 가 sys.path 와 build_example(이미지 축소)을 먼저 맞춰 둔다
from prompt import PROMPTS
from run_eval import MODELS

SKIP_QUANT, TARGET_MODULES = train_qlora.SKIP_QUANT, train_qlora.TARGET_MODULES


class Rows:
    def __init__(self, rows, processor, schema_prompt, max_pixels, assistant_ids):
        self.rows, self.args = rows, (processor, schema_prompt, max_pixels, assistant_ids)

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        return train_qlora.build_example(self.rows[i], *self.args)  # 실행 때 이름을 찾음 → 이미지 축소판이 쓰임


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, help="train.jsonl / val.jsonl 이 있는 폴더")
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="qwen25vl", choices=SKIP_QUANT)
    ap.add_argument("--prompt", default="s06", choices=PROMPTS)
    ap.add_argument("--epochs", type=float, default=1)
    ap.add_argument("--max-steps", type=int, default=0, help="옵티마이저 스텝 상한 (시험용, 0=epochs 기준)")
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--grad-acc", type=int, default=16)
    ap.add_argument("--r", type=int, default=16)
    ap.add_argument("--alpha", type=int, default=32)
    ap.add_argument("--dropout", type=float, default=0.05)
    ap.add_argument("--warmup", type=float, default=0.03)
    ap.add_argument("--max-pixels", type=int, default=1_600_000)
    ap.add_argument("--max-patches", type=int, default=6)
    ap.add_argument("--eval-every", type=int, default=25)
    ap.add_argument("--save-every", type=int, default=25)
    ap.add_argument("--val-n", type=int, default=150)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--es-patience", type=int, default=3, help="나빠진 검증이 이 횟수 연속이면 멈춤 (0=끔)")
    ap.add_argument("--es-tol", type=float, default=0.02, help="가장 좋은 val 손실보다 이 비율 넘게 높아야 '나빠짐'")
    ap.add_argument("--keep-ckpt", type=int, default=0, help="checkpoint-* 최근 N개만 남김 (0=모두)")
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
    ex = train_qlora.build_example(train_rows[0], processor, schema_prompt, a.max_pixels, assistant_ids)
    lab = ex["labels"][0]; tgt = processor.tokenizer.decode(lab[lab != -100])
    assert tgt.startswith(train_rows[0]["target"][:50]), tgt[:120]
    print(f"[check] prompt={version} seq={ex['input_ids'].shape[1]} target_tokens={(lab != -100).sum().item()} "
          f"tail={tgt[-30:]!r}", flush=True)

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

    cfg = vars(a) | {"trainer": "knlee/train_es.py (train_qlora 사본 + best/조기 종료)",
                     "model_id": spec["id"], "revision": spec["revision"], "prompt_version": version,
                     "target_modules": TARGET_MODULES, "skip_quant": skip, "quant": "nf4+double_quant, bf16 compute",
                     "train_docs": len(train_rows), "val_docs": len(val_rows), "total_steps": total_steps,
                     "generation": {"do_sample": False, "max_new_tokens": 2000},
                     "torch": torch.__version__, "transformers": __import__("transformers").__version__,
                     "peft": __import__("peft").__version__, "bitsandbytes": __import__("bitsandbytes").__version__,
                     "gpu": torch.cuda.get_device_name(0)}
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

    st = {"step": 0, "total": total_steps, "best_step": None, "best_val": None, "bad_evals": 0, "stopped_early": False}

    def status(**kw):
        st.update(kw, time=time.strftime("%H:%M:%S"))
        (out / "status.json").write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")

    history = []

    def save_hist():
        (out / "history.json").write_text(json.dumps(history), encoding="utf-8")

    def evaluate(step):
        """검증 → best 갱신 → 나빠진 횟수 갱신. 멈춰야 하면 True."""
        tv = time.time(); v = val_loss(); dv = time.time() - tv
        history.append({"step": step, "val_loss": v})
        best = st["best_val"]
        if best is None or v < best:
            model.save_pretrained(out / "best")
            (out / "best.json").write_text(json.dumps({"step": step, "val_loss": v}), encoding="utf-8")
            status(best_step=step, best_val=v, bad_evals=0)
            mark = "BEST"
        elif v > best * (1 + a.es_tol):
            status(bad_evals=st["bad_evals"] + 1)
            mark = f"나빠짐 {st['bad_evals']}/{a.es_patience}"
        else:
            mark = f"2% 안쪽 (best {best:.4f} @ {st['best_step']})"   # 세지도, 0으로 되돌리지도 않음
        print(f"[val] step {step} loss {v:.4f} ({dv:.0f}s) {mark}", flush=True)
        save_hist()
        return a.es_patience > 0 and st["bad_evals"] >= a.es_patience

    def save_ckpt(step):
        model.save_pretrained(out / f"checkpoint-{step}")
        if a.keep_ckpt:
            ck = sorted(out.glob("checkpoint-*"), key=lambda p: int(p.name.split("-")[1]))
            for p in ck[: -a.keep_ckpt]:
                shutil.rmtree(p, ignore_errors=True)

    model.train()
    step, micro, seen, acc_loss, t_step = 0, 0, 0, 0.0, time.time()
    evaluate(0)
    stop = False
    while step < total_steps and not stop:
        for b in loader(train_rows, True):
            loss = model(**to_dev(b)).loss / a.grad_acc
            loss.backward()
            acc_loss += loss.item(); micro += 1; seen += 1
            if micro % a.grad_acc:
                continue
            torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad], 1.0)
            opt.step(); sched.step(); opt.zero_grad(set_to_none=True)
            step += 1
            dt = time.time() - t_step; t_step = time.time()
            mem = torch.cuda.max_memory_allocated() / 2**30
            print(f"[train] step {step}/{total_steps} ep {seen / len(train_rows):.2f} loss {acc_loss:.4f} "
                  f"lr {sched.get_last_lr()[0]:.2e} {dt:.1f}s/step peak {mem:.1f}GiB", flush=True)
            history.append({"step": step, "loss": acc_loss})
            status(step=step, loss=acc_loss, sec_per_step=round(dt, 1), peak_gib=round(mem, 1),
                   eta_min=round((total_steps - step) * dt / 60))
            acc_loss = 0.0
            last = step >= total_steps
            if step % a.eval_every == 0 or last:
                stop = evaluate(step)
            if (step % a.save_every == 0 or stop) and not last:
                save_ckpt(step)
            if last or stop:
                break
        micro, acc_loss = 0, 0.0   # 에포크 끝 자투리 묶음(16개 미만)은 버리고 다음 에포크를 새로 시작
        opt.zero_grad(set_to_none=True)

    model.save_pretrained(out / "final")
    save_hist()
    status(stopped_early=stop)
    print(f"[done] step {step}/{total_steps} best step {st['best_step']} val {st['best_val']:.4f}"
          f"{' (조기 종료)' if stop else ''}", flush=True)
    print("TRAIN_DONE", flush=True)


if __name__ == "__main__":
    main()
