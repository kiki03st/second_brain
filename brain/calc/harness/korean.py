"""Korean token handling for the lexical arm: a closed list of function-like content morphemes.

Kiwi tags some words NNG / VA that carry no topic of their own in a question about memory: the
existential 있 (VA; the VV reading is already a light verb), the generic time nouns of a
relative clause ("…할 때", "…한 날", "…한 적"), and the present / latest adverbial nouns that
only ask for recency (recency.py reads those from the raw query). Matching on them ranks any
memory that happens to say "때" or "최근" with the one that holds the topic, and they inflate the
query length that mem0's logistic curve divides by. Dropping them from both the index and the
query is a standard stop-word rule; it names no topic and no data set.
"""

STOPWORDS = frozenset({
    # existential / copular-like predicate (VA)
    "있",
    # generic time nouns heading a relative clause
    "때", "날", "적",
    # present / latest adverbial nouns (recency cues, not topics)
    "최근", "요즘", "요새", "최신", "근래", "지금", "현재", "이제", "마지막",
})


def is_hangul(token):
    return any("\uac00" <= c <= "\ud7a3" for c in token)


def normalise(tokens):
    """Hangul function-like morphemes dropped; other tokens unchanged."""
    return [t for t in tokens if t not in STOPWORDS]
