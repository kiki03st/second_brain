"""Which kind of question somebody asks, from how they put it: "우산으로 뭘 할 수 있을까?" asks for uses of an umbrella, "What if cats could
talk?" for what would follow. The ways of putting it stand in `asked.toml`.
"""

import re
import tomllib
from collections.abc import Iterator

from brain.calc.creative.forms import do
from brain.calc.creative.words import LISTS

ENDS = {"[ㅆ]": 20, "[ㄴ]": 4, "[ㄹ]": 8}  # what stands in `asked.toml` for every syllable that ends in the letter, and the place of that letter among the last ones


def written(way: str) -> re.Pattern:
    """A way of putting a question, ready to be looked for."""
    for short, last in ENDS.items():
        way = way.replace(short, "[" + "".join(chr(code) for code in range(0xAC00 + last, 0xD7A4, 28)) + "]")
    return re.compile(way, re.I)


TABLE = tomllib.loads((LISTS / "asked.toml").read_text(encoding="utf-8"))
WAYS = [(kind, written(way)) for kind, way in TABLE["ways"]]
ENGLISH = [(kind, re.compile(way, re.I), form) for kind, way, form in TABLE["english"]]
NOT_YET = [(re.compile(way), answer) for way, answer in TABLE["not_yet"].items()]  # what is asked for and not done here
WANTING = TABLE["wanting"]  # what is said where a question does not say what it is about
IDLE = frozenset(TABLE["idle"]["words"].split())
FIRST_WORDS = re.compile(r"^(?:(?:어|음|아|자|참|오|와)[,.!~]+ ?|(?:저기|저기요|있잖아|있잖아요|얘들아|여러분|안녕|안녕하세요|그럼|그러면|근데|그런데|아참)[,.!~ ]+)+")  # what one says before one asks
LITTLE = ("a", "an", "the", "and")  # what stands between the words of a list. In a tune A is a note
PARTICLES = ("이랑", "으로", "에게", "이", "가", "은", "는", "을", "를", "의", "와", "과", "랑", "로", "에", "도")  # the longer ones first
AROUND = " \t\n\"'“”‘’`"
QUOTED = re.compile(r"[\"'“‘「『<]([^\"'”’」』>]{1,12})[\"'”’」』>]")
TALES = re.compile(r"이야기|동화|소설|스토리|콩트|\bstory\b", re.I)
THESE = re.compile(r"(?:^|(?<= ))(?:이|그|저|위|위의) (?=(?:두|세|네|다섯|여섯|\d+) ?(?:가지|개)?(?:의)? ?(?:낱말|단어|키워드))")  # 이 세 낱말: no tooth
FILLING = re.compile(r"^(?:다음|아래|주어진|세|네|두|다섯|여섯|\d+|모두|전부|다|함께|같이|꼭|반드시|각각|그리고|낱말|단어|키워드)(?: ?(?:가지|개))?(?:들)?(?:이|가|을|를|은|는|으로|로|의|도)?$")  # around the words of a list


OBJECT = re.compile(r"^(?:[^,]+, )?((?:\S+ )??(?!(?:가을|마을|노을) )\S+[을를]) \S.*$")  # what is spoken of, and what it is to be is another thing: 얼음컵을 화분으로


def readings(text: str) -> Iterator[tuple[str, list[str]]]:
    """The kinds it may be of and what it is asked about, one word, several, or the whole sentence, the likeliest first."""
    if TALES.search(text) and len(quoted := QUOTED.findall(text)) > 1:  # '책', '강', '직원'을 넣어 짧은 이야기를
        yield "story", quoted
    text = THESE.sub("", FIRST_WORDS.sub("", " ".join(text.split()).strip(AROUND)))
    plain = text.rstrip("?!. " + AROUND) if not re.search(r"(?:\.\.\.|…)$", text) else text
    for kind, way in WAYS:
        if m := way.search(plain):
            got = m.groupdict()
            if got.get("list"):
                words = re.split(r"[,\s|]+" if kind == "tune" else r"[,.·/\s|]+", got["list"] if kind == "tune" else re.sub(f"[{AROUND.strip()}]", "", got["list"]))
                words = [w for w in words if w and (kind == "tune" or w.lower() not in LITTLE and not FILLING.match(w))]
                if words:
                    yield kind, words
            elif got.get("as"):
                yield kind, [got["x"].strip(AROUND), re.sub(r"^.*(?:대신(?:에)?|아니라|아닌|말고|빼고|외에),? ", "", got["as"].strip(AROUND))]
            elif got.get("of"):
                yield from ((kind, [x]) for x in topics(got["of"], text))
            else:
                yield kind, [OBJECT.sub(r"\1", got["x"].strip(AROUND))] if got.get("x") else [text]


def plainly(text: str) -> tuple[str, str] | None:
    """The kind of an English question that is put in another way than the engine reads, and the sentence it reads: "What if bread could
    fly?" for "If bread could fly, how would people travel on it?". None where it is put so already, or in Korean."""
    text = " ".join(text.split()).strip(AROUND)
    if re.search("[가-힣]", text):
        return None
    for kind, way, form in ENGLISH:
        if m := way.search(text if re.search(r"(?:\.\.\.|…)$", text) else text.rstrip("?!. " + AROUND)):
            said = {name: got.strip(AROUND + ",") for name, got in m.groupdict().items() if got}
            said |= {"do": do(said["do"])} if "do" in said else {}
            said |= {"that": re.sub(r"\bcan\b", "could", said["that"])} if kind == "whatif" and "that" in said else {}
            whole = form.format(**said)
            return kind, whole if form.startswith("{do}") else whole[:1].upper() + whole[1:]
    return None


def topics(said: str, text: str) -> Iterator[str]:
    """What a poem may be about that is asked for with "콩을 보고 느낀 점을 시로", the likeliest first: what stands before the word for it, then
    the nouns of the whole request in their order, first those with a particle. 느낌 and the like are not what it is about."""
    idle = lambda word: any(name in IDLE for name in names(word))
    words = [w for w in (w.strip(AROUND) for w in re.split(r"[ ,.!?]+", text)) if w and not idle(w)]
    last = said.split(" ")[-1].strip(AROUND + ",")
    if re.search(r"[을를]$", last) and not idle(last):
        yield last
    yield from (w for w in words if re.search(r"..[은는]$|.[이가을를의과와에]$", w))
    yield from (w for w in words if len(w) > 1 and not re.search(r"[은는한던]$", w))
    yield from (w for w in words if len(w) == 1)


def read(text: str) -> tuple[str, list[str]] | None:
    """The likeliest of them. None where it cannot be told."""
    return next(readings(text), None)


def wanting(text: str) -> str | None:
    """What is said to somebody who asks for a poem, a tale or a way and does not say of what or what for."""
    if re.search(r"이야기|동화|소설|스토리|콩트", text) and re.search(r"(?:지어|만들|써|쓰|들려|해)", text):
        return WANTING["story"]
    if re.search(r"(?:^|\s)(?:동시|자유시|시)(?:를|로|처럼|\s|$)", text):
        return WANTING["poem"]
    if re.search(r"방법|아이디어|발명", text):
        return WANTING["improve"]
    if re.match(r"(?:무엇|뭐|뭘|어디)(?:에|로|으로|을)? ?(?:\S+ )?(?:쓸|쓰|쓴|사용|활용|이용)", text):
        return WANTING["uses"]
    return None


def pointing(name: str) -> bool:
    """Does it only point at something: this, that thing?"""
    return re.fullmatch(r"(?:이|그|저) ?(?:거|것|걸|게|물건|것들|아이|친구)|이거|그거|저거|이것|그것|저것|여기|거기|저기|이걸|그걸", name.strip()) is not None


def names(word: str) -> list[str]:
    """What a word may be the name of: itself, in Korean what is left without its particle, "우산" of "우산으로", and in both what is
    left without what comes before, "tire" of "an old tire", "양말" of "헌 양말을"."""
    parts = word.split()
    rests = [" ".join(parts[n:]) for n in range(len(parts))]
    if re.search("[가-힣]", word):
        return [name for rest in rests for name in (rest, *(rest.removesuffix(p) for p in PARTICLES if rest.endswith(p) and len(rest) > len(p) and not (p == "로" and rest.endswith("으로"))))]
    return rests
