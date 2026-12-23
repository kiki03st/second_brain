"""Words of a question that are about the talk itself, not about what is looked for.

"Can you walk me through the order in which I brought up different aspects of my garden throughout our
conversations, in order? Mention ONLY and ONLY five items." asks for memories about a garden. The frame around it is made
of words that turn up all over a chat ("order", "mention", "items") and lead the search astray. `spans` finds the
frame, `kept` says which words of the question lie outside of it at least once.
Written after reading the choosing half (docs/bench/w6_criteria.md); the Korean cues have never been measured.
"""

import re

_I = re.IGNORECASE
_CHATS = r"(?:conversations?|chats?|discussions?|sessions?|talks?|messages|exchanges)"
_ADJ = r"(?:(?:detailed|comprehensive|thorough|complete|clear|brief|simple|full|quick|short|concise|good|general|overall|in-depth)(?:\s*,\s*|\s+and\s+|\s+))*"
_THINGS = r"(?:aspects?|concepts?|topics?|considerations?|discussions?|details?|parts?|things?|ways?|features?|areas?|elements?|concerns?|" \
          r"issues?|ideas?|points?|subjects?|themes?|questions?|items?|strategies|challenges|activities|events?|types?|problems?)"
_FRAME = [re.compile(p, _I) for p in (
    r"\b(?:can|could|would|will|do)\s+you\s+(?:please\s+|kindly\s+|also\s+)*(?:list|walk\s+me\s+through|give(?:\s+me)?|provide(?:\s+me)?(?:\s+with)?|"
    r"tell\s+me(?:\s+more\s+about)?|help\s+me|show\s+me|remind\s+me(?:\s+(?:of|about))?|summari[sz]e|suggest|recommend|explain|describe|remember|have|create)\b",
    r"\bplease\s+(?:list|give\s+me|provide|tell\s+me|remind\s+me(?:\s+(?:of|about))?|summari[sz]e)\b", r"\bremind\s+me(?:\s+(?:of|about))?\b",
    rf"\b(?:the\s+)?order\s+(?:in\s+which|that)\s+I\s+(?:first\s+)?(?:brought\s+up|mentioned|discussed|talked\s+about|raised|shared|introduced)"
    rf"(?:\s+(?:the\s+|these\s+|my\s+)?(?:different|various|several|key)\s+(?:\w+\s+(?:and\s+\w+\s+)?)?{_THINGS})?(?:\s+(?:of|about|related\s+to|regarding|around))?",
    rf"\b(?:throughout|across|in|during|over|from|based\s+on)\s+(?:all\s+(?:of\s+)?)?our\s+(?:(?:previous|last|earlier|past|prior|recent)\s+)?{_CHATS}\b",
    rf"\b(?:follow(?:ing)?\s+up\s+on|(?:going|look(?:ing)?|went|was\s+going)\s+(?:back\s+)?(?:to|at|through|over)|thinking\s+(?:back\s+)?(?:to|about)|check(?:ing)?\s+back\s+on|back\s+to)?\s*"
    rf"\bour\s+(?:previous|last|earlier|past|prior|recent)\s+{_CHATS}(?:\s+(?:about|on|regarding|where))?\b",
    r",?\s*\bin\s+(?:chronological\s+)?order\b(?!\s+to\b)", r"\(?\s*\bmention\s+(?:only\s+(?:and\s+only\s+)?)?\w+\s+items?\b\s*\)?", r"\(\s*\w+\s+items?\s*\)",
    rf"\b(?:a\s+)?{_ADJ}(?:summary|recap|overview)\s+of(?:\s+(?:how|what|everything|the\s+entire))?\b", r"\bsummari[sz]e(?:\s+(?:how|what|everything))?\b",
    r"\bdid\s+I\s+(?:say|mention|tell\s+you|state|note)\b(?:\s+(?:that|about))?", r"\bI\s+(?:said|mentioned|told\s+you|brought\s+up)\b(?:\s+(?:that|about))?",
    r"\bdid\s+you\s+(?:say|mention|tell\s+me|recommend|suggest|give\s+me|provide|advise|propose)\b",
    r"\byou\s+(?:(?:previously|just|also|already|earlier)\s+)*(?:said|mentioned|told\s+me|recommended|suggested|gave(?:\s+me)?|provided|advised|proposed|shared|outlined|listed|described|explained)\b",
    r"\bwould\s+you\s+(?:suggest|recommend|advise)\b", r"\bdo\s+you\s+have\s+any\s+(?:suggestions?|recommendations?|ideas?|advice|tips?)\b(?:\s+(?:for|on|about))?",
    r"\bany\s+(?:suggestions?|recommendations?|ideas?|advice|tips?)\b(?:\s+(?:for|on|about))?", r"\bI\s+(?:was\s+(?:just\s+)?wondering|wanted\s+to|want\s+to\s+know|need\s+to\s+know)\b(?:\s+(?:if|whether|confirm|check|ask))?",
    r"\bdo\s+you\s+remember\b", r"\b(?:what|who|where)\s+(?:was|were|is)\s+(?:it|that|he|she|they)(?:\s+called)?\s+again\b",
    r"(?:지난|저번|이전|예전|앞선)\s*(?:번)?\s*(?:대화|채팅|얘기|이야기)(?:에서|때)?", r"다시\s*(?:한번\s*)?(?:알려|말해)\s*(?:줘|줄래|주세요|줄 수)\S*", r"(?:내가|제가)\s*(?:말|얘기|이야기|언급)\S*(?:했|한)\S*",
    r"(?:요약|정리)해\s*(?:줘|주세요|줄래)")]


def spans(text):
    """[(from, to)] of the frame, sorted, overlaps joined."""
    out = []
    for a, b in sorted(m.span() for p in _FRAME for m in p.finditer(text) if m.end() > m.start()):
        if out and a <= out[-1][1]:
            out[-1] = out[-1][0], max(b, out[-1][1])
        else:
            out.append((a, b))
    return out


def kept(text, places):
    """[True where a word stands outside the frame at least once] for `places`: [(word, where it starts)] in any
    order; all True when nothing would be left. Returns {word: bool}."""
    cut, out = spans(text), {}
    for word, at in places:
        out[word] = out.get(word, False) or not any(a <= at < b for a, b in cut)
    return out if any(out.values()) else dict.fromkeys(out, True)
