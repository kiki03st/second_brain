"""[graph] A second hop through a proper noun.

A memory often names a thing in two steps: one episode says who or what a description refers to
("my old teacher is <name>"), a later one says what happened to <name> and never repeats the
description. A query that asks with the description matches only the first episode, the bridge;
the episode it is after shares no word with the query.

When the top group's best member (the bridge) matches the query lexically and holds a proper noun the query does not (Kiwi tags
it NNP) and that noun is rare in the visible store (at most MAX_DF episodes hold it), the episodes
holding it that carry no query evidence of their own are what the bridge leads to. The one with
the most link evidence (sum of the link nouns' idf; ties: newest) is put first, ahead of the
bridge, at the bridge's score; the bridge follows it. The chain answers the query only through
the bridge, so it is not scored above the bridge. Nothing changes when the bridge names no rare
proper noun the query lacks, or when no episode without query evidence holds one.
"""

# A link noun names one thing: at most this many visible episodes may hold it (the bridge, the
# episodes about the thing). A noun held more widely is a topic, not an identity.
MAX_DF = 3
PROPER_TAGS = frozenset({"NNP"})
# A one-character proper noun is a surname or an analysis fragment, not a name.
MIN_LEN = 2


def proper_forms(texts, analyser):
    """Forms (lowercased) Kiwi tags NNP across all store texts."""
    out = set()
    for t in texts:
        for tok in analyser.tokenize(t):
            if tok.tag in PROPER_TAGS:
                out.add(tok.form.lower())
    return out


def link_terms(bridge_tokens, query_terms, proper, df, max_df=MAX_DF):
    """The bridge's rare proper nouns that the query does not name."""
    return {t for t in set(bridge_tokens)
            if len(t) >= MIN_LEN and t in proper and t not in query_terms
            and 0 < df.get(t, 0) <= max_df}


def hop(links, candidates, idf):
    """The candidate (key, token set, recency) with the most link idf, ties to the most recent;
    None when no candidate holds a link noun."""
    best = None
    for key, toks, recent in candidates:
        w = sum(idf(t) for t in links & toks)
        if w > 0 and (best is None or (w, recent) > best[0]):
            best = ((w, recent), key)
    return None if best is None else best[1]
