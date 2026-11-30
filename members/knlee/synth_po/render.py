"""HTML → PDF (Chrome/Chromium 헤드리스) → PNG (PyMuPDF)."""
import os
import platform
import shutil
import subprocess
from pathlib import Path

import fitz  # PyMuPDF


def find_chrome():
    env = os.environ.get("CHROME_PATH")
    if env and Path(env).exists():
        return env
    cands = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
             r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
             r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"]
    for c in cands:
        if Path(c).exists():
            return c
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge"):
        p = shutil.which(name)
        if p:
            return p
    raise SystemExit("Chrome/Chromium을 찾지 못했습니다. CHROME_PATH 환경변수로 경로를 지정하세요.")


def html_to_pdf(chrome, html_path: Path, pdf_path: Path, profile_dir: Path, timeout=90):
    args = [chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
            f"--user-data-dir={profile_dir}", "--no-pdf-header-footer", "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=3000", f"--print-to-pdf={pdf_path}", html_path.resolve().as_uri()]
    if platform.system() == "Linux":
        args.insert(1, "--no-sandbox")
    subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout, check=False)
    if not pdf_path.exists() or pdf_path.stat().st_size == 0:
        raise RuntimeError(f"PDF 생성 실패: {html_path.name}")


def pdf_info(pdf_path: Path):
    """쪽 수와 1쪽 글자 레이어."""
    with fitz.open(pdf_path) as doc:
        return doc.page_count, doc[0].get_text("text")


def pdf_to_png(pdf_path: Path, png_path: Path, dpi=150):
    with fitz.open(pdf_path) as doc:
        pix = doc[0].get_pixmap(dpi=dpi, alpha=False)
        pix.save(png_path)
