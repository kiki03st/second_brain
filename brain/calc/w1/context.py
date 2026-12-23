"""Evidence from the memories around a memory: the turn before and after it in the same session."""

import re

import numpy as np

from brain.calc.harness import dialogue


def neighbours(ids, runs, author):
    """(previous, next) position of each memory among the turns of its run, -1 at the ends: within one
    run the memories in natural id order are the turns of a conversation (as the harness reads
    them). Only an attributed store (one with speakers) has neighbours: notes and paragraphs are not
    a sequence of turns."""
    n = len(runs)
    prev, nxt = np.full(n, -1), np.full(n, -1)
    if not any(a is not None for a in author):
        return prev, nxt
    by_run = {}
    for p, r in enumerate(runs):
        by_run.setdefault(r, []).append(p)
    for seq in by_run.values():
        seq.sort(key=lambda p: dialogue.natural_key(ids[p]))
        for a, b in zip(seq, seq[1:]):
            nxt[a], prev[b] = b, a
    return prev, nxt


def spread(scores, prev, nxt, back, ahead):
    """score + back * score(previous turn) + ahead * score(next turn), rows are questions."""
    pad = np.concatenate([scores, np.zeros((scores.shape[0], 1))], axis=1)
    return scores + back * pad[:, prev] + ahead * pad[:, nxt]


_FIRST = re.compile(r"\b(?:i|i'm|i've|i'd|i'll|me|my|mine|myself|we|we're|we've|we'd|we'll|us|our|ours)\b", re.I)
_SECOND = re.compile(r"\b(?:you|you're|you've|you'd|you'll|your|yours|yourself)\b", re.I)


def listener_only(text):
    """True for a turn that speaks to the other person and says nothing about its own author: a
    second-person pronoun and no first-person one (English; the rule as Recallix states it)."""
    body = dialogue.body(text).replace("\u2019", "'")
    return bool(_SECOND.search(body)) and not _FIRST.search(body)
