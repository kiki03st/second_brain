"""Structure-mapping analogy (experiment, not wired into the model).

Structure-Mapping Engine after Falkenhainer, Forbus & Gentner (1989), and a
surface-matching baseline. Pure functions: no file IO, no global state, no
randomness; every tie is broken by a fixed sort on names.

A case is a dict ``fact id -> [predicate, arg, ...]``. An argument that is a
fact id of the same case refers to that fact (a higher-order fact); any other
argument is an entity. A one-argument fact on an entity is an attribute.

Match hypotheses (MHs) are tuples ``("f", base fact, target fact)`` and
``("e", base entity, target entity)``.

Design choices the source leaves open (fixed here, before measuring):

- Facts match only on an identical predicate and equal arity. An argument
  pair is a pair of entities (giving an entity MH) or a pair of facts that
  must themselves match (parallel connectivity); a fact facing an entity
  rules the match out.
- ``match_attributes=True`` (the default) matches every fact, attributes
  included. ``False`` follows SME's analogy rules: an attribute is matched
  only as an argument of a higher-order fact match.
- Scores: each fact MH starts at ``SELF_SCORE``; walking from the highest
  order down, every MH adds ``TRICKLE`` times its score to each child,
  clipped at ``CLAMP``. Entity MHs start at 0 and only receive trickle-down.
- Structural consistency: an MH whose descendants map one item two ways is
  dropped. Kernels are the consistent fact MHs with no consistent parent,
  each with all its descendants. Kernels are merged greedily from the highest
  score, skipping any that conflict with what is merged. The mapping's score
  (structural evaluation) is the sum of the scores of its distinct MHs.
"""

from __future__ import annotations

SELF_SCORE = 0.5
TRICKLE = 0.8
CLAMP = 1.0


def is_fact_ref(facts: dict, arg) -> bool:
    return isinstance(arg, str) and arg in facts


def entities(facts: dict) -> list[str]:
    """Entities of a case, in order of first appearance."""
    seen: dict[str, None] = {}
    for fact in facts.values():
        for arg in fact[1:]:
            if not is_fact_ref(facts, arg):
                seen.setdefault(arg, None)
    return list(seen)


def attributes(facts: dict) -> dict[str, set[str]]:
    """Entity -> set of predicates of the one-argument facts on it."""
    out: dict[str, set[str]] = {}
    for fact in facts.values():
        if len(fact) == 2 and not is_fact_ref(facts, fact[1]):
            out.setdefault(fact[1], set()).add(fact[0])
    return out


def _depth(facts: dict, fid: str, memo: dict) -> int:
    if fid not in memo:
        memo[fid] = 0  # guards against a cycle in malformed input
        subs = [a for a in facts[fid][1:] if is_fact_ref(facts, a)]
        memo[fid] = 1 + max((_depth(facts, a, memo) for a in subs), default=-1)
    return memo[fid]


def _is_attribute(facts: dict, fid: str) -> bool:
    fact = facts[fid]
    return len(fact) == 2 and not is_fact_ref(facts, fact[1])


def match_hypotheses(base: dict, target: dict, match_attributes: bool = True):
    """All valid fact MHs and their children.

    Returns ``children``: fact MH -> list of child MHs (fact or entity).
    """
    memo: dict[tuple, bool] = {}

    def valid(bf: str, tf: str) -> bool:
        key = (bf, tf)
        if key in memo:
            return memo[key]
        memo[key] = False
        b, t = base[bf], target[tf]
        ok = b[0] == t[0] and len(b) == len(t)
        if ok:
            for ba, ta in zip(b[1:], t[1:]):
                bref, tref = is_fact_ref(base, ba), is_fact_ref(target, ta)
                if bref != tref or (bref and not valid(ba, ta)):
                    ok = False
                    break
        memo[key] = ok
        return ok

    children: dict[tuple, list[tuple]] = {}

    def add(bf: str, tf: str) -> None:
        mh = ("f", bf, tf)
        if mh in children:
            return
        kids = []
        for ba, ta in zip(base[bf][1:], target[tf][1:]):
            if is_fact_ref(base, ba):
                add(ba, ta)
                kids.append(("f", ba, ta))
            else:
                kids.append(("e", ba, ta))
        children[mh] = kids

    for bf in base:
        if not match_attributes and _is_attribute(base, bf):
            continue
        for tf in target:
            if valid(bf, tf):
                add(bf, tf)
    return children


def _descendants(children: dict, mh: tuple, memo: dict) -> frozenset:
    if mh not in memo:
        out = {mh}
        for kid in children.get(mh, ()):
            out |= _descendants(children, kid, memo)
        memo[mh] = frozenset(out)
    return memo[mh]


def _consistent(mhs) -> bool:
    b2t: dict = {}
    t2b: dict = {}
    for kind, b, t in mhs:
        if b2t.setdefault((kind, b), t) != t or t2b.setdefault((kind, t), b) != b:
            return False
    return True


def scores(base: dict, target: dict, children: dict) -> dict[tuple, float]:
    """Trickle-down systematicity scores for every MH."""
    depth_memo: dict = {}
    score: dict[tuple, float] = {}
    for mh in children:
        score[mh] = SELF_SCORE
        for kid in children[mh]:
            score.setdefault(kid, 0.0)
    order = sorted(children, key=lambda m: (-_depth(base, m[1], depth_memo), m))
    for mh in order:
        for kid in children[mh]:
            score[kid] = min(CLAMP, score[kid] + TRICKLE * score[mh])
    return score


def _kernels(base: dict, target: dict, match_attributes: bool):
    """(score, root, members) per kernel, highest score first, and MH scores."""
    children = match_hypotheses(base, target, match_attributes)
    score = scores(base, target, children)
    desc_memo: dict = {}
    consistent = {
        mh for mh in children if _consistent(_descendants(children, mh, desc_memo))
    }
    has_parent = set()
    for mh in consistent:
        for kid in children[mh]:
            if kid in consistent:
                has_parent.add(kid)
    kernels = []
    for root in sorted(consistent - has_parent):
        members = _descendants(children, root, desc_memo)
        kernels.append((sum(score[m] for m in members), root, members))
    kernels.sort(key=lambda k: (-k[0], k[1]))
    return kernels, score


def _merge(kernels, score, start: int = 0) -> dict:
    merged: set = set(kernels[start][2]) if kernels else set()
    for _, _, members in kernels:
        if _consistent(merged | members):
            merged |= members
    return {
        "score": sum(score[m] for m in merged),
        "entities": {b: t for kind, b, t in sorted(merged) if kind == "e"},
        "facts": {b: t for kind, b, t in sorted(merged) if kind == "f"},
        "kernels": len(kernels),
    }


def sme(base: dict, target: dict, match_attributes: bool = True) -> dict:
    """Best global mapping from base to target.

    Returns ``{"score": float, "entities": {base: target},
    "facts": {base fact: target fact}, "kernels": int}``. Kernels tied on
    score are taken in the order of their root MH's names.
    """
    kernels, score = _kernels(base, target, match_attributes)
    return _merge(kernels, score)


def sme_tied(base: dict, target: dict, match_attributes: bool = True) -> list[dict]:
    """One greedy mapping per kernel tied for the top score, each merge started there.

    The list has one entry when the best kernel is unique. Averaging a measure
    over the list gives its expected value when the first kernel is chosen at
    random among the tied ones (ties later in the merge are not expanded).
    """
    kernels, score = _kernels(base, target, match_attributes)
    if not kernels:
        return [_merge(kernels, score)]
    top = round(kernels[0][0], 9)
    starts = [i for i, k in enumerate(kernels) if round(k[0], 9) == top]
    return [_merge(kernels, score, i) for i in starts]


# ----------------------------------------------------------------- baseline


def bigrams(name: str) -> set[str]:
    return {name[i : i + 2] for i in range(len(name) - 1)}


def jaccard(a: set, b: set) -> float:
    union = a | b
    return len(a & b) / len(union) if union else 0.0


def surface_similarity(name_b: str, attrs_b: set, name_t: str, attrs_t: set) -> float:
    """Shared attribute count plus character-bigram Jaccard of the names."""
    return len(attrs_b & attrs_t) + jaccard(bigrams(name_b), bigrams(name_t))


def surface_correspondence(base: dict, target: dict) -> dict[str, str]:
    """Greedy one-to-one entity mapping by surface similarity.

    Only pairs with similarity > 0 are mapped (design: no evidence, no
    mapping); ties are broken by name order.
    """
    ab, at = attributes(base), attributes(target)
    pairs = []
    for eb in entities(base):
        for et in entities(target):
            s = surface_similarity(eb, ab.get(eb, set()), et, at.get(et, set()))
            if s > 0:
                pairs.append((-s, eb, et))
    pairs.sort()
    out: dict[str, str] = {}
    used: set[str] = set()
    for _, eb, et in pairs:
        if eb not in out and et not in used:
            out[eb] = et
            used.add(et)
    return out


def surface_retrieval_score(probe: dict, candidate: dict) -> int:
    """Shared entity names plus shared attribute predicates."""
    shared_entities = set(entities(probe)) & set(entities(candidate))
    pa = set().union(*attributes(probe).values()) if attributes(probe) else set()
    ca = set().union(*attributes(candidate).values()) if attributes(candidate) else set()
    return len(shared_entities) + len(pa & ca)


# ----------------------------------------------------------------- measures


def correspondence_hits(mapping: dict, gold: dict) -> int:
    return sum(1 for b, t in gold.items() if mapping.get(b) == t)


def expected_hits_random_fill(mapping: dict, gold: dict, base_ents, target_ents) -> float:
    """Expected gold hits if the unmapped entities were paired uniformly at random.

    A gold pair whose two entities are both unmapped is hit with probability
    1 / max(unmapped base, unmapped target).
    """
    free_b = [e for e in base_ents if e not in mapping]
    used = set(mapping.values())
    free_t = [e for e in target_ents if e not in used]
    n = max(len(free_b), len(free_t))
    hits = 0.0
    for b, t in gold.items():
        if mapping.get(b) == t:
            hits += 1.0
        elif b in free_b and t in free_t and n:
            hits += 1.0 / n
    return hits


def top1_credit(scores_by_candidate: dict, gold: str) -> float:
    """1/k when the gold candidate is among k candidates tied at the top, else 0.

    Scores are compared after rounding to 9 decimals.
    """
    rounded = {c: round(s, 9) for c, s in scores_by_candidate.items()}
    best = max(rounded.values())
    top = [c for c, s in rounded.items() if s == best]
    return 1.0 / len(top) if gold in top else 0.0
