# storyboard.json reference

One JSON file describes the whole video. Each scene has a **template**, its **content** and a **narration** (spoken text). Scene length comes from the narration: the visuals in a scene appear one by one while it's being spoken.

## Top level

| key | default | notes |
|---|---|---|
| `title` | — | used for the output file name |
| `lang` | `"en"` | `"en"` or `"ko"` (sets fonts, the default voice and UI words) |
| `theme` | `"auto"` | the design: one of the themes below, or `"auto"` (picks by topic keywords in the title and narration, and avoids the last 2 themes used on this machine). The pick is remembered per title, so checks and re-renders keep the same design; set a theme name to change it. `--theme` overrides it. |
| `format` | `"landscape"` | `"landscape"` 1920×1080 (YouTube) or `"portrait"` 1080×1920 (Shorts/Reels). `--format` overrides it. |
| `voice` | `{"engine":"auto"}` | see **Voices** below and `references/voices.md` |
| `pronounce` | — | how the voice says words it gets wrong: `{"SamuGen": "사무젠", "Qwen": "큐웬"}` (whole words; captions keep the original). Any language and engine. |
| `music` | `"auto"` | `"auto"` = generated lo-fi bed (free, no licence), `"none"`, or a path to your own audio file (relative to the storyboard) |
| `music_mood` | `"warm"` | `"warm"`, `"calm"` or `"bright"` |
| `sfx` | `"pops"` | `"pops"` = a soft pop when icons appear (default), `"none"` = no sound effects, `"all"` = also pencil-scribble and tick sounds (not recommended; it competes with the voice) |
| `source` | — | path to the `manifest.json` written by `scripts/ingest.py` (relative to the storyboard file). Needed for `walkthrough` scenes that use `page`. |
| `cast` | `{}` | characters by id, e.g. `{"min": {"hair": "ShortTwo"}}` (see catalog.md). **Leave `cloth` out** so the theme colours the clothes; set it only to force a colour. The order matters: the first character stands on the left in dialogues and gets the theme's first clothing colour. |
| `scenes` | — | list of scenes |

## Themes

| theme | look | fonts EN / KO | highlight style |
|---|---|---|---|
| `notebook` | Grid notebook paper, black pencil, yellow highlighter. Friendly and neutral. | PatrickHand / Gaegu | marker |
| `chalkboard` | Green classroom chalkboard, white chalk, pastel chalk accents. Lessons and science. | GochiHand / GamjaFlower | color |
| `blueprint` | Engineering blueprint: blue sheet, white technical lines, yellow callouts. Tech and systems. | ArchitectsDaughter / PoorStory | color |
| `kraft` | Brown kraft paper, dark-brown ink, red-orange marker. Warm storytelling, money and life lessons. | Kalam / YeonSung | marker |
| `ruled` | Lined school notebook with a red margin, blue pen ink, yellow highlighter. Study notes. | IndieFlower / NanumPenScript | marker |
| `pastel` | Cream dotted journal, plum ink, pink and mint accents. Wellbeing, psychology, relationships. | Caveat / HiMelody | marker |
| `midnight` | Deep navy with a soft glow, off-white ink, neon yellow and cyan. Future, AI, markets. | Kalam / Gaegu | color |

`marker` themes put a highlighter swipe behind the words. `color` themes (dark backgrounds) recolour the highlighted words with a wavy underline. Each theme also sets the music mood.

## Keys every scene can use

| key | notes |
|---|---|
| `template` | one of the templates below |
| `narration` | spoken text. **Use about 30 words or fewer in English, or about 70 characters or fewer in Korean.** It also becomes the subtitle. |
| `highlight` | list of phrases to mark with a yellow highlighter. Each phrase **must appear word for word in the text shown on screen** (bubble, items, heading). |
| `hold` | extra seconds to stay on the scene after the narration ends |
| `min_dur` | minimum scene length (default 3 s) |
| `captions` | `false` hides the subtitles for this scene |
| `audio` | path to a recorded voice line for this scene, relative to the storyboard (instead of TTS). In a `walkthrough` it voices the intro `narration`; each step can have its own `audio`. |
| `camera` | `{"zoom": 1.035, "focus": [0.5, 0.42]}` sets a slow push-in. Use `{"zoom": 1.0}` for a static shot. |

Characters in any template: `pose` and `mood` take one name, or a per-character dict such as `{"min": "explain", "mom": "coffee"}`.

## Templates

### `title`: opening card
`title`, `subtitle`, `icon`, `characters` (list of up to 2 cast ids), `pose`, `mood`

### `dialogue`: one character speaks to another (the core "explain by example" scene)
`speaker`, `listener` (cast ids), `bubble` (the line shown in the speech bubble; defaults to the narration),
`bubble_kind` (`speech` | `thought`), `mood` (`{"min":"excited","mom":"happy"}`), `pose` (`{"min":"explain"}`),
`reaction` (an icon in a small bubble over the listener, e.g. `thumb-down`, `heart`, `question-mark`), `reaction_color`,
`icon` (floats between them), `heading` (portrait only, shown at the top).
The speaker's mouth moves with the voice.

### `idea`: a presenter and one key idea
`character`, `pose`, `mood`, `heading`, and either `points` (up to 4 short lines) or `icon` + `text` (one big icon and a sentence), `marker` (`arrow` | `dot` | `check` | `number`), `talk` (default true).

### `list`: heading and items
`heading`, `items` (3–5 short lines), `marker` (`number` | `check` | `dot` | `arrow` | `cross`), optional `character`, `pose`, `mood`.

### `recap`: closing list
Same as `list`, but the heading defaults to "Key takeaways" / "핵심 정리" and the marker defaults to `check`.

### `compare`: two columns (bad vs good, before vs after, A vs B)
`heading`, `left`: `{title, icon, items}`, `right`: `{title, icon, items}`, `mode`: `bad_good` (red ✗ on the left, green ✓ on the right; the default) or `plain`.
Use 2–3 items per side.

### `flow`: step-by-step process
`heading`, `steps`: `[{label, icon}]`, with 2–5 steps (horizontal in landscape, vertical in portrait).

### `timeline`
`heading`, `events`: `[{date, label, icon?}]`, with 2–5 events.

### `stat`: one big number that counts up
`value` (e.g. `"72%"`, `"$1.2M"`, `"10x"`, `"2,000"`), `label`, `icon`, optional `character`, `color`.
Use **only numbers from the source material**. Never make up statistics.

### `bars`: simple bar chart
`heading`, `bars`: `[{label, value, color?}]` with 2–6 bars, `unit` (e.g. `"%"`, `" mg"`).

### `quote`: short quote or key sentence
`quote` (keep it short: one sentence; quote books sparingly), `by`, optional `character`.

### `map`: concept map
`center`, `branches`: `[{label, icon?}]` with 3–6 branches.

### `image`: show the user's own image (product screenshot, a chart they own)
`image` (file path), `heading`, `text`. Don't use images you don't have rights to. For pointing at parts of a screenshot, use `walkthrough` instead.

### `walkthrough`: zoom into a screen and point at things, step by step
The core scene for tutorials made from a guide, deck or screenshots.

| key | notes |
|---|---|
| `page` | page number from the ingested document (needs top-level `source`), **or** |
| `image` | path to a screenshot (relative to the storyboard) |
| `crop` | `[x, y, w, h]` fractions of the page/image to show. Crop to the screen that matters so its text is readable; leave a little margin around every target. Default: the whole page. |
| `heading` | optional short title at the top (shrinks the screen area a little) |
| `narration` | optional intro line, spoken while the whole screen is shown |
| `steps` | list of steps, in the order the viewer should look (below) |
| `character`, `pose`, `mood` | optional small presenter at the bottom right (landscape) |
| `hold` | seconds to stay at the end; the camera zooms back out to the whole screen |

Each step:

| key | default | notes |
|---|---|---|
| `target` | — | `{"text": "Add skills", "nth": 1}` (a label on the page; needs `page`) or `{"box": [x, y, w, h]}` (page fractions with `page`, image fractions with `image`). `nth` counts matches **inside the crop**, in the order `find.py ... --crop` prints them; use the same crop in both. |
| `narration` | — | what to say during this step (one action, ≤ 30 words). The camera moves at the start of the step and holds while it's spoken. |
| `label` | — | short on-screen caption, top-left, shown during the step ("Click Add skills") |
| `mark` | `circle` | `circle`, `box`, `underline`, `arrow`, `spotlight` (dims everything else; good for panels), `none` |
| `zoom` | `auto` | `auto` frames the target at about 38% of the screen (max 2.6×); a number; or `false` to show the whole screen (use for big panels and overviews) |
| `color` | `red` | mark colour |
| `audio` | — | a recorded line for this step (relative to the storyboard) instead of TTS; keep `narration` for the subtitle |

Each step's narration is voiced separately, so the zoom and the mark land exactly when the step is spoken. A step number badge appears next to each mark; earlier marks dim when the next step starts. The contact sheet shows one frame per step: check that each mark is on its target.

### `prompt`: an example request typed into a chat box
`prompt` (the text typed in), optional `reply` (a short answer shown below it), `heading` (default "Try saying" / "이렇게 말해 보세요"), optional `character`, `pose`, `mood`. Use it for "try saying" examples in AI-product guides.

### `chapter`: chapter card
`number` (e.g. `"01"`), `title`, optional `subtitle`, `icon`. Chapter scenes also produce `NAME_chapters.txt` (YouTube timestamps). Keep their narration to one short sentence.

## Voices

`"voice": {"engine": "auto"}` (default) uses the offline **Supertonic 3** voice (natural English and Korean), or the offline fallback, and keeps one engine for the whole video. Cloud voices are used only when named, e.g. `{"engine": "openai"}`. Common settings:

```json
"voice": {"engine": "auto", "speaker": "F1", "speed": 1.0}
```
`speaker` is F1–F5 or M1–M5 (Supertonic). A scene can add its own `"voice": {...}`, which is merged on top. In Korean, the offline voices get numbers, dates, units and acronyms spelled out in Hangul (`3개` → 세 개, `16GB` → 십육 기가바이트, `API` → 에이피아이); captions keep the original text. `"normalize": false` in `voice` turns that off. **Full guide, quality ranking, cloud engines and install troubleshooting: `references/voices.md`.**

## Writing a good storyboard

**Tutorials from a document:** `title` → a short *why* (`dialogue`/`idea`) → per chapter: `chapter`, then one `walkthrough` per screen (2–4 steps each), a `prompt` for an example request where it fits, an occasional `list`/`compare`/`flow` to sum up → `recap`. Narrate actions with the UI's own labels. See `examples/tutorial-en.json`.


- **One idea per scene.** A 5-minute video is about 25–35 scenes.
- Mix templates. Use a `dialogue` to *show* an idea, then `idea`/`list`/`compare` to *name* it, then move on. Avoid more than two of the same template in a row.
- Text on screen is shorter than the narration. Bubbles should be 4–14 words and list items 2–7 words.
- Keep the same cast and the same `cloth` colours across the whole video so characters stay recognisable.
- In `dialogue`, give the **speaker** the expressive mood (excited, worried, angry...) and keep the **listener** `calm` or `happy`. A listener holding a big grin or a frown for the whole scene looks odd.
- Book summaries: paraphrase the ideas in your own words. Use at most a handful of short quotes, and credit the author in the title scene.
