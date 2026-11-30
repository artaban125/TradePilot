"""AI Hub 상업송장(Validation) 양식 분류 → train / dev / test / test_unseen 분할.

지시문: 이규남 「AI Hub 상업송장(검증용) 4090 서버 이전 및 분할 지시문」 3절.
데이터는 서버에만 있고 저장소에 넣지 않는다. 이 스크립트는 문서 ID 목록과 manifest만 만든다.

양식 분류 방법
- 라벨 JSON에는 '채워 넣은 값'의 글자·위치만 있고 인쇄된 양식(칸 제목·선)은 없다.
  값 위치는 문서마다 내용 길이에 따라 흔들려서, 양식 구분에는 **이미지의 인쇄 배치**를 쓴다.
- 이미지를 회색조 → 굵은 선만 남기기(MinFilter) → 50x70 칸 평균으로 줄여 배치 지문을 만든다.
- 스캔 밝기·그림자 차이를 없애려고 배경으로 나눈 '잉크' 지도로 지문을 만든다.
- 코사인 거리로 '대표 문서 기준 묶기'(leader clustering, 문턱 0.15) 후, 묶음 평균끼리 0.45 미만이면 합친다
  (scikit-learn 없이 numpy만 사용). 같은 인쇄 양식이라도 CamScanner 사진·흐린 스캔은 거리가 0.2~0.4까지 벌어지고,
  다른 양식끼리는 0.58 이상이라 0.45로 갈린다 (2026-11-30 Validation 2,604건 기준).
- 문서 수가 --min-template(기본 20) 미만인 묶음은 '기타(misc)'로 모은다. 대부분 마스킹된 실제 스캔 송장이다.

분할 (seed 42)
- test_unseen: 본 양식 1종 전체 + 기타(misc) 전체. 학습에 쓰지 않은 배치로 일반화를 잰다.
  본 양식 1종은 --unseen 으로 지정하거나, 지정하지 않으면 '가장 큰 양식을 뺀 것 중 다른 양식과 가장 먼 양식'.
- 나머지 본 양식: 양식마다 60 / 20 / 20 으로 train / dev / test.

사용 (서버):
    /data/dgu/miniconda3/envs/vlm-eval/bin/python members/hbj/aihub_split/split_commercial_invoice.py \
        --root /data/dgu/DA1_TradePilot_LLM_V1/TradePilot/data/aihub_commercial_invoice
출력: <root>/splits/{train,dev,test,test_unseen}.txt, manifest.json, template_samples/*.png, SPLIT_REPORT.md
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import random
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

FEAT_W, FEAT_H = 50, 70


def layout_feature(path: str) -> np.ndarray:
    """배치 지문. 스캔 밝기·그림자 차이를 없애려고 배경으로 나눈 뒤 진한 선·글자만 남긴다."""
    im = Image.open(path).convert("L")
    if im.width > im.height:
        im = im.rotate(90, expand=True)
    im = im.resize((400, 566))
    a = np.asarray(im, dtype=np.float32)
    bg = np.asarray(im.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.BoxBlur(10)), dtype=np.float32) + 1
    ink = (a / bg < 0.7).astype(np.float32)          # 배경보다 30% 이상 어두운 곳 = 잉크
    ink_im = Image.fromarray((ink * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))
    f = np.asarray(ink_im.resize((FEAT_W, FEAT_H), Image.BOX), dtype=np.float32) / 255.0
    f = f.ravel() - f.mean()
    n = np.linalg.norm(f)
    return f / n if n > 0 else f


def merge_close(X: np.ndarray, labels: np.ndarray, thr: float) -> np.ndarray:
    """묶음 평균끼리 거리가 thr 미만이면 합친다 (가장 가까운 쌍부터, 더 없을 때까지)."""
    labels = labels.copy()
    while True:
        ks = np.unique(labels)
        C = np.stack([X[labels == k].mean(0) for k in ks])
        C /= np.linalg.norm(C, axis=1, keepdims=True)
        D = 1 - C @ C.T
        np.fill_diagonal(D, np.inf)
        i, j = np.unravel_index(D.argmin(), D.shape)
        if D[i, j] >= thr:
            return labels
        labels[labels == ks[j]] = ks[i]


def leader_cluster(X: np.ndarray, thr: float, passes: int = 2) -> np.ndarray:
    """대표 문서 기준 묶기. 1차: 순서대로 가장 가까운 대표와 거리 < thr 이면 합류, 아니면 새 대표.
    2차 이후: 각 묶음 평균을 대표로 다시 배정 (순서 영향 줄이기)."""
    centers: list[np.ndarray] = []
    labels = np.empty(len(X), dtype=int)
    for i, x in enumerate(X):
        if centers:
            d = 1 - np.stack(centers) @ x
            j = int(d.argmin())
            if d[j] < thr:
                labels[i] = j
                continue
        centers.append(x.copy())
        labels[i] = len(centers) - 1
    for _ in range(passes - 1):
        C = []
        for k in range(labels.max() + 1):
            m = X[labels == k]
            if len(m):
                c = m.mean(0)
                C.append(c / np.linalg.norm(c))
        C = np.stack(C)
        D = 1 - X @ C.T
        best = D.argmin(1)
        new = np.where(D[np.arange(len(X)), best] < thr, best, -1)
        # 어느 대표와도 멀면 혼자 새 묶음
        nxt = C.shape[0]
        for i in np.where(new == -1)[0]:
            new[i] = nxt
            nxt += 1
        _, labels = np.unique(new, return_inverse=True)
    return labels


def contact_sheet(paths: list[str], out: Path, title: str) -> None:
    W, H = 300, 424
    sheet = Image.new("RGB", (W * len(paths), H + 24), "white")
    d = ImageDraw.Draw(sheet)
    for i, p in enumerate(paths):
        im = Image.open(p).convert("RGB")
        if im.width > im.height:
            im = im.rotate(90, expand=True)
        sheet.paste(im.resize((W, H)), (i * W, 24))
        d.text((i * W + 4, 4), Path(p).stem, fill="black")
    d.text((sheet.width - 200, 4), title, fill="red")
    sheet.save(out)


def write_report(out: Path, m: dict, tot: collections.Counter, unseen: str | None, n_docs: int) -> None:
    L = ["# AI Hub 상업송장(Validation) 양식 분류·분할 결과\n",
         f"- 생성: {m['created']} · 스크립트 `{m['script']}`",
         f"- 규칙: seed {m['rule']['seed']}, 묶기 문턱 {m['rule']['threshold']}, 합치기 문턱 {m['rule']['merge_threshold']}, "
         f"최소 양식 크기 {m['rule']['min_template']}, {m['rule']['ratio']}",
         f"- test_unseen: {m['rule']['test_unseen']}\n",
         "## 묶음별 문서 수\n", "| 묶음 | 문서 | 비율 |", "|---|---|---|"]
    for s in ("train", "dev", "test", "test_unseen"):
        L.append(f"| {s} | {tot[s]} | {tot[s] / n_docs:.1%} |")
    L += [f"| 합계 | {n_docs} | |\n", "## 양식별\n",
          "| 양식 | 문서 | 양식 안 평균 거리 | train | dev | test | test_unseen | INV01~05 분포 |", "|---|---|---|---|---|---|---|---|"]
    for t, v in m["templates"].items():
        b = v["by_split"]
        inv = " / ".join(str(v["by_inv"].get(f"INV0{i}", 0)) for i in range(1, 6))
        L.append(f"| {t} | {v['n']} | {v['mean_dist']} | {b.get('train', 0)} | {b.get('dev', 0)} | {b.get('test', 0)} | {b.get('test_unseen', 0)} | {inv} |")
    L += ["", "- 양식 표본 이미지: `template_samples/T*.png`, `misc.png`",
          "- INV01~05는 양식 구분이 아니라 파일을 나눈 묶음이다 (대부분 양식이 INV01~05에 고르게 퍼져 있음).",
          "- `misc`는 20건 미만 묶음을 모은 것으로, 대부분 마스킹·회전된 실제 스캔 송장이다. 배치가 제각각이라 test_unseen에 넣었다.",
          "- 금액·날짜가 무작위인 합성 문서라 검산(R-09·R-10) 평가와 해설 시연에는 쓰지 않는다.",
          "- `test`, `test_unseen`은 최종 보고 때 한 번만 쓴다. 프롬프트·후처리 개선 확인은 `dev`로 한다."]
    (out / "SPLIT_REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/data/dgu/DA1_TradePilot_LLM_V1/TradePilot/data/aihub_commercial_invoice")
    ap.add_argument("--out", default=None, help="기본: <root>/splits")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--threshold", type=float, default=0.15)
    ap.add_argument("--merge-threshold", type=float, default=0.45, help="묶음 평균끼리 이 거리 미만이면 합침")
    ap.add_argument("--min-template", type=int, default=20)
    ap.add_argument("--unseen", default=None, help="test_unseen으로 뺄 양식 ID (예: T3). 없으면 자동 선택")
    ap.add_argument("--workers", type=int, default=16)
    args = ap.parse_args()

    root = Path(args.root)
    out = Path(args.out) if args.out else root / "splits"
    (out / "template_samples").mkdir(parents=True, exist_ok=True)

    # 문서 목록 (라벨 기준, 이미지 짝 확인)
    docs = []
    for lab in sorted(root.glob("labels/INV*/*.json")):
        inv = lab.parent.name
        img = next((p for p in (root / "images" / inv / (lab.stem + e) for e in (".png", ".jpg")) if p.exists()), None)
        if img is None:
            raise SystemExit(f"이미지 없음: {lab}")
        docs.append((lab.stem, inv, str(img)))
    print(f"문서 {len(docs)}건")

    with ProcessPoolExecutor(args.workers) as ex:
        X = np.stack(list(ex.map(layout_feature, [d[2] for d in docs], chunksize=32)))
    raw = leader_cluster(X, args.threshold)
    raw = merge_close(X, raw, args.merge_threshold)

    # 큰 묶음부터 T1, T2 ... / 작은 묶음은 misc
    cnt = collections.Counter(raw)
    main_ids = [k for k, n in cnt.most_common() if n >= args.min_template]
    name = {k: f"T{i+1}" for i, k in enumerate(main_ids)}
    tmpl = [name.get(k, "misc") for k in raw]
    groups: dict[str, list[int]] = collections.defaultdict(list)
    for i, t in enumerate(tmpl):
        groups[t].append(i)
    order = [name[k] for k in main_ids] + (["misc"] if "misc" in groups else [])

    # 양식 안 거리 (품질 확인용) + 양식 평균끼리 거리
    stats, cent = {}, {}
    for t in order:
        idx = groups[t]
        c = X[idx].mean(0)
        c /= np.linalg.norm(c)
        cent[t] = c
        d = 1 - X[idx] @ c
        stats[t] = dict(n=len(idx), mean_dist=round(float(d.mean()), 4), max_dist=round(float(d.max()), 4))
    mains = [t for t in order if t != "misc"]
    between = {a: {b: round(float(1 - cent[a] @ cent[b]), 3) for b in mains if b != a} for a in mains}

    # test_unseen 양식 선택: 가장 큰 양식은 남기고, 나머지 중 다른 양식과 배치가 가장 다른 양식
    # (스캔 품질만 다른 묶음을 빼면 학습에서 스캔본을 못 보게 되므로 '배치 차이'로 고른다)
    if len(mains) < 4:
        unseen = None
        print(f"본 양식이 {len(mains)}종이라 test_unseen용 양식은 빼지 않음 (지시문: 4종 이상일 때)")
    elif args.unseen:
        unseen = args.unseen
    else:
        unseen = max(mains[1:], key=lambda t: min(between[t].values()))

    # 분할
    split_of = {}
    for t in order:
        ids = sorted(docs[i][0] for i in groups[t])
        if t == "misc" or t == unseen:
            for d in ids:
                split_of[d] = "test_unseen"
            continue
        rng = random.Random(f"{args.seed}-{t}")
        rng.shuffle(ids)
        n = len(ids)
        n_tr, n_dev = round(n * 0.6), round(n * 0.2)
        for j, d in enumerate(ids):
            split_of[d] = "train" if j < n_tr else "dev" if j < n_tr + n_dev else "test"

    for s in ("train", "dev", "test", "test_unseen"):
        (out / f"{s}.txt").write_text("\n".join(sorted(d for d, v in split_of.items() if v == s)) + "\n", encoding="utf-8")

    # 양식별 표본 이미지 (눈 확인용)
    rng = random.Random(args.seed)
    for t in order:
        idx = groups[t]
        pick = rng.sample(idx, min(len(idx), 8 if t == "misc" else 4))
        contact_sheet([docs[i][2] for i in pick], out / "template_samples" / f"{t}.png", f"{t} n={len(idx)}")

    inv_x = {t: dict(collections.Counter(docs[i][1] for i in groups[t])) for t in order}
    split_x = {t: dict(collections.Counter(split_of[docs[i][0]] for i in groups[t])) for t in order}
    manifest = {
        "created": dt.datetime.now().isoformat(timespec="seconds"),
        "script": "members/hbj/aihub_split/split_commercial_invoice.py",
        "rule": {"seed": args.seed, "threshold": args.threshold, "merge_threshold": args.merge_threshold, "min_template": args.min_template,
                 "feature": f"grayscale, MinFilter(3), {FEAT_W}x{FEAT_H} box mean, cosine",
                 "ratio": "train 0.6 / dev 0.2 / test 0.2 per template",
                 "test_unseen": f"template {unseen} (all) + misc (all)" if unseen else "misc (all)"},
        "templates": {t: {**stats[t], "by_inv": inv_x[t], "by_split": split_x[t]} for t in order},
        "template_distance": between,
        "docs": {docs[i][0]: {"template": tmpl[i], "split": split_of[docs[i][0]], "inv": docs[i][1]} for i in range(len(docs))},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    tot = collections.Counter(split_of.values())
    write_report(out, manifest, tot, unseen, len(docs))
    print(json.dumps({"templates": manifest["templates"], "split_total": tot, "unseen": unseen}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
