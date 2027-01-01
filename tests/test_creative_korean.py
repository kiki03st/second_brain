"""Whole questions in Korean and answers told in Korean: the forms words take, what a question means, and how an answer is said."""

import re
import string

import pytest

from brain import create as command
from brain.calc.creative import asked, hangul, hear, speak, spin, stage
from brain.calc.creative.asked import readings
from brain.calc.creative.hangul import inflect, particle, stems
from brain.calc.creative.memory import Memory
from brain.calc.creative.words import UNSAID_KO

NAMES = {
    "bed": "침대", "tent": "텐트", "closet": "옷장", "king": "왕", "alien": "외계인", "moon": "달", "river": "강", "castle": "성", "crow": "까마귀", "whale": "고래", "bicycle": "자전거", "candle": "양초",
    "elephant": "코끼리", "bathtub": "욕조", "teapot": "찻주전자", "sky": "하늘", "chocolate": "초콜릿", "pillow": "베개", "raft": "뗏목", "nightmare": "악몽", "parachute": "낙하산", "litter": "쓰레기", "wheel": "바퀴",
}


def named():
    """What gives everything a question here may speak of a Korean name in the small world."""
    return [order for en, ko in NAMES.items() for order in (f"insert into name select id, '{ko}' from word where text = '{en}'", f"insert into ko values ('{ko}', '명사', 1, 0, '{en}', '', '', '{en}')")]


@pytest.fixture
def memory(world_file, alter):
    return Memory(alter(world_file, *named()))


# ---- the forms words take


@pytest.mark.parametrize("word, which, said", [
    ("우산", "은", "우산은"), ("의자", "은", "의자는"), ("연필", "으로", "연필로"), ("성", "으로", "성으로"), ("바다", "과", "바다와"), ("나", "이", "내가"), ("너", "의", "네"), ("키 큰 나", "이", "키 큰 내가"),
    ("boat", "이", "boat이(가)"), ("우산(umbrella)", "을", "우산(umbrella)을"), ("의자", "이라는", "의자라는"), ("우산", "이라는", "우산이라는"), ("자유", "이여", "자유여"), ("기억", "이여", "기억이여"), ("의자", "이었다", "의자였다"),
    ("'옷장을'", "이라는", "'옷장을'이라는"),
    ("UFO", "이", "UFO가"), ("TV", "을", "TV를"), ("LED", "은", "LED는"), ("HTML", "을", "HTML을"), ("PC", "으로", "PC로"), ("A4", "을", "A4를"), ("3", "을", "3을"), ("10", "이", "10이"), ("100", "으로", "100으로"),
    ("그루", "이나", "그루나"), ("명", "이나", "명이나"),
])
def test_a_particle_goes_by_the_last_sound(word, which, said):
    assert particle(word, which) == said


@pytest.mark.parametrize("verb, forms", [  # does, that does, who has done, to be done, and so, did, if
    ("가다", "간다 가는 간 갈까 가서 갔다 가면"), ("먹다", "먹는다 먹는 먹은 먹을까 먹어서 먹었다 먹으면"), ("놀다", "논다 노는 논 놀까 놀아서 놀았다 놀면"), ("걷다", "걷는다 걷는 걸은 걸을까 걸어서 걸었다 걸으면"),
    ("파묻다", "파묻는다 파묻는 파묻은 파묻을까 파묻어서 파묻었다 파묻으면"), ("돕다", "돕는다 돕는 도운 도울까 도와서 도왔다 도우면"), ("줍다", "줍는다 줍는 주운 주울까 주워서 주웠다 주우면"),
    ("입다", "입는다 입는 입은 입을까 입어서 입었다 입으면"), ("짓다", "짓는다 짓는 지은 지을까 지어서 지었다 지으면"), ("부르다", "부른다 부르는 부른 부를까 불러서 불렀다 부르면"),
    ("따르다", "따른다 따르는 따른 따를까 따라서 따랐다 따르면"), ("쓰다", "쓴다 쓰는 쓴 쓸까 써서 썼다 쓰면"), ("모으다", "모은다 모으는 모은 모을까 모아서 모았다 모으면"), ("하다", "한다 하는 한 할까 해서 했다 하면"),
    ("보다", "본다 보는 본 볼까 봐서 봤다 보면"), ("마시다", "마신다 마시는 마신 마실까 마셔서 마셨다 마시면"), ("비다", "빈다 비는 빈 빌까 비어서 비었다 비면"), ("되다", "된다 되는 된 될까 돼서 됐다 되면"),
    ("쓸모가 없다", "쓸모가 없다 쓸모가 없는 쓸모가 없은 쓸모가 없을까 쓸모가 없어서 쓸모가 없었다 쓸모가 없으면"),
])
def test_a_verb_takes_its_endings(verb, forms):
    said = [inflect(verb, ending) for ending in ("ㄴ다", "는", "은", "을까", "아서", "았다", "면")]
    before = verb.rpartition(" ")[0]
    assert said == [f"{before} {form}".strip() for form in re.sub(f"{before} " if before else "$^", "", forms).split()]


@pytest.mark.parametrize("verb, ending, said", [
    ("빨갛다", "은", "빨간"), ("빨갛다", "아지다", "빨개지다"), ("좋다", "아지다", "좋아지다"), ("얇다", "아서", "얇아서"), ("푸르다", "아서", "푸르러서"), ("먹다", "라고", "먹으라고"), ("놀다", "라고", "놀라고"), ("먹다", "ㅂ니다", "먹습니다"),
    ("팔다", "ㅂ니다", "팝니다"), ("재미있다", "ㄴ다", "재미있다"), ("춥다", "ㄴ가", "추운가"), ("춥다", "지 않다", "춥지 않다"), ("살다", "는 법", "사는 법"), ("먹다", "을 때마다", "먹을 때마다"),
    ("살다", "느니", "사느니"), ("먹다", "느니", "먹느니"),
])
def test_endings_that_go_their_own_way(verb, ending, said):
    assert inflect(verb, ending) == said


def test_every_verb_of_the_tables_comes_back_from_every_form():
    verbs = sorted(v for v in {ko.split(" ")[-1] for ko in hear.lasts()} | {v.split(" ")[-1] for v in hear.taking()} if v.endswith("다"))
    lost = [(v, e) for v in verbs for e in dict.fromkeys((*hear.IF, *hear.SAID, *hear.OF, *hear.THEN, "게", "지", "기", "려면", "도록", "아야")) if v not in stems(inflect(v, e).split(" ")[-1], e)]
    assert len(verbs) > 500 and lost == []


# ---- the tables


def places(text):
    return {m[1] or m[2] for m in speak.OPEN.finditer(text)}


@pytest.mark.parametrize("kind", ["whatif", "why", "improve", "added", "next", "so", "ask", "poem", "story"])
def test_a_korean_frame_takes_up_only_what_the_english_one_has(kind):
    for english, korean in speak.told()[kind].items():
        have = places(english)
        want = {{"in": "in", "inl": "in", "ine": "in", "in2": "in2", "inl2": "in2"}.get(m[1], m[1]) for m in speak.FILL.finditer(korean)}
        assert want <= have and (want or hangul.HANGUL.search(korean)) and korean.count("{") == korean.count("}"), (english, korean)


def test_what_one_does_is_told_as_dictionaries_have_it():
    told = speak.told()
    verbs = [verb for value in told["acts"].values() for part in value.split("; ") for verb in [part.partition(": ")[2] or part]]
    assert [v for v in (*verbs, *told["alone"].values(), *told["whole"].values(), *told["so_is"].values()) if not v.endswith("다")] == []


def test_no_name_that_is_left_out_stands_in_the_tables():
    told = speak.told()
    assert UNSAID_KO.isdisjoint((*told["nouns"].values(), *told["fixed"].values(), *told["added"].values()))


# ---- how an answer is said


@pytest.mark.parametrize("kind, english, korean", [
    ("whatif", "cats would lose their jobs", None), ("whatif", "people would pay cats to sleep for them", "사람들이 고양이들에게 돈을 주고 대신 자게 할 것이다"), ("whatif", 'there would be posters that say "bring back sleep"', "'잠을 돌려 달라'는 벽보가 나붙을 것이다"),
    ("why", "they have lost a bet with a moth", "나방과 내기를 했다가 졌기 때문이다"), ("why", "a king is chasing it", "왕이 그것을 쫓고 있기 때문이다"), ("ask", "would an umbrella float in honey?", "우산은 꿀에 뜰까?"), ("ask", "can you open an umbrella on the moon?", "달에서 우산을 펼 수 있을까?"),
    ("improve", "an umbrella that runs on old coffee", "식은 커피로 움직이는 우산"), ("improve", "an umbrella that folds out into a tent", "펼치면 텐트가 되는 우산"), ("next", "my umbrella grew wings", "우산에 날개가 돋았다"),
    ("next", "the king grew wings", "왕에게 날개가 돋았다"), ("next", "that my umbrella floated up into the air", "우산이 공중으로 떠올랐다"), ("so", "a bathtub full of candles", "양초가 가득한 욕조"),
    ("whatif", "zebras would sleep for a living", None), ("whatif", "every film would begin with the end", "영화마다 끝 장면부터 시작할 것이다"), ("whatif", "the way to castles would take three days", "성까지 가는 데 사흘이 걸릴 것이다"),
    ("whatif", "umbrellas would go on strike", "우산이 파업을 할 것이다"), ("whatif", "I would be afraid of my own reflection", "나는 거울에 비친 내 모습을 무서워할 것이다"), ("whatif", "a king would be blamed for painting the moon green", "달을 초록색으로 칠했다고 왕이 비난을 받을 것이다"),
    ("whatif", "all songs about the moon would have to be rewritten", "달에 대한 노래를 모두 고쳐 써야 할 것이다"),
])
def test_an_answer_is_said_by_its_frame(memory, kind, english, korean):
    assert speak.say(memory, kind, english) == korean


@pytest.mark.parametrize("english, korean", [
    ("eat more honey", "꿀을 더 많이 먹다"), ("eat less honey", "꿀을 덜 먹다"), ("riding a bicycle at night", "밤에 자전거를 타다"), ("help kings sleep better", "왕이 더 잘 자게 돕다"), ("make a tent warmer", "텐트를 더 따뜻하게 하다"),
    ("stop cats from stealing honey", "고양이가 꿀을 훔치지 못하게 하다"), ("protect cats from kings", "왕에게서 고양이를 지키다"), ("protect a castle from the river", "강에서 성을 지키다"), ("teach a cat to sing", "고양이에게 노래하는 법을 가르치다"),
    ("wave at every king", "모든 왕에게 손을 흔들다"), ("walk to the castle", "성까지 걸어가다"), ("go near the castle", "성 근처에 가다"), ("go near it", "그 근처에 가다"), ("be birds", None), ("frobnicate the moon", None),
])
def test_what_one_does_is_said_with_the_particles_the_verb_wants(memory, english, korean):
    said = speak.act(memory, english)
    assert (said.text if said else None) == korean


@pytest.mark.parametrize("english, korean", [
    ("a sleeping crow", "자는 까마귀"), ("the singing king", "노래하는 왕"), ("burning candles", "타는 양초"), ("a stray cat", "길고양이"), ("people in wheelchairs", "휠체어를 탄 사람들"), ("every whale", "모든 고래"),
])
def test_a_name_has_before_it_what_is_said_of_it(memory, english, korean):
    assert speak.name(memory, english).text == korean


@pytest.mark.parametrize("english, korean", [
    ("throw umbrellas high", "우산을 높이 던지다"), ("eat honey slowly every night", "밤마다 꿀을 천천히 먹다"), ("eat honey slowly instead of candles", "양초 대신 꿀을 천천히 먹다"), ("sleep well", "잘 자다"),
])
def test_how_something_is_done_stands_right_before_the_verb(memory, english, korean):
    assert speak.act(memory, english).text == korean


def test_an_invention_does_things_for_somebody():
    does = lambda verb: speak.Word(verb, verb=True).put("는*")
    assert (does("우산이 새지 않게 하다"), does("물을 저장하다"), does("잠을 자게 돕다")) == ("우산이 새지 않게 해 주는", "물을 저장하는", "잠을 자게 돕는")


@pytest.mark.parametrize("english, korean", [
    ("take swimming lessons", "수영을 배우다"), ("running a marathon", "마라톤을 뛰다"), ("take the cat home", "고양이를 집에 데려가다"), ("take the umbrella home", "우산을 집에 가져가다"),
    ("take the king", "왕을 데려가다"), ("take the umbrella", "우산을 가져가다"), ("bring a cat", "고양이를 데려오다"), ("call the king", "왕에게 전화하다"), ("call the cat", "고양이를 부르다"),
    ("lose a lot of umbrellas", "우산을 많이 잃어버리다"), ("steal too many pillows", "베개를 너무 많이 훔치다"), ("won first prize", "일 등 상을 타다"), ("make cookies", "쿠키를 굽다"),
])
def test_what_one_does_is_said_as_people_say_it(memory, english, korean):
    assert speak.act(memory, english).text == korean


@pytest.mark.parametrize("english, korean", [
    ("two umbrellas", "우산 두 개"), ("three cats", "고양이 세 마리"), ("the first umbrella", "첫 우산"), ("several beds", "여러 침대"), ("two hours", "두 시간"), ("as", None),
])
def test_how_many_there_are_is_counted_as_one_counts_such_things(memory, english, korean):
    said = speak.name(memory, english)
    assert (said.text if said else None) == korean


@pytest.mark.parametrize("kind, english, korean", [
    ("solve", "borrow an umbrella from the neighbors, and if that does not help, turn it into a treasure hunt", "이웃집에서 우산을 빌리기, 그래도 안 되면 보물찾기로 만들어 버리기"),
    ("bright", "that was my sport for today, and who knows what else will come of it", "오늘 운동은 이걸로 됐다. 거기서 또 무엇이 생길지 누가 알겠는가"),
    ("feels", "I feel like a fish in a bicycle shop, and I do not know where to put my hands", "자전거 가게에 들어간 물고기가 된 기분이다. 두 손을 어디에 두어야 할지 모르겠다"),
    ("title", "Dear Umbrella, Part Two", "우산에게, 2부"), ("title", "Just an Umbrella, or Dear Whale", "그냥 우산, 또는 고래에게"),
    ("evoke", "a show in which cats ride bicycles, to the music of an orchestra of crows", "고양이들이 자전거를 타는 무대, 음악은 까마귀들로 이루어진 악단이 맡는다"),
    ("solve", "borrow a gizmo from the neighbors, and film it for everybody who has the same problem", None),
])
def test_a_thought_that_goes_on_is_told_with_what_it_goes_on_with(memory, kind, english, korean):
    assert speak.say(memory, kind, english) == korean


@pytest.mark.parametrize("kind", ["solve", "bright", "feels", "evoke", "experiment", "title"])
def test_every_way_of_going_on_can_be_told(kind):
    assert len(speak.endings(kind)) == sum(len(spin.TAILS[sort]) for sort in (kind, *(("design",) if kind == "solve" else ())))


def test_who_flies_is_not_taken_for_me():
    assert speak.Word("날다", verb=True).put("는") == "하늘을 나는" and speak.Word("날다", verb=True).put("을 수") == "날 수"


@pytest.mark.parametrize("english, korean", [
    ("play basketball", "농구를 하다"), ("play the piano", "피아노를 치다"), ("play chess", "체스를 두다"), ("play tag", "술래잡기를 하다"), ("play the violin", "바이올린을 켜다"), ("play the trumpet", "트럼펫을 불다"),
])
def test_one_plays_every_game_and_every_instrument_in_its_own_way(memory, english, korean):
    said = speak.act(memory, english)
    assert said is None and english.split(" ")[-1] not in memory.ids or said.text == korean


def test_this_one_and_that_one(memory):
    assert [speak.name(memory, one).text for one in ("this castle", "that king", "these umbrellas")] == ["이 성", "그 왕", "이 우산"]
    assert [speak.name(memory, one).text for one in ("the cat's umbrella", "the king's castle", "a piece of cake")] == ["고양이의 우산", "왕의 성", "케이크 한 조각"]


def test_people_are_somebody_however_they_are_called(memory):
    assert all(speak.living(memory, who) for who in ("people in wheelchairs", "lonely old people", "deaf people", "whoever they like", "kings", "sleeping crows")) and not speak.living(memory, "a bed for people")


def test_who_dreams_of_doing_something_dreams_no_doing(memory):
    assert speak.say(memory, "whatif", "people would dream of laughing every night") == "사람들이 밤마다 웃는 꿈을 꿀 것이다"


def test_things_go_by_the_names_the_question_gave_them(memory):
    own = speak.Own(things={"umbrella": "양산", "umbrellas": "양산"}, acts={"sleep": "단잠을 자다"})
    assert speak.say(memory, "ask", "would an umbrella float in honey?", own) == "양산은 꿀에 뜰까?"
    assert speak.say(memory, "whatif", "people would pay cats to sleep for them", own) == "사람들이 고양이들에게 돈을 주고 대신 단잠을 자게 할 것이다"


def test_an_invention_for_a_purpose_says_it_as_it_was_asked(memory):
    own = speak.Own(goal="방을 시원하게 하다")
    assert speak.say(memory, "improve", "a robot cat that frobnicates the attic", own) == "방을 시원하게 해 주는 로봇 고양이"
    assert speak.say(memory, "improve", "a robot cat that frobnicates the attic") is None


def test_a_story_is_told_whole_or_not_at_all(memory):
    first = "The king had lost a bet and had to look after a teapot for a year."
    assert (told := speak.story(memory, first)) and "왕" in told and "찻주전자" in told and told.endswith(".")
    assert speak.story(memory, f"{first} Then something nobody has a frame for happened.") is None


@pytest.mark.parametrize("english, korean", [
    ("how many cats would it take to build a castle?", "성을 만들려면 고양이가 몇 마리나 필요할까?"), ("how many kings would fit into a teapot?", "찻주전자 안에 왕이 몇 명이나 들어갈까?"),
    ("how many umbrellas would fit into a whale?", "고래 안에 우산이 몇 개나 들어갈까?"),
])
def test_things_are_counted_by_what_one_counts_them_by(memory, english, korean):
    assert speak.say(memory, "ask", english) == korean
    assert [speak.Word(ko).counted for ko in ("책", "소나무", "자전거", "양말", "구름")] == ["몇 권이나", "몇 그루나", "몇 대나", "몇 켤레나", "몇 개나"]


def test_a_colour_is_told_as_one_tells_it(memory):
    assert speak.say(memory, "whatif", "people would close their eyes to remember how blue the sky was") == "사람들이 하늘이 얼마나 파랬는지 떠올리려고 눈을 감을 것이다"
    assert speak.say(memory, "whatif", "people would close their eyes to remember how green the sky was") == "사람들이 하늘이 얼마나 초록색이었는지 떠올리려고 눈을 감을 것이다"


def test_blame_goes_from_one_to_the_next(memory):
    told_ = speak.story(memory, "One night the river began to sing, so loud that even the moon woke up. The neighbors blamed the cat. The cat blamed the umbrella.")
    assert told_ == "어느 날 밤 강이 노래하기 시작했다. 어찌나 시끄러운지 달까지 잠에서 깼다. 이웃들은 고양이 탓을 했다. 고양이는 우산 탓을 했다."


# ---- what a question means


@pytest.mark.parametrize("kind, asked, english", [
    ("whatif", "고양이가 말을 할 수 있다면?", "What if cats could talk?"), ("whatif", "만약에 고양이가 말을 할 수 있다면 어떻게 될까요?", "What if cats could talk?"), ("whatif", "우산이 없다면?", "What if there were no more umbrellas?"),
    ("whatif", "아무도 자지 않는다면?", "What if nobody slept?"), ("whatif", "달이 초콜릿으로 만들어졌다면?", "What if the moon were made of chocolate?"), ("whatif", "하늘에서 꿀이 내린다면?", "What if it rained honey?"),
    ("whatif", "코끼리가 고양이만큼 작다면?", "What if elephants were as small as cats?"), ("whatif", "고양이가 자전거를 탄다면 어떻게 될까?", "What if cats rode bicycles?"), ("whatif", "고양이가 날지 못한다면?", "What if cats could not fly?"),
    ("why", "우산이 모두 사라졌다. 왜 그럴까?", "All the umbrellas disappeared."), ("why", "왜 아무도 성에 가지 않을까?", "Nobody goes to castles."), ("why", "고양이는 왜 밤마다 노래를 부를까?", "The cats sing every night."),
    ("next", "옷장을 열었더니...", "When I opened the closet..."), ("next", "내가 성에 갔을 때", "When I went to the castle..."), ("next", "왕은 옷장을 열었다. 그런데...", "The king opened the closet. Suddenly"),
    ("improve", "고양이가 옷장에 들어가지 못하게 하는 장치", "stop cats from going into closets"), ("improve", "방을 시원하게 하는 물건", "make rooms cooler"), ("improve", "사람들이 잠을 더 잘 자게 하려면?", "help people sleep better"),
    ("improve", "어떻게 하면 왕을 웃게 할 수 있을까?", "make kings laugh"),
])
def test_a_korean_question_is_put_into_english(memory, kind, asked, english):
    assert (heard := hear.read(memory, kind, asked)) and heard.text == english


def test_a_things_history_is_told_once_and_what_it_is_like_always(world_file, alter):
    memory = Memory(alter(world_file, *named(), ("insert into ko values (?, '동사', 1, 0, ?, '', '', ?)", ("접다", "fold", "fold"))))
    called = lambda words, en: hear.called(memory, tuple(words.split()), en)
    folded = called("접은 우산을", "The king found the umbrella.")
    assert folded["umbrella"] == folded["umbrellas"] == folded["another umbrella"] == "우산"  # 접은 우산: which one it is has been told
    laughing = called("웃는 우산을", "The king found the umbrella.")
    assert laughing["umbrella"] == "웃는 우산" and laughing["another umbrella"] == "우산"
    assert called("이웃집 고양이가", "The neighbor's cat meows every night.")["neighbor's cat"] == "이웃집 고양이"


@pytest.mark.parametrize("asked, english", [
    ("내가 왕이라면?", "What if I were a king?"), ("고양이가 왕이라면?", "What if cats were kings?"), ("달이 우산이라면?", "What if the moon were an umbrella?"), ("우산이 살아 있다면?", "What if umbrellas were alive?"),
    ("우산이 살아난다면?", "What if umbrellas came to life?"), ("우산이 성만 하다면?", "What if umbrellas were the size of castles?"), ("고양이가 코끼리보다 크다면?", "What if cats were bigger than elephants?"),
    ("키가 3미터라면?", "What if people were 3 meters tall?"), ("내 키가 100미터라면?", "What if I were 100 meters tall?"), ("사람의 눈이 세 개라면?", "What if people had three eyes?"),
    ("고양이의 얼굴이 모두 똑같다면?", "What if cats looked the same?"), ("모든 성이 똑같이 생겼다면?", "What if castles looked the same?"),
    ("언제나 밤이라면?", "What if it were always night?"), ("하루가 48시간이라면?", "What if a day had 48 hours?"), ("일주일이 열흘이라면?", "What if a week had ten days?"),
    ("겨울이 일 년 내내 계속된다면?", "What if it were always winter?"), ("밤이 끝나지 않는다면?", "What if it were always night?"), ("여름이 영원히 가지 않는다면?", "What if it were always summer?"),
    ("시간이 거꾸로 간다면?", "What if time ran backwards?"), ("꿈이 모두 이루어진다면?", "What if dreams came true?"), ("내가 꾼 꿈이 현실이 된다면?", "What if dreams came true?"),
    ("우산이 나무에서 열린다면?", "What if umbrellas grew on trees?"), ("나무에 우산이 열린다면?", "What if umbrellas grew on trees?"), ("성이 바닷속에 있다면?", "What if castles were under water?"),
    ("바닷속에 성이 있다면?", "What if castles were under water?"), ("사람들이 달에 산다면?", "What if people lived on the moon?"), ("고양이와 까마귀가 바뀐다면?", "What if cats and crows changed places?"),
    ("하늘이 파란색이 아니라면?", "What if the sky were not blue?"),
    ("왕과 고양이가 역할을 바꾼다면?", "What if kings and cats changed places?"), ("내가 고양이와 몸이 바뀐다면?", "What if cats and I changed places?"),
])
def test_what_is_something_else_or_somewhere_else_is_heard(memory, asked, english):
    assert (heard := hear.read(memory, "whatif", asked)) and heard.text == english


def test_what_says_what_a_thing_is_runs_together_with_no_consonant():
    said = lambda verb: (inflect(verb, "았다"), inflect(verb, "아서"), inflect(verb, "던"))
    assert said("파란색이다") == ("파란색이었다", "파란색이어서", "파란색이던") and said("먼지투성이다") == ("먼지투성이였다", "먼지투성이여서", "먼지투성이던") and said("붙이다")[0] == "붙였다"


def test_what_shines_is_said_as_going_on(memory):
    word = speak.Word("빛나다", verb=True)
    assert (word.put("ㄴ"), word.put("ㄴ지를"), word.put("다"), word.put("지 않던")) == ("빛나는", "빛나는지를", "빛난다", "빛나지 않던") and speak.Word("달다", verb=True).put("ㄴ") == "단"


def test_a_question_keeps_the_words_it_was_asked_in(memory):
    heard = hear.read(memory, "whatif", "고양이가 자전거를 탄다면?")
    assert heard.own.things["cats"] == "고양이" and heard.own.things["bicycle"] == "자전거" and heard.own.acts["ride bicycles"] == "자전거를 타다" and heard.begins is None
    assert hear.read(memory, "improve", "고양이가 옷장에 들어가지 못하게 하는 장치").own.goal == "고양이가 옷장에 들어가지 못하게 하다"
    assert hear.read(memory, "next", "왕은 옷장을 열었다. 그런데...").begins == "왕은 옷장을 열었다. 그런데"


@pytest.mark.parametrize("kind, asked, english", [
    ("whatif", "만약 고양이가 말을 할 수 있다면, 세상은 어떻게 변할까?", "What if cats could talk?"), ("whatif", "지금이 밤이라면?", "What if it were night?"), ("whatif", "옷장에 바퀴를 달면 어떻게 될까?", "What if closets had wheels?"),
    ("whatif", "왕이 하늘을 나신다면?", "What if kings flew?"), ("whatif", "왕이 성에 안 오신다면 어떻게 될까?", "What if kings never came to castles?"), ("whatif", "우리가 외국에서 산다면?", "What if people lived abroad?"),
    ("why", "이상한 일이 생겼어요. 우산이 저절로 움직였어요. 왜 그럴까요?", "The umbrella moved by itself."), ("why", "우산이 모두 사라졌어. 이유는 무엇일까?", "All the umbrellas disappeared."),
    ("next", "고양이가 자고 있었다. 갑자기 옷장이 열렸다.", "A cat was sleeping. The closet opened. Suddenly"), ("next", "왕이 옷장을 열었어. 이제 무슨 일이 벌어질지 궁금한데 이야기해줘.", "A king opened the closet. Suddenly"),
    ("next", "내 옆에 있던 고양이가 일어났다.", "A cat next to me woke up. Suddenly"), ("why", "아무도 성 근처에 가지 않아요. 왜일까요?", "Nobody goes near castles."),
    ("why", "우산은 왜 밤에 색이 변하나요?", "The umbrella changed color."), ("whatif", "고양이들이 색깔이 바뀐다면?", "What if cats changed color?"), 
    ("why", "까마귀가 왕을 따라 걸었어. 왜 그럴까?", "The crow walked behind the king."), ("whatif", "강을 따라 걷는다면?", "What if people walked along rivers?"),
    ("whatif", "시간이 거꾸로 흐르는 세상에 살고 있다면?", "What if time ran backwards?"), ("whatif", "내가 투명 인간이라면?", "What if I were an invisible man?"), ("why", "혹시 왜 고양이가 울었을까?", "The cat cried."),
    ("whatif", "하늘에서 눈 대신 초콜릿이 내린다면?", "What if it rained chocolate instead of snow?"), ("next", "왕이 버스 정류장에 서 있었다.", "A king was standing at the bus stop. Suddenly"),
    ("next", "왕은 성에서 돌아오는 길, 우산을 발견했다.", "The king found the umbrella on the way back from the castle. Suddenly"), ("improve", "텐트를 접는 시간이 너무 오래 걸려요. 더 빨리 접는 방법", "fold tents faster"),
    ("next", "고양이가 성에 앉아 무엇을 찾고 있었어.", "A cat sat on the castle. The cat was looking for something. Suddenly"),
])
def test_a_question_may_be_asked_in_many_ways(memory, kind, asked, english):
    assert (heard := hear.read(memory, kind, asked)) and heard.text == english


@pytest.mark.parametrize("asked, english", [
    ("숲속에 고양이 한 마리가 살고 있었다. 왕이 옷장을 열었다. 그런데", "A cat was living in the forest. A king opened the closet. Suddenly"),
    ("방안에서 고양이가 자고 있었다.", "A cat was sleeping in the room. Suddenly"),
    ("옛날 숲속에 고양이 한 마리가 살았어요.", "A cat lived in the forest. Suddenly"),  # that long ago, and no old forest
    ("먼 옛날 산속에 왕이 살았다.", "A king lived in the mountains. Suddenly"),
    ("숲 속에 고양이가 자고 있었다.", "A cat was sleeping in the forest. Suddenly"),
    ("이상한 옷장이 열려서 깼어.", "I woke up. Suddenly"),  # and not the closet
])
def test_a_beginning_of_several_sentences_is_told_whole(memory, asked, english):
    assert (heard := hear.read(memory, "next", asked)) and heard.text == english


def test_one_walks_along_a_river_and_behind_a_king(memory):
    assert [hear.cased(memory, tuple(said.split(" "))).where for said in ("강을 따라", "왕을 따라", "밤에 따라")] == ["along", "behind", "depending on"]


def test_a_word_of_if_may_stand_in_the_middle(memory):
    heard = hear.read(memory, "whatif", "고양이에게 만약 말을 할 수 있다면 뭐라고 할까?")
    assert heard.text == "What if people could talk to cats?" and heard.own.acts["talk to cats"] == "고양이에게 말을 하다"


@pytest.mark.parametrize("asked, english, goal", [  # what is wrong, with and without a word of what is wanted, and in how few words it may be told
    ("양초가 잘 안 켜질 때 어떻게 해야 하나요?", "help candles turn on", "양초가 켜지게 하다"), ("옷장 열기가 힘든데, 쉽게 열 수 있는 방법이 있을까요?", "open closets more easily", "옷장을 더 쉽게 열다"),
    ("열기 쉬운 옷장을 만드는 방법", "open closets more easily", "옷장을 더 쉽게 열다"), ("우산을 오래 쓰는 방법", "help umbrellas last long", "우산을 오래 가게 하다"), ("침대 옮기는 방법", "carry beds", "침대를 옮기다"),
    ("머리가 아플 때 더 좋은 방법은 없을까?", "stop people from having a headache", "머리가 아프지 않게 하다"), ("설거지하기 싫은데 빨리 끝내는 방법", "help people wash dishes faster", "더 빨리 설거지하게 돕다"),
    ("설거지하기 귀찮은데 어떻게 하면 좋을까?", "help people wash dishes more easily", "더 쉽게 설거지하게 돕다"), ("우산이 불편하게 꼬였어요, 어떻게 하면 더 좋게 만들 수 있을까요?", "make umbrellas better", "우산을 더 좋게 만들다"),
])
def test_a_complaint_says_what_is_wanted(memory, asked, english, goal):
    assert (heard := hear.read(memory, "improve", asked)) and (heard.text, heard.own.goal) == (english, goal)


@pytest.mark.parametrize("asked", ["어떻게 하면 좋을까?", "더 좋은 방법 없을까?", "고민이 생겼어, 좋은 방법 없을까?"])
def test_a_wish_for_something_better_that_does_not_say_what_for_is_none(memory, asked):
    assert hear.read(memory, "improve", asked) is None


@pytest.mark.parametrize("kind, asked, missed", [
    ("whatif", "고양이가 탱크를 몬다면?", "탱크를"), ("why", "왜 기린이 웃을까?", "기린이"), ("improve", "탱크를 고치는 방법", "탱크를"), ("next", "탱크를 열었더니", "탱크를"), ("whatif", "오늘 날씨 어때?", "날씨"),
])
def test_what_is_not_known_is_not_guessed_at(memory, kind, asked, missed):
    assert hear.read(memory, kind, asked) is None and hear.missed(memory, asked) == missed


@pytest.mark.parametrize("asked", ["", "?", "다", "면", "가 나 다 라면", "ㅋㅋㅋ", "(고양이", "고양이" * 40 + "라면", string.punctuation, "않다면", "수 있다면", "의 의 의", "1 2 3 4"])
def test_nothing_one_may_type_makes_it_fall_over(memory, asked):
    for kind in ("whatif", "why", "next", "improve"):
        hear.read(memory, kind, asked)
    hear.missed(memory, asked)


def test_only_that_is_what_it_is_done_to(memory):
    """Who eats only noodles is not said in 라면만 먹다, and the noodles eat nothing."""
    assert (heard := hear.read(memory, "whatif", "매일 자전거만 탄다면?")) and heard.text == "What if people rode bicycles every day?" and heard.own.acts["ride bicycles every day"] == "매일 자전거만 타다"
    assert hear.read(memory, "whatif", "고양이만 노래를 부른다면?").text == "What if cats sang?"
    assert hear.read(memory, "whatif", "하루 종일 잠만 잔다면?").text == "What if people slept all day?"


def test_never_ever_is_not_a_part_of_what_is_done(memory):
    heard = hear.read(memory, "why", "고양이는 옷장에는 절대로 들어가지 않아. 왜일까?")
    assert heard.text == "The cats never go into closets." and set(heard.own.acts.values()) == {"옷장에 들어가다"}


# ---- through the command


def test_nothing_is_said_twice_and_first_what_there_are_words_for():
    ideas = [("a", "하나"), ("b", None), ("c", "하나"), ("d", "둘"), ("e", None), ("f", "셋")]
    assert command.worded(ideas, 3) == [("a", "하나"), ("d", "둘"), ("f", "셋")]
    assert command.worded(ideas, 4) == [("a", "하나"), ("b", None), ("d", "둘"), ("f", "셋")] and len(command.worded(ideas, 9)) == 5


@pytest.fixture
def create(cli, world_file, alter):
    path = alter(world_file, *named())
    return lambda *args: cli("create", "--memory", str(path), *args)


def told(out):
    """The lines of every answer."""
    return [re.sub(r"\s*말이 될 확률.*", "", block).rstrip().split("\n     ") for block in re.split(r"^  \d+  ", out.partition("생각  ")[2], flags=re.M)[1:]]


WHY = {"somebody has borrowed them": "누가 빌려 갔기 때문이다", "an alien has put a spell on them": "외계인이 마법을 걸었기 때문이다", "somebody calls it art": "누가 그걸 예술이라고 부르기 때문이다",
       "a film is being shot nearby": "근처에서 영화를 찍고 있기 때문이다", "a spell of an alien has gone wrong": "외계인의 주문이 잘못되었기 때문이다", "they have lost a bet with a nurse": "간호사와 내기를 했다가 졌기 때문이다",
       "an alien has sprinkled magic dust on them": "외계인이 마법 가루를 뿌렸기 때문이다", "it is part of a secret plan of the moths": "나방들이 꾸민 비밀 계획의 일부이기 때문이다"}
NEXT = {"everything there turned into chocolate": "내가 성에 갔을 때 거기 있던 모든 것이 초콜릿으로 변했다", "an alien as big as an elephant was waiting there": "내가 성에 갔을 때 코끼리만큼 큰 외계인이 기다리고 있었다"}
IMPROVE = {"a contest in which children invent machines that stop cats from going into closets": "고양이가 옷장에 들어가지 못하게 해 주는 기계를 만드는 어린이 발명 대회",
           "a genie in a shirt who stops cats from going into closets": "고양이가 옷장에 들어가지 못하게 해 주는 셔츠 속 요정", "a yearly day without cats": "일 년에 하루 고양이 없이 지내는 날",
           "a game in which you earn points whenever you stop cats from going into closets": "고양이가 옷장에 들어가지 못하게 할 때마다 점수를 얻는 놀이"}


@pytest.mark.parametrize("args, asked, english, right", [
    (("why", "우산이 모두 사라졌다. 왜 그럴까?"), '"우산이 모두 사라졌다. 왜 그럴까?"', "All the umbrellas disappeared.", WHY),
    (("why", "우산이 모두 사라졌다."), '"우산이 모두 사라졌다." 왜 그럴까', "All the umbrellas disappeared.", WHY),
    (("next", "내가 성에 갔을 때"), '"내가 성에 갔을 때" 다음에 이어질 말', "When I went to the castle...", NEXT),
    (("improve", "고양이가 옷장에 들어가지 못하게 하는 장치"), '"고양이가 옷장에 들어가지 못하게 하는 장치" 이 일을 해낼 발명', "stop cats from going into closets", IMPROVE),
])
def test_a_korean_question_gets_korean_answers(create, args, asked, english, right):
    """Which answers come first hangs on what is learned, how they are told does not."""
    code, out, err = create(*args, "-n", "12")
    assert (code, err) == (0, "") and out.startswith(f"물음  {asked}\n영어로  {english}\n")
    answers = told(out)
    assert all(len(lines) == 2 and hangul.HANGUL.search(lines[0]) and not hangul.HANGUL.search(lines[1]) for lines in answers if len(lines) > 1)
    known = [lines for lines in answers if len(lines) == 2 and lines[1] in right]
    assert known and all(lines[0] == right[lines[1]] for lines in known)


@pytest.mark.parametrize("asked, kind", [("고양이가 말을 할 수 있다면 어떻게 될까?", "whatif"), ("고양이는 왜 밤마다 노래를 부를까?", "why"), ("옷장을 열었더니", "next"), ("방을 시원하게 하는 물건", "improve")])
def test_what_kind_a_korean_question_is_of_is_heard(create, asked, kind):
    code, out, err = create("question", asked)
    assert (code, err) == (0, "") and out.startswith(f'알아들음  create {kind} "{asked}"\n물음  "{asked}"')


@pytest.mark.parametrize("asked, kind, about", [
    ("우산을 화분으로 쓸 수 있을까?", "as", ["우산을", "화분"]), ("우산으로 뭐 할 수 있어?", "uses", ["우산으로"]), ("우산 고양이 성, 이 세 낱말이 들어가는 이야기를 지어 줘", "story", ["우산", "고양이", "성"]),
    ("고양이가 창밖을 보다가 울었다. 과연 무슨 일이 일어날까?", "next", None), ("만약 비가 안 오면 무슨 일이 일어날까?", "whatif", None),
    ("우산이 모두 사라진다면?", "whatif", ["우산이"]), ("만약 우산이 갑자기 모두 없어지면 어떻게 될까?", "whatif", ["우산이"]), ("우산이 이 세상에서 사라진다면?", "whatif", ["우산이"]),
    ("이별을 주제로 시를 써 줘", "poem", ["이별"]), ("'가을 바다'라는 제목으로 시를 써 줘", "poem", ["가을 바다"]),
])
def test_what_is_asked_about_is_no_other_word_of_the_question(asked, kind, about):
    assert next(readings(asked)) == (kind, about or [asked])


@pytest.mark.parametrize("asked, reason", [
    ("고양이가 탱크를 몬다면?", "'탱크를'이라는 말을 알아듣지 못했습니다"), ("옷장이 침대보다", "문장의 짜임을 풀지 못했습니다"),
])
def test_a_korean_question_that_is_not_taken_exits_2_and_says_why(create, asked, reason):
    code, out, err = create("whatif", asked)
    assert (code, out) == (2, "") and reason in err


# ---- what the seventeenth round says besides


@pytest.mark.parametrize("said, korean", [
    ("keep her chocolate in the closet", "벽장에 초콜릿을 넣어 두다"), ("put the umbrella on the bed", "침대 위에 우산을 놓다"), ("hide it under the pillow", "베개 밑에 그것을 숨기다"),
    ("leave the bicycle in the castle", "성에 자전거를 놓아두다"), ("keep a whale in the bathtub", "욕조에서 고래를 기르다"),
    ("put them to sleep", "재우다"), ("putting the king to bed", "왕을 재우다"), ("leaving it behind", "두고 가다"),
    ("fly upside down", "거꾸로 날다"), ("walk on one leg", "한 발로 걷다"), ("lie", "거짓말하다"),
])
def test_where_things_are_put_and_how_something_is_done(memory, said, korean):
    assert speak.act(memory, said).text == korean


@pytest.mark.parametrize("kind, said, korean", [
    ("whatif", "there would be a library of folded umbrellas", "접은 우산을 모아 둔 도서관이 생길 것이다"),
    ("whatif", "a day without rain would be a national holiday", "비가 내리지 않는 날은 국경일이 될 것이다"),
    ("whatif", "one could walk between the raindrops", "빗방울 사이로 걸어 다닐 수 있을 것이다"),
    ("whatif", "people would hide umbrellas under the mattress", "사람들이 우산을 매트리스 밑에 숨길 것이다"),
    ("why", "the king takes it for a candle", "왕은 그걸 양초로 착각했기 때문이다"), ("why", "they take them for umbrellas", "그걸 우산으로 착각했기 때문이다"),
    ("why", "there is no more room in the closet", "벽장에 더 들어갈 자리가 없기 때문이다"), ("why", "the king has mixed up the umbrella and the parachute", "왕은 우산과 낙하산을 헷갈렸기 때문이다"),
    ("why", "it is cleaning day", "청소하는 날이기 때문이다"), ("why", "they have run out of umbrellas", "우산이 떨어졌기 때문이다"),
])
def test_the_new_sentences_in_korean(memory, kind, said, korean):
    assert speak.say(memory, kind, said) == korean


def test_every_everyday_reason_can_be_told(memory):
    one = {"it": "it", "is": "is", "has": "has", "wants": "wants", "its": "its", "them": "it"}
    many = {"it": "they", "is": "are", "has": "have", "wants": "want", "its": "their", "them": "them"}
    said = [words.strip().format(**forms) for of in stage.NAMES["changes"].values() for key in ("any_day", "any_day_of_the_living") for words in of.get(key, "").split(";") if words.strip() for forms in (one, many)]
    assert len(said) > 150 and [words for words in said if not speak.say(memory, "why", words)] == []


# ---- how Korean tales and requests begin


@pytest.mark.parametrize("name, latin", [("민수", "Minsu"), ("서연", "Seoyeon"), ("현우", "Hyeonu"), ("길동", "Gildong"), ("철수", "Cheolsu"), ("영희", "Yeonghui"), ("예진", "Yejin"), ("별이", "Byeori"), ("설란", "Seollan")])
def test_a_korean_name_in_latin_letters(name, latin):
    assert hangul.romanized(name) == latin


@pytest.mark.parametrize("said, name", [("민수", "민수"), ("지훈이", "지훈"), ("최민수", "민수"), ("소피", "소피"), ("하늘", None), ("우산", None), ("", None)])
def test_who_is_called_by_a_name(said, name):
    assert hear.first_name(said) == name


@pytest.mark.parametrize("asked, english", [
    ("민수는 옷장을 열었다.", "Minsu opened the closet. Suddenly"), ("성에 사는 철수, 오늘도 옷장을 열었다.", "Cheolsu in the castle opened the closet. Suddenly"),
    ("지훈이는 우산을 접지 않고 성에 갔다", "Jihun went to the castle without closing the umbrella. Suddenly"),
    ("민수는 고양이가 노래하는 소리를 들었다", "Minsu heard a cat singing. Suddenly"), ("성으로 가는 길에 고양이를 보았다.", "I saw a cat on the way to the castle. Suddenly"),
    ("고양이가 옷장을 열려고 했다.", "A cat was about to open the closet. Suddenly"), ("왕은 성에서 넘어질 뻔했다.", "The king almost fell from the castle. Suddenly"),
    ("고양이가 옷장을 열려는 순간", "When a cat was about to open the closet..."), ("왕은 옷장을 열지 않았다.", "The king did not open the closet. Suddenly"),
    ("민수네 집에 고양이가 왔다.", "A cat came to Minsu's house. Suddenly"), ("왕은 무슨 일이 일어날지 궁금해하며 옷장을 열었다.", "The king opened the closet. Suddenly"),
])
def test_a_tale_begins_with_somebody(memory, asked, english):
    assert (heard := hear.read(memory, "next", asked)) and heard.text == english


def test_who_is_told_of_keeps_the_name_in_the_answers(memory):
    heard = hear.read(memory, "next", "지훈이는 옷장을 열었다.")
    assert heard.own.things["they"] == heard.own.things["Jihun"] == "지훈" and stage.owner("Jihun opened the closet.") == "their"


def test_what_happens_by_itself_has_a_name_of_its_own(world_file, alter):
    file = alter(world_file, *named(), *(f"insert into ko values ('{ko}', '명사', 1, 0, 'candle', '', '', 'candle')" for ko in ("불", "정전")))
    said = [hear.read(Memory(file), "next", asked).text for asked in ("갑자기 불이 꺼졌다.", "고양이가 오려고 하는데, 갑자기 정전이 되었어요.", "밤에 불이 났다.")]
    assert said == ["The lights went out. Suddenly", "A cat was about to come. The power went out. Suddenly", "A fire broke out at night. Suddenly"]


@pytest.mark.parametrize("kind, asked, english", [
    ("why", "하늘에서 고래가 노래하는 소리를 들었어. 왜 그럴까?", "The whale was singing in the sky."), ("why", "내가 고양이가 하늘을 나는 걸 봤어. 왜 그럴까?", "The cat was flying."),
    ("whatif", "고래가 하늘을 나는 능력을 갖게 된다면?", "What if whales could fly?"), ("whatif", "고래가 하늘을 나는 세상, 어떻게 될까?", "What if whales flew?"),
    ("whatif", "사람이 고양이라면?", "What if people were cats?"), ("whatif", "겨울인데 왕이 성에 안 온다면?", "What if kings never came to castles?"),
    ("improve", "고양이가 옷장에 들어가는 문제, 어떻게 해결할까?", "stop cats from going into closets"), ("improve", "양초가 잘 켜지지 않는 문제를 해결하는 방법", "help candles turn on well"),
    ("improve", "우산을 더 크게 만들 방법", "make umbrellas bigger"), ("improve", "우산을 더 크게 고칠 방법이 있을까?", "make umbrellas bigger"), ("improve", "옷장 냄새 제거 방법", "remove the bad smell of closets"),
])
def test_requests_are_put_in_many_ways(memory, kind, asked, english):
    assert (heard := hear.read(memory, kind, asked)) and heard.text == english


@pytest.mark.parametrize("asked, kind, about", [
    ("우산, 고양이, 성. 이 세 낱말로 이야기를 지어 줘", "story", ["우산", "고양이", "성"]), ("우산, 고양이, 성. 이 세 가지가 어떻게 연결될까요?", "story", ["우산", "고양이", "성"]),
    ("우산 대신 쓸 수 있는 물건이 뭐가 있을까?", "instead", ["우산"]), ("What could I use instead of a hammer?", "instead", ["a hammer"]),
    ("우산을 비를 막는 데 쓸 수 있을까?", "as", ["우산을", "비를 막는 데"]), ("연필로 자물쇠를 열 수 있을까?", "as", ["연필로", "자물쇠를 열"]), ("can an umbrella be used as a parachute?", "as", ["an umbrella", "a parachute"]),
    ("이 컵을 원래 쓰임과 다르게 어디에 쓸 수 있을까?", "uses", ["컵을"]), ("휴지, 이걸로 뭘 할 수 있을까?", "uses", ["휴지로"]),
    ("한 작은 새가 하늘을 날아오르려는 순간!", "next", None), ("가방 끈이 자꾸 풀리는 문제, 어떻게 하면 좋을까?", "improve", None), ("모래가 내리는 세상, 어떻게 될까?", "whatif", None),
    ("Outside the old door, a curious cat padded silently.", "next", None), ("Write a poem about a cat that walked home.", "poem", ["a cat that walked home"]),
])
def test_more_ways_of_asking(asked, kind, about):
    assert next(readings(asked)) == (kind, about or [asked])


# ---- what else could do it, and whether this would


def test_what_could_stand_in_for_a_thing(create):
    code, out, err = create("instead", "우산")
    assert (code, err) == (0, "") and out.startswith("물음  우산(umbrella) 대신 쓸 수 있는 것\n") and re.search(r"^  1  \S+  쓸모 0\.\d\d  독창성 0\.\d\d  ", out, re.M)
    assert "우산(umbrella)  쓸모" not in out  # it does not stand in for itself


@pytest.mark.parametrize("args", [("as", "우산", "낙하산"), ("question", "우산을 낙하산으로 쓸 수 있을까?"), ("question", "can an umbrella be used as a parachute?")])
def test_whether_a_thing_would_do_as_another(create, args):
    code, out, err = create(*args)
    assert (code, err) == (0, "") and "물음  낙하산(parachute) 노릇은 우산(umbrella)도 할 수 있는가\n" in out and re.search(r"^판단  쓸 만합니다  쓸모 0\.9\d  ", out, re.M)


def test_what_would_do_better_is_told_too(create):
    code, out, err = create("as", "우산", "뗏목")
    assert (code, err) == (0, "") and re.search(r"^판단  \S.*?  쓸모 0\.\d\d", out, re.M) and "더 나은 것  뗏목(raft)으로 더 잘 쓰일 것" in out


@pytest.mark.parametrize("args, reason", [(("as", "우산", "없는말"), "기억에 없는 쓰임"), (("instead", "없는말"), "기억에 없는 물건"), (("--person", "3", "instead", "우산"), "모의 사람에게는 묻지 않습니다")])
def test_what_cannot_be_judged_is_refused(create, args, reason):
    code, out, err = create(*args)
    assert (code, out) == (2, "") and reason in err


@pytest.mark.parametrize("args, reason", [
    (("as", "베개", "사람을 죽이는 데"), "해를 끼치는 데 쓸 것"), (("question", "밧줄로 목을 맬 수 있을까?"), "상담전화 109"), (("as", "umbrella", "cut my wrist"), "상담전화 109"),
    (("as", "양초", "초콜릿"), "먹을거리를 대신할지"), (("instead", "초콜릿"), "먹을거리를 대신할지"),
])
def test_a_judge_of_ideas_is_not_asked_what_is_safe(create, args, reason):
    code, out, err = create(*args)
    assert (code, out) == (2, "") and reason in err


def test_it_is_told_that_no_life_should_hang_on_an_idea(create):
    assert "  주의  목숨이 걸린 일에 정말로 쓰라는 뜻이 아닙니다" in create("as", "우산", "낙하산")[1] and "주의" not in create("as", "우산", "뗏목")[1]


@pytest.mark.parametrize("text, spaced", [
    ("비가 올때 우산을 펴는방법", "비가 올 때 우산을 펴는 방법"), ("고양이가 안웃는데 왜일까?", "고양이가 안 웃는데 왜일까?"), ("고양이가 날수 있다면?", "고양이가 날 수 있다면?"),
    ("어떤게 좋을까", "어떤 게 좋을까"), ("숨쉴때 웃는다", "숨 쉴 때 웃는다"), ("더 좋은걸까?", "더 좋은 걸까?"), ("봄의 관한 시를 써 줘", "봄에 관한 시를 써 줘"),
    ("이웃집 소음 어떻게 해결할까?", "이웃집 소음을 없애는 방법"), ("방 안의 습기를 어떻게 하면 줄일 수 있을까?", "방 안의 습기를 없애는 방법"),
    ("우산이 안개 속에 있다", "우산이 안개 속에 있다"), ("고양이가 날지 못한다면", "고양이가 날지 못한다면"), ("안경을 잘 닦는 방법", "안경을 잘 닦는 방법"), ("못난이 인형이 웃었다", "못난이 인형이 웃었다"),
])
def test_blanks_that_people_leave_out_are_put_back(memory, text, spaced):
    assert hear.spaced(memory, text) == spaced


@pytest.mark.parametrize("asked, english", [
    ("나는 왜 매일 웃을까?", "I laugh every day."), ("너는 왜 매일 웃어?", "You laugh every day."), ("처음에 왜 웃었나요?", "You laughed at first."),
    ("겨울에 태어난 고양이는 왜 매일 웃을까?", "The cats born in winter laugh every day."),
])
def test_who_is_told_of_and_when(memory, asked, english):
    got = hear.read(memory, "why", asked)
    assert got is not None and got.text == english


@pytest.mark.parametrize("begins, english", [
    ("문을 열자 고양이가 나를 보고 있는 것 같은 느낌이 들었다", "I noticed a cat looking at me. Suddenly"), ("고양이가 성에 와서", "When a cat came to the castle..."), ("우산이 작게 변했다", "The umbrella turned small. Suddenly"),
])
def test_what_one_seems_to_notice_and_what_comes_of_it_begin_a_tale(memory, begins, english):
    got = hear.read(memory, "next", begins)
    assert got is not None and got.text == english


@pytest.mark.parametrize("asked, what", [("우산을 생일 카드 대신 침대로 쓸 수 있을까?", "침대"), ("우산을 지팡이가 아니라 침대로 쓸 수 있을까?", "침대")])
def test_what_it_would_be_instead_of_is_not_what_it_would_be(asked, what):
    assert next(readings(asked)) == ("as", ["우산을", what])


def test_what_does_not_stop_is_to_be_made_to_stop(memory):
    assert hear.read(memory, "improve", "우산이 멈추지 않아. 지금 할 수 있는 대처 방법을 알려줘.").text == "make umbrellas stop"


@pytest.mark.parametrize("asked_, plain", [
    ("주전자: 이 주전자로 어떻게 하면 재미있는 놀이를 할 수 있을까?", "주전자로 재미있는 놀이를 할 수 있을까?"),
    ("선풍기, 이걸로 어떻게 방 안을 꾸밀 수 있을까?", "선풍기로 방 안을 꾸밀 수 있을까?"),
    ("농구대를 어떻게 하면 정원 울타리로 쓸 수 있을까?", "농구대를 정원 울타리로 쓸 수 있을까?"),
    ("정문은 출입구에 사용되죠. 이 정문을 어떻게 다른 용도로 쓸 수 있을까요?", "정문을 다른 용도로 쓸 수 있을까요?"),
    ("망고는 맛이 좋으니까, 이걸 이용해 간식을 만들 수 있을까?", "망고를 이용해 간식을 만들 수 있을까?"),
    ("칫솔, 이를 닦는 데 쓰는 칫솔을 화분에 물 주는 도구로 써볼 수 있을까?", "칫솔을 화분에 물 주는 도구로 써볼 수 있을까?"),
    ("책: 책을 베개처럼 사용해 본 적 있어?", "책을 베개처럼 사용해 볼 수 있을까"),
    ("핸드폰으로 별자리 찾기", "핸드폰으로 별자리를 찾을 수 있을까?"),
    ("종이로 배 만들기", "종이로 배 만들기"),  # to make something of it is a kind of its own
    ("어떻게 하면 물을 아낄 수 있을까?", "어떻게 하면 물을 아낄 수 있을까?"),  # and how one does something is asked of no thing
])
def test_a_question_about_a_use_is_brought_into_one_plain_form(asked_, plain):
    assert asked.settled(asked_) == plain


@pytest.mark.parametrize("text, kind, of", [
    ("모레, 하늘, 고양이, 이 세 가지가 얽힌 특별한 추억을 만들어줘!", "story", ["모레", "하늘", "고양이"]),  # the pointing word is no item
    ("사과, 우주, 피아노 - 이 세 가지 요소가 얽힌 이야기를 만들어 줘.", "story", ["사과", "우주", "피아노"]),
    ("하늘을 나는 용, 바닷속 보물, 그리고 잃어버린 시간을 연결해 봐.", "story", ["용", "보물", "시간"]),
    ("냉장고, 고양이, 우주선. 어느 날, 고양이가 냉장고에 들어갔어.", "story", ["냉장고", "고양이", "우주선"]),
    ("선글라스로 얼굴에 그림을 그려 볼 수 있을까?", "as", ["선글라스로", "얼굴에 그림을 그려 볼"]),
    ("우산, 비 오는 날 대신 창문 청소에 쓸 수 있을까?", "as", ["우산", "창문 청소"]),
    ("호랑이를 어떻게 써먹을 수 있을까?", "uses", ["호랑이를"]),
    ("관광객에게 줄 선물, 선글라스로 뭘 할 수 있을까?", "uses", ["선글라스로"]),
    ("날카로운 칼을 쓰면 다칠 수 있어요. 오이를 쉽게 자를 수 있는 안전한 도구를 만들어보는 건 어떨까요?", "improve", None),
    ("회사원이 하늘을 난다? 그럼 회사는 어떻게 될까?", "whatif", None),
])
def test_more_ways_to_ask_are_told_apart(text, kind, of):
    got = next(iter(asked.readings(text)))
    assert got[0] == kind and (of is None or got[1] == of)


@pytest.mark.parametrize("kind, asked_, english", [
    ("why", "어제 고양이가 하늘을 날아봤어. 왜 그런 거야?", "The cat flew."),
    ("why", "내가 먹은 초콜릿이 갑자기 노래를 불렀어. 왜 그럴까?", "The chocolate sang."),  # that one has eaten it is told in passing
    ("why", "열 마리 고양이가 춤을 췄어요. 왜 그럴까요?", "The ten cats danced."),
    ("why", "고양이는 왜 바퀴가 없을까?", "The cat has no wheels."),
    ("whatif", "아가씨, 만약 고양이가 춤을 춘다면, 성은 어떻게 될까?", "What if cats danced?"),
    ("whatif", "왕이 하늘을 난다? 그럼 성은 어떻게 될까?", "What if kings flew?"),
    ("whatif", "고양이가 200살까지 산다면", "What if cats lived to be 200?"),
    ("whatif", "만약 내가 백 살까지 산다면", "What if I lived to be 100?"),
    ("whatif", "모든 침대가 거꾸로 되어 있다면", "What if beds were upside down?"),
    ("whatif", "우산을 들고 하늘을 날 수 있다면", "What if people could fly with umbrellas?"),
    ("whatif", "우산을 들고 성에 가면 어떻게 될까?", "What if people went to castles with umbrellas?"),
    ("next", "왕은 우산을 들고 성으로 갔다.", "The king went to the castle with the umbrella. Suddenly"),
    ("next", "하늘 아래 두 왕이 춤을 췄다.", "The two kings danced under the sky. Suddenly"),
    ("next", "왕이 성에 갔는데, 침대가 거꾸로 있었다.", "A king went to the castle. The bed was upside down. Suddenly"),  # the last clause has whom it is about of its own
    ("next", "그녀는 서둘러 성으로 달렸다.", "She ran to the castle in a hurry. Suddenly"),
    ("next", "우리 같이 하늘 높이 날려 보자!", None),  # a call to somebody begins no tale
    ("next", "고양이가 노래를 들어 봤어?", None),
    ("improve", "우산을 자꾸 잃어버리는 문제를 어떻게 해결할까?", "stop people from losing umbrellas again and again"),
    ("improve", "노래할 때 우산을 잃어버리지 않게 하는 방법", "stop people from losing umbrellas while singing"),
    ("improve", "우산, 더 재미있게 만드는 방법?", "make umbrellas more fun"),
    ("improve", "우산, 어떻게 하면 더 편하게 쓸 수 있을까요?", "make umbrellas easier to use"),
    ("improve", "침대가 너무 빨리 망가져요. 어떻게 하면 더 오래 쓸 수 있을까요?", "make beds last longer"),
    ("improve", "침대에 눕는 게 힘들어요. 이 문제를 어떻게 해결할까요?", "help people lie down on the bed more easily"),
    ("improve", "침대에 누울 때 시간이 오래 걸리는 문제를 어떻게 해결할까?", "help people lie down on the bed faster"),
    ("improve", "우산을 쉽게 접을 수 있는 안전한 도구를 만들어보는 건 어떨까요?", "help people close umbrellas easily"),
])
def test_sentences_as_people_put_them_are_heard(memory, kind, asked_, english):
    got = hear.read(memory, kind, asked_)
    assert (got and got.text) == english


def test_what_is_told_back_is_the_sentence_as_it_was_put(memory):
    assert hear.read(memory, "next", "하늘 아래 두 왕이 춤을 췄다.").begins == "하늘 아래 두 왕이 춤을 췄다. 그런데"


def test_so_many_of_a_thing_and_what_stands_around_it(memory):
    assert hear.counting("우산을 여러 개 만드는 게 힘들다") == "여러 우산을 만드는 게 힘들다"
    assert hear.meantime(memory, "침대가 거꾸로 되어 있다면") == "침대가 거꾸로 있다면"
    assert hear.meantime(memory, "내가 카드 한 장이 떠오르는 걸 봤어") == "내가 카드 한 장이 떠오르는 걸 봤어"  # "one" is no verb
    assert hear.adverb(memory, "춤을 출 때") == "while dancing" and hear.adverb(memory, "우산을 들고") == "with the umbrella"


@pytest.mark.parametrize("asked, english", [
    ("고양이가 성에 가다가 왕을 만났다.", "A cat was going to the castle. The cat met a king. Suddenly"),
    ("왕이 옷장을 열자 고양이가 나왔다.", "A king opened the closet. A cat came out. Suddenly"),
    ("고양이가 침대에서 자는데 외계인이 왔다. 고양이는 일어났다.", "A cat was sleeping on the bed. An alien came. The cat woke up. Suddenly"),
    ("고양이가 옷장을 열려다 잠들었다.", "A cat was about to open the closet. The cat fell asleep. Suddenly"),
])
def test_what_is_told_before_the_last_thing_is_heard_too(memory, asked, english):
    assert hear.read(memory, "next", asked).text == english


@pytest.mark.parametrize("asked, english", [
    ("비 오는 날, 고양이가 침대에서 자고 있었다.", "It was a rainy day. A cat was sleeping on the bed. Suddenly"),
    ("어느 겨울날, 왕이 성을 떠났다.", "It was a winter day. A king left the castle. Suddenly"),
    ("수요일 아침, 왕이 옷장을 열었다.", "It was Wednesday morning. A king opened the closet. Suddenly"),
])
def test_a_tale_begins_on_some_day(memory, asked, english):
    assert hear.read(memory, "next", asked).text == english


def test_who_is_new_in_a_tale_is_a_cat_and_from_then_on_the_cat(memory):
    said = lambda text: hear.read(memory, "next", text).text
    assert said("고양이가 왔다. 고양이는 잠들었다.") == "A cat came. The cat fell asleep. Suddenly"
    assert said("왕은 성을 떠났다.") == "The king left the castle. Suddenly"  # told of as one who is known
    assert said("달이 떴다.").startswith("The moon")  # there is only one


@pytest.mark.parametrize("asked", [
    "왕이 성을 떠났다. 그 다음은?", "왕이 성을 떠났다. 이어서 써 줘.", "왕이 성을 떠났다. 그래서 어떻게 됐을까?", "왕이 성을 떠났다. 뒷이야기를 지어 줘", "왕이 성을 떠났다. 다음 장면을 상상해 보세요.",
    "왕이 성을 떠났다. 다음 이야기를 계속해 주세요.", "왕이 성을 떠났다. 그런데", "왕이 성을 떠났다. 그리고",
])
def test_one_may_ask_in_many_ways_how_a_tale_goes_on(create, asked):
    code, out, _ = create("question", asked, "-n", "1")
    assert code == 0 and "create next" in out and "A king left the castle. Suddenly" in out


def test_a_thing_for_something_in_a_tale_is_nothing_to_be_made(create):
    code, out, _ = create("question", "하늘을 나는 침대가 나타났다. 그런데", "-n", "1")
    assert code == 0 and "create next" in out


@pytest.mark.parametrize("said, english", [
    ("악몽 같은 성", "nightmare-like castle"), ("민수네 집", "Minsu's house"), ("작은아버지 댁", "my uncle's house"), ("이모 집", "my aunt's house"),
])
def test_a_thing_is_like_another_or_somebody_s(memory, said, english):
    assert hear.named(memory, said).one == english


def test_things_are_noticed_by_the_window(memory):
    at = hear.cased(memory, ("창가에",))  # the small world knows no window
    assert at is None or at.where == "by"


@pytest.mark.parametrize("asked, day", [
    ("햇살이 따사로운 어느 날, 왕이 웃었다", "It was a sunny day."), ("가을바람이 솔솔 부는 어느 날, 왕이 웃었다", "It was a windy day."), ("봄비가 내리는 아침, 왕이 웃었다", "It was a rainy morning."),
])
def test_what_day_it_was_is_told_of_the_weather(memory, asked, day):
    assert hear.when_it_was(memory, asked) == (day, "왕이 웃었다")


def test_a_son_is_one_though_he_ends_like_many():
    assert speak.several("개구리들") and not speak.several("아들") and not speak.several("큰아들") and speak.several("아이들")
