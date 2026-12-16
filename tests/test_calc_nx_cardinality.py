from brain.calc import nx_cardinality as nc

TTL = """
@prefix ex: <http://example.org/brain/> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
ex:city a rdf:Property ; rdfs:label "거주 도시" .
ex:lang a rdf:Property ; rdfs:label "사용 언어" .
ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
    sh:property [ sh:path ex:city ; sh:maxCount 1 ] ;
    sh:property [ sh:path ex:lang ] .
"""
P, CITY, LANG = "김민수", "거주 도시", "사용 언어"


def test_parse_schema_reads_labels_and_max_count():
    schema, shapes = nc.parse_schema(TTL)
    assert set(schema.iri) == {CITY, LANG}
    assert schema.single == {CITY}
    assert schema.multi == {LANG}
    assert len(shapes) > 0


def test_multi_valued_relation_is_not_invalidated():
    schema, _ = nc.parse_schema(TTL)
    store = nc.build([(P, LANG, "자바", 10), (P, LANG, "파이썬", 20), (P, LANG, "자바", 10)],
                     schema.single)
    assert len(store) == 2  # duplicate skipped
    assert all(e.live and e.invalid_at is None for e in store)
    assert nc.as_of(store, P, LANG, 15) == {"자바"}
    assert nc.as_of(store, P, LANG, 25) == {"자바", "파이썬"}


def test_single_valued_relation_keeps_base_rule():
    schema, _ = nc.parse_schema(TTL)
    store = nc.build([(P, CITY, "서울", 10), (P, CITY, "부산", 20)], schema.single)
    assert nc.as_of(store, P, CITY, 15) == {"서울"}
    assert nc.as_of(store, P, CITY, 25) == {"부산"}


def test_snapshot_validation_flags_two_objects_on_single_key_only():
    schema, shapes = nc.parse_schema(TTL)
    # 서울@10 expired by 대전@30; late 부산@20 cannot shorten it: two cities valid at 25
    stream = [(P, CITY, "서울", 10), (P, CITY, "대전", 30), (P, CITY, "부산", 20),
              (P, LANG, "자바", 5), (P, LANG, "C++", 6)]
    store = nc.build(stream, schema.single)
    assert nc.as_of(store, P, CITY, 25) == {"서울", "부산"}
    ok, hits = nc.validate(nc.snapshot_graph(store, 25, schema), shapes)
    assert not ok
    assert hits == ((str(nc.person_iri(P)), str(schema.iri[CITY])),)
    ok, hits = nc.validate(nc.snapshot_graph(store, 35, schema), shapes)
    assert ok and hits == ()
    # two languages at once is fine
    ok, _ = nc.validate(nc.snapshot_graph(store, 8, schema, keys=[(P, LANG)]), shapes)
    assert ok
