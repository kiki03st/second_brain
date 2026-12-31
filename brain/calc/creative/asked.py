"""Which kind of question somebody asks, from how they put it: "우산으로 뭘 할 수 있을까?" asks for uses of an umbrella, "What if cats could
talk?" for what would follow. The ways of putting it stand in `asked.toml`.
"""

import re
import tomllib
from collections.abc import Iterator

from brain.calc.creative.forms import do
from brain.calc.creative.hangul import inflect, particle, stems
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


SERVES = r"(?:쓸|써볼|써 볼|써먹을|사용할|사용해 볼|사용해볼|이용할|이용해 볼|이용해볼|활용할|활용해 볼|활용해볼|삼을)"  # can it be used so
HOW = r"(?:어떻게 하면|어떻게|혹시|과연|정말|진짜|한번|한 번)"


def settled(text: str) -> str:
    """A Korean question about what a thing would do for, as the ways of `asked.toml` put it. What is named first and then pointed at is
    said once (주전자: 이 주전자로, 선풍기, 이걸로), and "how" is left out where somebody asks whether it can be used so."""
    case = {"을": "을", "를": "을", "으로": "으로", "로": "으로", "은": "은", "는": "은"}
    text = re.sub(r"(?<!\S)그 ?때(?:에|는)?,? (?=\S)", "그때 ", text)
    text = re.sub(r"(?<!\S)나무 가지(?=[^가-힣]|[가를로의는에])", "나뭇가지", text)
    text = re.sub(r"(?<=[, ])혹시 (?=.*(?:쓸|쓰|써|사용|활용|이용))", "", text)
    text = re.sub(r"^(?:[^,.?!]+ )?(\S+), (?:이건|이것은|이거는|그건) (?=.*(?:쓸|쓰|써|사용|활용|이용))", lambda m: f"{particle(m[1], '을')} ", text)  # 주전자, 이건 장난감처럼 쓸 수 있을까
    text = re.sub(r"^[^?]+[.!] (?:이|그) (\S+?(?:을|를|으로|로) .*" + SERVES + " 수)", r"\1", text)  # 정문은 출입구입니다. 이 정문을 어떻게 쓸
    text = re.sub(r"^(\S+(?: \S+)?)[,:] (?:혹시 )?(?:(?:이|그|저|이런) )?(\S+?)(을|를|으로|로|은|는) (?=\S)", lambda m: f"{particle(m[1], case[m[3]])} " if m[1].endswith(m[2]) else m[0], text)
    text = re.sub(r"^([^\s,:]+(?: [^\s,:]+)?)[,:] (?:혹시 )?(?:이걸|그걸|이것|그것|이거|그거)(으로|로|을|를)? (?=\S)", lambda m: f"{particle(m[1], case[m[2] or '을'])} ", text)
    text = re.sub(r"^(\S+), (?:\S+ ){1,6}?\S*[는은] \1(?=[을를로으])", r"\1", text)  # 칫솔, 이를 닦는 데 쓰는 칫솔을 …
    text = re.sub(r"^(\S+)[은는] [^,]+, (?:이걸로|이것으로|그걸로) ", lambda m: f"{particle(m[1], '으로')} ", text)
    text = re.sub(r"^(\S+)[은는] [^,]+, (?:이를|이걸|이것을|그걸) (?=(?:이용|활용|사용)해)", lambda m: f"{particle(m[1], '을')} ", text)  # 망고는 맛있으니까, 이걸 이용해
    text = re.sub(r"(?<=[을를]) (?:이용|활용|사용)해서? (?=(?:\S+ )*?\S+[는은] (?:데|용도))", " ", text)  # 전화를 활용해 말을 전하는 데
    text = re.sub(rf"(?<=[을를은는로] )(?:{HOW} )+(?=(?:\S+ )*?(?:\S+(?:으로|로|처럼|게)|데|데에) (?:\S+ )?{SERVES} 수)", "", text)  # 농구대를 어떻게 하면 울타리로 쓸 수
    text = re.sub(rf"(?<=로 )(?:{HOW} )+(?=(?:\S+ )*?\S+[을를] \S+ 수 있)", "", text)  # 종이컵으로 어떻게 불을 켤 수 있을까
    text = re.sub(r"((?:으로|로|처럼) (?:\S+ ){0,2}?(?:써|사용해|이용해|활용해|신어|입어|삼아)) ?본 적(?:이|은)? ?(?:있|없)\S*$", r"\1 볼 수 있을까", text)  # 책을 베개처럼 써 본 적 있어
    if (m := re.fullmatch(r"(\S+(?:으로|로)) ((?:\S+ ){0,2}?)(\S+?)([을를]?) (\S+기)", text.rstrip("?!. "))) and not m[5].endswith("만들기") and (verb := next(iter(stems(m[5], "기")), None)):  # 핸드폰으로 별자리 찾기
        text = f"{m[1]} {m[2]}{particle(m[3], '을')} {inflect(verb, '을')} 수 있을까?"
    return text


def readings(text: str) -> Iterator[tuple[str, list[str]]]:
    """The kinds it may be of and what it is asked about, one word, several, or the whole sentence, the likeliest first."""
    if TALES.search(text) and len(quoted := QUOTED.findall(text)) > 1:  # '책', '강', '직원'을 넣어 짧은 이야기를
        yield "story", quoted
    text = re.sub(r" [-–—] (?=(?:(?:이|그|위) )?(?:두|세|네|다섯|\d+) ?(?:가지|개|낱말|단어))", ". ", re.sub(r"서로 다른 (?=(?:이 |그 )?(?:두|세|네|다섯) ?(?:가지|개|낱말|단어))", "", " ".join(text.split()).strip(AROUND)))
    text = THESE.sub("", FIRST_WORDS.sub("", text))
    text = settled(text) if re.search("[가-힣]", text) else text
    plain = text.rstrip("?!.: " + AROUND) if not re.search(r"(?:\.\.\.|…)$", text) else text
    asks = re.search(r"\?[" + re.escape(AROUND) + r"\s]*$", text) is not None
    for kind, way in WAYS:
        if asks and r"|\?" in way.pattern:  # for what is no question: 연필을 촛불 대신 켜 본 적 있어? begins no tale
            continue
        if m := way.search(plain):
            got = m.groupdict()
            if got.get("list"):
                words = re.split(r"[,\s|]+" if kind == "tune" else r"[,.·/\s|]+", got["list"] if kind == "tune" else re.sub(f"[{AROUND.strip()}]", "", got["list"]))
                words = [w for w in words if w and (kind == "tune" or w.lower() not in LITTLE and not FILLING.match(w))]
                if words:
                    yield kind, words
            elif got.get("heads"):  # 하늘을 나는 용, 바닷속 보물, 그리고 잃어버린 시간: the dragon, the treasure and the time
                yield kind, [w for part in re.split(r"[,·/]\s*(?:그리고 )?|\s그리고\s|(?<=[가-힣])(?:와|과|랑|하고) ", got["heads"]) if (w := part.strip(AROUND).split(" ")[-1])]
            elif got.get("as"):
                yield kind, [got["x"].strip(AROUND), re.sub(r"^.*(?:대신(?:에)?|아니라|아닌|말고|빼고|외에),? ", "", got["as"].strip(AROUND))]
            elif got.get("scene"):  # what is told before the question
                yield kind, [got["scene"].strip(AROUND + ",")]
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
