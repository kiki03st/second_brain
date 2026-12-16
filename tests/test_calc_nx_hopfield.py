import math
import random

from brain.calc.nx_hopfield import (
    baseline_recall,
    bit_count_planes,
    bundle,
    cosine,
    hdc_codebook,
    hdc_encode,
    hdc_recall,
    hdc_store_recover,
    hdc_superpose,
    hdc_trace_ids,
    hopfield_encode,
    hopfield_recall,
    store_dot,
    top2_gap,
)

FIELDS = ("kind", "region", "context")
VOCAB = {"kind": ["관찰", "결정", "실패"], "region": ["A", "B", "C", "D"], "context": ["회의", "배포"]}
STORED = [("관찰", "A", "회의"), ("결정", "B", "배포"), ("실패", "C", "회의"), ("관찰", "D", "배포")]


def to_bits(signs):
    """Bipolar list -> int, bit 1 for -1."""
    return sum(1 << i for i, s in enumerate(signs) if s < 0)


def test_baseline_counts_fields_and_breaks_ties_by_lowest_index():
    assert baseline_recall(STORED, {"kind": "결정", "context": "배포"}, FIELDS) == 1
    assert baseline_recall(STORED, {"context": "배포"}, FIELDS) == 1
    assert baseline_recall(STORED, {"kind": "관찰"}, FIELDS) == 0


def test_hopfield_encode_is_one_hot_normalised_with_missing_field_zero():
    x = hopfield_encode({"kind": "결정", "context": "배포"}, VOCAB, FIELDS)
    assert len(x) == 9
    assert math.isclose(sum(v * v for v in x), 1.0)
    assert [i for i, v in enumerate(x) if v] == [1, 8]


def test_hopfield_recalls_partial_cue_at_high_beta_and_blends_at_low_beta():
    patterns = [hopfield_encode(dict(zip(FIELDS, t)), VOCAB, FIELDS) for t in STORED]
    index, xi = hopfield_recall(patterns, hopfield_encode({"region": "C", "context": "회의"}, VOCAB, FIELDS), 8)
    assert index == 2
    # Two stored patterns that match the cue equally stay a blend.
    _, xi = hopfield_recall(patterns, hopfield_encode({"kind": "관찰"}, VOCAB, FIELDS), 1)
    assert top2_gap(patterns, xi) < 1e-9


def test_bundle_is_majority_with_tiebreak_on_zero():
    dim = 4
    vs = [to_bits([1, -1, 1, -1]), to_bits([1, -1, -1, 1]), to_bits([1, 1, -1, -1])]
    assert bundle(vs, dim, 0) == to_bits([1, -1, -1, -1])
    two = [to_bits([1, -1, 1, -1]), to_bits([1, -1, -1, 1])]
    assert bundle(two, dim, to_bits([-1, -1, 1, -1])) == to_bits([1, -1, 1, -1])


def test_bit_count_planes_counts_per_dimension():
    rng = random.Random(0)
    vs = [rng.getrandbits(16) for _ in range(7)]
    planes = bit_count_planes(vs)
    for i in range(16):
        count = sum((p >> i & 1) << j for j, p in enumerate(planes))
        assert count == sum(v >> i & 1 for v in vs)


def test_cosine_of_bipolar_bits():
    assert cosine(0b0000, 0b0000, 4) == 1.0
    assert cosine(0b0000, 0b1111, 4) == -1.0
    assert cosine(0b0011, 0b0000, 4) == 0.0


def test_hdc_codebook_is_seeded():
    assert hdc_codebook(VOCAB, FIELDS, 256, 7) == hdc_codebook(VOCAB, FIELDS, 256, 7)
    assert hdc_codebook(VOCAB, FIELDS, 256, 7) != hdc_codebook(VOCAB, FIELDS, 256, 8)


def test_hdc_recalls_partial_cue():
    book = hdc_codebook(VOCAB, FIELDS, 2000, 3)
    memory = [hdc_encode(dict(zip(FIELDS, t)), book, FIELDS) for t in STORED]
    assert hdc_recall(memory, hdc_encode({"region": "D", "context": "배포"}, book, FIELDS), 2000) == 3


def test_store_dot_matches_explicit_integer_sum():
    rng = random.Random(1)
    dim = 64
    bound = [rng.getrandbits(dim) for _ in range(5)]
    store = (bit_count_planes(bound), 5)
    w = rng.getrandbits(dim)
    m = [sum(-1 if b >> i & 1 else 1 for b in bound) for i in range(dim)]
    expected = sum(m[i] * (-1 if w >> i & 1 else 1) for i in range(dim))
    assert store_dot(store, w, dim) == expected


def test_single_vector_store_recovers_region_for_few_traces():
    dim = 4000
    book = hdc_codebook(VOCAB, FIELDS, dim, 5)
    memory = [hdc_encode(dict(zip(FIELDS, t)), book, FIELDS) for t in STORED]
    ids = hdc_trace_ids(len(STORED), dim, 6)
    store = hdc_superpose(memory, ids)
    assert [hdc_store_recover(store, ids[i], "region", book, VOCAB) for i in range(4)] == ["A", "B", "C", "D"]
