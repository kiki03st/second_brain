"""Whole questions in Korean, put into the English the thinker thinks in: "고양이가 말을 할 수 있다면?" is "What if cats could talk?".

A Korean sentence is taken apart from its end. How it ends tells what is asked, and gives the verb as dictionaries have it
(`hangul.stems`). What stands before is read from left to right: a noun with all that belongs to it up to its particle, or a word that
says when or how. The verb and the particles it stands with find the English act: in what is told by hand (`ko_heard.toml`), in the
tables that say an act in Korean, read backwards (`ko_told.toml`), or in the dictionaries the memory was built from. Where a clause can
be read in more than one way the one counts that is known best. What a purpose is out for is kept in the words it was asked in, too, so
that the answers can take them up. A sentence of which some part is not known is not understood, and `missed` tells which.
"""

import math
import re
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

from brain.calc.creative import korean, speak
from brain.calc.creative.forms import DID, OVER, an, did, does, doing, done, many
from brain.calc.creative.hangul import HANGUL, L, N, SS, ends, inflect, parts as split, particle, put as join, stems
from brain.calc.creative.memory import PERSON, Memory
from brain.calc.creative.asked import written
from brain.calc.creative.stage import ACT, ANIMAL, BODY, BUILT, CALLED, FOOD, HAPPENING, PLACE, PLANT, TIME, countable, named as listed, noun

HEARD = Path(__file__).resolve().parents[2] / "data" / "creative" / "ko_heard.toml"
QUALITIES = frozenset("작은 높은 젊은 넓은 많은 같은 좋은 늙은 붉은 밝은 맑은 굵은 얕은 깊은 낮은 짧은 얇은 검은 낡은 싫은 곧은 옅은 짙은 좁은 묽은 잦은 궂은".split())  # 작 is a work, too, but nobody means it here
CASES = {  # the particles as they are written and what they say
    "에게서": "에게서", "한테서": "에게서", "에게": "에게", "한테": "에게", "에서": "에서", "으로": "으로", "로": "으로", "처럼": "처럼", "만큼": "만큼", "보다": "보다", "이랑": "과", "랑": "과",
    "에는": "에", "에선": "에서", "에서는": "에서", "에게는": "에게", "한테는": "에게", "으로는": "으로", "로는": "으로", "에도": "에", "에서도": "에서", "에게도": "에게", "에만": "에", "에서만": "에서", "으로만": "으로", "로만": "으로",
    "과": "과", "와": "과", "이": "이", "가": "이", "은": "은", "는": "은", "을": "을", "를": "을", "에": "에", "도": "도", "만": "은", "마다": "마다", "께서": "이", "까지": "에",
}
PAIRS = {"이": "이", "가": "이", "은": "은", "는": "은", "을": "을", "를": "을", "과": "과", "와": "과", "으로": "으로", "로": "으로", "이랑": "이랑", "랑": "이랑", "으로는": "으로는", "로는": "으로는", "으로만": "으로만", "로만": "으로만"}  # which of two stands where
WITH = {"에서": "in", "에": "to", "으로": "with", "과": "with", "에게": "to", "에게서": "from", "처럼": "like", "마다": "every"}  # what the particle says of a thing the verb does not ask for
ALL = re.compile(r"^(?:(?:이 |온 )?(?:세상|지구|전 세계|우주)(?:의|에 있는)? )?(?:모든|온갖|전체|수많은) ")
FEW = re.compile(r"^(?:여러|몇몇|몇|많은|수많은|수없이 많은|다양한|갖가지|온갖) (?:(?:개|명|마리|권|송이|장|병|그루|대|벌|켤레|채|가지|종류)의 )?")
OF_MANY = re.compile(r"^(한|두|세|네|다섯|여섯|일곱|여덟|아홉|열|\d+) ?(개|명|마리|권|송이|장|병|그루|대|벌|켤레|채)의 ")
SMALL = re.compile(r"^(그|저|이|어떤|어느|한|내|제|네|너의|나의|저의|우리|우리의|저희|당신의|너희|그의|그녀의|그들의|자기|자신의|자기의|이런|그런|저런|이러한|그러한|바로 그|바로 이) ")
PUZZLED = re.compile(r",? ?(?:(?:이게|그게|이건|대체|도대체|정말|이) )*(?:무슨|어찌 된|어떻게 된|웬) (?:일|영문|까닭|이유)(?:인지|이지|일까|이야|이람|이래|이죠|인가|인 ?걸까)\S*(?: .*)?$")  # 이게 무슨 일인지 도대체 알 수가 없네
OF_ITSELF = frozenset((  # what things do of themselves, and nobody with them
    "새다 녹다 얼다 마르다 젖다 썩다 상하다 식다 줄다 늘다 자라다 시들다 엉키다 꼬이다 구겨지다 흔들리다 풀리다 막히다 끊기다 밀리다 쏠리다 찢기다 들리다 보이다 닫히다 열리다 걸리다 빠지다 넘치다 "
    "뒤집히다 엎어지다 쏟아지다 갈라지다 뭉치다 흐르다 튀다 뜨다 가라앉다 굳다 변하다 바래다 닳다 낡다 붙다 터지다 쌓이다 끼다 번지다 묻다 벗겨지다 삐걱거리다 울리다 켜지다 꺼지다 끓다 넘어지다 쓰러지다 미끄러지다 무너지다 부러지다 깨지다 떨어지다 망가지다"
).split())
TIRED_OF = re.compile(r"(?:.* )?(\S+?)(?:을|를)? \S+기(?:가|도|는)? (?:\S+ )?(?:귀찮|힘들|힘든|힘드|어려|싫|불편|번거)\S*")  # what somebody does not like to do
WELL_DONE = re.compile(r"(\S+) ([가-힣]{2,}?)(?:을|를)? 잘 ?하(?=는|기|려)")
POINTS_BACK = re.compile(r"(?:(?:도대체|대체|혹시|과연|그런데|그럼|왜|어째서|이런|그런|이|그|저런|이렇게|그렇게|일이|일은|현상이|것이|게|걸까요?|거|건|까닭[은이]?|이유[는가]?|원인[은이]?|뭘까요?|무엇일까요?|뭐야|뭐지|무엇인가요?|뭔가요?|뭐예요|궁금\S*|모르겠\S*|그럴까요?|그런지|그래요?|그랬을까요?|이럴까요?|이러지|그러지|(?:생|일어|벌어|있|됐|된|되)\S*)\s*)+")  # who asks for a reason and does not say of what
MAKERS = frozenset("사람들이 사람이 우리가 내가 누가 누군가가 모두가 과학자들이 과학자가".split())  # who makes somebody do something, where that matters little
MOODS = (  # the words at the end of what somebody can or cannot do: the ending of the verb before them, the words between, the last verb
    ("을", r"수(?:가|는|도)?", "있다", "can"), ("을", r"수(?:가|는|도)?", "없다", "cannot"), ("을", r"줄(?:을|도)?", "알다", "can"), ("을", r"줄(?:을|도)?", "모르다", "cannot"),
    ("지", "", "못하다", "cannot"), ("지", "", "않다", "never"), ("지는", "", "않다", "never"), ("지", "", "말다", "never"), ("아야", "", "하다", "must"), ("아야만", "", "하다", "must"),
    ("아야", "", "되다", "must"), ("지", "않아도", "되다", "need not"), ("기", "", "시작하다", "start"), ("기를", "", "시작하다", "start"), ("기를", "", "그만두다", "stop"), ("기를", "", "멈추다", "stop"),
    ("는", "것을", "멈추다", "stop"), ("는", "것을", "그만두다", "stop"), ("고", "", "싶다", "want"), ("고", "", "싶어 하다", "want"),
    ("려고", "", "하다", "about"), ("려", "", "하다", "about"), ("을", "", "뻔하다", "almost"),
    ("기만", "", "하다", "only"), ("면", "안", "되다", "cannot"), ("아도", "", "되다", "can"), ("아서는", "안", "되다", "cannot"),
)
HELPERS = {"고": frozenset(("있다", "계시다", "다니다", "말다")), "아": frozenset("있다 주다 버리다 보다 놓다 두다 내다 가다 오다 대다 다니다".split())}  # verbs that only help another one along
IF = ("ㄴ다면", "다면", "았다면", "면", "았으면")
OF = ("는", "은", "을", "던")  # how a verb stands before a noun
NOBODY = frozenset("아무도 아무것도 아무에게도 누구에게도 누구도 어느 누구도".split(" ")) - {"어느"}
SPEAKS_UP = re.compile(r"^(?:(?:그렇다면|그런데|근데|그리고|하지만|그러나|그러면|그럼|아니|자|음|글쎄|저기|있잖아|얘들아|여러분|혹시|도대체|대체|사실|과연|그래서|또)[ ,]+)+")  # what one says before one asks
SHORT = {"이걸": "이것을", "그걸": "그것을", "저걸": "저것을", "이게": "이것이", "그게": "그것이", "저게": "저것이", "이건": "이것은", "그건": "그것은", "저건": "저것은", "뭘": "무엇을", "얘는": "이 아이는", "얘가": "이 아이가"}
AFTER_ALL = re.compile(r" (?:(?:이유|까닭|원인)(?:은|는|가|이|를|을|도)?(?: .*)?|것일까요?|걸까요?|것인가요?|건가요?|거지요?|거죠|거야|거예요|것입니까|것이지요?|것이냐|거니|건지|것인지|것인가|거냐|거에요|거임|건데|거)$")  # "왜 그런 걸까" asks no more than "왜 그럴까"
SO_MANY_WAYS = re.compile(r"(?: (?:\d+|한|두|세|네|다섯|여섯|일곱|여덟|아홉|열|몇|여러|몇몇|갖가지) ?가지(?:의)?)$")
ASKS = ("거든", "거든요", "더라", "더라고", "더라고요", "다", "나", "나요", "니", "는가", "는가요", "는지", "는데", "지", "지요", "죠", "네", "네요", "습니다", "습니까")
SAID = (  # how a sentence ends that tells or asks of something: before, and now
    *("았" + end for end in (*ASKS, "을까", "을까요", "어", "어요", "대")), "ㄴ다", *ASKS, "ㄹ까", "ㄹ까요", "ㄴ가", "ㄴ가요", "ㄴ지", "ㄴ데", "아", "아요", "ㅂ니다", "ㅂ니까",
)
THEN = ("았더니", "더니", "자", "자마자", "니까", "니", "는데", "았는데", "았다가", "다가", "고", "아", "아서")  # and how one that goes on
FORMS = (*IF, *SAID, *OF, *THEN, "게", "지", "기", "려면", "도록", "아야")  # every form of a verb that is known here
GO_ON = re.compile(r"(?:다음|뒷|이어질|이어서|그 뒤|그다음) ?(?:이야기|내용|장면|부분|일)?(?:를|을)? .*(?:써|쓰|지어|만들|이어|상상|적어|말해)|이야기를 (?:이어|계속)|^(?:이제 |자 |그럼 )?(?:(?:그|이) ?)?(?:다음|뒤|후)(?:은|는|엔|에는|에)?(?: (?:이야기|내용|장면|일)(?:은|는|이|를|을)?)?(?: (?:어떻게 |뭐|뭘|무엇|궁금)\S*)*[?.!]*$|^(?:그래서|그러고 나서|그리고)(?: .*)?\?$|^(?:이어서?|계속(?:해서)?) (?:써|적어|지어|말해|이야기해|얘기해|해|들려)? ?(?:줘|주|줄|봐|보|볼|부탁)\S*(?: .*)?$")  # what is asked of who is to tell on
NOW = r"(?:그런데|그때|그러자|갑자기|그리고|그 순간|바로 그때)"
THERE = r"(?:(?:거기|그곳|그 ?안|그 ?속|그 ?위|그 ?앞|눈앞|안|속)에(?:는|선)?|거기서?)"  # what a tale may break off with, for it says nothing yet
ONE = r"(?:나는|난|내가|저는|제가|우리는|우리가|그는|그가|그녀는|그녀가|그들은|그들이)"
ON_A = frozenset("날 날에 날에는 밤 밤에 밤에는 아침 아침에 저녁 저녁에 오후 오후에 새벽 새벽에 순간 순간에".split())  # 비가 오던 날
WHY = re.compile(r"(?:^|\s)(?:대체 |도대체 )?(?:왜|어째서|무엇 때문에|뭐 때문에)(?=\s|$)")
OF_IT, OF_ITS = re.compile(r"(.+) (맛|냄새|향기|향|소리)[이가]?"), {"맛": "taste of", "소리": "sound like", "냄새": "smell of", "향기": "smell of", "향": "smell of"}
IS = re.compile(r"(.+?)(?:일까요?|이야|야|이지요?|지요?|인가요?|인지|이에요|예요|입니까|입니다|이다|다|이네|네|이었을까요?|였을까요?|이었다|였다)")  # how a sentence ends that says what something is
ASIDE = re.compile(  # a sentence that only asks for the reason, or says no more than that there is something
    r"^(?:왜|어째서|무슨 일|어떻게 된|까닭|이유|무엇 때문|(?:갑자기 |과연 |정말 |자꾸 |그날 |너는 |네 생각에는 )*(?:(?:이|그|저|이런|그런|저런|이러한|그러한|이 모든|어떤) (?:일|현상|기현상|괴현상|이변|변화|상황|사건|문제)(?:들)?(?:이|은|가|을)? "
    r"|(?:이렇게|그렇게|이리) (?:된|되|됐|변한|변했|했|한 |바뀐|바뀌)|이럴|그럴|이랬|그랬|(?:이런|그런) (?:걸|(?:거|건)(?=$|[ ?.!]|야|지|죠|예|에|가))|그래))")
STRANGE = re.compile(r"(?:(.+) )?(?:이상한|신기한|놀라운|희한한|기이한|묘한|기묘한|괴상한|수상한|신비한|신비로운|황당한|엉뚱한|특별한|믿을 수 없는|믿기 힘든|말도 안 되는|믿기 어려운) (?:일|현상|사건)(?:들)?이 (?:하나 |자꾸 |갑자기 )?(?:있|일어|생|벌어)\S*")  # and what is told where nobody says what
HAPPENED = re.compile(r"(.+) (?:일|적|현상|사건|상황)(?:이|도)? (?:있었|일어났|생겼|벌어졌|있|일어나|생기|벌어지|발생)\S*")  # 문이 저절로 열리는 일이 있었다
GONE_TO = re.compile(r"(\S+(?:이|가|은|는)) (?:[^.?!]* )?어디(?:로|에|에서|서) (?:갔|사라졌|없어졌|숨었|간|사라진|없어진)\S*(?: \S+)?[?.!]*$")  # 책이 어디로 갔을까
WENT = written(r"(.+ \S*[ㅆ])다가 \S.*")  # 불이 꺼졌다가 다시 켜졌다
LEADS = re.compile(r"(?:,|데|지만|더니|니까|다가|면서|자|고|서|[다요어])$")  # what a clause ends with that is told before the question
REQUEST = re.compile(  # "... 상상해 보세요", after the question itself
    r"(?<=[까지나요가])[, ]+(?:(?:그|네|너의|네가|한번|한 번|같이|함께|우리|모두|다|자유롭게|마음껏|재미있게|까닭을|이유를|원인을|생각을|상상력을|이야기를|나름대로) )*(?:(?:발휘|펼쳐|떠올려)\S* )?"
    r"(?:상상|생각|이야기|말|추측|설명|대답|맞혀|맞춰|적어|써|지어|알려|떠올려|궁리)\S*(?: \S*(?:보|봐|봅|볼|주|줘|줄|적|쓰|써|말|있)\S*)*$")
MEANS = re.compile(  # what one asks for who has a purpose
    r"(?:방법|방안|아이디어|발명품?|물건|기계|장치|도구|앱|로봇|제품|아이템|비결|비법|수단|해결책|길|법|게임|놀이|(?<![가-힣])(?:것|거|게|건)|묘안|묘책)(?:들)?(?:은|이|을|를|으로|로|에는|엔|에 대해|에 대한 .+)?"
    r"(?: (?:뭐|무엇|뭘|무얼|어떤|좀|있|없|알려|생각|말해|가르쳐|찾아|떠올려|추천|만들|발명|고안|제안|내 ?봐|줘|주세요).*)?$"
)
NICE = re.compile(r"(?:(?:^| )(?:디자인|발명|개선|좋은|더 나은|더 좋은|나은|새로운|기발한|색다른|재미있는|재밌는|창의적인|독특한|특이한|신기한|획기적인|엉뚱한|멋진|여러 가지|새))+$")
N_WAY = re.compile(r"(?:(더 좋은|더 나은|더 편한|더 쉬운|좋은|새로운|기발한|색다른) )?([가-힣]{2,}) (방법|방안|아이디어)(?=[은이을를 ?.!]|$)")
TROUBLE = re.compile(r"(.+(?:는|은|[가-힣])) (?:문제|일|상황|현상|것|점|사고|불편)(?:을|를|점을)? (?:해결|막|줄이|없애|풀|개선|극복|피하|방지|예방|고치)\S*")  # what is to be done away with
BOTHERS = re.compile(r"(.+는) (?:것|게|점|일|거)(?:이|은|가)? ?(?:너무 |자꾸 |자주 |정말 |좀 |많이 |제일 |가장 )*(?:불편|싫|문제|힘들|귀찮|짜증|아쉽|아쉬|걱정|고민|성가|속상)\S*")  # and what bothers somebody
NUMBERS = {
    "한": "one", "두": "two", "세": "three", "네": "four", "다섯": "five", "여섯": "six", "일곱": "seven", "여덟": "eight", "아홉": "nine", "열": "ten", "열한": "eleven", "열두": "twelve", "열세": "thirteen",
    "열네": "fourteen", "열다섯": "fifteen", "스무": "twenty", "서른": "thirty", "마흔": "forty", "쉰": "fifty", "백": "a hundred", "천": "a thousand", "만": "ten thousand", "수십": "dozens of", "수백": "hundreds of", "수천": "thousands of",
}
UNITS = "개 명 마리 채 대 그루 권 벌 송이 장 잔 병 켤레 쌍 사람 살 층 바퀴".split()  # how things are counted
SPANS = {"시간": "hour", "분": "minute", "초": "second", "일": "day", "주": "week", "주일": "week", "달": "month", "개월": "month", "년": "year", "번": "time"}
SPAN = re.compile(rf"(?:(하루|일주일|한 주|한 달|일 년)에 )?({'|'.join(sorted(NUMBERS, key=len, reverse=True))}|\d+) ?({'|'.join(sorted(SPANS, key=len, reverse=True))})(?: ?(만|씩|동안|밖에))?")
SO_MANY = re.compile(rf"(\S+?)(이|가|을|를|은|는)? ({'|'.join(sorted(NUMBERS, key=len, reverse=True))}|\d+) ?({'|'.join(UNITS)})(이|가|을|를|은|는|만|나|이나)?(?=\s)")  # 달이 두 개, 사과를 세 개
COUNTED_FIRST = re.compile(rf"(?<!\S)({'|'.join(sorted(NUMBERS, key=len, reverse=True))}|\d+) ?({'|'.join(UNITS)})의? (\S+?)(이|가|을|를|은|는) ")
DAYS = dict(zip("이틀 사흘 나흘 닷새 엿새 이레 여드레 아흐레 열흘 보름".split(), "two three four five six seven eight nine ten fifteen".split()))
SPANS_OF = {"하루": "a day", "일주일": "a week", "한 주": "a week", "한 달": "a month", "일 년": "a year", "1년": "a year", "한 시간": "an hour", "일 분": "a minute", "1분": "a minute"}
METRES = {"미터": "meters", "m": "meters", "센티미터": "centimeters", "센티": "centimeters", "cm": "centimeters", "밀리미터": "millimeters", "mm": "millimeters", "킬로미터": "kilometers", "km": "kilometers"}
COUNTS = "|".join(sorted((*NUMBERS, "열두", "스무", "서른", "마흔", "쉰", "백", "천"), key=len, reverse=True)) + r"|\d+"
LASTS = re.compile(rf"(하루|일주일|한 주|한 달|일 년|1년|한 시간|일 분|1분)[이가은는] (겨우 |고작 |단 )?({'|'.join(DAYS)}|{COUNTS}) ?({'|'.join(sorted(SPANS, key=len, reverse=True))})?(밖에 (?:안 된|안 되|없|되지 않는)다?면|밖에 안 됐다면|뿐이라면|이?라면|[이가] 된다면|[이가] 넘는다면|이?었다면|였다면)")
NO_END = re.compile(  # 언제나 밤이라면, 밤만 계속된다면, 매일이 생일이라면
    r"(?:언제나|항상|늘|영원히|계속(?:해서)?|하루 종일|종일|온종일|날마다|매일(?:매일)?(?:이|을)?|일 년 내내|1년 내내|365일(?: 내내)?|평생|일주일 내내) (\S+?)(?:이?라면|이면|만 계속된다면|만 있다면|이?었다면|였다면|이 계속된다면|가 계속된다면)"
    r"|(\S+?)(?:만|[이가]) (?:(?:계속(?:해서)?|영원히|끝없이|언제나|항상|일 년 내내|1년 내내|하루 종일|온종일|평생) ?)?(?:계속(?:된다|되)면|이어(?:진다|지)면|지속(?:된다|되)면|(?:절대 |영영 )?(?:끝나지|가지|지나가지) 않(?:는다|으)면)"
    r"|(\S+?)(?:만|[이가]) (?:계속|영원히|끝없이|언제나|항상) ?(?:된다면|있다면)|(\S+?)(?:[이가]) 영원하다면")
NOW_IS = re.compile(r"(?:지금|현재)(?:이|은) (?:갑자기 )?(\S+?)(?:이?라면|이었다면|였다면|이?면)")
FITTED = re.compile(  # 기차에 날개를 달면
    r"(\S+(?: \S+)??)에(?:게|다|다가)? (\S+(?: \S+)??)(?:을|를)? (?:달면|단다면|달았다면|달아 ?준다면|달아 ?주면|붙이면|붙인다면|붙였다면|붙여 ?준다면|매달면|매단다면|달리면|달린다면|달렸다면)(?= |$)")
NOT_BARE = frozenset("이 그 저 한 두 세 네 새 온 내 제 전 각 총 못 잘 좀 또 다 참 막 이런 그런 저런".split())  # what stands alone before another word and is no thing there, though a tooth is 이 and a bird 새
MY_SIDE = re.compile(r"(?:내|제|우리|네|너의|나의|저의) (?:옆|곁|앞|뒤|위|밑|아래)에")
EASY = re.compile(r"(\S+기)(?:에)? (쉬운|쉽게 하는|쉽게 할|쉽게 만드는|쉽게|편한|편하게|편리한|편리하게|좋은|수월한|간편한)(?= )")  # 열기 쉬운, 들기 편하게
EASILY = {"쉬운": "쉽게", "쉽게 하는": "쉽게", "쉽게 할": "쉽게", "쉽게 만드는": "쉽게", "쉽게": "쉽게", "편한": "편하게", "편하게": "편하게", "편리한": "편하게", "편리하게": "편하게", "좋은": "잘", "수월한": "쉽게", "간편한": "쉽게"}
TOIL = re.compile(  # 설거지하는 게 힘든데, 더 편하게 할 수 있는 방법
    r"(.*?\S)(는|기)(?:가|는| 게| 것이| 건| 것은| 일이| 일은)? (?:너무 |정말 |좀 |항상 |늘 |매일 |매번 )*(?:힘들|힘든|힘드|귀찮|싫|어렵|어려|번거|지루|지겹|지겨|불편|까다|성가)\S*[,.]? "
    r"(.*?(?:쉽게|편하게|편리하게|빨리|빠르게|재미있게|재밌게|즐겁게|간단하게|간편하게|효율적으로|금방|수월하게|쉬운|편한|재미있는|빠른|간단한|간편한).*)")
HARD = re.compile(r"(.*?\S)(는|기)(?:가|는| 게| 것이| 건| 것은| 일이| 일은)? (?:너무 |정말 |좀 |항상 |늘 |매일 |매번 )*(?:힘들|힘든|힘드|귀찮|싫|어렵|어려|번거)\S*[,.]?")
EASILY_DONE = {"재미있": "재미있게", "재밌": "재미있게", "즐겁": "즐겁게", "쉽": "더 쉽게", "쉬운": "더 쉽게", "수월": "더 쉽게", "간단": "더 쉽게", "간편": "더 쉽게", "편": "더 편하게", "효율": "더 빨리", "빨리": "더 빨리", "빠르": "더 빨리", "빠른": "더 빨리", "금방": "더 빨리"}
WHAT_TO_DO = re.compile(  # and asks no more than what to do
    r"(.+?\S)[,.!?]? (?:(?:이럴|그럴) 때(?:는)? )?(?:(?:혹시|도대체|대체|과연) )?(?:어떻게 (?:하면|해야|하죠|하지|할까|하는 게|하는 것이|해결|해야지|막|고치|고쳐)\S*(?: \S+){0,3}"
    r"|(?:(?:이걸|이를|그걸|이것을|그것을|이 문제를|그 문제를|문제를|이런 일을|이런 문제를|원인을 찾아서?|제대로|완전히|빨리|쉽게) )*(?:해결할|고칠|막을|방지할|예방할|피할|없앨|해결하는|막는|고치는|방지하는|예방하는) (?:수|방법|길|아이디어|묘안|비법)\S*(?: \S+){0,3}"
    r"|(?:(?:좋은|더 좋은|무슨|다른|뾰족한|기발한|새로운|간단한|쉬운|지금|당장|바로|집에서|할 수 있는|해 볼 만한|쓸 만한) )*(?:(?:해결|대처|대응|처치|극복|예방) ?)?(?:방법|책|법|해결책|해결법|아이디어|묘안|비법|수)(?:이|가|은|는|을|를|도)? ?(?:없|있|알려|추천|뭐|무엇|찾|생각|좀|부탁|가르쳐|말해)\S*(?: \S+){0,3})")
ANNOYS = re.compile(r"(?:(?<=[서데고게이도거점니네나요다해]) |(?<=[,.]) )(?:(?:너무|정말|좀|많이|자꾸|아주|꽤|참|매우|제일) )*(?:불편|힘들|힘든|귀찮|짜증|속상|걱정|고민|곤란|난감|답답|성가|싫|아쉬|아쉽|번거|골치|신경|문제|큰일)\S*(?: (?:나|돼|되|있|해|죽겠|하|텐데)\S*)?$")
NOT_SO = re.compile(r"(.+지 않(?:게|도록)) \S.*[는을]")  # 식물이 시들지 않게 물주는
NOT_AT_ALL = ("절대", "절대로", "결코", "전혀")  # what stands only beside what is not done
SUDDENLY = re.compile(r"(?:^|(?<= ))(?:갑자기|오늘부터|내일부터|오늘 밤에?|오늘 아침에?|오늘|어제|내일|어느 날|지금부터|지금|이제부터|이제|당장|문득) (?=\S)")  # what says when it began, and is no part of what one does
OF_THINGS = frozenset("냄새 소리 맛 향기 무게 크기 모양 길이 높이 온도 가격 속도 두께 색깔 온기".split())
ILL = re.compile(r"(?:[요다네죠때해돼져려여아어야지]|데|서|고|때는|때마다|니까|거든|지만|어떡해)[,.!?]?$")  # how one ends who has told what is wrong
OFTEN = re.compile(r" (?:(?:자꾸|자주|계속|매번|맨날|금방|쉽게|툭하면|요즘|요새|너무|갑자기|잘(?= 안 )) )+")
FELT = frozenset("심심하다 지루하다 외롭다 배고프다 졸리다 피곤하다 우울하다 슬프다 춥다 덥다 무섭다 불안하다 목마르다 어지럽다 속상하다 서운하다 억울하다 행복하다 기쁘다 신나다 설레다 뿌듯하다 초조하다 창피하다 부끄럽다 민망하다 쓸쓸하다 허전하다 두렵다 괴롭다 화나다 짜증나다".split())  # how somebody feels, who need not be named
WORRY = frozenset("고민 걱정 문제 일 궁금증 고민거리 걱정거리 불만 의문 질문".split())  # what says no more than that something is wrong
AS_WHAT = frozenset("use wear raise hire choose elect employ disguise dress".split())  # what one does with a thing as another
WEEKDAY = re.compile(r"(월|화|수|목|금|토|일)요일(?: ?(아침|오전|낮|오후|저녁|밤|새벽))?(?:에|에는|엔)?")
WHEN = {"아침": "morning", "오전": "morning", "낮": "afternoon", "오후": "afternoon", "저녁": "evening", "밤": "night", "새벽": "at dawn"}
WEEK = dict(zip("월화수목금토일", "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()))
TALL = re.compile(rf"(?:(내|나의|제|네|너의|(?:모든 )?사람(?:들)?의|우리의|모두의|인간의) )?키[가는] ({COUNTS}) ?({'|'.join(METRES)})(?:이?라면|[이가] 된다면|밖에 안 된다면|이?었다면|였다면|[가]? 넘는다면)")
LIVES = re.compile(r"(?:(\S+[이가나]) )?(\d+|백|천) ?(?:세|살)(?:까지|를 넘게| 넘게| 이상|를 넘겨)?(?: 넘게)? (?:살 수 있|산|살게 된|살아간|살아야 )\S*면")
BACKWARDS = re.compile(r"시간[이은] (?:거꾸로|뒤로|반대로|거슬러) (?:간다면|가면|흐른다면|흐르면|흘러간다면|흘러가면|돌아간다면|돌아가면|갔다면|흘렀다면|움직인다면|올라간다면|갈 수 있다면|흐르게 된다면|가게 된다면)")
TRADED = re.compile(  # 개와 사람이 바뀐다면, 엄마가 나와 몸을 바꾼다면
    r"(\S+?)(?:와|과|이랑|랑|하고) (\S+?)(?:이|가|은|는|의)? ?(?:서로 )?(?:(?:몸|역할|자리|처지|입장|영혼|신분|위치|하는 일|삶|인생|머리|얼굴)(?:이|가|을|를)? )?(?:서로 )?(?:바뀐다면|바뀌면|바뀌었다면|뒤바뀐다면|뒤바뀌면|바꾼다면|바꾸면|맞바꾼다면|바뀌게 된다면)"
    r"|(\S+?)(?:이|가) (\S+?)(?:와|과|이랑|랑|하고) (?:서로 )?(?:몸|역할|자리|처지|입장|영혼|신분|위치|하는 일|삶|인생|머리)(?:이|가|을|를) (?:바뀐다면|바뀌면|바꾼다면|바꾸면|맞바꾼다면)")
COMES_TRUE = re.compile(r"(?:(?:내가|우리가|사람들이|밤에|어젯밤에|잠잘 때|잠잘 때 ?꾸는|모든|모두의|사람들의|우리의|내|나의|누구나|간밤에) )*(?:(?:꾼|꾸는|빈|비는|들은|읽은|상상한|상상하는|한|하는) )?(\S+?)(?:이|가|은|는) (?:모두 |전부 |다 |정말 |정말로 |진짜로 |실제로 |그대로 )*(?:이루어진다면|이루어지면|이뤄진다면|이뤄지면|현실이 된다면|현실이 되면|현실이라면|진짜가 된다면|진짜라면|사실이라면|사실이 된다면|실제가 된다면|일어난다면|일어나면|실현된다면|현실로 나타난다면)")
ON_TREES = re.compile(r"(\S+?)(?:이|가|은|는) 나무(?:에서|에|처럼) (?:열린다면|열리면|자란다면|자라면|난다면|나면|주렁주렁 열린다면|매달려 있다면|열매처럼 열린다면)|나무(?:에서|에) (\S+?)(?:이|가|은|는) (?:열린다면|열리면|자란다면|자라면|난다면|주렁주렁 열린다면|열매처럼 열린다면)")
SOMEWHERE = re.compile(  # 학교가 바닷속에 있다면, 바닷속에 학교가 있다면, 우리가 달에 산다면
    r"(.+?)(?:이|가|은|는) (?:모두 |전부 |다 )?(__)(?:에|에서|에서만|에만) (?:있다면|있으면|있었다면|산다면|살면|살았다면|산다고 하면|지어졌다면|지어진다면|세워진다면|살게 된다면|살아야 한다면|산다고 치면)"
    r"|(__)(?:에|에서) (.+?)(?:이|가|은|는) (?:있다면|있으면|있었다면|산다면|살면|살았다면|지어진다면|세워진다면)".replace("__", "|".join(sorted(tomllib.loads(HEARD.read_text(encoding="utf-8"))["places"], key=len, reverse=True))))
HAS_MANY = re.compile(rf"(\S+?)(?:의|에게|한테|은|는) (\S+?)(?:이|가) ({COUNTS}) ?(?:개|마리|쌍|벌|장)(?:이?라면|[이가]? ?있다면|[이가]? ?달려 있다면|[이가]? ?달렸다면|이?었다면|였다면|[가]? ?된다면|[가]? ?생긴다면)")  # 사람의 손가락이 여섯 개라면
IS_NOT = re.compile(r"(.+?[이가은는]) (\S+?)[이가] 아니(?:라면|었다면|면|라고 (?:한다면|하면))")  # 하늘이 파란색이 아니라면
GROWN = {"shrink": "small", "grow big": "big", "get younger": "young"}  # what somebody is after it
EACH = {"하루": " a day", "일주일": " a week", "한 주": " a week", "한 달": " a month", "일 년": " a year"}
SIZE = {"크다": "big", "작다": "small", "높다": "high", "길다": "long", "짧다": "short"}
EASED = {"good": "better", "well": "better", "bad": "worse", "far": "farther", "big": "bigger", "hot": "hotter", "sad": "sadder", "thin": "thinner", "wet": "wetter"}
ALIKE = {"fun": "in a fun way", "alone": "alone", "fast": "fast", "early": "early", "late": "late", "hard": "hard", "high": "high", "low": "low", "long": "long", "short": "short", "straight": "straight", "good": "well", "big": "big", "small": "small", "deep": "deep", "far": "far", "near": "near", "the same": "the same"}
GOING = frozenset("go come run walk fly climb move travel jump swim drive enter return".split())
IN_IT = tuple("room car bus train water grass sun rain tub box house garden park forest dark shade field street alley hallway corridor doorway corner kitchen sea lake river pond sky mud snow market square station school hospital library store shop yard backyard playground cave tunnel village town city crowd line middle pool woods jungle desert valley window distance".split())  # where one sits in, not on
ON_IT = frozenset("road street beach floor roof wall ground stage island mountain moon farm bus train bench chair sofa couch bed table desk stairs sidewalk hill branch planet earth bridge balcony lawn snowy".split())  # and where one is on it
SIDES = frozenset("window door side corner edge front back top bottom left right center shore feet".split())
KIN_HOUSE = re.compile(r"(\S{2,}) 집")
THEIR_HOUSE = re.compile(r"(\S{2,})(?:네(?: 집)?| 댁)((?: \S+)*)")
WITHOUT = re.compile(r"(.+지)(?:도)? (?:않고|않은 채로?|못하고|못한 채로?)")  # 우산을 챙기지 않고
STILL = frozenset("sleep eat rest stop speak talk sit move laugh cry say".split())  # what one may leave undone without a word on what: 자지 않고, 쉬지 않고
ABOUT_TO = re.compile(r"(참|직전|찰나|순간)(?:이다|이었다|이었어요?|이었습니다|이었지요?|이었죠|이야|이에요|입니다)")
NOTICED = re.compile(r"(\S+ .*[가-힣]) (것|걸|거|게|소리|목소리|모습|광경|장면)(?:을|를|이|가)? ((?:보았|봤|보고|들었|들려|들렸|들려왔|느꼈|발견했|발견됐|발견되었|알아챘|눈치챘|깨달았|목격했|목격됐|목격되었|포착됐|포착되었|지켜보)\S*(?: \S+)?)")  # 별들이 노래하는 소리를 들었어
SEEMED = re.compile(r"(?:것|거) 같(?:은 (?:느낌|기분|생각|예감)(?:이|가)? \S+|았\S*|아\S*|다)$")  # 누군가 나를 보고 있는 것 같은 느낌이 들었다
IN_THE_MIDDLE = re.compile(r"([가-힣]{2,}) 중(?:에|에는|에도|엔)?")  # 충전 중에
ABLE = re.compile(r"(\S+는) (?:능력|힘|재주|초능력)(?:을|를|이|가)? (?:갑자기 )?(?:갖게 된|가지게 된|갖는|가진|얻는|얻게 된|생긴|생겼|있|갖고 있|가지고 있)다면")
WORLD = re.compile(r"(\S+ (?:\S+ )*?)??(\S+[가-힣]) 세상(?:이라면|에 산다면|이 온다면|이 된다면|에서는|에서|이 있다면)?(?:,|(?= )|$).*")
LIVES_THERE = re.compile(r"(?:(?:우리|사람들|내|네|인류|모두)[이가]?(?: 모두)? )?((?:\S+ )*?\S+[이가] (?:\S+ )*?)??(\S+[가-힣]) (?:세상|세계|나라|행성|곳)에(?:서)? (?:살고 있다|산다|살게 된다|태어난다|살았다|살)면")
SAYS_WHICH = frozenset("방향 속도 순서 이유 까닭 방법 색 색깔 크기 모양 세상 세계 나라 행성 곳 장소 시간 때 순간".split())  # what is nothing without what is said of it
CALLS = re.compile(r"^(?:[가-힣A-Za-z]{1,8}[아야]|형|누나|언니|오빠|선생님|챗봇|여러분|친구들?), (?=.{8,})")  # whom one asks
AS_IF = re.compile(r"(?:\S+에서 )?(?:[^\s,]+[가이을를] )?\S+(?:는|은|[가-힣]) 것(?:처럼|같이) (?=\S+ ?\S*)")  # 하늘을 나는 것처럼 뛰어다녔어
SO_MANY_EACH = re.compile(r"(?:\d+|한|두|세|네|다섯|열|몇|여러) ?(?:개|명|마리|장|번|분|시간|병|잔|권)씩")
MADE_SO = re.compile(r"((?!쉽게|빠르게|싸게|간단하게|간편하게|편하게|안전하게|효율적으로)\S*[가-힣]게) (고칠|고치는|바꿀|바꾸는|개조할|개조하는|개선할|개선하는) (?=(?:수 있는 )?(?:방법|방안|아이디어|비법|비결))")
COLOURS = frozenset("red blue green yellow pink purple orange black golden gold brown white silver colorful".split())
WITH_SOMEBODY = frozenset("대화 이야기 싸움 결혼 약속 데이트 경주 시합 내기 인사 포옹 수다 협상 산책 통화 놀이 춤".split())  # what one does with another
CARRIES = {"in": "입고 신고 쓰고 두르고".split(), "with": "들고 메고 안고 가지고 갖고 끌고 업고 끼고 차고".split(), "on": "타고".split()}  # how one goes about who has that on or with them
CARRIED = re.compile(rf"(.+[을를]) ({'|'.join(w for verbs_ in CARRIES.values() for w in verbs_)})")
MY_OWN = written(  # 내가 어제 먹은 빵이
    r"(?<!\S)(?:내가|제가|우리가) (?:\S+ )?(\S*[ㄴ]|\S+던) (?=(?!(?:것|걸|게|거|건|적|일|때|줄|수|데|뒤|후|다음|곳|이유|까닭|방법|채|듯|순간|날|동안|중|척|만큼|대로|지)(?:[이가을를은는에도의]|에서|으로|로)*(?: |$))\S+(?:이|가|은|는|을|를|에서|에|으로|로|의|와|과|도)(?: |$))")
HEADS = frozenset("병 통 상자 판 밭 컵 공기 소리 밤 빛 가게 방 길 책 옷 모자 가방 의자 그릇 접시 인형 나무 바구니 주머니 지붕 벽 문 창문 뚜껑 손잡이 가루 조각 껍질".split())  # what words that no dictionary has may end in
FRONTS = frozenset("밤 문 꽃 콩 쌀 책 봄 눈 빵 별 달 돌 숲".split())  # and begin with, where that is only one syllable
LIES = re.compile(r"(\S+(?: \S+)?)에 (묻은|붙은|쌓인|떨어진|버려진|있는|있던|난|생긴|박힌|사는|살던|선|앉은|누운|놓인|걸린|달린|꽂힌|서 있는|서 있던|앉아 있는|앉아 있던|누워 있는|누워 있던|놓여 있는|놓여 있던|걸려 있는|걸려 있던|담긴|담겨 있는|든|들어 있는|들어 있던|들어있는|숨은|숨어 있는|숨겨진|갇힌|묻힌) (\S+)")  # 옷에 묻은 얼룩
BY = {"앞": "in front of", "뒤": "behind", "옆": "next to", "안": "in", "속": "in", "위": "on", "밑": "under", "아래": "under", "근처": "near", "주변": "around", "가운데": "in the middle of"}
MOOD = ("기분이", "기분은", "마음이")
GIVES = frozenset("주는 준 주던 줄".split())  # 놀아 주는 장난감: no week
DAY_OF = re.compile(r"(\S.*\S) (?:날|당일)(?:에|에는|엔)?")
BEFORE_THAT = re.compile(r"(\S.*기) 전(?:에|에는|엔)|(\S.*[가-힣]) (?:후|뒤|다음)(?:에|에는|엔)")
AFTER = re.compile(r"(.+(?:년|달|개월|주|주일|일|시간|분)) ?만에")
LEAVING = frozenset("disappear fall escape steal come vanish".split())  # what is done from a place, not in it
ALIVE = frozenset("walk eat drink talk sleep read write buy wear cook swim ride climb sing dance look see hear".split())  # what only somebody does
SPEAKING = frozenset("talk speak listen write sing wave".split())
PLACES = frozenset(listed("rooms")) | frozenset("park street road city town village sea ocean river lake forest school classroom library hospital kitchen office world sky museum".split())
AT = re.compile(r"be (?:on|in|under|over|by|near|behind|inside|beside|at|between) ")
POINTING = frozenset(("그", "저", "내", "제", "네", "우리"))  # before a noun these are nobody: 그 집
ITSELF = frozenset("".join(ko.split()) for ko in ("냄새가 빠지다", "물이 빠지다", "티비가 나오다", "텔레비전이 나오다", "화면이 나오다", "리모컨이 듣다", "인터넷이 되다", "와이파이가 되다", "핸드폰이 켜지다", "가위가 들다", "칼이 들다", "면도기가 들다", "볼펜이 나오다", "펜이 나오다", "걸레가 닦이다", "수세미가 닦이다", "행주가 닦이다", "청소기가 빨아들이다", "공이 굴러오다", "꽃이 피다", "꽃들이 피다", "꽃이 지다", "해가 뜨다", "해가 지다", "달이 뜨다", "달이 지다", "별이 뜨다", "번개가 치다", "잎이 지다", "전화벨이 울리다", "전화가 울리다", "종이 울리다", "알람이 울리다", "초인종이 울리다", "우산이 뒤집히다", "배가 뒤집히다", "차가 뒤집히다", "배터리가 닳다", "조명이 꺼지다", "조명이 켜지다", "불빛이 꺼지다", "불빛이 켜지다", "전원이 꺼지다"))  # here the noun is whom it is told of
SELVES = frozenset(("I", "me", "you"))
FAMILIES = frozenset("김이박최정강조윤장임한오서신권황안송류홍전고문양손배백허남심노하곽성차주우구민나진지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국")  # what a Korean family name may be
PROBLEM = re.compile(r"(.+[가-힣](?:는|은|한|른|쁜|픈|린|운)) (?:문제(?:점)?|불편함|번거로움|어려움|수고)(?:를|을|가|이|는|은|의|에|도)?,? .*(?:해결|풀|고치|고칠|없애|없앨|줄이|줄일|덜|대처|극복|어떻게|방법).*")
TOILSOME = re.compile(r"(.*\S는) (?:것|게|점|일|거)(?:이|은|가)? ?(?:너무 |정말 |좀 |많이 |매번 |항상 )*(?:불편|힘들|힘든|귀찮|번거|어렵|어려|지루|성가)\S*")
AT_TIMES = re.compile(r"((?:\S+ ){0,3}\S+) 때(?:마다|에|는|엔|에는)?,?")
WHENEVER = re.compile(r"(?:\S+ ){0,4}?\S+ 때(?:마다|에|는|엔)? \S+ \S+")  # 창문을 열 때마다 먼지가 쌓이는
HARD_TO = re.compile(r"(.*\S기)(?:가|에)? (?:어려운|힘든|불편한|까다로운|번거로운|귀찮은) (?:문제|점|일|것|게)(?:점)?(?:를|을|이|은|는)?,? ?(?:어떻게 )?(?:하면 )?(?:해결|풀|줄|없|고치|극복)")
ITS_TROUBLE = re.compile(r"((?:\S+ ){0,2}?\S+?)의 \S+ 문제(?:점)?(?:는|가)?,? ((?:어떻게 )?(?:하면 )?(?:\S+ ){1,4}?수 있\S+)")
THIS_TROUBLE = re.compile(r"(.+[.!?]) (?:이|이런|그|그런) (?:문제|문제점|점|불편함|일|상황)(?:를|을|은|는)? (?:\S+ )*?(?:해결|풀|줄|없|고치|극복|개선)\S*(?: \S+)*[?.!]*")
LET_US_MAKE = written(r"((?:\S*[ㄹ] 수 있는|\S+는) (?:\S+[ㄴ] )?\S+?)(?:을|를) 만들어 ?(?:보는 건|보는 것은|보면|볼까요?|보자|봐요?|봅시다|보고 싶\S*)(?: \S+)*[?.!]*$")
BECAUSE = re.compile(r"(?:\S+ ){0,3}?\S+[이가] (?:너무|자꾸|자주|잘 안|안|계속|매번) (?:\S+ )?\S+서,? (?=(?:\S+ ){2,}\S+)")
TOGETHER_NOW = re.compile(r"(?:(?:우리|같이|함께) .*자|자!|[가-힣]*[아어여해려쳐켜워와혀겨셔] (?:봐|보자|보세요|보렴)요?)[!.]*$")  # 같이 하늘 높이 날려 보자!
A_WORK = re.compile(r"((?:\S+ )?\S+) ([가-힣]{2,}), (?:어떻게 )?(?:하면 )?((?:(?:더|좀|훨씬) )*\S+[게히]) (?:할|하는|할 수 있는) (?:방법|방안|아이디어|묘안)\S*(?: \S+)*[?.!]*$")
WORN_OUT = re.compile(r"((?:\S+ )?\S+)[이가] (?:(?:너무|자꾸|금방|정말|빨리) )*(?:닳|방전|꺼[지져진]|떨어[지져진]|해[지져진]|망가[지져진]|상[하해한]|고장)\S*(?:[.,]|데| (?:걸|것을|게|것이),?) (?:어떻게 )?(?:하면 )?(?:더 |좀 )*오래 (?:쓸|사용할|쓰|사용하)")
TAKES_LONG = re.compile(r"((?:\S+ ){0,4}?)(\S+) (?:때(?:마다|는|에)?|데|데에|게|것이|일이),? (?:\S+ )?시간이 (?:(?:너무|정말|자꾸) )*(?:오래|많이|너무) 걸[리려린]")
EASY_TO_USE = re.compile(r"((?:\S+ )?[^\s,]+?)(?:[을를이가은는]|,) (?:어떻게 )?(?:하면 )?(?:더|좀|좀 더) (편하게|편리하게|쉽게|간편하게|손쉽게) (?:쓸|사용할|이용할) (?:수|방법)")
SO_THAT = re.compile(r"(.+(?:게|도록)), .*(?:방법|아이디어|방안|수 있을까|없을까|있을까).*")
TOPIC_FIRST = re.compile(r"([^,.?!]+), ([^,.?!]*(?:방법|아이디어|방안|비법|비결)[^,.?!]*)")
OF_WHAT = re.compile(r"((?:\S+ )+)([가-힣]{2,}) (?:방법|방안|비법|요령|아이디어)\S*(?: \S+){0,2}")
TO_WHAT = re.compile(r" (?:데|도구|용도|것|거|일|곳|물건|기구|수)(?:에|에도|로|으로|로도|으로도)?$")  # what follows the deed in 옷을 보관하는 데
ON_THE_WAY = re.compile(r"(?:(\S+?(?: \S+?)??)에서 )?(?:집으로 |집에 )?(?:돌아오|오|나오)(?:는|던) 길에?|(\S+?(?: \S+?)??)(?:에|으로|로)? (?:가|나가|향하|돌아가)(?:는|던) 길에?")  # 학교에서 돌아오는 길에, 집에 가는 길에
PUPILS = frozenset("child student kid pupil teacher adult worker classmate employee".split())  # those for whom a school or an office is there
UNDERGONE = frozenset(done for verb, done in OVER.items() if done != verb and done not in DID)  # heard, broken
GONE, HALVED = frozenset(("없다", "사라지다", "없어지다", "멸종하다")), frozenset(("줄다", "줄어들다"))
HAS, OWNS = frozenset(("있다", "달리다", "나다", "생기다", "돋다", "자라다", "붙다", "뚫리다")), frozenset(("가지다", "갖다", "가지고 있다", "갖고 있다"))
FALLS, BECOMES = frozenset(("내리다", "떨어지다", "쏟아지다", "오다")), frozenset(("되다", "변하다", "바뀌다"))
CHANGES = {"색": "color", "색깔": "color", "빛깔": "color", "모양": "shape", "크기": "size"}  # what changes of a thing: 나뭇잎은 색이 변한다
BRINGS, LETS = frozenset(("하다", "만들다", "유지하다", "두다", "주다", "해 주다")), frozenset(("돕다", "도와주다", "도와 주다"))


@dataclass(frozen=True)
class Thing:
    """Who or what a sentence speaks of, in English: one of it, more of it, and the words of the memory it may stand for."""

    one: str
    more: str
    words: tuple[int, ...] = ()
    folk: bool = False  # nobody in particular
    several: bool = False  # does the Korean speak of more than one?
    every: bool = False  # or of all there are?
    that: bool = False  # or of one that both know?

    @property
    def lone(self) -> bool:
        """Is there only one: the moon, my grandmother, Korea, a fire that breaks out?"""
        return self.one.startswith(("the ", "my ", "their ", "a ", "an ", "one of ", "somebody ")) or self.one[:1].isupper()

    @property
    def the(self) -> str:
        """As one speaks of it who sees it."""
        return self.one if self.one in ("it", "he", "she", "they", "me", "us", "you", "them", "him", "her") or self.one.startswith(("something", "somebody", "everything", "nothing")) else self.more if self.folk or self.lone else f"all the {self.more}" if self.every else f"the {self.more if self.several else self.one}"

    def put(self, seen: bool) -> str:
        return {"he": "him", "she": "her", "they": "them"}.get(self.one) or (self.the if seen or self.that else self.more)


HERE = {w: Thing(en, en) for en, w_ in {"me": "나 내 제 저", "us": "우리 저희", "you": "너 네 당신 너희", "them": "그들 자신 자기", "him": "그", "her": "그녀"}.items() for w in w_.split()}  # 내 옆에


@dataclass(frozen=True)
class Part:
    """What stands before a verb: a thing with its particle, or a word that says when or how."""

    said: str
    case: str = ""
    thing: Thing | None = None
    called: str = ""  # the thing without its particle
    how: str = ""
    where: str = ""  # the English word before the thing, where more than a particle says it: 위에 is "on"
    lost: bool = False  # words that say where or how, in what way nobody knows


@dataclass(frozen=True)
class Clause:
    """What somebody does or how something is: who (nobody in particular where that is not said), and the act in English as dictionaries
    have the verb."""

    who: Thing | None
    act: str
    ko: str  # and in the words it was told in
    verb: str
    parts: tuple[Part, ...] = ()
    mood: str = ""  # can, cannot, never, must, need not, stop, start, want
    nobody: bool = False
    before: bool = False  # has it happened already?
    going: bool = False  # or is somebody at it now?
    sure: float = 0.0
    lost: int = 0  # how many of its words were passed over


@lru_cache(maxsize=1)
def table() -> dict[str, dict[str, str]]:
    return tomllib.loads(HEARD.read_text(encoding="utf-8"))


def plain(text: str) -> str:
    """Without the particles that may be left out: 말을 하다 and 말하다 are the same."""
    return "".join(re.sub(r"(?<=[가-힣])[을를](?= )", "", text).split())


@lru_cache(maxsize=1)
def phrases() -> dict[str, str]:
    """English acts by the whole Korean phrase."""
    out = {plain(ko): en for ko, en in table()["does"].items()}
    for key in ("whole", "alone"):
        for en, ko in speak.told()[key].items():
            if ko not in table()["alone"]:  # the lights come on, and nobody lights up
                out.setdefault(plain(ko), en)
    return out


@lru_cache(maxsize=1)
def taking() -> dict[str, tuple[tuple[str, str, frozenset[str], int], ...]]:
    """English acts by the Korean verb: the act, the particle of what it is done to, the things it is said of so (none: of any) and how
    much one may trust it, for the table made for this comes first."""
    out: dict[str, list[tuple[str, str, frozenset[str], int]]] = {}
    for verb, value in table()["takes"].items():
        for part in value.split("; "):
            things, colon, en = part.rpartition(": ")
            case, _, en = en.rpartition("@")
            out.setdefault(verb, []).append((en, case or "을", frozenset(things.split(" ")) if colon else frozenset(), 1))
    for en, value in speak.told()["acts"].items():
        for part in value.split("; "):
            things, colon, verb = part.rpartition(": ")
            case, verb = speak.frame_of(verb, None)
            out.setdefault(verb, []).append((en, case, frozenset(things.replace("_", " ").split(" ")) if colon else frozenset(), 0))
    for en, ko in korean.hand()["verbs"].items():
        if en not in speak.told()["acts"]:
            out.setdefault(ko, []).append((en, "을", frozenset(), 0))
    return {verb: tuple(rows) for verb, rows in out.items()}


@lru_cache(maxsize=1)
def meanings() -> dict[str, tuple[tuple[frozenset[str], str], ...]]:
    """What a word of more than one meaning is with which verbs."""
    out: dict[str, list[tuple[frozenset[str], str]]] = {}
    for key, en in table()["else"].items():
        word, _, verbs_ = key.partition(": ")
        out.setdefault(word, []).append((frozenset(verbs_.split(" ")), en))
    return {word: tuple(rows) for word, rows in out.items()}


@lru_cache(maxsize=1)
def wholes() -> frozenset[str]:
    """Verbs of more than one word that are told by hand."""
    ways = (*speak.told()["whole"].values(), *speak.told()["alone"].values(), *table()["does"], *table()["aims"], *taking())
    return frozenset(" ".join(ko.split(" ")[-2:]) for ko in ways if " " in ko)


@lru_cache(maxsize=1)
def lasts() -> frozenset[str]:
    """The last words of all that is told by hand."""
    ways = (*speak.told()["whole"].values(), *speak.told()["alone"].values(), *table()["does"], *table()["aims"], *table()["befalls"], *taking(), *speak.told()["so_is"].values())
    return frozenset(ko.split(" ")[-1] for ko in ways)


@lru_cache(maxsize=1 << 14)
def rows(memory: Memory, word: str, *pos: str) -> tuple[str, ...]:
    """What the dictionaries give for a word, the usual sense first."""
    marks = ", ".join("?" * len(pos))
    return tuple(en for en, in memory.db.execute(f"select en from ko where text = ? and pos in ({marks}) order by sense, level, rowid", (word, *pos)))


def verb_known(memory: Memory, verb: str) -> bool:
    return verb in lasts() or bool(rows(memory, verb, "동사", "형용사")) or undergone(memory, verb) is not None


@lru_cache(maxsize=1 << 12)
def undergone(memory: Memory, verb: str) -> str | None:
    """What is done to something that 옮겨지다, 지워지다, 만들어지다 is said of: it is moved, erased, made."""
    if not verb.endswith("지다") or len(verb) < 4 or verb in table()["states"] and not table()["states"][verb] or rows(memory, verb, "동사", "형용사"):
        return None
    return next((taking()[so][0][0] for so in stems(verb[:-2], "아") if taking().get(so) and not rows(memory, so, "형용사")), None)


@lru_cache(maxsize=8)
def nouns(memory: Memory) -> frozenset[str]:
    """Every Korean noun there is a word for."""
    said = {"".join(text.split()) for text, in memory.db.execute("select distinct text from ko where pos in ('명사', '의존 명사', '대명사')")}
    return frozenset(said | {"".join(ko.split()) for ko in (*memory.korean.values(), *korean.hand()["names"].values(), *korean.hand()["asked"])})


@lru_cache(maxsize=1)
def phrased() -> dict[str, str]:
    """English names by the Korean ones, as told by hand."""
    out = table()["who"] | table()["odd"]
    for en, ko in speak.told()["nouns"].items():
        out.setdefault(ko, en if en.startswith("the ") else speak.BEFORE.sub("", en))
    return out


def told(memory: Memory, en: str) -> Thing:
    """A thing by its English name, "child/children", "the moon" or "ship"."""
    one, slash, more = en.partition("/")
    i = next((i for w in reversed(speak.BEFORE.sub("", one).split(" ")) if (i := noun(memory, w)) is not None), None)
    if one in ("people", "somebody", "others", *SELVES):
        return Thing(one, one, () if i is None else (i,), folk=True)
    if not slash:
        text = memory.texts[i] if i is not None and " " not in one and one in (memory.texts[i], many(memory.texts[i])) else one
        one, more = text, many(text) if i is not None and text == memory.texts[i] and countable(memory, i) == "one" else one
    pairs = i is not None and en == many(memory.texts[i]) != memory.texts[i]  # ears are spoken of as more than one
    return Thing(one, more, () if i is None else (i,), several=pairs)


def by_word(memory: Memory, i: int, words: tuple[int, ...] = ()) -> Thing:
    text = memory.texts[i]
    return Thing(text, many(text) if countable(memory, i) == "one" else text, words or (i,))


@lru_cache(maxsize=1 << 14)
def named(memory: Memory, said: str) -> Thing | None:
    """The thing a Korean noun phrase tells of, with whatever stands before the noun."""
    if said in ("그들", "그녀들"):
        return Thing("they", "they", several=True)
    if m := ALL.match(said):
        got = named(memory, said[m.end():])
        return got and replace(got, every=not got.folk)
    if (m := re.fullmatch(r"(.+[^개명리]) 하나", said)) and (got := named(memory, m[1])) and not got.every:  # 꽃병 하나
        return replace(got, folk=False, several=False)
    if (m := re.fullmatch(r"(.+) (?:모두|전부|전체|다)", said)) and (got := named(memory, m[1])):  # 반 아이들 모두가
        return replace(got, every=not got.folk, several=True)
    if said.endswith("다") and len(said) > 1 and " " not in said and rows(memory, said, "동사") and not rows(memory, said, "명사"):  # 걷다가 is no 걷다 that does something
        return None
    if (who := first_name(said)) is not None or " " in said and (who := first_name(said.split(" ")[-1])) is not None and (one := named(memory, said.rpartition(" ")[0])) and one.words and speak.living(memory, memory.texts[one.words[0]]):  # 소녀 민지
        return Thing(CALLED[who], CALLED[who], tuple(i for i in (noun(memory, "child"),) if i is not None))
    if said in ("자신", "자기", "자기 자신"):
        return HERE["자신"]
    if said == "그녀":
        return Thing("she", "she", tuple(i for i in (noun(memory, "woman"),) if i is not None))
    if said in phrased():
        thing = told(memory, phrased()[said])
        return replace(thing, several=thing.several or said.endswith("들"))
    if (m := KIN_HOUSE.fullmatch(said)) and (kin := table()["me"].get(m[1], "")).startswith("my "):  # 작은어머니 집
        return Thing(f"{kin}'s house", f"{kin}'s house", tuple(i for i in (noun(memory, "house"),) if i is not None))
    if (m := THEIR_HOUSE.fullmatch(said)) and (who_ := table()["me"].get(m[1]) or (CALLED.get(first_name(m[1]) or "") or (f"the {one.one}" if (one := named(memory, m[1])) and one.words and speak.living(memory, memory.texts[one.words[0]]) else None))):
        house, what = f"{who_}'s house", named(memory, m[2].strip()) if m[2] else None  # 이모네 집 마당
        return Thing(house, house, tuple(i for i in (noun(memory, "house"),) if i is not None)) if not m[2] else what and replace(what, one=f"{what.one} of {house}", more=f"{what.more} of {house}")
    if re.fullmatch(r"[A-Za-z][A-Za-z-]*", said):  # UFO
        return told(memory, said.lower()) if noun(memory, said.lower()) is not None else None
    if (m := re.fullmatch(r"(.*\S) (?:안|속)", said)) and (got := named(memory, m[1])):  # 방 안
        return got
    if (m := FEW.match(said)) and (got := named(memory, said[m.end():])) and not got.every:
        return replace(got, several=True)
    if (m := OF_MANY.match(said)) and (got := named(memory, f"{said[m.end():]} {m[1]} {m[2]}")):  # 두 개의 의자
        return got
    if not said.startswith(("새 ", "헌 ", "첫 ", "옛 ")) and "".join(said.split()) in nouns(memory) and (found := korean.senses(memory, said, lambda i: memory.freq[i] if memory.noun[i] > 0.2 or memory.conc[i] > 4 else None)):
        return by_word(memory, found[0].word, tuple(dict.fromkeys(s.word for s in found[:6])))
    if said.endswith("들") and len(said) > 1 and (got := named(memory, said[:-1])):
        return replace(got, several=True)
    if (m := SMALL.match(said)) and not said.startswith("우리 집 ") and not MY_SIDE.match(said) and (got := named(memory, said[m.end():])):
        return replace(got, that=m[1] in "그저이")
    return described(memory, said) or by_head(memory, said)


def first_name(said: str) -> str | None:
    """The first name in it that Korean tales use, without the family's and without the 이 that is put behind it: 지훈이, 최민수."""
    names = (said, said.removesuffix("이"), said[1:] if said[:1] in FAMILIES else "")
    return next((name for name in names if name in CALLED), None)


def by_head(memory: Memory, said: str) -> Thing | None:
    """The thing by the noun that its English name ends in, where the memory has no word for just this: 연등, a lotus lantern, is a lantern."""
    for en, in memory.db.execute("select en from ko where replace(text, ' ', '') = ? and pos = '명사' and en like '% %' order by level, sense, rowid", ("".join(said.split()),)):
        head = re.sub(r" (?:of|for|with|in|on|at|from|to|that|which) .*", "", en).split(" ")[-1]
        if head != "being" and (i := noun(memory, head)) is not None:  # 발밑 is there as "being at one's feet"
            return replace(by_word(memory, i), several=head != memory.texts[i])
    for end in sorted(HEADS, key=len, reverse=True):  # 간장병, 배추밭, 밤공기: a word that no dictionary has
        a = said.removesuffix(end)
        if a != said and " " not in said and (len(a) > 1 or a in FRONTS) and memory.db.execute("select 1 from ko where text = ? and pos = '명사' and level < 3", (a,)).fetchone() and (one := named(memory, a)) and one.words and not one.folk and (got := named(memory, end)):
            return Thing(f"the sound of {an(one.one)}", f"the sound of {an(one.one)}", got.words) if end == "소리" else joined(replace(one, one=one.one.removeprefix("the ")), got, "{} {}")
    return None


def joined(a: Thing, b: Thing, form: str) -> Thing:
    """A thing told by two names, the second one the thing itself."""
    if a.one == a.more and a.several and a.one.endswith("s") and not a.one.endswith("ss") and form == "{} {}":  # the smell of shoes is a shoe smell
        a = replace(a, one=a.one[:-1])
    return Thing(form.format(a.one, b.one), form.format(a.one, b.more), b.words, several=b.several, every=b.every)


def described(memory: Memory, said: str) -> Thing | None:
    """A noun with something before it: whose it is, what it is like, what it does."""
    words = said.split(" ")
    if len(words) < 2:
        return None
    first, rest = words[0], " ".join(words[1:])
    if len(words) > 2 and words[-1] in UNITS and (words[-2] in NUMBERS or words[-2].isdigit()):
        if (what := named(memory, " ".join(words[:-2]))) is None or what.every:
            return None
        n, of = NUMBERS.get(words[-2], words[-2]), what.one.removeprefix("the ")
        return replace(what, one=of, more=f"one {of}", folk=False, several=False) if n == "one" else replace(what, one=f"{n} {many(of)}", more=f"{n} {many(of)}", folk=False, several=True)
    if first in NUMBERS and first != "한" and rest == "사람":  # 두 사람
        return Thing(f"{NUMBERS[first]} people", f"{NUMBERS[first]} people", tuple(i for i in (noun(memory, "person"),) if i is not None), several=True)
    if first == "사람" and (what := named(memory, rest)) is not None and not what.folk and not what.every:  # 사람 얼굴
        return replace(what, one=f"human {what.one}", more=f"human {what.more}")
    if first in NUMBERS and first not in ("한", "네") and rest not in UNITS and not any(w.endswith("의") for w in words[1:-1]) and (what := named(memory, rest)) is not None and not what.every and countable(memory, what.words[0] if what.words else 0) == "one":  # 두 친구
        n, of = NUMBERS[first], what.one.removeprefix("the ")
        return replace(what, one=f"{n} {many(of)}", more=f"{n} {many(of)}", folk=False, several=True)
    for n in range(len(words) - 1, 0, -1):  # told by hand of people: 눈이 보이지 않는 사람
        if (so := table()["of"].get(" ".join(words[:n]))) and (got := named(memory, " ".join(words[n:]))):
            the = "the " if got.one.startswith("the ") else ""  # 외로운 주인공: the lonely hero
            return replace(got, one=f"{the}{so} {got.one.removeprefix(the)}", more=f"{the}{so} {got.more.removeprefix(the)}", folk=False)
    if words[-1] in ("것", "거", "물체", "물건") and words[0] in ("무언가", "뭔가", "무엇인가") and len(words) > 2 and (does_it := clause(memory, tuple(words[1:-1]), ("는", "은"))) and does_it.who is None and not does_it.mood:
        so = does_it.act[3:] if does_it.act.startswith("be ") else f"that {does(does_it.act)}"  # 무언가 반짝이는 것
        return Thing(f"something {so}", f"something {so}")
    if words[-1] in ("소리", "냄새") and len(words) > 2 and words[-2].endswith(("는", "던")) and (does_it := next((got for said_ in (words[:-1], [*words[:-3], particle(words[-3], "이"), words[-2]])
                                                                                     if (got := clause(memory, tuple(said_), ("는", "던"))) is not None and got.who is not None and not got.mood and not got.act.startswith("be ")), None)):  # 문 열리는 소리
        said_ = f"the {'sound' if words[-1] == '소리' else 'smell'} of {does_it.who.more} {doing(does_it.act)}"
        return Thing(said_, said_)
    if words[-1] in ("일", "것", "거", "행동", "시간", "과정") and (does_it := clause(memory, tuple(words[:-1]), ("는",))) and does_it.who is None and not does_it.mood:
        return Thing(doing(does_it.act), doing(does_it.act))
    if re.fullmatch(r".+(?:과|와|이랑|랑|하고)", first) and (a := cased(memory, (re.sub(r"하고$", "랑", first),))) and a.case == "과" and (b := named(memory, rest)):
        if rest in WITH_SOMEBODY and (a.thing.folk or a.thing.words and speak.living(memory, memory.texts[a.thing.words[0]])):  # 고양이와 대화
            return None
        return Thing(f"{a.thing.one} and {b.one}", f"{a.thing.more} and {b.more}", several=True)
    if first.endswith("나") and len(first) > 1 and first not in nouns(memory) and (b := named(memory, rest)):  # 종이나 연필, 일이나 물건
        a = next((a for x in (first[:-1], first.removesuffix("이나")) if x and x != first and particle(x, "이").endswith("이") == first.endswith(x + "이나") and (a := named(memory, x))), None)
        if a is not None:
            return Thing(f"{a.one} or {b.one}", f"{a.more} or {b.more}", b.words)
    if re.fullmatch(r".+(?:과|와)의", first) and (a := cased(memory, (first[:-1],))) and a.case == "과" and (b := named(memory, rest)):  # 친구들과의 모험
        return replace(b, one=f"{b.one} with {a.thing.more}", more=f"{b.more} with {a.thing.more}", folk=False)
    if (m := re.fullmatch(r"(\S+|\S+ \S+) 같은 (.+)", said)) and (like := named(memory, m[1])) and like.words and not like.every and (what := named(memory, m[2])):  # 미로 같은 길
        of = like.one.removeprefix("the ")
        return replace(what, **{at: f"{getattr(what, at)} like {an(of)}" if " " in of else f"{of}-like {getattr(what, at)}" for at in ("one", "more")}, folk=False)
    if (m := re.fullmatch(r"(.+) 사이의 (.+)", said)) and (whose := named(memory, m[1])) and (what := named(memory, m[2])):
        return replace(what, one=f"{what.one} between {whose.more}", more=f"{what.more} between {whose.more}")
    if (m := re.fullmatch(r"(.+?)(?:으로|로) 인(?:한|해 (?:생긴|생기는)) (.+)", said)) and (by := named(memory, m[1])) and (what := named(memory, m[2])):  # 기후변화로 인한 가뭄
        return replace(what, one=f"{what.one} caused by {by.more}", more=f"{what.more} caused by {by.more}")
    if (m := LIES.fullmatch(said)) and (what := named(memory, m[3])) and (at := cased(memory, tuple(f"{m[1]}에".split(" ")))) and at.where:  # 집 안에 있는 고양이
        return replace(what, one=f"{what.one} {at.where} {at.thing.the}", more=f"{what.more} {at.where} {at.thing.the}")
    if m and (where := named(memory, m[1])) and (what := named(memory, m[3])):
        tail = f"{'on' if m[2] in ('묻은', '붙은', '쌓인', '떨어진', '걸린', '걸려 있는', '걸려 있던') or where.one.split(' ')[-1] in ON_IT else 'in'} {where.the if where.lone or m[2] in ('버려진', '있는', '있던', '사는', '살던', '선', '앉은', '누운', '놓인') or m[2].endswith(('있는', '있던')) else where.more}"
        return replace(what, one=f"{what.one} {tail}", more=f"{what.more} {tail}")
    if (m := re.fullmatch(r"(\S+) (앞|뒤|옆|안|속|위|밑|아래|근처|주변|가운데)의? (\S+(?: \S+)?)", said)) and (where := named(memory, m[1])) and (what := named(memory, m[3])):  # 학교 앞 정문
        tail = f"{BY[m[2]]} {where.the}"
        return replace(what, one=f"{what.one} {tail}", more=f"{what.more} {tail}")
    if len(words) > 2 and before(memory, words[1]) is not None and (where := named(memory, first)) and where.one.removeprefix("the ") in PLACES and (what := named(memory, rest)):  # 숲속 작은 집
        tail = f"in {where.one if where.lone else 'the ' + where.one}"
        return replace(what, one=f"{what.one} {tail}", more=f"{what.more} {tail}")
    if said.startswith("우리 집 ") and (what := named(memory, said[5:])):
        return Thing(f"my {what.one}", f"my {what.one}", what.words)
    of = next((n for n, w in enumerate(words[:-1], 1) if w.endswith("의")), 0)  # 동네 가게의 사탕
    if of and (of == 1 or words[of - 1] not in table()["of"]) and (whose := named(memory, " ".join(words[:of])[:-1])) and (what := named(memory, " ".join(words[of:]))):
        head = whose.one.removeprefix("the ").split(" ")[-1]
        tail = f"{'in' if head in PLACES or head in BUILT else 'of'} {whose.more if whose.several or whose.folk else whose.one if whose.lone else 'the ' + whose.one}"
        return replace(what, one=f"{what.one} {tail}", more=f"{what.more} {tail}")
    for n in range(len(words) - 1, 1, -1):  # 갈비 가게 문: the door of a restaurant
        if " ".join(words[:n]) in phrased() and (got := named(memory, " ".join(words[n:]))) and not (one := named(memory, " ".join(words[:n]))).folk:
            return joined(replace(one, one=one.one.removeprefix("the ")), got, "{} {}")
    if en := next((en for verbs_, en in meanings().get(rest, ()) for form in OF for verb in stems(first, form) if verb in verbs_), None):  # 쌓인 눈
        return told(memory, en)
    if rest in ("일", "사건") and (so := before(memory, first)) is not None:  # 신기한 일
        return Thing(f"{so} thing", f"{so} things")
    starts = lambda n: n == len(words) - 1 or words[n] in nouns(memory) or cased(memory, (words[n],)) is None  # may the name of the thing begin there: 파란 모자를 쓴 고양이, the hat is blue
    if starts(1) and (got := named(memory, rest)) is not None:
        if (so := before(memory, first)) is not None and not (re.search(r" (?:that|who|tired) ", got.one) and any(cased(memory, (w,)) is not None for w in words[1:-1])):  # 한적한 시골 마을에서 길을 잃은 여행자: the village is quiet
            if got.one == "bad smell":  # 이상한 냄새, and 냄새 alone is a bad one
                return replace(got, one=f"{so} smell", more=f"{so} smells")
            if got.one == "something":  # 반짝이는 무언가
                return Thing(f"something {so}", f"something {so}")
            the, only = ("the ", got.one[4:]) if got.one.startswith("the ") else ("", "")  # 어두운 숲: the dark forest
            return Thing(f"the same {only or got.one}", f"the same {only or got.one}", got.words) if so == "same" else replace(got, one=f"{the}{so} {only or got.one}", more=f"{the}{so} {got.more.removeprefix(the)}", folk=False)
        if rest in OF_THINGS and (one := named(memory, first)) is not None and not one.folk:  # 신발 냄새
            return Thing(f"the {got.one} of {one.more}", f"the {got.one} of {one.more}", got.words)
        if (len(first) > 1 or first != "산" and solid(memory, first)) and first not in table()["when"] and (len(rest) > 1 or len(words) == 2) and "".join(first.split()) in nouns(memory) and not acts_like(memory, first) and (one := named(memory, first)) and not one.folk:
            return joined(replace(one, one=one.one.removeprefix("the ")), got, "{} {}")
    whom = lambda n: words[n - 1][-1] in "을를" and n < len(words) - 1 and any(verb in taking() for form in OF for verb in stems(words[n], form)) and cased(memory, (words[n - 1],)) is not None  # 물을 아끼는
    n = next((n for n in range(1, len(words)) if not whom(n) and any(verb_known(memory, verb) for form in OF for verb in stems(words[n - 1], form)) and (words[n - 1] not in nouns(memory) or acts_like(memory, words[n - 1]) or n > 1 and words[n - 1] in ("본", "산", "쓴", "간", "온", "탄", "준", "든", "판", "단", "짠", "찬", "선")) and (words[n - 1] != "한" or n > 1 and words[n - 2][-1] in "을를") and starts(n) and named(memory, " ".join(words[n:])) is not None), 0)
    head = named(memory, " ".join(words[n:])) if n else None  # 물을 아끼는 욕실 용품
    does_it = clause(memory, tuple(words[:n]), OF) if head is not None else None
    if does_it is not None and does_it.who is not None and not does_it.mood and any(w.endswith(("이", "가")) for w in words[: n - 1]) and (does_it.who.folk or does_it.verb in taking() or does_it.who.words and memory.cat[does_it.who.words[0]] == PERSON or lying(memory, does_it.who, words[n - 1])):  # 내가 그린 그림: any picture
        return replace(head, several=head.several or does_it.who.folk) if " ".join(words[n:]) not in SAYS_WHICH else None  # 지구가 도는 방향: not any
    if does_it is not None and does_it.who is None and (does_it.sure >= 1 or does_it.sure >= 0 and does_it.verb in taking() and any(p.case == "을" for p in does_it.parts)):  # 말을 더듬는 사람
        lives = head.folk or bool(head.words) and speak.living(memory, memory.texts[head.words[0]])
        does_so, done_so = (memory.deeds(kind, does_it.act.split(" ")[0]).get(memory.texts[head.words[0]] if head.words else "", 0.0) for kind in ("doer", "taker"))
        if not lives and (does_it.act.split(" ")[0] in ALIVE or done_so > 2 * does_so or done_so == does_so and (does_it.mood == "never" or not does_so)) and does_it.verb in taking() and not any(p.thing and p.case in ("을", "") for p in does_it.parts):  # 먹은 사과, 안 쓰는 물건: it is done to them
            return Thing(f"{head.one} nobody {does(does_it.act)}", f"{head.more} nobody {does(does_it.act)}", head.words) if does_it.mood == "never" else head
        if head.one in CALLED.values() and does_it.verb in taking() and not any(p.case == "을" for p in does_it.parts):  # 오랜만에 만난 민수
            return head
        if head.one in CALLED.values():  # 집에 돌아온 지훈이
            so = f"{head.one}, {doing(does_it.act)}," if words[n - 1].endswith(("는", "던")) else f"{head.one}, who {did(does_it.act)},"
            return head if does_it.mood else replace(head, one=so, more=so)
        if does_it.act.startswith("be ") and not does_it.mood:  # 십이월에 태어난 사람들: people born in December
            return Thing(f"{head.one} {does_it.act[3:]}", f"{head.more} {does_it.act[3:]}", head.words, several=head.several)
        who = "who" if lives else "that"
        one, act = ({"cannot": f"cannot {does_it.act}", "never": f"never {form(does_it.act)}", "can": f"can {does_it.act}"}.get(does_it.mood, form(does_it.act)) for form in (does, str))
        return Thing(f"{head.one} {who} {act if head.folk or head.several else one}", f"{head.more} {who} {act}", head.words, several=head.several)
    if head is not None and any(verb in taking() for form in (("은", "던") if head.folk or head.words and speak.living(memory, memory.texts[head.words[0]]) else ("은", "던", "는")) for verb in stems(words[n - 1], form)):
        how = parts(memory, tuple(words[: n - 1]))[:1]  # 어제 산 신발, 자주 흘리는 핸드폰
        if how and all(p.case not in ("을", "이") for p in how[0]):
            return head
    return None


def acts_like(memory: Memory, word: str) -> bool:
    """만난 민수: is the word before a noun rather a verb that everybody knows than a noun that few do?"""
    known = memory.db.execute("select min(level) from ko where text = ? and pos = '명사'", (word,)).fetchone()[0]
    return any((memory.db.execute("select min(level) from ko where text = ? and pos = '동사'", (verb,)).fetchone()[0] or 9) < (known or 9) for form in ("은", "는", "던") for verb in stems(word, form))


def lying(memory: Memory, who: Thing | None, word: str) -> bool:
    """눈이 쌓인 길: is it a thing that is not alive which does what the verb says, so that it only tells how the place is?"""
    return who is not None and bool(who.words) and not who.folk and not speak.living(memory, memory.texts[who.words[0]]) \
        and any(rows(memory, verb, "동사") and not rows(memory, verb, "형용사") for form in ("은", "던", "는") for verb in stems(word, form))


def solid(memory: Memory, word: str) -> bool:
    """Is it something one can touch: 산, not 이?"""
    return word not in CASES and SMALL.match(word + " ") is None and (thing := named(memory, word)) is not None and bool(thing.words) and memory.conc[thing.words[0]] > 4.2


def so_told(memory: Memory, en: str) -> bool:
    """Is the English word one that says how something is, though the Korean one is a verb: 낡다 is old?"""
    return memory.db.execute("select 1 from ko where en = ? and pos in ('형용사', '관형사')", (en,)).fetchone() is not None


@lru_cache(maxsize=1 << 12)
def before(memory: Memory, word: str) -> str | None:
    """The English adjective for a word that stands before a noun: 낡은 is old."""
    if word in table()["of"]:
        return table()["of"][word]
    if word.endswith("색") and word in table()["is"]:  # 핑크색 비
        return table()["is"][word]
    if word in ("마지막", "다음"):
        return {"마지막": "last", "다음": "next"}[word]
    if word in ("있는", "없는", "있던", "없던", "산", "쓴"):  # what one bought and what one wrote, rather than what is alive or bitter
        return None
    for en, ko in speak.told()["so_is"].items():
        if word == inflect(ko, "는" if ko.endswith(("있다", "없다")) else "은"):
            return en
    if any(rows(memory, verb, "형용사") for form in ("은", "는") for verb in stems(word, form)) or word in korean.hand()["before"] or word.endswith("적인") \
            or any(verb.endswith("지다") or so_told(memory, next(iter(rows(memory, verb, "동사")), "")) for verb in stems(word, "은")):  # 부러진, 낡은
        found = next(iter(korean.described(memory, word, lambda i: memory.freq[i])), None)
        if found is not None and (memory.texts[found.word] not in rows(memory, next(iter(stems(word, "은")), ""), "동사") or so_told(memory, memory.texts[found.word])):
            return memory.texts[found.word]
    if so := next((so for verb in stems(word, "은") if (so := table()["states"].get(verb))), None):
        return so
    return next((en for verb in stems(word, "은") if verb not in taking() for en in rows(memory, verb, "동사") if en in UNDERGONE or " " not in en and en.endswith("ed") and en[-3:] != "eed"), None)  # 부러진: broken


def cased(memory: Memory, words: tuple[str, ...]) -> Part | None:
    """A noun phrase with its particle, or with a word that says where."""
    said, last = " ".join(words), words[-1]
    if last in QUALITIES:
        return None
    at = re.sub(r"(?<=[에서])(?:는|도|만)$", "", said)  # 문 앞에는
    if at in ("창가에", "창가에서") and (thing := named(memory, "창문")):  # one sits by the window and not in it
        return Part(said, thing=thing, called="창가", where="by")
    for end, where in table()["beside"].items():
        if at.endswith(end) and len(at) > len(end) and (thing := there_is(memory, at[: -len(end)], end)):
            lives = thing.folk or bool(thing.words) and speak.living(memory, memory.texts[thing.words[0]])
            return Part(said, thing=thing, called=at[: -len(end)], where="behind" if where == "along" and lives else where)  # 엄마를 따라: behind their mother
    for end, case in CASES.items():
        if not last.endswith(end) or len(last) == len(end) or last in CRIES or end in PAIRS and ends(said[: -len(end)]) is not None and particle(said[: -len(end)], PAIRS[end]) != said:
            continue
        if (thing := named(memory, said[: -len(end)])) is not None:
            return Part(said, case, thing, said[: -len(end)]) if case in ("이", "은") or not in_company(memory, said, thing) else None
    return None


def in_company(memory: Memory, said: str, thing: Thing) -> bool:
    """Is it something that is done with somebody, and not to both of them: 친구와 놀이터에 가다?"""
    who = named(memory, m[1]) if (m := re.match(r"(\S+?)(?:이랑|랑|와|과|하고) \S", said)) else None
    return who is not None and (who.folk or bool(who.words) and memory.cat[who.words[0]] == PERSON) and not thing.folk and not (thing.words and speak.living(memory, memory.texts[thing.words[0]]))


def there_is(memory: Memory, said: str, end: str) -> Thing | None:
    """What it is that something lies on or is next to: on a 다리 one stands, for it is a bridge there, and 내 옆 is next to me."""
    if end[0] == " " and said in HERE:
        return HERE[said]
    at = end.strip().rstrip("에서로으")
    en = next((en for where, en in meanings().get(said.split(" ")[-1], ()) if at in where), None)
    return other(memory, said, en) if en else named(memory, said)


def other(memory: Memory, said: str, en: str) -> Thing | None:
    """The thing by another meaning of its name, with what is said of it before: 오래된 다리 is an old bridge where somebody stands on it."""
    thing, usual, meant_ = named(memory, said), named(memory, said.split(" ")[-1]), told(memory, en)
    if thing is None or usual is None or usual.one not in thing.one:
        return meant_
    return replace(meant_, one=thing.one.replace(usual.one, meant_.one), more=thing.more.replace(usual.more, meant_.more))


def adverb(memory: Memory, said: str) -> str | None:
    """When or how something is done, "" where that says nothing."""
    when = table()["when"]
    for word in (said, said.removesuffix("도"), said.removesuffix("는"), said.removesuffix("은")):
        if word in when:
            return when[word]
    if m := ON_THE_WAY.fullmatch(said):
        if (where := m[1] or m[2]) == "집" or where is None:
            return "on the way home"
        return f"on the way {'back from' if m[1] else 'to'} {place}" if (place := reached(memory, where)) else None
    if SO_MANY_EACH.fullmatch(said):  # 10개씩
        return ""
    if (m := WEEKDAY.fullmatch(said)) and (m[2] or said.endswith(("에", "에는", "엔"))):
        return f"on {WEEK[m[1]]}{' ' + WHEN[m[2]] if m[2] else ''}"
    if m := SPAN.fullmatch(said):
        n = NUMBERS.get(m[2], m[2])
        unit = SPANS[m[3]] if n in ("one", "1") else SPANS[m[3]] + "s"
        return f"{'only ' if m[4] in ('만', '밖에') else 'for ' if m[4] == '동안' else ''}{n} {unit}{EACH.get(m[1], '')}"
    if (m := AFTER.fullmatch(said)) and (span := adverb(memory, f"{m[1]} 동안")):  # 백 년 만에
        return f"after {span.removeprefix('for ')}"
    if (m := IN_THE_MIDDLE.fullmatch(said)) and (act := next(iter(rows(memory, f"{m[1]}하다", "동사")), None)):
        return f"while {doing(act)}"
    if " " not in said and (found := rows(memory, said, "부사")) and cased(memory, (said,)) is None:
        return found[0] if " " not in found[0] and found[0].endswith("ly") else ""
    if (m := WITHOUT.fullmatch(said)) and (left := clause(memory, tuple(m[1].split(" ")), ("지",), seen=True)) is not None and left.who is None and not left.mood and (" " in m[1] or left.act.split(" ")[0] in STILL):  # 우산을 챙기지 않고
        return f"without {doing(left.act)}"
    if (m := AT_TIMES.fullmatch(said)) and (then := clause(memory, with_particle(memory, tuple(m[1].split(" "))), ("을",))) is not None and not then.mood and not then.nobody and then.sure >= 1:  # 음식을 보관할 때
        if then.who is None or then.who.folk:
            return f"while {doing(then.act)}" if not then.act.startswith("be ") else None
        return f"when {then.who.more if then.who.one != 'it' else 'it'} {then.act if then.who.one != 'it' else does(then.act)}"
    if (m := DAY_OF.fullmatch(said)) and (what := named(memory, m[1])) is not None and what.words and not what.folk and memory.cat[what.words[0]] in (ACT, HAPPENING):  # 친구 결혼식 날에
        return f"on the day of {what.the}"
    if (m := BEFORE_THAT.fullmatch(said)) and (then := clause(memory, tuple((m[1] or m[2]).split(" ")), ("기",) if m[1] else ("은",))) is not None and then.who is None and not then.mood and not then.nobody and not then.lost:  # 잠을 자기 전에
        return f"{'before' if m[1] else 'after'} {doing(then.act)}"
    if (m := CARRIED.fullmatch(said)) and not any(re.search("[이가은는]$", w) and (p := cased(memory, (w,))) and p.case in ("이", "은") for w in m[1].split(" ")[:-1]) \
            and (thing := cased(memory, tuple(re.sub(r"^\S+(?:에|에서) (?=\S+ \S+$)", "", m[1]).split(" ")))) is not None and thing.case == "을" and not thing.thing.folk:  # 우산을 들고, 손에 반짝이는 반지를 끼고
        return f"{next(how for how, verbs_ in CARRIES.items() if m[2] in verbs_)} {thing.thing.put(True)}"
    if said.endswith("게") and (so := next((en for base in stems(said, "게") if base not in taking() and (en := adjective(memory, base))), None)):  # 짧게 끝내다
        return adverbial(so)
    return None


def with_particle(memory: Memory, words: tuple[str, ...]) -> tuple[str, ...]:
    """The words before a verb and the verb, with the particle of what it is done to: 휴대폰 충전할 is 휴대폰을 충전할."""
    if len(words) < 2 or re.search(r"[을를이가은는에서로]$", words[-2]) or not any(verb in taking() for verb in stems(words[-1], "을")) or named(memory, words[-2]) is None or adverb(memory, words[-2]) is not None:
        return words
    return (*words[:-2], particle(words[-2], "을"), words[-1])


def reached(memory: Memory, where: str) -> str | None:
    """A place as one says that somebody goes there: "school", "the market"."""
    thing = named(memory, where)
    return None if thing is None or thing.folk else thing.one if thing.one in ("school", "work", "church") else thing.the


def adverbial(so: str) -> str:
    """How one does what is done so: quick, quickly."""
    if so in ALIKE or so.endswith("ly") or " " in so:
        return ALIKE.get(so, so)
    return so[:-1] + "ily" if so.endswith("y") else so[:-1] + "y" if so.endswith("le") else so + "ly"


@lru_cache(maxsize=1 << 14)
def parts(memory: Memory, words: tuple[str, ...], loose: bool = False) -> tuple[tuple[Part, ...], ...]:
    """What may stand before the verb, one after the other, in the ways one can read it, the likeliest first. No verb has two of whom it is
    done to. `loose`: a word that is not known may be passed over if it is neither whom the sentence is about nor what is done."""
    if not words:
        return ((),)
    if words[0] in ("안", "못") and words[2:3] and words[2].startswith("때"):  # 안 빠질 때: not when it does
        return ()
    out: list[tuple[Part, ...]] = []
    bare: Part | None = None
    together = {n: leading(memory, words[:n]) for n in range(1, len(words) + 1)}
    for n in sorted(together, key=lambda n: (not together[n], -n if together[n] else n)):
        said = " ".join(words[:n])
        if words[n: n + 1] == ("같은",) and not said.endswith(("와", "과", "랑", "이", "가", "은", "는", "을", "를", "에", "서")) and words[n - 1] not in THE_SAME and named(memory, words[n - 1]) is not None:
            continue  # 미로 같은 길 is no beauty by which it is the same road
        if words[n: n + 1] and words[n] in ("아끼는", "아끼던") and said[-1] in "을를":  # 물을 아끼는 용품 saves water, and nobody loves it best
            continue
        part = Part(said) if said in ("안", "못") or said in NOBODY else Part(said, how=how) if (how := adverb(memory, said)) is not None else cased(memory, words[:n])
        if part is None and n == 1 and said not in NOT_BARE and f" {''.join(words[1:2])}" not in table()["beside"] and (thing := named(memory, said)) is not None and not thing.folk:  # 집 없는: the particle is left out
            bare = Part(said, "", thing, said)
        if part is None and n == len(words) and 1 < n < 4 and (thing := named(memory, said)) is not None and not thing.folk:  # 전등 색 바꾸기
            part = Part(said, "", thing, said)
        if part is None and n == 1 and loose and passed(memory, said):
            part = Part(said, lost=True)
        for rest in parts(memory, words[n:], loose) if part is not None else ():
            if sum(p.case == "을" for p in (part, *rest)) < 2 and sum(p.case == "이" for p in (part, *rest)) < 3:
                out.append((part, *rest))
        if len(out) >= 12:
            break
    if bare is not None:
        out += [(bare, *rest) for rest in parts(memory, words[1:], loose) if not any(p.case == "을" for p in rest)]
    return tuple(out[:12])


def passed(memory: Memory, word: str) -> bool:
    """May the word be passed over? What ends like a subject or an object may not, unless it is a verb that stands before a noun."""
    return not re.search(r"[이가은는을를도]$", word) or word not in NOBODY and any(verb_known(memory, verb) for form in OF for verb in stems(word, form)) and cased(memory, (word,)) is None


def lies_apart(memory: Memory, where: str, word: str) -> bool:
    """바다에서 녹슨 열쇠를 줍다: the key is rusty and was found in the sea. What somebody was born in, or lives in, does belong to them."""
    return word not in OF_THERE and (where.endswith("에서") or word in table()["of"]) and before(memory, word) is not None


def leading(memory: Memory, words: tuple[str, ...]) -> bool:
    """Do the words belong together before all others: a time, two that are named together, what is told of people and those people?"""
    said = " ".join(words)
    if len(words) > 2 and adverb(memory, words[0]) is not None and any(verb in taking() for form in OF for verb in stems(words[1], form)) and words[1] not in nouns(memory) and cased(memory, words[1:]) is not None and cased(memory, words) is not None:
        return len(words) == 3 or before(memory, words[2]) is not None  # 매일 사용하는 (작은) 물컵이
    if len(words) > 3 and all(adverb(memory, w) for w in words[:2]) and words[2] not in nouns(memory) and before(memory, words[2]) is None and any(verb_known(memory, verb) for form in OF for verb in stems(words[2], form)) and cased(memory, words[3:]) is not None and cased(memory, words) is not None:
        return True  # 아침에 일찍 일어나는 사람이
    if len(words) > 2 and words[0] in ("어느", "어떤", "한", "그", "이", "저", "웬") and words[1].endswith("은") and leading(memory, words[1:]) and cased(memory, words) is not None:  # 어느 작은 마을에
        return True
    if len(words) in (2, 3) and words[0].endswith("은") and words[1] not in NOT_BARE and (len(words) == 2 or words[1].endswith("의")) and before(memory, words[0]) is not None and cased(memory, words) is not None:
        return True  # 작은 새를, 작은 마을의 골목길에서: 작 is a work, too
    if len(words) == 3 and words[0].endswith(("에", "에서", "로")) and not lies_apart(memory, words[0], words[1]) and words[1] not in nouns(memory) and (adverb(memory, words[0]) is None or words[1] in ("태어난", "지어진", "만들어진")) and any(verb_known(memory, verb) for form in ("은", "던") for verb in stems(words[1], form)) \
            and cased(memory, words[2:]) is not None and cased(memory, words) is not None:  # 집에 돌아온 지훈이는
        return True
    if len(words) > 1 and (part := cased(memory, words)) is not None and part.called in phrased():  # 대학교 동기들이랑
        return True
    return adverb(memory, said) is not None and len(words) > 1 or said in table()["when"] or MY_SIDE.fullmatch(said) is not None or any(" ".join(words[:k]) in table()["of"] for k in range(2, len(words))) \
        or len(words) == 2 and words[0].endswith(("와", "과", "랑", "하고")) and cased(memory, words) is not None \
        or LIES.fullmatch(said) is not None and cased(memory, words) is not None \
        or len(words) > 2 and words[0][-1] in "이가" and not any(w.endswith(("을", "를")) for w in words[1:-1]) and words[-2] not in nouns(memory) and not lies_apart(memory, *words[-3:-1]) \
        and (doer := cased(memory, words[:1])) is not None and (any(verb in taking() for form in ("는", "은", "던") for verb in stems(words[-2], form)) or doer.case == "이" and lying(memory, doer.thing, words[-2])) \
        and cased(memory, words) is not None  # 동생이 자주 잃어버리는 필통을


def first(memory: Memory, words: tuple[str, ...], loose: bool = False) -> tuple[Part, ...]:
    """The likeliest way to read them, or nothing."""
    return next(iter(parts(memory, words, loose)), ())


def undone(memory: Memory, words: tuple[str, ...], loose: bool = False) -> tuple[Part, ...]:
    """The likeliest way in which nothing is done to anybody: in 공을 차던 아이들이 파랗게 변했다 the ball belongs to the children."""
    found = parts(memory, words, loose)
    return next((given for given in found if not any(p.case == "을" for p in given)), found[0] if found else ())


def verbs(memory: Memory, words: tuple[str, ...], endings: tuple[str, ...]) -> Iterator[tuple[str, str, int, str]]:
    """The verbs that the words may end with, each with its ending, the number of words it takes up and what a verb that only helps it
    along says: 먹고 있다 is 먹다, and somebody is at it; 젖어 있다 is how something is."""
    for ending in endings:
        for verb in (plainly for said in stems(words[-1], ending) for plainly in honoured(memory, said)):
            if len(words) > 1 and (both := f"{words[-2]} {verb}") in wholes() and "".join(both.split()) not in ITSELF:
                yield both, ending, 2, ""
            for form, helpers in HELPERS.items():
                for real in stems(words[-2], form) if verb in helpers and len(words) > 1 else ():
                    if verb_known(memory, real):
                        yield real, ending, 2, {"고": "going", "아": "so"}[form] if verb in ("있다", "계시다") else ""
            if verb_known(memory, verb) or verb.endswith("지다") and len(verb) > 2 and any(rows(memory, so, "형용사") for so in stems(verb[:-2], "아")):  # 조용해지다
                yield verb, ending, 1, ""


def honoured(memory: Memory, verb: str) -> tuple[str, ...]:
    """The verb without the 시 that honours whom it is said of: 오신다면 of a teacher is 온다면. The ㄹ of 날다 is not heard before it."""
    if not verb.endswith("시다") or len(verb) < 3 or verb_known(memory, verb):
        return (verb,)
    if plainly := {"드시다": "먹다", "주무시다": "자다", "편찮으시다": "아프다"}.get(verb):
        return (plainly,)
    bare = verb[:-2]
    first_, middle, last = split(bare[-1]) if HANGUL.match(bare[-1]) else (0, 0, 1)
    tries = (bare[:-1] + "다" if bare.endswith("으") and len(bare) > 1 else "", bare + "다", f"{bare[:-1]}{join(first_, middle, L)}다" if not last else "")
    return tuple(so for so in tries if so and verb_known(memory, so)) or (verb,)


def clause(memory: Memory, words: tuple[str, ...], endings: tuple[str, ...], seen: bool = False, loose: bool = False) -> Clause | None:
    """What a clause that ends like one of these says. `seen`: it tells of what somebody has seen, the window and not windows."""
    if len(words) > 1 and (m := ABOUT_TO.fullmatch(words[-1])) and (inner := clause(memory, words[:-1], ("기",) if m[1] == "직전" else ("을", "려던", "려는"), seen, loose)) is not None:  # 시작될 참이었다
        return replace(inner, mood="about", before=True)
    for ending in endings if words else ():
        for last in stems(words[-1], ending):
            if last == "되다" and len(words) > 1 and (inner := clause(memory, words[:-1], ("게",), seen, loose)) is not None:  # 날게 되다
                return replace(inner, before=inner.before or ending.startswith("았"))
            if last in ("하다", "만들다") and len(words) > 2 and (inner := caused(memory, words[:-1], seen, loose)) is not None:  # 고양이를 춤추게 하다
                return replace(inner, before=ending.startswith("았"))
            for form, between, helper, mood in MOODS:
                n = 1 + bool(between)
                if last == helper and len(words) > n and (not between or re.fullmatch(between, words[-2])) and (inner := clause(memory, words[: len(words) - n], (form,), seen, loose)):
                    return replace(inner, mood="" if mood == inner.mood == "never" else mood, before=ending.startswith("았"))
    best: tuple[float, Clause] | None = None
    for k, (verb, ending, n, way) in enumerate(verbs(memory, words, endings) if words else ()):
        for j, given in enumerate(parts(memory, words[:-n], loose)):
            if (got := put(memory, given, verb, way, seen)) is not None and (best is None or got[0] - 0.1 * k - 0.05 * j > best[0]):
                best = got[0] - 0.1 * k - 0.05 * j, replace(got[1], before=ending.startswith("았") and (way != "so" or undergone(memory, verb) is not None), lost=sum(p.lost for p in given))
    return best[1] if best else None


def caused(memory: Memory, words: tuple[str, ...], seen: bool, loose: bool) -> Clause | None:
    """What somebody does or is like whom people make do it: "아기에게 커피를 마시게" is about babies that drink coffee."""
    if not words[-1].endswith("게") or table()["when"].get(words[-1]) is not None:
        return None
    first = 1 if words[0] in MAKERS else 0
    for n in range(first, len(words) - 1):
        m = re.fullmatch(r"(.+?)(을|를|에게|한테)", words[n])
        if m is None or particle(m[1], PAIRS.get(m[2], m[2])) != words[n]:
            continue
        said = (*words[first:n], particle(m[1], "이"), *words[n + 1:])
        return got if (got := clause(memory, said, ("게",), seen, loose)) is not None and got.who is not None else None
    return None


def put(memory: Memory, given: tuple[Part, ...], verb: str, way: str, seen: bool) -> tuple[float, Clause] | None:
    """How sure one may be of it, and the clause of a verb with what stands before it: who does it, and what is done."""
    if verb == "되다" and sum(p.thing is not None or bool(p.how) for p in given) < 2 and not any(f"{p.said} 되다" in table()["alone"] for p in given):  # 약사가 되지 않았다면: who?
        return None
    if verb == "있다" and any(p.where == "at" for p in given):  # 나를 보고 있다: looks at me
        return None
    if verb == "듣다" and any(p.case == "이" and p.thing is not None and not p.thing.folk and not (p.thing.words and speak.living(memory, memory.texts[p.thing.words[0]])) for p in given) and not any(p.case == "을" for p in given):  # 멍이 들었다: that is 들다
        return None
    mood = "never" if any(p.said == "안" for p in given) else "cannot" if any(p.said == "못" for p in given) else ""
    nobody, every = any(p.said in NOBODY and p.said != "아무것도" for p in given), any(p.said in ("모두", "전부", "다", "모조리") for p in given)
    left_out = sum(p.lost for p in given)
    given = tuple(replace(p, thing=meant(memory, p, verb)) for p in given if not p.lost and p.said not in ("안", "못") and (p.said not in NOBODY or p.said == "아무것도"))
    about, does_it = next((p for p in given if p.case in ("은", "도")), None), next((p for p in given if p.case == "이"), None)
    if does_it is None and about is not None and about.said.endswith("만") and about.thing and verb in {*taking(), "하다"} and not about.thing.folk \
            and not (about.thing.words and speak.living(memory, memory.texts[about.thing.words[0]])):  # 라면만 먹다: noodles eat nothing
        given, about = tuple(replace(p, case="을") if p is about else p for p in given), None
    if does_it is not None and verb in FALLS and (what := fallen(memory, does_it, given, verb)) is not None:  # 파인애플 비가 내리다
        return 3.0 - left_out, Clause(Thing("it", "it"), f"rain {what.more}", " ".join([*(p.said for p in given), verb]), verb, given, mood, nobody, sure=3.0 - left_out)
    if does_it is not None and (mishap := table()["befalls"].get(f"{does_it.said} {verb}")) and (at := next((p for p in given if p is not does_it and p.thing and (p.case in ("에", "에서", "에게", "은") or p.where == "on")), None)):  # 창문에 김이 서리다
        others = tuple(p for p in given if p is not does_it and p is not at)
        if (act := added(mishap, others, seen)) is not None:
            return 3.0 - left_out, Clause(at.thing, act, " ".join([*(p.said for p in (at, *others, does_it)), verb]), verb, (at, *others, does_it), mood, nobody, sure=3.0 - left_out)
    if does_it is not None and (event := table()["alone"].get(f"{does_it.said} {verb}")):  # 정전이 되다: the power goes out
        subject, act = event.split(": ")
        others = tuple(replace(p, case="에서") if p.case == "에" and not p.where else p for p in given if p is not does_it)
        where = [i for p in others if p.case == "에서" and not p.where for i in [added("be", (p,), seen)] if i]  # the lights go out in the room, not out of it
        if (act := added(act, tuple(p for p in others if p.case != "에서" or p.where), seen)) is not None and (act := " ".join([act, *(i[3:] for i in where)])):
            return 3.0 - left_out, Clause(Thing(subject, subject, several=subject.endswith("s")), act, " ".join([*(p.said for p in (*others, does_it)), verb]), verb, given, mood, nobody, going=way == "going", sure=3.0 - left_out)
    who = does_it or about
    whole = plain(f"{re.sub(r'^(?:이|그|저|내|제|우리) ', '', does_it.said)} {verb}") if does_it is not None else ""
    if does_it is not None and verb in FALLS and coloured(memory, does_it.said):  # 분홍색 비가 내리다: it is not told that it rains
        return 3.5 - left_out, Clause(replace(does_it.thing, one=f"the {does_it.thing.one}", more=f"the {does_it.thing.one}"), "fall", " ".join([*(p.said for p in given if p is not does_it), verb]), verb, tuple(p for p in given if p is not does_it), mood, nobody, going=way == "going", sure=3.5 - left_out)
    if whole not in phrases() and does_it is not None and " " in does_it.said and phrases().get(falls := plain(f"{does_it.said.split(' ')[-1]} {verb}")) in ("rain", "snow"):  # 희미한 눈발이 날리다
        whole, given = falls, tuple(replace(p, said=p.said.split(" ")[-1]) if p is does_it else p for p in given)
    elif whole not in phrases() and does_it is not None and (falls := plain(f"{does_it.said.split(' ')[-1]} {verb}")) in ITSELF and falls in phrases():  # 음식 냄새가 빠지다
        whole = falls
    if does_it is not None and whole not in phrases() and does_it.said.split(" ")[-1] in MOOD and (so := adjective(memory, verb) or verb.endswith("지다") and next((en for base in stems(verb[:-2], "아") if (en := adjective(memory, base))), None)):  # 기분이 상쾌하다
        rest = tuple(p for p in given if p is not does_it and p is not about)
        if (act := added(f"feel {so}", rest, seen)) is not None:
            return 3.0 - left_out, Clause(about.thing if about is not None else None, act, " ".join([*(p.said for p in (*rest, does_it)), verb]), verb, given, mood, nobody, sure=3.0 - left_out)
    itself = about is None and whole in ITSELF and whole in phrases()
    if whole in phrases() and not itself:  # 배가 고프다: nobody is a belly there
        who = about
    of_it = verb == "나다" and does_it is not None and OF_IT.fullmatch(does_it.said) is not None
    if of_it:  # 빵에서 초콜릿 맛이 나다
        who = about or next((p for p in given if p.case in ("에서", "에")), None)
    rest = tuple(p for p in given if p is not who)
    if (got := acted(memory, rest, verb, way, seen) if not itself else (3.0, added(phrases()[whole], rest, seen))) is None or got[1] is None:
        return None
    sure, act = got
    if verb == "열리다" and act.startswith("open") and does_it is not None and does_it.thing and does_it.thing.words and memory.cat[does_it.thing.words[0]] in (FOOD, PLANT):  # 앵두가 열리다: that is on a tree
        act = "grow" + act[4:]
    act = re.sub(r"^(rain|snow) (?:in|from) the sky\b", r"\1", act)
    act = re.sub(r"^(blossom|bloom|smile|laugh)\b(.*) wide$", r"\1\2", act)  # 활짝 피다
    act = re.sub(r"^((?:fall|drop|come down|pour)(?: down)?\b.*) in the sky\b", r"\1 from the sky", re.sub(r"^(fall|drop|come down|pour)( down)? in the sky\b", r"\1\2 from the sky", act))
    thing = Thing("it", "it") if act.split(" ")[0] in ("rain", "snow") else fitting(memory, who.thing, act) if who else None
    if thing is not None and every and not thing.folk:
        thing = replace(thing, several=True, every=True)
    sure -= left_out + sum(p.thing is not None and not p.case and not p.where for p in rest)  # a noun without a particle is seldom one by itself
    ko = " ".join([*(p.said for p in rest if p.said not in NOT_AT_ALL), f"{inflect(verb, '아')} 있다" if way == "so" else verb])
    return sure, Clause(thing, act, ko, verb, rest, mood, nobody, going=way == "going", sure=sure)


def coloured(memory: Memory, said: str) -> tuple[str, str] | None:
    """The rain or the snow that has a colour there, and the colour: 분홍색 비가."""
    for m in re.finditer(r"(?<!\S)(\S+) (비|눈)[이가은는](?!\S)", said):
        if (colour := table()["is"].get(m[1]) or before(memory, m[1])) in COLOURS:
            return {"비": "rain", "눈": "snow"}[m[2]], colour
    return None


def fallen(memory: Memory, falls: Part, given: tuple[Part, ...], verb: str) -> Thing | None:
    """What it rains there that is no rain: 초콜릿 비가 내리다, 꽃이 비처럼 내리다. A pink rain is a rain."""
    if any(p.case == "처럼" and p.called in ("비", "눈") for p in given) or falls.called not in ("비", "눈", "소나기", "폭우", "장대비", "햇빛", "햇살", "우박", "달빛", "별빛") and verb == "쏟아지다" and any(re.match(r"하늘(?:에서|에서는|로부터)?$", p.said) for p in given):  # 하늘에서 별똥별이 쏟아지다
        return falls.thing
    m = re.fullmatch(r"(\S+) 비", falls.called)
    return named(memory, m[1]) if m and m[1] not in table()["is"] and before(memory, m[1]) is None and m[1] not in table()["when"] else None


def meant(memory: Memory, part: Part, verb: str) -> Thing | None:
    """The thing, by the verb where its name has more than one meaning: 다리 that somebody crosses is a bridge."""
    word = next((w for end in CASES if part.said.endswith(end) and (w := part.said.removesuffix(end).split(" ")[-1]) in meanings()), None) if part.thing else None
    last = verb.split(" ")[-1]
    en = next((en for told_, en in meanings().get(word or "", ()) if last in told_), None)
    return replace(thing := other(memory, part.called or word, en), several=thing.several or (word or "").endswith("들") or part.thing.every, every=part.thing.every, that=part.thing.that) if en else part.thing


def fitting(memory: Memory, thing: Thing, act: str) -> Thing:
    """Of the words a Korean name stands for the one that the act is said of: who runs is a horse, not a language."""
    if len(thing.words) < 2 or " " in thing.one:
        return thing
    does_it = memory.deeds("doer", act.split(" ")[0])
    said = lambda i: does_it.get(memory.texts[i], 0.0)
    best = max(thing.words, key=lambda i: (said(i) > 2 * said(thing.words[0]) + 2, i == thing.words[0], said(i)))
    return thing if best == thing.words[0] else replace(by_word(memory, best), several=thing.several, every=thing.every, that=thing.that)


def added(act: str, rest: tuple[Part, ...], seen: bool = False) -> str | None:
    """The act with what else stands beside it, or None where that does not go with it."""
    if act.endswith(" to people") and any(p.case == "에게" for p in rest):  # 나에게 말을 걸다
        act = act.removesuffix(" to people")
    out, head = [act], act.split(" ")[0]
    for p in sorted(rest, key=lambda p: p.where == "instead of"):
        if p.how and out[-1].endswith(f" {p.how}"):  # what goes up goes up
            continue
        if p.how == "more" and seen and "더" not in p.said:  # it rained a lot
            out.append("a lot")
        elif p.thing is None:
            out.append(f"to {p.how}" if p.how == "each other" and head in SPEAKING and "each other" not in act else p.how)
        elif p.where:
            out[0] = out[0].removesuffix(" in") if p.where == "into" else out[0].removesuffix(" out") if p.where == "out of" else out[0]
            where = "onto" if p.where == "over" and (act.endswith(" up") or head in ("climb", "step", "jump")) else p.where  # 책상 위로 올라서다
            out.append(f"{where} {p.thing.the if p.where == 'out of' else p.thing.put(seen)}")
        elif p.case in ("을", "", "도"):
            if " " in act and head not in ("wake", "clean", "scare", "get", "pick", "hang", "take", "put"):
                return None
            out.insert(1, p.thing.put(seen))
        elif p.case in ("만큼", "처럼") and head == "be" and " " not in act[3:]:
            out = [f"be as {act[3:]} as {p.thing.more}"]
        elif p.case == "보다":
            hows = [w for w in out[1:] if w in ("fast", "high", "far", "loudly", "well", "hard")]
            out = [f"be {more(act[3:])} than {p.thing.more}"] if head == "be" else [*(w for w in out if w not in hows), *(f"{more(w)} than {p.thing.more}" for w in hows)]
        elif p.case in WITH:
            place = p.case == "에서" or p.case == "에" and head not in GOING
            at = p.thing.one.split(" ")[-1]
            on = at in ON_IT or not p.thing.one.endswith(IN_IT) and (head in ("sit", "stand", "lie") or act in ("be sitting", "be standing", "be lying"))
            into = "in" if p.case == "으로" and p.thing.one.endswith("direction") else "from" if p.case == "에서" and head in LEAVING else "on" if place and on else "in" if place else "to" if p.case == "으로" and head in GOING else WITH[p.case]
            into = "to" if p.case == "으로" and re.match(r"(?:be )?(?:mov|sen[dt]|thr[eo]w|push|pull|carr|br(?:ing|ought)|tak|drag|roll|blow|lean|lead|led|hurr)", act) and (at in PLACES | ON_IT | SIDES or p.thing.one.endswith(IN_IT)) else into  # 창가로 옮겨지다
            into = "on" if head == "put" and p.case == "에게" or head == "wear" and p.case == "에" else "as" if p.case == "으로" and head in AS_WHAT else into  # 잠옷으로 입다
            if (end := {"in": "to", "out": "from"}.get(out[0].split(" ")[-1])) and " " in out[0] and (into == end or p.case == "에서"):  # go in, into the room
                out[0], into = out[0].rpartition(" ")[0], {"to": "into", "from": "out of"}[end]
            if head == "rise" and place and at in ("ceiling", "sky", "surface", "roof"):  # a balloon rises to the ceiling
                into = "to"
            out.append(f"{into} {p.thing.the if place or seen and p.case != '처럼' else p.thing.more}")
        else:
            return None
    return " ".join(w for w in out if w)


def more(so: str, much: str = "") -> str:
    """Cooler, or less boring."""
    if much == "less" or so in EASED:
        return f"less {so}" if much == "less" else EASED[so]
    if so.endswith("y") and len(so) < 8 and so != "loudly":
        return so[:-1] + "ier"
    return f"more {so}" if len(so) > 6 or so in ("boring", "useful", "awake", "fun", "loudly") else so + ("r" if so.endswith("e") else "er")


def acted(memory: Memory, given: tuple[Part, ...], verb: str, way: str = "", seen: bool = False) -> tuple[float, str] | None:
    """What is done, in English, after how sure one may be: a whole phrase known by hand 3, one that is said of this very thing 2.5, one
    that takes such things 1 to 2, how something is 2, what only a dictionary tells 0."""
    how, things = tuple(p for p in given if p.thing is None), tuple(p for p in given if p.thing is not None)
    much = next((p for p in how if p.how == "more"), None)

    def out(sure: float, act: str, rest: tuple[Part, ...]) -> tuple[float, str] | None:
        said = added(act, rest, seen)
        return (sure, said) if said is not None else None

    for p in things if verb == "나다" else ():  # 초콜릿 맛이 나다
        if (m := OF_IT.fullmatch(p.said)) and (what := named(memory, m[1])) is not None:
            return out(3.5, f"{OF_ITS[m[2]]} {what.more}", tuple(q for q in (*things, *how) if q is not p and q.case != "에서"))
    if way == "so" and (so := table()["states"].get(verb)) is not None and (so or any(p.where or p.case == "에" for p in things)):  # 컵에 들어 있다: be in the cup
        return out(3.0, f"be {so}".strip(), (*things, *how))
    for p in things:  # 파란색으로 반짝이다: shine blue
        if p.case == "으로" and p.called in table()["is"] and verb not in BECOMES:
            return acted(memory, tuple(replace(q, thing=None, case="", how=table()["is"][p.called]) if q is p else q for q in given), verb, way, seen)
    done_to = next((p for p in things if p.case in ("을", "") and not p.where), None)
    if done_to is not None and verb in ("하다", "그만두다", "멈추다", "시작하다") and (does_it := activity(memory, done_to)):  # 수영을 하다, 노래를 멈추다
        return out(2.5, does_it if verb == "하다" else f"{'start' if verb == '시작하다' else 'stop'} {doing(does_it)}", (*(p for p in things if p is not done_to), *how))
    if (en := phrases().get(plain(" ".join([*(p.said for p in given), verb])))) is not None and given:
        return 3.0, en
    if any(p.case == "만큼" for p in things) and verb.endswith("지다") and (so := next((en for base in stems(verb[:-2], "아") if (en := adjective(memory, base))), None)):
        return out(2.0, f"be {so}", (*things, *how))
    chosen, alone = taken(memory, things, verb), added(phrases().get(plain(verb), ""), things, seen) or ""
    whither = chosen is not None and chosen[2].case in ("으로", "에") and chosen[0] > 1.5 and not alone.startswith(f"{chosen[1]} ")  # 바다로 이어지다 is more than 이어지다, 침대에 눕다 is no more than 눕다
    for n in range(len(things) + (not whither)):  # the longest phrase first
        if (en := phrases().get(plain(" ".join([*(p.said for p in things[n:]), verb])))) is not None and (n < len(things) or not any(p.case == "을" for p in things)):
            act, _, what = en.partition(" ")
            inside = much is not None and what and any(p.case == "을" for p in things[n:])  # read more books
            if (said := out(3.0, f"{act} {much.how} {what}" if inside else en, (*things[:n], *(p for p in how if not inside or p is not much)))) is not None:
                return said
    if chosen:
        fit, en, p, thing = chosen
        what = f"{much.how} {thing.more}" if much else thing.put(seen)
        en = "look for" if en == "find" and way == "going" else en
        return out(fit, f"{en} {what}", tuple(q for q in (*things, *how) if q is not p and q is not much))
    if verb == "있다" and done_to is None and any(p.where or p.case == "에" for p in things):
        return out(2.0, "be", (*things, *how))
    if so := adjective(memory, verb):
        return out(2.0, f"be {so}", (*things, *how)) if all(p.case in ("만큼", "보다", "처럼") or p.where for p in things) else None
    if verb.endswith("지다") and (so := next((en for base in stems(verb[:-2], "아") if (en := adjective(memory, base))), None)) is not None:
        return (2.0, f"become {so}") if not things else None
    if done_to is None and (en := undergone(memory, verb)) is not None:  # 창가로 옮겨지다
        return out(1.5, f"be {done(en)}", (*things, *how))
    told_ = rows(memory, verb, "동사")
    if told_ and done_to is None and suffered(told_[0]):  # 초대되다: be invited
        return out(1.0, f"be {told_[0]}", (*things, *how))
    if (en := next((en for en in told_ if en.split(" ")[0] in memory.ids and not suffered(en)), None)) is not None:
        if done_to is not None and " " not in en and not memory.deeds("taker", en):  # nobody disappears a window
            return None
        return out(-1.0 if verb in taking() and done_to is None else 0.0, en, (*things, *how))
    return None


def suffered(en: str) -> bool:
    """Is it the participle of a verb: heard, invited?"""
    head, _, rest = en.partition(" ")
    return (head in UNDERGONE and (not rest or DID.get(head, head) == head and head not in DID) or head.endswith("ed") and len(head) > 4 and head not in ("need", "proceed", "succeed", "exceed", "embed", "speed", "bleed", "breed"))


def taken(memory: Memory, things: tuple[Part, ...], verb: str) -> tuple[float, str, Part, Thing] | None:
    """What the verb says that is done to one of the things, and to which: how sure that is, the English act, and the thing by the word
    that goes with it."""
    best: tuple[tuple[float, int], str, Part, int] | None = None
    for p in things:
        for en, case, only, first_ in taking().get(verb, ()) if not p.where else ():
            if case != p.case and not (case == "을" and p.case in ("", "은", "도")):
                continue
            takers = memory.deeds("taker", en.split(" ")[0])
            for k, i in enumerate(p.thing.words or (-1,)):
                text = memory.texts.get(i, "")
                fit = 9.0 if text in only or text.split(" ")[-1] in only else -9.0 if only else math.log1p(takers.get(text, 0.0)) + 3 * first_
                if best is None or (fit - 0.4 * k, -k) > best[0]:
                    best = (fit - 0.4 * k, -k), en, p, i
    if best is None or best[0][0] <= -5:
        return None
    (fit, _), en, p, i = best
    same = i == -1 or i == p.thing.words[0] or " " in p.thing.one
    thing = p.thing if same else replace(by_word(memory, i), several=p.thing.several, every=p.thing.every, that=p.thing.that)
    return 2.5 if fit > 7 else 1 + min(1.0, max(0.0, fit) / 5), en, p, thing


def activity(memory: Memory, part: Part) -> str | None:
    """What one does who does this: 수영, to swim."""
    verb = (part.called or part.said.rstrip("을를") if part.case == "을" else part.said) + "하다"
    return phrases().get(plain(verb)) or next((en for en in rows(memory, verb, "동사") if en in memory.ids), None)


@lru_cache(maxsize=1 << 12)
def adjective(memory: Memory, verb: str) -> str | None:
    """How something is, by the Korean verb for it: 빨갛다 is red."""
    if verb in SIZE:
        return SIZE[verb]
    if en := next((en for en, ko in speak.told()["so_is"].items() if ko == verb), None):
        return en
    return before(memory, inflect(verb, "는" if verb.endswith(("있다", "없다")) else "은")) if verb != "되다" and rows(memory, verb, "형용사") else None


@dataclass(frozen=True)
class Heard:
    """A question as the thinker can be asked it, and the words it was asked in."""

    text: str
    own: speak.Own = speak.NONE
    begins: str | None = None  # a tale, up to where it is to go on
    left: tuple[str, ...] = ()  # what was said besides and is not understood


@lru_cache(maxsize=1 << 14)
def known(memory: Memory, word: str) -> bool:
    """Is it a noun with its particle, a word that says what something is like, or a form of a verb?"""
    return bool(cased(memory, (word,)) or named(memory, word) or before(memory, word) or any(verb_known(memory, verb) for form in FORMS for verb in stems(word, form)))


def spaced(memory: Memory, text: str) -> str:
    """With the blanks that people leave out. Beside the usual ones only what is no word as it stands is cut, and only into two that are:
    안듣는데 is 안 듣는데, 막는방법 is 막는 방법, 유럽여행을 is 유럽 여행을."""
    text = " ".join(text.split())
    after = lambda *last: lambda m: f"{m[1]} {m[2]}" if ends(m[1]) in last else m[0]
    text = re.sub(r"(?<=[가-힣] )수(?=[있없])", "수 ", text)
    text = re.sub(r"([가-힣])(수)(?= ?[있없])", after(L), text)
    text = re.sub(r"([가-힣])(때)(?=$|[ ,?.!…]|는|에|마다)", after(L), text)
    text = re.sub(r"([가-힣])((?:걸까|건가|거야|거[에예]요|거죠|거지|것일까|것인가)요?)(?=$|[ ,?.!…])", after(N, L), text)  # 안 좋은걸까
    text = re.sub(r"(?<=[아어여해져려워와러켜쳐라겨혀서떠써나])있(?=[다었어는던습을으지네나고])", " 있", text)
    text = re.sub(r"(?<=놀러)(?=[오온올왔와가간갈갔])", " ", text)  # 놀러왔어요
    text = re.sub(r"(?<![가-힣])방안(?=에(?:서|는|서는|도)?(?:[ ,.]|$))", "방 안", text)
    text = re.sub(r"(?<=[가-힣])의 ?관(?=(?:한|해서?|하여) )", "에 관", text)  # 봄의 관한 시
    text = re.sub(r"(?<=[가-힣]{2})(?=방법(?:$|[은이을를도 ?.!]))", " ", text)
    text = re.sub(r"([가-힣]+다) ?보면(?= )", lambda m: f"{inflect(m[1], '을')} 때" if verb_known(memory, m[1]) else m[0], text)  # 공부하다 보면
    text = re.sub(r"^((?:\S+ ){0,2}?\S*(?:소음|냄새|먼지|벌레|모기|습기|곰팡이|얼룩|잡초))(?:을|를)?(?: 문제)?(?:을|를)?,? 어떻게 (?:하면 )?(?:해결|없애|없앨|줄이|줄일|제거)\S*(?: (?:좋|될|수)\S*(?: 있\S*)?)?$", lambda m: f"{particle(m[1], '을')} 없애는 방법", text)  # 이웃집 소음 어떻게 해결할까: a purpose
    out = []
    for word in text.split():
        said = re.sub(r"^[^가-힣]+|[^가-힣]+$", "", word)
        cut = next(cuts(memory, said), None) if re.fullmatch("[가-힣]{2,}", said) and not known(memory, said) else None
        out.append(word.replace(said, cut, 1) if cut else word)
    return " ".join(out)


def cuts(memory: Memory, word: str) -> Iterator[str]:
    """The two words that somebody has written in one."""
    a_verb = lambda said, *forms: any(verb_known(memory, verb) for form in forms or FORMS for verb in stems(said, form))
    easy = lambda said: memory.db.execute("select 1 from ko where text = ? and pos = '명사' and level < 3", (said,)).fetchone() is not None
    for n in range(1, len(word)):
        a, b = word[:n], word[n:]
        if any(f"{particle(a, '을')} {verb}" in table()["does"] for form in FORMS for verb in stems(b, form)) or n == 1 and re.fullmatch(r"(?:냄새|소리|맛|자국|방울)(?:이|가|을|를|은|는|도|에|로)?", b) and named(memory, a):  # 숨쉴, 피냄새가
            yield f"{a} {b}"
        if a in ("안", "못", "잘", "더") and len(b) > 1 and not re.match("못[하한할했해합함]", word) and a_verb(b) or re.fullmatch(r"(?:게|거|건|걸|것|일|적|줄|점)(?:이|은|을|도)?", b) and (a == "어떤" or a_verb(a, *OF)) or b[0] in "싫쉽좋편힘" and a.endswith("기") and a_verb(a, "기") and a_verb(b):
            yield f"{a} {b}"
    for n in range(1, len(word)):  # 날아봤어, 돌려본다, 막아주는
        a, b = word[:n], word[n:]
        if (re.match("[봤봐볼본]|보[면니고았자]", b) and a_verb(b) or any(verb in ("주다", "버리다") for form in FORMS for verb in stems(b, form))) and a_verb(a, "아"):
            yield f"{a} {b}"
    for n in range(2, len(word) - 1):
        a, b = word[:n], word[n:]
        if (easy(a) or len(b) < 4 and ends(a) == N and before(memory, a) is not None) and (part := cased(memory, (b,))) is not None and len(part.called) > 1 and easy(part.called):  # 장식용 has no dragon in it
            yield f"{a} {b}"
    if m := re.fullmatch(r"(\S+)(날|밤|곳)(?:에|에는|엔|이|은|을)?", word):  # 더운날
        a, b = m[1], word[len(m[1]):]
        if len(a) > 1 and ends(a) == N and before(memory, a) is not None:
            yield f"{a} {b}"


NEXT_DOOR = re.compile(r"(?:이웃|옆|앞|윗|아랫) ?집(?:에|에서|으로|까지)(?= )")


def tidy(text: str) -> str:
    """Without what one says before one asks, and with the whole forms that people leave out: 이걸, 아침엔."""
    text = SPEAKS_UP.sub("", CALLS.sub("", " ".join(re.sub(r"[\"'“”‘’`]", "", text).split())))
    text = AS_IF.sub("", text)
    text = re.sub(r"(?<!\S)(?:내가|제가|우리가|나는|저는) (?=(?:[^\s,.?!]+ ){1,3}길에,? (?:\S+ )*?\S+[이가] )", "", text)  # 내가 집에 가는 길에 별이 떨어졌다: that is not me
    text = re.sub(r"(\S+)[이가] (비|눈)[가이] 되어 (?=내|쏟아|떨어)", lambda m: f"{m[1]} {particle(m[2], '이')} ", text)  # 물고기가 비가 되어 내렸다
    text = re.sub(r"(?<!\S)혹시 (?=왜 )", "", text)
    text = re.sub(r"(?<=[가-힣][는던] )길, (?=\S)", "길에 ", text)  # 학교에서 돌아오는 길, 상자를 발견했다
    text = re.sub(r"(?<!\S)무엇을 (?=\S+고 있(?:었|다|어)[^?]*$)", "무언가를 ", text)
    text = re.sub(r"(?<!\S)왜 (?:그런|이런|그렇게) (?:(?:이상한|신기한|엉뚱한|희한한|특이한|묘한) )?(?:행동|짓|일|말|장난)[을를]? (?:한|했을|하는|할|한 걸|했던)[^?]*\??$", "왜 그랬을까?", text)
    text = re.sub(r"(?<=[가-힣])(엔|에선)(?=[ ,])", lambda m: {"엔": "에는", "에선": "에서는"}[m[1]], text)  # 아침엔
    text = re.sub(r"(?:무언가|뭔가|무엇인가) (?=\S+한 (?!것|거|게|걸))", "", text)  # 뭔가 이상한 소리
    text = re.sub(r"(누군가|무언가|뭔가)(?= (?:(?:[^\s,.]+ ){0,2}[^\s,.]*(?:다|[어아]|요|지|네)(?:[.!]|$)|\S+[을를에] (?:\S+ ){0,2}?(?:것|거) 같))", lambda m: particle(m[1], "이"), text)  # 누군가 들어왔지
    return " ".join(SHORT.get(word, word) for word in text.split())


def next_door(text: str, en: str) -> str:
    """Who goes to 이웃집 goes to the house of the neighbor and not to the neighbor, of whom the word tells elsewhere."""
    return re.sub(r"\b(to|into|in|at|from) ((?:your|the|my) )?neighbors?\b(?!['’]s)", lambda m: f"{m[1]} {m[2] or 'the '}neighbor's house", en) if NEXT_DOOR.search(text) else en


def read(memory: Memory, kind: str, text: str) -> Heard | None:
    """What a whole question in Korean asks, or None where some part of it is not understood."""
    put_ = tidy(spaced(memory, text))
    text = counting(meantime(memory, put_))
    goal = begins = said = None
    somebody: dict[str, str] = {}
    acts: dict[str, str] = {}
    if kind == "improve":
        en, goal, said = aimed(memory, text) or (None, None, None)
        goal = with_object(memory, goal) if goal else goal
        acts = {form(en): goal for form in (str, doing, does, did)} if en else {}
    elif kind == "next":
        en, begins, somebody = begun(memory, text) or (None, None, {})
        begins = begins and begins.replace(text.rstrip("?!… ."), put_.rstrip("?!… ."), 1)
    else:
        en, said = (supposed(memory, text) if kind == "whatif" else odd(memory, text) if kind == "why" else None) or (None, None)
    if en is None:
        return None
    en = re.sub(r"\bon (the|a|my|your) (?=(?:\w+ )?(?:bus stop|station|crossing|entrance|gate)\b)", r"at \1 ", next_door(text, en))
    if said:
        so = said.act.startswith("be ") and not AT.match(said.act) and adjective(memory, said.verb)
        ko = SUDDENLY.sub("", f"{said.ko.removesuffix(said.verb)}{inflect(said.verb, '아')}지다" if so else said.ko)  # what one does who is small is to become so
        also = [said.act.replace("only ", "")] + ["lie"] * (said.act == "tell lies") + [f"{verb}{said.act[2:]}" for verb in ("live", "stand") if AT.match(said.act)]
        ko = re.sub(r"(?<=[가-힣])(에서|에게|한테|에)는(?= )", r"\1", ko)  # 성에서는 노래를 부르지 않는다, but 성에서 노래를 부르면
        acts |= {form(act): ko for act in (said.act, *also) for form in (str, doing, does, did) if said.act != "look the same"}
    return Heard(en, speak.Own(goal, called(memory, tuple(re.sub(r"[?!.,…]", " ", text).split()), en) | somebody, acts), begins)


def meantime(memory: Memory, text: str) -> str:
    """With what goes on meanwhile told by a verb: 토끼가 밭을 지키던 중 is 토끼가 밭을 지키는데, 보관 시 is 보관할 때. What somebody says of
    a thing in passing is left out, for it is not what the question is about: 내가 먹은 빵이 노래한다 is of bread that sings."""
    verb = lambda word, *forms: next((v for form in forms for v in stems(word, form) if verb_known(memory, v)), None)
    text = re.sub(r"(\S+[던는]) 중(?:에)?(?=[ ,.…])", lambda m: inflect(v, "는데") if (v := verb(m[1], "던", "는")) else m[0], text)
    text = re.sub(r"(?<!\S)([가-힣]{2,}) 시(?:에는|에|엔|에도)?(?= [가-힣])", lambda m: inflect(m[1] + "하다", "을") + " 때" if verb_known(memory, m[1] + "하다") else m[0], text)
    text = re.sub(r"(?<=[가-힣] )(아래|밑|옆|곁)(?= \S)", r"\1에", text)  # 맑은 하늘 아래 두 친구가
    text = re.sub(r"거꾸로 (?:뒤집혀|뒤집어져|되어|돼) ?있", "거꾸로 있", text)
    text = re.sub(r"(외국어|영어|한국어|일본어|중국어)로 (?:된|쓰인|적힌) ", r"\1 ", text)  # 외국어로 된 서류
    text = re.sub(r"(\S+)로 된 (?=\S)", lambda m: f"{m[1]}로 만든 " if named(memory, m[1].removesuffix("으")) is not None else m[0], text)  # 나무로 된 의자
    text = re.sub(r"(?:혼자|홀로) 남은 (\S+[은는이가])(?= )", r"\1 혼자", text)
    passing = lambda m: "" if m[1] not in NUMBERS and (v := verb(m[1], "은", "는", "던")) and v in taking() and before(memory, m[1]) is None else m[0]
    return MY_OWN.sub(passing, text)


def with_object(memory: Memory, goal: str) -> str:
    """The purpose with the particle that is left out where one asks in few words: "전등 색 바꾸다" is 전등 색을 바꾸다."""
    words = goal.split(" ")
    n = 2 if words[-1] in ("돕다", "하다") and len(words) > 2 and words[-2].endswith("게") else 1
    verb = next(iter(stems(words[-2], "게")), "") if n == 2 else words[-1]
    bare = words[-n - 1] if len(words) > n else ""
    if bare and (verb in taking() or verb in table()["aims"]) and bare[-1] not in "을를이가은는게로서히에" and bare not in table()["when"] and named(memory, bare) is not None:
        words[-n - 1] = particle(bare, "을")
    return " ".join(words)


def called(memory: Memory, words: tuple[str, ...], en: str) -> dict[str, str]:
    """What the things of a question are called in it, by their English names. Who has been told of the umbrella that was borrowed from a friend
    hears of "the umbrella" after that: what was done with a thing (빌린 우산) is not told again, what it is like (말하는 병) is. Another one of
    its kind is not the one that is told of: beside the neighbor's dog, "a dog" is any dog."""
    out: dict[str, str] = {}
    any_: dict[str, str] = {}
    for start in range(len(words)):
        for part in (cased(memory, words[start: start + n]) for n in (3, 2, 1) if start + n <= len(words) and not (n == 3 and lies_apart(memory, *words[start: start + 2]))):
            if part is None or part.thing.folk:
                continue
            ko = re.sub(r"(?<=.)(?<!아)들$", "", SMALL.sub("", ALL.sub("", part.called)))
            others = tuple(told(memory, other) for _, other in meanings().get(ko, ()))
            for thing in (part.thing, *others):
                if any(re.search(rf"\b{re.escape(w)}\b", en) for w in (thing.one, thing.more)):
                    out |= {w: out.get(w, ko) for w in (x.removeprefix("the ") for x in (thing.one, thing.more, many(thing.one)))}
                    if len(ko.split()) < len(any_.get(thing.one, f"{ko} {ko}").split()):
                        any_[thing.one] = ko
                elif " " in thing.one and (m := re.search(rf"\b{re.escape(thing.one)}\b".replace(r"\ ", "(?:['’]s)? "), en)):  # the upstairs neighbor's child
                    out |= {m[0]: ko, many(m[0]): ko}
    for one, ko in any_.items():
        if ko != (long := out[one.removeprefix("the ")]):
            done_with = any(rows(memory, verb, "동사") for verb in stems(long.split()[-1 - len(ko.split())], "은"))
            out |= dict.fromkeys((an(one), f"another {one}", *((one, many(one)) if done_with else () if re.search(rf"\b{re.escape(many(one))}\b", en) else (many(one),))), ko)
    return out


def timed(text: str) -> str | None:
    """A time that has more or less in it than it has, or that never ends, and how tall somebody is: 하루가 48시간이라면, 언제나 밤이라면."""
    times = table()["times"]
    if m := LASTS.match(text):
        n = DAYS.get(m[3]) or NUMBERS.get(m[3], m[3])
        return f"{SPANS_OF[m[1]]} had {'only ' if m[2] or m[5] and m[5].startswith(('밖에', '뿐')) else ''}{n} {SPANS[m[4]] if m[4] else 'day'}s"
    if (m := NO_END.match(text)) and (time := times.get(next(filter(None, m.groups())))):
        return f"it were always {time}"
    if m := NOW_IS.fullmatch(text):
        return f"it were {times[m[1]]}" if m[1] in times else None
    if m := TALL.match(text):
        return f"{ {'내': 'I', '나의': 'I', '제': 'I', '네': 'you', '너의': 'you'}.get(m[1], 'people')} were {NUMBERS.get(m[2], m[2])} {METRES[m[3]]} tall"
    return None


def fitted(memory: Memory, text: str) -> str | None:
    """What something is given that it does not have: 기차에 날개를 달면."""
    if m := LIVES.match(text):  # 사람이 200살까지 산다면
        who = {"내가": "I", "제가": "I", "네가": "you"}.get(m[1]) or (general(thing) if m[1] and (thing := named(memory, m[1][:-1])) is not None and not thing.folk else "people")
        return f"{who} lived to be { {'백': 100, '천': 1000}.get(m[2], m[2])}"
    if (m := FITTED.match(text)) and (what := named(memory, m[1])) and (new := named(memory, re.sub(r"[을를]$", "", m[2])) or named(memory, m[2])):
        return f"{what.more} had {new.more}"
    return None


def supposed(memory: Memory, text: str) -> tuple[str, Clause | None] | None:
    """ "What if ..." of a sentence that says "if", and the clause it tells of where that has an act of its own."""
    text = re.sub(r"^[^\s,]+, (?=만(?:약|일)에? )", "", text)  # 아가씨, 만약 …
    text = re.sub(r"^(?:만약에?|만일에?|혹시|상상해 ?보자|상상해 ?봐)[ ,.]*|(?<=\s)(?:만약에?|만일에?),? ", "", text.rstrip("?!. "))
    text = re.sub(r"^(.+?다)\? (?:그럼|그러면|그렇다면|그때는?) .*$", r"\1면", text)  # 회사원이 하늘을 난다? 그럼 회사는
    text = re.sub(r"수 있을까요?$", "수 있다면", text) if "면" not in text else text
    if time := timed(text) or fitted(memory, text):
        return f"What if {time}?", None
    text = re.sub(r"\S+(?:이|가) 아니라 |\S+지 않고 ", "", text)  # 빨간색이 아니라 파란색이라면
    text = re.sub(r"^\S*(?:철|날|때|밤|낮|봄|여름|가을|겨울)인데,? (?=\S+ )", "", text)  # 장마철인데 비가 안 온다면
    if re.match(r"(?:(?:온 )?세상의 |하늘과 땅의 |지구의 )?(?:위아래|위와 아래|아래위|상하)가 (?:서로 )?(?:뒤)?(?:바뀌|바뀐|집히|집힌)", text):
        return "What if the world were upside down?", None
    if m := re.fullmatch(r"(?:.* )?(비|눈)[가이] (?:\S+ )?(?:그치지|멈추지|멎지) (?:않|못)\S*면(?: .*)?", text):
        return f"What if it {'rained' if m[1] == '비' else 'snowed'} every day?", None
    text = re.sub(r"^(?:하루 종일|온종일|일 년 내내|1년 내내|일년 내내|매일매일) (?=(?:비|눈|밤|낮|봄|여름|가을|겨울|주말|일요일|생일|명절|크리스마스|휴일))", "언제나 ", text)
    if (m := re.match(r"(?:매일|날마다|항상|늘|언제나|평생|영원히|하루 종일) (?=.*(?:이|가|은|는) \S+면)", text)) and (so := supposed(memory, text[m.end():])) and re.search(r" were | it (?:rained|snowed)", so[0]) and not so[0].startswith("What if there"):  # 매일 하늘이 빨간색이면
        return re.sub(r" were ", " were always ", so[0], count=1) if " were " in so[0] else so[0].replace("?", " every day?"), so[1]
    text = re.sub(r"(\S+)의 (?:얼굴|모습|생김새|외모|겉모습)[이가] (?=(?:모두 |다 |전부 |완전히 )*(?:똑같|같다면))", lambda m: particle(m[1], "이") + " ", text)
    text = re.sub(r"^(?:.* )??(공짜|무료)로 (\S+?)(?:을|를)? (?:준|나눠 ?준|받는|받을 수 있|먹을 수 있|쓸 수 있|빌려 ?준)다면", lambda m: f"{particle(m[2], '이')} {m[1]}라면", text)
    text = re.sub(r"(공짜|무료)(?:가|로) (?:된|바뀐|변한|제공된)다면", r"\1라면", text)
    text = re.sub(r"([이가]) 없는 세상(?:이라면|에 산다면|이 온다면|이 된다면)", r"\1 없다면", text)
    if m := LIVES_THERE.match(text):  # 우리가 시간이 거꾸로 흐르는 세상에 살고 있다면
        text = next((f"{m[1]} {inflect(verb, end)}" for form, end in (("는", "ㄴ다면"), ("은", "다면")) for verb in stems(m[2], form) if verb_known(memory, verb) and bool(rows(memory, verb, "형용사")) == (form == "은")), text)
    if re.match(r"(?:오늘|지금|내일|올해|이번 해)[이은가]? .*(?:후|뒤|전|년대|세기)(?:이)?라면", text):  # 오늘이 100년 후라면: no time that the thinker can say
        return None
    if re.search(r"(?<!\S)눈 대신(?:에)? .*(?:쌓|내리|내린|녹|떨어)", text):  # 눈 대신 모래가 쌓인다면
        got = supposed(memory, re.sub(r"(?<!\S)눈 대신(?:에)? ", "", text))
        return None if got is None else (f"{got[0].rstrip('?')} instead of snow?", got[1])
    text = ABLE.sub(lambda m: next((f"{inflect(verb, '을')} 수 있다면" for verb in stems(m[1], "는") if verb_known(memory, verb)), m[0]), text)  # 하늘을 나는 능력을 갖게 된다면
    if m := WORLD.match(text):  # 모래가 내리는 세상
        text = next((f"{m[1]} {inflect(verb, end)}" for form, end in (("는", "ㄴ다면"), ("은", "다면")) for verb in stems(m[2], form) if verb in ("있다", "없다") or verb_known(memory, verb) and bool(rows(memory, verb, "형용사")) is (form == "은")), text)
    text = re.sub(r"(\S+)의 (?:키|몸|크기|몸집)[이가] (?=.*(?:크|커|작|만 ?하|만 ?해))", lambda m: particle(m[1], "이") + " ", text)
    words = tuple(text.split())
    for n in range(len(words), 0, -1):
        if words[n - 1].rstrip(",").endswith("면") and (got := whether(memory, (*words[: n - 1], words[n - 1].rstrip(",")))):
            return f"What if {got[0]}?", got[1]
    end = next((k for k, w in enumerate(words, 1) if re.search("면,?$", w)), 0)
    for n, word in enumerate(words[: max(0, end - 2)], 1):  # 방에 들어가서 모든 물건이 거꾸로 되어 있다면: whom it is about is told only then
        if re.search(r"(?:[가-힣]서|고|며|데|니|지만),?$", word) and re.search(r"(?:^| )\S+[이가은는] ", " ".join(words[n:end])) and (got := whether(memory, (*words[n: end - 1], words[end - 1].rstrip(",")))):
            return f"What if {got[0]}?", got[1]
    for n, word in enumerate(words[:-1], 1):  # 하늘에 길이 생겨서 걸어 다닌다면: that there is a way there comes first
        if topic(memory, words[n: next((k for k, w in enumerate(words) if k >= n and re.search("면,?$", w)), len(words))]) is not None:  # the point is what is not understood
            continue
        for form in ("아서", "고", "아", "면서"):
            for verb in stems(word.rstrip(","), form) if n > 1 else ():
                if (got := whether(memory, (*words[: n - 1], inflect(verb, "ㄴ다면") if not rows(memory, verb, "형용사") else inflect(verb, "다면")))):
                    return f"What if {got[0]}?", got[1]
    return None


def general(thing: Thing | None) -> str:
    """Whom it goes for: what if I could fly is asked of anybody."""
    return "people" if thing is None or thing.one in SELVES else thing.more


def somebody_else(who: Thing, what: Thing | None) -> str | None:
    """I may be a king alone, and not everybody with me. The moon is one balloon."""
    if what is None or what.one == what.more or what.lone or not (who.one in SELVES or who.lone):
        return None
    return f"{who.more if who.lone else 'you' if who.one == 'you' else 'I'} were {an(what.one)}"


def elsewhere(memory: Memory, said: str) -> str | None:
    """Two change places, a thing is where it never is or grows on trees, time runs backwards, something comes true."""
    def thing(words: str) -> str | None:
        it = named(memory, words)
        return None if it is None else "I" if it.one in ("I", "me") else general(it)

    if BACKWARDS.fullmatch(said):
        return "time ran backwards"
    if m := TRADED.fullmatch(said):
        for a, b in ((m[1], m[2]), *(((m[3], m[4]),) if m[3] else ())):
            if a and b and (x := thing(a)) and (y := thing(b)):
                return f"{y} and {x} changed places" if x == "I" else f"{x} and {y} changed places"
        return None
    if m := COMES_TRUE.fullmatch(said):
        return f"{table()['true'][m[1].split(' ')[-1]]} came true" if m[1].split(" ")[-1] in table()["true"] else None
    if (m := ON_TREES.fullmatch(said)) and (x := thing(m[1] or m[2])):
        return f"{x} grew on trees"
    if m := SOMEWHERE.fullmatch(said):
        what, where = (m[1], m[2]) if m[1] else (m[4], m[3])
        if (x := thing(what)) and x not in ("somebody",):
            return f"{x} {'lived' if x == 'people' else 'were'} {table()['places'][where]}"
    return None


def whether(memory: Memory, words: tuple[str, ...]) -> tuple[str, Clause | None] | None:
    """What would be so, in English, by the last verb of the clause."""
    if (moved := elsewhere(memory, " ".join(words))) is not None:
        return moved, None
    if found := next((en for ending in IF for verb in stems(words[-1], ending) if f"{words[-2] if len(words) > 1 else ''} {verb}" not in table()["alone"] and (en := there(memory, words[:-1], verb))), None):
        return found, None
    if (size := re.fullmatch(r"(.+) (\S+)만 ?(?:하|해지|해진|했)다면", " ".join(words))) and (given := first(memory, tuple(size[1].split()))) and given[0].thing and (like := named(memory, size[2])):
        return f"{general(given[0].thing)} were the size of {like.one if like.lone else like.more}", None
    if (isnt := IS_NOT.fullmatch(" ".join(words))) and (so := table()["is"].get(isnt[2])) and (given := first(memory, tuple(isnt[1].split()))) and given[0].thing:
        return f"{general(given[0].thing)} were not {so}", None
    if (has := HAS_MANY.fullmatch(" ".join(words))) and (who := named(memory, has[1])) and (what := named(memory, has[2])):
        return f"{general(who)} had {NUMBERS.get(has[3], has[3])} {many(what.one)}", None
    last = re.fullmatch(r"(.+?)(?:이?라면|이면|이?었다면|였다면)", words[-1])
    if last and len(words) > 1 and re.search("[^을를][을를]$", words[-2]) and verb_known(memory, f"{last[1]}이다"):  # 우유를 먹이면
        last = None
    if last and (many_ := counted(memory, words, last[1])):
        return f"there were {many_}", None
    if last and len(words) > 2 and (both := f"{words[-2]} {last[1]}") in table()["who"] and (given := tuple(p for p in first(memory, words[:-2]) if p.thing)):  # 내가 투명 인간이라면
        return somebody_else(given[0].thing, thing := named(memory, both)) or f"{general(given[0].thing)} were {thing.more}", None
    if last and (given := tuple(p for p in first(memory, words[:-1]) if p.thing)):
        so_called = last[1] + "이" if words[-1].startswith(last[1] + "이") and last[1] + "이" in nouns(memory) else last[1]  # 고양이라면: a cat, and not 고양
        thing = named(memory, so_called) if so_called not in table()["is"] else None
        if table()["is"].get(last[1]) == "free":  # 모든 것이 공짜라면
            return "nobody had to pay" + (f" for {general(given[0].thing)}" if given[0].thing.one not in ("thing", "it", "everything", "goods") else ""), None
        if (what := table()["is"].get(so_called) or thing and thing.more) is not None:
            return somebody_else(given[0].thing, thing) or f"{general(given[0].thing)} were {what}", None
    if (said := clause(memory, words, IF)) is None:
        return None
    for p in said.parts:  # 티셔츠를 입고 수영장에 가면: in shirts, for it is not about one of them
        if p.how and (m := CARRIED.fullmatch(p.said)) and (thing := cased(memory, tuple(m[1].split(" ")))) is not None and p.how in said.act:
            said = replace(said, act=said.act.replace(p.how, f"{p.how.split(' ')[0]} {thing.thing.more}", 1))
    if said.nobody and not said.mood or said.mood == "never":  # who never gets old stays young, and that can be thought through
        instead = f"no more {said.who.more}" if said.act in ("be invented", "exist", "be born") and said.who else table()["never"].get(said.act)
        if instead and instead.startswith("no more ") and said.act.startswith("go to ") and said.who and not said.who.folk and said.who.one not in PUPILS:
            instead = "stay at home"
        if instead and instead.startswith("no more "):
            return f"there were {instead}", None
        if instead:
            said = replace(said, act=instead, ko=said.ko.removesuffix(said.verb) + inflect(said.verb, "지 않다"), verb=inflect(said.verb, "지 않다"), mood="", nobody=False)
    return would(said), said


def counting(text: str) -> str:
    """With what is counted before the number and the particle after it: "사과를 두 개 먹었다" is "사과 두 개를 먹었다"."""
    text = re.sub(r"(\S+(?:님|객|사람|생|자|인|원)) (\S+) 분(?=[이은을께도만 ])", r"\1 \2 명", text)  # 손님 두 분이
    text = re.sub(r"([가-힣]{2,}) 하나([가는를도로])(?=\s)", lambda m: particle(m[1], PAIRS.get(m[2], "도")) if m[2] in PAIRS else m[1] + m[2], text)  # 꽃병 하나가

    text = re.sub(rf"(?<!\S)(\S+?)([을를이가]) 여러 (?:{'|'.join(UNITS)})(?:[을를이가]|씩)?(?= )", r"여러 \1\2", text)  # 서류를 여러 장 출력하는
    text = COUNTED_FIRST.sub(lambda m: f"{m[3]} {m[1]} {particle(m[2], PAIRS[m[4]])} ", text)  # 열 마리 고양이가

    def so_many(m: re.Match) -> str:
        what, after, n, unit, end = m.groups()
        if after and end in PAIRS:  # 고양이 한 마리가: there the noun has no particle of its own
            what, after = what + after, None
        case = PAIRS.get(end) or PAIRS.get(after)
        if after and particle(what, PAIRS[after]) != what + after or f"{n}{unit}" in ("천장", "만개") and f"{n}{unit}" in m[0]:  # 교실 천장이: a ceiling
            return m[0]
        if n == "한" and case:  # 토끼 한 마리가: the rabbit
            return particle(what, case)
        return f"{what} {n} {particle(unit, case)}" if case else f"{what} {n} {unit}{end or ''}"

    return SO_MANY.sub(so_many, text)


def counted(memory: Memory, words: tuple[str, ...], unit: str) -> str | None:
    """So many of them: 달이 두 개라면 is of two moons."""
    if len(words) < 3 or words[-2] not in NUMBERS or unit not in UNITS:
        return None
    given = first(memory, words[:-2])
    return f"{NUMBERS[words[-2]]} {many(given[0].thing.one.removeprefix('the '))}" if given and given[0].thing else None


def would(said: Clause) -> str:
    """The clause as it stands after "what if"."""
    who, act = general(said.who), said.act.replace("by itself", "by themselves") if said.who and general(said.who) != said.who.one else said.act
    if act == "stop" and not said.mood and not said.nobody and who != "time":  # cars that stop for good
        return f"{who} could not move"
    if AT.match(act) and not said.mood and not said.nobody:  # houses that are on clouds
        return f"{who} {'lived' if who == 'people' else 'stood'}{act[2:]}"
    so = act.partition(" ")[2] if act.startswith(("be ", "become ")) else None
    if said.nobody or (said.who is None or said.who.folk) and said.mood in ("cannot", "never", "need not"):
        return f"nobody {did(act)}" if said.mood in ("", "never") else f"nobody {'had to' if said.mood == 'need not' else 'could'} {act}"
    if act in GROWN and not said.mood:
        so = GROWN[act]
    if so is not None and said.mood in ("", "never", "can"):
        so = more(so) if any(p.said in ("더", "훨씬", "훨씬 더") for p in said.parts) and " " not in so and more(so) != so else so
        return f"{who} were {'not ' if said.mood == 'never' else ''}{so}"
    return {
        "cannot": f"{who} could not {act}", "never": f"{who} never {did(act)}", "need not": f"{who} did not have to {act}", "stop": f"{who} stopped {doing(act)}",
        "start": f"{who} started {doing(act)}", "can": f"{who} could {act}", "must": f"{who} had to {act}", "want": f"{who} wanted to {act}", "only": f"{who} only {did(act)}",
    }.get(said.mood, f"{who} {did(act)}")


def changes(words: tuple[str, ...], verb: str) -> str | None:
    """Which side of a thing changes: its color of 색이 변하다."""
    return CHANGES.get(re.sub(r"[이가도]$", "", words[-1])) if words and verb in ("변하다", "바뀌다") else None


def there(memory: Memory, words: tuple[str, ...], verb: str) -> str | None:
    """What would be there or not, be had, fall from the sky, be made of something or become it."""
    if words[-1:] in (("가지고",), ("갖고",)) and verb == "있다":
        words, verb = words[:-1], "가지다"
    elif verb in ("있다", "없다") and words[-1:] and words[-1] in ("달려", "매달려", "붙어", "나", "자라", "돋아", "들어"):
        words = words[:-1]
    if verb in FALLS and "하늘에서" in words[1:]:  # 팝콘이 하늘에서 내리면
        words = ("하늘에서", *(w for w in words if w != "하늘에서"))
    after = next((n + len(k) for n in range(min(3, len(words))) for k in (("하늘에서",), ("비처럼",), ("비", "대신"), ("눈", "대신")) if words[n: n + len(k)] == k and all(w.endswith(("마다", "에", "에는", "날", "매해", "매년", "매일")) for w in words[:n])), None)
    if verb in FALLS and (pink := coloured(memory, " ".join(words))):  # 분홍색 비가 내린다면
        return f"the {pink[0]} were {pink[1]}"
    if verb in FALLS and after is not None:
        given = first(memory, words[after:])
        falls = next((p for p in given if p.case == "이"), None)
        what = (falls and fallen(memory, falls, given, verb)) or (given[-1].thing if given else None)
        return f"it rained {what.more}" if what else None
    if (its := changes(words, verb)) and (whose := next((p.thing for p in first(memory, words[:-1]) if p.thing and p.case in ("이", "은")), None)):
        return f"{general(whose)} changed {its}"
    half = words[-1:] in (("반으로",), ("절반으로",)) and verb in HALVED
    made = tuple(w for w in words if w not in ("만들어져", "되어", "이루어져", "돼"))
    given = first(memory, words[:-1] if half else made)
    things = [p for p in given if p.thing]
    is_ = next((p.thing for p in things if p.case in ("이", "은")), None)
    if half:
        return (f"{is_.more} were cut in half" if is_.one == is_.more or is_.lone else f"there were only half as many {is_.more}") if is_ else None
    if is_ is not None and verb in GONE and len(things) == 1 and any(p.said in ("아무도", "아무에게도", "누구에게도", "누구도") for p in given):  # 아무도 이름이 없다면
        return f"people had no {is_.more}"
    if is_ is None or any(p.how and verb not in BECOMES or p.thing is None and p.said in ("안", "못", "아무도") for p in given):
        return None
    if verb == "나다" and any(OF_IT.fullmatch(p.said) for p in things):
        return None
    if verb in (*BECOMES, "물들다") and len(things) == 1 and (so := next((en for p in given if p.said.endswith("게") for base in stems(p.said, "게") if (en := adjective(memory, base))), None)):  # 하늘이 빨갛게 변한다면
        return f"{general(is_)} were {so}"
    where = next((p.thing for p in things if p.case in ("에", "에게", "에게서", "에서") or p.case == "은" and p.thing is not is_), None)
    got = next((p.thing for p in things if p.case == "이"), None)
    if verb in GONE and len(things) == 1:
        return f"there were no {is_.one.removeprefix('the ')}" if is_.lone else f"there were no more {is_.more}"
    if verb in GONE and len(things) == 2 and where and got and verb in ("없다", "없어지다"):
        so = next((table()["is"].get(re.sub(r"[이가도]$", "", p.said)) for p in things if p.thing is got), None)  # 줄무늬가 없다면: not striped
        return f"{general(where)} were not {so}" if so else f"{general(where)} had no {got.more}"
    if verb in HAS and len(things) == 2 and where and got:
        return f"{general(where)} had {got.more}"
    if verb in HAS and len(things) == 1 and verb == "있다":
        return f"there were {is_.more}"
    if verb in OWNS and (what := next((p.thing for p in things if p.case == "을"), None)):
        return f"{general(is_)} had {what.more}"
    of = next((p.thing for p in things if p.case == "으로"), None)
    if of is not None and len(things) == 2 and (verb in ("만들어지다", "이루어지다", "만들다") or len(made) < len(words) and verb == "있다"):
        return f"{general(is_)} were made of {of.one}"
    into = next((p.thing for p in reversed(things) if p.case in ("이", "으로", "처럼") and p.thing is not is_), None)
    if verb in BECOMES and into is not None and len(things) == 2:
        mass = bool(into.words) and countable(memory, into.words[0]) == "mass"
        return f"{general(is_)} were made of {into.one}" if mass else somebody_else(is_, into) or f"{general(is_)} were {into.more}"
    return None


def odd(memory: Memory, text: str) -> tuple[str, Clause | None] | None:
    """What is odd, told in English, and the clause that tells of it: "강이 왜 빨갛게 변했을까?" is "The river turned red."."""
    text = GONE_TO.sub(r"\1 사라졌다", text)
    told_ = [said for said in clauses(text) if not ASIDE.match(said) and not STRANGE.fullmatch(said)]
    for loose in (False, True):
        for said in told_:
            if got := happened(memory, said, loose) or followed(memory, text, said):
                return got[0][:1].upper() + got[0][1:] + ".", got[1]
    for said in told_:  # who it is about, and what is told last of them
        words = said.split(" ")
        for n in range(1, len(words) - 1):
            if re.search(r"(?:에|에서|때|날|데|서|고|며|면서|자|니|로|부터|동안|[는은던])$", words[n - 1]) and (got := happened(memory, " ".join(words[n:]), False) or followed(memory, said, " ".join(words[n:]))):
                return got[0][:1].upper() + got[0][1:] + ".", got[1]
    for said in told_:
        if got := unnamed(memory, text, tuple(said.split(" "))):
            return got[0][:1].upper() + got[0][1:] + ".", got[1]
    for said in clauses(text):  # 노래방에서 이상한 일이 일어났다
        if m := STRANGE.fullmatch(said):
            given = [p for p in first(memory, tuple(m[1].split(" ")), True) if p.thing and p.case in ("에서", "에")] if m[1] else []
            return " ".join(["Something strange happened", *(f"{'on' if p.thing.one.split(' ')[-1] in ON_IT else 'in'} {p.thing.the}" for p in given[-1:])]) + ".", None
    return None


def unnamed(memory: Memory, text: str, words: tuple[str, ...]) -> tuple[str, Clause | None] | None:
    """What is told without a word on whom it is told of. How somebody feels is told of oneself (공부할 때 너무 졸려요), and who is asked
    why something was done has done it: 처음에 왜 거짓말을 했나요?"""
    if len(words) < 2 or (said := clause(memory, words, SAID, seen=True)) is None or said.who is not None or said.nobody or said.sure < 2:
        return None
    who = "I" if said.verb in FELT else "you" if WHY.search(text) and re.search(r"(?:나요|니|셨어요|습니까|[ㅆ]어요?)\?*$".replace("[ㅆ]", "[" + "".join(chr(code) for code in range(0xAC00 + SS, 0xD7A4, 28)) + "]"), text) else None
    if who is None:
        return None
    told_ = replace(said, who=Thing(who, who))
    return witnessed(memory, words, told_), told_


def followed(memory: Memory, text: str, said: str) -> tuple[str, Clause | None] | None:
    """What happened to whom the words before it are about: 인형이 책상 위에 있었는데, 오늘은 창가로 옮겨져 있었어."""
    ahead, found, _ = text.partition(said)
    if not found or not ahead or topic(memory, tuple(said.split(" "))) is not None:
        return None
    it = topic(memory, tuple(re.sub(r"[,.?!]", " ", ahead).split()))
    return happened(memory, f"{particle(it.called, '이')} {said}", False) if it is not None and it.thing is not None else None


def clauses(text: str) -> list[str]:
    """The parts of a text that may tell what is asked about, the likeliest first: what is said last before the question, and in a longer
    sentence what comes after its comma."""
    out: list[str] = []
    for sentence in reversed(re.split(r"(?<=[.?!])\s+", text)):
        sentence = PUZZLED.sub("", REQUEST.sub("", sentence.rstrip("?!. ")))
        m = WHY.search(sentence)
        ahead, after = (sentence[: m.start()].strip(), sentence[m.end():].strip()) if m else ("", sentence)
        for half in (after, ahead) if ahead and LEADS.search(ahead) else (f"{ahead} {after}",):
            half = " ".join(half.strip(" ,").split())
            last = re.split(r", ?", half)[-1]
            rest = re.search(r"(?:는데|은데|데|더니|니까|다가|면서|자마자|지만) (\S+ .+)$", last)
            then = WENT.fullmatch(last)
            out += [x for x in (last, then and then[1] + "다", rest and rest[1], half.replace(",", "")) if x and " " in x]
    return list(dict.fromkeys(out))


def happened(memory: Memory, said: str, loose: bool) -> tuple[str, Clause | None] | None:
    """What a clause tells that somebody asks the reason of: 문이 저절로 열리는 일이 있었다, 문이 저절로 열린 까닭, 문이 저절로 열린 걸까."""
    if (m := HAPPENED.fullmatch(said)) and (got := stated(memory, tuple(m[1].split(" ")), (*OF, "았던"), loose, over=re.search(r"[ㅆ]|있었|났|겼|졌", said[m.end(1):]) is not None)):
        return got
    if got := noticed(memory, tuple(said.split(" ")), loose):  # 하늘에서 별들이 노래하는 소리를 들었어
        return witnessed(memory, got[2][:-1], got[3]), got[3]
    short = AFTER_ALL.sub("", said)
    return stated(memory, tuple(short.split(" ")), (*OF, "았던") if short != said else SAID, loose)


def noticed(memory: Memory, words: tuple[str, ...], loose: bool = False) -> tuple[tuple[str, ...], str, tuple[str, ...], Clause] | None:
    """What somebody saw or heard happen: who, in the words of the text, whether it was seen or heard, and what happened."""
    if not (m := NOTICED.fullmatch(SEEMED.sub("것을 느꼈다", " ".join(words)))):
        return None
    told_, how = tuple(m[1].split(" ")), "heard" if m[3][0] in "듣들" else "saw" if m[3][0] in "보봤목지" else "noticed"
    subjects = [n for n, w in enumerate(told_, 1) if w.endswith(("이", "가", "은", "는")) and n < len(told_) and ((part := cased(memory, (w,))) is not None and part.case in ("이", "은") or whose((w,)) is not None)]
    for n in (*(k for k in subjects[:1] if len(subjects) > 1), 0):  # 민수는 문득 낯선 남자가 말을 걸어오는 걸 느꼈다
        got = clause(memory, told_[n:], ("는", "은", "던"), seen=True, loose=loose)
        if got is not None and got.who is not None and not got.mood:
            return told_[:n], how, told_[n:], replace(got, before=True, going=told_[-1].endswith(("는", "던")) and not got.act.startswith("be "))
    return None


def one_of(memory: Memory, thing: Thing) -> str:
    """ "a frog", "frogs", "water"."""
    return thing.more if thing.several or not thing.words or countable(memory, thing.words[0]) != "one" else an(thing.one)


def turned(memory: Memory, words: tuple[str, ...], verb: str, loose: bool = False) -> tuple[Thing, str] | None:
    """What has become otherwise or got something: 빨갛게 변하다, 개구리로 변하다, 구멍이 생기다."""
    if (its := changes(words, verb)) and (x := next((p.thing for p in undone(memory, words[:-1], loose) if p.case in ("이", "은")), None)):
        return x, f"change {its}"
    if verb in (*BECOMES, "물들다") and words:
        so = table()["is"].get(re.sub(r"(?:으로|로|이|가)$", "", words[-1])) or next((en for form in ("게", "아") for base in stems(words[-1], form) if (en := adjective(memory, base))), None)
        given = undone(memory, words[:-1] if so else words, loose)
        x = next((p.thing for p in given if p.case in ("이", "은")), None)
        if x is not None and so is not None:
            return x, f"turn {so}"
        into = next((p.thing for p in reversed(given) if p.case in ("으로", "이") and p.thing is not x), None)
        return (x, f"turn into {one_of(memory, replace(into, several=x.several))}") if x and into else None
    if verb == "보이다" and len(words) > 1 and (so := table()["is"].get(re.sub(r"(?:으로|로)$", "", words[-1])) or next((en for base in stems(words[-1], "게") if (en := adjective(memory, base))), None)):
        x = next((p.thing for p in undone(memory, words[:-1], loose) if p.case in ("이", "은")), None)
        return (x, f"look {so}") if x is not None else None
    if verb in ("생기다", "나다", "뚫리다", "있다") and (given := first(memory, words, loose)):
        where, what = next((p.thing for p in given if p.case in ("에", "에게", "은", "에서")), None), next((p.thing for p in given if p.case == "이"), None)
        if where is not None and what is not None and len([p for p in given if p.thing]) == 2:
            body = where.words and memory.cat[where.words[0]] == BODY
            if verb == "나다" and body and any(p.thing is where and p.case == "에서" for p in given):  # 코에서 연기가 나다
                return what, f"come out of {where.the}"
            return Thing("there", "there", several=what.several or what.one == what.more and what.one.endswith("s")), f"be {one_of(memory, what)} {'on' if body or where.one.split(' ')[-1] in ON_IT else 'in'} {where.the}"
    if verb in ("없다", "안 보이다") and (given := first(memory, words, loose)):
        where, what = next((p.thing for p in given if p.case in ("에", "에게", "에서")), None), next((p.thing for p in given if p.case == "이"), None)
        if where is not None and what is None and any(p.said in ("아무도", "아무것도") for p in given):
            return where, "be empty"
        if where is not None and what is not None and len([p for p in given if p.thing]) == 2:
            return Thing("there", "there"), f"be no {what.more} {'on' if where.one.split(' ')[-1] in ON_IT else 'in'} {where.the}"
        it = next((p.thing for p in given if p.case == "은"), None)
        if verb == "없다" and it is not None and what is not None and not it.folk and len([p for p in given if p.thing]) == 2:  # 도마뱀은 발가락이 없다
            return it, f"have no {what.more}"
    return None


def stated(memory: Memory, words: tuple[str, ...], endings: tuple[str, ...] = SAID, loose: bool = False, over: bool = False) -> tuple[str, Clause | None] | None:
    """What is so, told as somebody would who has seen it, and the clause it was told in where that has an act of its own."""
    if (last := IS.fullmatch(words[-1])) and (many_ := counted(memory, words, last[1])):
        return f"there are {many_}", None
    if last and (given := tuple(p for p in first(memory, words[:-1], loose) if p.thing)):
        who = given[0].thing
        if (what := table()["is"].get(last[1])) is not None:
            return f"{whose(words) or who.the} {'are' if who.several or who.every or who.folk else 'is'} {what}", None
    for ending in endings:
        for verb in stems(words[-1], ending):
            if got := turned(memory, words[:-1], verb, loose):
                if got[0].one == "there":
                    return f"there {'are' if got[0].several or got[1].startswith('be no ') else 'is'} {got[1][3:]}", None
                now = "is empty" if got[1] == "be empty" else got[1].replace("have", "have" if got[0].several or got[0].every else "has", 1) if got[1].startswith("have no ") else did(got[1])
                return f"{(whose(words) or got[0].the)} {now}", None
    if (said := clause(memory, words, endings, seen=True, loose=loose)) is None or not said.nobody and said.who is None:
        return None
    if endings[:4] == OF and not said.act.startswith("be ") and (over or any(said.verb.split(" ")[-1] in stems(words[-1], form) for form in ("은", "던", "았던"))):  # 숨긴 걸까: that is done
        said = replace(said, before=True)
    if not said.before and not said.going and not said.act.startswith("be "):  # what goes on every day is not about one box
        said = clause(memory, words, endings, loose=loose) or said
    return witnessed(memory, words, said), said


def witnessed(memory: Memory, words: tuple[str, ...], said: Clause) -> str:
    """The clause as a sentence of its own."""
    who, act = said.who, said.act
    if said.nobody:
        return f"nobody can {act}" if said.mood == "cannot" else f"nobody {did(act) if said.before else does(act)}"
    now = not said.before and not said.going and not act.startswith("be ")
    person = bool(who.words) and memory.cat[who.words[0]] == PERSON
    several = not who.lone and (who.several or who.one == who.more and who.one.endswith("s") and who.one != "news" or who.every or who.folk or said.verb in FALLS and bool(who.words) and countable(memory, who.words[0]) == "one" or now and not person and bool(who.words) and countable(memory, who.words[0]) != "mass")
    subject = whose(words) or replace(who, several=several).the
    act = act.replace("by itself", "by themselves") if several else act
    several = several or subject in ("I", "you", "we", "they")  # as far as the verb goes
    is_ = ("was" if subject == "I" or not several else "were") if said.before else "am" if subject == "I" else "are" if several else "is"
    if act.startswith("be "):
        return f"{subject} {is_} {'not ' if said.mood == 'never' else ''}{act[3:]}"
    if said.going and not said.mood:
        return f"{subject} {is_} {doing(act)}"
    return {
        "cannot": f"{subject} cannot {act}", "never": f"{subject} never {did(act) if said.before else act if several else does(act)}", "stop": f"{subject} stopped {doing(act)}",
        "start": f"{subject} started {doing(act)}", "can": f"{subject} can {act}", "must": f"{subject} {'have' if several else 'has'} to {act}",
    }.get(said.mood, f"{subject} {did(act) if said.before else act if several else does(act)}")


def aimed(memory: Memory, text: str) -> tuple[str, str, Clause | None] | None:
    """The purpose in English and in the Korean words it was asked in: "공원의 쓰레기를 줄이는 방법" is "reduce the litter in the park". Where
    somebody is to do something, that, too. What is told before the question only says why it is asked, and counts where the question
    alone says too little."""
    text = re.sub(r"([가-힣]+는|[가-힣]+) 시간이 (?=(?:(?:너무|정말|자꾸) )*(?:오래|많이|너무) 걸)", lambda m: f"{m[1]} 데 시간이 " if m[1].endswith("는") else f"{m[1]}하는 데 시간이 " if verb_known(memory, m[1] + "하다") else m[0], text)  # 충전 시간이 오래 걸려요
    if (m := TAKES_LONG.search(text)) and (verb := next((v for form in ("을", "는") for v in stems(m[2], form) if verb_known(memory, v)), None)) \
            and (got := purpose(memory, tuple(f"{m[1]}더 빨리 {inflect(verb, '는')}".split()), ("는",))):  # 서류를 번역할 때 시간이 너무 오래 걸려요
        return got
    text = re.sub(r"(?<![가-힣])더 잘 (?=\S+지 않)", "", text)  # 더 잘 깨지지 않게: it is to break less easily, and nobody hurts it better
    text = MADE_SO.sub(lambda m: f"{m[1]} {'만들' if m[2].endswith(('칠', '꿀', '할')) else '만드는'} ", text)  # 더 조용하게 고칠 방법: it is to be quieter, and not mended without a noise
    if (m := PROBLEM.fullmatch(text.rstrip("?!. "))) and (got := next((got for said in dict.fromkeys((re.split(r"[ㄹ을]? ?때(?:마다|에|는|엔)? ", m[1])[-1] if WHENEVER.match(m[1]) else m[1], m[1], re.split(r"[,.!?] ", m[1])[-1])) if (got := spared(memory, tuple(said.split()), True) or m[1].endswith("는") and complained(memory, f"{said} 게 힘든데 더 쉽게 하는 방법"))), None)):
        return got  # 냄새가 잘 빠지지 않는 문제, 어떻게 해결하면 좋을까?
    if (m := HARD_TO.search(text)) and (got := complained(memory, f"{m[1]} 힘든데 더 쉽게 하는 방법")):  # 클럽에 들어가기 어려운 문제, 어떻게 해결할까?
        return got
    if (m := ITS_TROUBLE.fullmatch(text.rstrip("?!. "))) and named(memory, m[1]) is not None and (got := sought(memory, f"{particle(m[1], '을')} {m[2]}")) and not of_nothing(got):  # 지하철 손잡이의 오염 문제, 어떻게 더 깨끗하게 유지할 수 있을까?
        return got
    if (m := THIS_TROUBLE.fullmatch(text)) and (got := (it := TOILSOME.fullmatch(re.split(r"[.!?] ", m[1])[-1].rstrip(".!? "))) and complained(memory, f"{it[1]} 게 힘든데 더 쉽게 하는 방법") or complained(memory, f"{m[1].rstrip('.!? ')} 어떻게 하면 좋을까")):  # 서류를 여러 장 출력하는 일이 불편해요. 이 문제를 어떻게 해결할 수 있을까요?
        return got
    if (m := A_WORK.search(text)) and named(memory, m[1]) is not None and verb_known(memory, f"{m[2]}하다") and f"{m[2]}하다" in taking():  # 사진 앨범 정리, 더 쉽게 할 수 있는 방법
        text = f"{text[: m.start()]}{particle(m[1], '을')} {m[3]} {m[2]}하는 방법"
    if (m := WORN_OUT.search(text)) and named(memory, m[1]) is not None:  # 배터리가 너무 빨리 닳아요. 어떻게 하면 더 오래 쓸 수 있을까요?
        return f"make {named(memory, m[1]).more} last longer", f"{particle(m[1], '이')} 더 오래 가게 하다", None
    if (m := EASY_TO_USE.search(text)) and (thing := named(memory, m[1])) is not None and not thing.folk:  # 오래된 리모컨, 어떻게 하면 더 편하게 쓸 수 있을까요?
        return f"make {thing.more} easier to use", f"{particle(m[1], '을')} 더 쓰기 {m[2]} 만들다", None
    text = LET_US_MAKE.sub(r"\1", text)  # 오이를 쉽게 자를 수 있는 안전한 도구를 만들어보는 건 어떨까요?
    if got := complained(memory, text):
        return got
    if (m := SO_THAT.fullmatch(text.rstrip("?!. "))) and (got := purpose(memory, tuple(m[1].split()), ("게", "도록"))):  # 비누를 더 오래 쓸 수 있게, ... 방법을 찾아보자
        return got
    text = N_WAY.sub(lambda m: f"{'더 잘 ' if (m[1] or '').startswith('더 ') else ''}{m[2]}하는 {m[3]}" if verb_known(memory, m[2] + "하다") else m[0], text)  # 더 좋은 연결 방법
    text = WELL_DONE.sub(lambda m: f"{particle(m[1], '을')} 더 잘 {m[2]}하" if verb_known(memory, m[2] + "하다") and named(memory, m[1]) else m[0], text)  # 옷장 정리 잘하는 법
    for part in asking(text):
        if (got := sought(memory, part)) and not re.fullmatch(r"(?:get rid of|solve|reduce|stop) (?:the |these )?(?:problems?|troubles?|things|situations?)", got[0]):  # to solve this problem: which?
            return next((it for one in asking(text)[1:] if (it := about(memory, text, one, ("이", "을")))), got) if of_nobody(got) or of_nothing(got) else got
    if (m := TOPIC_FIRST.fullmatch(text.rstrip("?!. "))) and named(memory, m[1]) and (got := sought(memory, f"{particle(m[1], '을')} {m[2]}")):  # 낡은 냉장고, 더 조용하게 고칠 방법이 있을까?
        return got
    if (m := OF_WHAT.fullmatch(text.rstrip("?!. "))) and (got := done_to(memory, m[1].split(), m[2].removesuffix("하는") + "하는 방법")):
        return got
    for part in asking(text)[1:]:  # what is to be done with what has been spoken of before: 컵이 자꾸 넘어지는데, 더 잘 세울 방법
        if got := about(memory, text, part, ("을",)):
            return got
    for sentence in re.split(r"(?<=[.?!])\s+", text):  # 양말이 자꾸 벗겨지는 게 불편해요
        if (m := BOTHERS.search(sentence.rstrip("?!. "))) and (got := spared(memory, tuple(m[1].split()))):
            return got
    return None


def done_to(memory: Memory, what: list[str], how: str) -> tuple[str, str, Clause | None] | None:
    """The purpose where what it is done to stands before it bare, by as many of its words as are known: 싱크대 배수구 악취 제거 방법."""
    for n in range(len(what)):
        if named(memory, name := " ".join(what[n:])) and (got := sought(memory, f"{particle(name, '을')} {how}")):
            return got
    return None


def complained(memory: Memory, text: str) -> tuple[str, str, Clause | None] | None:
    """The purpose of somebody who tells what is wrong and asks no more than what to do: "치마가 자꾸 흘러내려서 불편한데 어떻게 하면 좋을까요?"
    is "stop skirts from slipping down", and of somebody who does not like to do something: "설거지하기 싫은데 빨리 끝내는 방법"."""
    text = " ".join(text.rstrip("?!. ").split())
    if m := TOIL.fullmatch(text):
        verb = next((so for so in stems(m[1].split(" ")[-1] + m[2], {"기": "기"}.get(m[2], "는")) if verb_known(memory, so)), None)
        how = next((EASILY_DONE[w] for w in EASILY_DONE if w in m[3]), None)
        given = m[1].split(" ")[:-1]
        if given and verb in taking() and given[-1][-1] not in "을를이가은는에서로게" and named(memory, given[-1]):  # 캔 따기
            given[-1] = particle(given[-1], "을")
        if verb and how and (got := purpose(memory, (*given, *how.split(" "), inflect(verb, "는")), ("는",))):
            return got
    if (m := WHAT_TO_DO.fullmatch(text)) is None or not ILL.search(m[1]):
        return None
    if (hard := HARD.fullmatch(m[1])) and (got := complained(memory, f"{hard[1]}{hard[2]} 힘든데 더 쉽게 하는 방법")):  # 아침에 일어나기 힘든데 어떻게 하면 좋을까?
        return got
    felt = next((so for form in (*THEN, *SAID, "아서", "을") for so in stems(re.split(r"[ ,]", m[1].rstrip(",.!? ").removesuffix(" 때"))[-1], form) if so in FELT), None)
    if felt is not None and (en := adjective(memory, felt)):  # 비가 와서 심심한데: it is not the rain that is bored
        return f"stop people from being {en}", f"{inflect(felt, '지')} 않게 하다", None
    ill = OFTEN.sub(" ", " " + re.sub(r" (?:게|것이|것도|점이|거)$", "", ANNOYS.sub("", m[1].rstrip(",. ")).rstrip(",. "))).strip()
    for said in dict.fromkeys((ill, re.split(r"[,.!?] ?", ill)[-1])):
        words = tuple(said.split())
        if len(words) > 1 and words[-2][-1] in "이가" and any("많다" in stems(words[-1], form) for form in (*THEN, *SAID, "아서")):  # 방에 먼지가 너무 많아서
            for where in dict.fromkeys((words[:-2], tuple(re.sub(r"에$", "의", w) for w in words[:-2]), ())):
                if less := purpose(memory, (*where, particle(words[-2][:-1], "을"), "줄이는"), ("는",)):
                    return less
        for loose in (False, True):
            got = clause(memory, words[:-1], ("을", "는", "았을"), loose=loose) if words[-1:] == ("때",) or words[-1:] == ("때는",) else clause(memory, words, (*THEN, *SAID, "아서", "는"), loose=loose) if words else None
            if got is not None and got.who is None and got.sure >= 3 and not got.nobody:  # 머리가 아플 때: whoever has a headache
                got = replace(got, who=Thing("people", "people", folk=True))
            elif got is None or got.who is None or got.who.folk and not got.parts or re.sub(r"[이가은는]$", "", words[0]) in WORRY:
                continue
            before = ahead(memory, words[:-1] if words[-1] in ("때", "때는") else words, got.verb, ("을", "는", "았을", *THEN, *SAID, "아서"))
            ko = lambda how, form: " ".join([*([before] if before else []), *([how] if how else []), inflect(got.verb, form)])
            if got.mood in ("cannot", "never"):
                ends_ = got.act in ("stop", "end", "go away", "come off", "come out") and not got.who.folk and not (got.who.words and speak.living(memory, memory.texts[got.who.words[0]]))  # 콧물이 멈추지 않아
                return f"{'make' if ends_ else 'help'} {got.who.more} {got.act}", f"{ko('', '게')} 하다", got
            if (m := re.fullmatch(r"(?:the )?(?:sound|noise) of (.+)", got.who.more)) and got.act in ("be big", "be loud"):
                return f"make {m[1]} less loud", f"{ko('덜', '게')} 하다", None
            if got.act.startswith("be ") and not suffered(got.act.split(" ")[1]):
                return f"make {got.who.more} less {got.act[3:]}", f"{ko('덜', '게')} 하다", None
            if not got.mood:
                return f"stop {got.who.more} from {doing(got.act)}", f"{ko('', '지')} 않게 하다", got
    return None


def ahead(memory: Memory, words: tuple[str, ...], verb: str, forms: tuple[str, ...]) -> str:
    """The words of a clause before its verb, with whom it is about said as who does it and without what denies it: "티비는 잘 안" is 티비가 잘."""
    first_ = verb.split(" ")[0]
    n = next((n for n in range(1, len(words) + 1) if words[-n] == first_ or any(first_ in stems(words[-n], form) for form in forms)), 1)
    out = [w for w in words[:-n] if w not in ("안", "못")]
    for k, word in enumerate(out):
        if word[-1] in "은는" and (part := cased(memory, (word,))) and part.case == "은" and part.called:
            out[k] = particle(part.called, "이")
    return " ".join(out)


def of_nobody(got: tuple[str, str, Clause | None]) -> bool:
    """Is it a purpose of which nobody says whom it is about, and that is no act of people: to be good, never to leak, to last longer?"""
    if got[2] is None or got[2].who is not None:
        return False
    verb = got[2].verb.split(" ")[-1]
    return got[2].act.startswith(("be ", "last ")) or verb in OF_ITSELF or verb.endswith("지다") or verb not in taking() and not table()["does"].get(got[2].verb)


def of_nothing(got: tuple[str, str, Clause | None]) -> bool:
    """Is it a purpose of which nobody says who is to do it, or to what: to cut better?"""
    return got[2] is not None and got[2].who is None and not any(p.thing for p in got[2].parts) and got[2].act.split(" ")[0] not in ALIVE


def about(memory: Memory, text: str, part: str, cases: tuple[str, ...]) -> tuple[str, str, Clause | None] | None:
    """The purpose that a part of a text tells of what has been spoken of before it: "텀블러가 자주 새요. 새지 않게 할 방법" is about cups."""
    ahead = tuple(re.sub(r"[,.?!]", " ", text[: text.rindex(part)]).split())
    it = topic(memory, ahead)
    if it is None and (m := TIRED_OF.fullmatch(" ".join(ahead))) and (thing := named(memory, m[1])):  # 창문 닦기 귀찮은데 쉽게 닦는 방법
        it, cases = Part(m[1], "을", thing, m[1]), ("을",)
    if it is None and ahead and re.search(r"[,:] ?$", text[: text.rindex(part)]) and not re.search(r"(?:때|시|게|것|거|점|일|데)$", ahead[-1]):  # 손녀랑 놀아주는 장난감, 더 재미있게 만드는 방법
        called_ = next((said for n in range(max(0, len(ahead) - 3), len(ahead)) if ahead[n] not in table()["when"] and not given_to(memory, ahead, n) and (thing := named(memory, said := " ".join(ahead[n:]))) is not None and not thing.folk), None)
        it = called_ and Part(called_, "을", named(memory, called_), called_)
    if it is not None and it.thing is not None and (m := re.fullmatch(r"(.+) (\S{2,})", it.called)) and f"{m[2]}하" in part.replace("할", "하").replace("한", "하").replace("해", "하") and (thing := named(memory, m[1])) is not None:  # 책 정리가 힘든데, 쉽게 정리하는 방법
        it = replace(it, thing=thing, called=m[1])
    if it is None or it.thing is None:
        return None
    if re.fullmatch(r"어떻게 (?:하면|해야) (?:더 )?좋\S*(?: \S+){0,2}", part.rstrip("?!. ")):  # what is wrong with it is not understood
        return f"make {it.thing.more} better", f"{particle(it.called, '을')} 더 좋게 하다", None
    asks, how = (m[2], "어떻게 하면 ") if (m := re.fullmatch(r"(어떻게 (?:하면 |해야 )?)(.+)", part)) and not re.search(r"(?:방법|방안|수단|아이디어|묘안)(?:$|[은이을를 ])", m[2]) else (re.sub(r"^어떻게 (?:하면 |해야 )?", "", part), "")
    for case in cases:
        if (got := sought(memory, f"{how}{particle(it.called, case)} {asks}")) and not (case == "이" and (got[2] is not None and (got[2].who is None or unsaid(got[2])) or got[1].endswith(("만들다", "바꾸다", "유지하다")))):
            return got
    return None


def unsaid(said: Clause) -> bool:
    """Does something that is not alive do there what somebody does to it: a lamp that uses long?"""
    return said.verb in taking() and plain(f"{said.who.one} {said.verb}") not in ITSELF and not any(p.case == "을" for p in said.parts) and not said.act.startswith("be ") and said.sure < 3


def given_to(memory: Memory, words: tuple[str, ...], n: int) -> bool:
    """Is it the verb that helps the one before it along, and no week: 놀아 주는 장난감?"""
    return n > 0 and words[n] in GIVES and any(verb_known(memory, verb) for verb in stems(words[n - 1], "아"))


def topic(memory: Memory, words: tuple[str, ...]) -> Part | None:
    """Whom or what the words are about: the last that stands with the particle of those who do something, with all that belongs to it."""
    for end in range(len(words), 0, -1):
        if words[end - 1][-1:] in "이가은는" and words[end - 1] not in NOBODY and not given_to(memory, words, end - 1) and not (end < len(words) and words[end - 1].endswith("은") and before(memory, words[end - 1]) is not None) \
                and not any(words[end - 1][-1] in "이가" and w.endswith("지") and (ends(w[-2:-1]) == L or w[-2:-1] in "는은") for w in words[end: end + 3]):  # 무슨 일이 일어날지 궁금해하며: that is not whom it is about
            for start in range(max(0, end - 4), end):
                if start < end - 1 and words[start] in ("갑자기", "문득", "어느새", "그때", "순간"):  # 갑자기 낯선 사람이
                    continue
                if (part := cased(memory, words[start:end])) and part.case in ("이", "은"):
                    return part
    return None


def causeless(text: str) -> bool:
    """Does somebody ask for a reason who does not say of what: "왜 이런 일이 생겼을까?"?"""
    return POINTS_BACK.fullmatch(re.sub(r"[?!.,…]+", " ", text).strip()) is not None


def nameless(text: str) -> bool:
    """Does somebody ask for something better who does not say what: "이거 더 편하게 만들 수 없을까?"?"""
    return re.match(r"(?:(?:어떻게 하면|혹시|좀) )*(?:이|그|저) ?(?:거|것|걸|게|물건|제품)(?:[을를은는이가도]|로)? ", text) is not None


def aimless(text: str) -> bool:
    """Does somebody ask for a new way and not say what for?"""
    text = text.rstrip("?!. ")
    if re.match(r"(?:어떻게 하면 )?(?:어떤|무슨) ?(?:거|것|걸|게|물건|제품)(?:[을를은는이가도]|로)? ", text):
        return True
    return (m := MEANS.search(text)) is not None and not SO_MANY_WAYS.sub("", NICE.sub("", text[: m.start()].rstrip()))


def asking(text: str) -> list[str]:
    """The parts of a text that may say what somebody is out for, the whole first, then its last sentence that asks, then what comes after
    a comma or a complaint in it."""
    out = [text]
    if (m := BECAUSE.match(text)) is not None and MEANS.search(text.rstrip("?!. ")):  # 주사가 너무 아파서 주사 바늘을 더 부드럽게 만들 방법: that is why it is asked
        out.insert(0, text[m.end():])
    for sentence in reversed(re.split(r"(?<=[.?!:])\s+", text)):
        asks = lambda said: MEANS.search(said.rstrip("?!. ")) or re.search(r"(?:^| )어떻게 (?:하면|해야|\S+ 수 있|.* 수 있)|려면|기 위해|수 있을까", said)
        if not asks(sentence):
            continue
        rests = [sentence[m.end():] for m in re.finditer(r"(?:, ?|(?:[데서]|지만|니까|때|때문에) )(?=\S+ \S+ )", sentence)]
        out += [sentence, *reversed([r for r in rests if asks(r)])]
    return list(dict.fromkeys(out))


def spared(memory: Memory, words: tuple[str, ...], anybody: bool = False) -> tuple[str, str, Clause | None] | None:
    """What somebody is to be spared: "종이컵이 쓰러지는" is "stop paper cups from falling over". `anybody`: nobody has to be named, for it is
    people who do too much of it or to whom it happens: 종이를 많이 쓰는, 길을 잃는."""
    if len(words) > 1 and (thing := named(memory, words[-2])) is not None and not thing.folk and not any(verb in taking() for form in ("는", "은") for verb in stems(words[-1], form)) \
            and clause(memory, with_who := (*words[:-2], particle(words[-2], "이"), words[-1]), ("는", "은")) is not None:  # 길 막히는
        words = with_who
    for loose in (False, True):
        said = clause(memory, words, ("는", "은"), loose=loose)
        if anybody and said and not said.who and not said.nobody and said.sure >= 1 and (OFTEN.search(f" {' '.join(words)}") or "많이" in words or said.act.startswith(("be ", "get ", "lose ", "fall ", "forget ", "miss "))):
            said = replace(said, who=Thing("people", "people", folk=True))
        if said and said.who and said.mood in ("", "cannot", "never") and (not said.act.startswith("be ") or suffered(said.act.split(" ")[1])):
            ko = " ".join([*words[:-1], inflect(said.verb.split(" ")[-1], "지")])
            said = replace(said, act=re.sub(r"\bmore (?=(\S+)$)", lambda m: "too many " if m[1].endswith("s") else "too much ", said.act)) if "많이" in words else said
            return (f"stop {said.who.more} from {doing(said.act)}", f"{ko} 않게 하다", said) if not said.mood else (f"help {said.who.more} {said.act}", f"{ahead(memory, words, said.verb, ('는', '은', '지'))} {inflect(said.verb, '게')} 하다".strip(), said)
    return None


def sought(memory: Memory, text: str) -> tuple[str, str, Clause | None] | None:
    """The purpose that one sentence tells."""
    text = re.sub(r"^(?:혹시|만약에?|좀|새로운 방법으로)\s+", "", text.rstrip("?!. "))
    text = re.sub(r"(는 시간을 (?:\S+ )?\S+게) 보내(?=는|기)", lambda m: m[1] + " 만드" if text[m.end():m.end() + 1] == "는" else m[1] + " 만들", text)  # 출근하는 시간을 즐겁게 보내는
    if m := re.search(r"(.+(?:는|은)) 문제를 (?:\S+ )?(?:해결|풀)\S* 수 있", text):  # 장난감이 자꾸 망가지는 문제를 해결할 수 있을까
        return spared(memory, tuple(m[1].split()))
    text = re.sub(r"(?:(?<= )|^)어떻게 (?=(?:\S+ )*?\S+ (?:방법|방안|수단|아이디어|묘안)(?:$|[은이을를 ]))", "", text)  # 어떻게 바로잡을 방법이 있을까
    text = re.sub(r"(?<= )어떻게 (?=\S+(?: \S+)*? 수 있)", "", text) if not text.startswith("어떻게") else re.sub(r"^어떻게 (?!하면|해야)", "어떻게 하면 ", text)
    if m := re.fullmatch(r"(?:어떻게 하면|어떻게 해야|무엇을 하면|뭘 하면|무엇으로|뭘로) (.+)", text):
        words = tuple(m[1].split())
        can = len(words) > 2 and words[-2].startswith("수") and any(stems(words[-1], end) for end in ("을까", "을까요", "나요", "니"))
        return purpose(memory, words[:-2], ("을",)) if can else purpose(memory, words, ("을까", "을까요", "나요", "지"))
    if m := re.search(r"(\S+)(려면|기 위해|고 싶)(?:서는?|선|은데|어요?|다면)? ?(?:어떻게|무엇|뭐|뭘|무얼|어떤|좋은|방법|$)", text):
        form = {"려면": "려면", "기 위해": "기", "고 싶": "고"}[m[2]]
        return purpose(memory, tuple((text[: m.end(1)] + form).split()), (form,))
    text = re.sub(r"(?:하는|는) 습관을 (들이|기르|만들|갖)", lambda m: m[0][: m[0].index(" ")] + " " + m[1], text)
    if m := re.fullmatch(r"(.+(?:하는|는)) (?:들이|기르|만들|갖)(?:는|기 위한) (.+)", text):
        text = f"날마다 {m[1]} {m[2]}"
    text = re.sub(r"^((?:.* )?(?:더 )?오래(?: 오래|오래)?) (?:쓸|사용할) 수 있는 (\S+?)(?:을|를)? (?:만드는|만들|발명하는) ", lambda m: f"{particle(m[2], '을')} {m[1]} 가게 하는 ", text)  # 더 오래 쓸 수 있는 수건 만드는 방법
    text = re.sub(r"(오래(?: 오래|오래)?) (?:쓰|사용하)(?=는|려면|기)", r"\1 가게 하", text)
    text = re.sub(r"(오래(?: 오래|오래)?) (?:쓸|사용할)(?= )", r"\1 가게 할", text)
    text = re.sub(r"(\S+기) (?:더 )?(쉬운|편한|편리한|간편한|좋은) (\S+?)(?:을|를)? (?:만드는|만들|발명하는|디자인하는|고안하는) ", lambda m: f"{particle(m[3], '을')} 더 {EASILY[m[2]]} {inflect(so, '는')} " if named(memory, m[3]) and (so := next((so for so in stems(m[1], "기") if verb_known(memory, so)), None)) else m[0], text)  # 열기 쉬운 서랍을 만드는 방법
    text = EASY.sub(lambda m: f"{EASILY[m[2]]} {inflect(so, '는')}" if (so := next((so for so in stems(m[1], "기") if verb_known(memory, so)), None)) else m[0], text)  # 열기 쉬운 방법
    if m := MEANS.search(text):
        head = SO_MANY_WAYS.sub("", NICE.sub("", SO_MANY_WAYS.sub("", text[: m.start()].rstrip())))
        while len(rest := head.split(" ")) > 2 and rest[-2].endswith("는") and before(memory, rest[-1]) is not None:  # 쉽게 자를 수 있는 안전한 (도구)
            head = " ".join(rest[:-1])
        if not head:  # a new way: to do what?
            return None
        if (ill := TROUBLE.fullmatch(head)) and ill[1].endswith(("는", "은")):  # 음식이 버려지는 문제를 해결할
            return spared(memory, tuple(ill[1].split()))
        head = re.sub(r"(기 위한)(?: \S+){1,3}$", r"\1", head)  # 편하게 만들기 위한 새로운 디자인 아이디어
        if head.endswith("기 위한"):
            return purpose(memory, tuple(head.removesuffix(" 위한").split()), ("기",))
        got = purpose(memory, tuple(head.split()), ("는", "을", "은"))
        return got if got or (m := NOT_SO.fullmatch(head)) is None else purpose(memory, (*m[1].split(), "하는"), ("는",))
    if m := re.fullmatch(r"(.+(?:는|을|ㄹ)) (?:\S+[한운른은] )??(\S+?)(?:을|를|은|이)?(?: (?:하나|좀|발명|만들|생각|떠올|추천|알려|고안|제안|있).*)?", text):  # 미끄러지지 않게 하는 신발
        if named(memory, m[2]) is not None and (got := purpose(memory, tuple(m[1].split()), ("는", "을"))) is not None:
            return got
    return purpose(memory, tuple(text.split()), ("기", "ㄴ다", "다", "자", "고 싶다", "을까", "아 줘"))


def purpose(memory: Memory, words: tuple[str, ...], endings: tuple[str, ...]) -> tuple[str, str, Clause | None] | None:
    """What somebody is out for, from the words up to its verb."""
    if len(words) == 1 and any(so in ("좋다", "되다", "하다", "있다") for form in endings for so in stems(words[0], form)):  # to be good: what?
        return None
    if words and re.fullmatch(r"있(?:는|을까요?|나요?|을지|는지|습니까|을)", words[-1]) and len(words) > 2 and words[-2] in ("수", "수가"):  # 줄일 수 있는
        return purpose(memory, words[:-2], ("을",))
    for verb, _, n, _ in verbs(memory, words, endings) if words else ():
        given, said = words[:-n], " ".join([*words[:-n], verb])
        if given and verb in BRINGS | LETS and (got := brought(memory, given, "keep" if verb in ("유지하다", "두다") else "")):
            return got[0], said, got[1]
        if verb in (*LETS, "막다", "방지하다", "예방하다") and len(given) > 1 and given[-1] in ("것을", "걸", "일을") and (told_ := clause(memory, given[:-1], ("는",))) and told_.who:
            return (f"help {told_.who.more} {told_.act}" if verb in LETS else f"stop {told_.who.more} from {doing(told_.act)}"), said, told_
        for got in parts(memory, given) if (aim := table()["aims"].get(verb)) else ():
            what = next((p for p in got if p.case in ("을", "") and p.thing and not p.where), None)
            if what is None:
                continue
            living = bool(what.thing.words) and speak.living(memory, memory.texts[what.thing.words[0]])
            to_do = "stop" if aim == "prevent" and living else aim
            if of_its_own(memory, what, verb, to_do):
                continue
            to_do = next((en for en, case, only, by_hand in taking().get(verb, ()) if by_hand and only and not only.isdisjoint(memory.texts[i] for i in what.thing.words)), to_do)  # 끈을 풀다 is no 피로를 풀다
            act = to_do.replace("N", what.thing.more) if "N" in to_do.split(" ") else f"{to_do} {what.thing.more}"
            if en := added(act, tuple(p for p in got if p is not what)):
                return en, said, None
    said_ = clause(memory, words, endings)
    if (said_ is None or said_.sure < 0) and len(words) > 2 and (bare := next((n for n in (3, 2, 1) if len(words) > n and not re.search(r"[을를이가은는의에로]$", words[n - 1]) and (thing := named(memory, " ".join(words[:n]))) and not thing.folk), 0)):
        return purpose(memory, (*words[: bare - 1], particle(words[bare - 1], "을"), *words[bare:]), endings)  # 바나나 껍질 쉽게 벗기는
    if said_ is None or said_.sure < 0:  # with what?
        return None
    n = next(n for n in range(1, len(words) + 1) if any(said_.verb.split(" ")[0] in stems(words[-n], form) for form in ("지", "을", "는", "은", "게", "아", "고", "기", "기를", *endings)) or words[-n] == said_.verb.split(" ")[0])
    ahead, who = " ".join(words[:-n]), general(said_.who)
    as_ = lambda form: " ".join([ahead, inflect(said_.verb, form)]).strip()
    if said_.act.startswith(("be ", "become ")) and said_.who is not None and not said_.who.folk and not said_.mood:
        return f"make {who} {more(said_.act.partition(' ')[2])}", as_("게") + " 하다", None
    if said_.mood in ("never", "cannot"):
        return f"stop {who} from {doing(said_.act)}", as_("지") + " 않게 하다", said_
    alive = said_.who is None or said_.who.folk or bool(said_.who.words) and speak.living(memory, memory.texts[said_.who.words[0]])
    if not alive and said_.verb in taking() and " " in said_.act and said_.who.words and memory.cat[said_.who.words[0]] in (TIME, ACT):  # 충전 시간이 오래 걸려요. 더 빠르게 충전할 방법: the time charges nothing
        return said_.act, f"{' '.join(words[words.index(said_.parts[0].said.split(' ')[0]) if said_.parts and said_.parts[0].said.split(' ')[0] in words else 0: -n])} {inflect(said_.verb, '다')}".strip(), None
    return f"help {who} {said_.act}", as_("게") + (" 돕다" if alive else " 하다"), said_


def to_do(memory: Memory, said: str) -> str | None:
    """What is to be done with something, as a bare act: "옷을 보관하는 데" is "keep clothes"."""
    words = tuple(TO_WHAT.sub("", said).split())
    if words and words[-1].endswith("볼") and stems(words[-1][:-1], "아"):  # 그려볼
        words = (*words[:-1], words[-1][:-1])
    for endings in (("는",), ("을",), ("기",), ("아",)):
        if (got := clause(memory, words, endings)) is not None and got.who is None and not got.mood and got.sure >= 0:
            return got.act
    return None


def of_its_own(memory: Memory, what: Part, verb: str, aim: str) -> bool:
    """Is there another act for just this thing: who 턴다 a bank does not remove it, and 목숨을 끊다 is no stopping?"""
    names, whole = {memory.texts[i] for i in what.thing.words}, phrases().get(plain(f"{what.said} {verb}"))
    own = [whole] if whole else [en for en, _, only, _ in taking().get(verb, ()) if not names.isdisjoint(only)]
    return bool(own) and all(en.split(" ")[0] != aim.split(" ")[0] for en in own)


def brought(memory: Memory, words: tuple[str, ...], keep: str) -> tuple[str, Clause | None] | None:
    """What something is made to be or somebody to do: "방을 더 시원하게" is "make rooms cooler", "아이들이 채소를 먹게" "help children eat vegetables"."""
    much = next((w for w in words if w in ("더", "덜")), "")
    for so in (so for form in ("게", "도록") for so in stems(words[-1], form)):
        if so in ("있다", "없다", "않다", "못하다") or so in taking() or (en := adjective(memory, so)) is None:
            continue
        given = first(memory, tuple(w for w in words[:-1] if w not in ("더", "덜", "좀", "아주")))
        what = next((p.thing for p in given if p.case in ("을", "이", "은")), None)
        if what is not None and len([p for p in given if p.thing]) == 1:
            return f"{keep or 'make'} {what.more} {en if keep else more(en, 'less' if much == '덜' else '')}", None
    said = clause(memory, words, ("게", "도록"))
    for n, word in enumerate(words) if said is None or said.who is None else ():  # 아이들을 웃게 하다: it is they who laugh
        if word.endswith(("을", "를")) and (thing := named(memory, word[:-1])) and (thing.folk or thing.words and speak.living(memory, memory.texts[thing.words[0]])):
            said = clause(memory, (*words[:n], particle(word[:-1], "이"), *words[n + 1:]), ("게", "도록")) or said
            break
    if said is None:
        return None
    who, act = said.who, said.act
    if said.mood in ("cannot", "never"):
        return f"stop {general(who)} from {doing(act)}", said
    if act.startswith("come to ") and who is not None:  # 관광객을 오게 하다
        return f"bring {'more ' if act.endswith(' more') else ''}{who.more} {act.removeprefix('come ').removesuffix(' more')}", None
    return f"help {general(who)} {act}", said


def begun(memory: Memory, text: str) -> tuple[str, str, dict[str, str]] | None:
    """A beginning in English, in Korean as it goes on, and what somebody is called in it whom the memory does not know. Of more than one
    sentence the last one that tells something counts."""
    text = re.sub(r"(?<=[.!?…,]) ?(?:그런데|근데|그리고|그래서|그러나|하지만)[ ,.!?…]*$", "", text.strip())
    text = re.sub(r"(?<![^\s,.!?])누가 (?!.*\?)", "누군가가 ", re.sub(r"(?<![^\s.!?])그 순간,? ", "", text))
    text = re.sub(r"^((?:[^\s,]+ ){0,5}?)([가-힣]{2,4}), (?=\S+ \S+)", lambda m: f"{m[1]}{particle(m[2], '은')} " if first_name(m[2]) else m[0], text.strip())  # 어느 마을에 사는 철수, 오늘도 …
    told_ = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if not (s.endswith("?") and " " in s and re.search(r"(?:까|나|니|지|가|요|어|아|야|래)\?$", s)) and not GO_ON.search(s) and not TOGETHER_NOW.search(s)]
    for k in range(len(told_), 0, -1):
        for tail in tails(memory, told_[k - 1]):
            if got := goes(memory, tail, told_[k - 1].removesuffix(tail) if told_[k - 1].endswith(tail) else "", heroes(memory, " ".join(told_[: k - 1]))):
                en, begins, called_ = got
                scene = [*(so for s in told_[: k - 1] for so in (*scene_of(memory, s), set_in(memory, s)) if so), *scene_of(memory, told_[k - 1])]
                return introduced(memory, " ".join(told_[:k]), " ".join([*scene, en])), " ".join([*told_[: k - 1], begins.replace(tail, told_[k - 1], 1) if tail in begins else begins]), called_
    return None


def heroes(memory: Memory, told_: str) -> str:
    """Who was told of last that lives and does something: the boy, I."""
    words = re.sub(r"[.,!?…\"'“”‘’]", "", told_).split()
    for n in range(len(words), 0, -1):
        if words[n - 1].endswith(("이", "가", "은", "는")):
            if mine := whose(words[n - 1: n]):
                return mine
            if (part := cased(memory, tuple(words[n - 1: n]))) is not None and part.case in ("이", "은") and part.thing.words and not part.thing.folk and speak.living(memory, memory.texts[part.thing.words[0]]) and memory.cat[part.thing.words[0]] != BODY:
                return part.thing.the
    return ""


def set_in(memory: Memory, sentence: str) -> str | None:
    """What a sentence before the last one tells, where it is understood as a whole: who is there and what goes on."""
    sentence = when_it_was(memory, sentence)[1]
    got = next((got for tail in tails(memory, sentence) if (got := goes(memory, tail))), None)
    return got[0].removesuffix(" Suddenly") if got and got[0].endswith(". Suddenly") else None


SEASONS = {"봄": "spring", "늦봄": "late spring", "초여름": "early summer", "여름": "summer", "한여름": "midsummer", "늦여름": "late summer", "초가을": "early autumn", "가을": "autumn", "늦가을": "late autumn", "초겨울": "early winter",
           "겨울": "winter", "한겨울": "midwinter", "주말": "weekend", "크리스마스": "Christmas", "월요일": "Monday", "화요일": "Tuesday", "수요일": "Wednesday", "목요일": "Thursday", "금요일": "Friday", "토요일": "Saturday", "일요일": "Sunday"}
HOURS = {"이른 아침": "early morning", "늦은 밤": "late night", "깊은 밤": "late night", "한밤중": "midnight", "아침": "morning", "점심": "noon", "오후": "afternoon", "저녁": "evening", "밤": "night", "새벽": "early morning", "날": "day"}
WEATHER = {"비": "rainy", "눈": "snowy", "바람": "windy", "안개": "foggy", "햇살": "sunny", "햇볕": "sunny", "햇빛": "sunny"}
WEATHER |= {f"{when}{what}": how for what, how in tuple(WEATHER.items())[:3] for when in ("봄", "여름", "가을", "겨울", "찬", "이슬", "장대", "보슬", "부슬", "함박", "첫")} | {"소나기": "rainy", "폭우": "rainy", "폭설": "snowy"}
WHEN_IT_WAS = re.compile(rf"^(?:어느 |그 |오늘은 |한 )?(?:(?P<sky>{'|'.join(sorted(WEATHER, key=len, reverse=True))})(?:가|이)? (?:\S+ )?(?:따사로운|따스한|따뜻한|눈부신|쨍쨍한|반짝이는|비치는|오는|오던|내리는|내리던|쏟아지는|쏟아지던|퍼붓는|몰아치는|휘몰아치는|부는|불던|낀|자욱한) |(?P<how>\S+[은는한운]) )?(?:어느 |어떤 |한 )?(?P<year>{'|'.join(sorted(SEASONS, key=len, reverse=True))})?"
                         rf" ?(?:날 )?(?P<hour>{'|'.join(sorted(HOURS, key=len, reverse=True))})?(?:에|에는)?(?:, ?| (?=\S+ \S+ \S+))")


def when_it_was(memory: Memory, text: str) -> tuple[str, str]:
    """What day or hour a sentence begins with, as a sentence of its own, and the rest of it: 어느 비 오는 날, …."""
    m = WHEN_IT_WAS.match(text)
    if m is None or not (m["year"] or m["hour"]) or not (m["sky"] or m["how"] or m["year"] or m["hour"] not in ("날", "점심")):
        return "", text
    how = WEATHER[m["sky"]] if m["sky"] else before(memory, m["how"]) if m["how"] else ""
    if how is None or m["how"] and m["how"].endswith(("는", "은")) and cased(memory, (m["how"],)) is not None:  # 민수는 아침에 …
        return "", text
    year, hour = SEASONS.get(m["year"] or "", ""), HOURS.get(m["hour"] or "", "")
    if hour == "day" and year[:1].isupper():
        hour = ""
    said = " ".join(x for x in (how, year, hour if hour != "day" or not year else "day") if x)
    alone = said in ("night", "morning", "evening", "midnight", "early morning", "late night") or not how and (year[:1].isupper() or not hour)
    return f"It was {said if alone else an(said)}.", text[m.end():]


def where_it_was(memory: Memory, text: str) -> str:
    """Where a sentence says before its first comma that it is: 어두운 골목길, …."""
    first, comma, rest = text.partition(", ")
    said = re.sub(r"^(?:어느|한|어떤|웬) ", "", first)
    if not comma or len(rest.split()) < 2 or len(said.split()) < 2 or said.endswith((" 아래", " 밑", " 위", " 앞", " 뒤", " 옆", " 속", " 안", " 밖", " 사이", " 곳", " 끝")) or cased(memory, tuple(said.split())) is not None:
        return ""
    at = named(memory, said)
    return f"It was {an(at.one)}." if at is not None and at.words and not (at.folk or at.several or at.every or at.lone or at.that) and (memory.cat[at.words[0]] == PLACE or memory.texts[at.words[0]] in ONE_IS_IN) else ""


def scene_of(memory: Memory, sentence: str) -> list[str]:
    """When and where it is, as a sentence says before it tells anything."""
    when_, rest = when_it_was(memory, sentence)
    return [said for said in (when_, where_it_was(memory, rest)) if said]


def introduced(memory: Memory, told_: str, en: str) -> str:
    """Who or what is told of for the first time is a cat, and from then on the cat: 이 and 가 say that it is new, 은 and 는 that it is known."""
    words, known_ = re.sub(r"[.,!?…\"'“”‘’]", "", told_).split(), set()
    for n, word in enumerate(words):
        part = cased(memory, (word,)) or (cased(memory, tuple(words[n - 2: n + 1])) if n > 1 and words[n - 1] == "한" else None)
        thing = part.thing if part is not None else None
        if thing is None or not thing.words or thing.one in known_:
            continue
        known_.add(thing.one)
        i, ahead = thing.words[0], words[n - 1] if n else ""
        new = part.case == "이" or part.case == "을" and any(verb in MET for next_ in words[n + 1: n + 2] for ending in FORMS for verb in stems(next_, ending))
        if not new or thing.folk or thing.several or thing.every or thing.lone or thing.that or ahead in ("그", "이", "저", "내", "우리", "제", "네") or countable(memory, i) != "one" or memory.cat[i] == BODY or thing.one.startswith(("the ", "my ", "something")):
            continue
        if memory.cat[i] in (ANIMAL, PERSON) or ahead == "한" or ahead and before(memory, ahead):
            en = re.sub(rf"\b[Tt]he ((?:[a-z-]+ )?(?:[a-z-]+ )?{re.escape(thing.one)})\b(?! of\b)", lambda m: (an(m[1])[:1].upper() if m[0][0] == "T" else an(m[1])[:1]) + an(m[1])[1:], en, count=1)
    return en


ONE_IS_IN = frozenset("room classroom house garden alley street road building castle library station kitchen cave cabin cafe bridge attic cellar museum forest field beach hospital school".split())
MET = frozenset("발견하다 내다 보다 듣다 줍다 만나다 받다 느끼다 맡다 사다 짓다 만들다 그리다 마주치다 목격하다 얻다 데려오다 가져오다 주워오다".split())  # what one meets with so is new to who hears of it
LINKS = (("려다가", None), ("려다", None), ("려는데", None), ("다가", True), ("다", True), ("면서", True), ("며", True), ("는데", True), ("았는데", False), ("았다가", False), ("더니", False), ("았더니", False), ("자마자", False), ("자", False), ("고", False), ("아서", False), ("아", False))  # how a clause goes over into the next one, and whether it was still going on or only about to begin
CRIES = frozenset("우는 자는 노는 부는 파는".split())  # who cries, and nothing is told of a 우
OF_THERE = frozenset("태어난 지어진 만들어진 사는 살던 살아온 자란 자라는 자라난 일하는 일하던 온 나온 내려온 떨어진 피어난 피는 돌아온 벗어난".split())
THE_SAME = frozenset("모두 다 전부 매일 매번 항상 늘 언제나 또 똑 서로 거의 날마다 계속 자꾸".split())  # after these 같은 is the same, and nothing is like them
AT_ONCE = frozenset("순간 순간에 때 때에 중 중에 사이 사이에 동안 뒤 뒤에 후 후에".split())
NO_VERB = frozenset("새 내 한 첫 헌 그 이 저 네 제 두 세 다 더 늘 꼭 막 잘 못 안".split())  # 새다 is to leak, but 새 옷 is new
WAYS_ALONG = r"((?:\w+ )*(?:alley|street|road|path|corridor|hallway|beach|sidewalk|trail|lane|riverside|shore))"
KEEPS = frozenset("be have know want like love need see hear live think feel seem sit stand".split())  # these are no "was having"


def told_before(memory: Memory, words: tuple[str, ...], who: str, several: bool) -> list[str]:
    """What a sentence tells before its last clause, each clause as a sentence of its own, where all of it is understood: 코끼리가 숲속을 걷다가 ….
    Where nobody is known who did it, `who` is empty, and nothing is told of it."""
    out, start = [], 0
    for n in range(1, len(words) + 1):
        if words[n - 1] in AT_ONCE and n - start > 2:  # 문을 여는 순간, …
            if (got := next((c for form in ("려는", "려던", "는", "던", "은") if stems(words[n - 2], form) and (c := clause(memory, words[start: n - 1], (form,), seen=True))), None)) is not None and not got.lost and got.act not in ("do", "be") \
                    and (name := whose(words[start: n - 1]) or (got.who.the if got.who else who)):
                about, first_ = words[n - 2].endswith(("려는", "려던")), got.act.split(" ")[0]
                said = f"{name} {'were' if name in ('we', 'they', 'you') or got.who is not None and (got.who.several or got.who.folk) else 'was'} {'about to ' + got.act if about else got.act[3:] if first_ == 'be' else doing(got.act)}" if about or first_ == "be" or first_ not in KEEPS else f"{name} {did(got.act)}"
                out.append(f"{said[:1].upper() + said[1:]}.")
            start = n
            continue
        if words[n - 1] in NO_VERB or (part := cased(memory, words[n - 1: n])) is not None and part.case in ("이", "은", "을"):  # 새 옷을, 내가
            continue
        for ending, going in LINKS:
            if n - start < 2 - len(out) or n < len(words) and words[n] in ("있다", "있던", "있는데", "있다가") or not any(verb_known(memory, verb) for verb in stems(words[n - 1], ending)) \
                    or (got := clause(memory, words[start:n], (ending,), seen=True)) is None or got.lost or got.mood not in ("", "want", "about", "start") or got.act in ("do", "be"):
                continue
            one, mine = got.who, whose(words[start:n], memory)
            name, more_ = (mine, mine in ("we", "they")) if mine else (one.the, one.several or one.folk) if one is not None else (who, several)
            if not name:
                continue
            who, several = name, more_
            if going is None:
                got, going = replace(got, mood="about"), False
            act = {"want": f"want to {got.act}", "about": f"be about to {got.act}", "start": f"start {doing(got.act)}"}.get(got.mood, on_foot(got.act))
            act = "stand" + act[4:] if got.verb == "서다" and (one is None or one.words and speak.living(memory, memory.texts[one.words[0]])) and act.split(" ")[0] == "stop" else act
            first_ = act.split(" ")[0]
            said = f"{name} {'were' if more_ or name in ('we', 'they', 'you') else 'was'} {act[3:] if first_ == 'be' else doing(act)}" if first_ == "be" or going and first_ not in KEEPS else f"{name} {did(act)}"
            out.append(f"{said[:1].upper() + said[1:]}.")
            start = n
            break
    return out


def on_foot(act: str) -> str:
    """One walks along a road and through a forest: 골목길을 걷다 has no word for it."""
    act = re.sub(rf"^(walk|run|stroll|wander|drive) the {WAYS_ALONG}$", r"\1 along the \2", act)
    return re.sub(r"^(walk|run|stroll|wander|pass) the ((?:\w+ )*(?:forest|field|park|town|village|city|garden|desert|market|woods|alley))$", r"\1 through the \2", act)


def tails(memory: Memory, sentence: str) -> list[str]:
    """The sentence, and what it says after a comma. What stands before the comma and has no verb of its own only sets the scene."""
    rests = [sentence[m.end():] for m in re.finditer(r", ?(?=\S+ \S+)", sentence)]
    last = sentence.split(",")[0].split(" ")[-1] if rests else ""
    scene = rests and not any(verb_known(memory, verb) for form in (*THEN, "면", "면서", "며", "은데") for verb in stems(last, form))
    return [*rests, sentence] if scene else [sentence, *rests]


def goes(memory: Memory, text: str, lead: str = "", hero: str = "") -> tuple[str, str, dict[str, str]] | None:
    """The beginning that one sentence tells, or the rest of a sentence of which `lead` is told before: 민수는 시험을 볼 생각인데, …. `hero` is who
    did something in the sentences before."""
    text = text.rstrip("?!… .")
    said, called_ = re.sub(rf"(?:[ ,.…!?]+(?:{NOW}|{THERE}|{ONE}))+$", "", text), {}
    words = tuple(re.sub(r"^(?:어느 날(?: 아침| 밤)?|오늘 아침(?:에)?|어젯밤(?:에)?|(?:옛날(?: 옛적)?|먼 옛날)(?: 어느 날)?(?!\s+집\S*\s)(?=,? (?:\S+ ){0,2}?\S*(?:에|에서|에는)\s))[ ,]*", "", said).replace(",", "").split())
    ahead_ = lambda told_: [0, *(n for n in range(1, len(told_)) if re.search(r"(?:[아어해여와워려켜쳐져]서?|[가나]서|고|자|며|니|다|다가|는데|던)$", told_[n - 1]) or told_[n - 1][-1] in "가나펴서" and any(verb_known(memory, verb) for verb in stems(told_[n - 1], "아")))]  # where what was said last may begin
    if got := next((got for start in ahead_(words) if (got := noticed(memory, words[start:]))), None):
        by, how, told_, what = got
        thing = part.thing if by and (part := topic(memory, by)) else None
        who = whose(by) or (thing.the if thing else by[-1][:-1] and "they" if by else "I")
        if name := next((ko for ko, en in CALLED.items() if en == re.split("[ ,]", who)[0]), None) or (by[-1][:-1] if by and who == "they" else None):
            called_ = dict.fromkeys(("they", "them", "their", who), name)
        what_ = what.who.one if what.who.several is False and not what.who.folk and what.who.words and countable(memory, what.who.words[0]) == "one" and not what.who.lone and not what.who.one.startswith(("something", "somebody")) else ""
        en = f"{who} {how} {an(what_) if what_ else (whose(told_) or what.who.the)} {doing(what.act)}"
        return f"{en[:1].upper() + en[1:]}. Suddenly", said + ". 그런데" if said == text else text, called_
    who = whose(words, memory)
    if who is None and len(words) > 1 and re.search(r"[은는이가]$", words[0]) and cased(memory, words[:1]) is None and named(memory, words[0]) is None and adverb(memory, words[0]) is None and before(memory, words[0]) is None \
            and not any(verb_known(memory, verb) for form in OF for verb in stems(words[0], form)):  # 지훈이는: a name
        called_ = {w: words[0][:-1] for w in ("they", "them", "their")}
        who, words = "they", words[1:]
    for start in ahead_(words):  # where the whole is not understood, what was said last will do
        if got := beginning(memory, words[start:]):
            act, thing, whole, going = got
            if act == "do" or act == "be" and thing is None:  # 있었어요 by itself
                continue
            if start and thing is not None:  # 나는 학교에 갔는데, 문이 잠겨 있었다: it is the door that was locked
                who = whose(words[start:])
            if who is None and thing is None and (start or re.match(r"\S+[은는] ", lead)):  # whom the rest is about has been said before
                thing = part.thing if start and (part := topic(memory, words[:start])) or lead and (part := topic(memory, tuple(lead.replace(",", "").split()[:1]))) else None
                if thing is not None and not thing.folk and (act.split(" ")[0] in ALIVE or act == "wake up") and not (thing.words and speak.living(memory, memory.texts[thing.words[0]])):
                    if act != "wake up":
                        return None
                    thing = None  # 알람이 울려서 깼어: who tells it did
            who = thing.the if thing and thing.one in events() else who or (thing.the if thing else "I")
            if name := next((ko for ko, en in CALLED.items() if en == re.split("[ ,]", who)[0]), None):
                called_ = dict.fromkeys(("they", "them", "their", who), name)
            ahead = when_it_was(memory, lead)[1]
            ahead = ahead.partition(", ")[2] if where_it_was(memory, ahead + text) else ahead
            did_ = who if thing is None or thing.folk or thing.words and speak.living(memory, memory.texts[thing.words[0]]) and any(w.endswith(("은", "는")) for w in words[start:]) else hero  # no sound listens, and no box opens itself
            told_ = told_before(memory, (*(w for w in ahead.replace(",", " ").split()), *words[:start]), did_, did_ in ("we", "they") or bool(did_) and thing is not None and did_ == who and (thing.several or thing.folk)) if start or ahead.strip() else []
            if act == "be" and thing is not None and not going:  # 작은 편지가 있었다: it was there
                en = f"there {'were' if thing.several else 'was'} {thing.more if thing.several else an(thing.one)}"
                return (" ".join([*told_, f"{en[:1].upper() + en[1:]}. Suddenly"]), said + ". 그런데" if said == text else text, called_) if whole else (" ".join([*told_, f"When {en}..."]), said, called_)
            more_ = who in ("we", "they") or thing is not None and who == thing.the and thing.one != thing.more and (thing.several or thing.every or thing.folk)
            act = on_foot(act)
            act = f"see {act[8:]}" if act.startswith("look at ") and not going else "say something" if act == "talk to people" else act  # 고양이를 보았다: one has seen it
            denied, _, act_ = act.partition(" ")
            act = "listen to " + act[5:] if going and act.startswith("hear ") else act
            en = f"{who} {('were ' if more_ else 'was ') + doing(act)}" if going else f"{who} {did(act)}"
            if denied in ("never", "cannot", "almost") and act_:  # 우산을 챙기지 않았다
                en = f"{who} almost {did(act_)}" if denied == "almost" else f"{who} could not {act_}" if denied == "cannot" else f"{who} {'were' if more_ else 'was'} not {act_[3:]}" if act_.startswith("be ") else f"{who} did not {act_}"
                act = act_
            en = re.sub(r"(?<= )was(?= )", "were", en, count=1) if more_ and not going and act.startswith("be ") else en
            return (" ".join([*told_, f"{en[:1].upper() + en[1:]}. Suddenly"]), said + ". 그런데" if said == text else text, called_) if whole else (" ".join([*told_, f"When {en}..."]), said, called_)
    return None


def beginning(memory: Memory, words: tuple[str, ...]) -> tuple[str, Thing | None, bool, bool] | None:
    """What happened, to whom, whether that was a sentence of its own, and whether it went on."""
    got, whole = None, False
    if words[-1:] == ("때",):
        got = clause(memory, words[:-1], ("을", "았을"), seen=True)
    elif len(words) > 2 and words[-1] in (*ON_A, "찰나", "찰나에") and words[-2].endswith(("려는", "려던")) and (got := clause(memory, words[:-1], ("려는", "려던"), seen=True)) is not None:
        got = replace(got, mood="about", going=False)
    elif len(words) > 2 and words[-1] in ON_A and (got := clause(memory, words[:-1], ("던", "은", "는", "았던"), seen=True)) is not None:
        pass
    elif words[-1:] == ("나서",):
        got = clause(memory, words[:-1], ("고",), seen=True)
    elif words and (told_ := next(((x, so, form) for form in (*THEN, *SAID) for verb in stems(words[-1], form) if verb in (*BECOMES, "물들다") and (x_ := turned(memory, words[:-1], verb)) for x, so in [x_]), None)):  # 커피가 파랗게 변했다
        return told_[1], told_[0], told_[2] not in THEN, False
    elif words:
        got = next((c for form in THEN if stems(words[-1], form) and (c := clause(memory, words, (form,), seen=True))), None)
        got, whole = (got, False) if got else (clause(memory, words, SAID, seen=True), True)
    if got is None:
        return None
    if got.mood == "start" and got.act.startswith("be ") and suffered(got.act.split(" ")[1]):  # 소리가 들려오기 시작했다
        got = replace(got, mood="")
    so = {"start": f"start {doing(got.act)}", "stop": f"stop {doing(got.act)}", "about": f"be about to {got.act}", "want": f"want to {got.act}", "must": f"have to {got.act}", "can": f"be able to {got.act}",
          "never": f"never {got.act}", "cannot": f"cannot {got.act}", "almost": f"almost {got.act}"}
    return so.get(got.mood, got.act), got.who, whole, got.going and got.mood not in ("about", "never", "cannot", "almost")


@lru_cache(maxsize=1)
def events() -> frozenset[str]:
    """What happens by itself, by the name it has as the one that does it: the power, a fire."""
    return frozenset(event.split(": ")[0] for event in table()["alone"].values())


def whose(words: tuple[str, ...], memory: Memory | None = None) -> str | None:
    """Who the tale is about, where it is somebody the teller knows."""
    for k, word in enumerate(words):
        if memory is not None and word[-1] in "이가" and words[k + 2: k + 3] and words[k + 1] not in nouns(memory) and any(verb in taking() for form in OF for verb in stems(words[k + 1], form)) \
                and any((part := cased(memory, (w,))) is not None and part.case in ("이", "은") for j, w in enumerate(words) if j != k):  # 우주선은 누나가 만든 것처럼: it is told of the ship
            continue
        if word == "나는" and k and (words[k - 1][-1] in "을를로게이가" or k == len(words) - 1):  # 하늘을 나는: that flies, and not I
            continue
        if k and (words[k - 1] in ("그", "저", "이", "어떤", "어느", "웬", "한", "모든", "이웃집", "옆집") or words[k - 1] in NUMBERS and words[k - 1] != "네"):
            continue
        for end in ("이", "가", "은", "는", ""):
            if not end and words[k + 1: k + 2] and words[k + 1].startswith(("집", "댁", "방", "생일", "선물", "가방", "회사", "차", "옷")):  # 작은어머니 집에: it is her house, and somebody else came to it
                continue
            if word.endswith(end) and (who := table()["me"].get(base := word.removesuffix(end) if end else word) or table()["me"].get(re.sub(r"^(?:큰|작은|막내|둘째|셋째|첫째)(?=\S\S)", "", base) if "아버지" not in base and "어머니" not in base and "엄마" not in base else "")) and (particle(base, PAIRS[end]) == word if end else word not in POINTING):  # 나이 is no "나"
                return who
    return None


def missed(memory: Memory, text: str) -> str | None:
    """The first word that is neither known as a noun with its particle nor as a word that says how, nor as a form of a verb."""
    for word in re.sub(r"[?!.,…\"'“”‘’]", " ", text).split():
        if word in ("만약", "만약에", "만일", "어느", "어떤", "수", "줄", "하면", "것", "일이", "무슨", "왜") or re.match(r"(?:방법|아이디어|무엇|뭐|뭘|무얼|어떻|어떨|어디|누구|될|생각|상상|떠올|말해|알려|보세요|봐|보자|볼까|주세요|줘|문제를|이유|까닭)", word) or adverb(memory, word) is not None:
            continue
        if not known(memory, word):
            return word
    return None
