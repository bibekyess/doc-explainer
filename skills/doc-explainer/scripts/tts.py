"""Narration: text -> mono float32 audio @ 44.1 kHz, plus the mouth-open envelope for talking characters.

Engines (storyboard "voice": {"engine": ...}); see references/voices.md for the full guide:
  auto        (default) the best OFFLINE engine: supertonic -> sherpa. Never sends text anywhere.
              The engine is chosen once per language for the whole video; it never switches mid-video.
              Cloud and online engines are used only when the storyboard names them explicitly.
  supertonic  offline Supertonic 3 (Supertone): natural EN + KO, 10 voices F1-F5 / M1-M5, 44.1 kHz
  sherpa      offline Piper "amy" (en) / Mimic3 "kss" (ko); lower quality fallback
  elevenlabs  cloud, best expressiveness (ELEVENLABS_API_KEY)
  openai      cloud, natural and cheap (OPENAI_API_KEY)
  google      cloud, Google Cloud TTS (GOOGLE_API_KEY)
  edge        online Microsoft Edge voices via `edge-tts` (no key; needs internet to Microsoft)
  file        your own recordings: per-scene "audio": "path.wav"
  none        silent; durations estimated (layout drafts)
"""
import os, re, glob, hashlib, json, subprocess, tempfile, shutil, base64
import numpy as np

import assets as A

SR_OUT = 44100
_tts_cache = {}
_chosen = {}                        # lang -> engine picked by "auto" for this video
HERE = os.path.dirname(os.path.abspath(__file__))
_SRC = json.load(open(os.path.join(HERE, "sources.json")))["voices"]

SUPERTONIC = "supertonic-3"
SPEAKERS = {f"F{i + 1}": i for i in range(5)} | {f"M{i + 1}": 5 + i for i in range(5)}   # sid 0-4 female, 5-9 male
SHERPA_DEFAULT = {"en": "vits-piper-en_US-amy-medium", "ko": "vits-mimic3-ko_KO-kss_low"}
EDGE_DEFAULT = {"en": "en-US-AriaNeural", "ko": "ko-KR-SunHiNeural"}
OPENAI_DEFAULT = {"model": "gpt-4o-mini-tts", "name": "nova"}
ELEVEN_DEFAULT = {"model": "eleven_multilingual_v2", "name": "21m00Tcm4TlvDq8ikWAM"}   # "Rachel"
GOOGLE_DEFAULT = {"en": "en-US-Neural2-F", "ko": "ko-KR-Neural2-A"}


OFFLINE = ("supertonic", "sherpa", "none")


def spoken(text, lang, eng, voice):
    """What the voice reads: the storyboard's "pronounce" words, then (Korean, offline voices) numbers,
    units and Latin acronyms spelled out in Hangul. Captions keep the original text."""
    import ko_norm
    text = ko_norm.apply_lexicon(str(text), voice.get("pronounce"))
    if lang == "ko" and eng in OFFLINE and voice.get("normalize", True):
        text = ko_norm.normalize(text)
    return text


def clean(text):
    text = re.sub(r"[*_#`~>\[\]]", "", str(text))
    return re.sub(r"\s+", " ", text).strip()


def _resample(x, sr, sr_out=SR_OUT):
    if sr == sr_out or len(x) == 0:
        return x.astype(np.float32)
    n = int(len(x) * sr_out / sr)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def _trim(x, sr, thr=0.01, keep=0.05):
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0:
        return x
    a, b = max(0, idx[0] - int(keep * sr)), min(len(x), idx[-1] + int(keep * sr))
    return x[a:b]


def _voice_dir(name):
    d = _SRC.get(name, {}).get("dir", name)
    return os.path.join(A.ASSETS, "voices", d)


def _decode(path):
    """Any audio file -> mono float32 @ SR_OUT via ffmpeg."""
    import soundfile as sf
    with tempfile.TemporaryDirectory() as td:
        wav = os.path.join(td, "a.wav")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-ac", "1", "-ar", str(SR_OUT), wav], check=True)
        x, sr = sf.read(wav, dtype="float32")
    return x, sr


def _http_post(url, headers, body, out):
    """POST JSON with curl (works in sandboxes that block Python sockets); falls back to urllib."""
    data = json.dumps(body)
    if shutil.which("curl"):
        cmd = ["curl", "-fsS", "--connect-timeout", "12", "--max-time", "180", "--retry", "3", "-X", "POST", url, "-o", out,
               "-H", "Content-Type: application/json", "--data-binary", "@-"]
        for k, v in headers.items():
            cmd += ["-H", f"{k}: {v}"]
        r = subprocess.run(cmd, input=data, capture_output=True, text=True)
        if r.returncode == 0:
            return
        raise RuntimeError(f"HTTP request failed: {r.stderr.strip()[:200]}")
    import urllib.request
    req = urllib.request.Request(url, data=data.encode(), headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=180) as resp, open(out, "wb") as f:
        f.write(resp.read())


# ---------------------------------------------------------------- engines
def _supertonic(text, lang, voice):
    import sherpa_onnx as so
    d = _voice_dir(SUPERTONIC)
    if not os.path.isdir(d):
        raise RuntimeError("Supertonic voice not installed (python3 setup.py)")
    if SUPERTONIC not in _tts_cache:
        f = lambda n: os.path.join(d, n)
        cfg = so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(
            supertonic=so.OfflineTtsSupertonicModelConfig(
                duration_predictor=f("duration_predictor.int8.onnx"), text_encoder=f("text_encoder.int8.onnx"),
                vector_estimator=f("vector_estimator.int8.onnx"), vocoder=f("vocoder.int8.onnx"),
                tts_json=f("tts.json"), unicode_indexer=f("unicode_indexer.bin"), voice_style=f("voice.bin")),
            num_threads=max(1, min(4, os.cpu_count() or 2))))
        _tts_cache[SUPERTONIC] = so.OfflineTts(cfg)
    g = so.GenerationConfig()
    spk = voice.get("speaker", "F1")
    g.sid = SPEAKERS.get(str(spk).upper(), spk if isinstance(spk, int) else 0)
    g.num_steps = int(voice.get("steps", 8))          # 8 = high quality; 4 = faster drafts
    g.speed = float(voice.get("speed", 1.0))
    g.extra["lang"] = lang
    a = _tts_cache[SUPERTONIC].generate(text, g)
    return np.array(a.samples, np.float32), a.sample_rate


def _sherpa(text, lang, voice):
    import sherpa_onnx as so
    model = voice.get("model") or SHERPA_DEFAULT.get(lang, SHERPA_DEFAULT["en"])
    if model.startswith("supertonic"):
        return _supertonic(text, lang, voice)
    d = _voice_dir(model)
    if not os.path.isdir(d):
        raise RuntimeError(f"Voice '{model}' missing. Run: python3 setup.py --all-voices")
    if model not in _tts_cache:
        onnx = sorted(glob.glob(os.path.join(d, "*.onnx")))[0]
        lex = os.path.join(d, "lexicon.txt")
        data = os.path.join(d, "espeak-ng-data")
        cfg = so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(
            vits=so.OfflineTtsVitsModelConfig(model=onnx, lexicon=lex if os.path.exists(lex) else "",
                                              tokens=os.path.join(d, "tokens.txt"),
                                              data_dir=data if os.path.isdir(data) else ""),
            num_threads=2))
        _tts_cache[model] = so.OfflineTts(cfg)
    a = _tts_cache[model].generate(text, sid=int(voice.get("speaker", 0)) if str(voice.get("speaker", 0)).isdigit() else 0,
                                   speed=float(voice.get("speed", 1.0)))
    return np.array(a.samples, np.float32), a.sample_rate


def _edge(text, lang, voice):
    if not shutil.which("edge-tts"):
        raise RuntimeError("edge-tts not installed")
    name = voice.get("name") or EDGE_DEFAULT.get(lang, EDGE_DEFAULT["en"])
    with tempfile.TemporaryDirectory() as td:
        mp3 = os.path.join(td, "a.mp3")
        subprocess.run(["edge-tts", "--voice", name, f"--rate={voice.get('rate', '+0%')}", "--text", text,
                        "--write-media", mp3], check=True, capture_output=True, timeout=60)
        return _decode(mp3)


def _openai(text, lang, voice):
    key = os.environ.get("OPENAI_API_KEY") or voice.get("api_key")
    if not key:
        raise RuntimeError("OPENAI_API_KEY not set")
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "a.mp3")
        body = {"model": voice.get("model", OPENAI_DEFAULT["model"]), "voice": voice.get("name", OPENAI_DEFAULT["name"]),
                "input": text, "response_format": "mp3"}
        if voice.get("instructions"):
            body["instructions"] = voice["instructions"]   # e.g. "warm, friendly narrator"
        if voice.get("speed"):
            body["speed"] = float(voice["speed"])
        _http_post("https://api.openai.com/v1/audio/speech", {"Authorization": f"Bearer {key}"}, body, out)
        return _decode(out)


def _elevenlabs(text, lang, voice):
    key = os.environ.get("ELEVENLABS_API_KEY") or voice.get("api_key")
    if not key:
        raise RuntimeError("ELEVENLABS_API_KEY not set")
    vid = voice.get("name", ELEVEN_DEFAULT["name"])
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "a.mp3")
        _http_post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}?output_format=mp3_44100_128",
                   {"xi-api-key": key, "Accept": "audio/mpeg"},
                   {"text": text, "model_id": voice.get("model", ELEVEN_DEFAULT["model"]),
                    **({"language_code": lang} if voice.get("model", "").startswith("eleven_turbo_v2_5") else {})}, out)
        return _decode(out)


def _google(text, lang, voice):
    key = os.environ.get("GOOGLE_API_KEY") or voice.get("api_key")
    if not key:
        raise RuntimeError("GOOGLE_API_KEY not set")
    name = voice.get("name", GOOGLE_DEFAULT.get(lang, GOOGLE_DEFAULT["en"]))
    with tempfile.TemporaryDirectory() as td:
        js = os.path.join(td, "r.json")
        _http_post(f"https://texttospeech.googleapis.com/v1/text:synthesize?key={key}", {},
                   {"input": {"text": text}, "voice": {"languageCode": "-".join(name.split("-")[:2]), "name": name},
                    "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": SR_OUT,
                                    "speakingRate": float(voice.get("speed", 1.0))}}, js)
        wav = os.path.join(td, "a.wav")
        open(wav, "wb").write(base64.b64decode(json.load(open(js))["audioContent"]))
        return _decode(wav)


ENGINES = {"supertonic": _supertonic, "sherpa": _sherpa, "edge": _edge, "openai": _openai,
           "elevenlabs": _elevenlabs, "google": _google}


def auto_order(lang):
    """Offline engines only: "auto" must never send narration text to a third party.
    Cloud voices (elevenlabs, openai, google) and edge are opt-in by naming them."""
    return ["supertonic", "sherpa"]


def estimate_seconds(text, lang):
    if lang == "ko":
        return max(1.0, len(re.sub(r"\s", "", text)) / 6.5 + 0.3)
    return max(1.0, len(text.split()) / 2.6 + 0.3)


def synth(text, lang, voice, cache_dir, audio_path=None):
    """Returns (samples float32 mono @ SR_OUT, seconds). Cached by content hash when cache_dir is set."""
    voice = dict(voice or {})
    eng = voice.get("engine", "auto")
    if audio_path:
        eng = "file"
        if not os.path.isfile(audio_path):
            raise SystemExit(f"audio file not found: {audio_path}")
    elif eng == "file":
        raise SystemExit("voice engine 'file' needs an 'audio' path on every scene (or walkthrough step) that speaks")
    if eng == "auto":
        if lang in _chosen:   # one engine per video: a later failure is an error, not a silent voice change
            return synth(text, lang, {**voice, "engine": _chosen[lang]}, cache_dir)
        last = None
        for e in auto_order(lang):
            try:
                out = synth(text, lang, {**voice, "engine": e}, cache_dir)
            except Exception as ex:
                last = ex
                print(f"[tts] {e} unavailable ({type(ex).__name__}: {str(ex)[:90]}); trying next", flush=True)
                continue
            _chosen[lang] = e
            print(f"[tts] voice engine: {e} ({lang}), used for the whole video", flush=True)
            return out
        raise RuntimeError(f"no offline voice engine worked for '{lang}' (run scripts/setup.py): {last}")
    if eng != "file":
        text = spoken(text, lang, eng, voice)
    text = clean(text)
    if not text and eng != "file":
        return np.zeros(0, np.float32), 0.0
    if eng == "none":
        sec = estimate_seconds(text, lang)
        return np.zeros(int(sec * SR_OUT), np.float32), sec
    cp = None
    if cache_dir:
        os.makedirs(cache_dir, exist_ok=True)
        key = hashlib.sha1(json.dumps([text, lang, {k: v for k, v in voice.items() if k != "api_key"}, eng,
                                       audio_path and os.path.getmtime(audio_path)], sort_keys=True,
                                      default=str).encode()).hexdigest()[:16]
        cp = os.path.join(cache_dir, key + ".npy")
        if os.path.exists(cp):
            x = np.load(cp)
            return x, len(x) / SR_OUT
    if eng == "file":
        x, sr = _decode(audio_path)
    elif eng in ENGINES:
        x, sr = ENGINES[eng](text, lang, voice)
    else:
        raise SystemExit(f"unknown voice engine '{eng}'. Options: auto, {', '.join(ENGINES)}, file, none")
    x = _resample(_trim(np.asarray(x, np.float32), sr), sr)
    if len(x) == 0:
        raise RuntimeError("engine returned no audio")
    peak = float(np.abs(x).max() or 1)
    x = (x / peak * 0.89).astype(np.float32)
    if cp:
        np.save(cp, x)
    return x, len(x) / SR_OUT


def mouth_env(x, fps=30):
    """Per-frame mouth open/closed that looks like talking, not flickering:
    smoothed energy, open/close thresholds, minimum hold times (open >= 3 frames,
    closed >= 2 frames), and a short close after long open runs (syllable rhythm)."""
    if len(x) == 0:
        return np.zeros(0, bool)
    hop = SR_OUT // fps
    n = len(x) // hop
    rms = np.sqrt(np.mean(x[:n * hop].reshape(n, hop) ** 2, axis=1))
    rms = np.convolve(rms, np.ones(3) / 3, mode="same")
    v = rms / (np.percentile(rms, 90) + 1e-6)
    out = np.zeros(n, bool)
    state, held = False, 99
    for i in range(n):
        held += 1
        want = v[i] > (0.22 if state else 0.38)
        if state and held >= 8:                    # long vowel: close briefly, like a new syllable
            want = False
        if want != state and held >= (3 if state else 2):
            state, held = want, 0
        out[i] = state
    return out
