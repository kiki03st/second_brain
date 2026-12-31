"""The engine's sentences in Korean.

The engine thinks and writes in English. Its sentences come from frames, so each of them can be said in Korean by the frame it came
from: `data/creative/ko_told.toml` holds the English frames beside the Korean ones. What stands in the open places is put into Korean
by itself, things by their names (`korean.py`) and what one does by the verb and the particle it wants, and takes the particle or the
ending the Korean frame asks for (`hangul.py`). A sentence of which some part is not known is not said at all: `say` gives None.
"""

import re
import tomllib
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

from brain.calc.creative import korean, spin
from brain.calc.creative.forms import DID, ONE, OVER, did, does, doing
from brain.calc.creative.hangul import inflect, particle
from brain.calc.creative.memory import MADE, PERSON, Memory
from brain.calc.creative.stage import ANIMAL, NATURE, PLACE, animals, big, cast, known, named, noun, root, verbs
from brain.calc.creative.words import UNSAID_KO, singulars

TOLD = Path(__file__).resolve().parents[2] / "data" / "creative" / "ko_told.toml"
HEARD = TOLD.with_name("ko_heard.toml")
CASES = ("에게서", "에게", "에서", "에도", "에", "으로", "의", "과", "을", "이", "처럼", "보다", "까지")  # particles that may stand before a verb in the tables
PLACES = ("앞에", "옆에", "밑에", "밑에서", "밑을", "위로", "위에서", "위에", "위를", "뒤에", "안에", "속에", "둘레에", "밑으로", "근처에")  # and words that say where
BEFORE = re.compile(r"^(?:the last|all the|the|a|an|my|our|your|their|his|her|its|some) ")
GIVEN = re.compile(r"^((?:giv(?:e|es|ing)|gave|show(?:s|ed|ing)?|send(?:s|ing)?|sent|bring(?:s|ing)?|brought|lend(?:s|ing)?|lent|offer(?:s|ed|ing)?)) (?:you|me|us) (?!to )")  # to whom something is given goes without saying
TO_DO = (("learn (?:how )?to", "는", " 법을 배우다"), ("forget to", "는", " 것을 잊다"), ("try to", "으려고", " 애쓰다"), ("(?:begin|start) to", "기", " 시작하다"), ("refuse to", "지 않으려", " 하다"), ("promise to", "기로", " 약속하다"))  # verbs with another verb behind them
EVERY = re.compile(r"(every|each|one of) (?:the |my |our |your |their |his |her )?(.+)")
THIS = {"this": "이", "these": "이", "that": "그", "those": "그"}
MANNERS = {  # how something is done
    "to each other": "서로", "more": "더 많이", "less": "덜", "upside down": "거꾸로", "backwards": "거꾸로", "backward": "거꾸로", "sideways": "옆으로", "on one leg": "한 발로", "on all fours": "네 발로", "in circles": "빙빙 돌며",
    "in rhymes": "운을 맞춰", "in slow motion": "느릿느릿", "in secret": "몰래", "with their eyes closed": "눈을 감고", "on their hands": "물구나무서서", "in public": "남들 앞에서",
}
MUCH = {  # who reads more books reads books more: 책을 더 많이 읽다
    "more ": "더 많이 ", "less ": "덜 ", "fewer ": "덜 ", "a lot of ": "많이 ", "lots of ": "많이 ", "plenty of ": "실컷 ", "too much ": "너무 많이 ", "too many ": "너무 많이 ",
}
PRONOUN = frozenset(("it", "them"))
PAIRED = frozenset("glasses woods jeans tights fireworks comics greens overalls tongs droppings checkers loafers teeth scales spectacles shears briefs jacks aids".split())  # things of their own, though said as more than one
SMALL = {  # words in "<..>" of a frame: whatever form they take
    "it": "(?:it|they)", "is": "(?:is|are)", "are": "(?:is|are)", "was": "(?:was|were)", "were": "(?:was|were)", "has": "(?:has|have)", "wants": "(?:wants?)",
    "misses": "(?:miss(?:es)?)", "them": "(?:it|them)", "its": "(?:its|their|his|her)", "their": "(?:their|its|my|our|his|her)", "does": "(?:does|do)", "much": "(?:much|many)", "to": "(?:to|into)", "runs": "(?:runs?)",
    "shows": "(?:shows?)", "turns": "(?:turns?)", "writes": "(?:writes?)", "one": "(?:one|some|of it|pair)", "my": "(?:my|our|your|their|his|her|the)",
}
WHERE = {"in": "속의", "on": "위의", "under": "밑의", "by": "곁의", "at": "곁의", "over": "위의", "inside": "안의", "behind": "뒤의", "near": "가까이의", "beside": "곁의"}
THERE = {"in": "안에서", "on": "위에서", "under": "밑에서", "by": "곁에서", "at": "곁에서", "over": "위에서", "inside": "안에서", "behind": "뒤에서", "near": "가까이에서", "beside": "곁에서"}
OPENLY = re.compile(r"(?<!\S)(하늘|바닷가|물가|강가|길가|해변|바다|산|개울|비탈길|벽|홀|거리|마을|도시|시장|광장|공원|정원|평원|들판|농장|학교|교실|도서관|공항|축제|항구|부두|골목|동물원|바닥|왕좌|로비|지하실|부엌|주방|거실|침실|차고|다락방|욕실|화장실|공중화장실|복도|사무실|호텔|카페|식당|음식점|술집|교회|성당|병원|박물관|미술관|극장|창고|헛간|온실|마당|뒷마당|앞마당|잔디밭|풀밭|체육관|운동장|놀이터|주차장|경기장|옥상|현관|베란다|테라스|캠퍼스|대학|기숙사|서커스|가게|상점|슈퍼마켓|백화점|빵집|목장|초원|사막|묘지|감옥|교도소|수영장|정류장|공장|연구실|실험실|작업실) (?:속|안|위)(의|에서|에)(?!\S)")  # no inside is told of these
WITH = {  # what stands beside a verb that says nothing of it
    "with": "으로", "in": "에서", "at": "에서", "on": "위에서", "under": "밑에서", "over": "위에서", "by": "옆에서", "near": "옆에서", "beside": "옆에서", "inside": "안에서", "behind": "뒤에서",
    "around": "둘레에서", "like": "처럼", "for": "을 위해", "without": "없이", "instead of": "대신", "because of": "때문에", "from": "에게서", "toward": "쪽으로",
}
IT = {
    "with": "그것으로", "in": "그 안에서", "at": "거기서", "on": "그 위에서", "under": "그 밑에서", "over": "그 위에서", "by": "그 옆에서", "near": "그 옆에서", "beside": "그 옆에서",
    "inside": "그 안에서", "behind": "그 뒤에서", "around": "그 둘레에서", "like": "그것처럼", "for": "그것을 위해", "without": "그것 없이",
    "instead of": "그것 대신", "because of": "그것 때문에", "from": "거기서", "toward": "그쪽으로",
}
CAUSED = (  # acts that make something be somehow, or somebody do something
    ("(?:make|get) <n> <q>", "{whom} {so} 하다"), ("keep <n> <q>", "{whom} {so} 유지하다"),
    ("keep <n> away from <m>", "{whom_is} {there} 가까이 가지 못하게 하다"), ("keep <n> out of <m>", "{whom_is} {there} 들어가지 못하게 하다"), ("keep <n> off <m>", "{whom_is} {there} 올라가지 못하게 하다"),
    ("(?:make|let|have) <n> <a>", "{whom_is} {it} 하다"), ("(?:get|cause|bring|encourage) <n> to <a>", "{whom_is} {it} 하다"), ("help <n> (?:to )?<a>", "{whom_is} {it} 돕다"),
    ("use <n> as <m>", "{whom_it} {as_it} 쓰다"), ("turn <n> into <m>", "{whom_it} {as_it} 바꾸다"), ("mistake <n> for <m>", "{whom_it} {as_it} 잘못 보다"),
    ("(?:stop|keep|prevent) <n> (?:from )<a>", "{whom_is} {never} 하다"), ("teach <n> to <a>", "{whom_to} {how} 법을 가르치다"), ("show <n> how to <a>", "{whom_to} {how} 법을 보여 주다"),
)
DONE_WITH_IT = (  # what is done to somebody or something in two words, one before and one behind it
    ("put <n> to (?:sleep|bed)", "재우다"), ("leave <n> behind", "두고 가다"), ("leave <n> alone", "내버려 두다"), ("take <n> home", "집에 가져가다"), ("bring <n> home", "집에 가져오다"), ("set <n> free", "풀어 주다"),
    ("set <n> on fire", "불태우다"), ("take <n> apart", "분해하다"), ("take <n> for a walk", "산책시키다"), ("give <n> away", "나눠 주다"), ("blow <n> out", "불어 끄다"),
    ("keep track of <n>", "놓치지 않고 지켜보다"),
)
PUTTING = {  # where something is put: the verb for a thing that comes into another one, and for one that comes to be somewhere
    "put": ("넣다", "놓다"), "keep": ("넣어 두다", "두다"), "leave": ("놓아두다", "놓아두다"), "hide": ("숨기다", "숨기다"), "store": ("보관하다", "보관하다"), "hang": ("걸다", "걸다"), "place": ("넣다", "놓다"), "lay": ("눕히다", "눕히다"),
    "stuff": ("쑤셔 넣다", "쑤셔 넣다"), "throw": ("던지다", "던지다"), "pack": ("넣다", "놓다"), "plant": ("심다", "심다"), "pour": ("붓다", "붓다"), "drop": ("떨어뜨리다", "떨어뜨리다"), "stick": ("꽂다", "꽂다"),
}
WHITHER = {"in": "에", "into": "에", "inside": "안에", "on": "위에", "onto": "위에", "under": "밑에", "behind": "뒤에", "near": "옆에", "beside": "옆에", "by": "옆에", "over": "너머로", "at": "에"}
BETTER = {"better": "good", "worse": "bad", "farther": "far"}
HOW = frozenset(("color", "colors", "way", "ways", "style", "language", "languages", "voice"))  # what one does something in that is no place
ADRIFT = ("up", "down", "out", "off", "on", "away", "over", "in", "together", "apart", "aside", "back", "open", "through", "around", "along")  # words that may leave their verb: "switch it off"
ITSELF = (  # what a thing or somebody does of its own, so that it is said of it before its name: a sleeping dog, a talking umbrella
    "talk fly sing dance sleep walk float glow burn boil grow laugh cry smile run bark melt move spin fall shine sink leak tick ring freeze explode snore sneeze hum whistle drip swim jump hop "
    "crawl roll swing whisper scream shout yawn dream bounce blink wink"
).split(" ")
MOVING = frozenset(  # what one does out or up when one does it that way; who fills something up fills it
    "bend blow bounce bring carry chase climb come crawl creep dance dash dive drag drift drive drop fall flee float fly gallop glide go hop hurry jump kick lead leap lift lure march move peek pour pull push race ride rise roll run "
    "sail send shoot shove skate skip sled slide slip sneak spill sprint squirt step stroll swim swing take throw toss travel tumble turn walk wander".split()
)
HOWEVER = re.compile(r" \w+ly$|s well$")  # "roads well" is no well, "way easily" no thing
PLAINLY = (("는 일 꿈", "는 꿈"), ("그것에서", "거기서"), ("거꾸로 되어 있게", "거꾸로"))  # 웃는 꿈, what jumped out of it
CLOSELY = frozenset((  # how something is done
    "한 발로", "네 발로", *"옆으로 느릿느릿 잘 바르게 깊이 꾸준히 열심히 몰래 가까이 높이 멀리 똑바로 빨리 오래 일찍 덜 자주 즐겁게 안전하게 크게 조용히 천천히 거꾸로 활짝 쉽게 효과적으로 효율적으로 살며시 위로 아래로 안으로 밖으로 한꺼번에".split(" "),
    *(f"더 {how}" for how in "빨리 오래 자주 많이 안전하게 쉽게 천천히 잘".split(" ")),
))
COUNTED = {"a": "한", "one": "한", "two": "두", "three": "세", "four": "네", "five": "다섯", "six": "여섯", "seven": "일곱", "eight": "여덟", "nine": "아홉", "ten": "열", "a hundred": "백"}
NTH = {"first": "첫", "second": "두 번째", "third": "세 번째", "last": "마지막", "next": "다음", "several": "여러"}
NO_NAME = frozenset(("as", "so", "than", "such", "very", "too"))
UNITS = {"hour": "시간", "minute": "분", "second": "초", "day": "일", "week": "주", "month": "달", "year": "년", "time": "번"}
EACH = {" a day": "하루에 ", " a week": "일주일에 ", " a month": "한 달에 ", " a year": "일 년에 "}
DIGITS = "0123456789"
ALSO = {"solve": ("improve",)}  # what one could do about a thing may be to invent something
HUED = {"blue": "파랗다", "red": "빨갛다", "yellow": "노랗다", "white": "하얗다", "black": "까맣다"}  # the colours of which one can say how something is
LIFELESS = frozenset("egg feather fin fur claw antler horn hide hoof hook tail wing wool whisker beak shell tusk trunk mane snout udder scale bacon ham beef veal pork poultry seafood seaweed kelp coral sponge carcass bait game".split())  # filed under animals, and none
COUNTS = (  # what one counts things by: 나무 다섯 그루, 책 두 권
    ("그루", "나무"), ("송이", "꽃 장미 튤립 백합 해바라기 데이지 국화 포도"), ("권", "책 공책 사전 소설 잡지 일기장 교과서"), ("대", "자동차 차 버스 택시 트럭 기차 비행기 자전거 오토바이 컴퓨터 노트북 카메라 텔레비전 피아노 냉장고 세탁기 헬리콥터 트랙터 스쿠터 전화기 선풍기 로봇"),
    ("채", "집 건물 성 궁전 오두막 별장 아파트"), ("척", "배 돛단배 잠수함 요트 유람선"), ("켤레", "신발 양말 장갑 구두 운동화 장화 슬리퍼 부츠 샌들"), ("벌", "옷 바지 셔츠 치마 드레스 외투 코트 재킷 스웨터 양복 정장 잠옷 청바지"), ("자루", "연필 펜 볼펜 칼 삽 빗자루 총 붓"),
    ("판", "게임 경기 내기 시합"), ("장", "표 종이 사진 담요 이불 수건 카드 우표 엽서 접시 지폐 손수건 커튼"), ("명", "사람 아이 어른"), ("군데", "학교 병원 도서관 공항 도시 마을 나라 공원 시장 가게 식당 테니스장"),
)
OPEN = re.compile(r"\{(\w+?)\}|<(\w+)>")
FILL = re.compile(r"\{(\w+)(?::([^{}]+))?\}")


@dataclass(frozen=True)
class Word:
    """What stands in an open place: a noun, or a verb as dictionaries have it."""

    text: str
    verb: bool = False
    many: bool = False  # does the English speak of more than one?
    alive: bool = False  # a person, a being or an animal
    beast: bool = False  # an animal

    @property
    def unit(self) -> str:
        """What one counts it by: 마리 for dogs, 그루 for trees."""
        last = self.text.split(" ")[-1]
        return next((unit for unit, names in COUNTS if last in names.split(" ") or unit == "그루" and last.endswith("나무")), "마리" if self.beast else "명" if self.alive else "개")

    @property
    def counted(self) -> str:
        """How one asks how many there are: 몇 마리나, 몇 그루나."""
        return "몇 " + particle(self.unit, "이나")

    def put(self, form: str | None) -> str:
        if form == "몇":
            return self.counted
        if self.verb and form in WHILE and self.text.endswith(SHOWING):  # 빛나는, not 빛난
            form = WHILE[form]
        if self.verb:
            text = "하늘을 날다" if self.text == "날다" and (form or "").startswith("는") else self.text  # 나는 is also "I"
            if form == "는*":  # who does it does it for somebody: 새지 않게 해 주는 로봇
                form, text = "는", text.removesuffix("하다") + "해 주다" if text.endswith("게 하다") else text
            return inflect(text, form) if form else text
        text = self.text
        if form and form.startswith("들"):  # more than one is told only of the living
            form, text = form[1:], text + "들" if self.many and self.alive and not text.endswith("들") else text
        if form and form.startswith("에게") and form.endswith("*"):  # 거인에게서, but 홍수에서
            form = form[:-1] if self.alive else "에" + form[2:-1]
        return particle(text, form) if form else text


SHOWING = ("보이다", "들리다", "빛나다", "냄새나다", "늘어나다", "튀다", "끌어당기다", "불타오르다")  # verbs that say how a thing is
WHILE = {"ㄴ": "는", "은": "는", "ㄴ지를": "는지를", "다": "ㄴ다"}  # an ending of what is so, and of what goes on


@dataclass(frozen=True, eq=False)
class Own:
    """The words a question was asked in: what it is out for, a verb with all that belongs to it (방을 시원하게 하다), and what its things
    and its acts were called, by their English. The first stands for whatever cannot be said that an invention does."""

    goal: str | None = None
    things: Mapping[str, str] = field(default_factory=dict)
    acts: Mapping[str, str] = field(default_factory=dict)


NONE = Own()


@lru_cache(maxsize=1)
def told() -> dict[str, dict[str, str]]:
    return tomllib.loads(TOLD.read_text(encoding="utf-8"))


def lowered(text: str) -> str:
    """As the frames are written: small letters."""
    return " ".join(text.lower().split(" "))


@lru_cache(maxsize=1)
def whole() -> dict[str, str]:
    """Every whole act in all its forms."""
    out: dict[str, str] = {}
    for act, ko in told()["whole"].items():
        for form in (act, doing(act), does(act), did(act), *((act.replace(act.split(" ")[0], OVER[act.split(" ")[0]], 1),) if act.split(" ")[0] in OVER else ())):
            out.setdefault(form.lower(), ko)
    return out


@lru_cache(maxsize=16)
def fixed(key: str) -> dict[str, str]:
    """Phrases as they are, by what the sentence has of them."""
    return {re.sub(r"<(\w+)>", lambda m: SMALL[m[1]], re.escape(en.lower()).replace(r"\<", "<").replace(r"\>", ">")): ko for en, ko in told()[key].items()}


@lru_cache(maxsize=16)
def frames(kind: str) -> tuple[tuple[tuple[object, ...], str], ...]:
    """The frames of a kind, each the English in pieces (a pattern for what is written there, or the name of an open place) and the Korean."""
    out = []
    rows = [row for en, ko in told().get(kind, {}).items() for row in (((f"the {{it}}{en[4:]}", "{it:은} " + ko), (en, ko)) if en.startswith("<it> ") else ((en, ko),))]
    for en, ko in sorted(rows, key=lambda row: -len(OPEN.sub("", row[0]))):  # what says most by itself first
        pieces: list[object] = []
        for part, m in split(en.lower()):
            if m is None or m[2] and m[2].rstrip(DIGITS) != "in":
                said = re.escape(part) if m is None else SMALL[m[2]]
                if pieces and isinstance(pieces[-1], str) and pieces[-1].startswith("="):
                    pieces[-1] += said
                else:
                    pieces.append("=" + said)
            else:
                pieces.append(m[1] or m[2] + "_")
        out.append((tuple(re.compile(x[1:]) if x.startswith("=") else x for x in pieces if x != "="), ko))
    return tuple(out)


def split(en: str) -> Iterator[tuple[str, re.Match[str] | None]]:
    at = 0
    for m in OPEN.finditer(en):
        yield en[at:m.start()], None
        yield "", m
        at = m.end()
    yield en[at:], None


def fits(memory: Memory, pieces: tuple[object, ...], text: str, own: Own = NONE, open_end: bool = False) -> Iterator[tuple[dict[str, Word], int]]:
    """Every way in which the text is this frame with places filled by what can be said, and where it ends."""

    def go(k: int, at: int, got: dict[str, Word]) -> Iterator[tuple[dict[str, Word], int]]:
        if k == len(pieces):
            if at == len(text) or open_end and text[at] == " ":
                yield got, at
            return
        piece = pieces[k]
        if isinstance(piece, re.Pattern):
            if m := piece.match(text, at):
                yield from go(k + 1, m.end(), got)
            return
        for end in stops(text, at, open_end):
            if (word := place(memory, str(piece), text[at:end], own)) is not None:
                yield from go(k + 1, end, got | {str(piece): word})

    yield from go(0, 0, {})


def stops(text: str, at: int, open_end: bool) -> Iterator[int]:
    """Where a phrase that begins here may end: at the end of a word."""
    for m in re.finditer(r"(?=[\s,.?!:\"]|-a-|'s?\b|$)", text[at:]):
        if m.start():
            yield at + m.start()
        if open_end and text[at + m.start():][:1] in (".", "?", "!") and not text[at:at + m.start()].endswith((" mr", " mrs", " st")):
            return


LOOK = re.compile(r"(?:how (?:(?P<much>much|many) (?P<of>(?!they|it)[a-z][a-z ]*?)|(?P<often>often)|(?P<how>[a-z]+))|whether) (?:they|it) (?:(?P<be>is|are)(?: at (?P<at>[a-z].*))?|(?:is|are) (?P<so>[a-z]+)|(?P<act>[a-z].*))")
SEEMS = {"look": ("아", " 보이는지"), "seem": ("아", " 보이는지"), "feel": ("게", " 느껴지는지"), "taste": ("은", " 맛이 나는지"), "smell": ("은", " 냄새가 나는지"), "sound": ("은", " 소리가 나는지")}  # how sweet it tastes


def looked_at(memory: Memory, phrase: str, own: Own) -> str | None:
    """What one looks at to see whether a guess is true: "how many eggs they lay" is 알을 얼마나 많이 낳는지."""
    if (m := LOOK.fullmatch(phrase)) is None or m["be"] and not m["how"]:
        return None
    if m["at"]:  # how good they are at drawing
        if m["how"] != "good":
            return None
        first, _, rest = m["at"].partition(" ")
        if first.endswith("ing") and (i := root(memory, first)) is not None:
            return measured(does_it.text, "잘") if (does_it := act(memory, f"{memory.texts[i]} {rest}".strip(), own)) else None
        return f"{of.put('을')} 얼마나 잘하는지" if (of := name(memory, m["at"], own)) else None
    if m["be"] or m["so"]:
        ko = being(memory, m["how"] if m["be"] else m["so"], own)
        return f"얼마나 {'자주 ' if m['so'] else ''}{inflect(ko, '는지' if ko.endswith(('있다', '없다')) else '은지')}" if ko else None
    first, _, rest = m["act"].partition(" ")
    verb = memory.texts[i] if (i := root(memory, first)) is not None else first
    if m["how"] and not rest and (of := told()["looks"].get(f"{m['how']} {verb}")):  # soup tastes good
        return of
    if m["how"] and not rest and verb in SEEMS:
        ending, after = SEEMS[verb]
        return f"얼마나 {inflect(ko, ending)}{after}" if (ko := being(memory, m["how"], own)) else None
    how = "많이" if m["much"] else "자주" if m["often"] else told()["adverbs"].get(m["how"]) if m["how"] else ""
    does_it = act(memory, " ".join(x for x in (first, rest, m["of"]) if x), own)
    return measured(does_it.text, how) if how is not None and does_it is not None else None


def measured(does_it: str, how: str) -> str:
    """알을 낳다 is 알을 얼마나 많이 낳는지, and 알을 낳는지 where only that is asked."""
    *before, verb = does_it.split(" ")
    return " ".join([*before, *(["얼마나", how] if how else []), inflect(verb, "는지")])


def place(memory: Memory, slot: str, phrase: str, own: Own) -> Word | None:
    """What stands in an open place."""
    kind = slot.rstrip(DIGITS)
    if slot.endswith("_"):
        return Word(phrase) if phrase in WHERE else None
    if kind == "h" and phrase.split(" ")[0] not in WHERE:  # somewhere: "at the opera", but not "the moon", which may be eaten
        return None
    if kind in "xh":
        return next((Word(ko) for key in ("fixed", "added", "phrases") for en, ko in fixed(key).items() if re.fullmatch(f"(?:an? )?{en}", phrase)), None)
    if kind in ("to", "about"):
        ko = told()["toward" if kind == "to" else "about"].get(phrase)
        return Word(ko, verb=True) if ko else None
    if kind in ("ask", "whatif"):
        ko = say(memory, kind, phrase, own)
        return Word(ko) if ko else None
    if kind == "l":  # what is counted or measured: "how many eggs they lay"
        ko = looked_at(memory, phrase, own)
        return Word(ko) if ko else None
    if kind == "hue":  # what one paints with
        return Word(told()["hues"][phrase]) if phrase in told()["hues"] else None
    if kind == "so":
        ko = being(memory, phrase, own)
        return Word(ko, verb=True) if ko else None
    if kind == "ed":  # what was done to it, before its name: folded kites
        return next((of for verb in (*(v for v in OVER if OVER[v] == phrase), *verbs(phrase)) if (of := act(memory, verb, own))), None)
    if kind == "pp":  # what is done to them: "refuse to be unwrapped"
        first, _, rest = phrase.partition(" ")
        return next((of for verb in (*(v for v in OVER if OVER[v] == first), *(v for v in DID if DID[v] == first), *verbs(first)) if (of := act(memory, " ".join((verb, *([rest] if rest else []), "them")), own))), None)
    if kind in "adswgf":
        does_it = act(memory, phrase, own)
        return Word(own.goal, verb=True) if does_it is None and kind == "g" and own.goal else does_it
    return name(memory, phrase, own)


@lru_cache(maxsize=1 << 16)
def called(memory: Memory, word: str) -> str | None:
    """The Korean noun for a word of the memory, if it is one to be said. What the dictionaries give for some words is a verb: 나쁘다."""
    i = memory.ids.get(word)
    ko = korean.korean(memory, i) if i is not None else None
    if ko in UNSAID_KO:
        return None
    if ko and ko.endswith("다") and (ko.endswith(("하다", "이다", "롭다", "되다")) or memory.db.execute("select 1 from ko where text = ? and pos in ('동사', '형용사')", (ko,)).fetchone()):
        return None
    return ko


def several(own: str) -> bool:
    """개구리들 is several, and 아들 is one."""
    return own.endswith("들") and not own.endswith(("아들", "산들"))


def common(memory: Memory, word: str) -> Word | None:
    """A word of the memory by its name, more than one of it by the name of one: kings are 왕, not 열왕기, but glasses are 안경."""
    before, _, last = word.rpartition(" ")
    single = (ONE[last],) if last in ONE else singulars(last) if last.endswith("s") and not last.endswith("ss") else (f"{last[:-2]}an",) if last.endswith("men") else ()
    single = (*single, last[:-2]) if last.endswith(("uses", "oses")) else single  # octopuses, rhinoceroses
    own = called(memory, word)
    if own and (not single or last in PAIRED or word in korean.hand()["names"] and not several(own)):
        return Word(own)
    one = next((ko for w in single if (ko := told()["nouns"].get(w) if not before else None) or (ko := called(memory, f"{before} {w}".strip()))), None)
    return Word(own.removesuffix("들"), many=True) if own and several(own) else Word(one, many=True) if one else Word(own) if own else None


@lru_cache(maxsize=1 << 16)
def name(memory: Memory, phrase: str, own: Own = NONE) -> Word | None:
    """What a thing, a being or a stuff is called: "an old umbrella" is 낡은 우산."""
    names = told()["nouns"]
    phrase = lowered(phrase)
    if BEFORE.fullmatch(f"{phrase} ") or phrase in NO_NAME:  # "the", of nothing
        return None
    if phrase in own.things and BEFORE.match(phrase):  # another one than the one that is told of
        return Word(own.things[phrase], alive=living(memory, BEFORE.sub("", phrase)), beast=beastly(memory, BEFORE.sub("", phrase)))
    if phrase in names and phrase not in own.things:
        return Word(names[phrase], alive=living(memory, phrase), beast=beastly(memory, phrase))
    if m := EVERY.fullmatch(phrase):  # "every train", "one of the benches"
        of = name(memory, m[2], own)
        return replace(of, text=f"모든 {of.text}" if m[1] in ("every", "each") else f"{of.text} 가운데 하나") if of else None
    if (pointed_at := phrase.partition(" "))[0] in THIS and pointed_at[2]:  # "this town"
        of = name(memory, pointed_at[2], own)
        return replace(of, text=f"{THIS[pointed_at[0]]} {of.text}") if of else None
    if " instead of " in phrase:  # two things and not one
        return None
    bare = BEFORE.sub("", phrase)
    while (shorter := BEFORE.sub("", bare)) != bare:
        bare = shorter
    if bare in own.things:
        return Word(own.things[bare], many=bare.endswith(("s", "people", "children")), alive=bare == "they" or living(memory, bare), beast=beastly(memory, bare))
    if bare in names:
        return Word(names[bare], alive=living(memory, bare), beast=beastly(memory, bare))
    if " of " in bare and (ko := fixed("phrases").get(re.escape(bare))):  # "a piece of cake"
        return Word(ko)
    if not {bare.partition(" ")[0], bare.rpartition(" ")[2]}.isdisjoint((*WITH, *ADRIFT)) or HOWEVER.search(bare):  # "out corruption" is of "stamp out", "it through" of "dig through"
        return None
    if (word := common(memory, bare)) is not None:
        return replace(word, alive=living(memory, bare), beast=beastly(memory, bare))
    if " " in bare and bare in memory.ids:  # a name of its own means more than its words do: a blood bank is no bank for blood
        return None
    if of := re.fullmatch(r"(.+?)(?:['’]s|(?<=s)['’]) (.+)", bare):  # "the dog's bowl"
        whose, what = name(memory, of[1], own), name(memory, of[2], own)
        return replace(what, text=f"{whose.text}의 {what.text}") if what and whose else None
    if of := re.fullmatch(r"(.+?) of (.+)", bare):  # "the stress of nurses"
        what, whose = name(memory, of[1], own), name(memory, of[2], own)
        return replace(what, text=f"{whose.text}의 {what.text}") if what and whose else None
    first, _, rest = bare.partition(" ")
    if rest and first in NTH and (of_it := name(memory, rest, own)):  # "the first game", "several hours"
        return replace(of_it, text=f"{NTH[first]} {of_it.text}")
    if first in COUNTED and (long := UNITS.get(rest.removesuffix("s"))):  # "two hours"
        return Word(f"{COUNTED[first]} {long}")
    if rest and first in COUNTED and (of_it := name(memory, rest, own)):  # "three tickets"
        return replace(of_it, text=f"{of_it.text} {COUNTED[first]} {of_it.unit}")
    if (verb := next((v for v in ITSELF if doing(v) == first), None)) and (of_it := name(memory, rest, own)):  # "a sleeping dog"
        return replace(of_it, text=f"{inflect(told()['alone'][verb], '는')} {of_it.text}")
    if rest and (so := quality(memory, first)) and (of_it := name(memory, rest, own)):
        return replace(of_it, text=f"{so if first != 'old' or of_it.alive else aged(memory, rest)} {of_it.text}")
    if first.endswith("ing") and (does_it := act(memory, bare, own)) is not None:  # "waiting at the airport", "choosing clothes"
        return Word(inflect(does_it.text, "는") + " 일")
    if rest and " " not in rest and first != "being" and (one := name(memory, first, own)) and (of_it := name(memory, rest, own)):  # "school lunches"
        return replace(of_it, text=f"{one.text} {of_it.text}")
    return None


def aged(memory: Memory, thing: str) -> str:
    """How a thing is old: what people made is worn, a town has stood for long."""
    head = noun(memory, thing.split(" ")[-1])
    return "낡은" if head is not None and memory.cat[head] == MADE else "오래된"


def living(memory: Memory, word: str) -> bool:
    """Is it a person, a being or an animal?"""
    if word not in memory.ids and " " in word:  # stray dogs are dogs, people in wheelchairs people
        word = re.split(r" (?:in|of|on|with|who|that|they|for|from|at|to) ", word)[0].split(" ")[-1]
    if word in ("people", "somebody", "whoever", "they"):
        return True
    i = memory.ids.get(word) if word not in ONE else memory.ids.get(ONE[word])
    if i is None or word.endswith("s"):
        i = next((memory.ids[w] for w in singulars(word) if w in memory.ids), i) if word.endswith("s") else i
    return i is not None and (memory.cat[i] == PERSON or memory.cat[i] == ANIMAL and memory.texts[i] not in LIFELESS or i in beings(memory))  # an egg is no animal


def beastly(memory: Memory, word: str) -> bool:
    """Is it an animal, of which one counts the heads?"""
    i = next((memory.ids[w] for w in (*(singulars(word) if word.endswith("s") else ()), ONE.get(word, word), word.split(" ")[-1]) if w in memory.ids), None)
    return i is not None and (i in brutes(memory) or memory.cat[i] == ANIMAL and memory.texts[i] not in LIFELESS)


@lru_cache(maxsize=8)
def brutes(memory: Memory) -> frozenset[int]:
    return frozenset((*animals(memory), *known(memory, named("more_animals"))))


@lru_cache(maxsize=8)
def beings(memory: Memory) -> frozenset[int]:
    return frozenset(cast(memory))


@lru_cache(maxsize=1)
def qualities() -> dict[str, str]:
    out: dict[str, str] = {}
    for ko, en in korean.hand()["before"].items():
        out.setdefault(en, ko)
    return out


def qualified(memory: Memory, word: str) -> str | None:
    """The Korean adjective, as dictionaries have it."""
    row = memory.db.execute("select text from ko where en = ? and pos = '형용사' and sense = 0 and level < 3 and (english = ? or english like ?) order by level, rowid", (word, word, f"{word};%")).fetchone()
    return row[0] if row else None


def being(memory: Memory, word: str, own: Own = NONE) -> str | None:
    """How something is, as dictionaries have it: 투명하다, 살아 있다, and with a colour 초록색이다."""
    if word in own.acts:
        return own.acts[word]
    if word in told()["hues"]:
        return HUED.get(word) or told()["hues"][word] + "이다"
    return told()["being"].get(word) or told()["so_is"].get(word) or qualified(memory, word)


def quality(memory: Memory, word: str) -> str | None:
    """How something is, as it is said before a noun: 커다란, 낡은."""
    if ko := qualities().get(word):
        return ko
    ko = told()["so_is"].get(word) or qualified(memory, word)
    return inflect(ko, "는" if ko.endswith(("있다", "없다", *SHOWING)) else "은") if ko else None


def frame_of(value: str, thing: str | None, of: Word | None = None) -> tuple[str, str]:
    """The particle and the verb for this thing: "hat cap: 쓰다; 입다" is 을, 쓰다 for a cap. "living" stands for whatever lives, "person" for those that are no animals."""
    sorts = set() if of is None or not of.alive else {"living"} if of.beast else {"living", "person"}
    for part in value.split("; "):
        things, colon, verb = part.partition(": ")
        if not colon:
            things, verb = "", part
        names = things.replace("_", " ").split(" ")
        if not colon or thing is not None and thing in names or not sorts.isdisjoint(names):
            break
    first, _, rest = verb.partition(" ")
    if rest and (first in CASES or first in PLACES):
        return first, rest
    return "을", verb


def pointed(case: str, verb: str) -> str:
    """The act done to "it"."""
    there = {"을": f"그것을 {verb}", "에": f"거기에 {verb}", "에서": f"거기서 {verb}", "으로": f"그것으로 {verb}", "의": f"그 {verb}", "과": f"그것과 {verb}", "에게": f"그것에게 {verb}", "까지": f"거기까지 {verb}", "에도": f"거기에도 {verb}"}
    return there.get(case) or f"그 {case} {verb}"


@lru_cache(maxsize=1)
def tails() -> dict[str, str]:
    """When and how something is done, by the English words that stand behind the act."""
    when = tomllib.loads(HEARD.read_text(encoding="utf-8"))["when"]
    return {en.lower(): ko for ko, en in reversed(when.items()) if en} | MANNERS


def lasting(tail: str) -> str | None:
    """How long or how often: "one hour a day" is 하루에 한 시간씩."""
    m = re.fullmatch(r"(only |for )?(\w+(?: hundred| thousand)?) (hour|minute|second|day|week|month|year|time)s?( an? \w+)?", tail)
    if m is None or not (n := COUNTED.get(m[2], m[2] if m[2].isdigit() else None)) or m[4] and m[4] not in EACH:
        return None
    return f"{EACH.get(m[4], '')}{n} {UNITS[m[3]]}{'만' if m[1] == 'only ' else ' 동안' if m[1] else '씩' if m[4] else ''}"


@lru_cache(maxsize=1 << 16)
def act(memory: Memory, phrase: str, own: Own = NONE) -> Word | None:
    """What one does, in whatever form it stands: "riding a bike" is 자전거를 타다."""
    phrase = lowered(phrase)
    if phrase in own.acts or phrase in whole():
        return Word(own.acts.get(phrase) or whole()[phrase], verb=True)
    phrase = GIVEN.sub(r"\1 ", phrase)
    if (m := re.fullmatch(r"(?:be|being|is|are|was|were) (?:as (.+) as|(\S+er|more \S+) than) (.+)", phrase)) and (of := name(memory, m[3], own)):
        so = next((ko for w in ((m[1],) if m[1] else positives(m[2].removeprefix("more ")) if not m[2].startswith("more ") else (m[2][5:],)) if (ko := told()["so_is"].get(w) or qualified(memory, w))), None)
        return Word(f"{of.text}{'만큼' if m[1] else '보다 더'} {inflect(so, '아')}지다", verb=True) if so else None
    if m := re.fullmatch(r"(?:be|being|was|were) (an? )?(.+)", phrase):  # identical, birds
        if not m[1] and (so := told()["so_is"].get(m[2]) or qualified(memory, m[2])):
            return Word(f"{inflect(so, '아')}지다", verb=True)
        if (m[1] or m[2].endswith("s")) and (what := name(memory, m[2], own)):
            return Word(f"{particle(what.text, '이')} 되다", verb=True)
    first, _, rest = phrase.partition(" ")
    forms = tuple(dict.fromkeys((*(v for table in (OVER, DID) for v in table if table[v] == first), *verbs(first))))
    for verb in forms if rest.startswith(("to ", "how to ")) else ():
        for way, form, ko in TO_DO:
            if (m := re.fullmatch(rf"{way} (.+)", f"{verb} {rest}")) and (does_it := act(memory, m[1], own)) is not None:
                return Word(inflect(does_it.text, form) + ko, verb=True)
    for verb in forms:  # "make toilets cleaner" makes no cleaner, and who helps people sleep better does not help better
        if (ko := meant(memory, f"{verb} {rest}", own)) is not None:
            return Word(ko, verb=True)
    words = phrase.split(" ")
    if words[-1] in ADRIFT and len(words) > 2:  # who blows them out does not blow outwards
        if (ko := next((ko for verb in forms if f"{verb} {words[-1]}" in told()["acts"] and (ko := simple(memory, f"{verb} {rest}", own)) is not None), None)) is not None:
            return Word(ko, verb=True)
    for n in range(1, len(words)):
        tail = " ".join(words[n:])
        if tail in ADRIFT and MOVING.isdisjoint(forms) or n == 1 and "take" in forms:  # what takes two hours is not done for two hours
            continue
        if (ko := tails().get(tail) or lasting(tail)) and (does_it := act(memory, " ".join(words[:n]), own)) is not None:
            return Word(put_in(ko, does_it.text), verb=True)
    for way in (put_there, simple, around):
        for verb in forms:
            if (ko := way(memory, f"{verb} {rest}".strip(), own)) is not None:
                return Word(ko, verb=True)
    return None


def put_in(how: str, does_it: str) -> str:
    """When something is done stands before all the rest, how it is done right before the verb: 밤마다 길을 찾다, 길을 잘 찾다."""
    if (of := does_it.rfind("을 ") if does_it.rfind("을 ") > does_it.rfind("를 ") else does_it.rfind("를 ")) < 0 or how not in CLOSELY:
        return f"{how} {does_it}"
    return f"{does_it[:of + 1]} {how}{does_it[of + 1:]}"


def put_there(memory: Memory, said: str, own: Own = NONE) -> str | None:
    """Where something is put, kept or left: "keep shoes in the refrigerator" is 냉장고에 신발을 넣어 두다."""
    verb, _, rest = said.partition(" ")
    for m in re.finditer(rf" ({'|'.join(WHITHER)}) ", rest) if verb in PUTTING else ():
        what, where = rest[:m.start()], rest[m.end():]
        thing = "그것을" if what in PRONOUN else particle(of.text, "을") if (of := name(memory, what, own)) else None
        there, at = name(memory, where, own), noun(memory, where.split(" ")[-1])
        if thing is None or there is None or at is None:
            continue
        if verb == "keep" and what not in PRONOUN and of.alive:
            return f"{there.text}에서 {thing} 기르다" if m[1] in ("in", "at") else None
        into = m[1] in ("in", "into", "inside") and (at in known(memory, named("holds")) or memory.cat[at] not in (PLACE, NATURE) and not big(memory, at))
        return f"{there.text} {WHITHER[m[1]]} {thing} {PUTTING[verb][0 if into else 1]}" if WHITHER[m[1]] != "에" else f"{particle(there.text, '에')} {thing} {PUTTING[verb][0 if into else 1]}"
    return None


def meant(memory: Memory, said: str, own: Own = NONE) -> str | None:
    """What somebody or something is made to do or to be: "make a room cooler" is 방을 더 시원하게 하다."""
    for pattern, ko in DONE_WITH_IT:
        for m in every(pattern, said):
            if m["n"] in PRONOUN:
                return ko
            if noun(memory, m["n"].split(" ")[-1]) is not None and (whom := name(memory, m["n"], own)) is not None:
                return f"{particle(whom.text, '을')} {ko.replace('가져', '데려') if whom.alive else ko}"  # a dog is not carried home
    for pattern, ko in CAUSED:
        for m in every(pattern, said):
            got = m.groupdict()
            whom = name(memory, got["n"], own) if noun(memory, got["n"].split(" ")[-1]) is not None else None  # "make a warm coat" warms nothing
            if whom is None or said.startswith("have ") and not whom.alive:
                continue
            if "a" in got:
                if (does_it := act(memory, got["a"], own)) is not None:
                    return ko.format(whom=whom.text, whom_is=particle(whom.text, "이"), whom_to=particle(whom.text, "에게"), it=inflect(does_it.text, "게"), never=inflect(does_it.text, "지 못하게"), how=inflect(does_it.text, "는"))
            elif "m" in got:
                if (where := name(memory, got["m"], own)) is not None:
                    return ko.format(whom_is=particle(whom.text, "이"), whom_it=particle(whom.text, "을"), there=particle(where.text, "에"), as_it=particle(where.text, "으로"))
            elif (so := somehow(memory, got["q"])) is not None:
                return ko.format(whom=particle(whom.text, "을"), so=so)
    return None


def every(pattern: str, said: str) -> Iterator[re.Match[str]]:
    """All ways of dividing the words between the two open places, the shortest name first."""
    for n in range(1, len(said.split(" "))):
        if m := re.fullmatch(pattern.replace("<n>", rf"(?P<n>\S+(?: \S+){{{n - 1}}})").replace("<a>", "(?P<a>.+)").replace("<q>", "(?P<q>.+)").replace("<m>", "(?P<m>.+)"), said):
            yield m


def somehow(memory: Memory, words: str) -> str | None:
    """How something is made to be: "cooler" is 더 시원하게, "less boring" 덜 지루하게."""
    first, _, rest = words.partition(" ")
    much = {"more": "더 ", "less": "덜 ", "very": "아주 "}.get(first, "")
    word = rest if much else words
    for plain, more in ((word, much), *((w, "더 ") for w in positives(word))):
        ko = told()["so_is"].get(plain) or qualified(memory, plain)
        if ko:
            return more + inflect(ko, "게")
    return None


def positives(word: str) -> Iterator[str]:
    """"cooler" is of "cool", "healthier" of "healthy"."""
    if word in BETTER:
        yield BETTER[word]
    if word.endswith("ier"):
        yield word[:-3] + "y"
    elif word.endswith("er"):
        yield from (word[:-2], word[:-1], word[:-3] if len(word) > 4 and word[-3] == word[-4] else word[:-2])


def simple(memory: Memory, said: str, own: Own = NONE) -> str | None:
    """A verb alone or with the one thing it is done to."""
    acts, alone = told()["acts"], told()["alone"]
    if (ko := whole().get(said) or alone.get(said)) is not None:
        return ko
    words = said.split(" ")
    if words[-1] in ADRIFT and len(words) > 2 and f"{words[0]} {words[-1]}" in acts:  # "switch it off"
        words = [words[0], words[-1], *words[1:-1]]
    for n in (3, 2, 1):
        key, to = " ".join(words[:n]), " ".join(words[n:])
        if key not in acts:
            continue
        if not to:
            case, verb = frame_of(acts[key], None)
            return verb if case == "을" else None
        if to in PRONOUN:
            return pointed(*frame_of(acts[key], None))
        much = next((m for m in MUCH if to.startswith(m)), "")
        if (of := name(memory, to.removeprefix(much), own)) is None:
            continue
        head = noun(memory, BEFORE.sub("", to).split(" ")[-1])
        case, verb = frame_of(acts[key], memory.texts[head] if head is not None else None, of)
        return f"{of.text} {case} {MUCH.get(much, '')}{verb}" if case in PLACES else f"{particle(of.text, case)} {MUCH.get(much, '')}{verb}"
    return None


def around(memory: Memory, said: str, own: Own = NONE) -> str | None:
    """Where, with what or like whom one does it: "sing in the shower"."""
    for m in re.finditer(rf" ({'|'.join(WITH)}) ", said):
        begins, _, how = said[:m.start()].rpartition(" ")  # "spot roads well instead of the moon"
        if (does_it := simple(memory, said[:m.start()], own)) is None:
            if how not in tails() or (does_it := simple(memory, begins, own)) is None:
                continue
            does_it = put_in(tails()[how], does_it)
        to = said[m.end():]
        if to in PRONOUN:
            return f"{IT[m[1]]} {does_it}"
        if m[1] == "around" and to.split(" ")[0].endswith("ing"):  # "walk around smelling"
            return f"{inflect(also.text, '며')} 돌아다니다" if (also := act(memory, to, own)) else None
        if (of := name(memory, to, own)) is not None:
            case = "과" if m[1] == "with" and of.alive else "에서" if m[1] == "from" and not of.alive else "으로" if m[1] == "in" and to.split(" ")[-1] in HOW else WITH[m[1]]  # 늑대에게서, but 홍수에서; 새 색으로
            return f"{of.text} {case} {does_it}" if case in PLACES or case[:1] in "위밑옆곁안속앞뒤둘대없때쪽" else f"{particle(of.text, case)} {does_it}"
    return None


@lru_cache(maxsize=16)
def endings(kind: str) -> tuple[tuple[re.Pattern[str], str], ...]:
    """What a thought of this kind may be spun out by (`spin.py`), as a pattern of the English, with the Korean. What says most by itself goes first."""
    of = [frame for sort in (kind, *(("design",) if kind == "solve" else ())) for _, frame in spin.TAILS.get(sort, ())]
    pattern = lambda frame: "".join(f"(?P<{m[1]}>.+)" if m else re.escape(part) for part, m in split(frame.lower()))
    return tuple((re.compile(pattern(frame)), told()["spun"][frame]) for frame in sorted(of, key=lambda frame: -len(OPEN.sub("", frame))))


def spun_out(memory: Memory, kind: str, text: str, own: Own) -> str | None:
    """A thought that goes on: it and another one in it told each by itself, and joined."""
    for pattern, ko in endings(kind):
        if (m := pattern.fullmatch(text)) is None:
            continue
        thoughts = {key: say(memory, kind, said, own) for key, said in m.groupdict().items() if key in ("a", "other")}
        others = {key: place(memory, "n", said, own) for key, said in m.groupdict().items() if key not in thoughts}
        if None not in (*thoughts.values(), *others.values()):
            return FILL.sub(lambda x: thoughts[x[1]] if x[1] in thoughts else others[x[1]].put(x[2]), ko)
    return None


def say(memory: Memory, kind: str, text: str, own: Own = NONE) -> str | None:
    """The sentence in Korean, or None where some part of it cannot be said. A reading that has what the question told of as a whole goes
    before others: "no understanding animals" is no sign for animals that understand."""
    text, first, theirs = lowered(text), None, frozenset(own.acts.values())
    if kind in spin.TAILS and (ko := spun_out(memory, kind, text, own)):
        return ko
    if kind == "next":  # "Let me tell you | that they found an egg"
        text = text.removeprefix("that ")
    if kind == "poem":  # an island that lies tells no lies
        text = re.sub(r"\bthat lie(s?)\b", r"that lie\1 down", text)
    for got, ko in ((got, ko) for of in (kind, *ALSO.get(kind, ())) for pieces, ko in frames(of) for got, _ in fits(memory, pieces, text, own)):
        if not theirs or any(word.verb and word.text in theirs for word in got.values()):
            return filled(got, ko)
        first = first or filled(got, ko)
    return first


def filled(got: dict[str, Word], ko: str) -> str:
    def put(m: re.Match[str]) -> str:
        key, form = m[1], m[2]
        if key[:2] == "in":  # 안의 for what is there, 안에서 for what is done there, 안에 for where somebody goes
            where = got["in2_" if key.endswith("2") else "in_"].text
            return WHERE[where] if key in ("in", "in2") else THERE[where].removesuffix("서" if key == "ine" else "")
        if key == "whatif" and form == "고":  # what would follow, as somebody says it: 비가 올 거라고
            return got[key].text.removesuffix("것이다") + "거라고"
        return got[key].text + (form or "") if key in ("ask", "whatif") else got[key].put(form)

    said = re.sub(r"나무 [속안](?=의|에)", "나무 위", OPENLY.sub(r"\1\2", FILL.sub(put, ko)))
    for stiff, plain in PLAINLY:
        said = said.replace(stiff, plain)
    return said


def story(memory: Memory, text: str, own: Own = NONE) -> str | None:
    """A story, sentence by sentence. Where one of them cannot be said the story is not told."""
    rest, out = lowered(text), []
    while rest:
        found = next(((filled(got, ko), end) for pieces, ko in frames("story") for got, end in fits(memory, pieces, rest, own, open_end=True)), None)
        if found is None:
            return None
        out.append(found[0])
        rest = rest[found[1]:].lstrip()
    return " ".join(out)


def going_on(begins: str, first: str, ko: str, text: str) -> str:
    """A tale up to where it is to go on, and the sentence it goes on with. Who both are about goes without saying the second time."""
    who = re.match(r"(?:When )?(I|we|they)\b", first, re.I)
    return f"{begins} " + (ko.partition(" ")[2] if who and text.lower().startswith(who[1].lower() + " ") else ko)
