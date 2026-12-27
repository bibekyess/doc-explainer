"""Design themes. A theme sets the background, ink, palette, fonts, highlight style,
character colours and music mood, so different videos look different.

storyboard: "theme": "<name>" or "auto" (default; picks by topic and avoids the last 2 used;
build.py remembers the pick per storyboard title, so re-renders keep the same design).
"""
import re

THEMES = {
    "notebook": {
        "desc": "Grid notebook paper, black pencil, yellow highlighter. Friendly and neutral.",
        "bg": {"base": (236, 236, 232), "pattern": "grid", "step": 44, "line": 0.94},
        "ink": (28, 28, 30), "skin": (255, 255, 255), "hair": (26, 26, 28), "hair_hi": (92, 92, 96),
        "cloths": ["#a8bccf", "#c9b8a6", "#b9c7b0", "#d6b4b4", "#c4bdd8"],
        "pal": {"yellow": (238, 198, 44), "red": (200, 72, 56), "green": (60, 140, 92), "blue": (59, 110, 168),
                "grey": (120, 120, 124), "bubble": (255, 255, 255), "on_accent": (28, 28, 30)},
        "highlight": "marker",
        "fonts": {"en": "PatrickHand-Regular.ttf", "ko": "Gaegu-Bold.ttf"},
        "music": "warm",
        "keywords": ["business", "startup", "customer", "product", "idea", "marketing", "sales", "team",
                     "고객", "창업", "스타트업", "마케팅", "아이디어"],
    },
    "chalkboard": {
        "desc": "Green classroom chalkboard, white chalk, pastel chalk accents. Lessons and science.",
        "bg": {"base": (44, 62, 54), "pattern": "chalk"},
        "ink": (236, 236, 226), "skin": (56, 76, 67), "hair": (196, 198, 190), "hair_hi": (120, 132, 124),
        "cloths": ["#7f9fb8", "#b99a7f", "#8fb08f", "#b88f9f", "#a39bc4"],
        "pal": {"yellow": (246, 222, 120), "red": (240, 140, 130), "green": (150, 220, 160), "blue": (140, 190, 240),
                "grey": (170, 180, 172), "bubble": (60, 82, 72), "on_accent": (36, 50, 44)},
        "highlight": "color",
        "fonts": {"en": "GochiHand-Regular.ttf", "ko": "GamjaFlower-Regular.ttf"},
        "music": "calm",
        "keywords": ["science", "math", "physics", "chemistry", "biology", "lesson", "learn", "history",
                     "school", "theory", "how does", "과학", "수학", "역사", "원리", "수업", "공부"],
    },
    "blueprint": {
        "desc": "Engineering blueprint: blue sheet, white technical lines, yellow callouts. Tech and systems.",
        "bg": {"base": (32, 78, 140), "pattern": "blueprint", "step": 24},
        "ink": (240, 246, 255), "skin": (44, 92, 156), "hair": (214, 226, 244), "hair_hi": (110, 150, 205),
        "cloths": ["#7fa7d9", "#9fc0e8", "#6f93c6", "#a9b9d6", "#8db3c9"],
        "pal": {"yellow": (255, 214, 92), "red": (255, 150, 140), "green": (150, 230, 190), "blue": (170, 210, 255),
                "grey": (175, 198, 228), "bubble": (42, 92, 160), "on_accent": (24, 52, 96)},
        "highlight": "color",
        "fonts": {"en": "ArchitectsDaughter-Regular.ttf", "ko": "PoorStory-Regular.ttf"},
        "music": "bright",
        "keywords": ["tech", "software", "engineering", "system", "architecture", "data", "code", "build",
                     "framework", "process", "strategy", "model", "기술", "개발", "시스템", "설계", "전략"],
    },
    "kraft": {
        "desc": "Brown kraft paper, dark-brown ink, red-orange marker. Warm storytelling, money and life lessons.",
        "bg": {"base": (214, 190, 152), "pattern": "fiber"},
        "ink": (52, 36, 26), "skin": (240, 226, 204), "hair": (52, 36, 26), "hair_hi": (120, 96, 76),
        "cloths": ["#b77b5a", "#7d8f6a", "#c99f5f", "#8f6f8f", "#6f8fa0"],
        "pal": {"yellow": (232, 120, 64), "red": (178, 52, 40), "green": (70, 120, 64), "blue": (52, 92, 130),
                "grey": (120, 96, 76), "bubble": (246, 236, 216), "on_accent": (52, 36, 26)},
        "highlight": "marker",
        "fonts": {"en": "Kalam-Bold.ttf", "ko": "YeonSung-Regular.ttf"},
        "music": "warm",
        "keywords": ["money", "finance", "wealth", "rich", "poor", "habit", "life", "story", "wisdom",
                     "philosophy", "classic", "invest", "돈", "부자", "가난", "재테크", "습관", "인생", "이야기"],
    },
    "ruled": {
        "desc": "Lined school notebook with a red margin, blue pen ink, yellow highlighter. Study notes.",
        "bg": {"base": (250, 249, 244), "pattern": "ruled", "step": 58},
        "ink": (30, 56, 128), "skin": (255, 255, 255), "hair": (30, 56, 128), "hair_hi": (120, 140, 196),
        "cloths": ["#b8c8ea", "#f0c8b4", "#c4e0c8", "#f2d98c", "#d9c4ec"],
        "pal": {"yellow": (250, 226, 80), "red": (214, 60, 70), "green": (40, 140, 90), "blue": (30, 56, 128),
                "grey": (110, 120, 150), "bubble": (255, 255, 255), "on_accent": (30, 56, 128)},
        "highlight": "marker",
        "fonts": {"en": "IndieFlower-Regular.ttf", "ko": "NanumPenScript-Regular.ttf"},
        "music": "calm",
        "keywords": ["study", "productivity", "notes", "exam", "focus", "time", "learning", "memory",
                     "habits", "self-help", "공부", "시험", "생산성", "집중", "시간", "기억"],
    },
    "pastel": {
        "desc": "Cream dotted journal, plum ink, pink and mint accents. Wellbeing, psychology, relationships.",
        "bg": {"base": (250, 243, 234), "pattern": "dots", "step": 40},
        "ink": (62, 40, 66), "skin": (255, 252, 248), "hair": (62, 40, 66), "hair_hi": (150, 120, 150),
        "cloths": ["#f2b8c6", "#a8dcc8", "#f6d6a0", "#c6b8ee", "#a8cfe8"],
        "pal": {"yellow": (255, 182, 196), "red": (226, 96, 120), "green": (88, 176, 140), "blue": (110, 140, 210),
                "grey": (150, 128, 150), "bubble": (255, 255, 255), "on_accent": (62, 40, 66)},
        "highlight": "marker",
        "fonts": {"en": "Caveat-Variable.ttf", "ko": "HiMelody-Regular.ttf"},
        "music": "bright",
        "keywords": ["health", "wellness", "mind", "psychology", "relationship", "love", "happiness",
                     "mindful", "sleep", "emotion", "parenting", "건강", "심리", "관계", "행복", "마음", "감정"],
    },
    "midnight": {
        "desc": "Deep navy with a soft glow, off-white ink, neon yellow and cyan. Future, AI, markets.",
        "bg": {"base": (20, 26, 46), "pattern": "dots_glow", "step": 36},
        "ink": (236, 238, 246), "skin": (34, 42, 70), "hair": (210, 214, 230), "hair_hi": (110, 120, 160),
        "cloths": ["#5f7fd0", "#d06f9f", "#4fb0a8", "#9f7fe0", "#d0a05f"],
        "pal": {"yellow": (250, 230, 90), "red": (255, 110, 130), "green": (90, 230, 170), "blue": (100, 200, 255),
                "grey": (150, 158, 190), "bubble": (34, 44, 76), "on_accent": (20, 26, 46)},
        "highlight": "color",
        "fonts": {"en": "Kalam-Regular.ttf", "ko": "Gaegu-Bold.ttf"},
        "music": "calm",
        "keywords": ["ai", "future", "crypto", "market", "trend", "space", "innovation", "robot",
                     "economy", "인공지능", "미래", "경제", "투자", "시장", "트렌드"],
    },
}

# per-font size scale (relative x-height) and letter-spacing (em)
FONT_METRICS = {
    "PatrickHand-Regular.ttf": (1.0, 0.0), "Caveat-Variable.ttf": (1.22, 0.0), "Kalam-Bold.ttf": (0.86, 0.0),
    "Kalam-Regular.ttf": (0.9, 0.0), "ArchitectsDaughter-Regular.ttf": (0.84, 0.0),
    "GochiHand-Regular.ttf": (0.98, 0.0), "IndieFlower-Regular.ttf": (0.98, 0.0),
    "Gaegu-Bold.ttf": (1.1, -0.07), "NanumPenScript-Regular.ttf": (1.32, -0.02), "HiMelody-Regular.ttf": (1.2, -0.02),
    "GamjaFlower-Regular.ttf": (1.08, -0.02), "PoorStory-Regular.ttf": (1.02, -0.02), "YeonSung-Regular.ttf": (1.0, -0.02),
}
FONT_FILES = sorted(FONT_METRICS)
DEFAULT = "notebook"


def _kw_count(blob, k):
    """Count whole-word uses of keyword k, so "ai" doesn't match inside "explain".
    English keywords may take a plural ending; Korean ones may take a particle ("과학은")."""
    if k.isascii():
        pat = r"(?<!\w)" + re.escape(k) + r"(?:s|es)?(?!\w)"
    else:
        pat = r"(?<!\w)" + re.escape(k)
    return len(re.findall(pat, blob))


def pick(title, text, recent):
    """Choose a theme for a topic: keyword score, skipping the most recently used themes."""
    blob = f"{title} {text}".lower()
    scores = {n: sum(_kw_count(blob, k) for k in t["keywords"]) for n, t in THEMES.items()}
    avoid = set(recent[-2:])
    cands = [n for n in THEMES if n not in avoid] or list(THEMES)
    best = max(scores[n] for n in cands)
    top = [n for n in cands if scores[n] == best]
    h = sum(map(ord, title or "x"))
    return top[h % len(top)]
