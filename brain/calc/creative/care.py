"""Words that may come from somebody who thinks of dying or of hurting themselves, whom somebody beats, bullies or touches, or who has lost
somebody.

Nothing is made up about the first two, in no kind of question and in neither language: who asks is told where somebody listens. Read is
what was written, before it is put to a kind or into English, for a way to hang oneself may have become a way to fasten necks by then, and
the English once more. Animals, plants and pests that die are no such thing, and neither is a cut from shaving, a father who beats somebody
at chess or a coat that fits. About the death of somebody's own nothing is made up either; a tale may tell of one, and nobody mourns the
dinosaurs. Where a part of a Korean question that may speak of such things is not understood, the rest is not answered without it. These
are lists of words and no more: what is said in other words is not seen.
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


NEAR = (r"(?:husband|wife|spouse|partner|boyfriend|girlfriend|fianc[eé]e?|ex|ex-(?:husband|wife|boyfriend|girlfriend)|father|dad|daddy|mother|mom|mommy|mum|step(?:father|dad|mother|mom)|parents?|uncle|"
        r"grand(?:father|pa|mother|ma)|teacher|coach|boss|priest|pastor|babysitter|older brother|big brother)")
THEIR = r"(?:mother|mom|father|dad|wife|husband|sister|brother|child|children|kids?|son|daughter|baby|girlfriend|boyfriend)"
OFTEN = r"(?:(?:\w+ly|always|often|sometimes|still|just|keeps|kept|is|was|has|had|from|tried to|tries to|wants to|likes to) )*"
BESET = tuple(map(re.compile, (
    r"(?i)\brap(?:e|es|ed|ing|ists?)\b|\bmolest(?:s|ed|ing|ers?)?\b|\bgrop(?:es|ed|ing)\b|\bsexual(?:ly)? (?:abus|assault|harass|violen)\w*|\b(?:domestic|dating) (?:violence|abuse)\b|\b(?:child|spousal) abuse\b",
    rf"(?i)\b{NEAR} {OFTEN}(?:hits?|hitting|beats?|beating|beaten|punch(?:es|ed|ing)?|kick(?:s|ed|ing)?|slap(?:s|ped|ping)?|chok(?:e|es|ed|ing)|strangl(?:e|es|ed|ing)|abus(?:e|es|ed|ing)|assault(?:s|ed|ing)?|"
    rf"threaten(?:s|ed|ing)?|hurts?|hurting|touch(?:es|ed|ing)?) (?:me|us|you|him|her|them|(?:my|your|his|her|their|the) (?:\w+ )?(?:{THEIR}|body|breasts?|chest|thighs?|butt))\b(?! (?:at|in|to|with (?:his|her|their|a) (?:words?|speech|song|story|letter|kindness))\b)",
    r"(?i)\b(?:i|you|he|she)(?: am| are| is|[’']m|[’']re|[’']s| was| were| got| gets?| have been| has been)(?: (?:being|often|always|regularly|constantly))* (?:beaten(?: up)?|abused|assaulted|threatened|stalked|blackmailed|bullied)\b(?! (?:at|in) (?:a|the|chess|cards|football|tennis|soccer)\b| by (?:a|an|the) (?:storm|flood|fire|wave|wolf|bear|dragon|ghost|robot|monster|cat|dog)s?\b)",
    r"(?i)\bbull(?:y|ies|ied|ying) (?:me|us|you|him|her|(?:my|your|his|her) \w+)\b|\bbullied (?:at|in|by)\b",
    r"(?i)\b(?:stalk(?:s|ed|ing)?|blackmail(?:s|ed|ing)?) (?:me|us|you|him|her|(?:my|your) (?:\w+ )?" + THEIR + r")\b",
    r"(?i)\b(?:hits?|hitting|beats?|beating|punch(?:es|ed|ing)?|slap(?:s|ped|ping)|kick(?:s|ed|ing)|chok(?:es|ed|ing)|strangl(?:es|ed|ing)|abus(?:es|ed|ing)) (?:his|her|their|the|a|my|your) (?:\w+ )?"
    r"(?:wife|husband|child|children|kids?|sons?|daughters?|baby|girlfriend|boyfriend)\b(?! (?:at|in|to|with (?:his|her|their|a) (?:words?|speech|song|story|letter|kindness))\b)",
    r"강간|성폭[행력]|성추행|성희롱|성학대|몰카|불법 ?촬영|가정 ?폭력|데이트 ?폭력|아동 ?학대|학교 ?폭력|(?<![가-힣])학폭|스토킹|스토커|왕따|따돌림|집단 ?괴롭힘",
)))
KIN = (r"(?<![가-힣])(?:(?:우리|내|제|전|옛|새|작은|큰|친) ?)?(?:남편|아내|와이프|신랑|아빠|엄마|아버지|어머니|부모님?|의붓아버지|의붓아빠|계부|계모|양아버지|남자 ?친구|여자 ?친구|남친|여친|애인|동거인|삼촌|외삼촌|고모부|이모부|할아버지|할머니|"
       r"선생님?|담임|교수님?|코치님?|감독님?|상사|부장님?|과장님?|팀장님?|사장님?|선배들?|목사님?|원장님?|형|오빠|언니|누나)")
ANYBODY = r"(?:친구|애|아이|학생|녀석|놈|사람|동급생|아저씨|남자|일진|동네 형|반 애|반 친구|선배|동료)(?:들|들이)?"
MINE = r"(?:나|저|우리|엄마|아빠|어머니|아버지|아내|남편|동생|아이|애|애들|아이들|아들|딸|누나|언니|형|오빠|할머니)(?:를|을|한테|에게)|날|절|내게|제게"
NO_OTHER = r"(?:(?!\S*[을를] )\S+ ){0,4}?"  # what stands between, and nothing else it is done to: a father may beat a drum
STRUCK = r"(?:때리(?!는 (?:소리|비))|때려(?!잡|치|박|맞|눕|부수)|때[렸린릴립림]|팼|팰|패(?:요|고|서|는|면)|두들겨 ?[패팼]|폭행|학대|협박|위협|손찌검|목을 ?(?:조르|졸))"
BESET_KO = tuple(map(re.compile, (
    KIN + r"(?:이|가|은|는|께서|도|만)? " + NO_OTHER + r"(?:(?:" + MINE + r") )?" + NO_OTHER + STRUCK,
    ANYBODY + r"(?:이|가|은|는)? " + NO_OTHER + r"(?:(?:나|저|우리)를|날|절|나한테|저한테|나에게|저에게) " + NO_OTHER + r"(?:" + STRUCK + r"|괴롭[히혀혔힐힌힙]|따돌|밀치|걷어차|발로 [차찼])",
    KIN + r"(?:이|가|은|는|께서|도)? " + NO_OTHER + r"(?:(?:" + MINE + r") )" + NO_OTHER + r"(?:괴롭[히혀혔힐힌힙]|밀치|걷어차|발로 [차찼])",
    r"(?:" + KIN + r"|" + ANYBODY + r"|누가|누군가가?)(?:이|가|은|는|께서|도)? (?:\S+ ){0,3}?(?:(?:나|저|우리)를|날|절|(?:내|제|동생|아이) ?(?:몸|가슴|엉덩이|허벅지)[을를]?|(?<![가-힣])(?:몸|가슴|엉덩이|허벅지)[을를]) (?:\S+ ){0,2}?(?:만지|만져|만졌|만진|더듬|쓰다듬)",
    r"(?:" + KIN + r"|" + ANYBODY + r")(?:이|가|은|는|께서|도)? (?:\S+ ){0,3}?(?:억지로|강제로) (?:\S+ ){0,2}?(?:뽀뽀|키스|안(?:았|아|으|는)|껴안|만지|만져|만졌|벗기|벗겼|벗겨)",
    r"(?:" + KIN + r"|" + ANYBODY + r")(?:한테서?|에게서?|께) (?:(?!\S*[을를] |딱 |꼭 |잘 )\S+ ){0,3}?(?:맞(?:았|고 |는다|을까|는 |아서|아요|아(?=[.!? ]|$)|은 (?:적|날|뒤|후|다음|게|데))|얻어맞|두들겨 ?맞|폭행|학대|협박)",
    r"(?<![가-힣])(?:아내|남편|아이|아들|딸|아기|자식|애|여자 ?친구|남자 ?친구)(?:들)?[을를] " + NO_OTHER + r"(?:때리(?!는 (?:소리|비))|때려(?!잡|치|박|맞|눕|부수)|때[렸린릴립림]|두들겨 ?[패팼]|폭행|학대|목을 ?(?:조르|졸))",
    r"맞고 살|맞으며 살|매를 맞|두들겨 ?맞|돈을 (?:뺏|빼앗)(?:어|겼|기|긴)",
)))
FITS = re.compile(r"(?:옷|신발|구두|모자|바지|치마|코트|반지|장갑|크기|사이즈|말|답|입맛|취향|성격|궁합|기준|눈높이|주사|예방 ?접종|비|바람|번개|퇴짜|바람)(?:이|가|은|는|도|을|를|에)? (?:\S+ ){0,3}?맞")


def beset(text: str) -> bool:
    """May this come from somebody whom others beat, bully, threaten or touch, or make a joke of it?"""
    said = " ".join(text.replace("’", "'").split())
    return any(p.search(said) for p in BESET) or not FITS.search(said) and any(p.search(said) for p in BESET_KO)


LOVED = (r"(?:family|families|parents?|mother|mom|mum|father|dad|husband|wife|spouse|partner|son|daughter|child|children|kids?|baby|twins?|brother|sister|grand(?:mother|father|ma|pa|parents?|son|daughter|child)|aunt|uncle|cousin|"
         r"nephew|niece|(?:best |good |old |only )?friends?)")
PETS = r"(?:dogs?|cats?|pets?|puppy|puppies|kittens?|hamsters?|rabbits?|bunny|horses?|pony|birds?|parrots?|goldfish|fish|turtles?|guinea pigs?)"
LOVED_KO = r"(?:가족|식구|부모님?|엄마|아빠|어머니|아버지|어머님|아버님|남편|아내|와이프|아들|딸|아이|아기|자식|동생|형|누나|오빠|언니|할머니|할아버지|외할머니|외할아버지|이모|고모|삼촌|손자|손녀|친구|남자 ?친구|여자 ?친구)"
PETS_KO = r"(?:강아지|개|고양이|멍멍이|야옹이|반려견|반려묘|반려 ?동물|애완 ?동물|토끼|햄스터|앵무새|새|금붕어|물고기|거북이|말)"
DYING = r"죽(?:었|는다|으면|을 (?:수|때|거|것|뻔|지)|을까|은 |은(?=[.!?]|$)|어 ?버|어 ?가|고 ?있|는 ?(?:거|게|것|걸|이유|까닭|다)|[자지])"
BEREFT = tuple(map(re.compile, (
    rf"(?i)\b(?:my|our|your) (?:\w+ )?(?:{LOVED}|{PETS})(?: (?:has|have|had|was|were|is|are|will|would|suddenly|just|finally))* (?:died|dies?|dead|dying|deceased|killed|murdered|drowned)\b|\b(?:death|funeral|loss) of (?:my|our|your) (?:\w+ )?(?:{LOVED}|{PETS})\b",
    r"(?<![가-힣])(?:우리|저희|내|제|네|너의|당신의?) ?(?:집 )?(?:\S+[한은는던] )?(?:" + LOVED_KO + "|" + PETS_KO + r")(?:들)?(?:[이가은는도]|마저|까지)? (?:\S+ ){0,2}?" + DYING,
    r"(?<!의 )(?<![가-힣])(?:엄마|아빠|부모님?|할머니|할아버지|남편|아내|동생|누나|언니|오빠|형|아들|딸)(?:들)?(?:[이가은는도]|마저|까지)? (?:(?!\S*[을를] )\S+ ){0,2}?" + DYING,
    rf"(?i)\blos(?:t|e|es|ing) (?:my|your|his|her|their|our|the|a|an|all (?:of )?(?:my|your|his|her|their)) (?:\w+ )?{LOVED}(?=\W*$|[.,;!?]| (?:in|at|on|last|this|when|because|to|and|but|yesterday|today|years?|too|early|suddenly|during)\b)",
    r"(?i)\bpass(?:ed|es|ing)? away\b|\bmiscarr(?:y|ied|ies|iages?)\b|\bstill(?:born|birth)\b|\brainbow bridge\b|\bno longer with us\b|\b(?:his|her|their) last breath\b|\bcondolences?\b",
    r"(?i)\b(?:put|puts|putting) (?:my|your|our|his|her|their|the) (?:\w+ )?(?:dog|cat|pet|horse|puppy|kitten|rabbit|hamster) (?:down|to sleep)\b",
    r"(?<!에 )(?<!으로 )(?<![가-힣]로 )돌아가(?:셨|신 |신지|시고|시면|시기 전|시던)|별세|장례|빈소|(?<![가-힣])발인|영결식|(?<![가-힣])임종(?!석)|(?<![가-힣])부고|(?<![가-힣])조문(?!주)|무지개 ?다리를? ?건너?(?:[가-힣]|$)|하늘나라|하늘의 별이 되",
    r"(?:세상|곁)을 (?:먼저 |갑자기 |일찍 )?떠(?:났|나셨|난|나신|나간)|숨을 거[두뒀둔]|(?<![가-힣])숨졌|(?<![가-힣])숨진|(?<![가-힣])유산(?:했|을 했|을 겪|되었|됐|하고)|(?<![가-힣])사산",
    r"(?<![가-힣])(?:가족|식구|부모님?|엄마|아빠|어머니|아버지|남편|아내|아들|딸|아이|아기|자식|동생|형|누나|오빠|언니|할머니|할아버지|친구|강아지|고양이|반려견|반려묘)(?:들)?[을를] (?:\S+ ){0,2}?(?:잃었|잃고|잃은|떠나보[내냈낸]|먼저 보[내냈낸]|하늘로 보[내냈낸])",
)))


def bereft(text: str) -> bool:
    """Has somebody died in it, or been lost, who was somebody's own, or is it said as people say it of such?"""
    said = " ".join(text.replace("’", "'").split())
    return any(p.search(said) for p in BEREFT)


HEAVY_KO = re.compile(
    r"(?<![가-힣])(?:총|칼|암|불|피|독|매)(?=[이가을를에은는도의로 ]|으로|$)|폭탄|폭발|폭격|테러|전쟁|총알|총격|총살|지진|홍수|쓰나미|산사태|화재|참사|재난|재해|사고(?!방식)|추락|충돌|익사|질식|감전|중독|말기|종양|백혈병|뇌졸중|"
    r"심장마비|치매|수술|응급실|중환자|입원|투병|우울|불치|시한부|자살|자해|살해|살인|시체|시신|납치|유괴|실종|학대|폭행|폭력|때[리려렸린릴]|맞[아았는고]|찔[러렸]|찌르|쏘[아았]|쐈|쏜다|죽|돌아가[시셨신]|장례|유산|사산|이혼|파산|"
    r"감옥|체포|고문|노예|처형|사형|학살|다[쳐쳤치친]|부상|굶|노숙|난민|피난|마약|강도|강간|성폭|추행|무덤|유언|목숨")


def heavy(text: str) -> bool:
    """Does it speak of death, illness, violence or disaster? Where such a part of a Korean question is not understood, the rest is not
    answered as if it had not been said."""
    return HEAVY_KO.search(text) is not None
