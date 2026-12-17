"""English (Latin-script) token handling for the lexical arm: a closed function-word list and the
Porter (1980) stemmer.

Kiwi tags every Latin-script word SL and keeps it, so in English text BM25 matched on "what",
"did", "it" as much as on content words, and "jog"/"jogging" were different terms. Both rules here
are language-general: the stop list is the usual closed class of English function words (articles,
pronouns, auxiliaries, prepositions, conjunctions, wh-words, contraction fragments), and the
stemmer is Porter's published algorithm. Neither depends on any data set.

Two surface rules make one word one term before stemming (also data-independent):
  - Kiwi leaves a sentence-final period glued to the last word ("home." / "wait..."), so that word
    escaped the stop list and the stemmer and never matched its unpunctuated form. Trailing dots
    are stripped from an otherwise alphabetic token; abbreviations with inner dots ("u.s.",
    "e.g.") are not alphabetic and stay whole.
  - Porter only strips regular suffixes, so irregular past forms never met their verb
    (went/go, won/win, saw/seen/see). The standard table of common English irregular verbs maps
    each past and past-participle form to its base before stemming. A form that is itself the base
    of another verb in the table (e.g. "lay", past of "lie") is left alone.
  - Contraction fragments ("don", "won", "isn" ...) are dropped only where the rest of the contraction
    really follows (the next token is "t"); elsewhere "won" is the past of "win".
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
    "s", "t", "d", "ll", "m", "re", "ve",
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


# "<fragment> ' t": the negative contractions Kiwi splits at the apostrophe; a fragment is dropped
# only when "t" follows it.
NEGATIVE_FRAGMENTS = frozenset((
    "don", "didn", "doesn", "isn", "aren", "wasn", "weren", "won", "wouldn", "couldn",
    "shouldn", "haven", "hasn", "hadn", "ain", "mustn", "needn", "mightn", "shan",
))

# Common English irregular verbs: base, simple past, past participle (a "/" separates variants).
# The usual reference table of English grammars; the be / have / do forms are stop words anyway.
_IRREGULAR = """
arise arose arisen|awake awoke awoken|bear bore borne/born|beat beat beaten|become became become|
begin began begun|bend bent bent|bet bet bet|bind bound bound|bite bit bitten|bleed bled bled|
blow blew blown|break broke broken|breed bred bred|bring brought brought|build built built|
burn burnt burnt|burst burst burst|buy bought bought|catch caught caught|choose chose chosen|
cling clung clung|come came come|cost cost cost|creep crept crept|cut cut cut|deal dealt dealt|
dig dug dug|draw drew drawn|dream dreamt dreamt|drink drank drunk|drive drove driven|
eat ate eaten|fall fell fallen|feed fed fed|feel felt felt|fight fought fought|find found found|
flee fled fled|fly flew flown|forbid forbade forbidden|forget forgot forgotten|
forgive forgave forgiven|freeze froze frozen|get got got/gotten|give gave given|go went gone|
grind ground ground|grow grew grown|hang hung hung|hear heard heard|hide hid hidden|hit hit hit|
hold held held|hurt hurt hurt|keep kept kept|kneel knelt knelt|know knew known|lay laid laid|
lead led led|lean leant leant|leap leapt leapt|learn learnt learnt|leave left left|lend lent lent|
let let let|lie lay lain|light lit lit|lose lost lost|make made made|mean meant meant|
meet met met|pay paid paid|prove proved proven|put put put|quit quit quit|read read read|
ride rode ridden|ring rang rung|rise rose risen|run ran run|say said said|see saw seen|
seek sought sought|sell sold sold|send sent sent|set set set|sew sewed sewn|shake shook shaken|
shine shone shone|shoot shot shot|show showed shown|shrink shrank shrunk|shut shut shut|
sing sang sung|sink sank sunk|sit sat sat|sleep slept slept|slide slid slid|speak spoke spoken|
speed sped sped|spend spent spent|spill spilt spilt|spin spun spun|spit spat spat|
spread spread spread|spring sprang sprung|stand stood stood|steal stole stolen|stick stuck stuck|
sting stung stung|stink stank stunk|strike struck struck|string strung strung|strive strove striven|
swear swore sworn|sweep swept swept|swell swelled swollen|swim swam swum|swing swung swung|
take took taken|teach taught taught|tear tore torn|tell told told|think thought thought|
throw threw thrown|understand understood understood|wake woke woken|wear wore worn|
weave wove woven|weep wept wept|win won won|wind wound wound|withdraw withdrew withdrawn|
write wrote written
"""


def _irregular_table(text):
    """{past or participle form: base}, without forms that are themselves a base in the table."""
    rows = [r.split() for r in text.replace("\n", "").split("|") if r.strip()]
    bases = {r[0] for r in rows}
    out = {}
    for base, *forms in rows:
        for f in "/".join(forms).split("/"):
            if f != base and f not in bases:
                out[f] = base
    return out


IRREGULAR = _irregular_table(_IRREGULAR)


def surface(token):
    """A Latin-script token without the sentence-final dots that Kiwi leaves attached."""
    if token.endswith("."):
        bare = token.rstrip(".")
        if bare.isalpha():
            return bare
    return token


def normalise(tokens):
    """Latin-script tokens: trailing sentence dots stripped, function words (and negative
    contraction fragments followed by "t") dropped, irregular verb forms mapped to their base, the
    rest stemmed. Other tokens unchanged."""
    out = []
    for k, t in enumerate(tokens):
        if is_latin(t):
            t = surface(t)
            if t.isalpha():
                if t in STOPWORDS:
                    continue
                if (t in NEGATIVE_FRAGMENTS and k + 1 < len(tokens)
                        and surface(tokens[k + 1]) == "t"):
                    continue
                t = stem(IRREGULAR.get(t, t))
        out.append(t)
    return out
