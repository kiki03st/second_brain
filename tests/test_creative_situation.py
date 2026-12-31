"""What somebody tells of a day in Korean, put in English, for the questions that begin with a scene."""

import pytest

from brain.calc.creative import asked, situation, speak
from brain.calc.creative.hangul import particle
from brain.calc.creative.memory import Memory
from test_creative_korean import named


@pytest.fixture
def memory(world_file, alter):
    return Memory(alter(world_file, *named()))


def told(memory, kind, text):
    got = situation.read(memory, kind, text)
    return got and got.text


@pytest.mark.parametrize("said, english", [
    ("기차를 놓쳤어", "You missed the train."), ("우산을 잃어버렸는데 비가 와", "You lost your umbrella. It rains."), ("우산이 없어", "You have no umbrella."),
    ("내 우산이 망가졌어", "Your umbrella broke."), ("고양이가 밤마다 울어서 잠을 잘 수 없어", "Your cat meows every night. You cannot sleep."),
    ("왕이 좋아하는 찻주전자를 깼어", "You broke the king's favorite teapot."), ("침대에 초콜릿을 쏟았어", "You spilled the chocolate on your bed."),
    ("비가 왔기 때문에 텐트를 못 쳤어", "It rained. You could not pitch your tent."), ("텐트를 치고 싶은데 침대가 없어", "You want to pitch your tent. You have no bed."),
    ("처음으로 무대에 섰을 때", "You stood on the stage for the first time."), ("시험을 봤어", "You took an exam."), ("왕이 까마귀들을 만났는데 왕이 그들을 도왔어", "The king met the crows. The king helped them."),
    ("성에 초대받았어", "You got an invitation to the castle."), ("우산이 많아", "You have a lot of umbrellas."), ("초콜릿이 너무 많아", "You have too much chocolate."),
])
def test_what_somebody_tells_is_put_to_them(memory, said, english):
    assert told(memory, "solve", said) == english


@pytest.mark.parametrize("said, english", [
    ("아무도 웃지 않는 성을 발견했어", "You found a castle where nobody laughs."), ("모든 우산이 우는 성에 도착했어", "You arrived at a castle where all the umbrellas cry."),
    ("고양이들만 사는 성을 발견했어", "You found a castle where only cats live."), ("침대로 가득한 성을 발견했어", "You found a castle full of beds."), ("고래가 하늘을 날아", "The whale flies."),
])
def test_what_a_clause_tells_of_a_place_stays_with_it(memory, said, english):
    assert told(memory, "research", said) == english


@pytest.mark.parametrize("said, english", [
    ("배고파 죽겠어", "You are hungry."), ("고양이가 죽어 가고 있어", "Your cat is dying."), ("왕에게 초콜릿을 만들어 주고 싶어", "You want to make the chocolate for the king."),
    ("어쩔 줄 모르겠어", "You are at a loss."),
])
def test_a_way_of_speaking_is_not_taken_by_the_word(memory, said, english):
    """Who dies of hunger is hungry, and who wants to do something for somebody gives nothing away."""
    assert told(memory, "solve", said) == english


@pytest.mark.parametrize("said, english", [
    ("하늘로 이어지는 성을 발견했어", "You found a castle that leads to the sky."), ("백 년 동안 성에서 산 고양이를 만났어", "You met a cat that lives in the castle for a hundred years."),
    ("일 년 동안 아무것도 먹지 않은 왕을 만났어", "You met the king who has not eaten for a year."), ("옆집에 도착했어", "You arrived at your neighbor's house."),
])
def test_small_words_go_with_the_verb(memory, said, english):
    assert told(memory, "research", said) == english


@pytest.mark.parametrize("said, english", [
    ("외계인이 우산을 잃어버린다. 고양이가 우산을 찾는다.", "The alien loses the umbrella. The cat finds the umbrella."), ("왕이 고양이를 찾으러 간다", "The king goes to find the cat."),
])
def test_a_tale_speaks_to_nobody(memory, said, english):
    assert told(memory, "title", said) == english


@pytest.mark.parametrize("said, english", [
    ("고양이가 음악을 들으면 잠을 더 많이 자는지", "You think that cats sleep more when they listen to music."), ("비가 오면 고양이가 더 많이 자는지", "You think that cats sleep more when it rains."),
    ("고래가 노래하는지", "You think that whales sing."), ("왕이 외계인인지", "You think that kings are aliens."),
])
def test_what_somebody_holds_for_true_is_told_of_all_of_them(memory, said, english):
    assert told(memory, "experiment", said) == english


@pytest.mark.parametrize("kind, said, english", [
    ("combine", "고양이를 깨우려면", "wake cats"), ("combine", "우산을 말리는", "dry umbrellas"), ("evoke", "놀라게", "surprised"), ("evoke", "자부심을 느끼게", "proud"),
    ("evoke", "슬픈 기분이 들게", "sad"), ("feeling", "분노", "anger"), ("feeling", "외로움", "loneliness"),
])
def test_purposes_and_feelings_go_by_their_english_names(memory, kind, said, english):
    assert told(memory, kind, said) == english


@pytest.mark.parametrize("kind, said", [("solve", "없는말이 꿈틀꿈틀해"), ("solve", "기차를 놓쳤는데 없는말이 꿈틀꿈틀해"), ("title", "왕이 없는말을 꿈틀한다."), ("feeling", "우산"), ("evoke", "우산을 접게"), ("experiment", "없는말이 노래하는지")])
def test_where_a_part_is_not_understood_nothing_is(memory, kind, said):
    assert told(memory, kind, said) is None


@pytest.mark.parametrize("text, kind, of", [
    ("기차를 놓쳤어. 어떻게 하지?", "solve", "기차를 놓쳤어."), ("우산이 없는데 비가 와요. 어떻게 하면 좋을까요?", "solve", "우산이 없는데 비가 와요."), ("기차를 놓쳤어. 좋은 점은 뭘까?", "bright", "기차를 놓쳤어."),
    ("비가 왔어요. 긍정적으로 생각하면?", "bright", "비가 왔어요."), ("길을 잃었을 때 어떤 감정이 들까?", "feelings", "길을 잃었을 때"), ("우산을 잃어버렸어. 이때 드는 세 가지 감정은?", "feelings", "우산을 잃어버렸어."),
    ("시험에 합격했을 때의 기분을 비유로 말해 줘", "feels", "시험에 합격했을 때"), ("기차를 놓쳤어. 기분이 어떨까?", "feels", "기차를 놓쳤어."), ("새가 없는 숲을 발견했어. 무엇을 알아볼까?", "research", "새가 없는 숲을 발견했어."),
    ("물에 뜨는 성을 발견했다. 연구 질문을 만들어 줘", "research", "물에 뜨는 성을 발견했다."), ("고래가 노래하는지 어떻게 알아볼 수 있을까?", "experiment", "고래가 노래하는지"),
    ("고양이가 숫자를 센다고 생각해. 어떻게 확인할까?", "experiment", "고양이가 숫자를 센다고"), ("왕이 잠을 못 잔다. 이 이야기의 제목을 지어 줘", "title", "왕이 잠을 못 잔다."), ("이야기 제목을 지어 줘: 왕이 잠을 못 잔다.", "title", "왕이 잠을 못 잔다"),
    ("사람들을 놀라게 하려면 무엇을 보여 주면 좋을까?", "evoke", "놀라게"), ("분노를 나타내는 새로운 말을 만들어 줘", "feeling", "분노"), ("호두를 까려면 무엇과 무엇을 합치면 될까?", "combine", "호두를 까려면"),
    ("두 물건을 합쳐서 신발을 말리는 방법은?", "combine", "신발을 말리는"), ("우산의 별명을 지어 줘", "nick", "우산"),
])
def test_a_scene_goes_before_the_question(text, kind, of):
    first, (about, *_) = next((k, w) for k, w in asked.readings(asked.settled(text)))
    assert (first, about.removesuffix("를").removesuffix("을")) == (kind, of)


@pytest.mark.parametrize("text, kind", [
    ("소포가 갑자기 날아오르면 어떻게 할래?", "whatif"), ("사이다를 마셨을 때 느낌을 짧은 시로 표현해 보세요.", "poem"), ("카메라가 잘 안 켜져요. 어떻게 해야 고칠 수 있을까요?", "improve"),
])
def test_other_questions_stay_what_they_were(text, kind):
    assert next(k for k, _ in asked.readings(asked.settled(text))) == kind


def test_two_words_after_a_noun(memory):
    assert (particle("자매", "을 위해"), particle("동생", "을 위해")) == ("자매를 위해", "동생을 위해")


@pytest.mark.parametrize("act, korean", [("give you umbrellas", "우산을 주다"), ("learn to fold umbrellas", "우산을 접는 법을 배우다"), ("forget to fold umbrellas", "우산을 접는 것을 잊다")])
def test_what_is_given_learned_and_forgotten_is_told_in_korean(memory, act, korean):
    assert speak.act(memory, act, speak.Own()).text == korean


@pytest.mark.parametrize("said, english", [
    ("왕이 우산을 잃어버리고 그걸 찾으려고 모험을 떠난다.", "The king loses the umbrella. The king goes on an adventure to find it."), ("외계인이 왕이 되고 싶어 한다.", "The alien wants to become a king."),
    ("우산을 잃어버린 왕의 이야기", "The king loses the umbrella."), ("왕이 우산을 찾는 이야기", "The king finds the umbrella."), ("고양이가 말을 하기 시작한다.", "The cat starts talking."),
    ("백 년 만에 왕이 성으로 돌아온다.", "The king comes back to the castle after a hundred years."),
])
def test_a_tale_tells_of_those_it_names(memory, said, english):
    """Who looks for something does so for a reason, and nobody in it is somebody of one's own."""
    assert told(memory, "title", said) == english


def test_what_is_not_understood_of_a_tale_is_left_out_and_named(memory):
    got = situation.read(memory, "title", "어느 날 왕이 우산을 잃어버린다. 짤각거리는 후마가 빙글댄다. 고양이가 우산을 찾는다.")
    assert got.text == "The king loses the umbrella. The cat finds the umbrella."
    assert got.left == ("짤각거리는 후마가 빙글댄다",)


def test_what_a_situation_comes_down_to_must_be_understood(memory):
    """What is said last is what somebody asks about; of what went before a part may be missing."""
    assert (got := situation.read(memory, "solve", "짤각거리는 후마가 빙글댄다. 우산을 잃어버렸어.")).text == "You lost your umbrella."
    assert got.left == ("짤각거리는 후마가 빙글댄다",)
    assert situation.read(memory, "solve", "우산을 잃어버렸어. 짤각거리는 후마가 빙글댄다.") is None


@pytest.mark.parametrize("said, english", [
    ("왕이 우산을 빌려 달라고 해", "The king asks you to borrow your umbrella."), ("고양이가 초콜릿을 안 먹으려고 해", "Your cat does not want to eat the chocolate."),
    ("성 뒤에 고양이가 숨어 있었어", "Your cat was hiding behind the castle."),
])
def test_what_somebody_asks_for_or_will_not_do(memory, said, english):
    assert told(memory, "solve", said) == english


@pytest.mark.parametrize("said, english", [
    ("고양이는 왕을 알아보나요", "You think that cats spot kings."), ("고래도 잠을 잘까", "You think that whales sleep."), ("왕이 정말 외계인인지", "You think that kings are aliens."),
    ("초콜릿이 감기에 효과가 있을까", "You think that chocolate is good for colds."), ("초콜릿이 감기에 좋은 게 사실인지", "You think that chocolate is good for colds."),
])
def test_a_guess_may_be_put_as_a_question(memory, said, english):
    assert told(memory, "experiment", said) == english


@pytest.mark.parametrize("said, feeling", [("슬픔", "sadness"), ("왕이 우산을 잃어버렸을 때의 슬픔", "sadness"), ("친구와 헤어진 뒤의 쓸쓸한 감정", "loneliness")])
def test_a_feeling_is_found_in_what_is_said_of_it(memory, said, feeling):
    assert told(memory, "feeling", said) == feeling


@pytest.mark.parametrize("text, kind", [
    ("소년이 별을 찾아 떠난다. 이 이야기에 어울리는 제목은 뭘까?", "title"), ("우산을 잃어버렸어. 여기서 다른 좋은 점은 뭘까?", "bright"), ("비가 와서 소풍이 취소됐어. 그때 어떤 감정을 느꼈을까?", "feelings"),
    ("기차를 놓쳤어. 그때 기분이 어땠어?", "feels"), ("새가 없는 숲을 발견했어. 어떤 정보를 찾아보면 좋을까?", "research"), ("고래가 노래할까? 어떻게 확인할 수 있을까?", "experiment"),
    ("슬픔을 느끼게 하려면 어떤 장면을 보여 줄까?", "evoke"), ("그리움에 새로운 이름을 붙여 줘", "feeling"), ("호두를 까려면 어떤 물건을 합치면 될까?", "combine"), ("양말, 너는 어떤 별명으로 불리고 싶니?", "nick"),
    ("친구가 자꾸 늦어. 이런 상황 어떻게 하면 좋을까?", "solve"), ("서류를 출력하는 일이 불편해요. 이 문제를 어떻게 해결할 수 있을까요?", "improve"), ("비가 그치지 않으면 어떻게 될까?", "whatif"),
    ("우산을 말리려면 어떻게 해야 할까?", "improve"),
])
def test_people_ask_in_many_ways(text, kind):
    assert next(k for k, _ in asked.readings(asked.settled(text))) == kind
