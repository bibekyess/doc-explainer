"""Korean narration -> text the offline voices read correctly.

Only the spoken text changes; captions keep what the storyboard says.
  - numbers: Sino-Korean by default, native Korean before counters such as 개, 명, 시, 살
    (3개 -> 세 개, 25명 -> 스물다섯 명), digit grouping commas, decimals, ranges (3~5일)
  - dates and times: 2026-12-27, 2026.12.27, 14:30; 6월 -> 유월, 10월 -> 시월
  - units and symbols: %, km, GB, km/h, $, &, ...
  - Latin text: a few common words, then acronyms letter by letter (API -> 에이피아이)
  - the storyboard's "pronounce" dictionary is applied first, for any language
"""
import re

DIG = "영일이삼사오육칠팔구"
SMALL = ["", "십", "백", "천"]
BIG = ["", "만", "억", "조", "경"]

NATIVE_ONES = ["", "한", "두", "세", "네", "다섯", "여섯", "일곱", "여덟", "아홉"]
NATIVE_TENS = ["", "열", "스물", "서른", "마흔", "쉰", "예순", "일흔", "여든", "아흔"]

# counters read with native numbers (up to 99); longest first so 개월 wins over 개
NATIVE_COUNTERS = ["번째", "시간", "가지", "군데", "마리", "사람", "켤레", "개", "명", "시", "살", "권", "잔",
                   "장", "대", "벌", "척", "채", "통", "그루", "송이", "달", "배", "곳", "줄", "판", "병", "봉지"]
SINO_COUNTERS = ["개월", "주년", "년", "월", "일", "분", "초", "원", "번", "층", "호", "회", "주", "도", "점",
                 "위", "등", "세", "학년", "차", "퍼센트", "달러"]

UNITS = {  # longest first when matching
    "km/h": "킬로미터", "m/s": "미터", "kWh": "킬로와트시",
    "km": "킬로미터", "cm": "센티미터", "mm": "밀리미터", "m": "미터",
    "kg": "킬로그램", "mg": "밀리그램", "g": "그램",
    "ml": "밀리리터", "mL": "밀리리터", "L": "리터",
    "TB": "테라바이트", "GB": "기가바이트", "MB": "메가바이트", "KB": "킬로바이트", "kB": "킬로바이트",
    "GHz": "기가헤르츠", "MHz": "메가헤르츠", "Hz": "헤르츠", "kW": "킬로와트", "W": "와트",
    "ms": "밀리초", "s": "초", "h": "시간", "°C": "도", "℃": "도", "%": "퍼센트", "x": "배",
    "fps": "프레임", "px": "픽셀",
}
CURRENCY = {"$": "달러", "₩": "원", "€": "유로", "£": "파운드", "¥": "엔"}

LETTERS = {"A": "에이", "B": "비", "C": "씨", "D": "디", "E": "이", "F": "에프", "G": "지", "H": "에이치",
           "I": "아이", "J": "제이", "K": "케이", "L": "엘", "M": "엠", "N": "엔", "O": "오", "P": "피",
           "Q": "큐", "R": "알", "S": "에스", "T": "티", "U": "유", "V": "브이", "W": "더블유", "X": "엑스",
           "Y": "와이", "Z": "지"}

# product-style number+letter names, said in English
SPECIAL = {"2D": "투디", "3D": "쓰리디", "4K": "포케이", "8K": "에잇케이", "4G": "포지", "5G": "파이브지",
           "LTE": "엘티이", "B2B": "비투비", "B2C": "비투씨", "P2P": "피투피", "24/7": "이십사 시간 내내"}
EN_DIG = ["제로", "원", "투", "쓰리", "포", "파이브", "식스", "세븐", "에잇", "나인", "텐"]

# Latin words the voices get wrong; matched case-insensitively as whole words
WORDS = {
    "ai": "에이아이", "nasa": "나사", "jpeg": "제이펙", "jpg": "제이펙", "png": "피엔지", "gif": "지프",
    "wifi": "와이파이", "wi-fi": "와이파이", "app": "앱", "apps": "앱", "email": "이메일", "e-mail": "이메일",
    "web": "웹", "online": "온라인", "offline": "오프라인", "login": "로그인", "logout": "로그아웃",
    "server": "서버", "cloud": "클라우드", "data": "데이터", "database": "데이터베이스", "file": "파일",
    "chatgpt": "챗지피티", "openai": "오픈에이아이", "google": "구글", "microsoft": "마이크로소프트",
    "apple": "애플", "samsung": "삼성", "kakao": "카카오", "naver": "네이버", "youtube": "유튜브",
    "github": "깃허브", "git": "깃", "docker": "도커", "kubernetes": "쿠버네티스", "python": "파이썬",
    "java": "자바", "javascript": "자바스크립트", "react": "리액트", "linux": "리눅스", "windows": "윈도우",
    "excel": "엑셀", "word": "워드", "powerpoint": "파워포인트", "zoom": "줌", "slack": "슬랙",
    "claude": "클로드", "gemini": "제미나이", "llm": "엘엘엠", "gpu": "지피유", "cpu": "씨피유",
    "ok": "오케이", "okay": "오케이", "vs": "대", "etc": "등", "pro": "프로", "plus": "플러스", "max": "맥스",
    "covid": "코로나", "mini": "미니", "model": "모델", "agent": "에이전트", "prompt": "프롬프트", "token": "토큰",
}

def sino(n):
    """Integer -> Sino-Korean (12345 -> 만이천삼백사십오)."""
    n = int(n)
    if n == 0:
        return "영"
    out, g = "", 0
    while n:
        n, chunk = divmod(n, 10000)
        if chunk:
            s = ""
            for i in range(3, -1, -1):
                d = chunk // 10 ** i % 10
                if d:
                    s += ("" if d == 1 and i else DIG[d]) + SMALL[i]
            if g == 1 and chunk == 1:   # 10000 -> 만, not 일만
                s = ""
            out = s + BIG[g] + out
        g += 1
    return out


def native(n):
    """1-99 -> native Korean before a counter (3 -> 세, 20 -> 스무, 21 -> 스물한); else Sino."""
    n = int(n)
    if not 1 <= n <= 99:
        return sino(n)
    t, o = divmod(n, 10)
    if o == 0 and t == 2:
        return "스무"
    return NATIVE_TENS[t] + NATIVE_ONES[o]


def read_number(s):
    """'1,250,000' / '3.5' / '0.25' -> Sino reading."""
    s = s.replace(",", "")
    if "." in s:
        a, b = s.split(".", 1)
        return sino(a or 0) + " 점 " + "".join(DIG[int(d)] for d in b)
    return sino(s)


def month(n):
    return {6: "유", 10: "시"}.get(int(n), sino(n)) + "월"


def _counter(num, unit):
    """Number + following Korean counter word."""
    plain = num.replace(",", "")
    if unit == "번째":
        return ("첫" if plain == "1" else native(plain)) + " 번째"
    if unit == "월" and "." not in plain:
        return month(plain)
    if unit == "시" and "." not in plain and int(plain) > 12:   # 24-hour clock: 십삼 시
        return sino(plain) + " 시"
    if "." not in plain and unit in NATIVE_COUNTERS and 1 <= int(plain) <= 99:
        return native(plain) + " " + unit
    return read_number(num) + " " + unit


_NATIVE_RE = "|".join(sorted(NATIVE_COUNTERS + SINO_COUNTERS, key=len, reverse=True))
_UNIT_RE = "|".join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True))
_NUMG = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"


def _letters(w):
    return "".join(LETTERS.get(c, c) for c in w.upper())


def _latin(m):
    w = m.group(0)
    lw = w.lower()
    if lw in WORDS:
        return WORDS[lw]
    if w.isupper() and len(w) <= 6:
        return _letters(w)
    if re.fullmatch(r"[A-Z]{2,}s", w):   # APIs -> 에이피아이
        return _letters(w[:-1])
    return w                             # leave other English words to the voice


def apply_lexicon(text, lexicon):
    """User dictionary: {"SamuGen": "사무젠"}; whole words, longest first, case-sensitive."""
    for k in sorted(lexicon or {}, key=len, reverse=True):
        text = re.sub(r"(?<![A-Za-z0-9])" + re.escape(k) + r"(?![A-Za-z0-9])", lexicon[k], text)
    return text


def normalize(text, lexicon=None):
    t = apply_lexicon(str(text), lexicon)
    t = apply_lexicon(t, SPECIAL)
    # a model or version number after a Latin name is said in English: GPT-4 -> GPT 포
    t = re.sub(r"(?<=[A-Za-z])[- ]?(\d{1,2})(?!\d|[.,]\d|\s?%|\s?(?:" + _NATIVE_RE + r"))",
               lambda m: " " + (EN_DIG[int(m[1])] if int(m[1]) <= 10 else m[1]), t)
    # dates and times first, before their parts are read as plain numbers
    t = re.sub(r"(?<!\d)(\d{4})[-./](\d{1,2})[-./](\d{1,2})(?!\d)",
               lambda m: f"{sino(m[1])} 년 {month(m[2])} {sino(m[3])} 일", t)
    t = re.sub(r"(?<![\d:])(\d{1,2}):(\d{2})(?![\d:])",
               lambda m: f"{native(m[1]) if 1 <= int(m[1]) <= 12 else sino(m[1])} 시"
                         + (f" {sino(m[2])} 분" if int(m[2]) else ""), t)
    # currency prefix: $5 -> 오 달러
    t = re.sub(r"([$₩€£¥])\s?(" + _NUMG + r")",
               lambda m: f"{read_number(m[2])} {CURRENCY[m[1]]}", t)
    # ranges with a counter: 3~5일 -> 삼에서 오 일, 3~5개 -> 세 개에서 다섯 개
    t = re.sub(r"(" + _NUMG + r")\s?[~∼〜–-]\s?(" + _NUMG + r")\s?(" + _NATIVE_RE + r"|" + _UNIT_RE + r")",
               lambda m: _range(m[1], m[2], m[3]), t)
    t = re.sub(r"(" + _NUMG + r")\s?[~∼〜]\s?(" + _NUMG + r")",
               lambda m: f"{read_number(m[1])}에서 {read_number(m[2])}", t)
    # number + Latin/symbol unit (16GB, 120km/h, 3.5%, 25°C); a Latin unit must not run into a word
    t = re.sub(r"(" + _NUMG + r")\s?(" + _UNIT_RE + r")(?![A-Za-z])",
               lambda m: {"km/h": "시속 ", "m/s": "초속 "}.get(m[2], "") + f"{read_number(m[1])} {UNITS[m[2]]}", t)
    # number + Korean counter
    t = re.sub(r"(" + _NUMG + r")\s?(" + _NATIVE_RE + r")", lambda m: _counter(m[1], m[2]), t)
    # 1 before a unit word is silent: 1만 -> 만, 1천 -> 천 (1억 stays 일억)
    t = re.sub(r"(?<![\d.,])1(?=[십백천만](?!\d))", "", t)
    # fractions and remaining numbers
    t = re.sub(r"(?<![\d.])(\d+)/(\d+)(?![\d/])", lambda m: f"{sino(m[2])} 분의 {sino(m[1])}", t)
    t = re.sub(r"v(\d+(?:\.\d+)+)", lambda m: "버전 " + " 점 ".join(sino(p) for p in m[1].split(".")), t)
    t = re.sub(r"\d+(?:\.\d+){2,}", lambda m: " 점 ".join(sino(p) for p in m[0].split(".")), t)
    t = re.sub(_NUMG, lambda m: read_number(m[0]), t)
    # Latin words and acronyms (Wi-Fi, e-mail kept whole)
    t = re.sub(r"[A-Za-z]+(?:-[A-Za-z]+)?", _latin, t)
    # symbols
    t = t.replace("&", " 앤 ").replace("+", " 플러스 ").replace("→", ", ")
    t = re.sub(r"(?<=\S)/(?=\S)", " ", t)      # 입력/출력 -> 입력 출력
    return re.sub(r"\s+", " ", t).strip()


def _range(a, b, unit):
    if unit in UNITS:
        return f"{read_number(a)}에서 {read_number(b)} {UNITS[unit]}"
    if unit in NATIVE_COUNTERS:
        return f"{_counter(a, unit)}에서 {_counter(b, unit)}"
    return f"{read_number(a)}에서 {_counter(b, unit)}"
