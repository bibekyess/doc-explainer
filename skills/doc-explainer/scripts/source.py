"""Read an ingested document (manifest.json from ingest.py) and resolve on-page targets.

All boxes are normalised [x, y, w, h] fractions of the page (0..1).
"""
import os, json, re

_CACHE = {}


def load(manifest):
    manifest = os.path.abspath(manifest)
    if manifest not in _CACHE:
        m = json.load(open(manifest, encoding="utf-8"))
        m["_dir"] = os.path.dirname(manifest)
        _CACHE[manifest] = m
    return _CACHE[manifest]


def page(manifest, n):
    m = load(manifest)
    for p in m["pages"]:
        if p["n"] == int(n):
            return p
    raise SystemExit(f"page {n} not in {manifest} (has 1..{len(m['pages'])})")


def page_image(manifest, n):
    return os.path.join(load(manifest)["_dir"], page(manifest, n)["image"])


def _words(manifest, n):
    p = page(manifest, n)
    return json.load(open(os.path.join(load(manifest)["_dir"], p["words"]), encoding="utf-8"))


def _norm(s):
    return re.sub(r"[^\w]+", "", s.lower())


def _tok_match(tok, w, first, last):
    """Does page token `tok` match query word `w`? Exact, plus two allowed extras:
    the last word may carry a non-ASCII suffix (a Korean particle: "설정" matches "설정을"), and the
    first word a numeric prefix (a list number: "add" matches "1add" from "1.Add"). So "Add" no
    longer matches "Address" or "Additional"."""
    if tok == w:
        return True
    if last and tok.startswith(w) and not tok[len(w):].isascii():
        return True
    if first and tok.endswith(w) and tok[:-len(w)].isdigit():
        return True
    return False


def find(manifest, n, text, within=None):
    """All boxes where `text` appears on page n (word sequence match, case/punctuation-insensitive).
    within: optional box; only matches whose centre lies inside it."""
    want = [_norm(w) for w in text.split() if _norm(w)]
    if not want:
        return []
    ws = _words(manifest, n)
    toks = [_norm(w["t"]) for w in ws]
    out = []
    for i in range(len(ws)):
        if not toks[i] or not _tok_match(toks[i], want[0], True, len(want) == 1):
            continue
        j, k, ok = i, 0, True
        idx = []
        while k < len(want):
            if j >= len(ws):
                ok = False; break
            if not toks[j]:
                j += 1; continue
            if _tok_match(toks[j], want[k], k == 0, k == len(want) - 1):
                idx.append(j); j += 1; k += 1
            else:
                ok = False; break
        if not ok:
            continue
        xs = [ws[q]["b"][0] for q in idx] + [ws[q]["b"][0] + ws[q]["b"][2] for q in idx]
        ys = [ws[q]["b"][1] for q in idx] + [ws[q]["b"][1] + ws[q]["b"][3] for q in idx]
        if max(ys) - min(ys) > 4 * max(ws[q]["b"][3] for q in idx):   # words far apart vertically: not one phrase
            continue
        b = [min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)]
        if within:
            cx, cy = b[0] + b[2] / 2, b[1] + b[3] / 2
            if not (within[0] <= cx <= within[0] + within[2] and within[1] <= cy <= within[1] + within[3]):
                continue
        out.append(b)
    return out


def resolve(manifest, n, target, within=None):
    """target: {"box": [x,y,w,h]} or {"text": "...", "nth": 1, "pad": 0.01}. Returns a page box."""
    if "box" in target:
        return [float(v) for v in target["box"]]
    hits = find(manifest, n, target["text"], within)
    if not hits:
        raise SystemExit(f"page {n}: text '{target['text']}' not found"
                         + (" inside the crop" if within else "") + ". Run scripts/find.py to see what matches.")
    nth = int(target.get("nth", 1))
    if nth > len(hits):
        raise SystemExit(f"page {n}: '{target['text']}' has only {len(hits)} match(es), nth={nth}")
    x, y, w, h = hits[nth - 1]
    pad = float(target.get("pad", 0.006))
    return [x - pad, y - pad * 1.6, w + 2 * pad, h + 3.2 * pad]
