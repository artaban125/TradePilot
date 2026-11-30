"""깨끗한 이미지 → 스캔 / 사진 효과 (PIL + numpy만 사용)."""
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter


def _np_rng(rng):
    return np.random.default_rng(rng.randrange(2**32))


def scan(img: Image.Image, rng) -> Image.Image:
    nr = _np_rng(rng)
    g = img.convert("L")
    g = ImageEnhance.Contrast(g).enhance(rng.uniform(1.05, 1.5))
    g = ImageEnhance.Brightness(g).enhance(rng.uniform(0.92, 1.05))
    g = g.rotate(rng.uniform(-1.5, 1.5), resample=Image.BICUBIC, expand=False, fillcolor=255)
    if rng.random() < 0.5:  # 해상도 저하
        w, h = g.size
        s = rng.uniform(0.6, 0.85)
        g = g.resize((int(w * s), int(h * s)), Image.BILINEAR).resize((w, h), Image.BILINEAR)
    a = np.asarray(g).astype(np.float32)
    a += nr.normal(0, rng.uniform(3, 10), a.shape)
    if rng.random() < 0.6:  # 먼지 점
        n = int(a.size * rng.uniform(0.00005, 0.0003))
        ys, xs = nr.integers(0, a.shape[0], n), nr.integers(0, a.shape[1], n)
        a[ys, xs] = nr.uniform(0, 90, n)
    if rng.random() < 0.3:  # 가장자리 그림자
        w = a.shape[1]
        ramp = np.clip(np.linspace(0.75, 1.0, max(8, int(w * 0.04))), 0, 1)
        a[:, : len(ramp)] *= ramp
    g = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    g = g.filter(ImageFilter.GaussianBlur(rng.uniform(0.2, 0.8)))
    return g.convert("RGB")


def _coeffs(src, dst):
    m = []
    for (x, y), (u, v) in zip(dst, src):
        m.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        m.append([0, 0, 0, x, y, 1, -v * x, -v * y])
    A = np.array(m, dtype=np.float64)
    B = np.array(src, dtype=np.float64).reshape(8)
    return np.linalg.solve(A, B).tolist()


def photo(img: Image.Image, rng) -> Image.Image:
    nr = _np_rng(rng)
    w, h = img.size
    W, H = int(w * 1.1), int(h * 1.08)
    bg = tuple(int(c) for c in rng.choice([(176, 160, 132), (120, 110, 100), (200, 200, 195), (90, 70, 55)]))
    canvas = Image.new("RGB", (W, H), bg)
    j = lambda s: rng.uniform(0, s)
    ox, oy = (W - w) / 2, (H - h) / 2
    dst = [(ox + j(w * .04), oy + j(h * .03)), (ox + w - j(w * .04), oy + j(h * .03)),
           (ox + w - j(w * .02), oy + h - j(h * .02)), (ox + j(w * .02), oy + h - j(h * .02))]
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    warped = img.convert("RGB").transform((W, H), Image.PERSPECTIVE, _coeffs(src, dst), Image.BICUBIC, fillcolor=bg)
    mask = Image.new("L", (w, h), 255).transform((W, H), Image.PERSPECTIVE, _coeffs(src, dst), Image.BICUBIC, fillcolor=0)
    canvas.paste(warped, (0, 0), mask)
    a = np.asarray(canvas).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    cx, cy = rng.uniform(0.2, 0.8) * W, rng.uniform(0.1, 0.6) * H
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / max(W, H)
    light = np.clip(1.05 - dist * rng.uniform(0.3, 0.6), 0.6, 1.05)
    tint = np.array([rng.uniform(0.95, 1.03), rng.uniform(0.93, 1.0), rng.uniform(0.82, 0.95)])
    a = a * light[..., None] * tint
    a += nr.normal(0, rng.uniform(2, 6), a.shape)
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    out = out.filter(ImageFilter.GaussianBlur(rng.uniform(0.3, 0.9)))
    return out.resize((int(W * 0.95), int(H * 0.95)), Image.BILINEAR)
