#!/usr/bin/env python3
"""Find where a label sits on an ingested page, to use as a walkthrough target.

  python3 find.py SRC/manifest.json 8 "Add skills"
  python3 find.py SRC/manifest.json 8 "Add skills" --crop 0.34,0.3,0.58,0.58

Prints every match as nth + box, and writes SRC/find-pPAGE.png with the matches numbered.
"""
import os, sys, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import source


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("page", type=int)
    ap.add_argument("text")
    ap.add_argument("--crop", help="x,y,w,h: only matches inside this page region")
    a = ap.parse_args()
    crop = [float(v) for v in a.crop.split(",")] if a.crop else None
    hits = source.find(a.manifest, a.page, a.text, crop)
    if not hits:
        print(f"no match for '{a.text}' on page {a.page}" + (" inside the crop" if crop else ""))
        lines = [l["t"] for l in source.page(a.manifest, a.page)["lines"]]
        near = [l for l in lines if any(w.lower() in l.lower() for w in a.text.split())][:12]
        if near:
            print("lines with some of these words:\n  " + "\n  ".join(near))
        return
    print("boxes are fractions of the whole page (use them as-is in a target, even with a crop);"
          + (" nth counts matches inside the crop" if crop else " nth counts matches on the page"))
    for i, b in enumerate(hits, 1):
        print(f'nth {i}: {{"box": [{b[0]:.4f}, {b[1]:.4f}, {b[2]:.4f}, {b[3]:.4f}]}}')
    from PIL import Image, ImageDraw
    im = Image.open(source.page_image(a.manifest, a.page)).convert("RGB")
    im.thumbnail((1600, 1600))
    w, h = im.size
    d = ImageDraw.Draw(im)
    if crop:
        d.rectangle([crop[0] * w, crop[1] * h, (crop[0] + crop[2]) * w, (crop[1] + crop[3]) * h], outline=(0, 120, 255), width=2)
    for i, b in enumerate(hits, 1):
        x0, y0 = b[0] * w - 3, b[1] * h - 3
        d.rectangle([x0, y0, (b[0] + b[2]) * w + 3, (b[1] + b[3]) * h + 3], outline=(230, 0, 60), width=3)
        d.rectangle([x0, y0 - 16, x0 + 16, y0], fill=(230, 0, 60))
        d.text((x0 + 4, y0 - 15), str(i), fill="white")
    out = os.path.join(os.path.dirname(os.path.abspath(a.manifest)), f"find-p{a.page}.png")
    im.save(out)
    print("preview:", out)


if __name__ == "__main__":
    main()
