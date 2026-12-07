"""2026 시연 문서 만들기 (저장소 맨 위에서 실행, Chrome 필요).
paper_*.html → backend/mock/docs/2026/*.pdf → data/eval/demo_images_2026/*_스캔·사진.jpg
다시 만들면 파일 해시가 바뀌므로 backend/src/archive.py 의 DEMO_SHA256 도 바꿔야 한다."""
import hashlib, random, subprocess, sys, tempfile
from pathlib import Path
import pymupdf
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "members/knlee/synth_po"))
import degrade  # noqa: E402

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
NAMES = {"inv": "INV-26-1204_AtlasCycles", "err": "INV-26-1204_rev", "cond": "INV-26-1204_net15", "po": "PO-GBR-26-0457"}
PDF, IMG = ROOT / "backend/mock/docs/2026", ROOT / "data/eval/demo_images_2026"
IMG.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as prof:
    for k, name in NAMES.items():
        out = PDF / f"{name}.pdf"
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={prof}", "--no-pdf-header-footer",
                        "--virtual-time-budget=3000", f"--print-to-pdf={out}", (HERE / f"paper_{k}.html").as_uri()],
                       check=True, timeout=90, capture_output=True)
        with pymupdf.open(out) as d:
            page = lambda dpi: Image.frombytes("RGB", [(p := d[0].get_pixmap(dpi=dpi)).width, p.height], p.samples)  # noqa: E731
            s = page(200).convert("L").rotate(0.8, resample=Image.BICUBIC, fillcolor=255).filter(ImageFilter.GaussianBlur(0.3 if k in ("inv", "cond") else 0.6))  # 0.6이면 모델이 배송지를 못 읽음
            s.convert("RGB").save(IMG / f"{name}_스캔.jpg", quality=85)
            degrade.photo(page(150), random.Random(7)).save(IMG / f"{name}_사진.jpg", quality=80)
for f in sorted(PDF.glob("*.pdf")) + sorted(IMG.glob("*.jpg")):
    print(hashlib.sha256(f.read_bytes()).hexdigest(), f.name)
