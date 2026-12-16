"""MinHash over character 2-gram shingles, and datasketch MinHashLSH for candidate search.

Shingles are the 2-grams of `baseline.char_bigrams` (lowercased, whitespace removed), so MinHash
estimates exactly the Jaccard the baseline computes.
"""

from datasketch import MinHash, MinHashLSH

from brain.calc.baseline import char_bigrams, jaccard


def permutations(num_perm=128, seed=1):
    """(permutations, scheme) for `num_perm` and `seed`, to share between signatures."""
    m = MinHash(num_perm=num_perm, seed=seed)
    return m.permutations, m.scheme


def signature(shingle_set, perms, num_perm=128, seed=1):
    """A MinHash of a set of string shingles."""
    m = MinHash(num_perm=num_perm, seed=seed, permutations=perms[0], scheme=perms[1])
    m.update_batch([s.encode("utf-8") for s in sorted(shingle_set)])
    return m


def estimate(a, b):
    """Estimated Jaccard of two MinHash signatures."""
    return a.jaccard(b)


def decide(similarity, threshold=0.5):
    """Pattern separation decision: "separate" when similar (>= threshold) but not identical,
    "identical" at 1.0, else "distinct"."""
    if similarity >= 1.0:
        return "identical"
    if similarity >= threshold:
        return "separate"
    return "distinct"


def build_lsh(signatures, threshold=0.5, num_perm=128):
    """A MinHashLSH holding each signature under its index."""
    lsh = MinHashLSH(threshold=threshold, num_perm=num_perm)
    with lsh.insertion_session() as session:
        for i, sig in enumerate(signatures):
            session.insert(i, sig)
    return lsh


def lsh_near_duplicates(lsh, sig, shingle_sets, query_set, threshold=0.5, exclude=None):
    """Indices whose exact Jaccard with `query_set` is >= threshold, among the LSH candidates."""
    out = []
    for i in lsh.query(sig):
        if i != exclude and jaccard(query_set, shingle_sets[i]) >= threshold:
            out.append(i)
    return sorted(out)


def exact_near_duplicates(shingle_sets, query_set, threshold=0.5, exclude=None):
    """Brute force: every index whose exact Jaccard with `query_set` is >= threshold."""
    return [i for i, s in enumerate(shingle_sets)
            if i != exclude and jaccard(query_set, s) >= threshold]


__all__ = ["char_bigrams", "jaccard", "permutations", "signature", "estimate", "decide",
           "build_lsh", "lsh_near_duplicates", "exact_near_duplicates"]
