"""Asset layer: paths, fonts, palette, Open Peeps characters (styled), Tabler icons.

Everything is rendered once and cached on disk under $SKETCH_ASSETS/cache, then
loaded as cairo ImageSurfaces by the engine.
"""
import os, sys, io, json, hashlib, subprocess, tempfile, math
import numpy as np, cv2
from PIL import Image, ImageFont

ASSETS = os.path.expanduser(os.environ.get("SKETCH_ASSETS", "~/.cache/sketch-explainer"))
NODE = os.path.join(ASSETS, "node")
CACHE = os.path.join(ASSETS, "cache")
ICON_DIR = os.path.join(NODE, "node_modules", "@tabler", "icons", "icons")

# ---------------------------------------------------------------- theme, palette, fonts (see themes.py)
import themes as TH

PAL = {}            # mutated in place by set_theme so every module sees the active theme
THEME = {"name": None}
FONT_FILES = {}
_font_cache = {}


def set_theme(name):
    t = TH.THEMES.get(name)
    if t is None:
        raise SystemExit(f"unknown theme '{name}'. Options: {', '.join(TH.THEMES)}")
    THEME.clear(); THEME.update(t); THEME["name"] = name
    PAL.clear()
    PAL.update({"ink": t["ink"], "paper": t["bg"]["base"], "skin": t["skin"], "hair": t["hair"],
                "hair_hi": t["hair_hi"], "cloth": color(t["cloths"][0]), "white": t["pal"]["bubble"],
                **{k: v for k, v in t["pal"].items()}})
    FONT_FILES.clear()
    for lang, f in t["fonts"].items():
        FONT_FILES[lang] = {"text": f, "head": f}


def color(c, default="ink"):
    """'red' | '#rrggbb' | (r,g,b) -> (r,g,b)."""
    if c is None:
        c = default
    if isinstance(c, (list, tuple)):
        return tuple(int(v) for v in c[:3])
    if c.startswith("#"):
        return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    return tuple(PAL[c])


def _font_file(lang, kind):
    return FONT_FILES.get(lang, FONT_FILES.get("en"))[kind]


# lookalikes for characters a handwriting font may lack (its missing-glyph box is often blank)
GLYPH_FALLBACK = {"·": ["・", "•", "∙", ", "], "•": ["·", "∙", "-"], "∙": ["·", "•", "-"], "・": ["·", "•", ", "],
                  "–": ["-"], "—": ["-"], "‑": ["-"], "…": ["..."], "“": ['"'], "”": ['"'], "‘": ["'"], "’": ["'"],
                  "→": ["->"], "←": ["<-"], "×": ["x"], "≈": ["~"], "℃": ["°C"], "％": ["%"], "～": ["~"]}
_glyph_ok, _glyph_warned = {}, set()


def has_glyph(lang, kind, ch):
    key = (_font_file(lang, kind), ch)
    if key not in _glyph_ok:
        f = font(lang, kind, 40)
        probe = bytes(f.getmask(""))   # private-use char: renders as the font's missing glyph
        _glyph_ok[key] = ch.isspace() or bytes(f.getmask(ch)) != probe
    return _glyph_ok[key]


def fix_glyphs(text, lang, kind="text"):
    """Swap characters the font can't draw for lookalikes it can; warn once about the rest."""
    out = []
    for ch in str(text):
        if ord(ch) < 128 or has_glyph(lang, kind, ch):
            out.append(ch); continue
        sub = next((c for c in GLYPH_FALLBACK.get(ch, []) if all(has_glyph(lang, kind, x) for x in c)), None)
        if sub is None and (ch, lang) not in _glyph_warned:
            _glyph_warned.add((ch, lang))
            print(f"warning: font {_font_file(lang, kind)} can't draw {ch!r} (U+{ord(ch):04X}); it will be blank. Rephrase without it.")
        out.append(sub if sub is not None else ch)
    return "".join(out)


def track(lang, kind="text"):
    return TH.FONT_METRICS.get(_font_file(lang, kind), (1.0, 0.0))[1]


def font(lang, kind, size):
    f = _font_file(lang, kind)
    size = size * TH.FONT_METRICS.get(f, (1.0, 0.0))[0]
    key = (f, int(size))
    if key not in _font_cache:
        ft = ImageFont.truetype(os.path.join(ASSETS, "fonts", f), int(size),
                                layout_engine=ImageFont.Layout.BASIC)   # no ligatures (some fonts lack 'fi')
        if "Variable" in f:
            try:
                ft.set_variation_by_name("Bold")
            except Exception:
                pass
        _font_cache[key] = ft
    return _font_cache[key]


# ---------------------------------------------------------------- characters
POSES = {  # friendly name -> Open Peeps bust body
    "explain": "Explaining", "point": "PointingUp", "point_side": "PolkadotJacket",
    "coffee": "Coffee", "laptop": "Computer", "phone": "Paper", "arms_crossed": "TeeArmsCrossed",
    "shrug": "Whatever", "gaming": "Gaming", "stand": "Tee", "shirt": "ButtonShirt",
    "pocket_shirt": "ButtonPocketShirt", "hoodie": "Hoodie", "turtleneck": "Turtleneck",
    "dress": "Dress", "jacket": "Jacket", "blazer": "BlazerBlackTee", "striped": "StripedTee",
    "polo": "PoloSweater", "coat": "ShirtCoat",
}
MOODS = {  # mood -> (face for eyes + closed mouth, face whose OPEN MOUTH is used while talking)
    "calm": ("Calm", "Explaining"), "happy": ("Smile", "Explaining"),
    "excited": ("BigSmile", "Explaining"), "worried": ("Concerned", "ConcernedFear"),
    "thinking": ("Suspicious", "Explaining"), "serious": ("Serious", "Explaining"),
    "angry": ("Angry", "Rage"), "sad": ("Solemn", "ConcernedFear"), "surprised": ("Awe", "Awe"),
    "cheeky": ("Cheeky", "Explaining"), "tired": ("Tired", "Explaining"), "love": ("Cute", "LoveGrinTeeth"),
}
REF_FACES = ("Calm", "Explaining")   # used to locate the eye band and mouth band of a head
BLINK_FACE = "EyesClosed"
HAIRS = sorted(f[:-3] for f in os.listdir(os.path.join(NODE, "node_modules/@opeepsfun/open-peeps/build/head"))
               if f.endswith(".js") and f != "index.js") if os.path.isdir(NODE) else []

DEFAULT_CAST = {  # used when a storyboard references an unknown id
    "a": {"hair": "ShortTwo"}, "b": {"hair": "LongHair"}, "c": {"hair": "Afro"},
    "d": {"hair": "Bun"}, "e": {"hair": "Pomp"}, "f": {"hair": "MediumBangs"},
}

_rng = np.random.default_rng(7)
set_theme(TH.DEFAULT)


def _hatch(shape, spacing, angle, thick=1, jitter=1.0, seed=0):
    r = np.random.default_rng(seed)
    m = np.zeros(shape, np.uint8)
    h, w = shape
    d = int(math.hypot(h, w)) + 4
    a = math.radians(angle)
    ca, sa, cn, sn = math.cos(a), math.sin(a), math.cos(a + math.pi / 2), math.sin(a + math.pi / 2)
    for k in range(-d, d, max(2, spacing)):
        off = k + r.uniform(-jitter, jitter)
        cx, cy = w / 2 + off * cn, h / 2 + off * sn
        cv2.line(m, (int(cx - d * ca), int(cy - d * sa)), (int(cx + d * ca), int(cy + d * sa)), 255, thick, cv2.LINE_AA)
    return m


def _svg_to_rgba(svg_path, height):
    import cairosvg
    png = cairosvg.svg2png(url=svg_path, output_height=int(height))
    return np.array(Image.open(io.BytesIO(png)).convert("RGBA"))


def _style_layers(body, head, height, cloth):
    """Recolor + hatch Open Peeps layers into the active theme's sketch style.
    Returns (fill RGBA, outline mask uint8) at the given pixel height."""
    k = max(1, int(round(height / 260)))  # scale-aware kernel sizes
    cloth = np.array(color(cloth, "cloth"))
    cloth_ink = (cloth * 0.68).astype(int)
    cloth_dark = (cloth * 0.60).astype(int)
    ink, skin = np.array(PAL["ink"], float), np.array(PAL["skin"], float)
    out, lines = [], None
    for layer, is_body in ((body, True), (head, False)):
        rgb, a = layer[..., :3].astype(int), layer[..., 3]
        key = ((rgb[..., 0] - rgb[..., 1]) > 70) & ((rgb[..., 2] - rgb[..., 1]) > 70) & (a > 0)
        dark = (rgb.sum(-1) < 200) & (a > 128)
        ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5 * k + 1, 5 * k + 1))
        big = cv2.morphologyEx(dark.astype(np.uint8) * 255, cv2.MORPH_OPEN, ker) > 0
        o = layer.copy()
        # neutral pixels (outlines, skin, teeth, anti-aliasing) -> blend between theme ink and skin
        sat = rgb.max(-1) - rgb.min(-1)
        neutral = (sat < 40) & ~key & (a > 0)
        L = (rgb.mean(-1) / 255.0)[..., None]
        o[neutral, :3] = (ink * (1 - L) + skin * L)[neutral].astype(np.uint8)
        sp = max(5, int(height / 95))
        if is_body:
            o[key, :3] = cloth                                   # light cloth + diagonal hatching
            hk = _hatch(key.shape, sp, 52, 1, seed=1)
            o[key & (hk > 100), :3] = cloth_ink
            o[big, :3] = cloth_dark                              # black garments -> dark cloth tone
            hb = _hatch(key.shape, sp, 52, 1, seed=2)
            o[big & (hb > 100), :3] = cloth_ink // 2 + 30
            g = (np.abs(rgb[..., 0] - rgb[..., 1]) < 8) & (np.abs(rgb[..., 1] - rgb[..., 2]) < 8) & \
                (rgb[..., 0] > 140) & (rgb[..., 0] < 225) & (a > 200)
            if g.mean() > 0.01:                                  # plain grey props (laptop): wipe logos
                cnts, _ = cv2.findContours(g.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                filled = np.zeros(g.shape, np.uint8)
                cv2.drawContours(filled, [c for c in cnts if cv2.contourArea(c) > g.size * 0.01], -1, 255, -1)
                inner = cv2.erode(filled, ker, iterations=2) > 0
                fix = inner & dark & ~big
                o[fix, :3] = o[g][:, :3].mean(0).astype(np.uint8) if g.any() else o[fix, :3]
                dark = dark & ~fix
        else:
            o[big, :3] = PAL["hair"]
            hh = _hatch(key.shape, max(4, sp - 1), -58, 1, seed=3)  # scribbly highlights in hair
            sel = big & (hh > 120) & (np.random.default_rng(4).random(key.shape) > 0.3)
            o[sel, :3] = PAL["hair_hi"]
        ln = dark & ~big
        lines = ln if lines is None else (lines | ln)
        out.append(o)
    fill = out[0].astype(np.float32)
    ha = out[1][..., 3:4].astype(np.float32) / 255
    fill[..., :3] = fill[..., :3] * (1 - ha) + out[1][..., :3] * ha
    fill[..., 3:4] = np.maximum(fill[..., 3:4], out[1][..., 3:4])
    return fill.astype(np.uint8), (lines.astype(np.uint8) * 255)


def _hash(obj):
    return hashlib.sha1(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:16]


def char_variants_needed(cast, requests):
    """requests: iterable of (cast_id, pose, face). Returns list of spec dicts.
    Clothing colour: cast[cid]["cloth"] if given, else the theme's palette (by cast order)."""
    specs = []
    order = list(cast.keys())
    for cid, pose, face in requests:
        c = {**DEFAULT_CAST.get(cid, {"hair": "ShortTwo"}), **cast.get(cid, {})}
        if "cloth" not in cast.get(cid, {}):
            i = order.index(cid) if cid in order else sum(map(ord, cid))
            c["cloth"] = THEME["cloths"][i % len(THEME["cloths"])]
        specs.append(dict(cid=cid, body=POSES.get(pose, pose), head=c.get("hair", "ShortTwo"), face=face,
                          beard=c.get("beard"), accessory=c.get("accessory"), skin=c.get("skin", "#FFFFFF"),
                          cloth=c.get("cloth", "cloth")))
    return specs


def render_characters(specs, height):
    """Render (and cache) styled character PNGs. Returns {spec_key: (fill_png_path, line_png_path)}."""
    os.makedirs(os.path.join(CACHE, "peeps"), exist_ok=True)
    todo, result = [], {}
    for s in specs:
        key = _hash({**s, "h": int(height), "v": 4, "theme": THEME["name"]})
        fp = os.path.join(CACHE, "peeps", key + "_fill.png")
        lp = os.path.join(CACHE, "peeps", key + "_line.png")
        result[spec_key(s)] = (fp, lp)
        if not (os.path.exists(fp) and os.path.exists(lp)):
            todo.append((s, key, fp, lp))
    if not todo:
        return result
    with tempfile.TemporaryDirectory() as td:
        jobs = []
        for s, key, _, _ in todo:
            for only in ("body", "head"):
                jobs.append(dict(body=s["body"], head=s["head"], face=s["face"], beard=s["beard"],
                                 accessory=s["accessory"], skin=s["skin"], top="#FF00FF", only=only,
                                 out=os.path.join(td, f"{key}_{only}.svg")))
        jf = os.path.join(td, "jobs.json")
        json.dump(jobs, open(jf, "w"))
        subprocess.run(["node", os.path.join(NODE, "peeps.cjs"), jf], check=True, capture_output=True)
        for s, key, fp, lp in todo:
            body = _svg_to_rgba(os.path.join(td, f"{key}_body.svg"), height)
            head = _svg_to_rgba(os.path.join(td, f"{key}_head.svg"), height)
            fill, lines = _style_layers(body, head, height, s["cloth"])
            Image.fromarray(fill).save(fp)
            Image.fromarray(lines).save(lp)
    return result


def spec_key(s):
    return f'{s["cid"]}|{s["body"]}|{s["face"]}'


# ---------------------------------------------------------------- icons
def icon_path(name):
    for style in ("outline", "filled"):
        p = os.path.join(ICON_DIR, style, name + ".svg")
        if os.path.exists(p):
            return p
    return None


_WARNED_ICONS = set()


def render_icon(name, size, col="ink", stroke=1.6):
    """Tabler icon -> RGBA numpy (cached). Unknown names fall back to 'question-mark' with a warning."""
    p = icon_path(name)
    if p is None:
        if name not in _WARNED_ICONS:
            _WARNED_ICONS.add(name)
            near = suggest_icons(name)
            print(f"[icons] unknown icon '{name}', drawn as '?'" + (f"; did you mean: {', '.join(near)}" if near else ""),
                  file=sys.stderr)
        p = icon_path("question-mark")
    rgb = color(col)
    os.makedirs(os.path.join(CACHE, "icons"), exist_ok=True)
    key = _hash({"n": name, "s": int(size), "c": rgb, "w": stroke})
    out = os.path.join(CACHE, "icons", key + ".png")
    if not os.path.exists(out):
        import cairosvg
        svg = open(p).read().replace('stroke-width="2"', f'stroke-width="{stroke}"')
        hexc = "#%02x%02x%02x" % rgb
        svg = svg.replace('stroke="currentColor"', f'stroke="{hexc}"').replace('fill="currentColor"', f'fill="{hexc}"')
        png = cairosvg.svg2png(bytestring=svg.encode(), output_width=int(size), output_height=int(size))
        open(out, "wb").write(png)
    return np.array(Image.open(out).convert("RGBA"))


def list_icons(query=""):
    names = sorted(f[:-4] for f in os.listdir(os.path.join(ICON_DIR, "outline")))
    return [n for n in names if query in n]


def suggest_icons(name, n=6):
    """Closest existing icon names for an unknown one."""
    import difflib
    return difflib.get_close_matches(name, list_icons(), n=n, cutoff=0.6)
