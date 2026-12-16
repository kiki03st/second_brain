"""The answer-type hop rule (docs/bench/atype_criteria.md).

One fixed, LLM-free rule applied after the baseline chain B has ranked its groups. The question's
Korean interrogative gives the kind of answer it asks for (quantity, time, person, place). When B's
top episode t does not hold that kind of answer and a bridge hop candidate (brain/calc/hop.py's
candidates, no coverage gate) does, the answer moves to the best such candidate. The answer
decision (answer or abstain) stays B's: B's top score against B's fitted threshold.

Pure functions: the analyser (`kiwi`) is passed in, there is no IO and no clock.
"""

from brain.calc import bm25
from brain.calc import combo as C
from brain.calc import hop as H

QUANTITY, TIME, PERSON, PLACE = "quantity", "time", "person", "place"
TYPES = (QUANTITY, TIME, PERSON, PLACE)

# Interrogative forms. Kiwi splits 누가 / 누구랑 / 누구와 into 누구 + particle, so 누구 covers
# them; the whole forms are kept too in case a token arrives unsplit.
INTERROGATIVES = {
    "얼마": QUANTITY, "몇": QUANTITY,
    "언제": TIME, "며칠": TIME,
    "누구": PERSON, "누가": PERSON, "누구랑": PERSON, "누구와": PERSON,
    "어디": PLACE,
}
NUMERAL_CHARS = frozenset("일이삼사오육칠팔구십백천만")
COUNTER_TAGS = frozenset({"NNB", "NNG"})
TIME_UNITS = frozenset({"일", "월", "시", "년"})
WEEKDAYS = frozenset({"월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"})
RELATIVE_DAYS = frozenset({"어제", "오늘", "그저께", "내일"})
LOCATIVES = frozenset({"에", "에서"})


# ---------------------------------------------------------------- question type

def question_type(query, kiwi):
    """The type of the first interrogative token of the query (by position), or None."""
    for t in kiwi.tokenize(query):
        if t.form in INTERROGATIVES:
            return INTERROGATIVES[t.form]
    return None


# ---------------------------------------------------------------- detectors (over Kiwi tokens)

def _is_numeral_word(t):
    """A Sino-Korean numeral word: tagged NR and spelled only with 일 이 삼 ... 십 백 천 만."""
    return t.tag == "NR" and bool(t.form) and set(t.form) <= NUMERAL_CHARS


def holds_quantity(toks):
    """A number (SN), or a numeral word directly followed by a counter or unit noun (NNB/NNG)."""
    for i, t in enumerate(toks):
        if t.tag == "SN":
            return True
        if _is_numeral_word(t) and i + 1 < len(toks) and toks[i + 1].tag in COUNTER_TAGS:
            return True
    return False


def holds_time(toks):
    """A number directly followed by 일/월/시/년, a weekday noun, or a relative day word."""
    for i, t in enumerate(toks):
        if t.tag == "SN" and i + 1 < len(toks) and toks[i + 1].form in TIME_UNITS:
            return True
        if t.form in WEEKDAYS or t.form in RELATIVE_DAYS:
            return True
    return False


def holds_person(toks, query_forms):
    """A proper noun (NNP) the query does not contain."""
    return any(t.tag == "NNP" and t.form not in query_forms for t in toks)


def holds_place(toks, query_forms):
    """A proper noun the query does not contain, directly followed by the locative 에 / 에서."""
    return any(t.tag == "NNP" and t.form not in query_forms and i + 1 < len(toks)
               and toks[i + 1].tag == "JKB" and toks[i + 1].form in LOCATIVES
               for i, t in enumerate(toks))


def holds(qtype, text, kiwi, query_forms=frozenset()):
    """Whether an episode's text holds an answer of type `qtype`."""
    toks = kiwi.tokenize(text)
    if qtype == QUANTITY:
        return holds_quantity(toks)
    if qtype == TIME:
        return holds_time(toks)
    if qtype == PERSON:
        return holds_person(toks, query_forms)
    if qtype == PLACE:
        return holds_place(toks, query_forms)
    return False


def query_forms(query, kiwi):
    """The forms of the query's Kiwi tokens ("in the query" for the person / place detectors)."""
    return frozenset(t.form for t in kiwi.tokenize(query))


# ---------------------------------------------------------------- the rule

def decide(query, top, hop_info, texts, kiwi):
    """The rule given hop.py's record for B's top episode (computed with force=True: no coverage
    gate). Returns {qtype, top_holds, typed, fired, answer}: `typed` is hop's candidates that hold
    the type, in hop's order; `answer` is the first of them when the rule fires, else `top`."""
    qtype = question_type(query, kiwi)
    if qtype is None:
        return {"qtype": None, "top_holds": None, "typed": [], "fired": False, "answer": top}
    qf = query_forms(query, kiwi)
    top_holds = holds(qtype, texts[top], kiwi, qf)
    typed = [] if top_holds else \
        [(p, s) for p, s in hop_info["candidates"] if holds(qtype, texts[p], kiwi, qf)]
    fired = bool(typed)
    return {"qtype": qtype, "top_holds": top_holds, "typed": typed, "fired": fired,
            "answer": typed[0][0] if fired else top}


def atype(query, query_tokens, top, texts, toks, ids, scores, kiwi):
    """The rule over the visible store with B's top episode at position `top`: hop.py's
    candidates without the coverage gate, restricted to those holding the question's type."""
    info = H.hop(query_tokens, top, texts, toks, ids, scores, kiwi, force=True)
    return decide(query, top, info, texts, kiwi)


# ---------------------------------------------------------------- the chain with the rule

def recall(combo, store, query, now, kiwi, fitted=None, arms=C.ARMS, rescore=C.RESCORE):
    """B followed by the rule: (answer, ranking, info), as C.recall plus the rule's record.

    The answer decision uses B's top score and B's fit, so abstention is B's."""
    nv, scores = C.episode_scores(combo, store, query, now, kiwi, arms)
    root = store["root"][:nv]
    cands = C.group_candidates(scores, root)
    ranked = C.ranked_groups(cands, store, now, combo[5], rescore)
    members = {}
    for pos, g in enumerate(root):
        members.setdefault(g, []).append(store["ids"][pos])
    if not ranked:
        return None, [], None
    top_score = ranked[0][0]
    t = cands[ranked[0][1]][1]
    info = atype(query, bm25.tokenize(query, kiwi), t, store["texts"][:nv],
                 store["tokens"][:nv], store["ids"][:nv], scores, kiwi)
    if info["fired"]:
        ranked = H.reorder(ranked, root, info["answer"])
    ranking = [(s, members[g]) for s, g in ranked]
    if not C.answers(combo[6], top_score, fitted or {}):
        return None, ranking, info
    return store["ids"][info["answer"]], ranking, info
