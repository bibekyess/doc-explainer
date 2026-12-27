"""Rendering engine: hand-drawn primitives, timed elements, scenes, frames.

Coordinates in templates are *design units*: 1920x1080 (landscape) or 1080x1920
(portrait). The engine multiplies by RS (render scale) so drafts can render at 0.5x.
Every element is a pure function of time -> frames can be rendered in any order
(parallel workers render separate chunks).
"""
import math
import numpy as np, cairocffi as cairo
from PIL import Image, ImageDraw
import assets as A

FPS = 30
FORMATS = {"landscape": (1920, 1080), "portrait": (1080, 1920)}


# ================================================================ easing
def clamp(v, a=0.0, b=1.0): return a if v < a else b if v > b else v
def smooth(u): u = clamp(u); return u * u * (3 - 2 * u)
def ease_out(u): u = clamp(u); return 1 - (1 - u) ** 3
def back(u):
    u = clamp(u); c1 = 1.70158; c3 = c1 + 1
    return 1 + c3 * (u - 1) ** 3 + c1 * (u - 1) ** 2


# ================================================================ surfaces
def rgba_to_surface(arr):
    """numpy RGBA uint8 -> cairo ImageSurface (premultiplied BGRA)."""
    h, w = arr.shape[:2]
    a = arr[..., 3:4].astype(np.uint16)
    pm = (arr[..., :3].astype(np.uint16) * a // 255).astype(np.uint8)
    bgra = np.empty((h, w, 4), np.uint8)
    bgra[..., 0], bgra[..., 1], bgra[..., 2], bgra[..., 3] = pm[..., 2], pm[..., 1], pm[..., 0], arr[..., 3]
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    stride = surf.get_stride()
    buf = np.ndarray((h, stride // 4, 4), np.uint8, surf.get_data())
    buf[:, :w] = bgra
    surf.mark_dirty()
    return surf


_paper_cache = {}


def paper_surface(W, H, rs):
    """Background for the active theme (cached per theme + size)."""
    import cv2
    bg_spec = A.THEME["bg"]
    key = (A.THEME["name"], W, H)
    if key in _paper_cache:
        return _paper_cache[key]
    rng = np.random.default_rng(5)
    base = np.array(bg_spec["base"], np.float32)
    bg = np.empty((H, W, 3), np.float32)
    bg[:] = base
    dark = base.mean() < 110
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r2 = ((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 1.5)) ** 2
    pat = bg_spec.get("pattern", "grid")
    step = max(6, int(bg_spec.get("step", 44) * rs))
    lw = max(1, int(round(1.5 * rs)))
    if pat == "grid":
        bg[:, ::step] *= 0.94; bg[::step, :] *= 0.94
    elif pat == "dots" or pat == "dots_glow":
        ys, xs = np.arange(step // 2, H, step), np.arange(step // 2, W, step)
        r = max(1, int(2.2 * rs))
        tone = 1.35 if dark else 0.86
        for y in ys:
            for x in xs:
                bg[max(0, y - r):y + r, max(0, x - r):x + r] *= tone
        if pat == "dots_glow":
            bg += (np.exp(-r2 * 1.4)[..., None] * np.array([30, 36, 70], np.float32))
    elif pat == "ruled":
        top = int(step * 2.2)
        for y in range(top, H, step):
            bg[y:y + lw] = bg[y:y + lw] * 0.55 + np.array([120, 170, 220], np.float32) * 0.45
        mx = int(W * (0.035 if W > H else 0.03))
        bg[:, mx:mx + lw * 2] = bg[:, mx:mx + lw * 2] * 0.4 + np.array([230, 110, 110], np.float32) * 0.6
    elif pat == "blueprint":
        bg[:, ::step] = bg[:, ::step] * 0.82 + 255 * 0.18 * 0.5
        bg[::step, :] = bg[::step, :] * 0.82 + 255 * 0.18 * 0.5
        big = step * 5
        bg[:, ::big] = bg[:, ::big] * 0.7 + 255 * 0.3 * 0.6
        bg[::big, :] = bg[::big, :] * 0.7 + 255 * 0.3 * 0.6
    elif pat == "fiber":
        small = np.zeros((H // 2, W // 2), np.uint8)
        for _ in range(int(W * H / 900)):
            x, y = rng.integers(0, W // 2), rng.integers(0, H // 2)
            a = rng.uniform(0, np.pi); L = rng.uniform(4, 16)
            cv2.line(small, (int(x), int(y)), (int(x + L * np.cos(a)), int(y + L * np.sin(a))), int(rng.integers(40, 120)), 1, cv2.LINE_AA)
        fib = cv2.resize(small, (W, H)).astype(np.float32) / 255
        bg *= (1 - 0.10 * fib[..., None])
        blot = cv2.GaussianBlur(rng.normal(0, 1, (H // 8, W // 8)).astype(np.float32), (0, 0), 3)
        bg *= (1 + 0.05 * cv2.resize(blot, (W, H))[..., None])
    elif pat == "chalk":
        blot = cv2.GaussianBlur(rng.normal(0, 1, (H // 6, W // 6)).astype(np.float32), (0, 0), 4)
        bg += 10 * cv2.resize(blot, (W, H))[..., None]
        smear = np.zeros((H // 2, W // 2), np.uint8)
        for _ in range(7):                                   # faint eraser swirls
            cx, cy = rng.integers(0, W // 2), rng.integers(0, H // 2)
            cv2.ellipse(smear, (int(cx), int(cy)), (int(rng.integers(60, 200)), int(rng.integers(20, 70))),
                        float(rng.uniform(0, 180)), 0, 360, 255, int(rng.integers(14, 40)))
        smear = cv2.GaussianBlur(smear, (0, 0), 12)
        bg += 18 * (cv2.resize(smear, (W, H)).astype(np.float32) / 255)[..., None]
    vig = 1 - (0.10 if dark else 0.16) * r2
    bg *= vig[..., None]
    bg += rng.normal(0, 3.0, (H, W, 1))
    rgba = np.dstack([bg.clip(0, 255).astype(np.uint8), np.full((H, W), 255, np.uint8)])
    surf = rgba_to_surface(rgba)
    _paper_cache[key] = surf
    return surf


# ================================================================ rough geometry
def _wobble(pts, seed, amp, closed=True):
    pts = np.asarray(pts, float)
    segs = list(zip(pts, np.roll(pts, -1, 0))) if closed else list(zip(pts[:-1], pts[1:]))
    dense = []
    for p, q in segs:
        L = float(np.hypot(*(q - p)))
        m = max(2, int(L / 7))
        for k in range(m):
            dense.append(p + (q - p) * k / m)
    if not closed:
        dense.append(pts[-1])
    dense = np.array(dense)
    r = np.random.default_rng(seed)
    s = np.linspace(0, 2 * math.pi, len(dense))
    ph = r.uniform(0, 6.28, 3)
    w = amp * (0.6 * np.sin(2 * s + ph[0]) + 0.3 * np.sin(5 * s + ph[1]) + 0.15 * np.sin(11 * s + ph[2]))
    if not closed:
        w *= np.sin(np.linspace(0, math.pi, len(dense))) ** 0.5
    nrm = np.roll(dense, -1, 0) - np.roll(dense, 1, 0)
    if not closed:
        nrm[0], nrm[-1] = dense[1] - dense[0], dense[-1] - dense[-2]
    nrm = np.stack([-nrm[:, 1], nrm[:, 0]], 1)
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-6
    return dense + nrm * w[:, None]


def rounded_rect_pts(x, y, w, h, r, tail=None):
    """Closed outline of a rounded rect; tail=(base_x, tip_xy, side) inserts a speech tail on 'bottom'/'top'."""
    r = min(r, w / 2, h / 2)
    corners = [(x + w - r, y + r, -90, 0), (x + w - r, y + h - r, 0, 90), (x + r, y + h - r, 90, 180), (x + r, y + r, 180, 270)]
    out = []
    for i, (cx, cy, a0, a1) in enumerate(corners):
        for k in range(10):
            a = math.radians(a0 + (a1 - a0) * k / 9)
            out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        if tail and i == 1 and tail[2] == "bottom":      # bottom edge runs right -> left
            bx, tip, _ = tail
            tw = min(90, w * 0.18)
            out += [(bx + tw, y + h), tip, (bx, y + h)]
        if tail and i == 3 and tail[2] == "top":         # top edge runs left -> right
            bx, tip, _ = tail
            tw = min(90, w * 0.18)
            out += [(bx, y), tip, (bx + tw, y)]
    return out


def ellipse_pts(cx, cy, rx, ry, n=48):
    return [(cx + rx * math.cos(2 * math.pi * k / n), cy + ry * math.sin(2 * math.pi * k / n)) for k in range(n)]


def cloud_pts(cx, cy, rx, ry, bumps=9):
    out = []
    for i in range(bumps):
        a0, a1 = 2 * math.pi * i / bumps, 2 * math.pi * (i + 1) / bumps
        for k in range(8):
            a = a0 + (a1 - a0) * k / 8
            bump = 1 + 0.10 * math.sin(math.pi * k / 8)
            out.append((cx + rx * bump * math.cos(a), cy + ry * bump * math.sin(a)))
    return out


def _path(ctx, pts, n=None, close=False):
    n = len(pts) if n is None else n
    ctx.move_to(*pts[0])
    for p in pts[1:n]:
        ctx.line_to(*p)
    if close:
        ctx.close_path()


def stroke_pts(ctx, pts, u, width, rgb, alpha=1.0, closed=True):
    if u <= 0:
        return
    n = max(2, int(math.ceil(len(pts) * clamp(u))))
    ctx.set_line_width(width)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_source_rgba(*[c / 255 for c in rgb], alpha)
    _path(ctx, pts, n, closed and u >= 1)
    ctx.stroke()


def fill_pts(ctx, pts, rgb, alpha=1.0):
    ctx.set_source_rgba(*[c / 255 for c in rgb], alpha)
    _path(ctx, pts, close=True)
    ctx.fill()


def hatch_pts(ctx, pts, rgb, spacing, width, angle=52, alpha=0.9):
    """Pencil hatching clipped to a polygon."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    ctx.save()
    _path(ctx, pts, close=True)
    ctx.clip()
    ctx.set_source_rgba(*[c / 255 for c in rgb], alpha)
    ctx.set_line_width(width)
    a = math.radians(angle)
    d = math.hypot(x1 - x0, y1 - y0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    k = -d
    while k < d:
        px, py = cx + k * math.cos(a + math.pi / 2), cy + k * math.sin(a + math.pi / 2)
        ctx.move_to(px - d * math.cos(a), py - d * math.sin(a))
        ctx.line_to(px + d * math.cos(a), py + d * math.sin(a))
        k += spacing
    ctx.stroke()
    ctx.restore()


# ================================================================ text
_word_cache = {}


def text_len(f, word, lang):
    tr = A.track(lang)
    if not tr:
        return f.getlength(word)
    return f.getlength(word) + tr * f.size * max(0, len(word) - 1)


def _draw_tracked(d, xy, word, f, fill, lang):
    tr = A.track(lang)
    if not tr:
        d.text(xy, word, font=f, fill=fill); return
    x, y = xy
    for ch in word:
        d.text((x, y), ch, font=f, fill=fill)
        x += f.getlength(ch) + tr * f.size


def _word_surface(word, lang, kind, size, rgb):
    key = (word, lang, kind, int(size), rgb)
    s = _word_cache.get(key)
    if s is None:
        f = A.font(lang, kind, size)
        asc, desc = f.getmetrics()
        w, h = max(1, int(text_len(f, word, lang) + f.size * 0.3) + 6), asc + desc + 6
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        _draw_tracked(ImageDraw.Draw(im), (2, 2), word, f, rgb + (255,), lang)
        s = rgba_to_surface(np.array(im))
        if len(_word_cache) > 4000:
            _word_cache.clear()
        _word_cache[key] = s
    return s


def _norm(w):
    return "".join(ch for ch in w.lower() if ch.isalnum())


class TextBlock:
    """Word-wrapped, word-revealable text with optional highlighted phrases."""

    def __init__(self, text, lang, size, max_w, kind="text", align="left", rgb=None, highlights=(), line_gap=1.18):
        self.lang, self.kind, self.size = lang, kind, size
        self.rgb = A.color(rgb, "ink")
        text = A.fix_glyphs(text, lang, kind)
        highlights = [A.fix_glyphs(h, lang, kind) for h in highlights]
        f = A.font(lang, kind, size)
        space = f.getlength(" ") * (0.8 if A.track(lang) < -0.03 else 1.0)
        self.lines, line, lw = [], [], 0.0
        for para in str(text).split("\n"):
            for w in para.split():
                ww = text_len(f, w, lang)
                if line and lw + space + ww > max_w:
                    self.lines.append((line, lw)); line, lw = [], 0.0
                lw = lw + (space if line else 0) + ww
                line.append((w, ww))
            if line:
                self.lines.append((line, lw)); line, lw = [], 0.0
        # avoid a lonely last word: re-wrap narrower while the line count stays the same
        if len(self.lines) >= 2 and self.lines[-1][1] < max_w * 0.3 and not getattr(self, "_balanced", False):
            for k in (0.9, 0.8, 0.7):
                tb = TextBlock.__new__(TextBlock)
                tb._balanced = True
                tb.__init__(text, lang, size, max_w * k, kind, "left", rgb, (), line_gap)
                if len(tb.lines) == len(self.lines) and tb.lines[-1][1] >= max_w * 0.3:
                    self.lines = tb.lines
                    break
        asc, desc = f.getmetrics()
        self.lh = (asc + desc) * line_gap
        self.h = self.lh * len(self.lines)
        self.w = max((lw for _, lw in self.lines), default=0)
        self.words = []  # (word, x, y, w, line_index)
        for i, (ln, lw) in enumerate(self.lines):
            x = {"left": 0, "center": (max_w - lw) / 2, "right": max_w - lw}[align]
            for w, ww in ln:
                self.words.append([w, x, i * self.lh, ww, i, False])
                x += ww + space
        self.max_w = max_w
        flat = [_norm(w[0]) for w in self.words]
        for ph in highlights or ():
            toks = [_norm(t) for t in str(ph).split() if _norm(t)]
            if not toks:
                continue
            for s in range(len(flat) - len(toks) + 1):
                if all(toks[j] and (toks[j] == flat[s + j] or (self.lang != "en" and toks[j] in flat[s + j]))
                       for j in range(len(toks))):
                    for j in range(len(toks)):
                        self.words[s + j][5] = True

    @staticmethod
    def fit(text, lang, max_w, max_h, size, min_size=28, **kw):
        while True:
            tb = TextBlock(text, lang, size, max_w, **kw)
            if tb.h <= max_h or size <= min_size:
                return tb
            size = int(size * 0.92)

    def draw(self, ctx, x, y, u=1.0, hl_u=1.0, alpha=1.0, hl_rgb=None):
        n = len(self.words)
        shown = n if u >= 1 else int(n * clamp(u) + 0.999) if u > 0 else 0
        hl = A.color(hl_rgb, "yellow")
        mode = A.THEME.get("highlight", "marker")
        if hl_u > 0 and mode == "color":   # dark themes: coloured words + wavy underline
            runs = {}
            for w, wx, wy, ww, li, h in self.words:
                if h:
                    r = runs.setdefault(li, [wx, wx + ww, wy])
                    r[0], r[1] = min(r[0], wx), max(r[1], wx + ww)
            for li, (a, b, wy) in runs.items():
                yb = y + wy + self.size * 1.12
                n = max(2, int((b - a) * clamp(hl_u) / 6))
                ctx.set_source_rgba(*[c / 255 for c in hl], alpha)
                ctx.set_line_width(max(3, self.size * 0.07)); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                ctx.move_to(x + a, yb)
                for k in range(1, n + 1):
                    xx = x + a + (b - a) * clamp(hl_u) * k / n
                    ctx.line_to(xx, yb + math.sin(k * 1.3) * self.size * 0.04)
                ctx.stroke()
        if hl_u > 0 and mode == "marker":   # highlight runs per line, wiping left -> right
            runs = {}
            for w, wx, wy, ww, li, h in self.words:
                if h:
                    r = runs.setdefault(li, [wx, wx + ww, wy])
                    r[0], r[1] = min(r[0], wx), max(r[1], wx + ww)
            for li, (a, b, wy) in runs.items():
                pad = self.size * 0.12
                width = (b - a + 2 * pad) * clamp(hl_u)
                ctx.set_source_rgba(*[c / 255 for c in hl], 0.95 * alpha)
                rx, ry, rh = x + a - pad, y + wy + self.size * 0.10, self.size * 1.08
                ctx.new_path()
                ctx.move_to(rx + 4, ry + 2); ctx.line_to(rx + width, ry); ctx.line_to(rx + width - 3, ry + rh)
                ctx.line_to(rx, ry + rh + 2); ctx.close_path(); ctx.fill()
        for i, (w, wx, wy, ww, li, h) in enumerate(self.words[:shown]):
            if h and mode == "color" and hl_u > 0:
                s2 = _word_surface(w, self.lang, self.kind, self.size, hl)
                s = _word_surface(w, self.lang, self.kind, self.size, self.rgb)
                ctx.set_source_surface(s, x + wx - 2, y + wy - 2); ctx.paint_with_alpha(alpha * (1 - clamp(hl_u)))
                ctx.set_source_surface(s2, x + wx - 2, y + wy - 2); ctx.paint_with_alpha(alpha * clamp(hl_u))
                continue
            s = _word_surface(w, self.lang, self.kind, self.size, self.rgb)
            ctx.set_source_surface(s, x + wx - 2, y + wy - 2)
            ctx.paint_with_alpha(alpha)


# ================================================================ elements
class El:
    """Base timed element. t0 = start (scene seconds), din = draw-in duration."""
    z = 0
    sfx = None  # 'pop' | 'scribble' | 'tick' | None
    screen = False  # True: drawn after the camera transform is restored (doesn't zoom), still scaled by rs

    def __init__(self, t0=0.0, din=0.6, **kw):
        self.t0, self.din = t0, din
        self.__dict__.update(kw)

    def u(self, t):
        return clamp((t - self.t0) / max(1e-3, self.din))

    def draw(self, ctx, t, sc):
        raise NotImplementedError


class Bubble(El):
    """Speech/thought/box bubble with text. kind: speech|thought|box|note."""
    z = 5
    sfx = "scribble"

    def __init__(self, x, y, w, h, text, lang, tail=None, kind="speech", size=64, highlights=(), fill="white",
                 align="left", words_per_s=4.0, hl_at=None, autofit=False, keep="bl", text_rgb=None, **kw):
        super().__init__(**kw)
        if autofit and text:   # shrink box to the text; keep = corner that stays put
            pad0 = size * (0.9 if kind == "thought" else 0.55)
            tb0 = TextBlock.fit(text, lang, w - 2 * pad0, h - 2 * pad0 * 0.8, size, highlights=highlights, align=align)
            w2 = min(w, max(tb0.w + 2 * pad0 + 10, w * 0.5))
            h2 = min(h, max(tb0.h + 2 * pad0 * 0.9, size * 2.6))
            if "r" in keep:
                x += w - w2
            if "b" in keep:
                y += h - h2
            w, h = w2, h2
            if tail:   # keep the tail base inside the shrunken box
                tw = min(90, w * 0.18)
                tail = (min(max(tail[0], x + size * 0.9), x + w - tw - size * 0.9), tail[1], tail[2])
        self.x, self.y, self.w, self.h = x, y, w, h
        seed = int(x * 7 + y * 3) % 997
        pad = size * 0.55
        if kind == "thought":
            self.pts = _wobble(cloud_pts(x + w / 2, y + h / 2, w / 2, h / 2), seed, 2.0)
            pad = size * 0.9
        else:
            r = size * 1.1 if kind == "speech" else size * 0.35
            self.pts = _wobble(rounded_rect_pts(x, y, w, h, r, tail if kind == "speech" else None), seed, 2.4)
        self.pts2 = _wobble(np.asarray(self.pts)[::4], seed + 1, 1.6) + 1.5
        self.dots = []
        if kind == "thought" and tail:
            tx, ty = tail[1]
            for k, f in enumerate((0.35, 0.65)):
                self.dots.append((tx + (x + w / 2 - tx) * f * 0.35, ty + (y + h - ty) * f * 0.6, 8 + 7 * k))
        self.kind, self.fill = kind, A.color(fill, "white")
        self.tb = TextBlock.fit(text, lang, w - 2 * pad, h - 2 * pad * 0.8, size, highlights=highlights, align=align,
                                rgb=text_rgb) if text else None
        self.pad = pad
        nw = len(self.tb.words) if self.tb else 0
        self.t_text = self.t0 + self.din * 0.8
        self.text_dur = max(0.3, nw / words_per_s)
        self.t_hl = hl_at if hl_at is not None else self.t_text + self.text_dur + 0.15

    def draw(self, ctx, t, sc):
        u = self.u(t)
        if u <= 0:
            return
        for (dx, dy, r) in self.dots:
            if u > 0.2:
                fill_pts(ctx, ellipse_pts(dx, dy, r, r * 0.8, 16), self.fill, 0.95)
                stroke_pts(ctx, ellipse_pts(dx, dy, r, r * 0.8, 16), 1, 3.5, A.PAL["ink"])
        if u >= 1:
            fill_pts(ctx, self.pts, self.fill, 0.94)
        else:
            fill_pts(ctx, self.pts, self.fill, 0.94 * smooth((u - 0.6) / 0.4))
        stroke_pts(ctx, self.pts, u, 5.0, A.PAL["ink"])
        stroke_pts(ctx, self.pts2, u, 1.8, A.PAL["ink"], 0.6)
        if self.tb:
            tu = clamp((t - self.t_text) / self.text_dur)
            hu = smooth((t - self.t_hl) / 0.45)
            ty = self.y + (self.h - self.tb.h) / 2
            self.tb.draw(ctx, self.x + self.pad, ty, tu, hu)


class Text(El):
    """Free text (headings, labels). reveal: 'type' (word by word) | 'fade'."""
    z = 6

    def __init__(self, x, y, text, lang, size=64, max_w=1600, kind="text", align="left", rgb=None,
                 reveal="type", words_per_s=5.0, highlights=(), max_h=None, hl_at=None, anchor="top", **kw):
        super().__init__(**kw)
        self.tb = (TextBlock.fit(text, lang, max_w, max_h, size, kind=kind, align=align, rgb=rgb, highlights=highlights)
                   if max_h else TextBlock(text, lang, size, max_w, kind=kind, align=align, rgb=rgb, highlights=highlights))
        self.x, self.y, self.reveal = x, y, reveal
        if anchor == "middle":
            self.y = y - self.tb.h / 2
        elif anchor == "bottom":
            self.y = y - self.tb.h
        if reveal == "type":
            self.din = max(0.3, len(self.tb.words) / words_per_s)
        self.t_hl = hl_at if hl_at is not None else self.t0 + self.din + 0.15

    def draw(self, ctx, t, sc):
        u = self.u(t)
        if u <= 0:
            return
        hu = smooth((t - self.t_hl) / 0.45)
        if self.reveal == "type":
            self.tb.draw(ctx, self.x, self.y, u, hu)
        else:
            self.tb.draw(ctx, self.x, self.y, 1.0, hu, alpha=smooth(u))


class Icon(El):
    z = 7
    sfx = "pop"

    def __init__(self, cx, cy, name, size=160, col="ink", stroke=1.6, rs=1.0, bob=True, **kw):
        super().__init__(**kw)
        self.cx, self.cy, self.size, self.bob = cx, cy, size, bob
        self.surf = rgba_to_surface(A.render_icon(name, size * rs, col, stroke))
        self.rs = rs
        self.din = kw.get("din", 0.35)

    def draw(self, ctx, t, sc):
        u = self.u(t)
        if u <= 0:
            return
        s = back(u)
        dy = 4 * math.sin((t - self.t0) * 2.2) if self.bob else 0
        ctx.save()
        ctx.translate(self.cx, self.cy + dy)
        ctx.scale(s / self.rs, s / self.rs)
        ctx.set_source_surface(self.surf, -self.surf.get_width() / 2, -self.surf.get_height() / 2)
        ctx.paint_with_alpha(clamp(u * 3))
        ctx.restore()


class Stroke(El):
    """Any hand-drawn polyline: arrows, underlines, marks, dividers, circles."""
    z = 4
    sfx = "scribble"

    def __init__(self, pts, width=6, col="ink", closed=False, arrow=False, fill=None, hatch=None, alpha=1.0, **kw):
        super().__init__(**kw)
        self.pts, self.width, self.rgb, self.closed = pts, width, A.color(col), closed
        self.fill = A.color(fill) if fill else None
        self.hatch = A.color(hatch) if hatch else None
        self.alpha = alpha
        self.head = None
        if arrow and len(pts) >= 2:
            p, q = np.asarray(pts[-6 if len(pts) > 6 else 0]), np.asarray(pts[-1])
            d = q - p
            d /= (np.linalg.norm(d) + 1e-6)
            L = width * 5
            n = np.array([-d[1], d[0]])
            self.head = [q - d * L + n * L * 0.6, q, q - d * L - n * L * 0.6]

    def draw(self, ctx, t, sc):
        u = self.u(t)
        if u <= 0:
            return
        if self.closed and (self.fill or self.hatch):
            a = smooth((u - 0.5) / 0.5)
            if self.fill:
                fill_pts(ctx, self.pts, self.fill, 0.95 * a * self.alpha)
            if self.hatch and a > 0:
                hatch_pts(ctx, self.pts, self.hatch, 11, 2.0, alpha=0.8 * a)
        stroke_pts(ctx, self.pts, u, self.width, self.rgb, self.alpha, self.closed)
        if self.head is not None and u >= 1:
            stroke_pts(ctx, self.head, 1, self.width, self.rgb, self.alpha, closed=False)


def line_pts(p0, p1, seed=0, bow=0.0, amp=2.0):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    n = 24
    s = np.linspace(0, 1, n)[:, None]
    d = p1 - p0
    nrm = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-6)
    pts = p0 + d * s + nrm * (bow * np.sin(math.pi * s))
    return _wobble(pts, seed, amp, closed=False)


def check_pts(cx, cy, s):
    return [(cx - s * 0.5, cy), (cx - s * 0.15, cy + s * 0.38), (cx + s * 0.55, cy - s * 0.45)]


def cross_pts(cx, cy, s):
    return [(cx - s * .45, cy - s * .45), (cx + s * .45, cy + s * .45), (cx + s * .45, cy - s * .45), (cx - s * .45, cy + s * .45)]


class Bar(El):
    """Growing hatched bar for charts. Grows upward (vertical) or rightward."""
    z = 4

    def __init__(self, x, y, w, h, col="blue", horizontal=False, **kw):
        super().__init__(**kw)
        self.x, self.y, self.w, self.h, self.rgb, self.hz = x, y, w, h, A.color(col), horizontal

    def draw(self, ctx, t, sc):
        u = ease_out(self.u(t))
        if u <= 0:
            return
        if self.hz:
            box = (self.x, self.y, self.w * u, self.h)
        else:
            box = (self.x, self.y + self.h * (1 - u), self.w, self.h * u)
        x, y, w, h = box
        if w < 2 or h < 2:
            return
        pts = _wobble([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], int(self.x) % 97, 1.5)
        fill_pts(ctx, pts, tuple(int(c * 0.35 + p * 0.65) for c, p in zip(self.rgb, A.PAL["paper"])), 0.95)
        hatch_pts(ctx, pts, self.rgb, 12, 2.2)
        stroke_pts(ctx, pts, 1, 4.5, A.PAL["ink"])


class Counter(El):
    """Number that counts up: '72%', '$1.2M', '10x'."""
    z = 6
    sfx = "tick"

    def __init__(self, cx, cy, value, lang, size=260, col="ink", max_w=None, **kw):
        super().__init__(**kw)
        import re
        m = re.match(r"^([^\d\-]*)(-?[\d,]*\.?\d+)(.*)$", str(value))
        self.pre, self.num, self.post = (m.group(1), m.group(2), m.group(3)) if m else ("", None, str(value))
        self.dec = len(self.num.split(".")[1]) if self.num and "." in self.num else 0
        self.comma = bool(self.num and "," in self.num)
        self.cx, self.cy, self.lang, self.size, self.rgb = cx, cy, lang, size, A.color(col)
        self.din = kw.get("din", 1.4)
        if max_w:   # shrink so the final (widest) value fits
            while self.size > 40 and TextBlock(self.text_at(1.0), lang, self.size, 9999, kind="head").w > max_w:
                self.size = int(self.size * 0.92)

    def text_at(self, u):
        if self.num is None:
            return self.post
        v = float(self.num.replace(",", "")) * ease_out(u)
        s = f"{v:,.{self.dec}f}" if self.comma else f"{v:.{self.dec}f}"
        return f"{self.pre}{s}{self.post}"

    def draw(self, ctx, t, sc):
        u = self.u(t)
        if u <= 0:
            return
        tb = TextBlock(self.text_at(u), self.lang, self.size, 3000, kind="head", rgb=self.rgb)
        tb.draw(ctx, self.cx - tb.w / 2, self.cy - tb.h / 2, 1.0, 0, alpha=smooth(u * 4))


class Peep(El):
    """An Open Peeps character: sketched in (outline wipe, then fill), breathes, blinks, talks.
    x = centre, y = bottom (design units). h = height. flip=True faces left."""
    z = 3
    sfx = "scribble"

    def __init__(self, cid, x, y, h, pose="explain", mood="calm", flip=False, talk=(), env=None, rs=1.0,
                 out_at=None, **kw):
        super().__init__(**kw)
        self.cid, self.x, self.y, self.h, self.pose, self.mood, self.flip = cid, x, y, h, pose, mood, flip
        self.talk, self.env, self.rs, self.out_at = list(talk), env, rs, out_at
        self.din = kw.get("din", 1.4)
        self.seed = (sum(map(ord, cid)) % 1000) / 1000.0
        closed, talk = A.MOODS.get(mood, A.MOODS["calm"])
        self.closed_face, self.talk_face = closed, talk
        self.surfs = None

    def requests(self):
        fs = {self.closed_face, self.talk_face, *A.REF_FACES}
        return [(self.cid, self.pose, f) for f in sorted(fs)]

    def bind(self, paths):
        """paths: {spec_key: (fill_png, line_png)} from assets.render_characters.
        Builds three fill variants that share the SAME eyes: closed mouth, open mouth, blink."""
        body = A.POSES.get(self.pose, self.pose)
        key = (A.THEME["name"], self.cid, body, self.closed_face, self.talk_face, self.h, self.rs)
        if key not in _PEEP_CACHE:
            load = lambda f: np.array(Image.open(paths[f"{self.cid}|{body}|{f}"][0]).convert("RGBA"))
            closed = load(self.closed_face)
            line = np.array(Image.open(paths[f"{self.cid}|{body}|{self.closed_face}"][1]))
            ref_a, ref_b = load(A.REF_FACES[0]), load(A.REF_FACES[1])
            eye_band, split = _face_bands(ref_a, ref_b)
            opened = _swap_mouth(closed, load(self.talk_face), split)
            blink = _blink(closed, eye_band, split)
            la = np.zeros(closed.shape, np.uint8)
            la[..., :3] = A.PAL["ink"]
            la[..., 3] = line
            _PEEP_CACHE[key] = ({"closed": rgba_to_surface(closed), "open": rgba_to_surface(opened),
                                 "blink": rgba_to_surface(blink)}, rgba_to_surface(la), closed.shape)
        self.surfs, self.line_surf, shp = _PEEP_CACHE[key]
        self.pw, self.ph = shp[1] / self.rs, shp[0] / self.rs

    def face_at(self, t):
        mouth_open = False
        if any(a <= t < b for a, b in self.talk):
            i = int(t * FPS)
            if self.env is not None:
                mouth_open = 0 <= i < len(self.env) and bool(self.env[i])
            else:
                mouth_open = (i // 4) % 2 == 0
        if mouth_open:
            return "open"
        period = 3.4 + 1.2 * self.seed
        if ((t + self.seed * 3) % period) < 0.12:
            return "blink"
        return "closed"

    def draw(self, ctx, t, sc):
        u = self.u(t)
        if u <= 0 or self.surfs is None:
            return
        out = 1.0
        if self.out_at is not None:
            out = 1 - smooth((t - self.out_at) / 0.4)
            if out <= 0:
                return
        fill = self.surfs[self.face_at(t) if u >= 1 else "closed"]
        line = self.line_surf
        k = self.h / self.ph
        breathe = 1 + 0.006 * math.sin(t * 2.4 + self.seed * 6)
        ctx.save()
        ctx.translate(self.x, self.y)
        ctx.scale((-k if self.flip else k) / self.rs, k * breathe / self.rs)
        ctx.translate(-fill.get_width() / 2, -fill.get_height())
        u1, u2 = smooth(u / 0.65), smooth((u - 0.5) / 0.5)
        if u2 > 0:
            ctx.set_source_surface(fill, 0, 0)
            ctx.paint_with_alpha(u2 * out)
        if u1 < 1:   # outline sketch-in: diagonal wipe through a gradient mask
            W_, H_ = fill.get_width(), fill.get_height()
            D = W_ + H_
            g = cairo.LinearGradient(0, 0, W_ * 0.6, H_)
            e = clamp(u1 * 1.15)
            g.add_color_stop_rgba(0, 0, 0, 0, 1)
            g.add_color_stop_rgba(max(0.0, e - 0.08), 0, 0, 0, 1)
            g.add_color_stop_rgba(min(1.0, e + 0.001), 0, 0, 0, 0)
            g.add_color_stop_rgba(1, 0, 0, 0, 0)
            ctx.set_source_surface(line, 0, 0)
            ctx.mask(g)
        elif u2 < 1:
            ctx.set_source_surface(line, 0, 0)
            ctx.paint_with_alpha(out)
        ctx.restore()


_PEEP_CACHE = {}   # keyed with the theme name


def _diff_rows(a, b, thr=40):
    d = np.abs(a.astype(np.int16) - b.astype(np.int16)).max(-1) > thr
    rows = np.where(d.any(1))[0]
    groups = []
    for y in rows:
        if groups and y - groups[-1][1] <= max(3, a.shape[0] // 100):
            groups[-1][1] = y
        else:
            groups.append([y, y])
    return d, groups


def _face_bands(ref_a, ref_b):
    """Eye band (y0, y1, x0, x1) and the row that separates eyes from mouth, found by diffing
    two reference faces (they differ in both eyes and mouth, with the unchanged nose in between)."""
    d, g = _diff_rows(ref_a, ref_b)
    if len(g) >= 2:
        eye, mouth = g[0], g[-1]
        split = (g[-2][1] + mouth[0]) // 2
    elif g:
        eye = [g[0][0], int(g[0][0] + (g[0][1] - g[0][0]) * 0.45)]
        split = eye[1] + 2
    else:
        h = ref_a.shape[0]
        return (int(h * .3), int(h * .36), 0, ref_a.shape[1]), int(h * .4)
    cols = np.where(d[eye[0]:eye[1] + 1].any(0))[0]
    return (eye[0], eye[1], int(cols.min()), int(cols.max())), split


def _swap_mouth(closed, src, split):
    """closed face with only its mouth area replaced by src's mouth (rows below `split`)."""
    out = closed.copy()
    d = np.abs(closed.astype(np.int16) - src.astype(np.int16)).max(-1) > 40
    d[:split] = False
    ys, xs = np.where(d)
    if len(ys) == 0:
        return out
    m = max(2, closed.shape[0] // 200)
    y0, y1, x0, x1 = max(split, ys.min() - m), ys.max() + m + 1, max(0, xs.min() - m), xs.max() + m + 1
    out[y0:y1, x0:x1] = src[y0:y1, x0:x1]
    return out


def _blink(face, eye_band, split):
    """Close the eyes: every solid dark blob (pupil) in the eye band becomes a short curved lid line."""
    import cv2
    out = face.copy()
    y0, y1, x0, x1 = eye_band
    pad = max(4, face.shape[0] // 60)
    Y0, Y1, X0, X1 = max(0, y0 - pad), min(split, y1 + pad), max(0, x0 - pad * 2), min(face.shape[1], x1 + pad * 2)
    reg = out[Y0:Y1, X0:X1]
    inkc = np.array(A.PAL["ink"], int)
    dark = ((np.abs(reg[..., :3].astype(int) - inkc).sum(-1) < 120) & (reg[..., 3] > 128)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(dark, 8)
    ink = A.PAL["ink"]
    th = max(2, face.shape[0] // 170)
    for k in range(1, n):
        x, y, w, h, area = st[k]
        if h < 4 or w < 3 or area < 12:
            continue
        if Y0 + y + h > y1 + 2 or Y0 + y < y0 - 2:
            continue                      # outside the eye band (nose, brows above)
        fill = area / float(w * h)
        if fill < 0.6 or not (0.33 < w / h < 1.5):
            continue                      # only solid, roughly round pupils; arcs/brows/lines stay
        cx, cy = x + w / 2, y + h * 0.6
        m = cv2.dilate((lab == k).astype(np.uint8), np.ones((5, 5), np.uint8), iterations=1).astype(bool)
        box = np.zeros_like(m); box[max(0, y - 2):y + h + 3, max(0, x - 2):x + w + 3] = True
        reg[(m | box) & (reg[..., 3] > 0)] = (*A.PAL["skin"], 255)
        xs = np.linspace(cx - w * 0.75, cx + w * 0.75, 12)
        pts = np.stack([xs, cy + h * 0.18 * np.sin(np.pi * (xs - xs[0]) / (xs[-1] - xs[0]))], 1).astype(np.int32)
        cv2.polylines(reg, [pts], False, (*ink, 255), th, cv2.LINE_AA)
    return out


# ================================================================ scene + frame
class Scene:
    def __init__(self, W, H, rs, dur, elements, camera=None, caption_chunks=(), lead=0.0):
        self.W, self.H, self.rs, self.dur = W, H, rs, dur
        self.els = sorted(elements, key=lambda e: e.z)
        self.camera = camera or {"zoom": 1.035, "focus": (0.5, 0.42)}
        self.captions = list(caption_chunks)  # [(t0, t1, text)] in element time
        self.lang = "en"
        self.offset = 0.0                     # seconds of fade-in from the previous scene

    def peeps(self):
        return [e for e in self.els if isinstance(e, Peep)]


def _cam_keyframe(keys, te, W, H):
    """Keyframed camera: keys = [(t, zoom, cx, cy), ...] in element time. (cx, cy) is the design
    point placed at screen anchor (W/2, H*0.46). Zoom interpolates geometrically, centre linearly;
    holds before the first / after the last key. Clamp keeps the visible window inside [0,W]x[0,H]
    (at z=1 this forces cx=ax, cy=ay, i.e. the identity transform, whatever the anchor is)."""
    ax, ay = W / 2, H * 0.46
    keys = sorted(keys, key=lambda k: k[0])
    if te <= keys[0][0]:
        z, cx, cy = keys[0][1], keys[0][2], keys[0][3]
    elif te >= keys[-1][0]:
        z, cx, cy = keys[-1][1], keys[-1][2], keys[-1][3]
    else:
        z = cx = cy = None
        for (ta, za, cxa, cya), (tb, zb, cxb, cyb) in zip(keys, keys[1:]):
            if ta <= te <= tb:
                f = smooth((te - ta) / max(1e-6, tb - ta))
                za, zb = max(za, 1e-6), max(zb, 1e-6)
                z = math.exp(math.log(za) * (1 - f) + math.log(zb) * f)
                cx, cy = cxa + (cxb - cxa) * f, cya + (cyb - cya) * f
                break
    lo, hi = ax / z, W - (W - ax) / z
    cx = W / 2 if lo > hi else clamp(cx, lo, hi)
    lo, hi = ay / z, H - (H - ay) / z
    cy = H / 2 if lo > hi else clamp(cy, lo, hi)
    return z, cx, cy, ax, ay


def _caption_box(text, W, H, portrait, lang):
    """Layout of one caption: (text block, size, max_w, top y, box height)."""
    size = 54 if not portrait else 54
    max_w = W * (0.8 if not portrait else 0.86)
    tb = TextBlock(text, lang, size, max_w, align="center", rgb=(250, 250, 250), line_gap=1.1)
    bh = tb.h + size * 0.45
    y = H - bh - H * 0.035 if not portrait else 1870 - bh
    return tb, size, max_w, y, bh


def caption_top(texts, W, H, portrait, lang):
    """Top edge (design units) of the tallest caption box among texts, or H if there are none."""
    return min([_caption_box(t, W, H, portrait, lang)[3] for t in texts] or [H])


def _draw_caption(ctx, sc, text, W, H, portrait, lang):
    tb, size, max_w, y, bh = _caption_box(text, W, H, portrait, lang)
    x0 = (W - max_w) / 2
    ctx.set_source_rgba(0.08, 0.08, 0.09, 0.72)
    w = tb.w + size * 0.9
    rx = (W - w) / 2
    r = 14
    ctx.new_path()
    ctx.arc(rx + w - r, y + r, r, -math.pi / 2, 0); ctx.arc(rx + w - r, y + bh - r, r, 0, math.pi / 2)
    ctx.arc(rx + r, y + bh - r, r, math.pi / 2, math.pi); ctx.arc(rx + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path(); ctx.fill()
    tb.draw(ctx, x0, y + size * 0.18)


def render_frame(scene, t, prev=None, prev_t=None, fade=0.3, captions=True, portrait=False, surf=None):
    """Return a cairo ImageSurface (BGRA) with the scene at scene-local time t.
    Scenes that follow another one start with `fade` seconds where the previous scene's last
    frame fades out to clean paper; this scene's elements start drawing only after that
    (element time = t - scene.offset)."""
    W, H, rs = scene.W, scene.H, scene.rs
    Wp, Hp = int(W * rs), int(H * rs)
    if surf is None:
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, Wp, Hp)
    ctx = cairo.Context(surf)
    ctx.set_source_surface(paper_surface(Wp, Hp, rs), 0, 0)
    ctx.paint()
    off = getattr(scene, "offset", 0.0)
    if prev is not None and t < off:     # fade-out of the previous scene onto blank paper
        ps = render_frame(prev, prev_t, captions=False, portrait=portrait)
        ctx.set_source_surface(ps, 0, 0)
        ctx.paint_with_alpha(1 - smooth(t / max(1e-3, off)))
        surf.flush()
        return surf
    te = t - off
    ctx.save()
    ctx.scale(rs, rs)
    cam = scene.camera
    ctx.save()
    if "keys" in cam:
        z, cx, cy, ax, ay = _cam_keyframe(cam["keys"], te, W, H)
        ctx.translate(ax, ay); ctx.scale(z, z); ctx.translate(-cx, -cy)
    else:
        z = 1 + (cam.get("zoom", 1.0) - 1) * smooth(te / max(1e-3, scene.dur - off))
        fx, fy = cam.get("focus", (0.5, 0.45))
        ctx.translate(W * fx, H * fy); ctx.scale(z, z); ctx.translate(-W * fx, -H * fy)
    for e in scene.els:
        if not e.screen:
            e.draw(ctx, te, scene)
    ctx.restore()
    for e in scene.els:
        if e.screen:
            e.draw(ctx, te, scene)
    ctx.restore()
    if captions:
        for a, b, txt in scene.captions:
            if a <= te < b:
                ctx.save(); ctx.scale(rs, rs)
                _draw_caption(ctx, scene, txt, W, H, portrait, scene.lang)
                ctx.restore()
                break
    surf.flush()
    return surf


def surface_rgb(surf):
    w, h = surf.get_width(), surf.get_height()
    buf = np.ndarray((h, surf.get_stride() // 4, 4), np.uint8, surf.get_data())[:, :w]
    return buf[..., [2, 1, 0]]
