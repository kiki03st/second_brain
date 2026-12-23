"""The blank of a question: a "how many" needs a number, a "when" a time, and one the question has not
given itself. A text that matches every word and holds nothing to put in the blank is no answer."""

import re

NUMBER, TIME = "number", "time"

_AMOUNT = frozenset("""수 개수 횟수 건수 인원 인원수 숫자 가격 금액 비용 요금 총액 예산 사업비 값 비율 비중 확률 률 율
점수 나이 규모 면적 길이 높이 너비 폭 무게 거리 온도 속도 시급 월급 연봉 액수 순위 량""".split())
_MOMENT = frozenset("날 날짜 일자 때 시점 시기 해 연도 년도 시각 요일 세기 마감일 종료일 기간".split())
_CLOCK = frozenset("시 월 년 년도 연도 일 요일 세기".split())
_UNIT = frozenset("년 월 일 시 분 초 세기 년대 년도 연도 개월 주 주일 시간 요일 분기".split())
_SPAN = frozenset("동안 간 전".split())
_COUNT = frozenset("""한 두 세 네 석 넉 서 너 다섯 여섯 일곱 여덟 아홉 열 열한 열두 스무 서른 마흔 쉰 예순 일흔 여든 아흔
백 천 만 억 조 여러 반""".split())
_DAY = frozenset("""오전 오후 새벽 아침 점심 저녁 밤 정오 자정 어제 오늘 내일 모레 그제 그저께 작년 올해 내년 지난해 지난달 이달
다음 봄 여름 가을 겨울 상반기 하반기 초 말 당일""".split())
_ASKING = frozenset("언제 며칠 몇 얼마 누구 누 어디 무엇 뭐 무슨 어느 어떤 어떻 어떠 왜".split())
_I = re.IGNORECASE
_EN_NUMBER = re.compile(r"\bhow\s+(?:many|much|old|long|often|far|tall|big)\b|"
                        r"\bwhat\s+(?:percentage|number|amount|price)\b", _I)
_EN_TIME = re.compile(r"\bwhen\b|\b(?:what|which)\s+(?:time|date|day|month|year|season|week)\b", _I)
_EN_COUNT = re.compile(r"\d+(?:[.,]\d+)*|\b(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|"
                       r"fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|"
                       r"eighty|ninety|hundred|thousand|million|billion|dozen|couple|several|once|twice|half)\b", _I)
_EN_WHEN = re.compile(r"\b(?:january|february|march|april|june|july|august|september|october|november|december|"
                      r"mondays?|tuesdays?|wednesdays?|thursdays?|fridays?|saturdays?|sundays?|yesterday|today|"
                      r"tonight|tomorrow|ago|(?:last|next|this)\s+(?:night|week|weekend|month|year|summer|winter|spring|"
                      r"fall|autumn)|(?:19|20)\d\d|\d{1,2}(?::\d\d)?\s*(?:am|pm|a\.m\.|p\.m\.))\b", _I)


def asked(text, morphs):
    """What the question asks for: NUMBER, TIME or None. `morphs`: (form, tag, start, length)."""
    forms = [m[0] for m in morphs]
    for k, form in enumerate(forms):
        after = forms[k + 1:k + 3] + ["", ""]
        if form in ("언제", "며칠"):
            return TIME
        if form == "얼마":
            return NUMBER
        if form == "몇":
            return TIME if after[0] in _CLOCK and after[1] not in _SPAN else NUMBER
    if any(form in _ASKING for form in forms):
        return None
    if _EN_NUMBER.search(text):
        return NUMBER
    if _EN_TIME.search(text):
        return TIME
    closing = [m[0] for m in morphs if m[1][0] == "N" or m[1] == "XSN"]
    return NUMBER if closing and closing[-1] in _AMOUNT else TIME if closing and closing[-1] in _MOMENT else None


def unit(morphs):
    """The word a "몇" counts ("몇 명" -> "명"), or None."""
    for m, nxt in zip(morphs, morphs[1:]):
        if m[0] == "몇" and (nxt[1].startswith("NN") or nxt[1] in ("SW", "SL")):
            return nxt[0].lower()
    return None


def fillers(text, morphs, kind):
    """[(start, words, unit)]: every place of a text that could fill a blank of `kind`, the words it is made
    of and the word it counts ("" when it counts none)."""
    out = []
    for k, (form, tag, start, _) in enumerate(morphs):
        nxt = morphs[k + 1] if k + 1 < len(morphs) else ("", "", 0, 0)
        count = tag in ("SN", "NR") or (form in _COUNT and tag == "MM" and nxt[1].startswith("NN"))
        if kind == NUMBER and count:
            out.append((start, frozenset((form,)), nxt[0].lower()))
        elif kind == TIME and (count and nxt[0] in _UNIT or form.endswith("요일") or (form in _DAY and tag[0] in "NM")):
            out.append((start, frozenset((form, nxt[0]) if count else (form,)), nxt[0].lower() if count else ""))
    for m in (_EN_COUNT if kind == NUMBER else _EN_WHEN).finditer(text):
        out.append((m.start(), frozenset((m.group().lower(),)), ""))
    return sorted(out, key=lambda x: x[0])
