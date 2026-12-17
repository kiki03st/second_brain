"""English (Latin-script) token handling for the lexical arm: a closed function-word list and the
Porter (1980) stemmer.

Kiwi tags every Latin-script word SL and keeps it, so in English text BM25 matched on "what",
"did", "it" as much as on content words, and "jog"/"jogging" were different terms. Both rules here
are language-general: the stop list is the usual closed class of English function words (articles,
pronouns, auxiliaries, prepositions, conjunctions, wh-words, contraction fragments), and the
stemmer is Porter's published algorithm. Neither depends on any data set.
"""

import functools

# The closed class of English function words, one per literal.
STOPWORDS = frozenset((
    # articles, determiners, quantifiers
    "a", "an", "the", "this", "that", "these", "those", "some", "any", "each", "every", "all",
    "both", "either", "neither", "no", "none", "such", "other", "another", "own", "same",
    "much", "many", "more", "most", "few", "less", "least", "several", "enough",
    # pronouns
    "i", "me", "my", "mine", "myself", "we", "us", "our", "ours", "ourselves",
    "you", "your", "yours", "yourself", "yourselves", "he", "him", "his", "himself",
    "she", "her", "hers", "herself", "it", "its", "itself", "they", "them", "their", "theirs",
    "themselves", "one", "ones", "someone", "something", "anyone", "anything", "everyone",
    "everything", "nobody", "nothing", "somebody", "anybody", "everybody",
    # auxiliaries and modals
    "am", "is", "are", "was", "were", "be", "been", "being", "do", "does", "did", "doing",
    "done", "have", "has", "had", "having", "will", "would", "shall", "should", "can", "could",
    "may", "might", "must", "ought",
    # wh-words
    "what", "which", "who", "whom", "whose", "when", "where", "why", "how", "whatever",
    "whichever", "whoever", "whenever", "wherever", "however",
    # prepositions
    "about", "above", "across", "after", "against", "along", "among", "around", "at", "before",
    "behind", "below", "beneath", "beside", "besides", "between", "beyond", "by", "despite",
    "down", "during", "except", "for", "from", "in", "inside", "into", "near", "of", "off",
    "on", "onto", "out", "outside", "over", "past", "per", "since", "through", "throughout",
    "till", "to", "toward", "towards", "under", "underneath", "until", "up", "upon", "via",
    "with", "within", "without",
    # conjunctions and connectives
    "and", "or", "but", "nor", "so", "yet", "if", "then", "than", "because", "as", "while",
    "whether", "though", "although", "unless", "also", "too", "very", "just", "only", "even",
    "still", "again", "ever", "here", "there", "now", "not", "else", "instead", "rather",
    "quite", "really",
    # contraction fragments left after splitting at the apostrophe
    "s", "t", "d", "ll", "m", "re", "ve", "don", "didn", "doesn", "isn", "aren", "wasn",
    "weren", "won", "wouldn", "couldn", "shouldn", "haven", "hasn", "hadn",
    # interjections and fillers
    "oh", "ah", "um", "uh", "yeah", "yes", "ok", "okay", "hey", "hi", "wow", "lol",
))


def is_latin(token):
    """True for an all-ASCII token holding a letter (Kiwi's SL words)."""
    return token.isascii() and any(c.isalpha() for c in token)


# ---------------------------------------------------------------- Porter (1980)

_VOWELS = frozenset("aeiou")


def _cons(w, i):
    c = w[i]
    if c in _VOWELS:
        return False
    if c == "y":
        return i == 0 or not _cons(w, i - 1)
    return True


def _m(stem):
    """Porter's measure: the number of VC sequences in `stem`."""
    n, i, L = 0, 0, len(stem)
    while i < L and _cons(stem, i):
        i += 1
    while i < L:
        while i < L and not _cons(stem, i):
            i += 1
        if i >= L:
            break
        while i < L and _cons(stem, i):
            i += 1
        n += 1
    return n


def _has_vowel(stem):
    return any(not _cons(stem, i) for i in range(len(stem)))


def _double_cons(w):
    return len(w) >= 2 and w[-1] == w[-2] and _cons(w, len(w) - 1)


def _cvc(w):
    """Ends consonant-vowel-consonant, the last not w, x or y."""
    return (len(w) >= 3 and _cons(w, len(w) - 1) and not _cons(w, len(w) - 2)
            and _cons(w, len(w) - 3) and w[-1] not in "wxy")


def _replace(w, rules, min_m):
    """Apply the first rule whose suffix ends `w`; the replacement happens only if the stem's
    measure exceeds `min_m`. Returns the (possibly unchanged) word."""
    for suf, rep in rules:
        if w.endswith(suf):
            stem = w[:len(w) - len(suf)]
            return stem + rep if _m(stem) > min_m else w
    return w


_STEP2 = (("ational", "ate"), ("tional", "tion"), ("enci", "ence"), ("anci", "ance"),
          ("izer", "ize"), ("abli", "able"), ("alli", "al"), ("entli", "ent"), ("eli", "e"),
          ("ousli", "ous"), ("ization", "ize"), ("ation", "ate"), ("ator", "ate"),
          ("alism", "al"), ("iveness", "ive"), ("fulness", "ful"), ("ousness", "ous"),
          ("aliti", "al"), ("iviti", "ive"), ("biliti", "ble"))
_STEP3 = (("icate", "ic"), ("ative", ""), ("alize", "al"), ("iciti", "ic"), ("ical", "ic"),
          ("ful", ""), ("ness", ""))
_STEP4 = ("al", "ance", "ence", "er", "ic", "able", "ible", "ant", "ement", "ment", "ent",
          "ion", "ou", "ism", "ate", "iti", "ous", "ive", "ize")


@functools.lru_cache(maxsize=None)
def stem(w):
    """Porter's stem of a lowercased English word."""
    if len(w) <= 2 or not w.isalpha():
        return w
    # 1a
    if w.endswith("sses"):
        w = w[:-2]
    elif w.endswith("ies"):
        w = w[:-2]
    elif w.endswith("ss"):
        pass
    elif w.endswith("s"):
        w = w[:-1]
    # 1b
    extra = False
    if w.endswith("eed"):
        if _m(w[:-3]) > 0:
            w = w[:-1]
    elif w.endswith("ed") and _has_vowel(w[:-2]):
        w, extra = w[:-2], True
    elif w.endswith("ing") and _has_vowel(w[:-3]):
        w, extra = w[:-3], True
    if extra:
        if w.endswith(("at", "bl", "iz")):
            w += "e"
        elif _double_cons(w) and w[-1] not in "lsz":
            w = w[:-1]
        elif _m(w) == 1 and _cvc(w):
            w += "e"
    # 1c
    if w.endswith("y") and _has_vowel(w[:-1]):
        w = w[:-1] + "i"
    # 2, 3
    w = _replace(w, _STEP2, 0)
    w = _replace(w, _STEP3, 0)
    # 4
    for suf in _STEP4:
        if w.endswith(suf):
            s = w[:len(w) - len(suf)]
            if _m(s) > 1 and (suf != "ion" or s.endswith(("s", "t"))):
                w = s
            break
    # 5a
    if w.endswith("e"):
        s = w[:-1]
        if _m(s) > 1 or (_m(s) == 1 and not _cvc(s)):
            w = s
    # 5b
    if _m(w) > 1 and _double_cons(w) and w.endswith("l"):
        w = w[:-1]
    return w


def normalise(tokens):
    """Latin-script tokens: function words dropped, the rest stemmed. Other tokens unchanged."""
    out = []
    for t in tokens:
        if is_latin(t) and t.isalpha():
            if t in STOPWORDS:
                continue
            t = stem(t)
        out.append(t)
    return out
