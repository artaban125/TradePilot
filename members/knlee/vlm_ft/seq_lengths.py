"""학습 목록의 문서별 입력 길이(토큰 수)를 잰다 (GPU 안 씀). 메모리 부족 원인이 되는 긴 문서를 찾는 용도.

  python members/knlee/vlm_ft/seq_lengths.py --data data/train/tradepilot_ft_v4_pilot2k --out members/knlee/vlm_ft/logs/seq_lengths.tsv
"""
import argparse, json, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "members/jongho/vlm_test/scripts"
sys.path[:0] = [str(SCRIPTS), str(ROOT / "members/jongho/vlm_test/eval_v4")]

G = {}


def init(max_pixels):
    import prompt, prompt_s05
    prompt.PROMPTS["s05"] = prompt_s05.ALL_PROMPTS["s05"]
    import train_qlora
    from transformers import AutoProcessor
    spec = train_qlora.MODELS["qwen25vl"]
    proc = AutoProcessor.from_pretrained(spec["id"], revision=spec["revision"])
    G.update(tq=train_qlora, proc=proc, sp=prompt.PROMPTS["s05"][1], mp=max_pixels,
             aid=proc.tokenizer.encode("<|im_start|>assistant\n", add_special_tokens=False))


def one(row):
    ex = G["tq"].build_example(row, G["proc"], G["sp"], G["mp"], G["aid"])
    lab = ex["labels"][0]
    return ex["input_ids"].shape[1], int((lab != -100).sum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-pixels", type=int, default=1_600_000)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    rows = [json.loads(l) for l in open(Path(a.data) / "train.jsonl", encoding="utf-8")]
    t0 = time.time()
    with ProcessPoolExecutor(a.workers, initializer=init, initargs=(a.max_pixels,)) as ex:
        res = list(ex.map(one, rows, chunksize=8))
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("i\tseq\ttarget\tsource\tmode\tdoc_dir\n")
        for i, (r, (s, t)) in enumerate(zip(rows, res)):
            f.write(f"{i}\t{s}\t{t}\t{r.get('source')}\t{r.get('mode')}\t{r['doc_dir']}\n")
    seqs = sorted(s for s, _ in res)
    q = lambda p: seqs[min(len(seqs) - 1, int(p * len(seqs)))]
    print(f"{len(seqs)} docs {time.time() - t0:.0f}s  p50 {q(.5)} p90 {q(.9)} p99 {q(.99)} max {seqs[-1]}")
    for th in (6000, 7000, 8000, 9000, 10000, 12000):
        print(f"  > {th}: {sum(s > th for s in seqs)}")


if __name__ == "__main__":
    main()
