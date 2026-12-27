---
name: doc-explainer
description: Make narrated, hand-drawn whiteboard-style explainer and tutorial videos (MP4) in English or Korean, either from a topic or from the user's documents. Turns a PDF, PowerPoint/PPTX deck, user guide, manual or product screenshots into a follow-along walkthrough video that zooms into each screen, circles the button or panel being explained and narrates the steps; also makes book summaries, concept explainers, how-tos, lists, comparisons, timelines and two-person dialogue scenes with sketched characters, voice-over, subtitles and background music. Use when the user asks for a VIDEO, such as turning a document, deck, slides, manual or guide into a video, a tutorial, walkthrough, onboarding or explainer video, a whiteboard, doodle or sketch video, or YouTube/Shorts videos that explain an idea. Not for written guides, reports or slides without a video. Default format is 16:9 YouTube; 9:16 Shorts on request.
---

# Doc Explainer

The agent writes a `storyboard.json` (scenes, templates and narration), and `build.py` renders a finished MP4: hand-drawn characters, speech bubbles, highlighted words, icons, charts, real pages and screenshots with zoom-ins and hand-drawn callouts, offline voice-over, subtitles, generated music and sound effects. No image generation is needed.

Two kinds of input:
- **A topic** ("a tutorial video on the water cycle"): write the scenes from your own knowledge. Skip to *Workflow*.
- **A document** (PDF, PPTX, DOCX, screenshots): ingest it first, then build the video around its real pages. See *From a document*, then follow *Workflow*.

## What it can and can't make

**Can:** software and product walkthroughs from a user guide, deck or screenshots (zoom into a screen, circle a button, spotlight a panel, step by step), book summaries, concept explainers, step-by-step processes, top-N lists, A-vs-B comparisons, timelines, simple data stories (counting numbers, bar charts), short dialogue sketches between two characters, and social shorts (9:16). Lengths from 30 seconds to about 10 minutes.

**Can't** (say so up front if the request needs it):
- custom illustrations of arbitrary scenes or objects; people can only hold their pose's props (mug, laptop, phone)
- complex acting such as walking, fighting or touching; characters switch poses and moods, talk, blink and breathe
- screen recordings or clicking through a live app; walkthroughs animate still pages and screenshots
- accurate lip-sync (the mouth opens and closes with the voice's loudness)
- real people's likenesses, brand characters, 3D or live footage
- long verbatim book passages (paraphrase instead)

## Setup (once per machine)

Needs `python3`, `ffmpeg`, `node` and `npm`. Check first; the assets may already be installed (for example baked into the image):

```bash
python3 scripts/setup.py --check          # verify; also synthesizes a test phrase with each installed voice
python3 scripts/setup.py --lang en,ko     # only if the check fails: ~220 MB into ~/.cache/sketch-explainer (override with SKETCH_ASSETS)
```
Setup tries the sources in `scripts/sources.json` in priority order (curl first, then urllib), verifies checksums, and smoke-tests the voice. **Don't hunt for other download mirrors yourself.** If setup reports the voice as blocked, follow `references/voices.md` → "Installing in locked-down sandboxes" (set `SKETCH_MIRROR` to the user's own mirror). Without any offline voice, renders still work with an online voice, or silently with `"voice": {"engine": "none"}`.

## From a document

1. **Get a PDF.** A PDF is ingested directly. For PPTX/PPT/DOCX/HWPX, convert to PDF first if you have a document-conversion tool (for example a `convert_document` tool) and pass both files: `--pdf converted.pdf`. Otherwise `ingest.py` converts with LibreOffice if it is installed, and as a last resort rebuilds pptx slides from their pictures and text (layout approximate; say so: text is black on white whatever the deck's design, light icons are drawn dark, and drawn shapes such as boxes, lines and arrows are left out). LibreOffice converts HWP but often not HWPX well: for HWPX, prefer a dedicated converter or a PDF saved from Hancom Office. If none of that works, install a converter with your package manager or pip and convert each slide to an image yourself.
2. **Ingest:**
   ```bash
   python3 scripts/ingest.py guide.pdf --out SRC                       # PDF
   python3 scripts/ingest.py deck.pptx --pdf deck.pdf --out SRC        # deck + its PDF (keeps speaker notes)
   ```
   It writes `SRC/outline.md` (titles, text, speaker notes, picture regions per page), `SRC/page-NN.png`, `SRC/page-NN.grid.png` (a 0.1 coordinate grid) and `SRC/manifest.json`.
3. **Read `SRC/outline.md`, then look at the pages** you'll use (`page-NN.png`). Decide the story: one chapter per section, one `walkthrough` scene per screen, one step per thing the viewer must find or click. Speaker notes are a good narration draft.
4. **Pick targets.** For each step, find what to point at: `python3 scripts/find.py SRC/manifest.json PAGE "Add skills" --crop X,Y,W,H` prints every match (`nth 1`, `nth 2`, ...) with its box and writes a preview image. Use `{"text": "Add skills", "nth": 2}` or copy the `{"box": [...]}`. Prefer text targets: they are exact. For regions with no text (a panel, a chart, an icon button), read the box off `page-NN.grid.png` (it is approximate, so check it in `targets_sN.png` after `--check`), or anchor on a nearby label's box from `find.py` and extend it. Choose `crop` the same way: crop to the screenshot or the part of the page that matters, not the whole slide, so the UI is big enough to read.
5. Put `"source": "SRC/manifest.json"` at the top of the storyboard and continue with *Workflow* step 3.

**Turning a guide into scenes:**
- Open with `title`, then a short *why* (a `dialogue` or `idea` scene: the problem this product solves), then the chapters.
- Each chapter: a `chapter` card, then `walkthrough` scenes for its screens. Add a `prompt` scene for an example request ("Try saying ..."), and occasionally a `compare`/`flow`/`list` to sum up. Close with `recap`.
- If a page already has numbered markers drawn on it, point at those same places in the same order, and use `mark: "box"` or `"spotlight"` so you don't draw a second set of numbers on top of theirs.
- A dense slide (text card + screenshot) becomes one walkthrough cropped to the screenshot; the card's text becomes the narration, not on-screen text.

## Workflow

1. **Understand the source.** Read the topic, notes, article or ingested outline. Pick 5–10 key ideas (book) or a problem → solution → how → call-to-action arc (product), or the chapters and screens (guide). Decide the language (`en`/`ko`) and format (default `landscape`; use `portrait` when the user asks for Shorts, Reels, TikTok or vertical; walkthroughs of wide screens read best in landscape).
2. **Write the script as scenes.** One idea or one screen per scene. Narration about 30 words or fewer (EN) or 70 characters or fewer (KO) per scene, or per step in a walkthrough. Plan roughly 8–10 seconds per scene (a walkthrough takes about 4–6 s per step), so 60 s ≈ 7 scenes and 5 min ≈ 30 scenes. Mix templates.
3. **Pick a design.** Leave `"theme": "auto"` to match the topic and rotate designs automatically, or choose one of the 7 themes: `notebook` (neutral business, product guides), `chalkboard` (lessons, science), `blueprint` (tech, systems), `kraft` (stories, money, life lessons), `ruled` (study, productivity), `pastel` (wellbeing, psychology, relationships), `midnight` (AI, future, markets). If the user is making a series, keep the same theme across its episodes. Don't hard-code `cloth` colours; the theme supplies them.
4. **Write `storyboard.json`.** Follow `references/storyboard-schema.md`, and use exact pose, mood, hair and icon names from `references/catalog.md` (search icons with `python3 scripts/icons.py <word>`). Start from `examples/mom-test-en.json` (topic), `examples/mom-test-ko.json` (Korean, 9:16) or `examples/tutorial-en.json` (document walkthrough).
5. **Check the layout** (fast, half resolution):
   ```bash
   python3 scripts/build.py storyboard.json --out OUT --check
   ```
   **Open the `*_check.png` contact sheet and look at it** (one row per scene: 3 frames, or one frame per step for walkthroughs; long videos are split into `*_check_1.png`, `*_check_2.png`, ... of 6 scenes each, so open every part). For each `walkthrough`, `--check` also writes `targets_sN.png`: the cropped page at full size with every step's target box numbered. **Open each one and confirm every box sits exactly on the control or panel the step talks about**; a box on empty space or half off its target is the most common mistake, and it is easy to miss in the small contact-sheet frames. Fix any text overflow, crowded scenes, wrong poses or moods, highlights that don't appear (the phrase must be in the on-screen text), icons that are wrong or missing (shown as a "?"; the build prints the closest names), and callouts that miss their target or zoom into the wrong place. **After any change to the storyboard (text, crops, targets, timings), run `--check` again and open the new contact sheet and `targets_sN.png` files** before rendering; never render a fix you haven't looked at. Repeat until it's clean.
6. **Render:**
   ```bash
   python3 scripts/build.py storyboard.json --out OUT              # landscape (default)
   python3 scripts/build.py storyboard.json --out OUT --format portrait
   ```
   It renders faster than real time on 2 cores, and prints a progress line per scene and at least every 30 s while rendering frames. The outputs are `NAME.mp4`, `NAME.srt`, `NAME_thumbnail.png`, and `NAME_chapters.txt` (YouTube chapter timestamps) when the storyboard has `chapter` scenes. Portrait files get the `_vertical` suffix.
7. **Spot-check** 2–3 frames of the final MP4 (`ffmpeg -ss T -i NAME.mp4 -frames:v 1 f.png`), especially mid-step in walkthroughs, then deliver. `OUT` also holds the contact sheets and target images, so keep it out of any folder your environment shares as deliverables: render into a work folder and copy the `.mp4` (plus the `.srt`, thumbnail or chapters if the user wants them) to where deliverables go.

## Writing rules

- The on-screen text is shorter than the narration: bubbles 4–14 words, list items 2–7 words, headings 2–6 words, step labels 2–6 words.
- `highlight` phrases must appear word for word in that scene's on-screen text. Highlight one key phrase per scene.
- Keep one consistent cast (2 characters is ideal), with a fixed `hair` for each.
- Dialogues: the speaker gets the expressive mood; the listener stays `calm` or `happy`.
- Don't make up numbers. `stat` and `bars` only show figures from the source, or ones the user gives.
- Walkthrough narration is an instruction the viewer can follow: name the thing on screen and what to do with it ("Click **Add skills**, above the message box."). One action per step. Use the UI's own labels exactly as they appear.
- Books: paraphrase, credit the author in the title scene, and keep quotes to one short sentence.
- Korean: write natural spoken Korean (해요체) for the narration. Korean text wraps at spaces, so keep the spacing (띄어쓰기) correct.

## Voices, music and sound

- Default `"voice": {"engine": "auto"}` is **offline only**: the **Supertonic 3** voice (natural English and Korean, 10 voices: `"speaker": "F1"`–`"F5"`, `"M1"`–`"M5"`), or the Piper/Mimic3 fallback. It never sends text anywhere, and it keeps one engine for the whole video: if that engine fails later, the build stops instead of switching voices. The log prints which engine was used.
- Korean narration can use digits, dates, units and acronyms as written (`3개`, `2026년`, `16GB`, `API`): for the offline voices they are spelled out in Hangul before speaking, and captions keep the original. Product names and other words the voice can't guess go in the storyboard's `"pronounce"` dictionary (`{"SamuGen": "사무젠"}`).
- Cloud voices (`elevenlabs`, `openai`, `google`) and `edge` send the narration text to that provider, so use one only when the user asks for it, by naming it (`"engine": "openai"`), never just because an API key is set. Don't use them for confidential documents unless the user agrees. Their own recordings also work (`"engine": "file"` plus a per-scene `audio`). See `references/voices.md`.
- `"music": "auto"` generates a soft lo-fi bed in code (no licence issues) and ducks it under the voice automatically. You can also pass a path to your own track, or `"none"`. The final mix is loudness-normalised to -16 LUFS.
- Sound effects: `"sfx": "pops"` (default) plays only a soft pop when icons and step numbers appear. Use `"none"` for silence.
- Pacing: there's about 1.2 s between scenes and 0.35 s between walkthrough steps. Use `hold` on a scene to give it more breathing room.

## Files

- `scripts/ingest.py`: PDF/PPTX → page images, text positions, outline; `scripts/find.py`: locate a label on a page; `scripts/source.py`: target lookup used by the build
- `scripts/build.py`: storyboard → video, subtitles, chapters, thumbnail, contact sheet
- `scripts/templates.py`: the scene layouts (landscape + portrait)
- `scripts/engine.py`: hand-drawn primitives, characters, text, camera, frame rendering
- `scripts/assets.py`: characters (Open Peeps → sketch style), icons, fonts, palette
- `scripts/tts.py`, `scripts/audio.py`: narration (6 engines), mouth timing, music, sound effects, mix
- `scripts/sources.json`: download sources in priority order (with checksums); `references/voices.md`: voice guide + sandbox notes
- `scripts/setup.py`: installs assets; `scripts/icons.py`: icon search
- `scripts/themes.py`: the 7 designs; `STYLE.md`: style rules; `references/`: schema + catalog; `examples/`: samples

## Troubleshooting

- `Voice ... missing`: run `setup.py --lang ko` (or `en`).
- `sherpa-onnx` 2.x installed: voices fail with "no frontend". Install `pip install "sherpa-onnx<2"` (setup.py does this).
- Voice download blocked (sandbox): see `references/voices.md`. The fix is a mirror (`setup.py --make-mirror` on a machine where downloads work, then `SKETCH_MIRROR=...`).
- `text '...' not found`: the label isn't in the page's text layer (it may be part of a picture, split differently, or outside the `crop`). Run `find.py` without `--crop`, try fewer words, or use a `box` read off the grid image.
- Scanned PDFs or image-only slides have no text layer: use `box` targets.
- Text too small or crowded: shorten it. Layouts shrink text to fit, so long text becomes small. Screens that are hard to read: crop tighter.
- To work fast on long videos, use `--scenes 3,4` to render only some scenes, and `--draft` for a half-resolution full preview.
- `node` errors when rendering characters: delete `$SKETCH_ASSETS/node/peeps.cjs` and re-run setup.
