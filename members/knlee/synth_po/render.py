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


def pdf_text_layout(pdf_path: Path, max_blank=2) -> str:
    """PDF 글자 레이어 → 줄 배치를 유지한 텍스트 (pdftotext -layout 과 비슷한 모양).

    HF 학습 데이터의 pdf_text.txt 가 이런 모양이라, 학습·추론에서 같은 형식을 쓰려고 단어 좌표로 재현한다.
    - 같은 높이의 단어 = 한 줄, 단어의 x 위치를 글자 칸으로 바꿔 공백으로 띄운다.
    - 줄 사이가 크게 벌어지면 빈 줄을 넣는다 (최대 max_blank 줄).
    """
    import statistics
    with fitz.open(pdf_path) as doc:
        words = doc[0].get_text("words")  # (x0, y0, x1, y1, text, block, line, word)
    words = [w for w in words if w[4].strip()]
    if not words:
        return ""
    cw = statistics.median((w[2] - w[0]) / max(1, len(w[4])) for w in words) or 5.0
    lh = statistics.median(w[3] - w[1] for w in words) or 10.0
    rows = []
    for w in sorted(words, key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        yc = (w[1] + w[3]) / 2
        if rows and abs(rows[-1]["y"] - yc) <= lh * 0.45:
            rows[-1]["w"].append(w)
        else:
            rows.append({"y": yc, "w": [w]})
    out, prev_y = [], None
    for row in rows:
        if prev_y is not None:
            gap = round((row["y"] - prev_y) / (lh * 1.25)) - 1
            out += [""] * max(0, min(max_blank, gap))
        s = ""
        for w in sorted(row["w"], key=lambda w: w[0]):
            col = int(round(w[0] / cw))
            s += " " * max(col - len(s), 1 if s else 0) + w[4]
        out.append(s.rstrip())
        prev_y = row["y"]
    return "\n".join(out) + "\n"


def pdf_to_png(pdf_path: Path, png_path: Path, dpi=150):
    with fitz.open(pdf_path) as doc:
        pix = doc[0].get_pixmap(dpi=dpi, alpha=False)
        pix.save(png_path)
