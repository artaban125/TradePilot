"""jsonl 평가 목록으로 VLM 추론 (문서마다 목록의 mode 사용). scripts/run_eval.py 의 함수를 그대로 불러 쓴다.

  python run_list.py --list members/jongho/vlm_test/eval_v4/data/eval_v4_dev.jsonl --prompt s05 \
         --out-dir members/jongho/vlm_test/eval_v4/results/qwen25vl_base_s05 [--limit-per-source N]
결과: <out-dir>/<source>/<doc_id>.json (이미 있으면 건너뜀)
"""
import argparse, collections, json, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / "scripts"))
sys.path.insert(0, str(HERE))
from run_eval import MODELS, MODES, build_inputs, load_image, parse_json  # noqa: E402
from prompt_s05 import ALL_PROMPTS, TEXT_HINT  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", required=True)
    ap.add_argument("--prompt", default="s05", choices=ALL_PROMPTS)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--model", default="qwen25vl", choices=MODELS)
    ap.add_argument("--adapter", help="PEFT 어댑터 폴더 (학습 후 평가)")
    ap.add_argument("--max-pixels", type=int, default=1_600_000)
    ap.add_argument("--max-new-tokens", type=int, default=2000)
    ap.add_argument("--limit-per-source", type=int, default=0)
    a = ap.parse_args()
    version, schema_prompt = ALL_PROMPTS[a.prompt]
    rows = [json.loads(l) for l in open(ROOT / a.list, encoding="utf-8")]
    if a.limit_per_source:
        seen = collections.Counter(); keep = []
        for r in rows:
            if seen[r["source"]] < a.limit_per_source:
                keep.append(r); seen[r["source"]] += 1
        rows = keep

    import torch
    from transformers import AutoModelForImageTextToText, AutoProcessor
    spec = MODELS[a.model]
    rev = {"revision": spec["revision"]} if spec["revision"] else {}
    pkw = dict(rev) | ({"max_patches": 6} if a.model == "internvl3" else {})
    processor = AutoProcessor.from_pretrained(spec["id"], **pkw)
    t0 = time.time()
    model = AutoModelForImageTextToText.from_pretrained(spec["id"], dtype=torch.bfloat16, device_map="cuda:0",
                                                        attn_implementation="sdpa", **rev)
    if a.adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, a.adapter)
    model = model.eval()
    out = ROOT / a.out_dir; out.mkdir(parents=True, exist_ok=True)
    (out / "run_config.json").write_text(json.dumps(vars(a) | {
        "model_id": spec["id"], "prompt_version": version, "n_docs": len(rows),
        "torch": torch.__version__, "transformers": __import__("transformers").__version__,
        "gpu": torch.cuda.get_device_name(0)}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[load] {time.time() - t0:.1f}s, GPU {torch.cuda.memory_allocated() / 2**30:.2f} GiB, docs {len(rows)}",
          flush=True)
    times = collections.defaultdict(list)
    for r in rows:
        f = out / r["source"] / f"{r['doc_id']}.json"
        if f.exists():
            continue
        f.parent.mkdir(parents=True, exist_ok=True)
        d = ROOT / r["doc_dir"]
        fname, use_text = MODES[r["mode"]]
        prompt = schema_prompt + (TEXT_HINT.format(text=(d / "pdf_text.txt").read_text(encoding="utf-8")) if use_text else "")
        inputs = build_inputs(processor, load_image(d / fname, a.max_pixels), prompt).to(model.device)
        if "pixel_values" in inputs:
            inputs["pixel_values"] = inputs["pixel_values"].to(torch.bfloat16)
        torch.cuda.synchronize(); t1 = time.time()
        with torch.inference_mode():
            gen = model.generate(**inputs, max_new_tokens=a.max_new_tokens, do_sample=False)
        torch.cuda.synchronize(); dt = time.time() - t1
        n_in = int(inputs["input_ids"].shape[1])
        raw = processor.batch_decode(gen[:, n_in:], skip_special_tokens=True)[0]
        rec = {"doc_id": r["doc_id"], "source": r["source"], "mode": r["mode"], "seconds": round(dt, 2),
               "input_tokens": n_in, "output_tokens": int(gen.shape[1] - n_in), "raw": raw}
        try:
            rec["pred"] = parse_json(raw)
        except Exception as e:  # noqa: BLE001
            rec["pred"], rec["parse_error"] = None, str(e)
        f.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        times[r["source"]].append(dt)
        print(f"[{r['source']}/{r['mode']}] {r['doc_id']} {dt:.1f}s out={rec['output_tokens']}"
              f"{' PARSE_ERROR' if rec['pred'] is None else ''}", flush=True)
    for s, v in times.items():
        print(f"[done] {s} {len(v)} docs, avg {sum(v) / len(v):.1f}s", flush=True)
    print(f"[peak GPU] {torch.cuda.max_memory_allocated() / 2**30:.2f} GiB", flush=True)


if __name__ == "__main__":
    main()
