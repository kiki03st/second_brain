"""Baseline for retrieval: character 2-gram Jaccard over the whole string."""


def char_bigrams(text):
    """The set of character 2-grams of `text`, lowercased, with whitespace removed."""
    s = "".join(text.lower().split())
    if len(s) < 2:
        return {s} if s else set()
    return {s[i:i + 2] for i in range(len(s) - 1)}


def jaccard(a, b):
    """Jaccard similarity of two sets; 0.0 when both are empty."""
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


def bigram_jaccard_scores(query, texts):
    """One Jaccard score per text, comparing the query's 2-grams with the text's."""
    q = char_bigrams(query)
    return [jaccard(q, char_bigrams(t)) for t in texts]


def rank(scores):
    """Indices ordered by score, highest first; ties keep their original order."""
    return sorted(range(len(scores)), key=lambda i: (-scores[i], i))
