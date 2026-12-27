#!/usr/bin/env python3
"""storyboard.json -> narrated sketch-explainer MP4 (+ .srt, thumbnail, contact sheet).

Usage:
  python3 build.py storyboard.json --out OUT_DIR                 # final video (format from storyboard, default landscape)
  python3 build.py storyboard.json --out OUT_DIR --check         # contact sheet only (fast; look at it first)
  python3 build.py storyboard.json --out OUT_DIR --format portrait
  python3 build.py storyboard.json --out OUT_DIR --draft         # half resolution, quick full preview
Options: --workers N  --no-captions  --music none|auto|file.mp3  --scenes 2,3 (render subset)
"""
import os, sys, json, math, argparse, subprocess, re, time, shutil, tempfile
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import assets as A
import engine as E
import templates as TP
import tts
import audio

LEAD, TAIL, FADE = 0.45, 0.45, 0.3   # gap between narrations = TAIL + FADE + LEAD = 1.2 s
BEAT_GAP = 0.35   # silence between narration beats in a beat-based (walkthrough-style) scene
PROGRESS_EVERY = 30   # seconds between render progress lines. Agent runners kill a tool that stays
                      # silent too long (e.g. 15 min), and a long render would otherwise print nothing.


def progress(*a):
    print(*a, flush=True)


def _beat_scene(s):
    """A scene is beat-based if it has steps and at least one step carries its own narration."""
    steps = s.get("steps")
    return bool(steps) and any(isinstance(st, dict) and st.get("narration") for st in steps)


def chunk_caption(text, lang):
    """Split narration into caption-sized chunks."""
    text = tts.clean(text)
    lim = 34 if lang == "ko" else 72
    parts = re.split(r"(?<=[.!?。!?])\s+|(?<=[,;:，])\s+", text)
    out, cur = [], ""
    for p in parts:
        if not p:
            continue
        if cur and len(cur) + len(p) + 1 > lim:
            out.append(cur); cur = p
        else:
            cur = (cur + " " + p).strip()
        while len(cur) > lim * 1.4:   # very long clause: split on words
            words = cur.split()
            acc = ""
            while words and len(acc) + len(words[0]) + 1 <= lim:
                acc = (acc + " " + words.pop(0)).strip()
            out.append(acc or words.pop(0)); cur = " ".join(words)
    if cur:
        out.append(cur)
    return out


def speech_pauses(x, sr, min_gap=0.12, hop=0.01):
    """Midpoints (seconds from the clip start) of the silent gaps inside a narration clip."""
    if x is None or len(x) == 0:
        return []
    h = max(1, int(sr * hop))
    n = len(x) // h
    if n < 3:
        return []
    rms = np.sqrt(np.mean(np.asarray(x[:n * h], np.float32).reshape(n, h) ** 2, axis=1))
    quiet = rms < max(0.01, 0.06 * float(np.percentile(rms, 90)))
    out, i = [], 0
    while i < n:
        if quiet[i]:
            j = i
            while j < n and quiet[j]:
                j += 1
            if i > 0 and j < n and (j - i) * hop >= min_gap:   # inside the clip, not its edges
                out.append((i + j) / 2 * hop)
            i = j
        else:
            i += 1
    return out


PAUSE_END = re.compile(r"[.!?。！？,;:，、]$")


def _match_in_order(est, pauses, skip_cost=1.0):
    """Pair estimated split times with detected pauses, both in time order, minimising the total distance.
    A split may go unmatched (cost skip_cost); a pause may go unused (a breath, not a split).
    Returns {split index: pause time}."""
    nb, npz = len(est), len(pauses)
    INF = float("inf")
    cost = [[INF] * (npz + 1) for _ in range(nb + 1)]
    move = [[None] * (npz + 1) for _ in range(nb + 1)]
    for j in range(npz + 1):
        cost[0][j] = 0.0
    for i in range(1, nb + 1):
        cost[i][0] = cost[i - 1][0] + skip_cost; move[i][0] = "skip_split"
        for j in range(1, npz + 1):
            opts = [(cost[i - 1][j - 1] + abs(est[i - 1] - pauses[j - 1]), "match"),
                    (cost[i - 1][j] + skip_cost, "skip_split"), (cost[i][j - 1], "skip_pause")]
            cost[i][j], move[i][j] = min(opts)
    out, i, j = {}, nb, npz
    while i > 0:
        m = move[i][j]
        if m == "match":
            out[i - 1] = pauses[j - 1]; i -= 1; j -= 1
        elif m == "skip_split":
            i -= 1
        else:
            j -= 1
    return out


def caption_times(chunks, t0, dur, x=None, sr=None):
    """Caption windows for one narration clip starting at t0. Split points are estimated from character
    counts; with the clip's audio `x`, the splits that follow punctuation are matched, in order, to the
    real pauses in the speech (the voice pauses there). Other splits are spread by character count
    between those anchors."""
    w = [max(1, len(c)) for c in chunks]
    tot = float(sum(w))
    est = list(np.cumsum([dur * v / tot for v in w])[:-1])
    anchors = {}
    if x is not None and est:
        punct = [k for k in range(len(est)) if PAUSE_END.search(chunks[k])]
        pauses = speech_pauses(x, sr or tts.SR_OUT)
        if punct and pauses:
            got = _match_in_order([est[k] for k in punct], pauses, skip_cost=max(1.0, 0.4 * dur))   # drift grows with length
            anchors = {punct[i]: t for i, t in got.items()}
    # Fill: between consecutive anchors (and the clip edges), share the time by character count.
    fixed = [(-1, 0.0)] + sorted(anchors.items()) + [(len(chunks) - 1, dur)]
    bounds = list(est)
    for (ka, ta), (kb, tb) in zip(fixed, fixed[1:]):
        seg = w[ka + 1:kb + 1]
        acc = ta
        for k, v in zip(range(ka + 1, kb), seg):
            acc += (tb - ta) * v / sum(seg)
            bounds[k] = acc
        if kb < len(bounds):
            bounds[kb] = tb
    edges = [0.0] + bounds + [dur]
    for i in range(1, len(edges)):          # never let a caption collapse to nothing
        edges[i] = max(edges[i], edges[i - 1] + 0.01)
    return [(t0 + edges[i], t0 + min(edges[i + 1], dur), c) for i, c in enumerate(chunks)]


def srt_time(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


class Plan:
    """Everything needed to render: scenes with timing, audio clips, sfx events."""

    def __init__(self, sb, fmt, rs, out, captions=True, base_dir=None):
        self.sb, self.fmt, self.rs, self.out = sb, fmt, rs, out
        self.W, self.H = E.FORMATS[fmt]
        self.lang = sb.get("lang", "en")
        self.portrait = fmt == "portrait"
        self.captions = captions
        self.base_dir = base_dir or os.getcwd()
        src = sb.get("source")
        self.source = self.path(src) if src else None
        if sb.get("music") not in (None, "auto", "none", False):
            sb["music"] = self.path(sb["music"])
        cast = sb.get("cast", {})
        self.cast = cast
        self.cast_order = list(cast.keys())
        voice = sb.get("voice", {"engine": "auto"})
        if sb.get("pronounce"):   # {"SamuGen": "사무젠"}: how the voice says words; captions unchanged
            voice = {**voice, "pronounce": sb["pronounce"]}
        cache = os.path.join(A.CACHE, "audio")   # not in `out`: that folder may be exported as deliverables
        mode = sb.get("sfx", "pops")
        sfx_kinds = {"all": {"pop", "tick", "scribble"}, "none": set(), False: set(),
                     True: {"pop"}, "pops": {"pop"}}.get(mode, {"pop"})
        self.scenes, self.starts, self.voice, self.sfx = [], [], [], []
        t = 0.0
        for i, s in enumerate(sb["scenes"]):
            tpl = TP.TEMPLATES.get(s.get("template", "idea"))
            if tpl is None:
                raise SystemExit(f"scene {i + 1}: unknown template '{s.get('template')}'. Options: {', '.join(TP.TEMPLATES)}")
            for key in ("image", "audio"):
                if s.get(key):
                    s[key] = self.path(s[key])
            for st in s.get("steps") or []:
                if isinstance(st, dict) and st.get("audio"):
                    st["audio"] = self.path(st["audio"])
            narr_text = s.get("narration", "")
            lead = LEAD + (0.5 if i == 0 else 0)
            beat_mode = _beat_scene(s)
            if beat_mode:
                x, narr, intro_win, step_wins, beat_wins = self._synth_beats(s, narr_text, lead, voice, cache)
            else:
                x, narr = tts.synth(narr_text, self.lang, {**voice, **s.get("voice", {})}, cache, s.get("audio"))
                intro_win, step_wins, beat_wins = None, None, None
            off = FADE if i > 0 else 0.0
            dur = off + max(lead + narr + TAIL + float(s.get("hold", 0)), float(s.get("min_dur", 3.0)))
            env = np.zeros(int(dur * E.FPS) + 2, bool)
            me = tts.mouth_env(x, E.FPS)
            a = int(lead * E.FPS)
            env[a:a + len(me)] = me[:max(0, len(env) - a)]
            caps = []
            if captions and s.get("captions", True):
                if beat_mode:
                    caps = self._beat_captions(s, narr_text, step_wins, intro_win)
                elif narr_text:
                    caps = caption_times(chunk_caption(narr_text, self.lang), lead, narr, x)
            # the layout keeps characters clear of the tallest caption box in this scene
            cap_top = E.caption_top([c[2] for c in caps], self.W, self.H, self.portrait, self.lang)
            ctx = TP.TCtx(self.W, self.H, rs, self.lang, lead, max(narr, 1.0), env, self.cast_order,
                         beats=beat_wins, intro=intro_win, step_beats=step_wins,
                         source=self.source, base_dir=self.base_dir, caption_top=cap_top)
            els = tpl(s, ctx)
            cam = ctx.camera if ctx.camera is not None else s.get("camera")
            sc = E.Scene(self.W, self.H, rs, dur, els, camera=cam)
            sc.lang = self.lang
            sc.offset = off
            sc.targets = ctx.targets
            if step_wins and s.get("template") == "walkthrough":   # contact sheet: one frame per step
                sc.shots = [off + min(w[0] + 1.6, w[1]) for w in step_wins if w]
            sc.captions = caps
            self.scenes.append(sc)
            self.starts.append(t)
            progress(f"[plan] scene {i + 1}/{len(sb['scenes'])} ({s.get('template', 'idea')}): {dur:.1f}s")
            if len(x):
                self.voice.append((t + off + lead, x))
            for e in els:
                if e.sfx and e.sfx in sfx_kinds:
                    self.sfx.append((t + off + e.t0, e.sfx))
            t += dur
        self.total = t
        progress("[plan] drawing characters")
        self._bind_characters()

    def path(self, p):
        """Paths in a storyboard are relative to the storyboard file."""
        return p if os.path.isabs(p) else os.path.normpath(os.path.join(self.base_dir, p))

    def _synth_beats(self, s, narr_text, lead, voice, cache):
        """Synthesize the scene narration + each step's narration as separate beats, concatenated
        with a silence gap. Returns (audio, total_narr, intro_window, step_windows, beat_windows)."""
        steps = s["steps"]
        self._beat_audio = {}   # (kind, step index) -> that beat's audio, for caption timing
        specs = ([("intro", None, narr_text, {}, s.get("audio"))] if narr_text or s.get("audio") else []) + \
                [("step", i, st["narration"], st.get("voice") or {}, st.get("audio")) for i, st in enumerate(steps)
                 if isinstance(st, dict) and st.get("narration")]
        xs, windows, t_cur = [], [], lead
        for kind, si, text, vov, rec in specs:   # rec: a recorded line for this beat, if any
            xb, nb = tts.synth(text, self.lang, {**voice, **s.get("voice", {}), **vov}, cache, rec)
            windows.append((kind, si, t_cur, t_cur + nb))
            xs.append(xb)
            self._beat_audio[(kind, si)] = xb
            t_cur += nb + BEAT_GAP
        gap = np.zeros(int(BEAT_GAP * tts.SR_OUT), np.float32)
        parts = []
        for k, xb in enumerate(xs):
            if k:
                parts.append(gap)
            parts.append(xb)
        x = np.concatenate(parts) if parts else np.zeros(0, np.float32)
        narr = max(t_cur - BEAT_GAP - lead, 0.0) if specs else 0.0
        intro_win = next(((t0, t1) for k, si, t0, t1 in windows if k == "intro"), None)
        step_wins = [None] * len(steps)
        for k, si, t0, t1 in windows:
            if k == "step":
                step_wins[si] = (t0, t1)
        return x, narr, intro_win, step_wins, [(t0, t1) for k, si, t0, t1 in windows]

    def _beat_captions(self, s, narr_text, step_wins, intro_win):
        caps = []
        if intro_win and narr_text:
            caps += caption_times(chunk_caption(narr_text, self.lang), intro_win[0], max(intro_win[1] - intro_win[0], 0.01),
                                  self._beat_audio.get(("intro", None)))
        for i, st in enumerate(s["steps"]):
            w = step_wins[i] if step_wins else None
            if w and isinstance(st, dict) and st.get("narration"):
                caps += caption_times(chunk_caption(st["narration"], self.lang), w[0], max(w[1] - w[0], 0.01),
                                      self._beat_audio.get(("step", i)))
        return caps

    def _bind_characters(self):
        by_h = {}
        for sc in self.scenes:
            for p in sc.peeps():
                by_h.setdefault(int(round(p.h * self.rs)), set()).update(p.requests())
        paths = {}
        for h, reqs in by_h.items():
            specs = A.char_variants_needed(self.cast, sorted(reqs))
            paths[h] = A.render_characters(specs, h)
        for sc in self.scenes:
            for p in sc.peeps():
                p.bind(paths[int(round(p.h * self.rs))])

    def locate(self, T):
        i = max(0, np.searchsorted(self.starts, T, side="right") - 1)
        return i, T - self.starts[i]

    def frame(self, T, surf=None):
        i, t = self.locate(T)
        prev = self.scenes[i - 1] if i > 0 else None
        return E.render_frame(self.scenes[i], t, prev, prev.dur - 1e-3 if prev else None, FADE,
                              captions=self.captions, portrait=self.portrait, surf=surf)

    def n_frames(self):
        return int(math.ceil(self.total * E.FPS))


def _encode_segment(plan, a, b, path, part=1, parts=1):
    W, H = int(plan.W * plan.rs), int(plan.H * plan.rs)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
                          "-r", str(E.FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-threads", "2",
                          "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    import cairocffi as cairo
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    stride_ok = surf.get_stride() == W * 4
    last = time.time()
    for f in range(a, b):
        if time.time() - last >= PROGRESS_EVERY:
            last = time.time()
            progress(f"[render] part {part}/{parts}: {f - a}/{b - a} frames")
        plan.frame(f / E.FPS, surf=surf)
        data = surf.get_data()
        if stride_ok:
            p.stdin.write(bytes(data))
        else:
            arr = np.ndarray((H, surf.get_stride() // 4, 4), np.uint8, data)[:, :W]
            p.stdin.write(arr.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg failed")


def default_workers():
    """Parallel render processes: CPUs we may actually use, capped by memory (~1 GB each) and at 6.
    Containers often report the host's CPU count, so prefer the affinity mask and cgroup limits.
    Some sandboxes hide /sys/fs/cgroup; with no readable CPU limit, use one worker: the host's size
    would start too many encoders for the real limits, and on a 2-CPU box one worker (its encoder
    already uses 2 threads) measured faster than two and fits in 1 GB."""
    try:
        n = len(os.sched_getaffinity(0))
    except Exception:
        n = os.cpu_count() or 2
    try:
        q, per = open("/sys/fs/cgroup/cpu.max").read().split()
        if q != "max":
            n = min(n, max(1, int(int(q) / int(per))))
    except Exception:
        n = 1
    mem = None
    for f in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try:
            v = open(f).read().strip()
            if v != "max" and int(v) < 1 << 50:
                mem = int(v); break
        except Exception:
            pass
    if mem is None:
        try:
            mem = min(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"), 4 << 30)
        except Exception:
            mem = 4 << 30
    return max(1, min(n, mem // (1 << 30) - 1, 6))


def render_video(plan, out_mp4, workers):
    # segments go to the temp dir, not `out` (which may be exported), and are removed even on failure
    tmp = tempfile.mkdtemp(prefix="sketch-seg-")
    try:
        _render_video(plan, out_mp4, workers, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _render_video(plan, out_mp4, workers, tmp):
    n = plan.n_frames()
    workers = max(1, min(workers, n // 60 or 1))
    bounds = [int(n * k / workers) for k in range(workers + 1)]
    segs = [os.path.join(tmp, f"s{k}.mp4") for k in range(workers)]
    t0 = time.time()
    progress(f"[render] {n} frames with {workers} worker(s)")
    if workers == 1:
        _encode_segment(plan, 0, n, segs[0])
    else:
        import multiprocessing as mp
        ctx = mp.get_context("fork")
        procs = [ctx.Process(target=_encode_segment, args=(plan, bounds[k], bounds[k + 1], segs[k], k + 1, workers)) for k in range(workers)]
        for pr in procs: pr.start()
        for pr in procs: pr.join()
        if any(pr.exitcode != 0 for pr in procs):
            # usually memory: the sandbox's real limit was lower than it looked; one worker needs ~1 GB
            progress("[render] a render worker failed (out of memory?); retrying with 1 worker")
            _encode_segment(plan, 0, n, segs[0])
            segs = segs[:1]
    lst = os.path.join(tmp, "list.txt")
    open(lst, "w").write("".join(f"file '{s}'\n" for s in segs))
    progress("[render] frames done; mixing audio and encoding the final file")
    wav = os.path.join(tmp, "mix.wav")
    import soundfile as sf
    music = plan.sb.get("music", "auto")
    mixd = audio.mix(plan.total, plan.voice, plan.sfx, music,
                     seed=len(plan.sb.get("title", "x")), mood=plan.sb.get("music_mood", "warm"))
    sf.write(wav, mixd, audio.SR)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", wav,
                    "-c:v", "copy", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out_mp4], check=True)
    print(f"video: {out_mp4}  ({plan.total:.1f}s, {n} frames, {time.time() - t0:.0f}s render)")


def write_srt(plan, path):
    k, lines = 1, []
    for st, sc in zip(plan.starts, plan.scenes):
        for a, b, txt in sc.captions:
            a, b = a + sc.offset, b + sc.offset
            lines.append(f"{k}\n{srt_time(st + a)} --> {srt_time(st + b)}\n{txt}\n"); k += 1
    open(path, "w", encoding="utf-8").write("\n".join(lines))


def contact_sheet(plan, path, per_scene=3, scenes_per_sheet=6):
    """One row per scene (one frame per step for walkthroughs); split into several files for long videos."""
    from PIL import Image, ImageDraw
    rows = []
    for i, (st, sc) in enumerate(zip(plan.starts, plan.scenes)):
        times = getattr(sc, "shots", None) or [sc.dur * f for f in [0.45, 0.8, 0.999][:per_scene]]
        row = []
        for tt in times:
            im = Image.fromarray(E.surface_rgb(plan.frame(st + tt)).copy())
            im.thumbnail((640, 640))
            ImageDraw.Draw(im).text((8, 6), f"S{i + 1} {plan.sb['scenes'][i].get('template')} @{tt:.1f}s",
                                    fill=(200, 30, 30))
            row.append(im)
        rows.append(row)
    w, h = rows[0][0].size
    groups = [rows[k:k + scenes_per_sheet] for k in range(0, len(rows), scenes_per_sheet)]
    for g, grp in enumerate(groups):
        cols = max(len(r) for r in grp)
        sheet = Image.new("RGB", (cols * w, len(grp) * h), "white")
        for r, row in enumerate(grp):
            for k, im in enumerate(row):
                sheet.paste(im, (k * w, r * h))
        out = path if len(groups) == 1 else path.replace(".png", f"_{g + 1}.png")
        sheet.save(out)
        first = g * scenes_per_sheet + 1
        print(f"contact sheet: {out}  (scenes {first}-{first + len(grp) - 1})")


def target_previews(plan, out_dir):
    """For each walkthrough: the shown crop at full size with every step's target box numbered."""
    from PIL import Image, ImageDraw
    for i, sc in enumerate(plan.scenes):
        if not getattr(sc, "targets", None):
            continue
        img, crop, boxes = sc.targets
        im = Image.open(img).convert("RGB")
        W0, H0 = im.size
        cx, cy, cw, ch = crop
        im = im.crop((int(cx * W0), int(cy * H0), int((cx + cw) * W0), int((cy + ch) * H0)))
        k = min(1.0, 1800 / im.width)
        im = im.resize((int(im.width * k), int(im.height * k)))
        d = ImageDraw.Draw(im)
        try:
            from PIL import ImageFont
            font = ImageFont.load_default(size=22)
        except Exception:
            font = None
        for n, (x, y, w, h) in enumerate(boxes, 1):
            x0, y0 = (x - cx) / cw * im.width, (y - cy) / ch * im.height
            x1, y1 = x0 + w / cw * im.width, y0 + h / ch * im.height
            d.rectangle([x0, y0, x1, y1], outline=(230, 0, 60), width=4)
            d.rectangle([x0, y0 - 26, x0 + 26, y0], fill=(230, 0, 60))
            d.text((x0 + 7, y0 - 25), str(n), fill="white", font=font)
        out = os.path.join(out_dir, f"targets_s{i + 1}.png")
        im.save(out)
        print(f"targets: {out}")


def write_chapters(plan, path):
    """YouTube-style chapter markers from 'chapter' scenes. Returns False if there are none."""
    chs = [(st, s) for st, s in zip(plan.starts, plan.sb["scenes"]) if s.get("template") == "chapter"]
    if not chs:
        return False
    lines = []
    if chs[0][0] > 0.5:
        lines.append(f"0:00 {plan.sb.get('title', 'Intro')}")
    for st, s in chs:
        m, sec = divmod(int(round(st)), 60)
        lines.append(f"{m}:{sec:02d} {s.get('title') or s.get('number', '')}")
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("chapters:", path)
    return True


def load_theme_history(path):
    """{"recent": [theme, ...], "pinned": {title: theme}}; older files held only the recent list."""
    try:
        h = json.load(open(path))
    except Exception:
        h = {}
    if isinstance(h, list):
        h = {"recent": h}
    h.setdefault("recent", []); h.setdefault("pinned", {})
    return h


def save_theme_history(path, h):
    try:
        json.dump(h, open(path, "w"), ensure_ascii=False)
    except OSError as ex:
        print("warning: could not save theme history:", ex)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("storyboard")
    ap.add_argument("--out", default="out")
    ap.add_argument("--format", choices=["landscape", "portrait"])
    ap.add_argument("--check", action="store_true", help="only write the contact sheet")
    ap.add_argument("--draft", action="store_true", help="half resolution")
    ap.add_argument("--workers", type=int, default=default_workers())
    ap.add_argument("--no-captions", action="store_true")
    ap.add_argument("--music")
    ap.add_argument("--theme", help="theme name or 'auto' (see themes.py)")
    ap.add_argument("--scenes", help="comma list of 1-based scene numbers to keep")
    a = ap.parse_args()
    sb = json.load(open(a.storyboard, encoding="utf-8"))
    if a.scenes:
        keep = {int(x) for x in a.scenes.split(",")}
        sb["scenes"] = [s for i, s in enumerate(sb["scenes"]) if i + 1 in keep]
    if a.music:
        sb["music"] = a.music if a.music in ("auto", "none") else os.path.abspath(a.music)   # CLI: relative to cwd
    fmt = a.format or sb.get("format", "landscape")
    import themes as TH
    hist_path = os.path.join(A.ASSETS, "theme_history.json")
    hist = load_theme_history(hist_path)
    theme = a.theme or sb.get("theme", "auto")
    if theme == "auto":
        # Pinned per title: --check, re-renders after a typo fix and --scenes subsets all get the same design.
        title = sb.get("title", "")
        theme = hist["pinned"].get(title)
        if theme not in TH.THEMES:
            text = " ".join(str(s.get("narration", "")) for s in sb["scenes"])
            theme = TH.pick(title, text, hist["recent"])
            hist["pinned"][title] = theme
            save_theme_history(hist_path, hist)
        print(f'theme "auto" -> {theme} for this title (set "theme" in the storyboard to change it)')
    A.set_theme(theme)
    sb.setdefault("music_mood", A.THEME.get("music", "warm"))
    print(f"theme: {theme}  ({A.THEME['desc']})")
    os.makedirs(a.out, exist_ok=True)
    rs = 0.5 if (a.draft or a.check) else 1.0
    base_dir = os.path.dirname(os.path.abspath(a.storyboard))
    plan = Plan(sb, fmt, rs, a.out, captions=not a.no_captions, base_dir=base_dir)
    name = re.sub(r"[^\w\- ]+", "", sb.get("title", "video")).strip().replace(" ", "_") or "video"
    suffix = "" if fmt == "landscape" else "_vertical"
    if a.check:
        contact_sheet(plan, os.path.join(a.out, f"{name}{suffix}_check.png"))
        target_previews(plan, a.out)
        print(f"total duration: {plan.total:.1f}s over {len(plan.scenes)} scenes")
        return
    mp4 = os.path.join(a.out, f"{name}{suffix}{'_draft' if a.draft else ''}.mp4")
    render_video(plan, mp4, a.workers)
    if not a.draft:
        hist["recent"] = ([t for t in hist["recent"] if t != theme] + [theme])[-6:]
        save_theme_history(hist_path, hist)
    write_srt(plan, os.path.join(a.out, f"{name}{suffix}.srt"))
    if not a.draft:
        write_chapters(plan, os.path.join(a.out, f"{name}{suffix}_chapters.txt"))
    # thumbnail: end of the first scene at full quality
    from PIL import Image
    if not a.draft:
        plan.captions = False
        s = plan.frame(plan.scenes[0].dur - 0.05)
        Image.fromarray(E.surface_rgb(s).copy()).save(os.path.join(a.out, f"{name}{suffix}_thumbnail.png"))


if __name__ == "__main__":
    main()
