from brain.calc import om_bitemporal as bt

S, R = "김민수", "거주 도시"


def test_in_order_chain_closes_previous_edge():
    store = bt.build([(S, R, "서울", 10), (S, R, "부산", 20)])
    old, new = store
    assert (old.invalid_at, old.expired_at) == (20, 1)
    assert (new.invalid_at, new.expired_at) == (None, None)
    assert bt.as_of(store, S, R, 5) == frozenset()
    assert bt.as_of(store, S, R, 10) == {"서울"}
    assert bt.as_of(store, S, R, 19) == {"서울"}
    assert bt.as_of(store, S, R, 20) == {"부산"}


def test_late_older_edge_is_closed_by_later_candidate():
    store = bt.build([(S, R, "부산", 20), (S, R, "서울", 10)])
    busan, seoul = store
    assert busan.invalid_at is None and busan.live
    assert (seoul.invalid_at, seoul.expired_at, seoul.created_at) == (20, 1, 1)
    assert bt.as_of(store, S, R, 15) == {"서울"}
    assert bt.as_of(store, S, R, 25) == {"부산"}


def test_expired_edges_are_not_candidates():
    # 서울@10 is expired by 대전@30 (invalid_at 30); a late 부산@20 sees only 대전 as live,
    # so it is closed at 30 but cannot shorten 서울: both are valid at 25
    store = bt.build([(S, R, "서울", 10), (S, R, "대전", 30), (S, R, "부산", 20)])
    seoul, _, busan = store
    assert seoul.invalid_at == 30
    assert (busan.invalid_at, busan.expired_at) == (30, 2)
    assert bt.as_of(store, S, R, 15) == {"서울"}
    assert bt.as_of(store, S, R, 25) == {"서울", "부산"}
    assert bt.as_of(store, S, R, 30) == {"대전"}


def test_exact_duplicate_not_added():
    store = bt.build([(S, R, "서울", 10), (S, R, "서울", 10)])
    assert len(store) == 1
    store = bt.build([(S, R, "서울", 10), (S, R, "서울", 12)])
    assert len(store) == 2  # same object, different valid_at: not a duplicate


def test_same_object_is_not_a_candidate():
    store = bt.build([(S, R, "서울", 10), (S, R, "서울", 20)])
    assert all(e.live and e.invalid_at is None for e in store)


def test_same_valid_at_different_object_both_survive():
    store = bt.build([(S, "사용 언어", "파이썬", 10), (S, "사용 언어", "자바", 10)])
    assert bt.as_of(store, S, "사용 언어", 10) == {"파이썬", "자바"}


def test_multi_valued_relation_is_wrongly_invalidated():
    store = bt.build([(S, "사용 언어", "파이썬", 10), (S, "사용 언어", "자바", 20)])
    assert bt.as_of(store, S, "사용 언어", 25) == {"자바"}


def test_other_keys_untouched():
    store = bt.build([(S, R, "서울", 10), ("이서연", R, "부산", 20), (S, "소속 팀", "결제팀", 30)])
    assert all(e.live for e in store)


def test_overwrite_baseline():
    ow = bt.overwrite_build([(S, R, "부산", 20), (S, R, "서울", 10)])
    assert bt.overwrite_as_of(ow, S, R, 0) == {"서울"}
    assert bt.overwrite_as_of(ow, "없음", R, 0) == frozenset()


def test_append_only_baseline():
    ap = bt.append_build([(S, R, "부산", 20), (S, R, "서울", 10), (S, R, "대전", 20)])
    assert bt.append_as_of(ap, S, R, 5) == frozenset()
    assert bt.append_as_of(ap, S, R, 15) == {"서울"}
    assert bt.append_as_of(ap, S, R, 20) == {"부산", "대전"}


def test_overlaps_half_open():
    a = bt.Edge(S, R, "서울", 10, invalid_at=20)
    assert not bt.overlaps(a, bt.Edge(S, R, "부산", 20))
    assert bt.overlaps(a, bt.Edge(S, R, "부산", 19))
