"""결과보고서 pptx 디자인만 바꾸기 (내용·배치는 그대로).

서비스 화면(frontend/src/styles.css '최종 디자인 M' + '화면 스타일 2')의 규칙을 보고서에 입힌다.
  - 색: 강조 #3F5BD9(인디고) · 보조 #6D4FF0(보라) · 글자 #0F172A · 선 #E4E9F2 · 바탕 #F6F8FC
  - 배경: 위쪽 오로라 빛(인디고·보라·하늘) + 옅은 격자 (화면 스타일 2)
  - 카드: 흰 카드 + 얇은 선 + 부드러운 그림자, 둥근 모서리
  - 아이콘 타일·큰 강조 카드: 그라데이션 #4A63F0 → #6D4FF0 (화면의 주 버튼·선택 탭과 같음)

쓰는 법:  python restyle.py <원본.pptx> <결과.pptx>
팀이 docs/ 원본 내용을 고치면 최신 원본으로 다시 돌리면 된다.
"""
from __future__ import annotations

import io
import re
import sys
import zipfile

import numpy as np
from PIL import Image

# ---------------------------------------------------------------- 색
THEME = {  # 테마 색 (원본 → 새 값)
    "dk1": "0F172A", "lt1": "FFFFFF", "dk2": "1E2A5E", "lt2": "F6F8FC",
    "accent1": "3F5BD9", "accent2": "6D4FF0", "accent3": "2A86C8", "accent4": "64748B",
    "accent5": "CC2F2F", "accent6": "157A4C", "hlink": "3F5BD9", "folHlink": "64748B",
}
SRGB = {  # 장 안에 직접 적힌 색
    "D5DCE6": "E4E9F2", "1B2333": "0F172A", "F1F4F8": "F6F8FC", "14213D": "1E2A5E", "C9D2DE": "CFD7E6",
    "FDEBD8": "F1EDFE", "F7F9FB": "F8FAFD", "E3E8EF": "E4E9F2", "DDF0EF": "EEF2FB", "A33A3A": "CC2F2F",
    "E6EEF7": "EEF2FB", "CADCFC": "C9D4F4", "C86A10": "5B3FD6",
    "2E5C8A": "2A86C8", "6B7A90": "64748B", "F28C28": "6D4FF0", "1F8A8A": "3F5BD9", "888888": "94A3B8",
}
GRAD = {  # 아이콘 타일·강조 도형: 채움 색 → 그라데이션 (시작, 끝)
    "accent1": ("4A63F0", "6D4FF0"), "1F8A8A": ("4A63F0", "6D4FF0"),
    "accent2": ("7C4DFF", "A35CF2"), "F28C28": ("7C4DFF", "A35CF2"),
    "accent3": ("2A86C8", "4A63F0"), "2E5C8A": ("2A86C8", "4A63F0"),
    "tx2": ("2E3FB8", "5B3FD6"), "dk2": ("2E3FB8", "5B3FD6"), "14213D": ("2E3FB8", "5B3FD6"),
}
GLYPH = {  # 색 있는 아이콘 PNG 의 색 (RGB)
    (20, 33, 61): (30, 42, 94), (31, 138, 138): (63, 91, 217), (242, 140, 40): (109, 79, 240),
    (46, 92, 138): (42, 134, 200), (59, 165, 92): (21, 122, 76),
}
LINE = "E4E9F2"
RADIUS = 160000  # 카드 모서리 (EMU, 약 4.4mm)


def grad(a: str, b: str, ang: int = 2700000) -> str:
    return (f'<a:gradFill rotWithShape="1"><a:gsLst><a:gs pos="0"><a:srgbClr val="{a}"/></a:gs>'
            f'<a:gs pos="100000"><a:srgbClr val="{b}"/></a:gs></a:gsLst><a:lin ang="{ang}" scaled="0"/></a:gradFill>')


CARD_LN = f'<a:ln w="9525"><a:solidFill><a:srgbClr val="{LINE}"/></a:solidFill></a:ln>'
CARD_FX = ('<a:effectLst><a:outerShdw blurRad="190500" dist="38100" dir="5400000" algn="t" rotWithShape="0">'
           '<a:srgbClr val="1E2A6E"><a:alpha val="9000"/></a:srgbClr></a:outerShdw></a:effectLst>')


# ---------------------------------------------------------------- 배경 그림
def _glow(h, w, cx, cy, rx, ry, rgb, a):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
    alpha = a * np.clip(1 - np.sqrt(d) / 1.0, 0, 1) ** 1.6
    return alpha[..., None], np.array(rgb, np.float32)


def background(cover: bool) -> bytes:
    W, H = 1920, 1080
    img = np.ones((H, W, 3), np.float32) * np.array([246, 248, 252], np.float32)
    k = 1.0 if cover else 0.62
    glows = [(0.18 * W, -100, 900, 520, (143, 162, 255), 0.55 * k),
             (0.85 * W, -70, 820, 480, (183, 155, 255), 0.48 * k),
             (0.50 * W, 60, 720, 360, (127, 216, 236), 0.26 * k)]
    if cover:
        glows += [(0.92 * W, H + 80, 900, 520, (183, 155, 255), 0.30), (0.05 * W, H + 120, 700, 420, (143, 162, 255), 0.22)]
    for cx, cy, rx, ry, rgb, a in glows:
        al, c = _glow(H, W, cx, cy, rx, ry, rgb, a)
        img = img * (1 - al) + c * al
    # 옅은 격자: 위에서 아래로 사라짐 (화면 스타일 2)
    step, fade = 70, (700 if cover else 520)
    grid = np.zeros((H, W), np.float32)
    grid[::step, :] = 1
    grid[:, ::step] = 1
    mask = np.clip(1 - np.arange(H, dtype=np.float32) / fade, 0, 1)[:, None]
    ga = (grid * mask * (0.07 if cover else 0.05))[..., None]
    img = img * (1 - ga) + np.array([63, 91, 217], np.float32) * ga
    out = io.BytesIO()
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(out, "PNG", optimize=True)
    return out.getvalue()


def recolor_glyph(data: bytes) -> bytes:
    im = Image.open(io.BytesIO(data)).convert("RGBA")
    a = np.array(im)
    rgb = a[..., :3].astype(int)
    changed = False
    for src, dst in GLYPH.items():
        m = (np.abs(rgb - np.array(src)).sum(-1) <= 6) & (a[..., 3] > 0)
        if m.any():
            a[m, :3] = dst
            changed = True
    if not changed:
        return data
    out = io.BytesIO()
    Image.fromarray(a).save(out, "PNG")
    return out.getvalue()


# ---------------------------------------------------------------- XML 손보기
FONT = "Pretendard"  # 화면과 같은 글꼴 (없는 PC 에서는 맑은 고딕으로 보임)


def theme_xml(t: str) -> str:
    for k, v in THEME.items():
        t = re.sub(rf"(<a:{k}>\s*<a:(?:srgbClr val|sysClr val=\"\w+\" lastClr)=\")[0-9A-Fa-f]{{6}}", rf"\g<1>{v}", t)
    for k in ("majorFont", "minorFont"):
        def fix(m):
            b = m.group(0)
            b = re.sub(r'<a:latin typeface="[^"]*"', f'<a:latin typeface="{FONT}"', b, count=1)
            b = re.sub(r'<a:ea typeface="[^"]*"', f'<a:ea typeface="{FONT}"', b, count=1)
            return re.sub(r'<a:font script="Hang" typeface="[^"]*"', f'<a:font script="Hang" typeface="{FONT}"', b)
        t = re.sub(rf"<a:{k}>.*?</a:{k}>", fix, t, flags=re.S)
    return t


def recolor(t: str) -> str:
    return re.sub(r'(srgbClr val=")([0-9A-F]{6})', lambda m: m.group(1) + SRGB.get(m.group(2), m.group(2)), t)


SP = re.compile(r"<p:sp>.*?</p:sp>", re.S)


def restyle_shape(s: str) -> str:
    m = re.search(r"(<p:spPr>)(.*?)(</p:spPr>)", s, re.S)
    if not m or "txBox=\"1\"" in s:
        return s
    sp = m.group(2)
    g = re.search(r'<a:prstGeom prst="(\w+)">(.*?)</a:prstGeom>', sp, re.S)
    f = re.search(r'</a:prstGeom>\s*<a:solidFill><a:(?:schemeClr|srgbClr) val="(\w+)"\s*/></a:solidFill>', sp)
    ext = re.search(r'<a:ext cx="(\d+)" cy="(\d+)"', sp)
    if not (g and f and ext):
        return s
    prst, fill = g.group(1), f.group(1)
    cx, cy = int(ext.group(1)), int(ext.group(2))
    small = max(cx, cy) <= 1000000
    new = sp
    if fill in ("bg2", "F1F4F8", "F6F8FC", "lt2") and not small and prst in ("rect", "roundRect"):
        # 카드: 흰 바탕 + 얇은 선 + 그림자 + 둥근 모서리
        adj = min(16667, int(RADIUS / max(1, min(cx, cy)) * 100000))
        new = re.sub(r'<a:prstGeom prst="\w+">.*?</a:prstGeom>',
                     f'<a:prstGeom prst="roundRect"><a:avLst><a:gd name="adj" fmla="val {adj}"/></a:avLst></a:prstGeom>', new, flags=re.S)
        new = re.sub(r'<a:solidFill><a:(?:schemeClr|srgbClr) val="\w+"\s*/></a:solidFill>', '<a:solidFill><a:schemeClr val="bg1"/></a:solidFill>', new, count=1)
        new = re.sub(r"<a:ln\s*/>|<a:ln>.*?</a:ln>|<a:ln [^>]*/>|<a:ln [^>]*>.*?</a:ln>", "", new, count=1, flags=re.S)
        new = new.replace('<a:solidFill><a:schemeClr val="bg1"/></a:solidFill>', '<a:solidFill><a:schemeClr val="bg1"/></a:solidFill>' + CARD_LN + CARD_FX, 1)
    elif fill in GRAD and prst in ("roundRect", "rect", "ellipse"):
        a, b = GRAD[fill]
        new = re.sub(r'<a:solidFill><a:(?:schemeClr|srgbClr) val="\w+"\s*/></a:solidFill>', grad(a, b), new, count=1)
        if not small and prst == "roundRect":  # 큰 강조 카드도 둥글게
            adj = min(16667, int(RADIUS / max(1, min(cx, cy)) * 100000))
            new = re.sub(r'<a:prstGeom prst="roundRect">.*?</a:prstGeom>',
                         f'<a:prstGeom prst="roundRect"><a:avLst><a:gd name="adj" fmla="val {adj}"/></a:avLst></a:prstGeom>', new, flags=re.S)
    if new == sp:
        return s
    return s[:m.start(2)] + new + s[m.end(2):]


def slide_xml(t: str) -> str:
    t = SP.sub(lambda m: restyle_shape(m.group(0)), t)
    return recolor(t)


def layout_bg(t: str, rid: str) -> str:
    bg = f'<p:bg><p:bgPr><a:blipFill dpi="0" rotWithShape="1"><a:blip r:embed="{rid}"/><a:srcRect/><a:stretch><a:fillRect/></a:stretch></a:blipFill><a:effectLst/></p:bgPr></p:bg>'
    return re.sub(r"<p:bg>.*?</p:bg>", bg, t, count=1, flags=re.S)


def add_rel(rels: str, rid: str, target: str) -> str:
    r = f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="{target}"/>'
    return rels.replace("</Relationships>", r + "</Relationships>")


def main(src: str, dst: str) -> None:
    zin = zipfile.ZipFile(src)
    files = {n: zin.read(n) for n in zin.namelist()}
    out: dict[str, bytes] = {}
    files["ppt/media/tp_bg_content.png"] = background(False)
    files["ppt/media/tp_bg_cover.png"] = background(True)
    for n, data in files.items():
        if n == "ppt/theme/theme1.xml":
            data = recolor(theme_xml(data.decode("utf8"))).encode("utf8")
        elif re.match(r"ppt/slides/slide\d+\.xml$", n):
            data = slide_xml(data.decode("utf8")).encode("utf8")
        elif re.match(r"ppt/(slideLayouts|slideMasters|charts)/[^/]+\.xml$", n):
            t = recolor(data.decode("utf8"))
            m = re.match(r"ppt/slideLayouts/slideLayout(\d+)\.xml$", n)
            if m:
                name = re.search(r'<p:cSld name="(\w+)"', t)
                img = "tp_bg_cover.png" if name and name.group(1) == "COVER" else "tp_bg_content.png"
                rels_n = f"ppt/slideLayouts/_rels/slideLayout{m.group(1)}.xml.rels"
                files[rels_n] = add_rel(files[rels_n].decode("utf8"), "rIdTpBg", "../media/" + img).encode("utf8")
                out[rels_n] = files[rels_n]
                t = layout_bg(t, "rIdTpBg")
            data = t.encode("utf8")
        elif re.match(r"ppt/media/image-[\d-]+\.png$", n):
            data = recolor_glyph(data)
        out.setdefault(n, data)
    if b'Extension="png"' not in files["[Content_Types].xml"]:
        ct = files["[Content_Types].xml"].decode("utf8").replace("<Default ", '<Default Extension="png" ContentType="image/png"/><Default ', 1)
        out["[Content_Types].xml"] = ct.encode("utf8")
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for n in zin.namelist() + ["ppt/media/tp_bg_content.png", "ppt/media/tp_bg_cover.png"]:
            z.writestr(n, out[n])
    cover(dst, files)
    print("저장:", dst)


# ---------------------------------------------------------------- 표지: 서비스 첫 화면처럼 (왼쪽 글, 오른쪽 화면 캡처 액자)
def cover(path: str, files: dict) -> None:
    from lxml import etree
    from pptx import Presentation
    from pptx.util import Emu

    prs = Presentation(path)
    s = prs.slides[0]
    A = "http://schemas.openxmlformats.org/drawingml/2006/main"
    shapes = list(s.shapes)
    text = {sh.shape_id: (sh.text_frame.text if sh.has_text_frame else "") for sh in shapes}

    def place(sh, x, y, w, h):
        sh.left, sh.top, sh.width, sh.height = Emu(x), Emu(y), Emu(w), Emu(h)

    L, W = 731520, 5303520
    for sh in shapes:
        t = text[sh.shape_id]
        if sh.is_placeholder and sh.placeholder_format.type == 1:          # 제목
            place(sh, L, 1828800, W, 1188720)
            for r in sh.text_frame.paragraphs[0].runs:
                r.font.size, r.font.bold, r.font.name = Emu(6600 * 127), True, "Pretendard"
                rpr = r._r.get_or_add_rPr()
                for f in rpr.findall(f"{{{A}}}solidFill"):
                    rpr.remove(f)
                rpr.insert(0, etree.fromstring(grad("3F5BD9", "7C4DFF", 0).replace("<a:gradFill ", f'<a:gradFill xmlns:a="{A}" ', 1)))
        elif sh.is_placeholder:                                               # 부제
            place(sh, L, 3017520, 5669280, 777240)
            for r in (r for p in sh.text_frame.paragraphs for r in p.runs):
                r.font.size = Emu(1700 * 127)
        elif t.startswith("K-Digital"):
            place(sh, L, 1371600, W, 365760)
        elif t.startswith("TEAM"):
            place(sh, L, 4389120, W, 822960)
        elif t.startswith("20"):
            place(sh, L, 5257800, W, 365760)
            for p in sh.text_frame.paragraphs:
                p.alignment = 1
        elif sh.shape_type == 9 or (sh.has_text_frame and not t and sh.height == 0):   # 구분선
            place(sh, L, 4114800, 4572000, 0)
        elif sh.shape_type == 13:                                             # 아이콘 글리프
            place(sh, L + 128016, 640080 + 128016, 338328, 338328)
        elif sh.width == sh.height and sh.width > 500000:                     # 아이콘 타일 → 왼쪽 위 브랜드 표시
            place(sh, L, 640080, 594360, 594360)
    # 오른쪽: 색 액자 창(화면의 --frame) 안에 결과 화면, 앞쪽에 첫 화면 캡처
    fx, fy, fw = 6492240, 1463040, 5120640
    pad = 109728
    iw = fw - 2 * pad
    ih = iw * 1350 // 2160
    frame = s.shapes.add_shape(5, Emu(fx), Emu(fy), Emu(fw), Emu(ih + 2 * pad))
    frame.adjustments[0] = 0.045
    frame.fill.solid()
    frame.fill.fore_color.rgb = __import__("pptx.dml.color", fromlist=["RGBColor"]).RGBColor.from_string("C7D4EE")
    frame.line.fill.background()
    _shadow(frame._element.spPr, A, 0.16)
    big = s.shapes.add_picture(io.BytesIO(files["ppt/media/image-18-1.png"]), Emu(fx + pad), Emu(fy + pad), Emu(iw), Emu(ih))
    sw = 2468880
    sh_ = sw * 1350 // 2160
    small = s.shapes.add_picture(io.BytesIO(files["ppt/media/image-18-2.png"]), Emu(fx - 457200), Emu(fy + ih + 2 * pad - sh_ // 2), Emu(sw), Emu(sh_))
    for pic in (big, small):
        pic._element.spPr.append(etree.fromstring(f'<a:ln xmlns:a="{A}" w="12700"><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill></a:ln>'))
    _shadow(small._element.spPr, A, 0.22)
    prs.save(path)


def _shadow(spPr, A, alpha):
    from lxml import etree
    spPr.append(etree.fromstring(
        f'<a:effectLst xmlns:a="{A}"><a:outerShdw blurRad="381000" dist="114300" dir="5400000" algn="t" rotWithShape="0">'
        f'<a:srgbClr val="1E2A6E"><a:alpha val="{int(alpha * 100000)}"/></a:srgbClr></a:outerShdw></a:effectLst>'))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
