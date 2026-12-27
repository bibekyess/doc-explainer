# Style system

Every video shares the same *grammar* (hand-drawn lines, things drawn on, one highlight per scene), but the *look* comes from a **theme** in `scripts/themes.py`. That keeps a channel varied: different books get different designs.

## What a theme controls

| part | examples |
|---|---|
| background | grid paper, chalkboard with eraser smudges, blueprint grid, kraft fibres, ruled lines with a red margin, dotted journal, navy with a glow |
| ink | black pencil, white chalk, blueprint white, brown ink, blue pen, plum, off-white |
| accent palette | highlight colour + red/green/blue roles used for bad/good marks, charts and icons |
| fonts | a handwriting font for English and one for Korean, with per-font size and letter-spacing correction |
| highlight style | `marker` (a highlighter swipe behind the words) or `color` (coloured words + wavy underline, for dark backgrounds) |
| characters | skin, hair and outline colours are recoloured to the theme (chalk-outline people on the chalkboard, blue-pen people in the ruled notebook); clothing comes from the theme's 5-colour palette |
| music | mood of the generated music (warm / calm / bright) |

## The 7 themes

`notebook`, `chalkboard`, `blueprint`, `kraft`, `ruled`, `pastel`, `midnight`. See `references/storyboard-schema.md` for what each one is for.

To add a theme, copy an entry in `THEMES`, change the colours, pattern (`grid`, `dots`, `dots_glow`, `ruled`, `blueprint`, `fiber`, `chalk`) and fonts (any font listed in `FONT_METRICS`; add new fonts to setup.py), and add keywords so `auto` can pick it.

## Rules that apply to every theme

- The picture is mostly ink on the background. Colour has a job (highlighting, bad vs good, data), and there's one highlight per scene.
- Everything is drawn on, never just faded in: characters sketch in (outline, then fill), bubbles trace their outline, words type in, highlights wipe in, and icons pop.
- The camera makes a slow 3.5% push-in. Between scenes, the old scene fades to the blank background (0.3 s), then the next scene draws in. Nothing overlaps.
- Pacing: about 1.2 s of quiet between narrations.
- Characters breathe, blink, and only the mouth moves while talking.
- Sound: voice, a soft music bed (ducked under the voice), and a quiet pop when icons appear.
- Landscape content stays above y=940; portrait content stays above y=1620, with subtitles in the 1640–1870 band.
