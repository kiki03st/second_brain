"""Character bigrams of Hangul words: a second lexical index that does not depend on how the
morphological analyser cut a word (names, new words, compounds)."""

import re

_HANGUL = re.compile(r"[\uac00-\ud7a3]+")


def bigrams(text):
    """Every two-character piece of each run of Hangul syllables; a single syllable stands for itself."""
    out = []
    for w in _HANGUL.findall(text):
        out.extend(w[i:i + 2] for i in range(len(w) - 1)) if len(w) > 1 else out.append(w)
    return out
