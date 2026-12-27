# doc-explainer

An agent skill that turns a topic, PDF or slide deck into a narrated, hand-drawn explainer video (MP4), in English or Korean. Everything renders offline on a CPU.

- **From a topic**: concept explainers, book summaries, how-tos, lists, comparisons, timelines, short dialogues.
- **From a document**: a step-by-step walkthrough that zooms into each page or screenshot and circles what the narrator is talking about.
- **Outputs**: `.mp4`, `.srt` subtitles, a thumbnail, and YouTube chapters. 16:9 by default, 9:16 for Shorts.

## Install

With the [skills CLI](https://github.com/vercel-labs/skills) (Node 22.20+), for Claude Code, Codex, Pi, Cursor and other agents:

```bash
npx skills add bibekyess/doc-explainer                    # interactive: pick agents and scope
npx skills add bibekyess/doc-explainer -g -a claude-code -y   # user-wide, for one agent
npx skills add bibekyess/doc-explainer@v0.2.0 -g -a pi --copy -y   # pinned, real files (Docker builds)
```

Or copy `skills/doc-explainer/` into your agent's skills folder (Claude Code: `~/.claude/skills/`), or build a single file with `tools/package.sh` and upload `dist/doc-explainer.skill`.

The first time it runs, the agent installs the assets (about 220 MB; needs `python3`, `ffmpeg`, `node`, `npm`):

```bash
python3 scripts/setup.py --lang en,ko
python3 scripts/setup.py --check
```

In a Docker image with pinned Python packages, use `setup.py --lang en,ko --no-pip`: it installs only the assets and fails on a missing package instead of pip-installing it.

## Use

Ask your agent, for example:

> Make a 1-minute explainer video on how vaccines work.
> Turn this user guide PDF into a Korean walkthrough video, 9:16.

The agent writes a `storyboard.json`, checks a preview contact sheet, and renders the video. To run the steps yourself:

```bash
python3 scripts/ingest.py guide.pdf --out SRC                    # documents only
python3 scripts/build.py storyboard.json --out OUT --check       # quick layout preview
python3 scripts/build.py storyboard.json --out OUT               # final video
```

How to write a storyboard: [SKILL.md](skills/doc-explainer/SKILL.md) and [the storyboard reference](skills/doc-explainer/references/storyboard-schema.md). There are examples in [examples/](skills/doc-explainer/examples/).

## Voices

By default it uses the offline Supertonic 3 voice (English and Korean, 10 speakers), and nothing leaves your machine. Cloud voices (ElevenLabs, OpenAI, Google) are used only when the storyboard names one; they send the narration text to that provider. See [voices.md](skills/doc-explainer/references/voices.md).

Korean numbers, dates, units and acronyms are spelled out in Hangul before the offline voice reads them; add your own words with `"pronounce"` in the storyboard. Tests: `python3 tests/test_ko_norm.py` and `python3 tests/test_skill_md.py`.

## Third-party assets

None of these are in this repo; `setup.py` downloads them:

| Asset | Licence |
|---|---|
| Open Peeps characters | CC0 |
| Tabler Icons | MIT |
| Handwriting fonts (Google Fonts) | SIL OFL |
| Supertonic 3, Piper and Mimic3 voices | See each model card |

The videos you make contain the voice's audio, so check that voice's licence before using a video commercially. The Korean fallback voice (Mimic3 `kss`) is trained on the KSS dataset, which is believed to be non-commercial.

## Licence

MIT, for the code in this repo.
