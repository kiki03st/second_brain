"""Write bench/data/facts.json: structured facts for the hs-observation benchmark.

Deterministic: the only randomness is random.Random(SEED). Run from the repo root:

    python bench/data/gen_facts.py

Every key (subject, attribute) gets a scripted event sequence (create, repeats, changes, ends).
The generator writes, from that script and the true run order, the expected effect of every fact
and the expected final observation of every key. It does not call the code under test.
"""

import json
import random
from pathlib import Path

SEED = 20261216
OUT = Path(__file__).with_name("facts.json")

SUBJECTS = [
    "결제 서버", "결제 서버 백업", "로그인 서비스", "검색 서비스", "알림 서비스",
    "편도체 모듈", "해마 모듈", "시상 모듈", "번역 파이프라인", "자막 파이프라인",
    "모바일 앱", "웹 앱", "데이터 웨어하우스", "주간 보고서", "고객 지원팀",
]
ATTRIBUTES = ["담당자", "버전", "상태", "배포 지역", "포트"]
VALUES = {
    "담당자": ["김민수", "이서연", "박지훈", "최유진", "정하늘", "한도윤", "오세린", "윤재원"],
    "버전": ["1.2.0", "1.3.0", "1.3.1", "2.0.0", "2.1.0", "2.1.4", "3.0.0", "3.0.2"],
    "상태": ["정상", "점검 중", "장애", "읽기 전용", "축소 운영", "시험 운영"],
    "배포 지역": ["서울", "부산", "도쿄", "싱가포르", "프랑크푸르트", "버지니아"],
    "포트": ["5432", "5433", "6379", "8080", "8443", "9000"],
}

# Event scripts. "c" = changes, "r" = repeats, "e" = ends; every script starts with create.
PATTERNS = [
    ("stable", "rrrr"),
    ("stable_long", "rrrrrrr"),
    ("one_change", "rrcrr"),
    ("change_late", "rrrrc"),
    ("two_changes", "rcrcr"),
    ("revert", "rcrrc"),  # A .. B .. back to A
    ("ends", "rrcre"),
    ("ends_unchanged", "rrre"),
    ("many_changes", "crcrcrc"),
    ("change_then_ends", "crre"),
]


def build():
    rng = random.Random(SEED)
    keys = [(s, a) for s in SUBJECTS for a in ATTRIBUTES]
    rng.shuffle(keys)
    keys = keys[:50]

    facts = []
    expected_keys = []
    n = 0
    for k, (subject, attribute) in enumerate(keys):
        name, script = PATTERNS[k % len(PATTERNS)]
        events = ["create"] + [{"r": "repeats", "c": "changes", "e": "ends"}[ch] for ch in script]
        runs = sorted(rng.sample(range(1, 121), len(events)))
        pool = VALUES[attribute][:]
        rng.shuffle(pool)
        values_used = [pool[0]]
        current = pool[0]
        history = []  # [value, from_run, to_run]
        key_facts = []
        ended_run = None
        for event, run in zip(events, runs):
            if event == "changes":
                if name == "revert" and len(values_used) >= 2:
                    new = values_used[0]
                else:
                    new = next(v for v in pool if v not in values_used)
                    values_used.append(new)
                current = new
            ended = event == "ends"
            if ended:
                ended_run = run
            else:
                if history and history[-1][0] == current:
                    history[-1][2] = run
                else:
                    history.append([current, run, run])
            n += 1
            text = f"{subject}의 {attribute}: {current}" + (" (종료)" if ended else "")
            key_facts.append({
                "id": f"f{n:03d}",
                "subject": subject,
                "attribute": attribute,
                "value": current,
                "run": run,
                "ended": ended,
                "text": text,
                "expected_effect": event,
            })
        support = [f["id"] for f in key_facts if not f["ended"] and f["value"] == current]
        expected_keys.append({
            "subject": subject,
            "attribute": attribute,
            "pattern": name,
            "value": current,
            "ended": ended_run is not None,
            "ended_run": ended_run,
            "proof_count": len(support),
            "first_run": runs[0],
            "last_run": runs[-1],
            "history": [{"value": v, "from_run": a, "to_run": b} for v, a, b in history],
        })
        facts.extend(key_facts)

    run_order = sorted(facts, key=lambda f: (f["run"], f["id"]))
    shuffled = facts[:]
    rng.shuffle(shuffled)
    return {
        "description": (
            "Structured facts (subject, attribute, value, run, ended) for hs-observation. "
            "facts: in true run order (run, then id), each with the effect it should have. "
            "shuffled_arrival: the same fact ids in a seeded random arrival order. "
            "observations: the expected final observation per key."
        ),
        "seed": SEED,
        "facts": run_order,
        "shuffled_arrival": [f["id"] for f in shuffled],
        "observations": expected_keys,
    }


if __name__ == "__main__":
    data = build()
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(data['facts'])} facts over {len(data['observations'])} keys -> {OUT}")
