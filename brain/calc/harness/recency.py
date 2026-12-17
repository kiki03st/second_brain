"""Recency cues: does a query ask for the current state of something?

A memory that holds several versions of a fact (a schedule that moved, a contact that changed)
should return the newest one when the query asks what holds *now*. The cue words are the standard
Korean present / latest adverbs and nouns; they say nothing about any particular topic.

English present / latest words (now, currently, recent, ...) are not cues: in English questions
they mostly frame the question ("what is X doing now?") rather than pick among versions, and
promoting the newest matching memory on them cost more answers than it won.
"""

# Korean: Kiwi forms of the present / latest adverbs and nouns, and 마지막 ("the last time")
# (지금 and 현재 are tagged MAG, so
# they never reach the BM25 tokens; 최근 and 요즘 are NNG).
KOREAN_CUES = frozenset({"지금", "현재", "요즘", "요새", "최근", "최신", "근래", "이제", "마지막"})


def asks_for_current(query, analyser):
    """True when the query carries a Korean present / latest cue."""
    return any(t.form in KOREAN_CUES for t in analyser.tokenize(query))
