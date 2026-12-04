"""합성 발주서 생성기.

예) python generate.py --out D:/synth_po_v1 --per-template 100 --workers 4
    python generate.py --out out_test --per-template 2 --templates P01_kr_classic,P05_de_bilingual

출력 (문서마다): <id>.html, <id>.pdf, <id>.gold.json, <id>_clean.png, [<id>_scan.jpg | <id>_photo.jpg], <id>.meta.json
전체: manifest.jsonl, summary.json
"""
import argparse
import collections
import hashlib
import json
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape  # noqa: E402
from PIL import Image  # noqa: E402

import build_doc  # noqa: E402
import check  # noqa: E402
import degrade  # noqa: E402
import profiles as PR  # noqa: E402
import render  # noqa: E402

ENV = Environment(loader=FileSystemLoader(str(HERE / "templates")), autoescape=select_autoescape(["j2", "html"]),
                  undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)


def doc_seed(base_seed, tid, idx, attempt):
    h = hashlib.md5(f"{base_seed}:{tid}:{idx}:{attempt}".encode()).hexdigest()
    return int(h[:8], 16)


def pick_render(rng, mix):
    r = rng.random()
    for name, p in mix:
        r -= p
        if r <= 0:
            return name
    return mix[-1][0]


_tls = threading.local()


def make_one(job, out, chrome, mix, max_attempts=4, date_mix=None, tag=""):
    tid, idx, split, base_seed = job
    doc_id = f"{tid}_{tag}{idx:04d}"      # tag: v1 과 이름이 겹치지 않게 (예: d2_)
    pool = "eval" if split == "eval" else "train"
    if not hasattr(_tls, "profile"):
        _tls.profile = out / "_chrome" / f"w{threading.get_ident()}"
        _tls.profile.mkdir(parents=True, exist_ok=True)
    last = None
    for attempt in range(max_attempts):
        seed = doc_seed(base_seed, tag + tid, idx, attempt)
        rng = random.Random(seed)
        d, S, meta = build_doc.Builder(rng, tid, pool, date_mix).build()
        rec = build_doc.Recorder()
        html = ENV.get_template(f"{tid}.html.j2").render(d=d, S=S, P=rec)
        gold = build_doc.assemble(rec.printed, len(d["lines"]))
        hp, pp = out / f"{doc_id}.html", out / f"{doc_id}.pdf"
        hp.write_text(html, encoding="utf-8")
        render.html_to_pdf(chrome, hp, pp, _tls.profile)
        pages, text = render.pdf_info(pp)
        probs = check.check_doc(gold, rec.printed, pages, text)
        if not probs:
            break
        last = probs
    else:
        return dict(doc_id=doc_id, template=tid, split=split, ok=False, problems=last[:8])

    (out / f"{doc_id}.gold.json").write_text(json.dumps(gold, ensure_ascii=False, indent=2), encoding="utf-8")
    meta.update(printed={k: list(v) for k, v in rec.printed.items()}, seed=seed, attempt=attempt)
    (out / f"{doc_id}.meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / f"{doc_id}.pdf_text.txt").write_text(render.pdf_text_layout(pp), encoding="utf-8")
    clean = out / f"{doc_id}_clean.png"
    render.pdf_to_png(pp, clean)
    kind = pick_render(rng, mix)
    if kind != "clean":
        img = Image.open(clean)
        fn = degrade.scan if kind == "scan" else degrade.photo
        fn(img, rng).save(out / f"{doc_id}_{kind}.jpg", quality=rng.randint(45, 80) if kind == "scan" else rng.randint(60, 88))
    return dict(doc_id=doc_id, template=tid, render=kind, seed=seed, split=split, pool=pool, ok=True,
                attempt=attempt, date_plan=meta.get("date_plan"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--per-template", type=int, default=10)
    ap.add_argument("--templates", default=",".join(PR.TEMPLATES))
    ap.add_argument("--eval-templates", default=",".join(PR.DEFAULT_EVAL_TEMPLATES),
                    help="평가 전용 양식 (학습에 안 씀, 값 목록도 평가용)")
    ap.add_argument("--dev-ratio", type=float, default=0.1, help="학습 양식 안에서 dev로 뗄 비율")
    ap.add_argument("--render-mix", default="clean:0.3,scan:0.45,photo:0.25")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--date-mix", default=None, choices=[None, "v2"],
                    help="v2: 최종 선적일을 머리말에도 둠 (profiles.DATE_V2_*). 없으면 v1 과 같은 결과")
    ap.add_argument("--tag", default="", help="문서 이름 앞에 붙임 (예: d2_). seed 에도 들어가 v1 과 다른 문서가 나온다")
    a = ap.parse_args()

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    chrome = render.find_chrome()
    mix = [(k, float(v)) for k, v in (x.split(":") for x in a.render_mix.split(","))]
    evals = {t for t in a.eval_templates.split(",") if t}
    tids = [t for t in a.templates.split(",") if t]
    for t in tids:
        if t not in PR.TEMPLATES:
            raise SystemExit(f"알 수 없는 템플릿: {t}")

    jobs = []
    for tid in tids:
        for i in range(a.per_template):
            if tid in evals:
                split = "eval"
            else:
                split = "dev" if random.Random(doc_seed(a.seed, a.tag + tid, i, "split")).random() < a.dev_ratio else "train"
            jobs.append((tid, i, split, a.seed))

    t0 = time.time()
    results = []
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(make_one, j, out, chrome, mix, date_mix=a.date_mix, tag=a.tag) for j in jobs]
        for k, f in enumerate(as_completed(futs), 1):
            try:
                results.append(f.result())
            except Exception as e:
                results.append(dict(ok=False, problems=[repr(e)]))
            if k % 20 == 0 or k == len(jobs):
                print(f"  {k}/{len(jobs)}  ({time.time() - t0:.0f}s)", flush=True)

    results.sort(key=lambda x: x.get("doc_id", ""))
    with open(out / "manifest.jsonl", "w", encoding="utf-8") as fh:
        for r in results:
            if r.get("ok"):
                fh.write(json.dumps({k: r.get(k) for k in ("doc_id", "template", "render", "seed", "split", "pool", "date_plan")},
                                    ensure_ascii=False) + "\n")
    ok = [r for r in results if r.get("ok")]
    fail = [r for r in results if not r.get("ok")]
    fill = collections.Counter()
    for r in ok:
        g = json.loads((out / f"{r['doc_id']}.gold.json").read_text(encoding="utf-8"))
        for k, v in (g.get("trade") or {}).items():
            if v is not None:
                fill["trade." + k] += 1
        for k in ("delivery_date", "carrier", "requested_by", "notes", "instructions", "bank"):
            if g.get(k):
                fill[k] += 1
        if g["parties"].get("deliver_to"):
            fill["parties.deliver_to"] += 1
        fill["other_fields(keys)"] += len(g["other_fields"])
    summary = dict(
        total=len(results), ok=len(ok), failed=len(fail), seconds=round(time.time() - t0, 1),
        by_split=collections.Counter(r["split"] for r in ok),
        by_template=collections.Counter(r["template"] for r in ok),
        by_render=collections.Counter(r["render"] for r in ok),
        by_date_plan=collections.Counter(str(r.get("date_plan")) for r in ok),
        retried=sum(1 for r in ok if r["attempt"] > 0),
        fill_counts=dict(fill), failures=fail[:20],
    )
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "failures"}, ensure_ascii=False, indent=1))
    for f in fail[:10]:
        print("FAIL", f)


if __name__ == "__main__":
    main()
