"""Recency cues: does a query ask for the current state of something?

A memory that holds several versions of a fact (a schedule that moved, a contact that changed)
should return the newest one when the query asks what holds *now*, or asks about the change
itself. The cue words are the standard present / latest adverbs of Korean and English and the
Korean verbs and nouns of change; they say nothing about any particular topic.

The Korean cue words and the query's Korean predicates are not topic: `version_exempt` lists
them so the version match (pipeline.rescore) compares versions on what the query is about, not
on how one version happens to phrase the change (바뀌었다 / 변경 / 정했다) or the activity (다니다 / 옮기다).
"""

import re

# Korean: Kiwi forms of the present / latest adverbs and nouns (지금 and 현재 are tagged MAG, so
# they never reach the BM25 tokens; 최근 and 요즘 are NNG).
KOREAN_CUES = frozenset({"지금", "현재", "요즘", "요새", "최근", "최신", "근래", "이제"})
# Korean: Kiwi forms of the change words (바뀌다 / 바꾸다 VV, 변경 NNG, 새로 MAG): a query asking
# what something changed to asks for its newest version.
KOREAN_CHANGE = frozenset({"바뀌", "바꾸", "변경", "새로"})
# Kiwi tags of Korean predicates (verbs, adjectives, auxiliaries, copulas).
PREDICATE_TAGS = frozenset({"VV", "VA", "VX", "VCP", "VCN"})

# English: present / latest adverbs and adjectives, matched as whole words.
_ENGLISH_CUES = re.compile(
    r"\b(now|nowadays|currently|current|latest|newest|recent|recently|these days)\b")


def asks_for_current(query, analyser):
    """True when the query carries a present / latest cue or a Korean change word."""
    if _ENGLISH_CUES.search(query.lower()):
        return True
    return any(t.form in KOREAN_CUES or t.form in KOREAN_CHANGE for t in analyser.tokenize(query))


def version_exempt(query, analyser):
    """Lexical terms of a Korean query that two versions of one fact need not share: its cue
    words and its predicates. Latin-script terms carry no part-of-speech tag (Kiwi tags them all
    SL), so English queries keep the full match."""
    return frozenset(t.form for t in analyser.tokenize(query)
                     if t.form in KOREAN_CUES or t.form in KOREAN_CHANGE
                     or t.tag in PREDICATE_TAGS)
