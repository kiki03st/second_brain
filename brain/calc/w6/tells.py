"""Which sentences of a turn tell something about the one who says them?

"I'm training for a 10K. Can you suggest a plan?" tells one thing and asks another. A telling sentence speaks in the
first person, is no question and no request. In Korean the first person is usually left out, so there every
sentence that neither asks nor requests counts.
"""

import re

_I = re.IGNORECASE
_FIRST = re.compile(r"\b(?:i|i['\u2019](?:m|ve|d|ll)|me|my|mine|myself|we|we['\u2019](?:re|ve|d|ll)|us|our|ours)\b", _I)
_REQUEST = re.compile(r"\b(?:can|could|would|will)\s+you\b|\bplease\b|\bhelp\s+me\b|\blet\s+me\s+know\b|\btell\s+me\b|\bgive\s+me\b|\bshow\s+me\b|"
                      r"\bdo\s+you\s+(?:have|know|think)\b|\bany\s+(?:suggestions?|recommendations?|ideas?|advice|tips)\b|"
                      r"\bi\s+was\s+wondering\b|\bi['\u2019]d\s+(?:love|like|appreciate)\s+(?:some|to\s+hear|to\s+know|your|any)\b", _I)
_KO_REQUEST = re.compile(r"(?:줘|줄래|주세요|주실래요|줄\s*수\s*있|부탁|알려|추천해|해\s*봐)\S*\s*[.!~]*\s*$")
_END = re.compile(r"(?<=[.!?\uff1f\u3002])\s+|\n+")
_TRAILING = " \t\r\n\"'\u201d\u2019)]*"


def sentences(text):
    """[(from, to)] of the sentences; a line break ends one too."""
    cuts = [0, *(m.end() for m in _END.finditer(text)), len(text)]
    return [(a, b) for a, b in zip(cuts, cuts[1:]) if text[a:b].strip()]


def asks(sentence):
    return sentence.rstrip(_TRAILING).endswith(("?", "\uff1f"))


def tells(sentence):
    if asks(sentence) or _REQUEST.search(sentence) or _KO_REQUEST.search(sentence):
        return False
    return bool(_FIRST.search(sentence)) or bool(re.search(r"[\uac00-\ud7a3]", sentence))
