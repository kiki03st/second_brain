"""A name tag is not an answer. "고등학교 은사님 성함은 최병철 선생님이다" tells what somebody is called. When it
comes first and the question does not ask for the name, the name is the cue for the memory that does answer:
"최병철 선생님이 퇴임하신다고 한다"."""

import re

_NAME_WORD = frozenset("이름 성함 별명 호칭 닉네임 상호".split())
_ASKS_NAME = _NAME_WORD | {"누구", "누"}
_EN_TAG = re.compile(r"\b(?:named|called)\s+(?=[A-Z])|\bnames?\s+(?:is|are|was|were)\s+(?=[A-Z])|'s\s+name\s+is\s+")
_EN_ASKS = re.compile(r"\b(?:who|whose|whom|names?|named|called)\b", re.IGNORECASE)
LONGEST = 8                                      # content words of a name tag, at most


def asks_for_name(text, forms):
    return any(w in _ASKS_NAME for w in forms) or bool(_EN_ASKS.search(text))


def tag(text, morphs, n_words):
    """The names a one-sentence name tag gives, or () when the text is none. `morphs`: (form, tag, start,
    length). Korean: the nouns after a word for "name", or, when the sentence ends in the copula, the
    proper nouns between its topic and the copula. English: the capitalised words after "named", "called"
    or "name is"."""
    if not 0 < n_words <= LONGEST or re.search(r"[.!?]\s+\S|\?\s*$", text):
        return ()
    m = _EN_TAG.search(text)
    if m:
        return tuple(x[0] for x in morphs if x[1] == "SL" and x[2] >= m.end() and x[0][:1].isupper())
    word = max((k for k, x in enumerate(morphs) if x[0] in _NAME_WORD), default=None)
    end = max((k for k, x in enumerate(morphs) if x[1] == "VCP"), default=None)
    if word is None and (end is None or any(x[1][0] not in "ES" for x in morphs[end + 1:])):
        return ()                                 # no word for "name", and no copula at the end
    topic = max((k for k, x in enumerate(morphs[:end]) if x[1] in ("JX", "JKS")), default=-1) if word is None else word
    said = "".join(x[0] for x in morphs[:topic + 1])
    after = [(_bare(x[0], end), x[1]) for x in morphs[topic + 1:] if x[1] in ("NNP", "NNG", "SL")]
    after = [(form, kind) for form, kind in after if form not in said]
    names = [form for form, kind in after if kind != "NNG"]
    return tuple(dict.fromkeys(names or [form for form, _ in after[:1]] if word is not None else names))


def _bare(form, copula):
    """A name without the copula the analyser took for a part of it ("시우다" -> "시우")."""
    return form[:-1] if copula is None and len(form) > 2 and form.endswith("다") else form
