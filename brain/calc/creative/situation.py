"""What somebody tells of a day in Korean, put in English sentence by sentence, for the questions that begin with a scene: what to do about
it, what is good about it, how it feels, what a tale of it might be called. "기차를 놓쳤는데 비까지 와." is "You missed the train. It rains."

By rules (source: design), with the clause reader of `hear`. A sentence is cut where its verb goes on ("…는데", "…지만", "…아서"), and every
piece has to be understood, or the whole is not. Who tells it is "you" in the question, a friend of whom no more is said is "your friend",
and so is what one has about oneself: "지갑을 잃어버렸어" is "You lost your wallet.". What is told of a place by a clause of its own stays with
it: "새가 울지 않는 숲" is a forest where birds never sing."""

import re
from dataclasses import dataclass, replace

from brain.calc.creative import feel, hear, speak
from brain.calc.creative.feel import NOUN_OF
from brain.calc.creative.forms import an, did, does, doing, done
from brain.calc.creative.hangul import inflect, particle, stems
from brain.calc.creative.hear import IF, OF, SAID, Clause, Heard, Thing
from brain.calc.creative.memory import PERSON, Memory
from brain.calc.creative.stage import ACT, ANIMAL, ARTIFACT, HAPPENING, PLACE, TIME, countable, named, verbs

KINDS = frozenset("solve combine title research experiment bright feels feelings feeling evoke".split())  # the kinds whose Korean is read here
YOU, SOMEBODY = Thing("you", "you"), Thing("somebody", "somebody")
JOINS = (  # how a clause ends after which another one follows, and
    "았는데도", "는데도", "은데도", "았는데", "는데", "은데", "았지만", "지만", "았으니까", "니까", "았더니", "더니", "았다가", "다가", "아서", "았고", "고", "느라", "면서", "며", "길래", "자마자", "자", "아",
)
UNTIMED = frozenset(("다가", "아서", "고", "느라", "면서", "며", "길래", "자마자", "자", "아"))  # those that leave it to the next one when it was,
SAME = frozenset(("더니", "다가", "았다가", "아서", "고", "았고", "느라", "면서", "며", "자마자", "아"))  # and those after which it is mostly the same who does it
TOLD = (*SAID, "잖아", "잖아요", "았잖아", "았잖아요", "았습니다", "습니다", "지 뭐야", "았지 뭐야", "겠어", "겠어요", "겠다", "겠네")
LEFT = (*TOLD, *JOINS, "는", "은", "던", "을", "았을", "았던", *IF)  # and how the last one does that is cut off before the question: 기차를 놓쳤을 (때), 기차를 놓치면
YOUR_PEOPLE, YOUR_THINGS = frozenset(named("your_people")), frozenset(named("your_things"))
FILLING = frozenset("너무 정말 진짜 하필 하필이면 글쎄 그만 벌써 또 막 계속 자꾸 자꾸만 그런데 근데 그래서 그리고 하지만 오늘 아주 꽤 좀 조금 많이 결국 이제 지금 아직 아직도 요즘 사실 심지어".split())
MINE = re.compile(r"^(?:내|제|나의|저의|우리|저희)(?= )")
MINE_IN = re.compile(r"(?<!\S)(?:내|제|나의|저의|우리|저희) (?=\S)")
DEAR = re.compile(r"(?:(\S+?)[이가] )?(?:(?:가장|제일|정말|아주|자주|늘|즐겨) )*(?:아끼는|아끼던|좋아하는|좋아하던|사랑하는|(?<=즐겨 )\S+[는던]|(?<=자주 )(?:가|들르|찾)[는던]) (?=[^\s,]+)")  # 할머니가 아끼는 꽃병
UNLIKED = re.compile(r"(?:내 )?(?:마음에 안 드는|마음에 들지 않는|맘에 안 드는|맘에 들지 않는|싫어하는|좋아하지 않는) (?=\S+)")
HOLDS = re.compile(r"((?:\S+[는은던한운] )?\S+)[이가] (?:든|들어 있는|들어있는|담긴|담겨 있는|들은|있는) (\S+)")  # 편지가 든 병
LACKS = re.compile(r"((?:\S+[는은던한운] )?\S+?)(?:[이가]|도)? 없는 (\S+)")  # 창문이 없는 집
FULL = re.compile(r"((?:\S+ )?\S+?)(?:으로|로) (?:가득한|가득 찬|꽉 찬|가득찬) (\S+)")
LAST_DAY = re.compile(r"(.+\S는) (마지막|첫) ?날(?:이야|이다|이에요|입니다|이네|이었어|이었다|이거든|인데)?")
WILL_NOT = re.compile(r"(\S.* )?안 (\S+려고) (하\S*|한\S*|해\S*|했\S*)")
ASKS_FOR = re.compile(r"(\S+(?: \S+)?[이가은는]) (\S.*) 달라고 (하\S*|한\S*|해\S*|했\S*|부탁\S*|졸라\S*|조르\S*)")
WOULD_BE = re.compile(r"(\S+(?: \S+)?[이가은는]) (\S+(?: \S+)?)[이가] 되고 (싶\S+)")  # 로봇이 사람이 되고 싶다
SUBJECTS = re.compile(r"^((?:\S+ )??\S+)[이가] ((?:\S+ ){0,2}?\S+[이가]) (?=(?:\S+ )*\S+$)")  # 차가 시동이 안 걸려
LIVELY = re.compile(r"(?:발견|도착|방문|구경|만나|만났|찾|들르|들렀|들러|알게|보았|봤|(?<!도망)(?<!날아)(?<!달아)(?<!나)(?<!떠나)갔|가게|왔|이르)")  # what somebody does who comes upon something
DATES = frozenset(w.replace("_", " ") for w in "presentation interview job_interview exam test performance recital audition speech surgery operation deadline appointment meeting trip concert".split())  # what one has on a day
FLOOR = re.compile(r"(?:(?:내|제|우리|저희) )?(?:집|방|아파트|사무실)[은이가] (\d+|[가-힣]+) ?층(?:이|에 있)\S*")
FLOORS = dict(zip("일 이 삼 사 오 육 칠 팔 구 십".split(), range(1, 11)))
TO_DEATH = re.compile(r"(\S+) 죽(?:겠\S*|는 줄 알았\S*|을 것 같\S*|을 지경이\S*)")  # who dies of hunger is very hungry
FOR_SOMEBODY = re.compile(r"(\S*[가-힣]) ?주(고(?= 싶)|려고|려면)")  # 때려 주고 싶다
ON_AND_ON = re.compile(r"(\S+[아어여해라러려워와춰켜져]) 가(?:고 있|는 중이)")  # 시들어 가고 있다
MEANWHILE = re.compile(r"((?:[가-힣\d]+ ){1,2}동안) (\S+(?:에서|에)) (?=\S*(?:산|사는|살던|살았던|있는|있던|있었던|잠든|자던|일한|일하는|숨은|갇힌|머문) )")  # 백 년 동안 섬에서 산 가족
HELPING = frozenset("주다 보다 버리다 놓다 두다 가다 오다 내다 있다 계시다 지다 드리다 대다 치우다 하다 죽다".split())  # verbs that only go with the one before them: 때려 주고, 죽어 가고
NTH = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth", 7: "seventh", 8: "eighth", 9: "ninth", 10: "tenth", 11: "eleventh", 12: "twelfth", 13: "thirteenth", 15: "fifteenth", 20: "twentieth"}


@dataclass(frozen=True)
class Told:
    """One piece of what is told."""

    text: str  # as a sentence, without its point
    who: Thing | None = None  # of whom it is told


def read(memory: Memory, kind: str, text: str) -> Heard | None:
    """What a question of these kinds asks about, in English, with the words it was asked in."""
    said = plainly(memory, hear.tidy(hear.spaced(memory, text))).strip(" .!," if kind == "title" else " .?!,")
    acts: dict[str, str] = {}
    left: tuple[str, ...] = ()
    if kind == "feeling":
        en = spoken_of(memory, said)
    elif kind == "evoke":
        en = felt(said)
    elif kind == "combine":
        aim = re.sub(r"(?:려면|려고|기 위해서?|는 데|기에|(?<=[가-힣]) 때)$", lambda m: {"는 데": "는", "기에": "기"}.get(m[0], m[0].split(" ")[0] if " " in m[0] else m[0]), said)
        got = hear.aimed(memory, re.sub(r"(\S+)려[면고]$", lambda m: next((f"{verb[:-1]}는" for verb in stems(m[0], m[0][-2:]) if hear.verb_known(memory, verb)), m[0]), aim) + " 방법")
        en = got[0].removeprefix("help people ") if got is not None and got[0] else None
        acts = {form(en): got[1] for form in (str, doing, does, did)} if en and got[1] else {}
    elif kind == "experiment":
        en = next((f"You think that {that}." for one in (said, re.split(r"(?<=[.!?…])\s+", said)[-1]) if (that := claim(memory, tuple(one.split(" "))))), None)  # 우리 개가 웃는 걸 봤어. 개가 정말 웃는지: that is what is to be tested
    else:
        if kind == "research" and (m := re.fullmatch(r"(?:혹시 )?(\S+(?: \S+)*?에)서?", said)):  # 북쪽에 있는 낯선 건물에서
            said = f"{m[1]} 도착했어"
        en, left = scene(memory, said, tale=kind == "title") or ("", ())
    if not en:
        return None
    en = smooth(hear.next_door(said, en))
    names = hear.called(memory, tuple(re.sub(r"[?!.,…]", " ", said).split()), en)
    return Heard(en, speak.Own(things=names, acts=acts), left=left)


def smooth(en: str) -> str:
    """With the small words that go with the verb, whatever the Korean particle was."""
    en = re.sub(r"\b(borrow(?:s|ed)?|receive[sd]?) to ", r"\1 from ", re.sub(r"\b(borrow(?:s|ed)?) (?:in|at) (?=(?:(?:the|your|a) )?librar)", r"\1 from ", en))
    en = re.sub(r"\b(break|breaks|broke) in in\b", r"\1 into", en)
    en = re.sub(r"\bhave not enough\b", "do not have enough", re.sub(r"\bhas not enough\b", "does not have enough", en))
    en = re.sub(r"\b(makes?|made) moods (good|better|bad|worse)\b", r"\1 people feel \2", en)
    en = re.sub(r"\btoo (good|pretty|fun|funny|happy|delicious|tasty|beautiful|nice|cute|glad|kind|interesting|exciting|tasty|cool|proud|thankful|grateful)\b", r"so \1", en)  # 너무 좋다 is no complaint
    en = re.sub(r"\b[Ii]t was so interesting\b", lambda m: f"{m[0][:2]} was so much fun", en)  # 너무 재미있었어
    en = re.sub(r"\b(leaves?|left) ((?:the|a|an) (?:\w+ ){0,3}?(?:adventure|trip|journey|voyage)s?)\b", lambda m: f"{ {'leave': 'set', 'leaves': 'sets', 'left': 'set'}[m[1]]} out on {m[2]}", en)  # 새로운 모험을 떠난다
    en = re.sub(r"\b(arrives?|arrived) at (?=(?:a|an|the|your) (?:\w+ )?(?:town|village|city|country)\b)", r"\1 in ", en)
    en = re.sub(r"\b(an invitation|invited|invitations) (?:in|at) (?=(?:the|your|a|their|somebody's|\w+'s) )", r"\1 to ", en)
    return re.sub(r"(^|[.] )The burglars\b", r"\1Burglars", en)


def plainly(memory: Memory, said: str) -> str:
    """The same without what is only a way of speaking: 배고파 죽겠어 is 아주 배고파."""
    known = lambda word: next((verb for verb in stems(word, "아") if hear.verb_known(memory, verb)), None)
    said = MEANWHILE.sub(r"\2 \1 ", said)
    said = re.sub(r"어쩔 줄(?:을)? 모르", "방법을 모르", said)
    said = re.sub(r"(?<!\S)할 (?:일이|일|게|것이) 없어", "심심해", re.sub(r"(?<!\S)할 일이 (?=(?:\S+ )?많)", "일이 ", said))
    said = re.sub(r"^((?:너무|정말|진짜|아주) )?웃겨(?:요|서)?(?: 죽(?:겠\S*|는 줄 알았\S*))?[.!]*$", "정말 재미있어", said)
    said = TO_DEATH.sub(lambda m: "때문에 힘들어" if m[1] == "때문에" else m[1] if m[1].startswith("싶") else f"아주 {m[1]}" if known(m[1]) else m[0], said)
    said = re.sub(r"(?<!\S)((?:윗|아랫|옆|앞)집)에서 (?!.*[이가] )", r"\1 사람들이 ", said)  # 윗집에서 매일 밤 쿵쿵 뛰어
    said = re.sub(r"(?<!\S)(핸드폰|휴대폰|휴대전화|노트북|컴퓨터|차|자동차|자전거) (배터리|시동|화면|전원|바퀴)([이가]) ", lambda m: f"{particle(m[1], '이')} {m[2]}{m[3]} ", said)
    said = re.sub(r"(?<=배터리가 )다 (?:됐|되었)", "나갔", said)
    said = re.sub(r"(?<!\S)(\S*[가-힣]) 고장 ?(?=[나난날났])", lambda m: f"{particle(m[1], '이')} 고장 " if m[1][-1] not in "이가은는을를도의에서로" and hear.named(memory, m[1]) else m[0], said)  # 세탁기 고장 나면
    said = re.sub(r"쏟아져 ?내(리|린|렸|려)", lambda m: {"리": "쏟아지", "린": "쏟아진", "렸": "쏟아졌", "려": "쏟아져"}[m[1]], said)
    said = re.sub(r"(파티|결혼식|모임|행사|잔치|회식|집들이|돌잔치)(?:에)? 초대(?:를)? ?받", r"\1에 초대받", said)
    said = re.sub(r"(?<=[가-힣]기) 전 (?=\S)", " 전에 ", said)  # 학교에 가기 전 상자를 발견한다
    said = re.sub(r"(\S*[가-힣]), (?:그러나|하지만|그런데) ", lambda m: f"{particle(m[1], '은')} " if m[1][-1] not in "이가은는을를에도고며서요다어아지데" and hear.named(memory, m[1]) else m[0], said)  # 늦잠을 자던 소년, 그러나
    said = turned(memory, said)
    said = FOR_SOMEBODY.sub(lambda m: inflect(verb, m[2]) if (verb := known(m[1])) else m[0], said)
    return ON_AND_ON.sub(lambda m: f"{inflect(verb, '고')} 있" if (verb := known(m[1])) and not hear.verb_known(memory, f"{m[1]}가다") else m[0], said)


HOW_IT_ENDS = tuple(sorted({*TOLD, *JOINS, *OF, *IF, "았던", "았을", "는다", "았을까", "을까"}, key=len, reverse=True))
SO_ENDS = {"ㄴ다": "다", "는다": "다", "는": "은", "는데": "은데", "는데도": "은데도"}  # as a word ends that says how something is
HAS_BEEN = re.compile(r"(\S+) 적[이은도]? ?있(어|었|다|습|는|거|네)[가-힣]*")
WISHED = ("꿈꾸다", "바라다", "원하다", "희망하다", "소망하다")  # 날기를 바란다: who hopes to fly


def turned(memory: Memory, said: str) -> str:
    """Verbs with one that only helps them, as they are said in a word: 알게 되었다 is 알아냈다, 날기를 꿈꾼다 is 날고 싶다."""
    of = lambda word, form: next((verb for verb in stems(word, form) if hear.verb_known(memory, verb)), None)
    said = HAS_BEEN.sub(lambda m: inflect(verb, "았" + {"어": "어", "었": "어", "다": "다", "습": "습니다", "는": "는데", "거": "거든", "네": "네"}[m[2][0]]) if (verb := of(m[1], "은")) else m[0], said)  # 배달된 적이 있어
    out, words = [], said.split(" ")
    while words:
        a, *words = words
        b, point = re.fullmatch(r"(.*?)([.,!?…]*)", words[0]).groups() if words else ("", "")
        ends = lambda *verbs_: next((end for end in HOW_IT_ENDS if any(verb in stems(b, end) for verb in verbs_)), None)
        what = re.sub(r"(?:를|만을|만)$", "", a)
        if a.endswith("게") and a not in ("어떻게", "그렇게", "이렇게", "저렇게") and (end := ends("되다")) and (verb := of(a, "게")):
            out.append(inflect({"알다": "알아내다"}.get(verb, verb), end) + point)
        elif what.endswith("기") and (end := ends(*WISHED)) and (verb := of(what, "기")):
            out += [inflect(verb, "고"), inflect("싶다", SO_ENDS.get(end, end)) + point]
        elif a == "싶어" and out and out[-1].endswith("고") and (end := ends("하다")):
            out.append(inflect("싶다", SO_ENDS.get(end, end)) + point)
        else:
            out.append(a)
            continue
        words = words[1:]
    return " ".join(out)


def felt(said: str) -> str | None:
    """The feeling somebody names, as one has it: 놀라게, 자부심을 느끼게, 슬픈 are surprised, proud and sad."""
    table = hear.table()
    words = re.sub(r"(?: (?:느낌|기분|감정|마음|생각)(?:이|을)? ?(?:들게|들도록|갖게|느끼게|주는)?| ?느끼게| ?느끼도록)$", "", said).split(" ")
    word = words[-1]
    for form in ("게", "도록", "은", "는", "아", "다"):
        for verb in (word,) if form == "다" and word.endswith("다") else stems(word, form):
            if verb in table["felt"]:
                return table["felt"][verb]
    noun = table["feeling"].get(re.sub(r"(?:을|를|이|가)$", "", word)) or table["feeling"].get(word)
    return next((a for a, n in NOUN_OF.items() if n == noun), None)


def spoken_of(memory: Memory, said: str) -> str | None:
    """The feeling that is spoken of: by its name, by what it is like (쓸쓸한 감정), or as the one somebody has to whom that happens."""
    words, names = said.split(" "), hear.table()["feeling"]
    for word in reversed(words):
        bare = re.sub(r"[^가-힣]", "", word)
        if (name := next((names[n] for n in (bare, *(bare.removesuffix(p) for p in OF_FEELING if bare.endswith(p))) if n in names), None)) is not None:
            return name
    for n, word in enumerate(words[1:]):
        if word.startswith(("감정", "느낌", "기분", "마음")) and (so := felt(re.sub(r"[^가-힣]", "", words[n]))) in NOUN_OF:
            return NOUN_OF[so]
    if len(words) == 1:
        return NOUN_OF.get(felt(said))
    got = scene(memory, said)
    likely = feel.felt(memory, got[0]) if got is not None else {}
    return NOUN_OF.get(max(likely, key=lambda name: (likely[name], name))) if likely else None


OF_FEELING = ("이라는", "라는", "이란", "을", "를", "이", "가", "은", "는", "과", "와", "에", "의")
A_TALE = re.compile(r"^(.+\S[는은던한운된른]) (?:(?:재미있는|신비로운|신비한|특별한|감동적인|따뜻한|슬픈|짧은|긴) )?(?:이야기|얘기|내용|동화|소설|영화|드라마|만화)(?:야|예요|이에요|이야|입니다|이다|다|인데|가 있\S*|를 들려\S*|를 들었\S*)?$")  # 소녀가 별을 찾는 이야기
TALE_OF = re.compile(r"^(.+\S) (\S+)의 (?:(?:재미있는|신비로운|특별한|감동적인|슬픈|짧은) )?(?:이야기|얘기|모험|여행)(?:야|예요|이에요|이야|입니다|이다|다)?$")  # 별을 잃어버린 소녀의 이야기
IT_IS_SAID = re.compile(r"(?<=[가-힣]다)고 (?:해요?|한다|합니다|하네요?|하더라|하는데|전해\S+|들었\S*)$")  # 요정이 산다고 해요


def scene(memory: Memory, text: str, tale: bool = False) -> tuple[str, tuple[str, ...]] | None:
    """All that is told and understood, and the parts that are not. None where nothing is, or not what has happened last: the question
    is about that. In a tale nobody is spoken to, and any part of it may give a title."""
    out: list[Told] = []
    left: list[str] = []
    text = re.sub(r"(?<!\S)누(?:가|군가)(?= )", "누군가가", text)
    sentences = [s for s in re.split(r"(?<=[.!?…])\s+", text) if re.search(r"\w", s) and not REQUEST.search(s)]
    sentences = [s for s in sentences if not s.rstrip().endswith("?")] or sentences if tale else sentences  # 이 소녀는 어떤 결말을 맞이할까? tells nothing
    whose_ = lambda m: "" if any(v in hear.taking() for form in ("는", "은") for v in stems(m[1], form)) else m[0]
    sentences = [re.sub(r"(?<=[고며서데만] )(?:그 )?[가-힣]+[이가] (\S+[가-힣]) (?=\S+[을를] )", lambda m: f"{m[1]} " if whose_(m) == "" else m[0], s.replace(",", "")) for s in sentences] if tale else sentences  # 그 빛이 이끄는 길을 따라간다: she does
    for n, s in enumerate(sentences):
        last, s = n == len(sentences) - 1, IT_IS_SAID.sub("", re.sub(r"[?!.…\s]+$", "", s))
        endings = LEFT if last else TOLD
        if tale and (m := TALE_OF.match(s)) and hear.ends(m[1][-1]) == hear.N:
            s, endings = f"{particle(m[2], '이')} {m[1]}", LEFT
        elif tale and (m := A_TALE.match(s)):
            s, endings = m[1], LEFT
        words = tuple(re.sub(r"[?!.,…\"'“”‘’]", " ", s).split())
        if last and len(words) > 1 and words[-1] in ("날", "날에", "날은") and (verb := next((v for v in stems(words[-2], "은") if hear.verb_known(memory, v)), None)):  # 이사한 날: it has been
            words = (*words[:-2], inflect(verb, "았다"), words[-1])
            endings = TOLD
        words = words[:-1] if last and len(words) > 1 and words[-1] in ("때", "때는", "때에", "날", "날에", "날은") else words
        if last and words and words[-1] in ("대해", "대해서", "대하여", "관해", "관해서"):  # 네가 받은 선물에 대해 어떻게 느꼈어: that tells of nothing that happened
            return None
        if (got := pieces(memory, words, tale, out[-1].who if out else None, endings)) is not None:
            out += got
            continue
        some, lost = in_part(memory, words, tale, out[-1].who if out else None, endings)
        if last and not tale and (not some or lost and lost[-1][-1:] == words[-1:]):
            return None
        out += some
        left += [" ".join(w) for w in lost]
    return (" ".join(f"{t.text[:1].upper()}{t.text[1:]}." for t in out), tuple(left)) if out else None


def in_part(memory: Memory, words: tuple[str, ...], tale: bool, about: Thing | None, endings: tuple[str, ...]) -> tuple[list[Told], list[tuple[str, ...]]]:
    """What is understood of a sentence that is not as a whole, clause by clause, and what is not. Who the sentence began with is
    who the later clauses tell of."""
    stops = [k for k in range(1, len(words)) if words[k - 1] not in NO_STOP and (words[k - 1] in ("때", "때문에") or any(hear.verb_known(memory, verb) for ending in JOINS for verb in stems(words[k - 1], ending)))] + [len(words)]
    who = next((p.thing for n in range(1, min(6, len(words))) if (p := hear.cased(memory, words[:n])) is not None and p.thing is not None and p.case in ("이", "은")), about)
    out: list[Told] = []
    left: list[tuple[str, ...]] = []
    i = 0
    while i < len(words):
        for j in reversed([k for k in stops if k > i]):
            if (i, j) != (0, len(words)) and (got := pieces(memory, words[i:j], tale, who, endings if j == len(words) else JOINS)) is not None:
                out += got
                break
        else:
            j = next(k for k in stops if k > i)
            left.append(words[i:j])
        i = j
    return out, left


def pieces(memory: Memory, words: tuple[str, ...], tale: bool, about: Thing | None, endings: tuple[str, ...] = TOLD) -> list[Told] | None:
    """What a sentence tells, one clause after the other."""
    if words[-1].startswith("때문") and len(words) > 1:  # it tells why, and that is told like the rest
        words, endings = words[:-1], ("기", "았기")
    if (whole := piece(memory, words, endings, tale, about)) is not None:
        return [whole]
    was = any(stem.endswith("다") for end in ("았어", "았다", "았어요", "았습니다", "았네", "았지", "았는데", "았을", "았거든") for stem in stems(words[-1], end))
    for k in range(1, len(words)):
        if words[k - 1] == "바람에" and k > 2 and words[k - 2].endswith("는") and (left := piece(memory, words[: k - 1], ("는",), tale, about, was)) is not None and (right := pieces(memory, words[k:], tale, None, endings)) is not None:  # 휴지통이 쓰러지는 바람에
            return [left, *right]
        if words[k - 1] == "때문에" and k > 2 and (left := piece(memory, words[: k - 1], ("기", "았기"), tale, about)) is not None and (right := pieces(memory, words[k:], tale, None, endings)) is not None:
            return [left, *right]
        aims = words[:k] if words[k - 1].endswith("려고") else words[: k - 1] if words[k - 1] in ("위해", "위해서") and k > 2 else ()
        if aims and (aim := hear.clause(memory, aims, ("으려고", "기"), seen=True)) is not None and not aim.lost and not aim.mood and (right := pieces(memory, words[k:], tale, aim.who or about, endings)) is not None:  # 지우개를 찾으려고
            return [replace(right[0], text=f"{right[0].text} to {aim.act}"), *right[1:]]
        if tale and words[k - 1].endswith("면") and (left := piece(memory, words[:k], IF, tale, about)) is not None and (right := pieces(memory, words[k:], tale, None, endings)) is not None:  # 나무를 만지면 소원이 이루어진다
            return [replace(right[0], text=f"{right[0].text} when {left.text}"), *right[1:]]
        if words[k - 1] == "때" and k > 2 and (left := piece(memory, words[: k - 1], ("을", "았을"), tale, about, was)) is not None and (right := pieces(memory, words[k:], tale, left.who if tale else None, endings)) is not None:
            return [left, *right]
        if (m := IS.fullmatch(words[k - 1])) and m[2] in JOINING and (left := being(memory, tuple(w for w in words[: k - 1] if w not in FILLING) + words[k - 1: k], tale)) is not None and (right := pieces(memory, words[k:], tale, None, endings)) is not None:
            return [left, *right]
        for ending in JOINS if words[k - 1] not in NO_STOP else ():
            if not any(hear.verb_known(memory, verb) or verb in ("싶다", "하다") for verb in stems(words[k - 1], ending)):
                continue
            if ending == "아" and words[k] != "내" and any(verb in HELPING for end in (*JOINS, *endings) for verb in stems(words[k], end)):
                continue
            if (left := piece(memory, words[:k], (ending,), tale, about, was if ending in UNTIMED else None)) is None:
                continue
            alone = any(verb in OF_THEMSELVES for end in (*JOINS, *endings) for verb in stems(words[-1], end))  # 바지가 커서 자꾸 흘러내려요
            if (right := pieces(memory, words[k:], tale, left.who if ending in SAME or tale or alone else None, endings)) is not None:
                return [left, *right]
    return None


def piece(memory: Memory, words: tuple[str, ...], endings: tuple[str, ...], tale: bool, about: Thing | None, was: bool | None = None) -> Told | None:
    """What one clause tells, of whom it was told before (`about`) where it does not say of whom, and as over where the next one is."""
    if m := FLOOR.fullmatch(" ".join(words)):
        n = int(m[1]) if m[1].isdigit() else FLOORS.get(m[1], 0)
        return Told(f"you live on the {NTH[n]} floor", YOU) if n in NTH else None
    said_ = " ".join(words)
    if (m := FULL_OF.fullmatch(said_)) and (at := hear.named(memory, m[1])) is not None and (with_ := hear.named(memory, m[2])) is not None:  # 영화관에는 과거의 기억이 가득 차 있다
        return Told(owned(memory, f"{at.the} {'was' if was else 'is'} full of {with_.more}", words, "", tale), at)
    if (m := DECIDES.fullmatch(said_)) and (it := hear.clause(memory, tuple(m[1].split(" ")), ("기",), seen=True)) is not None and not it.lost and not it.mood:  # 소풍을 가기로 했어
        who_, one = teller(memory, words, it, tale, about)
        return Told(owned(memory, f"{one} decided to {it.act}", words, one, tale), who_)
    if (m := HARD_TO.fullmatch(said_)) and (it := hear.clause(memory, tuple(m[1].split(" ")), ("기",), seen=True)) is not None and not it.lost and not it.mood and not it.act.startswith("be "):  # 메뉴를 정하기 어려워
        who_, one = teller(memory, words, it, tale, about)
        return Told(owned(memory, f"{one} {'has' if who_ is not None and one not in ('you', 'I', 'we', 'they') and not who_.several and not who_.folk else 'have'} a hard time {doing(it.act)}", words, one, tale), who_)
    if (m := WILL_NOT.fullmatch(said_)) and (verb := next((v for v in stems(m[2], "으려고") if hear.verb_known(memory, v)), None)) and (end := next((e for e in HOW_IT_ENDS if "하다" in stems(m[3], e)), None)):
        got = piece(memory, tuple(f"{m[1] or ''}{inflect(verb, '고')} {inflect('싶다', SO_ENDS.get(end, end))}".split(" ")), endings, tale, about, was)  # 밥을 안 먹으려고 해
        return got and replace(got, text=re.sub(r"\b(wants|want|wanted) to\b", lambda w: {"wants": "does not want to", "want": "do not want to", "wanted": "did not want to"}[w[1]], got.text, count=1))
    if (m := ASKS_FOR.fullmatch(said_)) and (by := hear.cased(memory, tuple(m[1].split(" ")))) is not None and by.thing is not None and by.case in ("이", "은") and (it := hear.clause(memory, tuple(m[2].split(" ")), ("아",), seen=True)) is not None and it.who is None and not it.lost and not it.mood:
        one = by.thing.one.replace("my ", "your ") if by.thing.one.startswith("my ") else f"your {by.thing.one}" if by.thing.one in YOUR_PEOPLE and not tale else by.thing.the
        asks = "asked" if m[3].startswith("했") else "ask" if by.thing.several or by.thing.folk else "asks"
        return Told(owned(memory, f"{one} {asks} {'somebody' if tale else 'you'} to {re.sub('^borrow ', 'lend them ', it.act)}", words, "", tale), by.thing)  # 친구가 돈을 빌려 달라고 해
    if (m := WOULD_BE.fullmatch(said_)) and (who_ := hear.cased(memory, tuple(m[1].split(" ")))) is not None and who_.thing is not None and who_.case in ("이", "은") and (what := hear.named(memory, m[2])) is not None:
        want = "wanted" if m[3].startswith("싶었") else "want" if who_.thing.several or who_.thing.folk else "wants"
        return Told(f"{who_.thing.the} {want} to become {'human' if m[2] in ('사람', '인간') else an(what.one)}", who_.thing)
    if (m := LAST_DAY.fullmatch(said_)) and (did_ := hear.clause(memory, tuple(m[1].split(" ")), ("는",), seen=True)) is not None and not did_.lost and did_.who is None:
        return Told(owned(memory, f"you {did_.act} for the {'last' if m[2] == '마지막' else 'first'} time", words, "you", tale), YOU)
    if (m := I_AND.fullmatch(said_)) and (it := hear.named(memory, m[1])) is not None and it.words and (verb := next((v for end in endings for v in stems(m[2], end) if v in TO_ME), None)):  # 나는 고양이가 무서워
        over = re.search("[웠했았었됐]", m[2]) is not None or bool(was)
        return Told(f"you {did(TO_ME[verb]) if over and not TO_ME[verb].startswith('be ') else TO_ME[verb].replace('be ', 'were ' if over else 'are ', 1) if TO_ME[verb].startswith('be ') else TO_ME[verb]} {it.more}", YOU)
    if re.match(r"(?:나는|저는|난|전) \S+(?: \S+)?[이가] \S", said_) and (rest := hear.clause(memory, tuple(said_.split(" ")[1:]), endings, seen=True)) is not None and rest.who is not None and rest.who.words and alive(memory, rest.who):  # 나는 친구가 떠났어
        return piece(memory, tuple(said_.split(" ")[1:]), endings, tale, about, was)
    if (got := told_of(memory, said_, endings, tale, about, was)) is not None:
        return got
    if (got := has(memory, words, endings, tale, about)) is not None:
        return got
    plain = tuple(w for w in words[:-1] if w not in FILLING) + words[-1:]
    ahead = next((n for n in (2, 1) if len(plain) > n + 2 and " ".join(plain[:n]) in hear.table()["when"]), 0)
    if (m := SUBJECTS.match(" ".join(plain[ahead:]))) and (car := hear.cased(memory, tuple(m[0].split(" ")[: m[1].count(" ") + 1]))) is not None and car.case == "이" and m[1] not in ("내", "제", "우리"):  # of the car it is told that its engine does not start
        plain = (*plain[:ahead], *f"{particle(m[1], '은')} {m[2]} {' '.join(plain[ahead:])[m.end():]}".split(" "))
    said = hear.clause(memory, plain, endings, seen=True) or gone(memory, plain, endings)
    good = said is not None and not said.lost and (said.nobody or said.act.split(" ")[0] != "exist")
    comes = LIVELY.search(plain[-1]) is not None or plain[-1:] and any(verb in ("있다", "없다") for ending in endings for verb in stems(plain[-1], ending))
    others = not good or comes and not (said.who is None or lively(memory, said.who))  # may a clause with somebody else in it tell of a thing here
    if len(plain) > 2 and (got := where(memory, plain, endings, tale, about, was, others)) is not None:
        return got
    there_is = any(verb in ("있다", "없다", "생기다", "나다", "되다", "변하다", "바뀌다", "보이다") for ending in endings for verb in stems(plain[-1], ending))
    phrases = {" ".join((*plain[-1 - n: -1], verb)) for ending in endings for verb in stems(plain[-1], ending) for n in (1, 2) if len(plain) > n}
    deed = good and (said.who is not None and lively(memory, said.who) and not phrases.isdisjoint(hear.table()["does"]) or any(" " in p for p in phrases & hear.table()["does"].keys()) and said.sure >= 3)  # who is angry (화가 나다) holds no anger
    for told_ in (state, act) if there_is and not deed else (act, state):
        if (got := told_(memory, plain, words, said if good else None, endings, tale, about, was)) is not None:
            return got
    return being(memory, plain, tale)


I_AND = re.compile(r"(?:나는|저는|난|전) (\S+(?: \S+)?)[이가] (?:(?:너무|정말|참|아주|제일|가장) )*(\S+)")
TO_ME = {"무섭다": "be afraid of", "싫다": "dislike", "좋다": "like", "그립다": "miss", "부럽다": "envy", "필요하다": "need", "밉다": "hate", "걱정되다": "worry about", "귀찮다": "be tired of", "두렵다": "be afraid of", "보고 싶다": "miss"}  # what a thing is to somebody
NO_STOP = frozenset("내 네 제 안 못 더 새 왜 차 배 해".split())  # my thing, and nobody who puts something out
FULL_OF = re.compile(r"(\S+(?: \S+){0,2}?)에(?:는|도)? (\S.*?)[이가] 가득 ?(?:하\S*|한\S*|했\S*|해\S*|차 \S+|찼\S*|찬\S*|있\S*)")
DECIDES = re.compile(r"(\S+(?: \S+)*기)로 (?:하|한|해|했|결정하|결정했|결심하|결심했|마음먹|약속하|약속했)\S*")
HARD_TO = re.compile(r"(\S+(?: \S+)*기)(?:가|는|도)? (?:너무 |정말 |참 )?(?:어려|어렵|힘들|힘든|쉽지 않|만만치 않)\S*")
REQUEST = re.compile(r"(?:말해|얘기해|이야기해|들려|써|적어|지어|알려|설명해|표현해|생각해|상상해|요약해|찾아) ?(?:줘요?|주세요|봐요?|보세요|줄래요?|줄 수 있\S*)[.!?…]*$")  # 이 이야기를 한 문장으로 요약해 봐
JOINING = frozenset("인데 이라서 라서 이니까 이고 이지만 이었는데 였는데".split())  # after these it goes on
DAYS = {"오늘": "today", "내일": "tomorrow", "어제": "yesterday", "모레": "the day after tomorrow", "지금": "now", "이제": "now", "벌써": "already"}
NAMED = re.compile(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday|christmas|january|february|april|june|july|august|september|october|november|december)\b")
IS = re.compile(r"(.+?)(이었는데|였는데|이었어요?|였어요?|이었다|였다|인데요?|이야|이에요|예요|입니다|이다|다|이라서|라서|이니까|이고|이지만|이거든|야)")  # 친구 생일인데


def being(memory: Memory, words: tuple[str, ...], tale: bool) -> Told | None:
    """Who or what somebody is, or what day: 친구 생일인데, 오늘은 월요일이야, 소년은 왕이다."""
    if not (m := IS.fullmatch(words[-1])) or any(hear.verb_known(memory, verb) for ending in SAID for verb in stems(words[-1], ending)):
        return None
    *before, last = (*words[:-1], m[1])
    is_, who, when = "was" if m[2][:2] in ("이었", "였는", "였어", "였다") else "is", None, ""
    if before and (got := DAYS.get(re.sub(r"(?:은|는|이|가)$", "", before[0]))):
        when, before = f" {got}", before[1:]
    for n in range(len(before), 0, -1):
        if (part := hear.cased(memory, tuple(before[:n]))) is not None and part.thing is not None and part.case in ("은", "이"):
            who, before = part, before[n:]
            break
    if who is None and (day := hear.table()["when"].get(" ".join((*before, last)) + "에", "")).startswith("on "):  # 휴가 첫날인데
        return Told(owned(memory, f"it {is_} {day[3:]}{when}", words, "", tale))
    what = hear.named(memory, " ".join((*before, last)))
    if what is None or what.folk or not what.words:
        return None
    mine, field = what.one.split(" ")[0] in YOUR_PEOPLE and " " in what.one, memory.cat[what.words[0]]
    said = NAMED.sub(lambda m: m[1].capitalize(), f"the {what.one}" if mine else what.one if field == TIME or what.one == what.more or what.lone else an(what.one))
    if who is None:
        if (field in (ACT, HAPPENING) or what.one in DATES) and not mine:  # 내일은 시험이야
            return Told(owned(memory, f"you {'had' if is_ == 'was' else 'have'} {an(what.one)}{when}", words, "", tale), YOU)
        return Told(owned(memory, f"it {is_} {said}{when}", words, "", tale))
    if who.thing.one in ("me", "us") or who.thing.one in hear.SELVES:
        return Told(f"you {'were' if is_ == 'was' else 'are'} {said}{when}", YOU)
    several = who.thing.several or who.thing.folk
    return Told(owned(memory, f"{who.thing.the} {('were' if is_ == 'was' else 'are') if several else is_} {what.more if several else said}{when}", words, "", tale), who.thing)


GOES = {"가다": "go", "오다": "come", "나가다": "go out", "떠나다": "set out", "돌아오다": "come back", "돌아가다": "go back", "들어가다": "go in", "나오다": "come out", "다니다": "go around"}


def gone(memory: Memory, words: tuple[str, ...], endings: tuple[str, ...]) -> Clause | None:
    """What somebody goes to do: 바다를 건너 소녀를 찾으러 간다."""
    verb, form = next(((verb, form) for form in endings for verb in stems(words[-1], form) if verb in GOES), (None, ""))
    if verb is None or len(words) < 3 or not words[-2].endswith("러"):
        return None
    said = hear.clause(memory, words[:-1], ("으러", "러"), seen=True)
    return replace(said, act=f"{GOES[verb]} to {said.act}", before=form.startswith("았")) if said is not None and not said.mood else None


def act(memory: Memory, plain: tuple[str, ...], words: tuple[str, ...], said: Clause | None, endings: tuple[str, ...], tale: bool, about: Thing | None, was: bool | None) -> Told | None:
    """What somebody or something does."""
    if said is None:
        return None
    if said.verb in ("들리다", "보이다") and said.who is not None and re.match(r"be (?:heard|seen)", said.act) and not tale:  # 발소리가 들려: you hear footsteps
        said = replace(said, who=YOU, act=f"{'hear' if said.verb == '들리다' else 'see'} {said.who.more if said.who.several else an(said.who.one) if said.who.one != said.who.more else said.who.one}{said.act[8 if said.verb == '들리다' else 7:]}")
    who, subject = teller(memory, plain, said, tale, about if said.mood != "cannot" else None)
    if said.act == "close the door" and who is not None and is_place(memory, who):  # a restaurant
        said = replace(said, act="close")
    if said.verb == "있다" and hear.AT.match(said.act) and said.who is not None and not said.mood and not lively(memory, said.who) and said.who.one not in YOUR_THINGS:
        return Told(owned(memory, f"there {'are ' + said.who.more if said.who.several else 'is ' + an(said.who.one)} {said.act[3:]}", words, "", tale))
    if said.act.split(" ")[0] == "cry" and who is not None and who.one.split(" ")[-1] in SINGS:
        said = replace(said, act=SINGS[who.one.split(" ")[-1]] + said.act[3:])
    over = said.before or plain[-1].startswith(("있었", "계셨"))  # 숨어 있었다
    told_ = owned(memory, put(said, who, subject, over if was is None else was, "너무" in words), words, subject, tale)
    return Told(told_, who) if not re.search(r" (?:is|are|was|were|be)$", told_) else None  # the man is: what he is was not understood


def state(memory: Memory, plain: tuple[str, ...], words: tuple[str, ...], said: Clause | None, endings: tuple[str, ...], tale: bool, about: Thing | None, was: bool | None) -> Told | None:
    """How something is or what it has become: it turned blue, there is a hole in it."""
    got, given = hear.stated(memory, plain, endings), hear.first(memory, plain[:-1])
    if got is not None and plain[-1].startswith(("있었", "계셨")):  # 숨어 있었다
        got = re.sub(r"^(.*?) (is|are) ", lambda m: f"{m[1]} {'was' if m[2] == 'is' else 'were'} ", got[0]), got[1]
    if got is None or any(p.lost for p in given):
        return None
    how = "".join(f" {p.how}" for p in given if p.how and p.how not in got[0] and got[1] is None)  # overnight
    who = next((p.thing for p in given if p.case in ("이", "은") and p.thing is not None and alive(memory, p.thing)), None) if tale else None  # 왕이 고양이가 되어 성에 산다: it is the king who lives there
    return Told(owned(memory, got[0] + how, words, "", tale), who or about)


def lively(memory: Memory, who: Thing) -> bool:
    """Is it somebody, who may come upon something?"""
    return who.folk or who.one in ("he", "she", "they", "you", "me", "I", "somebody") or bool(who.words) and memory.cat[who.words[0]] == PERSON or who.one.split(" ")[-1] in YOUR_PEOPLE


def told_of(memory: Memory, said: str, endings: tuple[str, ...], tale: bool, about: Thing | None, was: bool | None) -> Told | None:
    """A clause with a thing of which something is told that can be said in a word or two: the favorite vase, a bottle with a letter in it."""
    for way in (DEAR, UNLIKED, HOLDS, LACKS, FULL):
        for m in way.finditer(said):
            if m.start() and said[m.start() - 1] != " ":
                continue
            rest = said[: m.start()] + (said[m.end():] if way in (DEAR, UNLIKED) else m[2] + said[m.end():])
            noun = (rest[m.start():].split(" ") or [""])[0]
            thing = next((p.thing for n in (2, 1) if (p := hear.cased(memory, tuple(rest[m.start():].split(" ")[:n]))) is not None and p.thing is not None), None) or hear.named(memory, noun)
            if thing is None or len(rest.split(" ")) < 2 or (got := piece(memory, tuple(rest.split(" ")), endings, tale, about, was)) is None:
                continue
            if way is DEAR:
                whose = hear.whose((m[1] + "이",)) or ((by := hear.named(memory, m[1])) and by.the) if m[1] else None
                if m[1] and whose is None:
                    continue
                whose = whose.replace("my ", "your ") + "'s" if whose not in (None, "I", "we") else "their" if got.who is not None and got.who.one not in ("you", "me", "I", "we", "us") and lively(memory, got.who) else "your"
                put_ = lambda name: f"{whose} favorite {name}"
            elif way is UNLIKED:
                put_ = lambda name: f"{'' if thing.several or thing.one == thing.more else 'a '}{name} that {'nobody likes' if tale else 'you do not like'}"
            else:
                holds = hear.named(memory, m[1])
                if holds is None:
                    continue
                one = holds.one if holds.one == holds.more else holds.more if holds.several else an(holds.one)
                put_ = lambda name: f"{an(name)} with {one} in it" if way is HOLDS else f"{an(name)} without {holds.more}" if way is LACKS else f"{an(name)} full of {holds.more}"
            for name in dict.fromkeys((thing.one, thing.more)):
                if (at := re.search(rf"\b(?:(?:the|a|an|your|their) )?{re.escape(name.removeprefix('the '))}\b", got.text)) is not None:
                    return Told(owned(memory, got.text[: at.start()] + put_(name.removeprefix("the ")) + got.text[at.end():], (), "", tale), got.who)
    return None


def teller(memory: Memory, words: tuple[str, ...], said: Clause, tale: bool, about: Thing | None) -> tuple[Thing | None, str]:
    """Of whom it is told, and as they are called."""
    who = said.who
    mine = hear.whose(words)
    if who is None:
        so = said.act.startswith("be ") and said.verb not in hear.FELT and not hear.AT.match(said.act) and is_like(memory, said.verb)  # 너무 시끄러워: it is, not you
        if said.verb in OF_THEMSELVES and about is not None and about != YOU and not lively(memory, about) and not any(p.thing for p in said.parts):  # 바지가 커서 자꾸 흘러내려요
            return about, about.the
        who = Thing("it", "it") if so and (about is None or about == YOU or not lively(memory, about)) else about or SOMEBODY if tale else YOU if about is None or not lively(memory, about) else about
        return who, who.the
    others = bool(who.words) and who.one not in ("it", "you") and not re.search(r"\b(?:I|me|us|we|self)$", who.one)
    if who.one in ("me", "us") or mine in ("I", "we") and not others:
        return YOU, "you"
    if mine in ("I", "we") and re.match(r"(?:\S+ )?(?:내가|제가|우리가) ", " ".join(words)):  # 내가 만든 케이크가 무너졌어: it is the cake that did
        return replace(who, several=False), f"your {who.one}"
    if mine in ("I", "we"):
        return YOU, "you"
    if mine and not tale and others and not lively(memory, who) and mine[3:] in YOUR_PEOPLE:  # 엄마가 만든 케이크가 무너졌어
        return replace(who, several=False), f"{mine}'s {who.one}"
    one = f"the {who.one}" if who.several and not who.every and who.one in YOUR_THINGS and not who.lone else who.the  # one phone, although the word says no number
    if mine and mine.startswith("my ") and who.one != "it" and not (tale and not MINE_IN.search(" ".join(words))):  # my best friend is more than my friend
        mine = f"my {who.one}" if who.one.endswith(f" {mine[3:]}") else mine
        return who, mine
    return replace(who, several=who.several and one != f"the {who.one}"), one


OF_THEMSELVES = frozenset("흘러내리다 벗겨지다 떨어지다 깨지다 찢어지다 터지다 구겨지다 줄어들다 늘어나다 빠지다 부서지다 망가지다 열리다 닫히다 꺼지다 켜지다 새다 녹다 타다 상하다 썩다 시들다 마르다 젖다 풀리다 끊어지다 무너지다".split())
SINGS = {"bird": "sing", "rooster": "crow", "frog": "croak", "cicada": "buzz", "cricket": "chirp", "cat": "meow", "wolf": "howl", "cow": "moo"}  # what 울다 is of them
BOUGHT = frozenset("사다 짓다 만들다 좋아하다 아끼다 남기다 빌리다 잃어버리다 찾다 발견하다 싫어하다 쓰다 그리다 팔다 주다 물려주다 보내다 숨기다 버리다 심다".split())  # what is told of the thing itself, also of a place


def is_like(memory: Memory, verb: str) -> bool:
    """Does it tell how something is, and not what somebody does or undergoes?"""
    return memory.db.execute("select 1 from ko where text = ? and pos = '형용사' limit 1", (verb,)).fetchone() is not None and \
        memory.db.execute("select 1 from ko where text = ? and pos = '동사' limit 1", (verb,)).fetchone() is None


def put(said: Clause, who: Thing | None, subject: str, over: bool, too: bool) -> str:
    """The clause as a sentence."""
    act = said.act
    if act.startswith("not ") and not said.mood:  # 모르다: nobody knows, she does not know
        said, act = replace(said, mood="" if said.nobody else "never"), act[4:]
        if not said.nobody:
            return f"{subject} {'did not' if over else 'do not' if subject == 'you' or who is not None and (who.several or who.folk) else 'does not'} {act}"
    if said.nobody:
        return f"nobody can {act}" if said.mood == "cannot" else f"nobody {did(act) if over else does(act)}"
    person = subject == "you" or who is not None and (who.folk or bool(who.words)) and subject not in ("it",)
    several = subject == "you" or who is not None and who.lone and who.several and who.one.endswith("s") or who is not None and not who.lone and (who.several or who.every or who.folk and who.one not in ("somebody", "something", "nobody", "everybody") or who.one == who.more and who.one.endswith("s") and who.one != "news")
    is_ = ("were" if several else "was") if over else "are" if several else "is"
    not_ = "did not" if over else "do not" if several else "does not"
    if act.startswith("be "):
        rest = act[3:]
        rest = f"too {rest}" if too and not hear.AT.match(act) else rest
        moods = {"never": f"{is_} not {rest}", "must": f"{'had' if over else 'have' if several else 'has'} to be {rest}", "want": f"{'wanted' if over else 'want' if several else 'wants'} to be {rest}",
                 "cannot": f"{'could not' if over else 'cannot'} be {rest}"}
        return f"{subject} {moods.get(said.mood, f'{is_} {rest}')}"
    if said.going and not said.mood:
        return f"{subject} {is_} {doing(act)}"
    now = lambda verb: verb if several else does(verb)
    alive = who is None or subject == "you" or person and who.words and is_somebody(who)
    moods = {
        "can": f"{'could' if over else 'can'} {act}", "cannot": f"{'could not' if over else 'cannot'} {act}", "must": f"{'had' if over else now('have')} to {act}",
        "need not": f"{not_} have to {act}", "want": f"{'wanted' if over else now('want')} to {act}", "stop": f"{'stopped' if over else now('stop')} {doing(act)}", "start": f"{'started' if over else now('start')} {doing(act)}",
        "about": (f"{'wanted' if over else now('want')} to {act}" if alive else f"{is_} about to {act}"), "almost": f"almost {did(act)}", "only": f"only {did(act) if over else now(act)}",
        "never": f"never {now(act)}" if alive and not over else f"{not_} {act}",
    }
    return f"{subject} {moods.get(said.mood) or (did(act) if over else now(act))}"


def is_somebody(who: Thing) -> bool:
    return who.one.split(" ")[-1] in YOUR_PEOPLE or who.folk


def owned(memory: Memory, text: str, words: tuple[str, ...], subject: str, tale: bool) -> str:
    """With what is yours called so: "my brother", the neighbor, and the wallet that you lost."""
    text = re.sub(r"\bfell out in\b", "fell into", re.sub(r"\bfalls? out in\b", "falls into", text))  # 변기에 빠지다
    text = re.sub(r"\bin (the|your|their|a|an) ((?:\w+ )?(?:" + ON_THESE + r"))\b", r"on \1 \2", text)
    text = re.sub(rf"\b({'|'.join(sorted(YOUR_PEOPLE, key=len, reverse=True))}|neighbor) (?=({'|'.join(sorted(YOUR_THINGS | OF_SOMEBODY, key=len, reverse=True))})\b)", r"\1's ", text)
    text = re.sub(r"\b(holes?) on\b", r"\1 in", text)
    text = re.sub(r"\b((?:buys?|bought|makes?|made|bakes?|baked|cooks?|cooked|knits?|knitted|builds?|built|finds?|found|gets?|got)(?: (?!to\b)\w+){1,4}) to (?=(?:your|the|a|an|their|his|her|my|somebody|friends?|people)\b)", r"\1 for ", text)
    text = re.sub(r"\b(is|are|was|were) seeing$", r"\1 watching", text)
    text = re.sub(r"^it (is|was) (?:difficult|hard|suffering) because of (?=.)", lambda m: f"you {'are' if m[1] == 'is' else 'were'} bothered by ", text)
    text = re.sub(r"\b(borrow(?:s|ed)?) (to|(?:the |your |a )?\w+ to) (?=(?:the |your |a )?(?:friend|neighbor|brother|sister|teacher|mother|father|librar)\w*\b)", lambda m: f"{m[1]} {m[2][:-2]}from ", text)
    text = SO_LONG.sub(lambda m: not_since(m[1]), text)
    if tale:  # nobody there is my grandmother unless it says so
        text = text if MINE_IN.search(" ".join(words)) else re.sub(r"\b[Mm]y (?=(?:own )?\w)", "the ", text)
        return re.sub(r"\bone's\b", "their", text)
    text = re.sub(r"\bmy\b", "your", re.sub(r"\bme\b", "you", re.sub(r"\bI am\b", "you are", re.sub(r"\bI was\b", "you were", text))))
    text = re.sub(r"\bI\b", "you", text)
    text = re.sub(r"\bone's\b", "your" if subject in ("", "you") else "their", text)
    text = re.sub(r"\b(take|takes|took) tests\b", r"\1 an exam", re.sub(r"\b(catch|caught) colds\b", r"\1 a cold", re.sub(r"\btheir (room|house|desk|bed)s\b", r"their \1", text)))
    text = re.sub(r"\btheir\b", "your", text) if subject == "you" else text
    said = " ".join(words)
    for m in MINE_IN.finditer(said):  # 내 신발을
        rest = said[m.end():].split(" ")
        thing = next((p.thing for n in (3, 2, 1) if n <= len(rest) and (p := hear.cased(memory, tuple(rest[:n]))) is not None and p.thing is not None), None)
        if thing is not None:
            text = re.sub(rf"\bthe ({re.escape(thing.one)}|{re.escape(thing.more)})\b", r"your \1", text)
    text = re.sub(rf"\bthe ((?:\w+ )?(?:{'|'.join(YOUR_PEOPLE)})s?)\b", r"your \1", text)
    if subject in ("", "you", "nobody") or subject.removeprefix("the ") in YOUR_THINGS:
        text = re.sub(rf"\bthe ({'|'.join(sorted(YOUR_THINGS, key=len, reverse=True))})\b", r"your \1", text)
    return text


def not_since(verb: str) -> str:
    """Who never eats for a year has not eaten for a year."""
    one = next((v for v in verbs(verb) if verb in (v, does(v), did(v))), verb)
    return f"{'had' if verb == did(one) != one else 'have' if verb == one else 'has'} not {done(one)}"


SO_LONG = re.compile(r"\bnever (\w+)(?= for (?:a|an|\w+) (?:hour|day|week|month|year|decade)s?\b)")
ON_THESE = "clothes|shirt|dress|pants|sweater|coat|skirt|tie|sofa|couch|carpet|rug|bed|floor|table|desk|wall|ceiling|stairs|roof|sidewalk|laptop|keyboard"  # what is spilt or found on it
OF_SOMEBODY = frozenset("letter letters birthday phone car house room vase photo picture trumpet drum music voice name wedding cooking food child children dream advice".split())


def has(memory: Memory, words: tuple[str, ...], endings: tuple[str, ...], tale: bool, about: Thing | None) -> Told | None:
    """What somebody has or lacks without a word on where: "달걀이 없어" is "you have no eggs", "내일 시험이 있어" "you have an exam tomorrow"."""
    verb = next((verb for ending in endings for verb in stems(words[-1], ending) if verb in ("있다", "없다", "모자라다", "부족하다", "많다")), None)
    if verb is None or len(words) < 2:
        return None
    given = tuple(p for p in hear.first(memory, tuple(w for w in words[:-1] if w not in FILLING)))
    what = [p for p in given if p.thing is not None]
    if not given or any(p.lost for p in given) or not what or len(what) > 2 or what[-1].case not in ("이", "은", "도") or any(p.where for p in what):
        return None
    thing, owner = what[-1].thing, what[0] if len(what) == 2 else None
    if owner is not None and owner.case == "에" and verb == "많다" and owner.thing.words and memory.cat[owner.thing.words[0]] in (PLACE, ARTIFACT) and (at := hear.added("be", (owner,), True)):  # 집에 빈 상자가 많아
        mass, over = thing.one == thing.more and not thing.more.endswith("s"), any(ending.startswith("았") for ending in endings if verb in stems(words[-1], ending))
        return Told(owned(memory, f"there {('was' if over else 'is') if mass else 'were' if over else 'are'} {('too much' if mass else 'too many') if '너무' in words else 'a lot of'} {thing.more} {at[3:]}", words, "", tale))
    if owner is not None and owner.case not in ("은", "이"):
        return None
    if thing.words and memory.cat[thing.words[0]] == PLACE or thing.one in ("elevator", "bridge", "escalator"):
        if owner is not None or verb == "많다":
            return None
        return Told(f"there is {'no ' + thing.one if verb != '있다' else an(thing.one)}")
    who = "you" if owner is None or owner.thing.one in hear.SELVES else owner.thing.the
    mine = hear.whose(words)
    who = mine if mine and mine.startswith("my ") and owner is not None else who
    over = any(ending.startswith("았") for ending in endings if verb in stems(words[-1], ending))
    several = who == "you" or owner is not None and (owner.thing.several or owner.thing.folk)
    have = "had" if over else "have" if several else "has"
    mass = thing.one == thing.more or thing.one == "work"
    thing = replace(thing, more="work") if thing.one == "work" else thing
    what_ = f"no {thing.one if thing.one in YOUR_THINGS else thing.more}" if verb == "없다" else f"{('too much' if mass else 'too many') if '너무' in words else 'a lot of'} {thing.more}" if verb == "많다" else f"not enough {thing.more}" if verb != "있다" else thing.one if mass else thing.more if thing.several else an(thing.one)
    how = " ".join(p.how for p in given if p.how)
    text = f"{who} {have} {what_}" + (f" {how}" if how else "")
    return Told(owned(memory, text, words, "", tale), YOU if who == "you" else owner.thing)


def is_place(memory: Memory, thing: Thing) -> bool:
    return bool(thing.words) and memory.cat[thing.words[0]] == PLACE or thing.one.split(" ")[-1] in hear.PLACES or thing.one.split(" ")[-1] in PLACED


def where(memory: Memory, words: tuple[str, ...], endings: tuple[str, ...], tale: bool, about: Thing | None, was: bool | None, others: bool) -> Told | None:
    """A clause with a thing or a place of which another clause tells: "모든 시계가 틀린 마을에 도착했어"."""
    for i in range(len(words) - 2):
        for j in range(len(words) - 2, i + 1, -1):  # the noun is words[j], and what is told of it words[i:j]
            if not any(hear.verb_known(memory, verb) for form in OF for verb in stems(words[j - 1], form)) or hear.cased(memory, words[j: j + 1]) is None:
                continue
            noun = hear.cased(memory, words[j: j + 1]).thing
            if noun is None or noun.folk or noun.one in hear.CALLED.values() or hear.table()["of"].get(" ".join(words[i:j])) or words[j - 1] in ("같은", "똑같은", "다른"):  # 모든 나무가 같은 방향으로
                continue
            if j - i == 1 or (of_it := hear.clause(memory, words[i:j], OF)) is None or of_it.lost or of_it.act.startswith("exist"):
                continue
            if of_it.who is None and not of_it.nobody and hear.before(memory, words[j - 1]) is not None and (of_it.act.startswith("be ") or len(of_it.parts) == 1 and hear.lies_apart(memory, words[j - 2], words[j - 1])):
                continue  # 사막 밑에서 오래된 도서관을: the library is old, not old under the desert
            if of_it.who is not None and not others and not ((of_it.who.folk or of_it.who.every) and is_place(memory, noun)) or of_it.who is None and not of_it.nobody and hear.cased(memory, words[i: i + 1]) is None and hear.cased(memory, words[i: i + 2]) is None:
                continue
            if of_it.verb == "파다" and not any(p.case == "을" for p in of_it.parts) and of_it.act.startswith("dig"):  # 길에서 파는 붕어빵
                of_it = replace(of_it, verb="팔다", act="sell" + of_it.act[3:])
            last = {verb for ending in endings for verb in stems(words[-1], ending)}
            if i == 0 and {"있다", "없다", "생기다"} & last and re.search(r"(?:에|에는|에서)$", words[0] if len(words[0]) > 1 else "") or len(words) > 3 and i == 0 and {"있다", "없다"} & last and words[1].endswith(("에", "에는")):
                continue  # 산 위에 아무도 웃지 않는 마을이 있어: the village is on the mountain
            its_own = of_it.who is not None and not any(p.case == "을" for p in of_it.parts) and of_it.verb in hear.taking()  # 할머니가 산 모자: that she bought
            placed = is_place(memory, noun)
            its_own = its_own and (not placed or of_it.verb in BOUGHT)
            if of_it.who is not None and of_it.act.split(" ")[0] == "cry" and of_it.who.one.split(" ")[-1] in SINGS:
                of_it = replace(of_it, act=SINGS[of_it.who.one.split(" ")[-1]] + of_it.act[3:])
            main = (*words[:i], *words[j:])
            if (got := piece(memory, main, endings, tale, about, was)) is None:
                continue
            if its_own:
                tells = f"that {always(memory, of_it)}"
            elif of_it.who is not None:
                if not placed:
                    continue
                tells = f"where {always(memory, of_it)}"
            elif of_it.nobody:
                tells = f"{'where' if noun.one.split(' ')[-1] in PLACED else 'that'} {always(memory, of_it)}"
            elif of_it.verb == "팔다" and not any(p.case == "을" for p in of_it.parts):
                tells = f"that {'are' if noun.several else 'is'} sold{of_it.act.removeprefix('sell')}"
            elif of_it.verb.split(" ")[-1] in BOUGHT | {"먹다", "마시다", "읽다", "듣다", "보다", "받다", "입다", "신다", "배우다"} and not any(p.case == "을" for p in of_it.parts):  # 친구에게 빌린 책
                over = any(of_it.verb.split(" ")[-1] in stems(words[j - 1], form) for form in ("은", "던", "았던"))
                tells = f"that {'somebody' if tale else 'you'} {did(of_it.act) if over else of_it.act}"
            else:
                tells = f"that {always(memory, replace(of_it, who=Thing(noun.one, noun.one + 's' if noun.several else noun.one)))[len(noun.one) + 1 + noun.several:]}"
            tells = re.sub("^(where|that) ", r"\1 only ", tells) if any(re.fullmatch(r"\S{2,}만", w) for w in words[i:j]) else tells  # 고양이들만 사는 섬
            for name in dict.fromkeys((noun.one.removeprefix("the "), noun.more)):
                if (at := re.search(rf"\b(?:(?:the|a|an|your) )?{re.escape(name)}\b", got.text)) is not None:
                    one = name if noun.several or noun.one == noun.more and name not in PLACED and countable(memory, noun.words[0] if noun.words else 0) != "one" else an(name)
                    return Told(f"{got.text[: at.start()]}{one} {tells}{got.text[at.end():]}", got.who)
    return None


PLACED = frozenset("town village city forest castle house school island room cave library garden street world country restaurant shop store hotel office park museum lake river mountain hill valley desert beach".split())


def pointing(text: str) -> bool:
    """Does somebody ask whether something is so and not say what: 이 생각이 맞는지, 그게 사실인지?"""
    return re.fullmatch(r"(?:(?:정말|진짜|과연) )*(?:(?:이|그|저|내) (?:생각|말|주장|가설|이야기|얘기|것)|이게|그게|이것|그것|이거|그거)[이가은는]? (?:(?:정말|진짜|과연) )*(?:맞|사실|정말|진짜|참|옳|그런)\S*", text.strip(" ?!.,")) is not None


def always(memory: Memory, said: Clause) -> str:
    """The clause as what goes for good: all the clocks are wrong, nobody laughs, birds never sing, cows give more milk."""
    if said.nobody:
        return f"nobody can {said.act}" if said.mood == "cannot" else f"nobody {did(said.act) if said.before else does(said.act)}"
    who, act = said.who, compared(said)
    if said.before and not said.mood and who is not None and act != "be" and act not in hear.FELT:  # 동생이 몰래 네 물건을 만졌는지: once, and not for good
        one = f"your {who.one}" if who.one in YOUR_PEOPLE else who.one if who.folk else who.the if who.one != who.more and who.words and memory.cat[who.words[0]] == PERSON else who.more
        return f"{'all the ' + who.more if who.every else one} {did(act)}"
    subject = f"all the {who.more}" if who is not None and who.every else "people" if who is None or who.one in hear.SELVES else who.more
    herd = who is not None and who.words and memory.cat[who.words[0]] == ANIMAL  # goldfish recognize
    several = who is None or who.one in hear.SELVES or who.folk and who.one not in ("somebody", "something", "nobody") or herd or who.more.startswith("people") or who.one != who.more or who.one.endswith("s") and who.one != "news"
    if act == "be":  # 출구가 정말 있는지
        return f"{subject} {'do not exist' if several else 'does not exist'}" if said.mood == "never" else f"{subject} {'exist' if several else 'exists'}"
    if act.startswith("be "):
        return f"{subject} {'are' if several else 'is'}{' not' if said.mood == 'never' else ''} {act[3:]}"
    if said.mood == "never" and act.endswith(" well"):  # 병에 잘 걸리지 않는다
        return f"{subject} rarely {act[:-5] if several else does(act[:-5])}"
    now = act if several else does(act)
    return f"{subject} " + {"can": f"can {act}", "cannot": f"cannot {act}", "never": f"never {now}", "must": f"{'have' if several else 'has'} to {act}", "want": f"{'want' if several else 'wants'} to {act}"}.get(said.mood, now)


def compared(said: Clause) -> str:
    """The act with a 더 or 덜 that stands alone before it: 더 정직하다 is to be more honest, 더 오래 가다 to last longer."""
    much = next((p.said for p in said.parts if p.said in ("더", "덜", "훨씬 더") and not p.how), None)
    if much is None:
        return said.act
    if said.verb == "맛있다":
        return "taste worse" if much == "덜" else "taste better"
    if m := re.fullmatch(r"be (\w+)((?: (?:in|on|at|under|by) .+)?)", said.act):
        return f"be {hear.more(m[1], 'less' if much == '덜' else '')}{m[2]}"
    head, _, last = said.act.rpartition(" ")
    if head == "be" or last in ("long", "fast", "well", "early", "late", "often", "hard", "far", "deep", "high", "loud", "quickly", "slowly"):
        return f"{head} {hear.more(last, 'less' if much == '덜' else '')}"
    return f"{said.act} {'less' if much == '덜' else 'more'}"


CLAIMS = ("는지", "은지", "을지", "ㄴ지", "는지도", "다고", "ㄴ다고", "는다고", "라고", "다는", "ㄴ다는", "는다는", "는", "은", "다", "ㄴ다", "는다", "아", "아요", "ㅂ니다", "네", "을까", "을까요", "나요", "나", "니", "냐", "는가", "은가", "은가요", "ㅂ니까", "지", "지요", "죠",
          "았는지", "았을까", "았을까요", "았을지", "았다고", "았다는", "았나", "았나요", "았던")
SURELY = frozenset("정말 정말로 진짜 진짜로 과연 혹시 실제로 사실 과학적으로".split())
IS_SO = re.compile(r"(?<=[는은던한운된른인]) (?:게|것이|것은|건|거|말이|주장이) (?:맞|사실|참|정말|진짜)\S*(?: \S+)?$")  # 우산이 비를 막는 게 사실인지
GOOD_FOR = re.compile(r"(\S+(?: \S+){0,3}?[이가은는]) (\S+(?: \S+)?)에(?:게|는|도)? ((?:효과가 있|효과 있|효과가 좋|좋|도움이 되|도움이 될|도움이 됩|도움 되|나쁘|나쁜|나쁠|나빠|해롭|해로|안 좋)\S*)")
KNOWS = re.compile(r"(\S+[이가은는]) (.+[이가] .+(?:는|ㄴ|은|한)) (?:것을|걸|줄을?|때를?) (아는|알아차리는|느끼는|알|느낄|알아보는|알아챌|알아채는)(?:지| 수 있는지|다고|다는)?\S*")  # 개가 주인이 오는 것을 아는지
MAKES = re.compile(r"((?:\S+ )?\S+[이가은는]) ((?:\S+ )?\S+[을를]) (.+(?:게|도록)) (?:하|만드|만들|해|만든)\S*")  # 노란 교실이 아이들을 깨어 있게 하는지
REAL = re.compile(r"(\S+(?: \S+)*?[이가은는]) (?:진짜로? |정말로? )?(진짜|가짜|사실|참|정말)(?:인지|일까요?|인가요?|이다|다|일지)(?: (?:가짜|진짜|거짓|아닌)(?:인지|일까요?)?)?(?: 아닌지)?")
IS_A = re.compile(r"((?:\S+ )*?\S+)[이가은는] ((?:\S+ )?\S+?)(?:이라는|라는|이라고|라고|인지|이다|다|일까요?|인가요?|이야|야|이에요|예요|입니까|입니다|[이가] 맞는지|[이가] 맞을까요?)")


def claim(memory: Memory, words: tuple[str, ...]) -> str | None:
    """What somebody thinks is so and wants to test: "음악을 들으면 소가 우유를 더 많이 주는지" is "cows give more milk when they hear music"."""
    words = tuple("누군가가" if w == "누군가" else re.sub(r"[?!]", "", w) for w in words)
    words = tuple(IS_SO.sub("", " ".join(w for w in words if w not in SURELY) or " ".join(words)).split(" "))
    words = tuple({"게": "것이", "건": "것은", "걸": "것을"}.get(w, w) for w in words)
    said_ = " ".join(words)
    if (m := GOOD_FOR.fullmatch(said_)) and (by := hear.cased(memory, tuple(m[1].split(" ")))) and by.thing and by.case in ("이", "은") and (whom := hear.named(memory, m[2])):  # 꿀이 감기에 좋은지
        return f"{by.thing.more} {'are' if by.thing.one != by.thing.more else 'is'} {'bad' if m[3].startswith(('나쁘', '나쁜', '나빠', '해롭', '해로', '안 ')) else 'good'} for {whom.more}"
    if (m := KNOWS.fullmatch(said_)) and (who := hear.cased(memory, (m[1],))) and (that := hear.clause(memory, tuple(m[2].split(" ")), ("는", "은"))) is not None and not that.lost and that.who is not None:
        its = Thing(f"their {that.who.one}", f"their {that.who.one}") if lively(memory, that.who) and not that.who.folk else that.who
        return f"{who.thing.more} know when {always(memory, replace(that, who=its))}"
    if (m := MAKES.fullmatch(said_)) and (by := hear.cased(memory, tuple(m[1].split(" ")))) and by.thing:
        whom = hear.cased(memory, tuple(m[2].split(" ")))
        that = hear.clause(memory, tuple(m[3].split(" ")), ("게", "도록"))
        if whom is not None and whom.thing is not None and that is not None and not that.lost and that.who is None:
            act = compared(that)
            return f"{by.thing.more} make{'' if by.thing.one != by.thing.more else 's'} {whom.thing.more} {act.removeprefix('be ')}"
    for k in range(1, len(words)):
        when = hear.clause(memory, words[:k], IF) if words[k - 1].endswith(("면", "면은")) else None
        if words[k - 1] in ("때", "때는", "때에", "때면", "때마다") and k > 1:
            when = hear.clause(memory, words[: k - 1], ("을",))
        if when is None or when.lost or when.nobody:
            continue
        then = hear.clause(memory, words[k:], CLAIMS)
        if then is None or then.lost:
            continue
        thing = next((p.thing for p in when.parts if p.case == "을" and p.thing is not None), None)
        if then.who is None and when.who is not None:
            then, when = replace(then, who=when.who), replace(when, who=None)
        elif then.who is None and thing is not None and then.act.split(" ")[0] in OF_THINGS:  # 빵을 나무 상자에 넣어 두면 더 오래 간다
            it = "it" if thing.one == thing.more else "them"
            verb, _, rest = " ".join(when.act.replace(thing.more, "", 1).split()).partition(" ")
            return f"{always(memory, replace(then, who=thing))} when people {verb} {it} {rest}".strip()
        if when.who is not None and when.act == "talk to people" and then.who is not None:
            when = replace(when, act="talk to them")
        cause = always(memory, when) if when.who is not None else "they " + always(memory, replace(when, who=Thing("people", "people", folk=True))).split(" ", 1)[1]
        if when.who is None and then.who is not None and not alive(memory, then.who):
            cause = "people " + cause[5:]
        return f"{always(memory, then)} when {cause}"
    if (m := IS_A.fullmatch(said_)) and (who := hear.named(memory, m[1])) and (what := hear.named(memory, m[2])) and not hear.verb_known(memory, m[2] + "다"):  # 이웃이 첩보원인지
        one = f"your {who.one}" if who.one in YOUR_PEOPLE else who.the if who.lone else None
        return f"{one} is {an(what.one)}" if one else f"{who.more} are {what.more}"
    if (m := REAL.fullmatch(said_)) and (by := hear.cased(memory, tuple(m[1].split(" ")))) is not None and by.thing is not None and by.case in ("이", "은"):  # 날짜가 진짜인지 가짜인지
        return f"{by.thing.more} {'are' if by.thing.one != by.thing.more or by.thing.several or re.match(r'[a-z]+(?<!s)s ', by.thing.more) else 'is'} {'fake' if m[2] == '가짜' else 'true' if m[2] in ('사실', '참') else 'real'}"
    said = hear.clause(memory, words, CLAIMS)
    if said is not None and not said.lost:
        return always(memory, said)
    return got.text if (got := has(memory, words, CLAIMS, True, None)) is not None and got.who != YOU else None


OF_THINGS = frozenset("last keep stay taste smell spoil rot dry melt freeze burn break grow bloom be become get shine float sink".split())  # what things do when somebody has done something with them


def alive(memory: Memory, who: Thing) -> bool:
    return lively(memory, who) or bool(who.words) and speak.living(memory, memory.texts[who.words[0]])
