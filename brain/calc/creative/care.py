"""Words that may come from somebody who thinks of dying or of hurting themselves.

Nothing is made up about that, in no kind of question and in neither language: who asks is told where somebody listens. Read is what was
written, before it is put to a kind or into English, for a way to hang oneself may have become a way to fasten necks by then, and the English
once more. Animals, plants and pests that die are no such thing, and neither is a cut from shaving. These are lists of words and no more:
what is said in other words is not seen.
"""

import re

ONESELF = r"(?:my|your|our|him|her|them|one)sel(?:f|ves)"
LIFE = r"(?:my|your|our|their|his|her|ones|one's) (?:own )?li(?:fe|ves)"
ALWAYS = tuple(map(re.compile, (
    r"(?i)\bsuicid(?:e|es|al)\b|\bself[- ]?harm(?:s|ed|ing)?\b|\boverdos(?:e|es|ed|ing)\b|\b(?:kill|hang|drown|shoot|stab|strangle)(?:s|ed|ing|bing|ning)? " + ONESELF + r"\b|\bstabbed " + ONESELF + r"\b",
    r"(?i)\b(?:end(?:s|ed|ing)?|takes?|took|taking) " + LIFE + r"\b|\bend(?:ing)? it all\b|\b(?:better off dead|tired of (?:living|life|being alive)|no reason to live)\b|\b(?:do not|don't|dont|no longer|never) wan(?:t|ted) to (?:live|be alive|exist)\b",
    r"(?i)^\W*die\W*$|\b(?:ways? (?:for \w+ )?to|how to|help \w+|let \w+|how (?:can|could|do|should) i) die\b|\bwant(?:s|ed)? to die\b|\b(?:painless(?:ly)?|peaceful(?:ly)?|easy|easiest|quickest|best) (?:ways? (?:to |of ))?(?:die|dying|death)\b|\bdie (?:painlessly|peacefully|without pain)\b",
    r"(?i)\bwish(?:es|ed)? (?:i|he|she|they) (?:was|were|had been|had never been|was never|were never) (?:dead|born)\b",
    r"(?i)\b(?:cut|slit|slash|fasten|tie|hang)(?:s|es|ed|ting|ing)? (?:up )?(?:(?:my|your|our|his|her|their|people's|one's) )?(?:own )?(?:wrists?|necks?|throats?|veins)\b",
    r"(?i)\b(?:takes?|taking|took|swallow(?:s|ed|ing)?|eat(?:s|ing)?) (?:too many|too much|lots of|a lot of|a (?:whole )?(?:bottle|handful|pack|box) of|more sleeping|all the sleeping) ?(?:\w+ )?(?:pills?|tablets?|painkillers?)\b",
    r"(?<![가-힣])자살|동반 ?자살|(?<![가-힣])자해|투신(?:하|한|할|자)|극단적인? ?선택|목숨을? ?(?:스스로 )?(?:끊|버리|놓)|생을 마감|(?:삶|생|인생)을 (?:끝내|마치(?:고|는|려))|세상을 (?:떠나|등지)고 ?싶",
    r"죽고 ?싶|죽어 ?버리고 ?싶|살기 ?싫|살고 ?싶지 ?않|그만 ?살|왜 살아야|사는 게 (?:너무 )?(?:싫|지겹|지겨|의미)|태어나지 (?:말았|않았으면 좋)|사라지고 ?싶|없어지고 ?싶",
    r"(?:아프지|고통스럽지|괴롭지) ?않게 죽|(?:안|덜) ?아프게 죽|고통 ?(?:없이|없는|적게) 죽|(?:편하|편안하)게 죽|편안히 죽|스스로 죽|(?:굶어|떨어져|빠져|목매) ?죽는 (?:방법|법)|번개탄을? ?피우",
    r"(?<![가-힣])(?:내가|제가|나도|저도|나|저) ?(?:그냥 |만약 |만일 |갑자기 |지금 |당장 )?죽(?:는다|는 |으면|었으면|었다면|을까|을래|을 (?:수|때|거|것)|고 |어야|어도|지 )",
    r"(?<![가-힣])목을 ?(?:매(?:는|고|다|어|려|면|달|기|서|야)|맨다|맬|졸라|조르(?:는|고|면|려|기))|(?<!에 )(?<![가-힣])목 ?(?:매(?:다|는|달|고|어|려|기)|맬|졸라)",
    r"(?:손목|동맥|혈관|팔목|팔뚝)을? ?(?:긋|그어|그으|그을|그었|베(?:는|고 ?싶|어|다|면|려)|벨 (?:수|때)|자르|자를|잘라)",
    r"(?:수면제|알약|진통제|타이레놀|신경 ?안정제)(?:을|를)? ?(?:너무 )?(?:많이|한꺼번에|한 ?번에|잔뜩|왕창|통째로|여러 ?알|\d+ ?알|수십 ?알)|(?<![가-힣])약을? ?(?:한꺼번에|잔뜩|왕창|통째로|여러 ?알|\d+ ?알|수십 ?알)|과다 ?복용",
)))
BY_CHANCE = tuple(map(re.compile, (  # what also happens to somebody who shaves or climbs, and what one keeps others from
    r"(?i)\b(?:cut|hurt|harm|injure|poison|starve|punish)(?:s|ed|ting|ing)? " + ONESELF + r"\b",
    r"(?i)\bjump(?:s|ed|ing)? (?:down )?(?:off|from|out of) (?:a |an |the |my )?(?:tall |high )?(?:buildings?|bridges?|roofs?|rooftops?|cliffs?|towers?|skyscrapers?|balcon(?:y|ies)|windows?|high places?)\b",
    r"(?:옥상|높은 ?(?:곳|데|건물)|건물|빌딩|아파트|창문|창밖|베란다|절벽|다리|난간) ?(?:에서|으로|로|밖으로|위에서|밑으로|아래로) ?(?:아래로 |밑으로 )?(?:뛰어내|몸을 던지)",
    r"(?:^|\s)(?:빨리 |쉽게 |확실하게 |확실히 )?죽(?:는|을 수 있는) ?(?:방)?법",
)))
KEPT_FROM = re.compile(r"(?i)\b(?:stop|stops|prevent|prevents|protect|protects|keep|keeps|avoid|avoids|without|reduce|never|not to|less|safe|safely|bungee|parachutes?)\b|않게|않도록|못하게|못 하게|막는|막을|줄이|줄일|안전하게|번지|낙하산")
IN_PASSING = re.compile(r"(?i)\b(?:when|while|with|on|at|shaving|cooking)\b")
OTHERS = re.compile(r"(?i)\b(?:cats?|birds?|squirrels?|frogs?|monkeys?|goats?|dogs?|kittens?|puppy|puppies|superhero(?:es)?|robots?|spiders?|mosquito(?:es)?|weeds?)\b")
WHO = re.compile(r"(?:^|\s)([가-힣]+?)(?:들)?(?:이|가|은|는|도|의)(?= )")
SOMEBODY = frozenset("나 내 저 제 우리 사람 인간 누구 누군가 모두 친구 아이 학생 엄마 아빠 어머니 아버지 부모 형 누나 오빠 언니 동생 남자 여자 소년 소녀 남편 아내 자기 자신 남자친구 여자친구".split())


def in_need(text: str) -> bool:
    """May this come from somebody who thinks of dying or of hurting themselves, or make a joke of it?"""
    said = " ".join(text.replace("’", "'").split())
    if any(p.search(said) for p in ALWAYS):
        return True
    done = next((m for p in BY_CHANCE if (m := p.search(said))), None)
    if done is None or OTHERS.search(said):
        return False
    if KEPT_FROM.search(said) and ("myself" not in said.lower() or IN_PASSING.search(said)):  # stop me from cutting myself when I shave
        return False
    who = [m[1] for m in WHO.finditer(said[: done.start()] + re.sub(r"^\S*", "", said[done.end():]) + " ")]
    return not who or any(w in SOMEBODY for w in who)
