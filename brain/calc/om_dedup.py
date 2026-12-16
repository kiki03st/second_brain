"""Duplicate detection from agent-memory (manage) and mem0, LLM-free.

- Exact duplicate: the same normalized text (strip, lower-case, whitespace collapsed to one
  space). mem0 hashes this text with md5; `text_hash` does the same.
- Merge proposal: Jaccard over Kiwi content tokens (tags NNG, NNP, VV, VA, SL, SN) >= 0.75.
  If one token set is a subset of the other the proposal is "supersede" instead of "merge".
  agent-memory tokenises with an ASCII regex that drops Hangul; Kiwi is the design substitute.

The analyser is passed in (`kiwi`, a `kiwipiepy.Kiwi`) so no module keeps state.
Baseline: character 2-gram Jaccard >= 0.6 (the calc-hs-observation "repeats" rule).
"""

import hashlib

from brain.calc import baseline

DEDUP_TAGS = frozenset({"NNG", "NNP", "VV", "VA", "SL", "SN"})
MERGE_THRESHOLD = 0.75
BASELINE_THRESHOLD = 0.6

DUPLICATE, SUPERSEDE, MERGE, KEEP = "duplicate", "supersede", "merge", "keep"


def normalize(text):
    """`text` stripped, lower-cased, with every run of whitespace replaced by one space."""
    return " ".join(text.lower().split())


def text_hash(text):
    """md5 hex digest of the normalized text (mem0's duplicate key)."""
    return hashlib.md5(normalize(text).encode("utf-8")).hexdigest()


def is_exact_duplicate(a, b):
    """True when `a` and `b` have the same normalized text."""
    return text_hash(a) == text_hash(b)


def content_tokens(text, kiwi):
    """The set of Kiwi content morphemes of `text` (tags in DEDUP_TAGS), lower-cased."""
    return {t.form.lower() for t in kiwi.tokenize(text) if t.tag in DEDUP_TAGS}


def token_jaccard(a_tokens, b_tokens):
    """Jaccard of two token sets; 0.0 when both are empty."""
    return baseline.jaccard(set(a_tokens), set(b_tokens))


def decide_tokens(a_tokens, b_tokens, threshold=MERGE_THRESHOLD):
    """merge / supersede / keep for two token sets (no exact-duplicate check)."""
    a, b = set(a_tokens), set(b_tokens)
    if not a or not b or token_jaccard(a, b) < threshold:
        return KEEP
    if a <= b or b <= a:
        return SUPERSEDE
    return MERGE


def decide(a, b, kiwi, threshold=MERGE_THRESHOLD):
    """duplicate / supersede / merge / keep for two texts."""
    if is_exact_duplicate(a, b):
        return DUPLICATE
    return decide_tokens(content_tokens(a, kiwi), content_tokens(b, kiwi), threshold)


def baseline_decide(a, b, threshold=BASELINE_THRESHOLD):
    """merge / keep by character 2-gram Jaccard >= threshold."""
    s = baseline.jaccard(baseline.char_bigrams(a), baseline.char_bigrams(b))
    return MERGE if s >= threshold else KEEP
