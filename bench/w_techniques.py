"""The techniques of stage 1, each with the few settings fixed before the first measurement
(docs/bench/w1_criteria.md). A setting is a configuration of bench/w_run.py; the first one listed is
the mildest and wins ties. `slot`: techniques of one slot replace each other in a combination."""


def _soft(kind, table, level):
    return {"lexical": f"{kind}:{table}:{level}", "cover": f"{table}:{level}"}


STAGE1 = {
    # ---- the lexical score itself
    "length": ("lexical", [{"lexical": f"bm25:{k}"} for k in ("1.2:0.2", "0.4:0.3", "0.1:0", "0:0")]),
    "dfr": ("lexical", [{"lexical": k} for k in ("dph", "klim")]),
    "dirichlet": ("lexical", [{"lexical": f"dirichlet:{m}"} for m in (2500, 500, 100)]),
    "bmx": ("lexical", [{"lexical": "bmx"}]),
    "tf_floor": ("lexical", [{"lexical": k} for k in ("bm25plus", "tfldp")]),
    "feedback": ("lexical", [{"lexical": k} for k in ("prf", "rm3")]),
    "word_class": ("lexical", [{"lexical": k} for k in ("posidf", "pos")]),
    "near_plain": ("lexical", [_soft("gt", "spacy", "strict"), _soft("gt", "spacy", "loose"),
                               _soft("et", "spacy", "loose")]),
    "near_synonym": ("lexical", [_soft("gt", "syn", "strict"), _soft("gt", "syn", "loose"),
                                 _soft("et", "syn", "loose")]),
    "near_learned": ("lexical", [_soft("gt", "em", "strict"), _soft("gt", "em", "loose")]),
    # ---- evidence added to it
    "session_own": ("session", [{"w": {"session:own": x}} for x in (0.231, 0.375)]),
    "session_any": ("session", [{"w": {"session:any": x}} for x in (0.1, 0.25, 0.5)]),
    "neighbours": ("neighbours", [{"w": {"turn:prev": 0.1, "turn:next": 0.1}},
                                  {"w": {"turn:prev": 0.2, "turn:next": 0.2}}, {"w": {"turn:prev": 0.2}}]),
    "word_pairs": ("word_pairs", [{"w": {"pairs:o": 0.1, "pairs:u": 0.05}},
                                  {"w": {"pairs:o": 0.2, "pairs:u": 0.1}}]),
    "closeness": ("closeness", [{"w": {"close": x}} for x in (0.05, 0.1, 0.2)]),
    "bigrams": ("bigrams", [{"w": {"bigram": x}} for x in (0.1, 0.2, 0.3)]),
    "fact_prior": ("fact_prior", [{"w": {"fact": x}} for x in (0.05, 0.1, 0.2)]),
    "maxsim": ("maxsim", [{"w": {"maxsim": x}} for x in (0.1, 0.2, 0.3)]),
    "centroid": ("centroid", [{"w": {"centroid": x}} for x in (0.05, 0.1, 0.2)]),
    "bridge": ("bridge", [{"add": {"bridge:syn:loose": x}, "cover": "syn:loose"} for x in (0.15, 0.3, 0.45)]),
    "model1": ("model1", [{"w": {"model1:sig": x}} for x in (0.1, 0.2, 0.35)] + [{"w": {"model1:raw": 0.2}}]),
    "hub_norm": ("hub_norm", [{"add": {"hub": -x}} for x in (0.25, 0.5, 1.0)]),
    # ---- dialogue rules
    "listener": ("listener", [{"listener": x} for x in (0.75, 0.5)]),
    "calendar": ("calendar", [{"calendar": True}]),
    # ---- the decision to refuse
    "gate": ("refuse", [{"refuse": ["base"]}]),
    **{f"gate_{g}": ("refuse", [{"refuse": ["base", g]}])
       for g in ("spread", "tail", "rem", "agree", "speaker", "clash", "near", "rarity", "sentence")},
    "gate_all": ("refuse", [{"refuse": ["base", "spread", "tail", "rem", "agree", "speaker", "clash", "near",
                                        "rarity", "sentence"]}]),
}


def merge(*cfgs):
    """One configuration from several; arms of `w` and `add` are joined, any other key may appear once."""
    out = {}
    for c in cfgs:
        for k, v in c.items():
            if k in ("w", "add"):
                out[k] = {**out.get(k, {}), **v}
            elif k in out and out[k] != v:
                if k != "cover":
                    raise ValueError(f"two values for {k}: {out[k]}, {v}")
            else:
                out[k] = v
    return out
