"""The formulas for chats with an assistant (brain/calc/w6)."""

import numpy as np
import pytest

from brain.calc.w6 import ago, asks, talk, tells, turns, wishes
from brain.calc.w6.whose import ASSISTANT, BOTH, USER, whose


@pytest.mark.parametrize("text, who", [
    ("What was the name of the hostel you recommended last time?", ASSISTANT),
    ("I wanted to follow up on our previous conversation about posture. What was the average again?", ASSISTANT),
    ("Can you remind me what the fourth step was?", ASSISTANT),
    ("Can you remind me who my dentist is?", USER),
    ("Where did I say I was going next summer?", USER),
    ("Can you suggest a hotel for my trip to Miami?", USER),              # new advice: what the user likes helps
    ("How many plants did I buy?", USER),
    ("Can you give me a summary of how my garden has changed?", BOTH),
    ("You suggested a book when I mentioned my trip. Which one?", BOTH),
    ("네가 추천해 준 식당 이름이 뭐였지?", ASSISTANT),
    ("내가 어디로 이사한다고 말했지?", USER),
    ("내 정원 이야기를 요약해 줘", BOTH)])
def test_whose_words_are_asked_for(text, who):
    assert whose(text) == who


def rest(text):
    for a, b in reversed(talk.spans(text)):
        text = text[:a] + "_" + text[b:]
    return " ".join(text.split())


def test_the_frame_of_a_question():
    assert rest("Can you walk me through the order in which I brought up different aspects of my garden throughout our "
                "conversations, in order? Mention ONLY and ONLY five items.") == "_ _ my garden _?_."
    assert rest("How many tomatoes did I plant?") == "How many tomatoes did I plant?"
    assert "order" in rest("When did my order from the bakery arrive?")
    assert rest("Can you suggest a hotel in Miami?") == "_ a hotel in Miami?"


def test_words_kept_outside_the_frame():
    text = "Can you list the order in which I brought up my order of bricks?"
    places = [(w, text.index(w) if w != "order" else at) for w, at in
              (("list", 0), ("order", text.index("order")), ("order", text.rindex("order")), ("bricks", 0))]
    assert talk.kept(text, places) == {"list": False, "order": True, "bricks": True}
    only = "Can you give me a summary of everything?"
    assert set(talk.kept(only, [("summary", only.index("summary"))]).values()) == {True}     # nothing else would be left


def test_what_a_sentence_tells():
    text = "I'm training for a 10K. Can you suggest a plan? The weather is bad.\nMy knee hurts"
    assert [text[a:b].strip() for a, b in tells.sentences(text) if tells.tells(text[a:b])] == ["I'm training for a 10K.", "My knee hurts"]
    assert tells.tells("나는 매일 달려.") and not tells.tells("맛집 추천해 줘.") and not tells.tells("어디로 갈까?")


def test_an_echo_hands_its_score_back():
    held = np.array([[1, 1, 0, 1], [0, 1, 0, 0]], dtype=bool)            # user, reply, user, reply
    before, reply = np.array([-1, 0, 1, 2]), np.array([False, True, False, True])
    rep = turns.repeated(held, np.array([3.0, 1.0]), before)
    assert rep.tolist() == [0.0, 0.75, 0.0, 0.0]                         # the last reply repeats nothing of the turn before it
    s = turns.hand_back(np.array([0.2, 0.8, 0.0, 0.6]), rep, before, reply, 1.0)
    assert np.allclose(s, [0.6, 0.2, 0.0, 0.6])
    assert np.allclose(turns.hand_back(np.array([0.2, 0.8, 0.0, 0.6]), rep, before, reply, 0.0), [0.2, 0.8, 0.0, 0.6])


def test_a_turn_outdone_by_a_later_one():
    held = np.array([[1, 1, 0, 1], [0, 1, 1, 1]], dtype=bool)
    assert turns.outdone(held, np.array([0, 1, 0, 0])).tolist() == [True, False, True, False]      # only by the same speaker
    assert not turns.outdone(np.zeros((2, 3), dtype=bool), np.zeros(3)).any()


def test_the_best_run_of_turns():
    assert turns.best_run([-1, 2, -0.5, 3, -9, 4]) == (1, 4, 4.5)
    s = turns.segments(np.array([0, 0, 5, 4, 0, 0, 0, 1.0]), np.array([0, 0, 0, 0, 1, 1, 1, 1]))
    assert (s > 0).tolist() == [False, False, True, True, False, False, False, False]


@pytest.mark.parametrize("text, days", [
    ("What did I plant two weeks ago?", (83, 89)), ("How many weeks ago did I plant it?", None), ("Who did I meet yesterday?", (99, 99)),
    ("Who did I meet last Friday?", (95, 95)), ("Who did I meet last Wednesday?", (93, 93)), ("What did I bake last weekend?", (96, 97)),
    ("How often did I run in the past two weeks?", (83, 100)), ("What have I written since I began three weeks ago?", (76, 100)),
    ("두 달 전에 산 게 뭐였지?", (31, 49)), ("What is my name?", None)])
def test_days_counted_back(text, days):
    assert ago.window(text, 100, 2) == days                              # day 100 is a Wednesday


def test_nearness_fades():
    assert ago.nearness([1, 8, 10, 12, 14, 20], (10, 12)) == [0.0, 0.5, 1.0, 1.0, 0.5, 0.0]


@pytest.mark.parametrize("text,kind", [
    ("Any suggestions for a weekend trip?", asks.REQUEST), ("How should I organize my notes?", asks.REQUEST),
    ("When did I last see the dentist?", asks.PAST), ("Can you remind me what you suggested?", asks.PAST),
    ("Can you give me a summary of my garden project?", asks.PAST), ("What is my current budget?", asks.STATE),
    ("주말에 볼 영화 추천해 줘", asks.REQUEST), ("내가 지난번에 산 책 뭐였지?", asks.PAST), ("지금 내 예산은 얼마야?", asks.STATE)])
def test_kinds_of_questions(text, kind):
    assert asks.kind(text) == kind


@pytest.mark.parametrize("text,yes", [
    ("I prefer trains over planes, any ideas for May?", True), ("Always give me prices when I ask about hotels.", True), ("I can't stand crowds.", True),
    ("My go-to snack is almonds.", True), ("Which train leaves first?", False), ("I booked a train for Friday.", False), ("나는 매운 음식을 싫어해", True)])
def test_wishes(text, yes):
    assert wishes.wishes(text) is yes


@pytest.mark.parametrize("text,yes", [
    ("They moved the call to 10 AM instead.", True), ("I just got a new bike.", True), ("My bike is red.", False), ("회의가 수요일로 바뀌었어", True)])
def test_changes(text, yes):
    assert wishes.changes(text) is yes
