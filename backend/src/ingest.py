"""[1] 입력 처리 (W-05): 형식·용량·페이지 검사, PDF → 이미지, 전자 PDF 텍스트(힌트).

반환 {"page_image": Path, "pages": int, "pdf_text": str | None, "kind": "pdf_text" | "pdf_scan" | "image"}
"""
from __future__ import annotations

from pathlib import Path

from config import ALLOWED_EXT, MAX_MB
from errors import PipelineError

DPI = 200


def check_upload(name: str, size: int) -> None:
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED_EXT:
        raise PipelineError("ERR_UNSUPPORTED_FILE", ext or "(확장자 없음)")
    if size == 0:
        raise PipelineError("ERR_EMPTY")
    if size > MAX_MB * 1048576:
        raise PipelineError("ERR_TOO_LARGE", f"{size / 1048576:.1f}MB")


def ingest(src: Path, out_dir: Path) -> dict:
    import pymupdf as fitz

    out_dir.mkdir(parents=True, exist_ok=True)
    page_png = out_dir / "page1.png"
    ext = src.suffix.lower()
    try:
        doc = fitz.open(src)
    except Exception as e:  # noqa: BLE001  손상 파일
        raise PipelineError("ERR_FILE_BROKEN", type(e).__name__) from e
    with doc:
        if doc.needs_pass:
            raise PipelineError("ERR_FILE_BROKEN", "암호가 걸린 파일")
        if ext == ".pdf":
            if doc.page_count == 0:
                raise PipelineError("ERR_FILE_BROKEN", "페이지 없음")
            if doc.page_count > 1:
                raise PipelineError("ERR_MULTI_PAGE", f"{doc.page_count}페이지", {"pages": doc.page_count})
            page = doc[0]
            text = page.get_text("text").strip()
            page.get_pixmap(dpi=DPI).save(page_png)
            return {"page_image": page_png, "pages": 1, "pdf_text": text or None, "kind": "pdf_text" if text else "pdf_scan"}
        # 이미지: PyMuPDF로 열어 PNG로 저장 (JPG도 같은 방식으로 보여 줌)
        try:
            pix = fitz.Pixmap(src)
            if pix.alpha:
                pix = fitz.Pixmap(fitz.csRGB, pix)
            pix.save(page_png)
        except Exception as e:  # noqa: BLE001
            raise PipelineError("ERR_FILE_BROKEN", type(e).__name__) from e
        return {"page_image": page_png, "pages": 1, "pdf_text": None, "kind": "image"}
