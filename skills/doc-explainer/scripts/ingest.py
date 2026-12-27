#!/usr/bin/env python3
"""Turn a PDF or slide deck into page images + text positions for a walkthrough storyboard.

Usage:
  python3 ingest.py guide.pdf --out SRC
  python3 ingest.py deck.pptx --out SRC                  # converts with LibreOffice if installed
  python3 ingest.py deck.pptx --pdf deck.pdf --out SRC   # you converted it already (speaker notes still read from the pptx)
  python3 ingest.py guide.pdf --out SRC --pages 1-5,8

Writes SRC/manifest.json, SRC/outline.md (read this first), SRC/page-NN.png (full quality),
SRC/page-NN.grid.png (with a 0.1 coordinate grid, for picking crop/box values) and SRC/page-NN.words.json.
All coordinates are normalised [x, y, w, h] fractions of the page.
"""
import os, sys, json, re, glob, shutil, argparse, subprocess, tempfile

SLIDES = (".pptx", ".ppt", ".odp", ".key", ".pps", ".ppsx")
DOCS = (".docx", ".doc", ".odt", ".rtf", ".hwp", ".hwpx", ".xlsx", ".xls")


def need(mod, pkg):
    try:
        return __import__(mod)
    except ImportError:
        cmd = [sys.executable, "-m", "pip", "install", "-q", pkg]
        if subprocess.run(cmd).returncode != 0:
            subprocess.run(cmd + ["--break-system-packages"], check=True)
        return __import__(mod)


def parse_pages(spec, n):
    if not spec:
        return list(range(1, n + 1))
    out = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b or a) + 1))
    return [p for p in out if 1 <= p <= n]


def soffice():
    for name in ("soffice", "libreoffice"):
        p = shutil.which(name)
        if p:
            return p
    for p in ("/usr/bin/soffice", "/usr/lib/libreoffice/program/soffice", "/opt/libreoffice/program/soffice",
              "/Applications/LibreOffice.app/Contents/MacOS/soffice",
              r"C:\Program Files\LibreOffice\program\soffice.exe"):
        if os.path.exists(p):
            return p
    return None


def to_pdf(path, workdir):
    exe = soffice()
    if not exe:
        return None
    prof = tempfile.mkdtemp(prefix="lo_")
    r = subprocess.run([exe, f"-env:UserInstallation=file://{prof}", "--headless", "--convert-to", "pdf",
                        "--outdir", workdir, path], capture_output=True, text=True, timeout=600)
    shutil.rmtree(prof, ignore_errors=True)
    pdf = os.path.join(workdir, os.path.splitext(os.path.basename(path))[0] + ".pdf")
    if r.returncode != 0 or not os.path.exists(pdf):
        print("LibreOffice conversion failed:", (r.stderr or r.stdout)[-400:])
        return None
    return pdf


def pptx_slides(path):
    """[{"n": slide number, "hidden": bool, "notes": str}] from a .pptx (empty if python-pptx can't read it)."""
    if not path.lower().endswith((".pptx", ".ppsx")):
        return []
    try:
        pptx = need("pptx", "python-pptx")
        prs = pptx.Presentation(path)
    except Exception as e:
        print("could not read speaker notes:", e)
        return []
    out = []
    for i, sl in enumerate(prs.slides, 1):
        notes = ""
        if sl.has_notes_slide and sl.notes_slide.notes_text_frame is not None:
            notes = sl.notes_slide.notes_text_frame.text.strip()
        out.append({"n": i, "hidden": sl._element.get("show") in ("0", "false"), "notes": notes})
    return out


def map_slides_to_pages(slides, n_pages):
    """PDF page -> slide. LibreOffice and PowerPoint leave hidden slides out of a PDF by default, so the
    page count says which slides the PDF holds. Returns ({page: notes}, {page: slide number})."""
    if not slides:
        return {}, {}
    visible = [s for s in slides if not s["hidden"]]
    if n_pages == len(visible):
        seq = visible
    elif n_pages == len(slides):
        seq = slides
    else:
        print(f"warning: the PDF has {n_pages} pages but the deck has {len(slides)} slides "
              f"({len(visible)} visible), so speaker notes are left out rather than attached to the wrong pages.")
        return {}, {}
    return {i: s["notes"] for i, s in enumerate(seq, 1)}, {i: s["n"] for i, s in enumerate(seq, 1)}


# ------------------------------------------------------------------ PDF pages
def ingest_pdf(pdf, out, pages_spec, slides, width):
    fitz = need("pymupdf", "pymupdf")
    doc = fitz.open(pdf)
    notes, slide_no = map_slides_to_pages(slides, len(doc))
    pages = []
    for n in parse_pages(pages_spec, len(doc)):
        pg = doc[n - 1]
        W, H = pg.rect.width, pg.rect.height
        zoom = min(4.0, width / W)
        img = f"page-{n:02d}.png"
        pg.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False).save(os.path.join(out, img))
        words = [{"t": w[4], "b": [round(w[0] / W, 4), round(w[1] / H, 4), round((w[2] - w[0]) / W, 4), round((w[3] - w[1]) / H, 4)]}
                 for w in pg.get_text("words", sort=True)]
        wfile = f"page-{n:02d}.words.json"
        json.dump(words, open(os.path.join(out, wfile), "w", encoding="utf-8"), ensure_ascii=False)
        lines = []
        for blk in pg.get_text("dict")["blocks"]:
            for ln in blk.get("lines", []):
                t = " ".join(s["text"] for s in ln["spans"]).strip()
                t = re.sub(r"\s+", " ", t)
                if not t:
                    continue
                x0, y0, x1, y1 = ln["bbox"]
                size = max(s["size"] for s in ln["spans"])
                lines.append({"t": t, "size": round(size, 1),
                              "b": [round(x0 / W, 3), round(y0 / H, 3), round((x1 - x0) / W, 3), round((y1 - y0) / H, 3)]})
        imgs = []
        for info in pg.get_image_info():
            x0, y0, x1, y1 = info["bbox"]
            area = (x1 - x0) * (y1 - y0) / (W * H)
            if area >= 0.04:
                imgs.append([round(max(0, x0) / W, 3), round(max(0, y0) / H, 3), round((min(W, x1) - max(0, x0)) / W, 3),
                             round((min(H, y1) - max(0, y0)) / H, 3)])
        title = ""
        top = [l for l in lines if l["b"][1] < 0.45 and len(l["t"]) > 2]
        if top:
            title = max(top, key=lambda l: l["size"])["t"]
        pages.append({"n": n, "image": img, "words": wfile, "px": [int(W * zoom), int(H * zoom)],
                      "title": title, "notes": notes.get(n, ""), "lines": lines, "images": imgs})
        if n in slide_no and slide_no[n] != n:
            pages[-1]["slide"] = slide_no[n]
    return pages, (doc[0].rect.width / doc[0].rect.height if len(doc) else 16 / 9)


# ------------------------------------------------------------------ pptx without LibreOffice
FONT_GLOBS = [   # fonts with Hangul (and CJK), tried before falling back to DejaVu, which has none
    "/usr/share/fonts/**/NotoSansCJK*-Regular.tt[cf]", "/usr/share/fonts/**/NotoSansKR*.[ot]tf",
    "/usr/share/fonts/**/NanumGothic.ttf", "/usr/share/fonts/**/NanumBarunGothic.ttf",
    "/System/Library/Fonts/AppleSDGothicNeo.ttc", "C:/Windows/Fonts/malgun.ttf",
    os.path.join(os.path.expanduser(os.environ.get("SKETCH_ASSETS", "~/.cache/sketch-explainer")),
                 "fonts", "Gaegu-Bold.ttf"),   # installed by setup.py; handwritten, but it has Hangul
    "/usr/share/fonts/**/DejaVuSans.ttf",
]


def _ink_light_icon(im):
    """The rebuild draws on white with black text, ignoring the deck's theme. A transparent picture
    whose visible pixels are all near-white (an icon made for a dark slide) would vanish, so draw it
    in dark ink instead. Photos and screenshots have dark or coloured pixels and are left alone."""
    from PIL import Image
    a = im.getchannel("A")
    if a.getextrema()[0] == 255:            # fully opaque: a photo or screenshot
        return im
    rgb = im.convert("RGB")
    mask = a.point(lambda v: 255 if v > 128 else 0)
    if not mask.getbbox():
        return im
    visible_min = Image.composite(rgb.convert("L"), Image.new("L", im.size, 255), mask).getextrema()[0]
    if visible_min < 215:                   # has dark pixels where it is visible: keep its colours
        return im
    ink = Image.new("RGBA", im.size, (30, 30, 32, 255))
    ink.putalpha(a)
    return ink


def slide_font():
    """First available font from FONT_GLOBS (None: PIL's tiny default font)."""
    for g in FONT_GLOBS:
        hits = sorted(glob.glob(g, recursive=True))
        if hits:
            return hits[0]
    return None

def ingest_pptx_fallback(path, out, pages_spec, slides, width):
    """No converter available: rebuild each slide from its pictures and text boxes (approximate, but positions are right)."""
    pptx = need("pptx", "python-pptx")
    from pptx.util import Emu
    from PIL import Image, ImageDraw, ImageFont
    import io
    prs = pptx.Presentation(path)
    notes = {s["n"]: s["notes"] for s in slides}   # every slide is rebuilt, so pages are slide numbers
    SW, SH = prs.slide_width or Emu(12192000), prs.slide_height or Emu(6858000)
    k = width / SW
    PW, PH = int(SW * k), int(SH * k)
    font_path = slide_font()
    print("rebuilding slides with font:", font_path or "PIL default")
    slides = list(prs.slides)
    pages = []
    for n in parse_pages(pages_spec, len(slides)):
        sl = slides[n - 1]
        canvas = Image.new("RGB", (PW, PH), "white")
        d = ImageDraw.Draw(canvas)
        words, lines, imgs = [], [], []

        def walk(shapes):
            for sh in shapes:
                if sh.shape_type == 6 and hasattr(sh, "shapes"):   # group
                    walk(sh.shapes); continue
                if sh.left is None or sh.width is None:
                    continue
                x, y, w, h = sh.left * k, sh.top * k, sh.width * k, sh.height * k
                if hasattr(sh, "image"):
                    try:
                        im = Image.open(io.BytesIO(sh.image.blob)).convert("RGBA").resize((max(1, int(w)), max(1, int(h))))
                        im = _ink_light_icon(im)
                        canvas.paste(im, (int(x), int(y)), im)   # alpha as mask: transparent icons were pasted as black squares
                        if w * h / (PW * PH) >= 0.04:
                            imgs.append([round(x / PW, 3), round(y / PH, 3), round(w / PW, 3), round(h / PH, 3)])
                    except Exception:
                        pass
                if sh.has_text_frame and sh.text_frame.text.strip():
                    cy = y + 4
                    for para in sh.text_frame.paragraphs:
                        t = "".join(r.text for r in para.runs).strip()
                        if not t:
                            continue
                        pt = next((r.font.size.pt for r in para.runs if r.font.size), 18)
                        fs = max(10, int(pt * 12700 * k))
                        f = ImageFont.truetype(font_path, fs) if font_path else ImageFont.load_default()
                        cx = x + 4
                        for wd in t.split():
                            ww = d.textlength(wd + " ", font=f)
                            if cx + ww > x + w and cx > x + 4:
                                cx, cy = x + 4, cy + fs * 1.25
                            d.text((cx, cy), wd, fill="black", font=f)
                            words.append({"t": wd, "b": [round(cx / PW, 4), round(cy / PH, 4), round(ww / PW, 4), round(fs * 1.1 / PH, 4)]})
                            cx += ww
                        lines.append({"t": t, "size": pt, "b": [round(x / PW, 3), round(y / PH, 3), round(w / PW, 3), round(h / PH, 3)]})
                        cy += fs * 1.35

        walk(sl.shapes)
        img = f"page-{n:02d}.png"
        canvas.save(os.path.join(out, img))
        wfile = f"page-{n:02d}.words.json"
        json.dump(words, open(os.path.join(out, wfile), "w", encoding="utf-8"), ensure_ascii=False)
        title = ""
        if sl.shapes.title is not None and sl.shapes.title.has_text_frame:
            title = sl.shapes.title.text_frame.text.strip()
        pages.append({"n": n, "image": img, "words": wfile, "px": [PW, PH], "title": title,
                      "notes": notes.get(n, ""), "lines": lines, "images": imgs, "approximate": True})
    return pages, SW / SH


# ------------------------------------------------------------------ outputs
def grid_image(src, dst):
    from PIL import Image, ImageDraw
    im = Image.open(src).convert("RGB")
    im.thumbnail((1600, 1600))
    w, h = im.size
    d = ImageDraw.Draw(im, "RGBA")
    for i in range(1, 10):
        x, y = w * i / 10, h * i / 10
        d.line([(x, 0), (x, h)], fill=(255, 0, 80, 110), width=1)
        d.line([(0, y), (w, y)], fill=(255, 0, 80, 110), width=1)
        for (tx, ty, s) in ((x + 3, 2, f"{i / 10:.1f}"), (2, y + 2, f"{i / 10:.1f}")):
            d.rectangle([tx - 1, ty, tx + 22, ty + 12], fill=(255, 255, 255, 200))
            d.text((tx, ty), s, fill=(220, 0, 60, 255))
    im.save(dst)


def outline(pages, src_name, out):
    md = [f"# {src_name}: {len(pages)} pages", "",
          "Boxes are [x, y, w, h] fractions of the page. Look at page-NN.png to see a page, page-NN.grid.png to read coordinates,",
          "and run `python3 scripts/find.py manifest.json PAGE \"text\"` to get the exact box of a label.", ""]
    for p in pages:
        md.append(f"## Page {p['n']}: {p['title'] or '(no title)'}"
                  + (f" (slide {p['slide']}; hidden slides are not in the PDF)" if p.get("slide") else ""))
        if p.get("approximate"):
            md.append("_rebuilt from the deck without a converter: layout is approximate_")
        if p["images"]:
            md.append("pictures (crop candidates): " + ", ".join(str(b) for b in p["images"]))
        seen, txt = set(), []
        for l in p["lines"]:
            if l["t"] in seen:
                continue
            seen.add(l["t"]); txt.append(l["t"])
        body = " | ".join(txt)
        md.append("text: " + (body[:1500] + " ..." if len(body) > 1500 else body))
        if p["notes"]:
            md.append("speaker notes: " + p["notes"])
        md.append("")
    open(os.path.join(out, "outline.md"), "w", encoding="utf-8").write("\n".join(md))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("--out", default="source")
    ap.add_argument("--pdf", help="an already-converted PDF of the deck/document")
    ap.add_argument("--pages", help="e.g. 1-5,8")
    ap.add_argument("--width", type=int, default=2560, help="page image width in px")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    src = os.path.abspath(a.input)
    ext = os.path.splitext(src)[1].lower()
    slides = pptx_slides(src)
    approx = False
    if ext == ".pdf":
        pdf = src
    elif a.pdf:
        pdf = os.path.abspath(a.pdf)
    elif ext in SLIDES + DOCS:
        pdf = to_pdf(src, a.out)
        if not pdf:
            if ext in (".pptx", ".ppsx"):
                print("No PDF converter found: rebuilding slides from the pptx (approximate).\n"
                      "For exact slides, convert to PDF first (a document-conversion tool, or LibreOffice) and pass --pdf.")
                approx = True
            else:
                raise SystemExit(f"Can't convert {ext} without LibreOffice. Convert it to PDF first, then run ingest on the PDF.")
    else:
        raise SystemExit(f"unsupported input type: {ext}")
    if approx:
        pages, aspect = ingest_pptx_fallback(src, a.out, a.pages, slides, a.width)
    else:
        pages, aspect = ingest_pdf(pdf, a.out, a.pages, slides, a.width)
    for p in pages:
        grid_image(os.path.join(a.out, p["image"]), os.path.join(a.out, p["image"].replace(".png", ".grid.png")))
    manifest = {"source": os.path.basename(src), "aspect": round(aspect, 4), "pages": pages}
    json.dump(manifest, open(os.path.join(a.out, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    outline(pages, os.path.basename(src), a.out)
    print(f"{len(pages)} pages -> {os.path.join(a.out, 'manifest.json')}\nread {os.path.join(a.out, 'outline.md')} first")


if __name__ == "__main__":
    main()
