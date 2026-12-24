"""What people of ten languages turned objects into: answers on which nothing was chosen and from which nothing was learned.

    python bench/cr_abroad.py    make the word lists out of ConceptNet, then count the answers to objects read before

The answers are those of the MuCE collection, each with people's mark of its originality. An answer names a thing when it
says "as a X" or "make a X", or when it is a noun and what belongs to it. The noun is looked up among the synonyms of
ConceptNet and becomes up to three English things, the likeliest first. What begins with a verb or a purpose names none.
That reads an answer coarsely, but for everybody alike who is looked up in it: the model, the fixed list, people elsewhere.

The rules were made on objects whose English answers had been read long before (`READ`). Data only, nothing is committed.
"""

import collections
import gzip
import json
import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import cr_data
from cr_data import FIFTEEN, SRC
from creative_answers import LIGHT, thing
from emit import CACHE

from brain.calc.creative.memory import Memory

CODES = {"chinese": "zh", "dutch": "nl", "french": "fr", "german": "de", "hebrew": "he", "italian": "it", "polish": "pl", "russian": "ru", "spanish": "es"}
READ = frozenset((*FIFTEEN, *"ball book bottle bowl box brick fork hat knife lightbulb pants paperclip pencil rope shoe shovel sock spoon table tire toothbrush".split()))
OBJECTS = {  # what the objects are called in the answers, and the memory's word; a blank is written _
    "german": "messer=knife Seil=rope Büroklammer=paperclip Tisch=table Schaufel=shovel konservendose=can haarfoehn=hair_dryer Mülltüte=plastic_bag Zange=pliers "
    "Schrank=wardrobe Stuhl=chair Trommel=drum Axt=axe Flöte=flute Säge=saw Geige=violin Trompete=trumpet Paprika=bell_pepper Tomate=tomato Erbse=pea Gurke=cucumber Bett=bed",
    "italian": "Libro=book libro=book Barile=barrel botte=barrel Lampadina=lightbulb lampadina=lightbulb cappello=hat cucchiaio=spoon coltello=knife cestino=basket "
    "martello=hammer mattone=brick graffetta=paperclip bottiglietta=bottle Bottiglia_di_plastica=bottle Sedia=chair Attaccapanni=hanger appendino=hanger barattolo=jar "
    "guanto=glove accetta=axe accendino=lighter aspirapolvere=vacuum_cleaner banana=banana borsa=bag bicicletta=bicycle",
    "dutch": "brick=brick fork=fork paperclip=paperclip towel=towel",
    "french": "ceinture=belt chapeau=hat brouette=wheelbarrow",
    "polish": "cegła=brick sznurek=rope długopis=pen opona=tire puszka=can",
    "hebrew": "עיפרון=pencil סכין=knife צמיג=tire נעל=shoe עיתון=newspaper מטאטא=broom כרית=pillow מברג=screwdriver קולב=hanger כיסא=chair",
    "russian": "картонная_коробка=box газета=newspaper деревянная_линейка=ruler",
    "spanish": "ladrillo=brick",
    "chinese": "袜子=sock 雨伞=umbrella 勺子=spoon 铅笔=pencil 曲别针=paperclip 砖头=brick 轮胎=tire 皮带=belt 蜡烛=candle 牙刷=toothbrush 瓶子=bottle 酒瓶=bottle 纸巾=napkin "
    "纸盒=box 毛笔=brush 报纸=newspaper 易拉罐=can 筷子=chopstick 胶水=glue 蛋糕=cake 地图=map 白纸=paper 扇子=fan 夹子=clip 钳子=pliers 吸管=straw 杯子=cup 火柴=match 柳树=willow "
    "风车=windmill 木头=wood 小米=millet 生姜=ginger 船桨=paddle 牙签=toothpick 气球=balloon 土豆=potato 窗帘=curtain 图钉=thumbtack 牙膏=toothpaste 硬币=coin 纽扣=button 发簪=hairpin "
    "擀面杖=rolling_pin 灌木=shrub 玉米=corn 冰块=ice_cube 墨水=ink 积木=block 咖啡=coffee 无花果=fig 橡皮擦=eraser 画像=portrait 柿子=persimmon 卫生纸=toilet_paper 戒指=ring 韭菜=chive "
    "棉签=swab 香蕉=banana 红酒=wine 磁铁=magnet 花椒=peppercorn 扑克=playing_card 面团=dough 花生=peanut 黄金=gold 镊子=tweezers 西红柿=tomato 铃铛=bell 西瓜皮=rind 音响=stereo "
    "衣架=hanger 字典=dictionary 手套=glove 钉子=nail 核桃=walnut 皮筋=rubber_band 笛子=flute 吹风机=hair_dryer 梳子=comb 漏斗=funnel 白酒=liquor 球拍=racket 铁链=chain 西瓜=watermelon "
    "弹弓=slingshot 毛巾=towel 椰子=coconut 花瓣=petal 发带=headband 蛋壳=eggshell 蚊帐=mosquito_net 头发=hair 靴子=boot 南瓜=pumpkin 喇叭=horn 芦荟=aloe 茶壶=teapot 柳条=wicker 水壶=kettle "
    "台灯=lamp 钥匙=key 银行卡=credit_card 纸杯=paper_cup 盘子=plate 温度计=thermometer 狐狸=fox 锅=pot 鹅卵石=pebble 算盘=abacus 光盘=compact_disc 酸奶=yogurt 橄榄油=olive_oil 围巾=scarf "
    "浴缸=bathtub 塑料袋=plastic_bag 鞋带=shoelace 相机=camera 领带=tie 贝壳=seashell 耳机=headphone 蛋清=egg_white",
}
ENGLISH = {"wheelbarrow": "wheelbarrow", "towel": "towel", "tin can": "can", "can": "can"}  # objects of the set in cr_data.fifteen that nobody had read
MEANINGS = 3  # English things one foreign noun can stand for
LEAST = 25  # answers that name a thing, or the object does not count in that language

# ---- reading an answer

HEAD_LAST = {"de", "nl"}  # languages that write compounds as one word with the thing at its end
NO_THING = LIGHT | set("element function creature aid means chunk slice".split())
SMALL = {k: frozenset(v.split()) for k, v in {  # articles and the like, passed over
    "de": "ein eine einen einem einer eines der die das den dem kleine kleiner kleines", "nl": "een de het kleine",
    "it": "un una uno il la lo l i gli le dei delle degli piccolo piccola", "fr": "un une des le la les l du de d petit petite",
    "es": "un una el la los las pequeño pequeña", "pl": "mały mała małe", "ru": "маленький маленькая", "he": "",
}.items()}
STOP = {k: frozenset(v.split()) - SMALL[k] for k, v in {  # an answer that begins so says what for, not what
    "de": "zum zur um zu man sich auf in mit an für damit etwas sachen jemanden über unter bei im beim von aus wenn nicht andere",
    "nl": "om te in op met voor je iets mensen van bij aan ter niet",
    "it": "per si da in su con a al alla se non può porta ferma apri taglia gioco altri",
    "fr": "pour se le la les on à en dans sur sa s si a au avec ne porte serre il elle peut pourrait",
    "es": "para se en con a de por si puede puedes", "pl": "do na w z się o po dla jak przy nie moje może można mozna", "ru": "для на в с от по под чтобы можно", "he": "",
}.items()}
AS = {k: re.compile(rf"\b(?:{v})\s+(.+)") for k, v in {
    "de": "als", "nl": "als", "it": "come", "fr": "comme", "es": "como", "pl": "jako", "ru": "как|в качестве|вместо", "he": "בתור|כמו",
}.items()}
MAKE = {k: re.compile(v) for k, v in {
    "de": r"^(?:(?:ein|eine|einen|der|die|das|den)\s+)?(\w+)\s+(?:bauen|basteln|machen|herstellen)\b", "nl": r"^(?:(?:een|de|het)\s+)?(\w+)\s+(?:bouwen|maken|knutselen)\b",
    "it": r"\b(?:fare|farne|farci|costruire|creare|realizzare)\s+(.+)", "fr": r"\b(?:faire|fabriquer|construire|créer)\s+(.+)", "es": r"\b(?:hacer|construir|crear)\s+(.+)",
    "pl": r"\b(?:zrobić|zbudować|zrobienie|budowa)\s+(.+)", "ru": r"\b(?:сделать|построить|смастерить)\s+(.+)", "he": r"\b(?:להכין|לבנות|ליצור)\s+(.+)",
}.items()}
CHINESE = re.compile(r"(?:当作|当成|当做|用作|作为|做成|制成|变成|改成|做为|制作|充当|代替|替代|当|作|做|成)([^,，。;；、.!！?？\s]{1,10})")
ENDINGS = frozenset("heit keit schaft heid schap satz lung rung nung".split())  # they end a compound without being a thing
PLACE = re.compile(r"^\s*(\d{1,2})\s*[.、)）]?\s*(?=\D)")


def lists() -> Path:
    return CACHE.parent / "creative" / "test" / "tongues"


def make_lists() -> None:
    """Per language: what a word means in English with the part of speech and how sure it is, and what it is a form of."""
    means = {k: collections.defaultdict(collections.Counter) for k in CODES.values()}
    forms = {k: collections.defaultdict(set) for k in means}
    plain = lambda s: s.replace("_", " ").lower()
    with gzip.open(CACHE.parent / "creative" / "src" / "conceptnet.csv.gz", "rt", encoding="utf-8") as f:
        for line in f:
            _, kind, a, b, about = line.rstrip("\n").split("\t", 4)
            if kind not in ("/r/Synonym", "/r/FormOf"):
                continue
            a, b = a.split("/"), b.split("/")
            if kind == "/r/Synonym" and a[2] == "en":
                a, b = b, a
            if a[2] in means and kind == "/r/Synonym" and b[2] == "en":
                means[a[2]][plain(a[3])][plain(b[3]), a[4] if len(a) > 4 else ""] += json.loads(about).get("weight", 1.0)
            elif a[2] in means and kind == "/r/FormOf" and a[2] == b[2]:
                forms[a[2]][plain(a[3])].add(plain(b[3]))
    lists().mkdir(parents=True, exist_ok=True)
    for k in means:
        data = {"means": {w: [[e, pos, x] for (e, pos), x in sorted(c.items())] for w, c in means[k].items()}, "forms": {w: sorted(s) for w, s in forms[k].items()}}
        with gzip.open(lists() / f"{k}.json.gz", "wt", encoding="utf-8", compresslevel=3) as f:
            json.dump(data, f, ensure_ascii=False)


@lru_cache(maxsize=None)
def dictionary(code: str) -> tuple[dict, dict]:
    with gzip.open(lists() / f"{code}.json.gz", "rt", encoding="utf-8") as f:
        data = json.load(f)
    return data["means"], data["forms"]


@lru_cache(maxsize=1 << 16)
def speech(code: str, word: str) -> collections.Counter:
    """How much the word is a noun, a verb, an adjective ("n", "v", "a", "s", "" unknown): itself, else what it is a form of."""
    means, forms = dictionary(code)
    n: collections.Counter = collections.Counter()
    for w in (word, *forms.get(word, ())):
        for _, pos, x in means.get(w, ()):
            n[pos] += x
        if n:
            break
    return n


@lru_cache(maxsize=1 << 16)
def english(code: str, word: str, m: Memory) -> tuple[int, ...]:
    """The things of the memory the word can mean."""
    means, forms = dictionary(code)
    for w in dict.fromkeys((word, *forms.get(word, ()))):
        got: collections.Counter = collections.Counter()
        for e, pos, x in means.get(w, ()):
            if pos in ("", "n") and (i := m.find(e)):
                got[i] += x * (2 if pos == "n" else 1)
        best = sorted(got, key=lambda i: (-got[i], -m.freq[i], i))
        if best and m.texts[best[0]] in NO_THING:
            return ()
        if best := [i for i in best if i in m.things and m.texts[i] not in NO_THING]:
            return tuple(best[:MEANINGS])
    return ()


@lru_cache(maxsize=1 << 16)
def a_word(code: str, word: str) -> bool:
    """A word of the language, with or without the letters that join it to the next, or made of such words."""
    means, forms = dictionary(code)
    if any(len(w) > 2 and (w in means or w in forms) for w in (word, *(word.removesuffix(x) for x in ("s", "n", "en", "es", "er", "e")))):
        return True
    return any(a_word(code, word[:at]) and a_word(code, word[at:]) for at in range(3, len(word) - 2))


def noun(code: str, word: str, m: Memory) -> tuple[int, ...]:
    k = speech(code, word)
    if k["v"] > k["n"] or k["a"] + k["s"] > k["n"] + k[""] or code in HEAD_LAST and word.endswith("en") and k["v"] and k["v"] * 2 >= k["n"]:
        return ()
    if got := english(code, word, m):
        return got
    if code in HEAD_LAST and len(word) > 6 and not word.endswith("en") and not k["n"]:  # a compound: the longest end that is a word
        for at in range(3, len(word) - 3):
            end = word[at:]
            k = speech(code, end)
            if end not in ENDINGS and k["v"] <= k["n"] and a_word(code, word[:at]) and (got := english(code, end, m)):
                return got
    return ()


def first_noun(code: str, words: list[str], m: Memory, n: int) -> tuple[int, ...]:
    """The thing named within the first `n` words, unless a verb, a purpose or a noun that is no thing comes before it."""
    for w in [w for w in words if w not in SMALL[code]][:n]:
        if w in STOP[code]:
            return ()
        if got := noun(code, w, m):
            return got
        k = speech(code, w)
        if k["v"] > k["a"] + k["s"] or k["n"] and k["n"] >= k["v"] + k["a"] + k["s"]:
            return ()
    return ()


def chinese(text: str, m: Memory) -> tuple[int, ...]:
    verb = lambda w: speech("zh", w)["v"] > speech("zh", w)["n"]

    def last(phrase: str) -> tuple[int, ...]:
        """The noun a phrase ends in, the longest that is a word, unless a verb stands before it."""
        phrase = re.sub(r"(?:用|使用|来|的|了|等|吧)+$", "", phrase)
        for at in range(len(phrase)):
            w, before = phrase[at:], phrase[:at]
            if len(w) == 1 and len(phrase) > 1:
                break
            if got := english("zh", w, m):
                acts = verb(w) or any(verb(before[:k]) and not speech("zh", before[:k])["a"] for k in range(1, len(before) + 1))
                return () if acts else got
        return ()

    for g in CHINESE.finditer(text):
        if got := last(g[1]):
            return got
    first = re.split(r"[,，。;；、.!！?？\s]", text)[0]
    return last(first) if 1 <= len(first) <= 6 and not CHINESE.search(first) else ()


def names(code: str, answer: str, m: Memory) -> tuple[int, ...]:
    """The thing an answer turns the object into, as up to three meanings; empty when it names none."""
    text = PLACE.sub("", re.sub(r"[(（][^)）]*[)）]?", " ", answer.lower().replace("’", "'"))).strip()
    if code == "zh":
        return chinese(text, m)
    text = re.split(r"[/;.!?\n:]|, | - ", text)[0]
    for pattern in (AS[code], MAKE[code]):
        if g := pattern.search(text):
            return first_noun(code, re.findall(r"[^\W\d_]+", g[1]), m, 3)
    words = re.findall(r"[^\W\d_]+", text)
    while words and words[0] in SMALL[code]:
        words = words[1:]
    if not words or words[0] in STOP[code]:
        return ()
    if code not in HEAD_LAST:
        return first_noun(code, words, m, 2 if code in ("pl", "ru") else 1)  # there an adjective may stand first
    if len(words) > 2:
        return ()
    if len(words) == 2:  # an adjective and a noun, but neither "bread cutting" nor two nouns that make no compound
        k = speech(code, words[0])
        if words[1].endswith("en") and speech(code, words[1])["v"] or k["n"] > k["a"] + k["s"]:
            return ()
    return noun(code, words[-1], m)


# ---- the answers


@dataclass(frozen=True)
class Answer:
    things: tuple[int, ...]  # what the object is turned into, up to three meanings; empty when the answer names no thing
    mark: float  # originality, people's mark; the scale is the study's own
    place: int | None  # the number the person wrote before it


def rows(task: str) -> Iterator[tuple[str, str, str, float]]:
    """(language, question, answer, mark) of one task."""
    for part in ("train", "validation", "test"):
        with gzip.open(SRC / f"muce_{part}.jsonl.gz", "rt", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if r["TasksNamesFull"] == task:
                    said = r["messages"][1]["content"]
                    yield r["Language"], r["Prompt"], said if isinstance(said, str) else said[0]["text"], r["facsco_grm_scaled"]


def objects(language: str) -> dict[str, str]:
    return {k.replace("_", " "): v.replace("_", " ") for k, v in (pair.split("=") for pair in OBJECTS[language].split())}


def said(m: Memory, confirm: bool) -> dict[tuple[str, str], list[Answer]]:
    """By language and object. To choose on, objects whose English answers had been read; to confirm on, the others."""
    called = {(language, foreign): name for language in OBJECTS for foreign, name in objects(language).items()}
    out: dict[tuple[str, str], list[Answer]] = collections.defaultdict(list)
    for language, foreign, answer, mark in rows("Alternate Uses of Objects Task"):
        name = called.get((language, foreign))
        if name is None or (name in READ) == confirm:
            continue
        things, place = names(CODES[language], answer, m), PLACE.match(answer)
        out[language, name].append(Answer(() if m.find(name) in things else things, mark, int(place[1]) if place else None))
    if confirm:
        for u in cr_data.many(ENGLISH, m.find):
            got, name = thing(u.answer, m.ids), ENGLISH[u.object]
            out["english", name].append(Answer((m.ids[got],) if got and got != name and m.ids[got] in m.things else (), u.score, None))
    return dict(out)


def main() -> int:
    from run_creative import memory

    if not all((lists() / f"{k}.json.gz").exists() for k in CODES.values()):
        make_lists()
    got = said(memory(), False)
    for (language, name), answers in sorted(got.items(), key=lambda x: (x[0][0], -len(x[1]))):
        print(f"{language:8} {name:12} {len(answers):5} answers, {sum(bool(a.things) for a in answers):5} name a thing, {sum(a.place is not None for a in answers):5} with a place")
    return 0


if __name__ == "__main__":
    sys.exit(main())
