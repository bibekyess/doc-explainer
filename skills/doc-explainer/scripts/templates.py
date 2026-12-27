"""Scene templates -> timed elements. Each template handles landscape and portrait.

A template gets the scene dict and a TCtx and returns a list of elements.
Timing: narration starts at c.lead and lasts c.narr seconds; c.cue(f) maps a
fraction of the narration to scene time, so visuals land while they are spoken.
"""
import math
import numpy as np
from PIL import Image
import engine as E
import assets as A
import source as SRC

T = {  # UI words per language
    "en": {"recap": "Key takeaways", "vs": "VS", "try_saying": "Try saying"},
    "ko": {"recap": "핵심 정리", "vs": "VS", "try_saying": "이렇게 말해 보세요"},
}


class TCtx:
    def __init__(self, W, H, rs, lang, lead, narr, env, cast_order, beats=None, intro=None,
                step_beats=None, source=None, base_dir=None, caption_top=None):
        self.W, self.H, self.rs, self.lang = W, H, rs, lang
        self.portrait = H > W
        # Portrait busts stand on the bottom edge, right where captions go. With captions on, they
        # stand on `floor` (just above the tallest caption box) instead and shrink by half the rise,
        # so their heads move up by `lift`; templates move what points at a head up by `lift` too.
        top = caption_top if caption_top is not None else H
        self.floor = top - 16 if self.portrait and top < H else H
        self.lift = (H - self.floor) / 2
        self.lead, self.narr, self.env = lead, narr, env
        self.cast_order = cast_order
        # narration beats (walkthrough-style scenes): (t0, t1) windows in scene time
        self.beats, self.intro, self.step_beats = beats, intro, step_beats
        self.source, self.base_dir = source, base_dir
        self.camera = None  # a template may set this to override the scene's camera dict
        self.targets = None  # walkthrough: (image path, crop, [page boxes]) for the --check target preview

    def cue(self, f):
        return self.lead + self.narr * E.clamp(f)

    @property
    def talk(self):
        return [(self.lead, self.lead + self.narr)]

    def cid(self, i):
        return self.cast_order[i % len(self.cast_order)] if self.cast_order else "abcdef"[i]


def _pick(v, cid):
    """pose/mood may be one value or a per-character dict."""
    return v.get(cid) if isinstance(v, dict) else v


def _peep(c, cid, x, y, h, pose, mood, flip=False, talk=True, t0=0.1, **kw):
    pose, mood = _pick(pose, cid), _pick(mood, cid)
    if c.portrait and y >= c.H:   # a bust on the bottom edge: keep it clear of the captions
        y, h = c.floor, h - (c.H - c.floor) / 2
    return E.Peep(cid, x, y, h, pose=pose or "explain", mood=mood or "calm", flip=flip,
                  talk=c.talk if talk else (), env=c.env if talk else None, rs=c.rs, t0=t0, **kw)


def _heading(c, text, y=None, size=None, highlights=(), t0=0.2, max_w=None, align="center", x=None):
    if not text:
        return []
    W = c.W
    size = size or (92 if not c.portrait else 84)
    max_w = max_w or (W * 0.84)
    x = (W - max_w) / 2 if x is None else x
    y = y if y is not None else (70 if not c.portrait else 150)
    el = E.Text(x, y, text, c.lang, size=size, max_w=max_w, kind="head", align=align, t0=t0,
                highlights=highlights, max_h=size * 2.6)
    # scribbled underline under the last line
    tb = el.tb
    ly = y + tb.h + 6
    lw = tb.lines[-1][1] if tb.lines else 0
    lx = x + (max_w - lw) / 2 if align == "center" else x
    ul = E.Stroke(E.line_pts((lx, ly), (lx + lw, ly - 6), seed=int(y), bow=-6, amp=2.5), width=6,
                  col="yellow", t0=t0 + el.din, din=0.45)
    ul.z = 2
    return [el, ul]


def _icon(c, name, cx, cy, size, t0, col="ink"):
    return E.Icon(cx, cy, name, size=size, col=col, rs=c.rs, t0=t0) if name else None


def _bullet(c, x, y, s, kind, t0, n=None):
    """Item marker: 'check' (box + tick), 'cross', 'number', 'dot', 'arrow'."""
    out = []
    if kind == "check":
        box = E._wobble([(x - s / 2, y - s / 2), (x + s / 2, y - s / 2), (x + s / 2, y + s / 2), (x - s / 2, y + s / 2)], int(x + y), 1.5)
        out.append(E.Stroke(box, width=4.5, closed=True, t0=t0, din=0.3))
        out.append(E.Stroke(E._wobble(E.check_pts(x + 6, y - 4, s * 1.15), int(y), 1.0, closed=False), width=7, col="green", t0=t0 + 0.3, din=0.25))
    elif kind == "cross":
        p = E.cross_pts(x, y, s * 0.9)
        out.append(E.Stroke(E.line_pts(p[0], p[1], int(y), amp=1), width=7, col="red", t0=t0, din=0.18))
        out.append(E.Stroke(E.line_pts(p[2], p[3], int(y) + 1, amp=1), width=7, col="red", t0=t0 + 0.18, din=0.18))
    elif kind == "tick":
        out.append(E.Stroke(E._wobble(E.check_pts(x, y, s * 1.1), int(y), 1.0, closed=False), width=7, col="green", t0=t0, din=0.3))
    elif kind == "number":
        out.append(E.Stroke(E._wobble(E.ellipse_pts(x, y, s * 0.62, s * 0.58, 40), int(y), 2.0), width=4.5,
                            closed=True, fill="yellow", t0=t0, din=0.35))
        tb = E.Text(x - s, y, str(n), c.lang, size=s * 0.9, max_w=2 * s, kind="head", align="center",
                    reveal="fade", t0=t0 + 0.15, din=0.2, anchor="middle", rgb="on_accent")
        out.append(tb)
    elif kind == "arrow":
        out.append(E.Stroke(E.line_pts((x - s * .5, y), (x + s * .4, y), int(y), amp=1), width=6, arrow=True, t0=t0, din=0.25))
    else:  # dot
        out.append(E.Stroke(E._wobble(E.ellipse_pts(x, y, s * .2, s * .2, 16), int(y), 1), width=5, closed=True,
                            fill="ink", t0=t0, din=0.2))
    return out


def _items(c, items, x, y, w, h, marker="dot", size=None, t_from=0.12, t_to=0.85, hl=()):
    """Vertically stacked items with markers, revealed across the narration."""
    n = max(1, len(items))
    row = h / n
    size = size or min(66, row * 0.42)
    els = []
    for i, it in enumerate(items):
        t0 = c.cue(t_from + (t_to - t_from) * i / n)
        cy = y + row * i + row / 2
        m = marker[i] if isinstance(marker, list) else marker
        els += _bullet(c, x + size * 0.5, cy, size * 0.85, m, t0, n=i + 1)
        tx = x + size * 1.35
        els.append(E.Text(tx, cy, it, c.lang, size=size, max_w=w - (tx - x), t0=t0 + 0.2, anchor="middle",
                          max_h=row * 0.95, highlights=hl))
    return els


def _step_time(c, steps, i):
    """(t0, t1) for step i: its own narration beat if there is one, else spread evenly."""
    if c.step_beats and c.step_beats[i] is not None:
        return c.step_beats[i]
    n = len(steps)
    return c.cue(i / n), c.cue((i + 1) / n)


# ================================================================ templates
def t_title(s, c):
    W, H = c.W, c.H
    els = []
    cast = s.get("characters") or []
    if not c.portrait:
        y = 300 if cast else 360
        els += _heading(c, s.get("title", ""), y=y, size=150, max_w=1500, highlights=s.get("highlight", ()))
        if s.get("subtitle"):
            els.append(E.Text(410, y + 320, s["subtitle"], c.lang, size=60, max_w=1100, align="center",
                              reveal="fade", t0=1.2, din=0.6, rgb="grey"))
        if s.get("icon"):
            els.append(_icon(c, s["icon"], 960, y - 120, 170, 0.9))
        for i, cid in enumerate(cast[:2]):
            els.append(_peep(c, cid, 230 if i == 0 else 1690, 1150, 560, s.get("pose", "stand"), s.get("mood", "happy"),
                             flip=i == 1, talk=False, t0=0.6 + 0.4 * i))
    else:
        els += _heading(c, s.get("title", ""), y=430, size=130, max_w=960, highlights=s.get("highlight", ()))
        if s.get("subtitle"):
            els.append(E.Text(80, 800, s["subtitle"], c.lang, size=64, max_w=920, align="center", reveal="fade",
                              t0=1.2, din=0.6, rgb="grey"))
        if s.get("icon"):
            els.append(_icon(c, s["icon"], 540, 270, 200, 0.9))
        for i, cid in enumerate(cast[:2]):
            els.append(_peep(c, cid, 290 if i == 0 else 790 if len(cast) > 1 else 540, 1920, 700,
                             s.get("pose", "stand"), s.get("mood", "happy"), flip=i == 1, talk=False, t0=0.6 + 0.4 * i))
    return els


def t_dialogue(s, c):
    """speaker says `bubble` to listener. Optional: reaction icon over listener, icon between them."""
    W, H = c.W, c.H
    sp = s.get("speaker") or c.cid(0)
    ls = s.get("listener")
    pair = [x for x in (sp, ls) if x]
    order = lambda x: c.cast_order.index(x) if x in c.cast_order else 99
    left = s.get("left") or min(pair, key=order)
    right = next((x for x in pair if x != left), None)
    moods = s.get("mood", {}) if isinstance(s.get("mood"), dict) else {sp: s.get("mood", "happy")}
    poses = s.get("pose", {}) if isinstance(s.get("pose"), dict) else {sp: s.get("pose", "explain")}
    els = []
    lst = right if sp == left else left
    if not c.portrait:
        pos = {left: (430, 1150, 800, False)}
        if right: pos[right] = (1500, 1150, 800, True)
        bx, by, bw, bh = (130, 40, 1220, 430) if sp == left else (570, 40, 1220, 430)
        tip = (pos[sp][0] + (40 if sp == left else -40), 565)
        tail_x = tip[0] - 40 if sp == left else tip[0] - 50
        keep = "bl" if sp == left else "br"
        if lst:
            lx = pos[lst][0]
            rw, rh = 250, 210
            rx = lx + 70 if lst == left else lx - 70 - rw
            ry = 330
            rtip = (lx + (45 if lst == left else -45), 575)
        mid = (960, 720)
        size = 66
    else:
        pos = {left: (290 if right else 540, 1920, 680, False)}
        if right: pos[right] = (790, 1920, 680, True)
        tip = (pos[sp][0] + (30 if sp == left else -30), 1370 - c.lift)
        react = bool(s.get("reaction") and lst)
        bw = 730 if react else 980
        bx = 50 if (sp == left or not react) else 1030 - bw
        by, bh = 330, 840 - c.lift
        tail_x = min(max(tip[0] - 40, bx + 120), bx + bw - 200)
        keep = "bl" if sp == left else "br"
        if lst:
            lx = pos[lst][0]
            rw, rh = 250, 210
            rx = 1030 - rw if lst == right else 50
            ry = 1170 - c.lift - rh
            rtip = (lx + (-30 if lst == right else 30), 1380 - c.lift)
        mid = (540, 1250 - c.lift)
        size = 76
    for cid in (left, right):
        if not cid:
            continue
        x, y, h, flip = pos[cid]
        els.append(_peep(c, cid, x, y, h, poses.get(cid, "explain" if cid == sp else "stand"),
                         moods.get(cid, "happy" if cid == sp else "calm"), flip=flip, talk=cid == sp,
                         t0=0.1 if cid == left else 0.45))
    if c.portrait and s.get("heading"):
        els += _heading(c, s["heading"], y=150)
    text = s.get("bubble") or s.get("narration", "")
    main = E.Bubble(bx, by, bw, bh, text, c.lang, tail=(tail_x, tip, "bottom"), kind=s.get("bubble_kind", "speech"),
                    size=size, highlights=s.get("highlight", ()), t0=c.cue(0.0) - 0.3, din=0.8, autofit=True, keep=keep,
                    words_per_s=max(2.5, len(text.split()) / max(1.0, c.narr * 0.7)))
    els.append(main)
    if s.get("reaction") and lst:
        if rx < main.x + main.w and rx + rw > main.x and ry < main.y + main.h:   # avoid the main bubble
            ry = main.y + main.h + 25
            rh = max(150, min(rh, rtip[1] - 70 - ry))
            rw = rh * 1.2
        b = E.Bubble(rx, ry, rw, rh, "", c.lang, tail=(rx + rw * 0.35, rtip, "bottom"), size=50, t0=c.cue(0.55), din=0.5)
        els.append(b)
        rc = s.get("reaction_color", "red" if "down" in s["reaction"] or s["reaction"] in ("x", "ban") else "ink")
        els.append(_icon(c, s["reaction"], rx + rw / 2, ry + rh / 2, rh * 0.6, c.cue(0.55) + 0.45, col=rc))
    if s.get("icon"):
        els.append(_icon(c, s["icon"], mid[0], mid[1], 190, c.cue(0.25), col=s.get("icon_color", "ink")))
    return els


def t_idea(s, c):
    """Presenter + heading + big icon or up to 4 points."""
    W, H = c.W, c.H
    cid = s.get("character", c.cid(0))
    pts = s.get("points") or []
    els = []
    if not c.portrait:
        els.append(_peep(c, cid, 400, 1150, 860, s.get("pose", "explain"), s.get("mood", "happy"), talk=s.get("talk", True)))
        els += _heading(c, s.get("heading"), y=90, x=820, max_w=1000, align="left", highlights=s.get("highlight", ()))
        if pts:
            if s.get("icon"):
                els.append(_icon(c, s["icon"], 1740, 160, 150, 0.6))
            els += _items(c, pts, 830, 300, 1000, 620, marker=s.get("marker", "arrow"), hl=s.get("highlight", ()))
        elif s.get("icon"):
            els.append(_icon(c, s["icon"], 1310, 520, 320, c.cue(0.15)))
        if s.get("text") and not pts:
            els.append(E.Text(830, 760, s["text"], c.lang, size=64, max_w=980, t0=c.cue(0.3), highlights=s.get("highlight", ())))
    else:
        els += _heading(c, s.get("heading"), y=140, highlights=s.get("highlight", ()))
        if pts:
            els += _items(c, pts, 90, 430, 900, 700 - c.lift, marker=s.get("marker", "arrow"), hl=s.get("highlight", ()))
        elif s.get("icon"):
            els.append(_icon(c, s["icon"], 540, 720, 360, c.cue(0.15)))
        if s.get("text") and not pts:
            els.append(E.Text(90, 930, s["text"], c.lang, size=62, max_w=900, align="center", t0=c.cue(0.3), highlights=s.get("highlight", ())))
        els.append(_peep(c, cid, 540, 1920, 720, s.get("pose", "explain"), s.get("mood", "happy"), talk=s.get("talk", True)))
    return [e for e in els if e]


def t_list(s, c):
    """Heading + items with markers (number | check | dot | arrow | cross). Optional presenter."""
    W, H = c.W, c.H
    items = s.get("items", [])
    marker = s.get("marker", "number")
    cid = s.get("character")
    els = _heading(c, s.get("heading"), highlights=s.get("highlight", ()))
    if not c.portrait:
        if cid:
            els += _items(c, items, 140, 250, 1140, 680, marker=marker, hl=s.get("highlight", ()))
            els.append(_peep(c, cid, 1560, 1150, 840, s.get("pose", "explain"), s.get("mood", "happy"), flip=True,
                             talk=s.get("talk", True)))
        else:
            els += _items(c, items, 280, 250, 1400, 680, marker=marker, hl=s.get("highlight", ()))
    else:
        bottom = 1170 - c.lift if cid else 1600
        els += _items(c, items, 80, 400, 920, bottom - 400, marker=marker, hl=s.get("highlight", ()))
        if cid:
            els.append(_peep(c, cid, 540, 1920, 700, s.get("pose", "explain"), s.get("mood", "happy"), talk=s.get("talk", True)))
    return els


def t_recap(s, c):
    s = dict(s)
    s.setdefault("heading", T.get(c.lang, T["en"])["recap"])
    s.setdefault("marker", "check")
    return t_list(s, c)


def t_compare(s, c):
    """Two columns: left/right = {title, icon, items}. mode: 'bad_good' marks ✗ / ✓."""
    W, H = c.W, c.H
    L, R = s.get("left", {}), s.get("right", {})
    bad_good = s.get("mode", "bad_good") == "bad_good"
    els = _heading(c, s.get("heading"), highlights=s.get("highlight", ()))
    top = 250 if s.get("heading") else 90
    nL, nR = len(L.get("items", [])), len(R.get("items", []))
    tot = max(1, nL + nR)
    if not c.portrait:
        cols = [(L, 120, "cross" if bad_good else "dot", "red" if bad_good else "ink"),
                (R, 1000, "tick" if bad_good else "dot", "green" if bad_good else "ink")]
        els.append(E.Stroke(E.line_pts((960, top + 30), (960, 930), seed=3, amp=3), width=5, t0=0.3, din=0.7))
        for k, (col, x, m, tc) in enumerate(cols):
            t0 = c.cue(0.0 if k == 0 else nL / tot)
            if col.get("icon"):
                els.append(_icon(c, col["icon"], x + 70, top + 60, 120, t0, col=tc))
            els.append(E.Text(x + (150 if col.get("icon") else 0), top + 60, col.get("title", ""), c.lang, size=80,
                              max_w=650, kind="head", t0=t0, anchor="middle", rgb=tc))
            its = col.get("items", [])
            span = (len(its) / tot)
            sub = TCtx(W, H, c.rs, c.lang, c.cue(0.0 if k == 0 else nL / tot), c.narr * span, None, c.cast_order)
            els += _items(sub, its, x, top + 150, 780, 920 - (top + 150), marker=m, t_from=0.1, t_to=0.9)
    else:
        mid = 960
        els.append(E.Stroke(E.line_pts((90, mid), (990, mid), seed=3, amp=3), width=5, t0=0.3, din=0.7))
        for k, (col, y0, y1, m, tc) in enumerate([(L, top + 20, mid - 30, "cross" if bad_good else "dot", "red" if bad_good else "ink"),
                                                  (R, mid + 40, 1600, "tick" if bad_good else "dot", "green" if bad_good else "ink")]):
            t0 = c.cue(0.0 if k == 0 else nL / tot)
            if col.get("icon"):
                els.append(_icon(c, col["icon"], 150, y0 + 55, 110, t0, col=tc))
            els.append(E.Text(240 if col.get("icon") else 90, y0 + 55, col.get("title", ""), c.lang, size=76, max_w=800,
                              kind="head", t0=t0, anchor="middle", rgb=tc))
            its = col.get("items", [])
            sub = TCtx(W, H, c.rs, c.lang, t0, c.narr * len(its) / tot, None, c.cast_order)
            els += _items(sub, its, 90, y0 + 130, 900, y1 - (y0 + 130), marker=m, t_from=0.1, t_to=0.9)
    return [e for e in els if e]


def t_flow(s, c):
    """Process: steps [{label, icon}] in boxes joined by arrows."""
    W, H = c.W, c.H
    steps = s.get("steps", [])
    n = max(1, len(steps))
    els = _heading(c, s.get("heading"), highlights=s.get("highlight", ()))
    for i, st in enumerate(steps):
        st = st if isinstance(st, dict) else {"label": st}
        t0 = c.cue(0.05 + 0.85 * i / n)
        if not c.portrait:
            gap = 90
            bw = min(380, (1760 - gap * (n - 1)) / n)
            bh = 400
            x = (W - (bw * n + gap * (n - 1))) / 2 + i * (bw + gap)
            y = 330
            nxt = ((x + bw + 12, y + bh / 2), (x + bw + gap - 12, y + bh / 2))
            icy, ty, tw = y + 120, y + 215, bw - 40
        else:
            gap = 80
            bh = min(260, (1220 - gap * (n - 1)) / n)
            bw = 820
            x = 130
            y = 380 + i * (bh + gap)
            nxt = ((540, y + bh + 10), (540, y + bh + gap - 10))
            icy, ty, tw = y + bh / 2, None, bw - 260
        box = E._wobble(E.rounded_rect_pts(x, y, bw, bh, 30), i * 7 + 1, 2.2)
        els.append(E.Stroke(box, width=5, closed=True, fill="white", t0=t0, din=0.5))
        if not c.portrait:
            if st.get("icon"):
                els.append(_icon(c, st["icon"], x + bw / 2, icy, 130, t0 + 0.35))
            els.append(E.Text(x + 20, ty, st.get("label", ""), c.lang, size=56, max_w=tw, align="center",
                              t0=t0 + 0.45, max_h=bh - 230))
        else:
            if st.get("icon"):
                els.append(_icon(c, st["icon"], x + 110, icy, min(130, bh * 0.6), t0 + 0.35))
            els.append(E.Text(x + 220, icy, st.get("label", ""), c.lang, size=56, max_w=tw, t0=t0 + 0.45,
                              anchor="middle", max_h=bh - 30))
        if i < n - 1:
            els.append(E.Stroke(E.line_pts(*nxt, seed=i + 11, amp=1.5), width=6, arrow=True, t0=t0 + 0.6, din=0.3))
    return [e for e in els if e]


def t_timeline(s, c):
    """events: [{date, label}] along a hand-drawn line."""
    W, H = c.W, c.H
    ev = s.get("events", [])
    n = max(1, len(ev))
    els = _heading(c, s.get("heading"), highlights=s.get("highlight", ()))
    if not c.portrait:
        y = 600
        els.append(E.Stroke(E.line_pts((120, y), (1800, y), seed=5, amp=3), width=6, arrow=True, t0=0.3, din=0.9))
        span = 1560 / n
        for i, e in enumerate(ev):
            t0 = c.cue(0.05 + 0.85 * i / n)
            x = 160 + span * (i + 0.5)
            els.append(E.Stroke(E._wobble(E.ellipse_pts(x, y, 20, 20, 20), i, 1), width=5, closed=True, fill="yellow", t0=t0, din=0.3))
            els.append(E.Text(x - span / 2, y - 50, e.get("date", ""), c.lang, size=70, max_w=span, kind="head",
                              align="center", t0=t0 + 0.2, anchor="bottom"))
            els.append(E.Text(x - span / 2 + 10, y + 60, e.get("label", ""), c.lang, size=54, max_w=span - 20,
                              align="center", t0=t0 + 0.4, max_h=360))
            if e.get("icon"):
                els.append(_icon(c, e["icon"], x, y - 230, 110, t0 + 0.2))
    else:
        x = 170
        els.append(E.Stroke(E.line_pts((x, 360), (x, 1600), seed=5, amp=3), width=6, arrow=True, t0=0.3, din=0.9))
        span = 1180 / n
        for i, e in enumerate(ev):
            t0 = c.cue(0.05 + 0.85 * i / n)
            y = 400 + span * (i + 0.5)
            els.append(E.Stroke(E._wobble(E.ellipse_pts(x, y, 20, 20, 20), i, 1), width=5, closed=True, fill="yellow", t0=t0, din=0.3))
            els.append(E.Text(x + 60, y - 10, e.get("date", ""), c.lang, size=66, max_w=800, kind="head", t0=t0 + 0.2, anchor="bottom"))
            els.append(E.Text(x + 60, y, e.get("label", ""), c.lang, size=52, max_w=820, t0=t0 + 0.4, max_h=span - 90))
    return [e for e in els if e]


def t_stat(s, c):
    """Big number counting up + label. Optional icon and presenter."""
    W, H = c.W, c.H
    els = _heading(c, s.get("heading"), highlights=s.get("highlight", ()))
    cid = s.get("character")
    if not c.portrait:
        cx = 1180 if cid else 960
        els.append(E.Counter(cx, 480, s.get("value", ""), c.lang, size=300, col=s.get("color", "ink"), t0=c.cue(0.1),
                             max_w=1100 if cid else 1500))
        if s.get("icon"):
            els.append(_icon(c, s["icon"], cx, 250, 160, c.cue(0.1)))
        els.append(E.Text(cx - 600, 680, s.get("label", ""), c.lang, size=72, max_w=1200, align="center",
                          t0=c.cue(0.35), highlights=s.get("highlight", ())))
        if cid:
            els.append(_peep(c, cid, 330, 1150, 820, s.get("pose", "point"), s.get("mood", "excited"), talk=s.get("talk", True)))
    else:
        els.append(E.Counter(540, 620, s.get("value", ""), c.lang, size=260, col=s.get("color", "ink"), t0=c.cue(0.1), max_w=960))
        if s.get("icon"):
            els.append(_icon(c, s["icon"], 540, 390, 170, c.cue(0.1)))
        els.append(E.Text(80, 800, s.get("label", ""), c.lang, size=66, max_w=920, align="center", t0=c.cue(0.35),
                          highlights=s.get("highlight", ())))
        if cid:
            els.append(_peep(c, cid, 540, 1920, 700, s.get("pose", "point"), s.get("mood", "excited"), talk=s.get("talk", True)))
    return [e for e in els if e]


def t_bars(s, c):
    """Simple bar chart: bars [{label, value}] (+ optional unit)."""
    W, H = c.W, c.H
    bars = s.get("bars", [])
    n = max(1, len(bars))
    vmax = max([float(b.get("value", 0)) for b in bars] + [1e-9])
    unit = s.get("unit", "")
    els = _heading(c, s.get("heading"), highlights=s.get("highlight", ()))
    x0, x1, base, top = (180, 1740, 820, 300) if not c.portrait else (90, 990, 1420, 520)
    els.append(E.Stroke(E.line_pts((x0 - 20, base), (x1 + 20, base), seed=2, amp=2), width=6, t0=0.3, din=0.6))
    slot = (x1 - x0) / n
    cols = ["blue", "yellow", "green", "red", "grey", "blue"]
    for i, b in enumerate(bars):
        t0 = c.cue(0.08 + 0.8 * i / n)
        v = float(b.get("value", 0))
        bh = (base - top) * v / vmax
        bw = slot * 0.56
        x = x0 + slot * i + (slot - bw) / 2
        els.append(E.Bar(x, base - bh, bw, bh, col=b.get("color", cols[i % len(cols)]), t0=t0, din=0.8))
        vtxt = f"{b.get('value')}{unit}"
        els.append(E.Counter(x + bw / 2, base - bh - 50, vtxt, c.lang, size=60, t0=t0, din=0.8))
        els.append(E.Text(x0 + slot * i, base + 20, b.get("label", ""), c.lang, size=48 if not c.portrait else 42,
                          max_w=slot, align="center", t0=t0 + 0.3, max_h=150))
    return [e for e in els if e]


def t_quote(s, c):
    W, H = c.W, c.H
    els = []
    cid = s.get("character")
    if not c.portrait:
        x, w = (160, 1150) if cid else (260, 1400)
        els.append(E.Text(x - 90, 120, "“", c.lang, size=320, max_w=300, kind="head", rgb="yellow", reveal="fade", t0=0.2, din=0.4))
        q = E.Text(x, 300, s.get("quote", ""), c.lang, size=84, max_w=w, align="left" if cid else "center",
                   t0=c.cue(0.0), highlights=s.get("highlight", ()), max_h=560,
                   words_per_s=max(3.0, len(s.get("quote", "").split()) / max(1, c.narr * 0.75)))
        els.append(q)
        if s.get("by"):
            els.append(E.Text(x, 300 + q.tb.h + 40, "— " + s["by"], c.lang, size=60, max_w=w,
                              align="right", rgb="grey", reveal="fade", t0=q.t0 + q.din + 0.2, din=0.5))
        if cid:
            els.append(_peep(c, cid, 1560, 1150, 840, s.get("pose", "explain"), s.get("mood", "calm"), flip=True, talk=s.get("talk", True)))
    else:
        els.append(E.Text(60, 160, "“", c.lang, size=300, max_w=300, kind="head", rgb="yellow", reveal="fade", t0=0.2, din=0.4))
        q = E.Text(90, 380, s.get("quote", ""), c.lang, size=78, max_w=900, align="center", t0=c.cue(0.0),
                   highlights=s.get("highlight", ()), max_h=640 if cid else 1050,
                   words_per_s=max(3.0, len(s.get("quote", "").split()) / max(1, c.narr * 0.75)))
        els.append(q)
        if s.get("by"):
            els.append(E.Text(90, 380 + q.tb.h + 40, "— " + s["by"], c.lang, size=56, max_w=900, align="right",
                              rgb="grey", reveal="fade", t0=q.t0 + q.din + 0.2, din=0.5))
        if cid:
            els.append(_peep(c, cid, 540, 1920, 700, s.get("pose", "explain"), s.get("mood", "calm"), talk=s.get("talk", True)))
    return els


def t_map(s, c):
    """Concept map: center idea + up to 6 branches."""
    W, H = c.W, c.H
    br = s.get("branches", [])[:6]
    n = max(1, len(br))
    els = []
    if not c.portrait:
        cx, cy, rx, ry, cw, ch = 960, 560, 640, 330, 440, 220
    else:
        cx, cy, rx, ry, cw, ch = 540, 930, 320, 560, 420, 240
    els.append(E.Bubble(cx - cw / 2, cy - ch / 2, cw, ch, s.get("center", ""), c.lang, kind="thought", size=66,
                        align="center", fill="yellow", t0=0.2, din=0.7, text_rgb="on_accent"))
    for i, b in enumerate(br):
        b = b if isinstance(b, dict) else {"label": b}
        a = -math.pi / 2 + 2 * math.pi * i / n + (0.0 if n % 2 else math.pi / n)
        nx, ny = cx + rx * math.cos(a), cy + ry * math.sin(a)
        t0 = c.cue(0.08 + 0.85 * i / n)
        p0 = (cx + (cw * 0.62) * math.cos(a), cy + (ch * 0.62) * math.sin(a))
        p1 = (nx - 150 * math.cos(a) * 0.9, ny - 90 * math.sin(a) * 1.1)
        els.append(E.Stroke(E.line_pts(p0, p1, seed=i + 3, bow=20, amp=1.5), width=5, arrow=True, t0=t0, din=0.35))
        bw, bh = (340, 170) if not c.portrait else (360, 190)
        els.append(E.Bubble(nx - bw / 2, ny - bh / 2, bw, bh, b.get("label", ""), c.lang, kind="box", size=50,
                            align="center", t0=t0 + 0.3, din=0.45))
        if b.get("icon"):
            els.append(_icon(c, b["icon"], nx + bw / 2 - 10, ny - bh / 2 + 10, 80, t0 + 0.6))
    return [e for e in els if e]


def t_image(s, c):
    """Show a user-supplied image (screenshot, chart, photo they own) in a sketchy frame + caption."""
    W, H = c.W, c.H
    els = _heading(c, s.get("heading"), highlights=s.get("highlight", ()))
    path = s.get("image")
    if path:
        im = np.array(Image.open(path).convert("RGBA"))
        if not c.portrait:
            bx, by, bw, bh = 260, 250, 1400, 700
        else:
            bx, by, bw, bh = 80, 380, 920, 1000
        k = min(bw / im.shape[1], bh / im.shape[0])
        w, h = im.shape[1] * k, im.shape[0] * k
        x, y = bx + (bw - w) / 2, by + (bh - h) / 2
        els.append(ImageEl(x, y, w, h, im, c.rs, t0=c.cue(0.0)))
        els.append(E.Stroke(E._wobble([(x - 12, y - 12), (x + w + 12, y - 12), (x + w + 12, y + h + 12), (x - 12, y + h + 12)], 9, 2.5),
                            width=6, closed=True, t0=c.cue(0.0), din=0.7))
    if s.get("text"):
        y = 950 if not c.portrait else 1430
        els.append(E.Text(160, y, s["text"], c.lang, size=60, max_w=W - 320, align="center", t0=c.cue(0.3),
                          highlights=s.get("highlight", ())))
    return els


class ImageEl(E.El):
    """A displayed image at (x,y,w,h) design units. Keeps enough native resolution to stay sharp
    when the camera zooms in up to max_zoom. crop: pixel box [x,y,w,h] on the source array."""
    z = 2

    def __init__(self, x, y, w, h, arr, rs, crop=None, max_zoom=1.0, **kw):
        super().__init__(**kw)
        import cv2
        self.x, self.y, self.w, self.h = x, y, w, h
        if crop:
            cx, cy, cw, ch = [int(round(v)) for v in crop]
            arr = arr[cy:cy + ch, cx:cx + cw]
        nat_h, nat_w = arr.shape[:2]
        tw = max(1, min(nat_w, int(round(w * rs * max_zoom))))
        th = max(1, min(nat_h, int(round(h * rs * max_zoom))))
        if (tw, th) != (nat_w, nat_h):
            arr = cv2.resize(arr, (tw, th), interpolation=cv2.INTER_AREA)
        self.surf = E.rgba_to_surface(arr)
        self.sx, self.sy = w / arr.shape[1], h / arr.shape[0]
        self.din = 0.6

    def draw(self, ctx, t, sc):
        u = self.u(t)
        if u <= 0:
            return
        ctx.save(); ctx.translate(self.x, self.y); ctx.scale(self.sx, self.sy)
        pat = E.cairo.SurfacePattern(self.surf)
        pat.set_filter(E.cairo.FILTER_GOOD)
        pat.set_extend(E.cairo.EXTEND_PAD)   # avoid a dark seam at the edge when zoomed in close
        ctx.set_source(pat)
        ctx.rectangle(0, 0, self.surf.get_width(), self.surf.get_height())
        ctx.clip()   # PAD extends edge pixels everywhere; keep them inside the image
        ctx.paint_with_alpha(E.smooth(u))
        ctx.restore()


# ================================================================ walkthrough (zoomed UI tutorial)
def _dim_alpha(a0, t, dim_at):
    if dim_at is None or t < dim_at:
        return a0
    return a0 * (1 - 0.65 * E.smooth((t - dim_at) / 0.3))


class Mark(E.Stroke):
    """A Stroke (circle/box/underline/arrow) that dims to ~35% once dim_at (the next step) passes."""

    def __init__(self, *a, dim_at=None, **kw):
        super().__init__(*a, **kw)
        self.dim_at, self._a0 = dim_at, self.alpha

    def draw(self, ctx, t, sc):
        self.alpha = _dim_alpha(self._a0, t, self.dim_at)
        super().draw(ctx, t, sc)


class Spotlight(E.El):
    """Dims everything except a rounded hole around a target box."""
    z = 4

    def __init__(self, W, H, box, dim_at=None, **kw):
        super().__init__(**kw)
        self.W, self.H, self.box, self.dim_at = W, H, box, dim_at

    def draw(self, ctx, t, sc):
        u = self.u(t)
        if u <= 0:
            return
        a = _dim_alpha(0.5 * E.smooth(u), t, self.dim_at)
        x, y, w, h = self.box
        pad = 16
        hole = E.rounded_rect_pts(x - pad, y - pad, w + 2 * pad, h + 2 * pad, 20)
        ctx.save()
        ctx.set_fill_rule(E.cairo.FILL_RULE_EVEN_ODD)
        ctx.new_path()
        ctx.rectangle(0, 0, self.W, self.H)
        ctx.move_to(*hole[0])
        for p in hole[1:]:
            ctx.line_to(*p)
        ctx.close_path()
        ctx.set_source_rgba(0, 0, 0, a)
        ctx.fill()
        ctx.restore()


class Badge(E.El):
    """Step-number circle in world space; sized in design units / zoom so it reads the same on screen."""
    z = 6
    sfx = "pop"

    def __init__(self, cx, cy, n, lang, zoom=1.0, col="yellow", dim_at=None, **kw):
        super().__init__(**kw)
        self.cx, self.cy, self.n, self.lang = cx, cy, n, lang
        self.r = 32 / max(0.4, zoom)
        self.rgb = A.color(col)
        self.dim_at = dim_at
        self.seed = int(cx + cy * 3) % 997

    def draw(self, ctx, t, sc):
        u = self.u(t)
        if u <= 0:
            return
        a = _dim_alpha(1.0, t, self.dim_at)
        s = E.back(u)
        pts = E._wobble(E.ellipse_pts(self.cx, self.cy, self.r * s, self.r * s, 28), self.seed, 1.4)
        E.fill_pts(ctx, pts, self.rgb, 0.95 * a)
        E.stroke_pts(ctx, pts, 1, max(1.5, 3.0 * s), A.PAL["ink"], a)
        if u >= 0.6:
            tb = E.TextBlock(str(self.n), self.lang, self.r * 1.3, self.r * 4, kind="head", align="center",
                             rgb=A.color("on_accent"))
            tb.draw(ctx, self.cx - self.r * 2, self.cy - tb.h / 2, 1.0, 0, alpha=a)


def _clamp_to_rect(cx, cy, z, W, H, rect):
    """Keep a camera key's centre such that the visible window (at the engine's screen anchor)
    stays inside `rect`, not just the full canvas -- so zooming into a target never reveals
    blank page past the image's own edges."""
    ax, ay = W / 2, H * 0.46
    rx, ry, rw, rh = rect
    lo, hi = rx + ax / z, rx + rw - (W - ax) / z
    cx = rx + rw / 2 if lo > hi else E.clamp(cx, lo, hi)
    lo, hi = ry + ay / z, ry + rh - (H - ay) / z
    cy = ry + rh / 2 if lo > hi else E.clamp(cy, lo, hi)
    return cx, cy


def _arrow_side(box, W, H):
    x, y, w, h = box
    margins = {"left": x, "right": W - (x + w), "top": y, "bottom": H - (y + h)}
    return max(margins, key=margins.get)


def _arrow_pts(box, side, seed):
    x, y, w, h = box
    cx, cy = x + w / 2, y + h / 2
    gap, reach = 14, max(60, min(w, h) * 0.9)
    p = {"left": ((x - gap - reach, cy), (x - gap, cy)),
         "right": ((x + w + gap + reach, cy), (x + w + gap, cy)),
         "top": ((cx, y - gap - reach), (cx, y - gap)),
         "bottom": ((cx, y + h + gap + reach), (cx, y + h + gap))}[side]
    return E.line_pts(p[0], p[1], seed, bow=18, amp=1.5)


def _mark_el(kind, box, col, t0, dim_at, W, H, seed):
    x, y, w, h = box
    if kind == "none":
        return None
    if kind == "circle":
        cx, cy = x + w / 2, y + h / 2
        pts = E._wobble(E.ellipse_pts(cx, cy, w * 0.62 + 16, h * 0.62 + 16, 40), seed, 2.2)
        return Mark(pts, width=7, col=col, closed=True, t0=t0, din=0.5, dim_at=dim_at)
    if kind == "box":
        pad = 16
        pts = E._wobble(E.rounded_rect_pts(x - pad, y - pad, w + 2 * pad, h + 2 * pad, 18), seed, 2.0)
        return Mark(pts, width=7, col=col, closed=True, t0=t0, din=0.5, dim_at=dim_at)
    if kind == "underline":
        pts = E.line_pts((x, y + h + 10), (x + w, y + h + 10), seed, bow=-6, amp=2.0)
        return Mark(pts, width=7, col=col, closed=False, t0=t0, din=0.4, dim_at=dim_at)
    if kind == "arrow":
        pts = _arrow_pts(box, _arrow_side(box, W, H), seed)
        return Mark(pts, width=7, col=col, arrow=True, closed=False, t0=t0, din=0.5, dim_at=dim_at)
    if kind == "spotlight":
        return Spotlight(W, H, box, t0=t0, din=0.5, dim_at=dim_at)
    raise SystemExit(f"walkthrough: unknown mark '{kind}'. Options: circle, box, underline, arrow, spotlight, none")


def t_walkthrough(s, c):
    """Zoom into a UI region (page screenshot or image), mark it, step by step."""
    W, H = c.W, c.H
    steps = s.get("steps", [])
    heading = s.get("heading")
    cid = s.get("character") if not c.portrait else None
    els = []
    if heading:
        hd = _heading(c, heading, y=40 if not c.portrait else 60, size=64,
                      max_w=W * (0.78 if not c.portrait else 0.84), highlights=s.get("highlight", ()))
        for e in hd:
            e.screen = True
        els += [PaperBand(W, hd[0].y + hd[0].tb.h + 34, c.rs)] + hd
    if not c.portrait:
        x1 = 1500 if cid else 1840
        rect = (80, 190 if heading else 60, x1 - 80, 925 - (190 if heading else 60))
    else:
        rect = (40, 300 if heading else 160, 1000, 1600 - (300 if heading else 160))
    page = s.get("page")
    img_path = s.get("image")
    crop = s.get("crop") or [0.0, 0.0, 1.0, 1.0]
    if page is not None:
        if not c.source:
            raise SystemExit("walkthrough: scene has 'page' but no top-level 'source' manifest is set")
        img_path = SRC.page_image(c.source, page)
    if not img_path:
        raise SystemExit("walkthrough: scene needs a 'page' or an 'image'")
    im = np.array(Image.open(img_path).convert("RGBA"))
    nat_h, nat_w = im.shape[:2]
    crop_px = [int(round(crop[0] * nat_w)), int(round(crop[1] * nat_h)),
              max(1, int(round(crop[2] * nat_w))), max(1, int(round(crop[3] * nat_h)))]
    bx, by, bw, bh = rect
    k = min(bw / crop_px[2], bh / crop_px[3])
    fw, fh = crop_px[2] * k, crop_px[3] * k
    fx, fy = bx + (bw - fw) / 2, by + (bh - fh) / 2
    els.append(ImageEl(fx, fy, fw, fh, im, c.rs, crop=crop_px, max_zoom=3.0, t0=0.15, din=0.5))
    els.append(E.Stroke(E._wobble([(fx - 12, fy - 12), (fx + fw + 12, fy - 12), (fx + fw + 12, fy + fh + 12),
                                   (fx - 12, fy + fh + 12)], 9, 2.5), width=6, closed=True, t0=0.15, din=0.7))

    def to_design(pbox):
        rx, ry = (pbox[0] - crop[0]) / crop[2], (pbox[1] - crop[1]) / crop[3]
        rw, rh = pbox[2] / crop[2], pbox[3] / crop[3]
        eps = 1e-3
        if rx < -eps or ry < -eps or rx + rw > 1 + eps or ry + rh > 1 + eps:
            raise SystemExit(f"walkthrough: target box {pbox} lies outside the crop {crop}")
        return [fx + rx * fw, fy + ry * fh, rw * fw, rh * fh]

    keys = [[0.0, 1.0, W / 2, H / 2]]
    step_info, boxes = [], []
    for i, st in enumerate(steps):
        target = st.get("target")
        if not target:
            raise SystemExit(f"walkthrough step {i + 1}: missing 'target'")
        if "box" in target:
            pbox = [float(v) for v in target["box"]]
        else:
            if page is None:
                raise SystemExit(f"walkthrough step {i + 1}: a text 'target' needs a 'page'")
            pbox = SRC.resolve(c.source, page, target, within=crop)
        dbox = to_design(pbox)
        boxes.append(pbox)
        t0, t1 = _step_time(c, steps, i)
        zspec = st.get("zoom", "auto")
        if zspec is False:
            z = 1.0
        elif zspec in (None, "auto"):
            z = E.clamp(min((W * 0.38) / max(1.0, dbox[2]), (H * 0.38) / max(1.0, dbox[3])), 1.0, 2.6)
        else:
            z = float(zspec)
        ccx, ccy = dbox[0] + dbox[2] / 2, dbox[1] + dbox[3] / 2
        ccx, ccy = _clamp_to_rect(ccx, ccy, z, W, H, (fx, fy, fw, fh))
        move = min(0.8, max(0.3, (t1 - t0) * 0.4))
        keys.append([t0, *keys[-1][1:]])   # hold on the previous view until this step starts
        keys.append([t0 + move, z, ccx, ccy])
        step_info.append((t0 + move, t1, dbox, z, st))
    if step_info:
        last_t0, last_z = step_info[-1][0], step_info[-1][3]
        scene_end = c.lead + c.narr
        if s.get("hold") or scene_end - last_t0 >= 3.5:
            pullback = max(last_t0 + 0.1, scene_end - 1.2)
            keys.append([pullback, last_z, keys[-1][2], keys[-1][3]])
            keys.append([min(scene_end, pullback + 0.8), 1.0, W / 2, H / 2])
    c.camera = {"keys": keys}
    c.targets = (img_path, crop, boxes)

    for i, (t0, t1, dbox, z, st) in enumerate(step_info):
        col = st.get("color", "red")
        dim_at = step_info[i + 1][0] if i + 1 < len(step_info) else None
        mel = _mark_el(st.get("mark", "circle"), dbox, col, t0 - 0.15, dim_at, W, H, i * 13 + 3)
        if mel:
            els.append(mel)
        els.append(Badge(dbox[0] - 18 / z, dbox[1] - 18 / z, i + 1, c.lang, zoom=z, dim_at=dim_at, t0=t0 + 0.2, din=0.3))
        if st.get("label"):
            lab_w, lab_h = (760, 150) if not c.portrait else (900, 160)
            lx, ly = (80, 150 if heading else 40) if not c.portrait else (40, 220 if heading else 60)
            lab = FadeBubble(lx, ly, lab_w, lab_h, f"{i + 1}. {st['label']}", c.lang, kind="box", size=50,
                             t0=t0, din=0.4, autofit=True, highlights=s.get("highlight", ()), out_at=t1, words_per_s=12)
            lab.screen = True
            els.append(lab)
    if cid:
        els.append(E.Peep(cid, 1770, 1060, 360, pose=_pick(s.get("pose"), cid) or "explain", mood=_pick(s.get("mood"), cid) or "happy",
                          talk=c.talk, env=c.env, rs=c.rs, t0=0.3, screen=True))
    return [e for e in els if e]


class PaperBand(E.El):
    """Strip of background paper behind a walkthrough heading, so a zoomed screenshot never shows through."""
    z = 1
    screen = True

    def __init__(self, W, h, rs, **kw):
        super().__init__(**kw)
        self.W, self.h, self.rs = W, h, rs

    def draw(self, ctx, t, sc):
        Wp, Hp = int(sc.W * self.rs), int(sc.H * self.rs)
        ctx.save()
        ctx.rectangle(0, 0, self.W, self.h)
        ctx.clip()
        ctx.scale(1 / self.rs, 1 / self.rs)
        ctx.set_source_surface(E.paper_surface(Wp, Hp, self.rs), 0, 0)
        ctx.paint()
        ctx.restore()


class FadeBubble(E.Bubble):
    """A Bubble that fades out around out_at (used for step labels that disappear)."""

    def __init__(self, *a, out_at=None, **kw):
        super().__init__(*a, **kw)
        self.out_at = out_at

    def draw(self, ctx, t, sc):
        fade = 1.0
        if self.out_at is not None:
            if t >= self.out_at:
                return
            fade = 1 - E.smooth((t - (self.out_at - 0.3)) / 0.3)
        if fade <= 0.001:
            return
        if fade >= 0.999:
            super().draw(ctx, t, sc)
            return
        ctx.push_group()
        super().draw(ctx, t, sc)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(fade)


# ================================================================ prompt ("try saying")
class TypedText(E.Text):
    """Text whose current caret x (end of revealed words) can be queried for a blinking cursor."""

    def caret_x(self, t):
        u = self.u(t)
        if u <= 0 or not self.tb.words:
            return self.x
        n = len(self.tb.words)
        shown = n if u >= 1 else max(1, int(n * E.clamp(u) + 0.999))
        _, wx, _, ww, _, _ = self.tb.words[shown - 1]
        return self.x + wx + ww


class Cursor(E.El):
    z = 6

    def __init__(self, text_el, y, h, until=None, **kw):
        super().__init__(**kw)
        self.text_el, self.y, self.h, self.until = text_el, y, h, until

    def draw(self, ctx, t, sc):
        u = self.u(t)
        if u <= 0 or (self.until is not None and t > self.until) or int(t * 2.4) % 2:
            return
        x = self.text_el.caret_x(t) + 6
        E.stroke_pts(ctx, [(x, self.y), (x, self.y + self.h)], 1, 5, A.PAL["ink"], 0.9, closed=False)


def t_prompt(s, c):
    """Chat composer: a prompt typed in, then an optional typed reply below it."""
    W, H = c.W, c.H
    heading = s.get("heading") or T.get(c.lang, T["en"])["try_saying"]
    prompt, reply = s.get("prompt", ""), s.get("reply")
    cid = s.get("character")
    els = _heading(c, heading, highlights=s.get("highlight", ()))
    if not c.portrait:
        bx, by, bw, bh = (380, 300, 1300, 170) if cid else (260, 300, 1400, 180)
    else:
        bx, by, bw, bh = (90, 420, 900, 190)
    box = E._wobble(E.rounded_rect_pts(bx, by, bw, bh, 28), 11, 2.0)
    els.append(E.Stroke(box, width=5.5, closed=True, fill="white", t0=c.cue(0.0), din=0.5))
    words = max(1, len(prompt.split()))
    wps = max(2.0, words / max(0.3, c.cue(0.45) - c.cue(0.05)))
    pel = TypedText(bx + 40, by + bh / 2, prompt, c.lang, size=56, max_w=bw - 220, anchor="middle",
                    t0=c.cue(0.05), words_per_s=wps, highlights=s.get("highlight", ()))
    els.append(pel)
    els.append(Cursor(pel, pel.y - 6, pel.tb.lh + 12, until=c.cue(0.48), t0=c.cue(0.05), din=0.01))
    els.append(_icon(c, "send", bx + bw - 80, by + bh / 2, 70, c.cue(0.4), col="blue"))
    if reply:
        ry, rh = by + bh + 60, (220 if not c.portrait else 260)
        els.append(E.Bubble(bx, ry, bw, rh, reply, c.lang, kind="box", size=50, t0=c.cue(0.55), din=0.5,
                            autofit=True, highlights=s.get("highlight", ())))
    if cid and not c.portrait:
        els.append(_peep(c, cid, 150, 1150, 820, s.get("pose", "explain"), s.get("mood", "happy"),
                         talk=s.get("talk", True)))
    return [e for e in els if e]


# ================================================================ chapter card
def t_chapter(s, c):
    """Chapter card: a big hand-drawn number badge, title and optional subtitle/icon."""
    W, H = c.W, c.H
    num, title, subtitle, icon = str(s.get("number", "")), s.get("title", ""), s.get("subtitle"), s.get("icon")
    els = []
    r = 165 if not c.portrait else 170
    if not c.portrait:   # centre the badge + title group
        tw = E.TextBlock(title, c.lang, 120, 1150, kind="head").w
        bx, by = max(80 + r, (W - (2 * r + 90 + tw)) / 2 + r), H * 0.46
    else:
        bx, by = W / 2, 560
    els.append(E.Stroke(E._wobble(E.ellipse_pts(bx, by, r, r, 44), 7, 2.4), width=7, closed=True,
                        fill="yellow", t0=0.1, din=0.6))
    els.append(E.Text(bx - r, by, num, c.lang, size=r * 1.2, max_w=r * 2, kind="head", align="center",
                      anchor="middle", reveal="fade", t0=0.3, din=0.4, rgb="on_accent"))
    if icon:
        iy = by - r - 90 if not c.portrait else by - r - 110
        els.append(_icon(c, icon, bx, iy, 110, 0.8))
    if not c.portrait:
        tx, ty = bx + r + 90, by - 110
        head = E.Text(tx, ty, title, c.lang, size=120, max_w=min(1150, W - tx - 80), kind="head",
                      highlights=s.get("highlight", ()), t0=0.5)
        els.append(head)
        lw = head.tb.lines[-1][1] if head.tb.lines else 200
        uly = ty + head.tb.h + 10
        els.append(E.Stroke(E.line_pts((tx, uly), (tx + lw, uly - 6), seed=9, bow=-6, amp=2.5), width=6,
                            col="yellow", t0=1.0, din=0.5))
        if subtitle:
            els.append(E.Text(tx, uly + 40, subtitle, c.lang, size=56, max_w=W - tx - 120, rgb="grey",
                              reveal="fade", t0=1.4, din=0.5))
    else:
        tx, ty = 80, by + r + 90
        head = E.Text(tx, ty, title, c.lang, size=94, max_w=W - 160, align="center", kind="head",
                      highlights=s.get("highlight", ()), t0=0.5)
        els.append(head)
        lw = head.tb.lines[-1][1] if head.tb.lines else 200
        uly, lx = ty + head.tb.h + 10, (W - (head.tb.lines[-1][1] if head.tb.lines else 200)) / 2
        els.append(E.Stroke(E.line_pts((lx, uly), (lx + lw, uly - 6), seed=9, bow=-6, amp=2.5), width=6,
                            col="yellow", t0=1.0, din=0.5))
        if subtitle:
            els.append(E.Text(80, uly + 40, subtitle, c.lang, size=52, max_w=W - 160, align="center",
                              rgb="grey", reveal="fade", t0=1.4, din=0.5))
    return [e for e in els if e]


TEMPLATES = {
    "title": t_title, "dialogue": t_dialogue, "idea": t_idea, "list": t_list, "recap": t_recap,
    "compare": t_compare, "flow": t_flow, "timeline": t_timeline, "stat": t_stat, "bars": t_bars,
    "quote": t_quote, "map": t_map, "image": t_image, "walkthrough": t_walkthrough, "prompt": t_prompt,
    "chapter": t_chapter,
}
