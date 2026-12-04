"""12-07 작업지시 할 일 6 (한병준): 스캔·사진 시연 문서에서 틀린 칸의 원인 찾기.

시연 문서 4건(backend/mock/docs)마다 같은 모델·프롬프트(서비스와 같은 4비트 NF4, s06)로 입력만 바꿔 돌린다.
  pdf_text   : PDF 200dpi 그림 + PDF 글자 힌트 (서비스 PDF 경로와 같음)
  pdf_img    : PDF 200dpi 그림만 (글자 힌트 없음) → 글자 힌트가 맞힌 것인지 본다
  pdf_gray   : PDF 150dpi 흑백 그림만 (기울임·잡음 없음) → 흑백·해상도 탓인지 본다
  scan       : 스캔 이미지 그대로 (서비스 이미지 경로와 같음, max_pixels 1.6M)
  scan_deskew: 스캔 기울기를 바로잡은 것 (투영 분산이 가장 큰 각도, ±2°)
  scan_full  : 스캔을 줄이지 않음 (max_pixels 2.4M)
  photo      : 사진 이미지 그대로
  scan_median: 스캔에 3×3 중간값 필터 (점 잡음 지우기)
  scan_white : 밝은 배경·잡음을 흰색으로 (밝기 190 넘으면 255)
  scan_clean : 기울기 바로잡기 + 중간값 + 흰 배경 (전처리 제안 후보)
결과: --out 폴더에 변형마다 raw·doc JSON, 맨 끝에 핵심 칸 표 (summary.md).
GPU 한 장, VLM 4비트 약 6.5GB. 서비스 화면(약 11GB)과 함께 돌 수 있음. 한 번에 하나만.

  cd <저장소>; /data/dgu/miniconda3/envs/tp-serve/bin/python members/hbj/vlm_post/scan6/run_variants.py \
      --model /data/dgu/DA1_TradePilot_LLM_V1/models/qwen25vl-ft-v4-full5k-s06-bf16gc-merged \
      --images data/eval/demo_images_20261204 --out /tmp/hbj_scan6
"""
from __future__ import annotations

import argparse, json, math, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
for p in (ROOT / "members/jongho/vlm_test/scripts", ROOT / "members/jongho/vlm_test/eval_v4"):
    sys.path.insert(0, str(p))
from run_eval import build_inputs  # noqa: E402  (원본: 서비스와 같은 입력 만들기)
from prompt_s05 import ALL_PROMPTS, TEXT_HINT  # noqa: E402

sys.path.insert(0, str(HERE.parent / "scripts"))
from repair_json import repair_json  # noqa: E402

DOCS = ["PO-GBR-24-0457", "INV-24-0917_AtlasCycles", "INV-24-0917_net15", "INV-24-0917_rev"]
KEYS = ["delivery_date", "trade.latest_shipment_date", "parties.ship_to.name", "parties.ship_to.city",
        "parties.ship_to.country", "parties.deliver_to.name", "totals.taxes.0.rate", "instructions", "notes"]


def deskew(img, span=2.0, step=0.1):
    """흑백으로 바꿔 각도마다 가로 투영(줄별 검은 점 수)의 분산을 재고, 가장 큰 각도로 돌린다. (각도, 그림)"""
    import numpy as np
    from PIL import Image
    g = img.convert("L")
    small = g.resize((g.width // 2, g.height // 2))
    ink = Image.fromarray(((np.asarray(small) < 128) * 255).astype("uint8"))   # 먼저 흑백으로: 돌릴 때 번짐이 0°만 유리하게 만들지 않게
    best = (0.0, -1)
    a = -span
    while a <= span + 1e-9:
        r = np.asarray(ink.rotate(a, resample=Image.NEAREST, fillcolor=0)) > 0
        v = r.sum(axis=1).var()
        if v > best[1]:
            best = (round(a, 2), v)
        a += step
    ang = best[0]
    return ang, img.rotate(ang, resample=Image.BICUBIC, fillcolor=(255, 255, 255), expand=False)


def clean(img, median=True, white=True):
    """스캔 잡음 지우기: 3×3 중간값 필터, 밝은 배경을 흰색으로."""
    from PIL import ImageFilter
    g = img.convert("L")
    if median:
        g = g.filter(ImageFilter.MedianFilter(3))
    if white:
        g = g.point(lambda v: 255 if v > 190 else v)
    return g.convert("RGB")


def get(d, path):
    cur = d
    for k in path.split("."):
        if isinstance(cur, list):
            cur = cur[int(k)] if k.isdigit() and int(k) < len(cur) else None
        elif isinstance(cur, dict):
            cur = cur.get(k)
        else:
            return None
    return cur


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--images", required=True, help="스캔·사진 jpg 폴더 (저장소 기준 또는 절대 경로)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--prompt", default="s06")
    ap.add_argument("--only", nargs="*", help="이 변형만 (예: scan scan_deskew)")
    ap.add_argument("--docs", nargs="*", default=DOCS, help="이 문서만")
    ap.add_argument("--extra-rule", default="", help="프롬프트 끝(PDF 글자 힌트 앞)에 붙일 규칙 한 줄 (프롬프트 시험용)")
    ap.add_argument("--tag", default="", help="결과 파일 이름 뒤에 붙일 말")
    a = ap.parse_args()

    import fitz, torch
    from PIL import Image
    from transformers import AutoModelForImageTextToText, AutoProcessor, BitsAndBytesConfig

    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    imgs = Path(a.images) if Path(a.images).is_absolute() else ROOT / a.images
    bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                             bnb_4bit_compute_dtype=torch.bfloat16, llm_int8_skip_modules=["visual", "lm_head"])
    proc = AutoProcessor.from_pretrained(a.model)
    model = AutoModelForImageTextToText.from_pretrained(a.model, dtype=torch.bfloat16, quantization_config=bnb,
                                                        device_map="cuda:0", attn_implementation="sdpa").eval()
    prompt = ALL_PROMPTS[a.prompt][1] + ((chr(10) + a.extra_rule) if a.extra_rule else "")

    def run(img, text=None):
        p = prompt + (TEXT_HINT.format(text=text) if text else "")
        inputs = build_inputs(proc, img, p).to(model.device)
        if "pixel_values" in inputs:
            inputs["pixel_values"] = inputs["pixel_values"].to(torch.bfloat16)
        t0 = time.time()
        with torch.inference_mode():
            gen = model.generate(**inputs, max_new_tokens=2000, do_sample=False)
        raw = proc.batch_decode(gen[:, int(inputs["input_ids"].shape[1]):], skip_special_tokens=True)[0]
        try:
            doc, note = repair_json(raw)
        except Exception as e:  # noqa: BLE001
            doc, note = None, f"파싱 실패: {e}"
        return raw, doc, note, round(time.time() - t0, 1), int(inputs["pixel_values"].shape[0])

    rows = []
    for name in a.docs:
        pdf = fitz.open(ROOT / "backend/mock/docs" / f"{name}.pdf")
        page = pdf[0]
        text = page.get_text("text").strip()
        pix = page.get_pixmap(dpi=200)
        pdf200 = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        pix = page.get_pixmap(dpi=150, colorspace=fitz.csGRAY)
        gray150 = Image.frombytes("L", (pix.width, pix.height), pix.samples).convert("RGB")
        scan = Image.open(imgs / f"{name}_스캔.jpg").convert("RGB")
        photo = Image.open(imgs / f"{name}_사진.jpg").convert("RGB")
        ang, scan_fix = deskew(scan)
        variants = {
            "pdf_text": (load_image_obj(pdf200, 1600000), text),
            "pdf_img": (load_image_obj(pdf200, 1600000), None),
            "pdf_gray": (load_image_obj(gray150, 1600000), None),
            "scan": (load_image_obj(scan, 1600000), None),
            "scan_deskew": (load_image_obj(scan_fix, 1600000), None),
            "scan_full": (load_image_obj(scan, 2400000), None),
            "photo": (load_image_obj(photo, 1600000), None),
            "scan_median": (load_image_obj(clean(scan, white=False), 1600000), None),
            "scan_white": (load_image_obj(clean(scan, median=False), 1600000), None),
            "scan_clean": (load_image_obj(clean(scan_fix), 1600000), None),
        }
        for v, (img, txt) in variants.items():
            if a.only and v not in a.only:
                continue
            raw, doc, note, sec, patches = run(img, txt)
            (out / f"{name}__{v}{a.tag}.json").write_text(json.dumps({"raw": raw, "doc": doc, "repair": note, "sec": sec,
                                                               "size": img.size, "patches": patches,
                                                               "deskew_angle": ang if v == "scan_deskew" else None},
                                                              ensure_ascii=False, indent=1), encoding="utf-8")
            rows.append((name, v, img.size, sec, {k: get(doc or {}, k) for k in KEYS}))
            print(name, v, img.size, f"{sec}s", {k: get(doc or {}, k) for k in KEYS[:6]}, flush=True)
        print(f"{name}: 스캔 기울기 추정 {ang}°", flush=True)

    md = ["| 문서 | 입력 | 크기 | 초 | " + " | ".join(KEYS) + " |", "|" + "---|" * (len(KEYS) + 4)]
    for name, v, size, sec, vals in rows:
        md.append(f"| {name} | {v} | {size[0]}×{size[1]} | {sec} | " +
                  " | ".join("—" if vals[k] in (None, "") else str(vals[k])[:40] for k in KEYS) + " |")
    (out / (f"summary{a.tag}_" + "_".join(a.only) + ".md" if a.only else f"summary{a.tag}.md")).write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


def load_image_obj(img, max_pixels):
    """run_eval.load_image 과 같은 줄이기 (파일 대신 그림을 받음)."""
    from PIL import Image
    w, h = img.size
    if w * h > max_pixels:
        s = math.sqrt(max_pixels / (w * h))
        img = img.resize((int(w * s), int(h * s)), Image.LANCZOS)
    return img


if __name__ == "__main__":
    main()
