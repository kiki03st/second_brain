"""Deterministic generator for bench/data/fca_items.json and fca_items_noisy.json.

Run from the repo root: python bench/data/gen_fca_items.py
The seeds are stored in the output files. Nothing here reads the implementation.

Design (written before any FCA code):
- 80 memory items, ids m00..m79, each a set of "kind:value" tokens over the kinds
  장소, 사람, 활동, 감정, 시간대.
- 8 hidden categories, each defined by 2-3 attributes (written by hand below). Two pairs
  of categories share one attribute (장소:회사 in c1/c2, 감정:설렘 in c4/c8 is not shared;
  see the table) so overlapping categories are not trivially separable.
- Category sizes 5-10, total memberships 68: 14 items belong to two categories,
  40 items to one, 26 items to none.
- Every item carries 1-3 filler attributes drawn from the attributes that define no
  category (so a filler never completes a category by accident).
- Hard cases on purpose: half of the 26 uncategorised items carry ONE defining
  attribute of a random category (a near miss that is not a member); fillers create
  chance co-occurrences (small spurious concepts).
- The generator asserts that no non-member carries a category's full defining set.
- Noisy file: the same items; every token that is a defining attribute of any category
  is dropped independently with probability 0.1 (separate seed). Ground truth unchanged.
"""

import json
import random
from pathlib import Path

SEED = 20261216
NOISE_SEED = 20261217
DROP_P = 0.1
N_ITEMS = 80
N_DOUBLE = 14
N_SINGLE = 40
TOTAL_MEMBERSHIPS = N_SINGLE + 2 * N_DOUBLE  # 68

VOCAB = {
    "장소": ["회사", "집", "카페", "공원", "학교", "병원", "도서관", "헬스장", "식당", "지하철", "마트", "바다"],
    "사람": ["엄마", "아빠", "친구", "동료", "상사", "연인", "동생", "선생님", "의사", "이웃"],
    "활동": ["회의", "운동", "공부", "식사", "산책", "독서", "쇼핑", "통화", "요리", "청소", "여행", "게임"],
    "감정": ["기쁨", "불안", "피곤", "설렘", "짜증", "평온", "슬픔", "뿌듯함"],
    "시간대": ["아침", "점심", "오후", "저녁", "밤", "새벽"],
}

CATEGORIES = [
    ("c1", "회사 회의", ["장소:회사", "활동:회의", "사람:동료"]),
    ("c2", "회사 야근", ["장소:회사", "시간대:밤", "감정:피곤"]),
    ("c3", "가족 저녁식사", ["장소:집", "사람:엄마", "활동:식사"]),
    ("c4", "친구와 카페", ["장소:카페", "사람:친구"]),
    ("c5", "아침 운동", ["장소:헬스장", "활동:운동", "시간대:아침"]),
    ("c6", "시험 전 도서관", ["장소:도서관", "활동:공부", "감정:불안"]),
    ("c7", "공원 산책", ["장소:공원", "활동:산책", "감정:평온"]),
    ("c8", "연인과 여행", ["사람:연인", "활동:여행", "감정:설렘"]),
]


def draw_sizes(rng):
    while True:
        sizes = [rng.randint(5, 10) for _ in CATEGORIES]
        if sum(sizes) == TOTAL_MEMBERSHIPS:
            return sizes


def assign(rng, sizes):
    """Return list of category-index sets for items 0..N_ITEMS-1."""
    while True:
        cap = list(sizes)
        ids = list(range(N_ITEMS))
        rng.shuffle(ids)
        doubles, singles = ids[:N_DOUBLE], ids[N_DOUBLE:N_DOUBLE + N_SINGLE]
        member = {i: set() for i in range(N_ITEMS)}
        ok = True
        for i in doubles:
            avail = [c for c in range(len(cap)) if cap[c] > 0]
            if len(avail) < 2:
                ok = False
                break
            a, b = rng.sample(avail, 2)
            member[i] = {a, b}
            cap[a] -= 1
            cap[b] -= 1
        if not ok:
            continue
        slots = [c for c in range(len(cap)) for _ in range(cap[c])]
        if len(slots) != len(singles) or min(cap) < 0:
            continue
        rng.shuffle(slots)
        for i, c in zip(singles, slots):
            member[i] = {c}
        return member


def main():
    rng = random.Random(SEED)
    defining = sorted({a for _, _, attrs in CATEGORIES for a in attrs})
    all_attrs = [f"{k}:{v}" for k, vs in VOCAB.items() for v in vs]
    for a in defining:
        assert a in all_attrs, a
    fillers = [a for a in all_attrs if a not in defining]

    sizes = draw_sizes(rng)
    member = assign(rng, sizes)

    items = []
    for i in range(N_ITEMS):
        attrs = set()
        for c in member[i]:
            attrs.update(CATEGORIES[c][2])
        attrs.update(rng.sample(fillers, rng.randint(1, 3)))
        near_miss = None
        if not member[i] and rng.random() < 0.5:
            c = rng.randrange(len(CATEGORIES))
            a = rng.choice(CATEGORIES[c][2])
            attrs.add(a)
            near_miss = CATEGORIES[c][0]
        items.append({"id": f"m{i:02d}", "attrs": sorted(attrs),
                      "categories": sorted(CATEGORIES[c][0] for c in member[i]),
                      "near_miss_of": near_miss})

    # Ground truth check: membership == carries the full defining set.
    for cid, _, attrs in CATEGORIES:
        for it in items:
            carries = set(attrs) <= set(it["attrs"])
            assert carries == (cid in it["categories"]), (cid, it)

    categories = []
    for cid, name, attrs in CATEGORIES:
        members = [it["id"] for it in items if cid in it["categories"]]
        assert 5 <= len(members) <= 10
        categories.append({"id": cid, "name": name, "defining": attrs, "members": members})
    n_double = sum(1 for it in items if len(it["categories"]) == 2)
    assert n_double >= 12

    meta = {
        "seed": SEED,
        "generator": "bench/data/gen_fca_items.py",
        "n_items": N_ITEMS,
        "n_double_members": n_double,
        "n_uncategorised": sum(1 for it in items if not it["categories"]),
        "n_near_miss": sum(1 for it in items if it["near_miss_of"]),
        "filler_pool": fillers,
    }
    out = Path(__file__).resolve().parent
    clean = {"meta": meta, "categories": categories, "items": items}
    (out / "fca_items.json").write_text(json.dumps(clean, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    nrng = random.Random(NOISE_SEED)
    dset = set(defining)
    noisy_items, dropped = [], 0
    for it in items:
        kept = []
        for a in it["attrs"]:
            if a in dset and nrng.random() < DROP_P:
                dropped += 1
                continue
            kept.append(a)
        noisy_items.append(dict(it, attrs=kept))
    nmeta = dict(meta, noise_seed=NOISE_SEED, drop_probability=DROP_P, n_dropped_tokens=dropped,
                 note="same items and ground truth as fca_items.json; each defining-attribute token "
                      "dropped independently with probability 0.1")
    noisy = {"meta": nmeta, "categories": categories, "items": noisy_items}
    (out / "fca_items_noisy.json").write_text(json.dumps(noisy, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"sizes={sizes} doubles={n_double} dropped={dropped}")


if __name__ == "__main__":
    main()
