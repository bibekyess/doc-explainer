"""Korean narration normalizer: run with `python3 tests/test_ko_norm.py` (or pytest)."""
import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "skills", "doc-explainer", "scripts"))
import ko_norm  # noqa: E402

CASES = [
    ("2026년 12월 27일에 발표했어요.", "이천이십육 년 십이월 이십칠 일에 발표했어요."),
    ("사과 3개와 학생 25명", "사과 세 개와 학생 스물다섯 명"),
    ("매출이 3.5% 늘었어요", "매출이 삼 점 오 퍼센트 늘었어요"),
    ("오후 3시 30분", "오후 세 시 삼십 분"),
    ("1,250,000원", "백이십오만 원"),
    ("API와 PDF를 AI로", "에이피아이와 피디에프를 에이아이로"),
    ("Docker로 실행", "도커로 실행"),
    ("16GB, 120km/h", "십육 기가바이트, 시속 백이십 킬로미터"),
    ("3~5일", "삼에서 오 일"),
    ("3-5개", "세 개에서 다섯 개"),
    ("1번째, 2번째", "첫 번째, 두 번째"),
    ("20개, 21개, 99명, 150개", "스무 개, 스물한 개, 아흔아홉 명, 백오십 개"),
    ("6월과 10월", "유월과 시월"),
    ("2026-06-01", "이천이십육 년 유월 일 일"),
    ("14:30, 9:05, 15시", "십사 시 삼십 분, 아홉 시 오 분, 십오 시"),
    ("$5와 €20", "오 달러와 이십 유로"),
    ("3억 5천만 원, 1만 명, 1억", "삼억 오천만 원, 만 명, 일억"),
    ("25°C, 1/2", "이십오 도, 이 분의 일"),
    ("v2.1.3", "버전 이 점 일 점 삼"),
    ("4K, 5G, GPT-4, A4", "포케이, 파이브지, 지피티 포, 에이 포"),
    ("APIs, Wi-Fi, R&D, C++", "에이피아이, 와이파이, 알 앤 디, 씨 플러스 플러스"),
    ("입력/출력", "입력 출력"),
    ("24시간, 3개월, 0.25초", "스물네 시간, 삼 개월, 영 점 이오 초"),
    ("그냥 한국어 문장이에요.", "그냥 한국어 문장이에요."),
]


def test_cases():
    bad = [(i, o, ko_norm.normalize(i)) for i, o in CASES if ko_norm.normalize(i) != o]
    assert not bad, "\n".join(f"{i!r}: want {o!r}, got {g!r}" for i, o, g in bad)


def test_lexicon():
    lex = {"SamuGen": "사무젠", "Gen": "젠"}
    assert ko_norm.normalize("SamuGen은 좋아요", lex) == "사무젠은 좋아요"     # longest key first
    assert ko_norm.apply_lexicon("SamuGenX", lex) == "SamuGenX"              # whole words only


def test_sino():
    assert [ko_norm.sino(n) for n in (0, 10, 11, 101, 10000, 12345, 100000000)] == \
        ["영", "십", "십일", "백일", "만", "만이천삼백사십오", "일억"]


if __name__ == "__main__":
    test_cases(); test_lexicon(); test_sino()
    print("ok")
