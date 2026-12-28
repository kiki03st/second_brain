"""How a word is written inside a sentence: more than one of it, with "a" or "an", what somebody does now and did before.

English spelling only. The words that go their own way are listed; what is not listed is taken to be regular.
"""

from brain.calc.creative.words import DONE

MANY = dict(pair.split(":") for pair in (
    "man:men woman:women child:children person:people foot:feet tooth:teeth goose:geese mouse:mice louse:lice ox:oxen die:dice penny:pennies "
    "knife:knives wife:wives life:lives leaf:leaves loaf:loaves half:halves calf:calves shelf:shelves elf:elves self:selves wolf:wolves thief:thieves scarf:scarves hoof:hooves "
    "sheep:sheep deer:deer fish:fish moose:moose shrimp:shrimp salmon:salmon trout:trout aircraft:aircraft spacecraft:spacecraft species:species series:series samurai:samurai "
    "pants:pants scissors:scissors pliers:pliers glasses:glasses jeans:jeans pajamas:pajamas trousers:trousers shorts:shorts tights:tights stairs:stairs clothes:clothes tongs:tongs tweezers:tweezers binoculars:binoculars "
    "potato:potatoes tomato:tomatoes hero:heroes echo:echoes mosquito:mosquitoes volcano:volcanoes mango:mangoes tornado:tornadoes cactus:cacti fungus:fungi").split())
ONE = {more: one for one, more in MANY.items() if one != more}
DID = dict(pair.split(":") for pair in (
    "be:was bear:bore beat:beat become:became begin:began bend:bent bite:bit blow:blew break:broke bring:brought build:built burst:burst buy:bought catch:caught choose:chose "
    "come:came cost:cost creep:crept cut:cut deal:dealt dig:dug do:did draw:drew dream:dreamed drink:drank drive:drove eat:ate fall:fell feed:fed feel:felt fight:fought find:found "
    "flee:fled fly:flew forget:forgot freeze:froze get:got give:gave go:went grind:ground grow:grew hang:hung have:had hear:heard hide:hid hit:hit hold:held hurt:hurt keep:kept know:knew "
    "lay:laid lead:led leave:left lend:lent let:let lie:lay light:lit lose:lost make:made mean:meant meet:met pay:paid put:put read:read ride:rode ring:rang rise:rose run:ran say:said see:saw "
    "sell:sold send:sent set:set sew:sewed shake:shook shine:shone shoot:shot shut:shut sing:sang sink:sank sit:sat sleep:slept slide:slid speak:spoke spend:spent spin:spun split:split spread:spread "
    "spring:sprang stand:stood steal:stole stick:stuck sting:stung strike:struck swallow:swallowed sweep:swept swim:swam swing:swung take:took teach:taught tear:tore tell:told think:thought throw:threw "
    "wake:woke wear:wore weave:wove weep:wept win:won wind:wound write:wrote").split())
OVER = DONE | {"be": "been", "begin": "begun", "come": "come", "do": "done", "feed": "fed", "go": "gone", "have": "had", "hear": "heard", "hit": "hit", "keep": "kept", "lay": "laid", "leave": "left", "light": "lit",
               "read": "read", "ride": "ridden", "run": "run", "say": "said", "speak": "spoken", "stick": "stuck", "swim": "swum", "win": "won"}
VERB = {form: verb for table in (OVER, DID) for verb, form in table.items() if form not in DID and form not in ("ground", "rose", "wound")}  # whose form it is: "grown" is of "grow"
GROWN = ("shelf", "knife", "wife", "leaf", "loaf", "wolf", "thief", "tooth", "foot", "goose", "mouse", "child", "fish", "sheep", "glasses", "pants", "shorts", "clothes")  # also at the end of a longer word
VOWELS = "aeiou"
BEFORE = ("un", "re", "out", "over")  # what may stand before a verb that doubles its last letter: "unzip"
LOUD_END = frozenset("admit begin commit compel control equip expel forbid forget occur omit patrol permit prefer propel quit quiz refer regret submit transfer transmit".split())
AN = ("hour", "honest", "honor", "heir")  # said without their h
A = ("uni", "use", "eu", "one", "ukulele", "ufo", "utensil", "urin")  # said as if a consonant came first


def last(phrase: str, change) -> str:
    """The phrase with its last word changed."""
    *rest, word = phrase.split(" ")
    return " ".join([*rest, change(word)])


def hiss(word: str) -> bool:
    return word.endswith(("s", "x", "z", "ch", "sh"))


def many(noun: str) -> str:
    """More than one of it."""
    def one(word: str) -> str:
        if word in MANY:
            return MANY[word]
        if (end := next((w for w in GROWN if word.endswith(w)), None)) and word != "mongoose":  # bookshelf, werewolf, grandchild
            return word[: -len(end)] + MANY[end]
        if word.endswith(("asis", "isis", "ysis", "esis", "osis", "axis")):
            return word[:-2] + "es"
        if word.endswith("man") and len(word) > 5 and word not in ("human", "german", "talisman", "caiman", "shaman"):
            return word[:-3] + "men"
        if word.endswith("y") and word[-2:-1] not in VOWELS:
            return word[:-1] + "ies"
        return word + ("es" if hiss(word) else "s")

    return last(noun, one)


def capital(text: str) -> str:
    """As a sentence begins. What stands in capitals stays so."""
    return text[:1].upper() + text[1:]


def an(noun: str) -> str:
    """The noun with the article it takes."""
    vowel = noun[:1] in VOWELS and not noun.startswith(A) or noun.startswith(AN)
    return ("an " if vowel else "a ") + noun


def doubles(verb: str) -> bool:
    """Is the last letter written twice, as in "stopped" and "unzipped"? Only what ends in one short syllable that is said loudest does so."""
    if verb in LOUD_END:
        return True
    stem = next((verb[len(b):] for b in BEFORE if verb.startswith(b) and len(verb) - len(b) > 2), verb)
    return 2 < len(stem) < 6 and stem[-1] not in VOWELS + "wxy" and stem[-2] in VOWELS and stem[-3] not in VOWELS and sum(c in VOWELS for c in stem) == 1


def ends(verb: str, end: str) -> str:
    """The verb with -ed or -ing."""
    if verb == "be":
        return verb + end
    if verb.endswith("ie") and end == "ing":
        return verb[:-2] + "ying"
    if verb.endswith("e") and not verb.endswith(("ee", "ye", "oe")) or verb.endswith(("ee", "ye", "oe")) and end == "ed":
        return verb[:-1] + end
    if verb.endswith("y") and verb[-2:-1] not in VOWELS and end == "ed":
        return verb[:-1] + "ied"
    return verb + (verb[-1] if doubles(verb) else "") + end


def first(phrase: str, change) -> str:
    """The phrase with its first word, the verb, changed."""
    verb, *rest = phrase.split(" ")
    return " ".join([change(verb), *rest])


def does(act: str) -> str:
    """What one alone does: "eat bread" becomes "eats bread"."""
    def one(verb: str) -> str:
        if verb in ("be", "have"):
            return {"be": "is", "have": "has"}[verb]
        if verb.endswith("y") and verb[-2:-1] not in VOWELS:
            return verb[:-1] + "ies"
        return verb + ("es" if hiss(verb) or verb.endswith("o") and not verb.endswith("oo") else "s")

    return first(act, one)


def did(act: str) -> str:
    return first(act, lambda verb: DID.get(verb) or ends(verb, "ed"))


def done(act: str) -> str:
    return first(act, lambda verb: OVER.get(verb) or DID.get(verb) or ends(verb, "ed"))


def doing(act: str) -> str:
    return first(act, lambda verb: ends(verb, "ing"))
