# Voices: what to use, and how to get it installed

## Best voice, in order of quality

| rank | engine | quality | languages | needs | set with |
|---|---|---|---|---|---|
| 1 | `elevenlabs` | ★★★★★ most expressive | 29+ incl. ko | `ELEVENLABS_API_KEY`, internet to api.elevenlabs.io | `{"engine":"elevenlabs","name":"<voice_id>"}` (default "Rachel"; model `eleven_multilingual_v2`) |
| 2 | `openai` | ★★★★☆ natural, steerable | many incl. ko | `OPENAI_API_KEY`, internet to api.openai.com | `{"engine":"openai","name":"nova","instructions":"warm, friendly narrator"}` (model `gpt-4o-mini-tts`; voices alloy, ash, coral, echo, fable, nova, onyx, sage, shimmer) |
| 3 | `google` | ★★★★☆ clear, neutral | many incl. ko | `GOOGLE_API_KEY` with the Cloud Text-to-Speech API enabled | `{"engine":"google","name":"ko-KR-Neural2-A"}` / `"en-US-Neural2-F"` |
| 4 | **`supertonic`** (default offline) | ★★★★☆ natural, 44.1 kHz | **en + ko** (+29 more) | nothing at render time; installed by setup.py (≈130 MB) | `{"engine":"supertonic","speaker":"F1"}` |
| 5 | `edge` | ★★★★☆ | en, ko | `edge-tts` + internet to Microsoft (often blocked in sandboxes) | `{"engine":"edge","name":"ko-KR-SunHiNeural"}` |
| 6 | `sherpa` (Piper amy / Mimic3 kss) | ★★☆☆☆ robotic (ko), OK (en) | en / ko | fallback voices (`setup.py --all-voices`) | `{"engine":"sherpa"}` |

**Default `"engine": "auto"`** is offline only: Supertonic → Piper/Mimic3. It never sends narration text to a third party, even when an API key is set. The engine is chosen once per language and kept for the whole video: if it fails later, the build stops rather than switching to a different voice mid-video. The build log prints the engine used (`[tts] voice engine: supertonic (ko), used for the whole video`).

Cloud engines and `edge` are **opt-in**: set `"engine"` to one of them by name. They send the narration text to the provider, so use them only when the user asks, and not for confidential documents without the user's agreement. Their HTTP calls retry transient errors 3 times.

The cloud engines are implemented to their providers' documented REST APIs and are called with `curl`. They're untested in the sandbox where this skill was built (no keys), so run a 1-scene `--check` first.

## Supertonic voices (`speaker`)

10 voices, the same set for every language: **F1–F5** (female, sid 0–4) and **M1–M5** (male, sid 5–9). Default `F1`.
Other settings: `"speed": 1.0` (above 1 is faster) and `"steps": 8` (diffusion steps: 8 = best quality, 4 = faster drafts).

Pick one narrator voice per channel and keep it. A scene can override the voice, for example a male voice for a quote:
`{"template":"quote", ..., "voice": {"speaker": "M2"}}` (it's merged with the storyboard's `voice`).

## Installing in locked-down sandboxes

`setup.py` reads `scripts/sources.json` and tries each source in order. It downloads with **curl first, Python urllib second** (some sandboxes block Python sockets entirely), skips hosts that refuse connections, verifies sizes and sha256 checksums, and **synthesises a test phrase after installing a voice**. A broken download fails during setup, not ten minutes into a render.

Typical sandbox allowlists seen so far:

| host | typical status | used for |
|---|---|---|
| pypi.org, registry.npmjs.org | allowed | Python / node packages |
| raw.githubusercontent.com, codeload.github.com | usually allowed | fonts, raw Piper models, **your mirror** |
| github.com release downloads (redirect to release-assets.githubusercontent.com) | **often blocked** | official voice tarballs |
| huggingface.co | often blocked | (not used) |
| Microsoft speech endpoints | often blocked | `edge` engine |
| Python `urllib` | sometimes blocked on every host | fallback downloader only |

**When the official voice downloads are blocked, use a mirror (recommended).**
1. On any machine where setup works, run `python3 scripts/setup.py --all-voices`, then `python3 scripts/setup.py --make-mirror ./asset-mirror`. Big files are split into 45 MB parts, which fits GitHub's limits.
2. Push `asset-mirror/` to your own GitHub repo, or copy the folder to the target machine.
3. On the target: `export SKETCH_MIRROR=https://raw.githubusercontent.com/<you>/<repo>/main` (or a local path), then run `python3 scripts/setup.py`. The mirror is tried first.

Without a mirror, the English fallback voice still installs in sandboxes that block releases. setup.py downloads the raw Piper `amy` model from a GitHub code repo (pinned by sha256; its weights were verified identical to the official model) and repacks it for sherpa-onnx. There is no such fallback for Supertonic or the Korean voice, so use a mirror.

## Korean pronunciation

For `lang: "ko"` with an offline engine (`supertonic`, `sherpa`), `scripts/ko_norm.py` rewrites the spoken text before synthesis; captions keep the original. It reads numbers in Sino-Korean, or native Korean before counters such as 개, 명, 시, 살, 번째 (`25명` → 스물다섯 명, `1번째` → 첫 번째). It also handles digit commas, decimals, ranges (`3~5일`), dates (`2026-06-01`, 유월, 시월), clock times, units (`%`, `GB`, `km/h` → 시속), currency signs, and Latin acronyms read letter by letter (`API` → 에이피아이). A short list of common English words also gets Korean spellings (`Docker` → 도커). Other English words are left to the voice. Add names to the storyboard's `"pronounce"` dictionary, which applies to every engine and language. Turn the rewriting off with `"voice": {"normalize": false}`. Cloud voices read numbers well on their own, so it is not applied to them.

## Facts that save debugging time

- Keep **`sherpa-onnx<2`**. Version 2.x removed the espeak-ng frontend, so Piper/Mimic3 voices fail ("no frontend"). Supertonic works on 1.13.
- The sherpa-onnx 1.13 Python API takes typed config objects (`OfflineTtsConfig(model=OfflineTtsModelConfig(vits=OfflineTtsVitsModelConfig(...)))`), not dicts. The VITS field is `noise_scale_w` (Piper calls it `noise_w`).
- A raw Piper `.onnx` needs repacking: metadata (`model_type=vits`, `comment=piper`, `has_espeak=1`, `voice`, `sample_rate`, `n_speakers`), `tokens.txt` built from the `.onnx.json` `phoneme_id_map`, and `espeak-ng-data/` from the `espeakng-loader` pip package. `setup.py: repack_piper()` does this for any Piper voice. No `lexicon.txt` is needed.
- Supertonic's language is set per call (`GenerationConfig.extra["lang"]`), so one installed model serves both English and Korean.
- `python3 scripts/setup.py --check` re-runs the voice tests at any time.
