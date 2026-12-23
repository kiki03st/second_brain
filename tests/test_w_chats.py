"""The converters of the chats with an assistant (bench/w_chats.py), on made-up chats: nothing of the data is here."""

from bench import w_chats as C, w_data


def turn(i, role, content, anchor=None):
    return {"id": i, "role": role, "content": content, "time_anchor": anchor}


BEAM = [[turn(0, "user", "I moved to Oslo. Any tips? ->-> 1,1", "March-15-2024"), turn(1, "assistant", "Oslo is lovely.")],
        [turn(2, "user", "Now I live in Bergen ->-> 2,(N/A, as this is new)", "April-01-2024"), turn(3, "assistant", " ->-> 1,1")]]


def test_beam_turns_days_and_notes():
    eps, _, first = C.beam_convert("100K-1", BEAM, {})
    assert first == "2024-03-15"
    assert [(e["id"], e["run"], e["text"]) for e in eps] == [
        ("100K-1:0:0", 1, "user: I moved to Oslo. Any tips?"), ("100K-1:0:1", 1, "assistant: Oslo is lovely."),
        ("100K-1:1:0", 18, "user: Now I live in Bergen")]          # a turn that is only a writer's note is no memory


def test_beam_gold():
    qs = {"knowledge_update": [{"question": "Where do I live?", "source_chat_ids": {"original_info": [0], "updated_info": [2]}}],
          "event_ordering": [{"question": "In which order?", "source_chat_ids": [[0], [2, 0]]}],
          "abstention": [{"question": "What is my cat called?"}],
          "summarization": [{"question": "Sum it up", "source_chat_ids": []}]}
    _, got, _ = C.beam_convert("c", BEAM, qs)
    assert [(q["kind"], q["gold"]) for q in got] == [("knowledge_update", ["c:1:0"]), ("event_ordering", ["c:0:0", "c:1:0"]),
                                                     ("noanswer", [])]
    assert {q["now"] for q in got} == {18}


def chat(*turns):
    return {"messages": [{"speaker": s, "text": t} for s, t in turns]}


ITEM = {"question": "What do I drive?", "message_evidences": [{"speaker": "User", "text": "I drive a  van."}, {"speaker": "User", "text": "I sold it for a bike."}],
        "conversations": [chat(("User", "Hi"), ("User", "I drive a van.")), chat(("User", "I sold it for a bike."), ("Assistant", "Nice."))]}
FILLERS = [(str(k), [("user", f"filler {k}"), ("assistant", "ok")]) for k in range(40)]


def test_convomem_store():
    eps, q = C.cm_convert("0123456789_X.json", "changing_evidence", ITEM, FILLERS)
    assert len({e["run"] for e in eps}) == C.CM_CHATS and q["now"] == C.CM_CHATS + 1
    text = {e["id"]: e["text"] for e in eps}
    assert [text[g] for g in q["gold"]] == ["user: I sold it for a bike."]        # of a fact that changes only the last
    order = [e["text"] for e in eps]
    assert order.index("user: I drive a van.") < order.index("user: I sold it for a bike.")
    assert (eps, q) == C.cm_convert("0123456789_X.json", "changing_evidence", ITEM, FILLERS[::-1])
    both = C.cm_convert("0123456789_X.json", "user_evidence", ITEM, FILLERS)[1]
    assert len(both["gold"]) == 2
    assert C.cm_convert("0123456789_X.json", "abstention_evidence", ITEM, FILLERS)[1]["kind"] == "noanswer"


def test_convomem_evidence_must_be_there():
    assert C.cm_found({**ITEM, "message_evidences": [{"speaker": "User", "text": "I fly."}]}) is None
    assert C.cm_found({**ITEM, "message_evidences": [{"speaker": "Assistant", "text": "I drive a van."}]}) is None
    assert C.cm_found(ITEM) == [(0, 1), (1, 0)]


def test_halves_share_nothing():
    for source in C.CHOOSE:
        assert not set(C.CHOOSE[source]) & set(C.CONFIRM[source])
    chats = [c for n, some in C.BEAM_SETS.items() if n[5] in "ab" for c in some]
    assert len(chats) == len(set(chats)) == 55
    assert ("100K", 1) in [c for n in C.CHOOSE["beam"] for c in C.BEAM_SETS[n]]   # it was looked at
    assert sorted(C.CM_SETS.values()) == list(range(16))
    assert set(C.CHOOSE["longmemeval"]) | set(C.CONFIRM["longmemeval"]) == set(w_data.LME_SETS)


def test_every_chat_set_is_read_with_what_locomo_taught():
    assert w_data.calibrate_on("beam_a1") == w_data.calibrate_on("cm_b8") == w_data.calibrate_on("lme_01") == "locomo"
    assert w_data.calibrate_on("locomo") is None
