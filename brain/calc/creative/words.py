"""Words as the memory keeps them: which ones carry no meaning of their own, which are never said, which are persons,
peoples, lands or no objects, and how a text is cut into words."""

import re
from pathlib import Path

GRAMMAR = frozenset(
    "a an the of to in on at by for with and or but not is are was were be been am it its this that these those as from "
    "you your i my me we our us he his him she her they their them who whom whose which what can will would could should "
    "may might shall must do does did have has had if than then so there here when where how why s t d ll ve re m".split()
)
ENDS = (("ies", "y"), ("ves", "f"), ("ves", "fe"), ("sses", "ss"), ("xes", "x"), ("ches", "ch"), ("shes", "sh"), ("es", "e"), ("men", "man"), ("s", ""))
DONE = dict(pair.split(":") for pair in (  # participles that do not end in -ed
    "bear:born beat:beaten bend:bent bite:bitten blow:blown break:broken build:built buy:bought catch:caught choose:chosen cut:cut draw:drawn "
    "drink:drunk drive:driven eat:eaten fall:fallen fight:fought find:found fly:flown forget:forgotten freeze:frozen give:given grow:grown hang:hung hide:hidden "
    "hold:held know:known lose:lost make:made put:put ring:rung rise:risen see:seen sell:sold send:sent set:set shoot:shot shut:shut sing:sung "
    "sink:sunk spin:spun split:split spread:spread steal:stolen sweep:swept swell:swollen take:taken teach:taught tear:torn tell:told throw:thrown "
    "wake:awake wear:worn weave:woven wind:wound write:written").split())
LISTS = Path(__file__).resolve().parents[2] / "data" / "creative"


def listed(name: str) -> frozenset[str]:
    """The words of a list made by hand, one per line."""
    return frozenset(line for line in (LISTS / name).read_text(encoding="utf-8").splitlines() if line and not line.startswith("#"))


PEOPLES = listed("peoples.txt")
UNSAID, PERSONS = listed("unsaid.txt") | PEOPLES, listed("persons.txt") | PEOPLES
NO_OBJECTS, LANDS = listed("no_objects.txt"), listed("lands.txt")
UNSAID_KO, PERSONS_KO = listed("unsaid_ko.txt"), listed("persons_ko.txt")
ALSO = frozenset("orient slum ghetto homeland motherland fatherland shantytown guinea panama bermuda chad mali niger togo".split())  # lands with a capital letter only
LAND = re.compile(r"\b(?:" + "|".join(sorted((land.capitalize() if land in ALSO else land if land != land.lower() else f"(?i:{land})" for land in LANDS), key=len, reverse=True)) + r")\b")


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z]+", text.lower().replace("'", "").replace("’", ""))


def singulars(word: str) -> list[str]:
    """What the word could be the plural of, likeliest first."""
    return [word[: -len(end)] + new for end, new in ENDS if word.endswith(end) and len(word) > len(end) + 1]


def participles(verb: str, going_on: bool) -> list[str]:
    """How the verb may be written before a noun: "burning" for what is going on, "burned" for what is over."""
    if not going_on and verb in DONE:
        return [DONE[verb]]
    end, vowel = "ing" if going_on else "ed", lambda letter: letter in "aeiou"
    stems = [verb.removesuffix("e")]
    if len(verb) > 2 and vowel(verb[-2]) and not vowel(verb[-3]) and not vowel(verb[-1]):
        stems.append(verb + verb[-1])
    if verb.endswith("y") and not going_on:
        stems.append(verb[:-1] + "i")
    return [stem + end for stem in stems]
