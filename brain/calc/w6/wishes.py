"""What a turn tells about the one who says it: a standing wish, or a change.

    wishes("I prefer trains over planes.")            True    also "Always ... when I ask about ...", "I can't stand ...", "my go-to"
    changes("They moved the call to 10 AM instead.")  True

Rules only, read off the sentence. A turn wishes when one of its sentences does, a question may be one: "I prefer short trips,
any ideas?" states a wish and asks for ideas in one sentence.
"""

import re

_I = re.IGNORECASE
_HOW = r"(?:really\s+|absolutely\s+|definitely\s+|just\s+|always\s+|usually\s+|generally\s+|personally\s+|honestly\s+|also\s+|still\s+|much\s+|much\s+do\s+|do\s+|tend\s+to\s+)*"
_WISH = re.compile(
    rf"\bi\s+{_HOW}(?:prefer|like|love|enjoy|hate|dislike|avoid|prioriti[sz]e|value|believe|favou?r|stick\s+(?:to|with)|swear\s+by|insist|need\s+my)\b|"
    rf"\bi(?:['\u2019]d|\s+would)\s+(?:much\s+)?rather\b|\bi\s+{_HOW}(?:can(?:['\u2019]t|not)|could\s+never|don['\u2019]t|do\s+not|never)\s+"
    r"(?:really\s+)?(?:stand|bear|like|want|enjoy|eat|drink|handle|tolerate|care\s+for|do\s+well)\b|"
    r"\bi(?:['\u2019]m|\s+am)\s+(?:not\s+)?(?:a\s+(?:huge\s+|big\s+)?(?:fan|believer)|allergic|vegan|vegetarian|intolerant|committed\s+to|passionate|"
    r"into|obsessed|partial\s+to|sensitive\s+to|scared\s+of|afraid\s+of)\b|\bi['\u2019]?ve\s+(?:always\s+|decided|found\s+(?:that|the))\b|"
    r"\bmy\s+(?:\w+\s+){0,2}(?:go-to|favou?rite|preference|preferred|style|rule|habit|ideal)\b|\bpreference\s+for\b|\bnon-negotiable\b|"
    r"\b(?:always|never)\s+(?:\w+\s+){1,12}?(?:when(?:ever)?|if)\s+i\s+(?:ask|mention|talk)\b|\bwhen(?:ever)?\s+i\s+ask\b|\bfrom\s+now\s+on\b|"
    r"^\s*(?:always|never)\b", _I | re.MULTILINE)
_KO_WISH = re.compile(r"좋아(?:해|하|함)|싫(?:어|다|은)|선호|편이(?:야|에요|다)|즐겨|못\s*(?:먹|마시|참)|안\s*(?:먹|마셔)|알레르기|항상|언제나|절대|앞으로(?:는|도)?\s|취향|습관")
_CHANGE = re.compile(
    r"\b(?:now|currently|these\s+days|lately|recently|as\s+of|instead|no\s+longer|any\s*more|not\s+any\s*more|actually|turns\s+out|correction)\b|"
    r"\b(?:chang|switch|mov|updat|upgrad|replac|reschedul|postpon|push|bump|increas|decreas|reduc|rais|extend|improv|revis|adjust|cancel|quit|"
    r"drop|expand|shift|swap)\w*\b|\bjust\s+(?:got|heard|received|started|finished|found|bought|moved|had|been)\b|\bnew\b|\blatest\b", _I)
_KO_CHANGE = re.compile(r"바[꾸꿨뀌뀐]|변경|옮[기겼긴]|이제|요즘|최근|새로|대신|더\s*이상|그만[뒀두]|미뤄|늘[렸었]|줄[였었]")


def wishes(text):
    return bool(_WISH.search(text) or _KO_WISH.search(text))


def changes(text):
    return bool(_CHANGE.search(text) or _KO_CHANGE.search(text))
