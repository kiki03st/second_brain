"""Dialogue structure of a memory: who wrote each memory, and which parts of it only ask.

Attribution [rescoring, decision]. A transcript-like store writes its author at the start of each
memory ("<name>: <text>"). When most of the store carries such headers from at least two
recurring names, the store is attributed, and a query that names one of those authors asks about
what that author said or did. A memory by another author that merely mentions the named one
(addressing them, say) is weaker evidence. A store without recurring headers (plain notes, Korean
memos, one-off "title: text" lines) is not attributed, and nothing here changes its rankings.

Questions [rescoring]. A memory that only asks about a topic is weaker evidence than one that
states something about it. A term's evidence counts as asked when the term occurs only in the
memory's question sentences (ending in '?' or the full-width '？').

Both rules are about the form of a memory, not about any topic or data set.
"""

import re

from brain.calc import bm25
from brain.calc.harness import english

# ---------------------------------------------------------------- attribution

# An author header: one to three words of letters (any script), then ':' and whitespace. Digits
# are excluded so a clock time ("10:30") or a numbered item is never a header.
_HEADER = re.compile(r"^\s*([^\W\d_][^\W\d_.'\-]*(?:[ .'\-]{1,2}[^\W\d_]+){0,2})\s*:\s")
# A name must head at least this many memories, and the headed memories must be at least this
# share of the store, for the store to count as attributed.
MIN_AUTHOR_COUNT = 2
MIN_HEADED_SHARE = 0.5


def header(text):
    """The author name heading `text`, or None."""
    m = _HEADER.match(text)
    return m.group(1).strip() if m else None


def body(text):
    """`text` minus its author header; unchanged if headerless."""
    m = _HEADER.match(text)
    return text[m.end():] if m else text


def without_named(query_tokens, author_terms, named):
    """[index] The query's lexical tokens without the header terms of the authors it names. In an
    attributed store the header is metadata (attribution carries who wrote a memory), so the name
    is not a text term; the tokens are kept whole when nothing else would remain."""
    if not named:
        return query_tokens
    drop = frozenset().union(*(author_terms[h] for h in named))
    rest = [t for t in query_tokens if t not in drop]
    return rest or query_tokens


def attribution(texts, lexical_tokens):
    """(author of each position or None, {author name: its lexical terms}) for an attributed
    store; (all None, {}) otherwise. A name must recur, at least two names must recur, and headed
    memories must make up most of the store."""
    heads = [header(t) for t in texts]
    counts = {}
    for h in heads:
        if h is not None:
            counts[h] = counts.get(h, 0) + 1
    names = {h for h, c in counts.items() if c >= MIN_AUTHOR_COUNT}
    headed = sum(1 for h in heads if h in names)
    if len(names) < 2 or not texts or headed < MIN_HEADED_SHARE * len(texts):
        return [None] * len(texts), {}
    terms = {}
    for h in names:
        toks = frozenset(lexical_tokens(h))
        if toks:
            terms[h] = toks
    return [h if h in terms else None for h in heads], terms


def named_authors(author_terms, query_tokens):
    """The authors the query names: each lexical term of their header appears among the query tokens."""
    q = set(query_tokens)
    return frozenset(h for h, toks in author_terms.items() if toks <= q)


# Prepositions that mark a name as the addressee or topic of what is asked about, not its actor:
# "what did A give to B", "what did A share with B", "what did A make for B", "what did A say
# about B". ("from" is left out: "what did A get from B" asks about something B said.)
_ADDRESSEE = re.compile(r"\b(?:to|with|for|about)\s+$", re.IGNORECASE)


def actors(query, named):
    """The named authors that act in the query. A named author whose every mention follows an
    addressee preposition (to / with / for / about) is the addressee, not the speaker, and is
    dropped, but only while another named author remains; a query that names only addressees is
    left as it is. Names joined by "and" stay co-subjects (no preposition precedes them)."""
    if len(named) < 2:
        return named
    keep = set()
    for h in named:
        spots = [m.start() for m in re.finditer(r"\b%s\b" % re.escape(h), query, re.IGNORECASE)]
        if not spots or any(not _ADDRESSEE.search(query[:i]) for i in spots):
            keep.add(h)
    return frozenset(keep) if keep else named


def by_other_author(author, named):
    """True when the memory has a known author and the query names authors, none of them it."""
    return bool(named) and author is not None and author not in named


# ---------------------------------------------------------------- turn order

_DIGITS = re.compile(r"(\d+)")


def natural_key(ident):
    """Sort key of an id with its digit runs compared as numbers ("x:2" before "x:10")."""
    return tuple((0, int(p)) if p.isdigit() else (1, p) for p in _DIGITS.split(str(ident)))


def next_turns(ids, runs, author):
    """[graph] {position: position of the next turn} in an attributed store: within one run the
    memories in natural id order are the turns of a conversation, and a turn's reply is the next
    one by a different known author. Empty when the store is not attributed."""
    if not any(a is not None for a in author):
        return {}
    by_run = {}
    for pos, r in enumerate(runs):
        by_run.setdefault(r, []).append(pos)
    out = {}
    for seq in by_run.values():
        seq.sort(key=lambda p: natural_key(ids[p]))
        for a, b in zip(seq, seq[1:]):
            if author[a] is not None and author[b] is not None and author[a] != author[b]:
                out[a] = b
    return out


# ---------------------------------------------------------------- questions

_SENTENCE_END = re.compile(r"(?<=[.!?\uff1f\u3002])\s+")
_TRAILING = " \t\"'\u201d\u2019)]"


def is_question(sentence):
    return sentence.rstrip(_TRAILING).endswith(("?", "\uff1f"))


def stated_terms(text, analyser):
    """The lexical terms of `text` that occur outside its question sentences; None when it asks
    nothing (every term is stated). Each morpheme belongs to the sentence its start offset falls
    in, so the terms are the ones `pipeline.lexical_tokens` gives."""
    if "?" not in text and "\uff1f" not in text:
        return None
    asked, start, idents = [], 0, []
    for m in list(_SENTENCE_END.finditer(text)) + [None]:
        end = m.start() if m else len(text)
        sent = text[start:end]
        if is_question(sent):
            asked.append((start, end))
        else:
            idents.extend(bm25.identifiers(sent))
        start = m.end() if m else end
    forms = []
    for t in analyser.tokenize(text):
        if t.tag not in bm25.CONTENT_TAGS or (t.tag == "VV" and t.form in bm25.LIGHT_VERBS):
            continue
        if any(a <= t.start < b for a, b in asked):
            continue
        forms.append(t.form.lower())
    return frozenset(english.normalise(forms + idents))


def term_contribution(index, term, pos):
    """The BM25 contribution of one term to the episode at `pos`."""
    f = index["tf"][pos].get(term, 0)
    if not f:
        return 0.0
    k1, b, avgdl = index["k1"], index["b"], index["avgdl"]
    norm = k1 * (1 - b + b * index["len"][pos] / avgdl) if avgdl else k1
    return bm25.idf(index, term) * f * (k1 + 1) / (f + norm)


def asked_share(index, terms, stated, pos):
    """Share of the episode's BM25 evidence that comes from terms it only asks about."""
    if stated is None:
        return 0.0
    total = asked = 0.0
    for t in terms:
        v = term_contribution(index, t, pos)
        if v <= 0:
            continue
        total += v
        if t not in stated:
            asked += v
    return asked / total if total > 0 else 0.0
