"""Entity link expansion after hindsight's link arm, with BM25 hits as seeds.

Entities of an episode: Kiwi proper nouns (NNP), Latin words (SL), a number with the unit
written right after it (SN + NNB/NNG/"%"), identifiers matched by IDENT of length >= 3, and
common nouns (NNG) that occur in at most `nng_max_df` episodes. All are lowercased.

Retrieval: the BM25 top `n_seeds` hits are seeds; each other episode scores
tanh(0.5 * number of distinct entities it shares with any seed). The list is the seeds in BM25
order, then the expanded episodes by score (ties by id), then the rest in BM25 order.

The analyser is passed in (`kiwi`, a `kiwipiepy.Kiwi`); no module state, no IO, no clock.
"""

import math
import re

IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_.:/-]*\d*")
UNIT_TAGS = frozenset({"NNB", "NNG"})


def raw_entities(text, kiwi):
    """(always-entities, NNG candidates) of `text` as two sets of lowercased strings."""
    ents, nng = set(), set()
    toks = kiwi.tokenize(text)
    for i, t in enumerate(toks):
        if t.tag in ("NNP", "SL"):
            ents.add(t.form.lower())
        elif t.tag == "NNG":
            nng.add(t.form.lower())
        elif t.tag == "SN" and i + 1 < len(toks):
            u = toks[i + 1]
            adjacent = u.start == t.start + t.len
            if adjacent and (u.tag in UNIT_TAGS or (u.tag == "SW" and u.form == "%")):
                ents.add((t.form + u.form).lower())
    for m in IDENT.findall(text):
        if len(m) >= 3:
            ents.add(m.lower())
    return ents, nng


def episode_entities(texts, kiwi, nng_max_df=3):
    """One set of entities per text; an NNG counts only if it is in <= nng_max_df texts."""
    raw = [raw_entities(t, kiwi) for t in texts]
    df = {}
    for _, nng in raw:
        for n in nng:
            df[n] = df.get(n, 0) + 1
    return [ents | {n for n in nng if df[n] <= nng_max_df} for ents, nng in raw]


def entity_index(ents, cap=200):
    """entity -> list of episode indices holding it, the first `cap` in dataset order."""
    idx = {}
    for i, es in enumerate(ents):
        for e in es:
            lst = idx.setdefault(e, [])
            if len(lst) < cap:
                lst.append(i)
    return idx


def expand(seeds, ents, index):
    """{episode index: tanh(0.5 * shared)} for non-seed episodes sharing >= 1 entity with a seed."""
    seed_set = set(seeds)
    shared = {}
    seen = set()
    for s in seeds:
        for e in ents[s]:
            if e in seen:
                continue
            seen.add(e)
            for j in index.get(e, ()):
                if j not in seed_set:
                    shared[j] = shared.get(j, 0) + 1
    return {j: math.tanh(0.5 * n) for j, n in shared.items()}


def entity_rank(bm25_scores, ents, index, ids, n_seeds=3):
    """Full ranking (list of indices) and the expansion scores.

    Seeds are the BM25 top `n_seeds` with a score > 0. Ties among expanded episodes go by id.
    """
    order = sorted(range(len(bm25_scores)), key=lambda i: (-bm25_scores[i], i))
    seeds = [i for i in order[:n_seeds] if bm25_scores[i] > 0]
    exp = expand(seeds, ents, index)
    expanded = sorted(exp, key=lambda j: (-exp[j], ids[j]))
    placed = set(seeds) | set(expanded)
    rest = [i for i in order if i not in placed]
    return seeds + expanded + rest, exp
