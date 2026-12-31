"""How Korean words change in a sentence: the particle a noun takes and the endings of a verb.

A particle has two forms, one after a consonant and one after a vowel ("은" and "는"). A verb is given as dictionaries have it ("굽다") with
the ending it is to take: "지", "는", "은" (done), "을" (to be done), "아" (and so), "았다" (did), "ㄴ다" (does), "면" (if), "려고" (in order to). The verbs
that go their own way are told by their last syllable, and the few that share it and do not are listed (source: the usual school grammar).
"""

import re

FIRST, VOWELS, FINALS = 19, 21, 28
BASE = 0xAC00
NONE, N, D, L, B, S, SS, H = 0, 4, 7, 8, 17, 19, 20, 27  # what a syllable may end in, by the numbers Unicode gives
A, AE, YA, EO, E, YEO, O, WA, WAE, OE, U, WO, EU, I = 0, 1, 2, 4, 5, 6, 8, 9, 10, 11, 13, 14, 18, 20  # and its vowels
HANGUL = re.compile("[가-힣]")
PARTICLES = {"은": "는", "이": "가", "을": "를", "과": "와", "으로": "로", "이나": "나", "이랑": "랑", "아": "야", "으로서": "로서", "으로도": "로도", "으로만": "로만", "으로는": "로는", "으로부터": "로부터"}
SELF = {"나": ("내가", "내"), "너": ("네가", "네"), "저": ("제가", "제")}
SOFT_B = frozenset("입 잡 씹 뽑 접 집 업 꼽 좁 헤집 뒤집 꼬집 손꼽 붙잡".split())  # these keep their ㅂ, all others turn it into 우: 눕다, 누워
TURNED_D = frozenset("걷 듣 싣 깨닫 긷 일컫 눋 붇 묻".split())  # and these turn ㄷ into ㄹ: 걷다, 걸어. What one buries is 파묻다, which does not
LOST_S = frozenset("짓 붓 긋 낫 잇 젓 퍼붓 휘젓 내젓".split())  # these lose ㅅ: 짓다, 지어
KEPT_H = frozenset("좋 넣 놓 쌓 낳 찧 닿 빻 땋 내놓 집어넣 채워넣 내려놓 그만놓".split())  # these keep ㅎ, colours do not: 빨갛다, 빨간
PLAIN_REU = frozenset("치르 따르 들르 우러르 다다르".split())  # 따르다, 따라, but 자르다, 잘라
REO = frozenset("이르 푸르".split())  # 푸르다, 푸르러
PLAIN_I = frozenset("비 피 기 띠 시 삐".split())  # by themselves these keep their vowel: 비다, 비어


def parts(syllable: str) -> tuple[int, int, int]:
    n = ord(syllable) - BASE
    return n // (VOWELS * FINALS), n // FINALS % VOWELS, n % FINALS


def put(first: int, vowel: int, final: int) -> str:
    return chr(BASE + (first * VOWELS + vowel) * FINALS + final)


def romanized(name: str) -> str:
    """A name in Latin letters, syllable by syllable, as the official rules of 2000 write names: 민수 is Minsu, 서연 Seoyeon."""
    first = "g kk n d tt r m b pp s ss  j jj ch k t p h".split(" ")
    vowels = "a ae ya yae eo e yeo ye o wa wae oe yo u wo we wi yu eu ui i".split(" ")
    finals = " k k k n n n t l k m l l l p l m p p t t ng t t k t p t".split(" ")
    out = "".join(first[a] + vowels[b] + finals[c] for a, b, c in map(parts, name))
    out = re.sub(r"lr|l(?=[aeiouwy])", lambda m: "ll" if m[0] == "lr" else "r", out)  # 설란 is Seollan, 별이 Byeori
    return out[:1].upper() + out[1:]


def ends(text: str) -> int | None:
    """What the word ends in when it is said, `None` for a word that is not written in Korean. What stands in brackets is not said. Letters
    that are said one by one and numbers go by their Korean names: UFO가, 3을."""
    word = text.partition("(")[0].rstrip('"”’\' ')
    last = word[-1:]
    if HANGUL.match(last):
        return parts(last)[2]
    if last.isdigit():
        zeros = len(word) - len(word.rstrip("0"))
        return parts("영십백천만"[min(zeros, 4) if re.search(r"[1-9]0+$", word) else 0] if zeros else "영일이삼사오육칠팔구"[int(last)])[2]
    return parts({"L": "엘", "M": "엠", "N": "엔", "R": "알"}.get(last, "이"))[2] if re.search(r"(?<![A-Za-z])[A-Z]+$", word) else None


def particle(word: str, which: str) -> str:
    """The word with its particle, named by the form it has after a consonant: 우산은, 의자는, 연필로. Forms of 이다 lose their first sound
    after a vowel: 우산이라서, 의자라서. I, you and my humble self have forms of their own: 내가, not 나가."""
    if " " in which:  # "을 위해"
        return f"{particle(word, which.partition(' ')[0])} {which.partition(' ')[2]}"
    before, _, last = word.rpartition(" ")
    if which in ("이", "의") and last in SELF:
        return f"{before} {SELF[last][which == '의']}".strip()
    final = ends(word)
    if which in PARTICLES:
        after = PARTICLES[which]
        if final is None:
            return f"{word}{which}({after})"
        return word + (after if final == NONE or final == L and which.startswith("으로") else which)
    if which.startswith("이었"):
        return word + ("였" + which[2:] if final == NONE else which)
    if which.startswith("이") and which[1:2] in ("라", "다", "고", "며", "던", "란", "든", "니", "지", "면", "야", "자", "여", "나") and final == NONE:
        return word + which[1:]
    return word + which


def stem(verb: str) -> str:
    return verb.removesuffix("다")


def last_of(stem_: str, known: frozenset[str]) -> bool:
    """Is it one of those, be it by itself or at the end of a longer one: 깨닫다, 뒤집다?"""
    word = stem_.split(" ")[-1]
    return any(word == k or len(word) > len(k) and word.endswith(k) for k in known)


def soft(stem_: str) -> str:
    """The stem before a vowel, where it is not as it is written: 돕 is 도우, 걷 is 걸, 짓 is 지. A sign after it tells that a consonant has gone."""
    head, (first, vowel, final) = stem_[:-1], parts(stem_[-1])
    word = stem_.split(" ")[-1]
    if final == B and not last_of(stem_, SOFT_B):
        return head + put(first, vowel, NONE) + "우"
    if final == D and (last_of(stem_, TURNED_D - {"묻", "걷"}) or word in ("묻", "걷", "거닐") or word.endswith(("걷",))):
        return head + put(first, vowel, L) + "|"
    if final == S and last_of(stem_, LOST_S):
        return head + put(first, vowel, NONE) + "|"
    if final == H and not last_of(stem_, KEPT_H):
        return head + put(first, vowel, NONE) + "*"
    return stem_


def with_eu(stem_: str, ending: str) -> str:
    """The endings that want 으 after a consonant: ㄴ, ㄹ, 면, 려고, 니까."""
    soft_ = soft(stem_)
    gone, plain = soft_[-1] in "|*", soft_.rstrip("|*")
    head, (first, vowel, final) = plain[:-1], parts(plain[-1])
    joined = {"ㄴ": N, "ㄹ": L, "ㅂ": B}.get(ending[0])
    if soft_.endswith("*"):  # 빨간, 빨갈, 빨가면
        gone = False
    if final == L and not gone:
        if ending[0] in "ㄴㅂ니시":  # 만든, 팝니다, 노니까
            return head + put(first, vowel, joined or NONE) + ending[1 if joined else 0:]
        return plain + (ending[1:] if ending[0] == "ㄹ" else ending)
    if final == NONE and not gone:
        return head + put(first, vowel, joined) + ending[1:] if joined is not None else plain + ending
    return plain + (put(11, EU, joined) + ending[1:] if joined is not None else "으" + ending)


def with_a(stem_: str, final_: int = NONE) -> str:
    """The stem with 아 or 어, and that with another sound at its end: 가, 봐, 마셔, 잘라, 도와, 했."""
    soft_ = soft(stem_)
    word = stem_.split(" ")[-1]
    if soft_.endswith("*"):  # 빨개
        plain = soft_[:-1]
        first, vowel, _ = parts(plain[-1])
        return plain[:-1] + put(first, AE if vowel in (A, EO) else vowel + 1, final_)
    gone, plain = soft_.endswith("|"), soft_.rstrip("|")
    head, (first, vowel, final) = plain[:-1], parts(plain[-1])
    if stem_.endswith("하"):
        return head + put(first, AE, final_)
    if stem_.endswith(("색이", "적이", "투성이")):  # 파란색이었다, 치명적이었다, 먼지투성이였다: these say what something is
        return plain + put(11, YEO if stem_.endswith("투성이") else EO, final_)
    if final == NONE and not gone:
        if len(word) > 1 and word.endswith("르") and not last_of(stem_, PLAIN_REU):
            if word in REO:
                return stem_ + put(5, EO, final_)
            before, (f, v, _) = head[:-1], parts(head[-1])
            return before + put(f, v, L) + put(5, A if v in (A, O) else EO, final_)
        if soft_ != stem_:  # 도와, 누워
            f, v, _ = parts(plain[-2])
            return head + put(11, WA if v == O and len(stem_.split(" ")[-1]) == 1 else WO, final_)
        if vowel == EU:  # 써, 아파
            of = parts(head[-1])[1] if head and HANGUL.match(head[-1]) else None
            return head + put(first, A if of in (A, O) else EO, final_)
        joined = None if word in PLAIN_I else {A: A, EO: EO, AE: AE, E: E, YEO: YEO, O: WA, U: WO, I: YEO, OE: WAE}.get(vowel)
        if joined is not None:
            return head + put(first, joined, final_)
    return plain + put(11, A if vowel in (A, YA, O) else EO, final_)


def inflect(verb: str, ending: str) -> str:
    """The verb with this ending."""
    s = stem(verb)
    if ending.startswith("ㅂ니") and parts(s[-1])[2] not in (NONE, L):
        return s + "습" + ending[1:]
    if ending[0] in "은을":  # 은, 을, 을까, 을 때마다
        return with_eu(s, ("ㄴ" if ending[0] == "은" else "ㄹ") + ending[1:])
    if ending[0] in "ㄹㅂ면려니며러" and ending != "니?" or ending == "라고":
        return with_eu(s, ending)
    if ending[0] == "ㄴ" and not ending.startswith("ㄴ다"):  # 큰가, 투명한지, but 살아 있는지
        return s + "는" + ending[1:] if s.endswith(("있", "없")) else with_eu(s, ending)
    if ending[0] == "았":
        return with_a(s, SS) + ending[1:]
    if ending[0] == "아":
        return with_a(s) + ending[1:]
    head, (first, vowel, final) = s[:-1], parts(s[-1])
    if ending.startswith("ㄴ다") and s.endswith(("있", "없")):  # 살아 있다, 재미있다: these tell how something is
        return s + ending[1:]
    if ending.startswith("ㄴ다"):
        if final in (NONE, L):
            return head + put(first, vowel, N) + ending[1:]
        return s + "는" + ending[1:]
    if ending[0] in "는네나냐느" and final == L:  # 도는, 도네, 사느니
        return head + put(first, vowel, NONE) + ending
    return s + ending


SHORT = {U: WO, O: WA, OE: WAE, AE: AE, E: E, I: YEO}  # what a vowel becomes that 어 or 아 joins


def shortened(text: str) -> str:
    """As one says it: 두었다 is 뒀다, 되었다 됐다, 하였다 했다, 되어 돼, 주어 줘."""
    def one(m: re.Match[str]) -> str:
        first, vowel, final = parts(m[1])
        if m[1] == "하" and m[2] in "였여":
            return "했" if m[2] == "였" else "해"
        into = SHORT.get(vowel) if final == NONE and (m[2] in "었어" or m[2] in "았아" and vowel == O) else None
        return put(first, into, SS if m[2] in "었았" else NONE) if into is not None else m[0]

    return re.sub("([가-힣])([었았였어아여])", one, text)


OPENED = {A: (EU,), EO: (EU,), AE: (A, EO), YEO: (I,), WA: (O,), WO: (U,), WAE: (OE,)}  # what a vowel may have been before 아 or 어 joined it


def stems(word: str, ending: str) -> list[str]:
    """The verbs, as dictionaries would have them, that this could be with this ending: 걸을 is of 걷다 and of 걸다. Whether there is such
    a verb only a dictionary tells."""
    out: dict[str, None] = {}
    short = shortened(word)
    for n in range(1, len(word) + 1):
        head, last = word[: n - 1], word[n - 1]
        if not HANGUL.match(last):
            continue
        first, vowel, final = parts(last)
        tried = [head + put(first, v, f) for v in (vowel, *OPENED.get(vowel, ())) for f in dict.fromkeys((final, NONE, L, D, S, B, H))]
        if head and HANGUL.match(head[-1]):
            f, v, own = parts(head[-1])
            tried += [head[:-1] + put(f, v, B)] if own == NONE else [head[:-1] + put(f, v, NONE) + "르"] if own == L else []
        for stem_ in tried:
            if HANGUL.match(stem_[-1]) and shortened(inflect(stem_ + "다", ending)) == short:
                out[stem_ + "다"] = None
    return list(out)
