"""Free background music + sound effects, synthesized in code (no licences, no downloads),
and the final mix (voice + ducked music + sfx).

music: "auto" (default, generated lo-fi bed) | "none" | path to your own audio file.
"""
import math
import numpy as np

SR = 44100

PROGRESSIONS = {  # semitones from root for each chord (maj7/min7 voicings)
    "warm": [(0, 4, 7, 11), (-3, 0, 4, 7), (-7, -3, 0, 4), (-5, -1, 2, 5)],      # Cmaj7 Am7 Fmaj7 G7
    "calm": [(0, 4, 7, 11), (-7, -3, 0, 4), (-3, 0, 4, 7), (-5, -1, 2, 7)],
    "bright": [(0, 4, 7, 12), (-5, -1, 2, 7), (-3, 0, 4, 9), (-7, -3, 0, 5)],
}


def _lp(x, cutoff):
    """Cheap low-pass via FFT (fine for offline rendering)."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / (1 + (f / cutoff) ** 4)
    return np.fft.irfft(X, len(x)).astype(np.float32)


def music(dur, seed=1, mood="warm", bpm=76, root_hz=261.63):
    """Soft lo-fi bed: pad chords + plucked arpeggio + light kick/hat. Returns mono float32."""
    rng = np.random.default_rng(seed)
    n = int(dur * SR) + SR
    out = np.zeros(n, np.float32)
    beat = 60 / bpm
    bar = 4 * beat
    prog = PROGRESSIONS.get(mood, PROGRESSIONS["warm"])
    t_bar = np.arange(int(bar * SR)) / SR
    nbars = int(math.ceil(dur / bar)) + 1
    for b in range(nbars):
        ch = prog[b % len(prog)]
        s0 = int(b * bar * SR)
        seg = np.zeros(len(t_bar), np.float32)
        # pad
        env = np.minimum(1, t_bar / 0.8) * np.minimum(1, (bar - t_bar) / 0.6)
        for k, st in enumerate(ch):
            f = root_hz / 2 * 2 ** (st / 12)
            for det in (-0.6, 0.6):
                seg += 0.06 * np.sin(2 * math.pi * (f + det) * t_bar + rng.uniform(0, 6)) * env
        # arpeggio (8th notes)
        for i in range(8):
            if rng.random() < 0.25:
                continue
            st = ch[[0, 1, 2, 3, 2, 1, 2, 3][i]] + 12
            f = root_hz * 2 ** (st / 12)
            a = int(i * beat / 2 * SR)
            L = int(beat * 1.5 * SR)
            tt = np.arange(L) / SR
            note = (np.sin(2 * math.pi * f * tt) + 0.3 * np.sin(4 * math.pi * f * tt)) * np.exp(-tt * 5.5) * 0.07
            e = min(len(seg), a + L)
            seg[a:e] += note[:e - a]
        # kick on 1 & 3, hat on off-beats
        for i in (0, 2):
            a = int(i * beat * SR)
            L = int(0.25 * SR)
            tt = np.arange(L) / SR
            k = np.sin(2 * math.pi * (55 + 45 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 14) * 0.16
            seg[a:a + L] += k[:len(seg) - a]
        for i in range(4):
            a = int((i + 0.5) * beat * SR)
            L = int(0.05 * SR)
            h = rng.normal(0, 1, L) * np.exp(-np.arange(L) / SR * 90) * 0.02
            seg[a:a + L] += h[:len(seg) - a]
        if s0 >= n:
            break
        e = min(n, s0 + len(seg))
        out[s0:e] += seg[:e - s0]
    out = _lp(out, 3200)
    out = out[:int(dur * SR)]
    fade = int(1.5 * SR)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    rms = np.sqrt(np.mean(out ** 2)) + 1e-9
    return (out * (0.08 / rms)).astype(np.float32)


def sfx(kind, seed=0):
    rng = np.random.default_rng(seed)
    if kind == "pop":
        L = int(0.12 * SR); t = np.arange(L) / SR
        f = 900 * np.exp(-t * 12) + 380
        return (np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t * 34) * 0.14).astype(np.float32)
    if kind == "tick":
        L = int(0.03 * SR); t = np.arange(L) / SR
        return (np.sin(2 * math.pi * 2200 * t) * np.exp(-t * 200) * 0.18).astype(np.float32)
    if kind == "scribble":  # pencil on paper: band-passed noise with stroke rhythm
        L = int(0.55 * SR); t = np.arange(L) / SR
        x = rng.normal(0, 1, L).astype(np.float32)
        X = np.fft.rfft(x); fr = np.fft.rfftfreq(L, 1 / SR)
        X *= np.exp(-((fr - 4500) / 2500) ** 2)
        x = np.fft.irfft(X, L).astype(np.float32)
        am = 0.5 + 0.5 * np.sin(2 * math.pi * 9 * t + rng.uniform(0, 6)) ** 2
        env = np.minimum(1, t / 0.05) * np.minimum(1, (t[-1] - t) / 0.15)
        x = x * am * env
        return (x / (np.abs(x).max() + 1e-9) * 0.05).astype(np.float32)
    return np.zeros(1, np.float32)


def mix(total, voice_clips, sfx_events, music_spec="auto", seed=1, mood="warm"):
    """voice_clips: [(start_s, samples)], sfx_events: [(t, kind)]. Returns stereo int16 array."""
    n = int(total * SR) + 1
    v = np.zeros(n, np.float32)
    for st, x in voice_clips:
        a = int(st * SR); e = min(n, a + len(x))
        v[a:e] += x[:e - a]
    fx = np.zeros(n, np.float32)
    last = {}
    for i, (t, kind) in enumerate(sorted(sfx_events)):
        if t - last.get(kind, -9) < (0.6 if kind == "scribble" else 0.15):
            continue
        last[kind] = t
        s = sfx(kind, seed=i)
        a = int(t * SR); e = min(n, a + len(s))
        if a < n:
            fx[a:e] += s[:e - a]
    m = np.zeros(n, np.float32)
    if music_spec and music_spec != "none":
        if music_spec == "auto":
            m = music(total, seed=seed, mood=mood)
        else:
            import subprocess, soundfile as sf, tempfile, os
            with tempfile.TemporaryDirectory() as td:
                w = os.path.join(td, "m.wav")
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", music_spec, "-ac", "1", "-ar", str(SR), w], check=True)
                mm, _ = sf.read(w, dtype="float32")
            reps = int(math.ceil(n / max(1, len(mm))))
            m = np.tile(mm, reps)[:n]
            m = m / (np.sqrt(np.mean(m ** 2)) + 1e-9) * 0.08
            f = int(1.5 * SR); m[-f:] *= np.linspace(1, 0, f)
        m = m[:n] if len(m) >= n else np.pad(m, (0, n - len(m)))
        # duck under the voice
        hop = 1024
        k = len(v) // hop
        env = np.sqrt(np.mean(v[:k * hop].reshape(k, hop) ** 2, axis=1)) > 0.02
        env = np.convolve(env.astype(np.float32), np.ones(12) / 12, mode="same")
        g = 1 - 0.55 * np.clip(env * 1.5, 0, 1)
        g = np.repeat(g, hop)
        g = np.pad(g, (0, n - len(g)), constant_values=1.0)
        m *= g
    mixd = v + m + fx
    peak = np.abs(mixd).max() + 1e-9
    if peak > 0.98:
        mixd *= 0.98 / peak
    st = np.stack([mixd, mixd], 1)
    return (st * 32767).astype(np.int16)
