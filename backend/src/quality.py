"""[1] 입력 처리 뒤 선명도 검사 (TC-08): 사람도 못 읽을 만큼 흐린 사진·스캔은 모델에 넣지 않고 ERR_UNREADABLE 로 돌려보낸다.

VLM 은 흐린 송장에서도 그럴듯한 값을 지어낸다 (12-07 TC-08: 가우스 흐림 14 송장 → 없는 발주서). 글자가 든 PDF 는 검사하지 않는다.
점수 (한병준 12-07 측정 방법):
  1. 흑백, 160만 픽셀을 넘으면 그 크기로 줄임 (LANCZOS)
  2. 3×3 중간값 필터 (잡음 제거)
  3. 라플라시안 (상하좌우 합 − 4×가운데)
  4. 64×64 조각마다 분산 → 95번째 백분위수
기준 15 (팀 결정 12-08): 정상 이미지 2,108장 최저 45, TC-08 흐린 송장 2. 심한 경우만 막는 안전장치다.
"""
from __future__ import annotations

from pathlib import Path

MAX_PIXELS = 1_600_000
TILE = 64
MIN_SCORE = 15.0
CHECK_KINDS = {"image", "pdf_scan"}


def sharpness(path: Path) -> float:
    import numpy as np
    from PIL import Image, ImageFilter

    with Image.open(path) as im:
        g = im.convert("L")
    if g.width * g.height > MAX_PIXELS:
        s = (MAX_PIXELS / (g.width * g.height)) ** 0.5
        g = g.resize((max(1, round(g.width * s)), max(1, round(g.height * s))), Image.LANCZOS)
    a = np.asarray(g.filter(ImageFilter.MedianFilter(3)), dtype=np.float64)
    if a.shape[0] < 3 or a.shape[1] < 3:
        return 0.0
    lap = a[:-2, 1:-1] + a[2:, 1:-1] + a[1:-1, :-2] + a[1:-1, 2:] - 4 * a[1:-1, 1:-1]
    h, w = (lap.shape[0] // TILE) * TILE, (lap.shape[1] // TILE) * TILE
    if not h or not w:
        return float(lap.var())
    tiles = lap[:h, :w].reshape(h // TILE, TILE, w // TILE, TILE).swapaxes(1, 2).reshape(-1, TILE * TILE)
    return float(np.percentile(tiles.var(axis=1), 95))


def check(info: dict) -> float | None:
    """사진·스캔이면 점수를 재고, 기준보다 낮으면 ERR_UNREADABLE. 반환: 점수 (검사하지 않았으면 None)."""
    from errors import PipelineError

    if info.get("kind") not in CHECK_KINDS:
        return None
    score = sharpness(info["page_image"])
    if score < MIN_SCORE:
        raise PipelineError("ERR_UNREADABLE", f"이미지가 너무 흐림 (선명도 {score:.1f}, 기준 {MIN_SCORE:.0f})",
                            {"sharpness": round(score, 1)})
    return score
