"""Deterministic generator for bench/data/items.json (calc-om-resurface).

Run from the repo root: python bench/data/gen_items.py
Writes the same file every time (seed below). Written before any implementation.

Part 1, items: 300 memory items, 50 at each priority 0..5 (order shuffled), each with an
initial last-access run drawn uniformly from -60..0. The simulation runs 1..200, one review
session per run; no other accesses happen.

Part 2, versioning script: 12 memory keys, each created with one version. Then 120 operations,
chosen at random: edit (new version becomes active), rollback (a named older version of the key
becomes active again), delete (an inactive version is removed). The expected active version after
each operation is tracked here by plain bookkeeping, independent of any implementation:
create/edit -> the new id; rollback -> the target; delete -> unchanged.
Deletes only name inactive versions; rollbacks only name existing, inactive versions.
"""

import json
import random
from pathlib import Path

SEED = 20261216
N_ITEMS = 300
PRIORITIES = range(6)
INIT_LAST_MIN = -60
RUNS = 200
R = 5
N_KEYS = 12
N_OPS = 120

TOPICS = ["배포 절차", "서버 점검", "회의록", "월간 보고서", "비밀번호 정책", "백업 일정",
          "고객 문의", "예산 계획", "채용 면접", "출장 정산", "보안 감사", "장애 대응"]


def items(rng: random.Random) -> list[dict]:
    pris = [p for p in PRIORITIES for _ in range(N_ITEMS // len(PRIORITIES))]
    rng.shuffle(pris)
    out = []
    for i, p in enumerate(pris):
        topic = TOPICS[i % len(TOPICS)]
        out.append({
            "id": f"m{i:03d}",
            "text": f"{topic} 메모 {i}번",
            "priority": p,
            "last_access": rng.randint(INIT_LAST_MIN, 0),
        })
    return out


def script(rng: random.Random) -> list[dict]:
    ops = []
    versions: dict[str, list[str]] = {}
    active: dict[str, str] = {}
    counter = 0
    keys = [f"k{j:02d}" for j in range(N_KEYS)]

    def new_id(key: str) -> str:
        nonlocal counter
        counter += 1
        return f"{key}@v{counter}"

    for key in keys:
        vid = new_id(key)
        versions[key] = [vid]
        active[key] = vid
        ops.append({"op": "create", "key": key, "id": vid, "content": f"{key} 첫 내용",
                    "expected_active": vid})

    for _ in range(N_OPS):
        key = rng.choice(keys)
        inactive = [v for v in versions[key] if v != active[key]]
        kind = rng.choices(["edit", "rollback", "delete"], weights=[45, 30, 25])[0]
        if kind != "edit" and not inactive:
            kind = "edit"
        if kind == "edit":
            vid = new_id(key)
            versions[key].append(vid)
            active[key] = vid
            ops.append({"op": "edit", "key": key, "id": vid, "content": f"{key} 수정 내용 {vid}",
                        "expected_active": vid})
        elif kind == "rollback":
            target = rng.choice(inactive)
            active[key] = target
            ops.append({"op": "rollback", "key": key, "target": target,
                        "expected_active": target})
        else:
            target = rng.choice(inactive)
            versions[key].remove(target)
            ops.append({"op": "delete", "key": key, "target": target,
                        "expected_active": active[key]})
    return ops


def main() -> None:
    rng = random.Random(SEED)
    data = {
        "seed": SEED,
        "runs": RUNS,
        "review_size": R,
        "sim_seed": SEED + 1,
        "items": items(rng),
        "script": script(rng),
    }
    out = Path(__file__).resolve().parent / "items.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
