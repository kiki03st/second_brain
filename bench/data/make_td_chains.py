"""Writes bench/data/td_chains.json for the calc-td benchmark. Deterministic: no randomness.

Run from the repo root: python bench/data/make_td_chains.py

Each chain is a fixed order of cues within one episode, repeated once per repetition; the reward
arrives after the last cue. Cue text is Korean, as an agent would see the steps of a task.
"""

import json
from pathlib import Path

REPS = 50

CHAINS = [
    {
        "name": "reward",
        "purpose": "A -> B -> C -> 보상 1, 50회. TD는 값이 앞쪽 단서(A)까지 전달될 것으로 기대한다.",
        "cues": [
            {"id": "A", "text": "배포 요청을 받았다"},
            {"id": "B", "text": "테스트가 모두 통과했다"},
            {"id": "C", "text": "배포 명령을 실행했다"},
        ],
        "rewards": [1.0] * REPS,
    },
    {
        "name": "control",
        "purpose": "X -> Y -> Z -> 보상 0, 50회. 대조군: 두 방법 모두 값이 0에 머물러야 한다 (TD가 도움이 되지 않는 경우).",
        "cues": [
            {"id": "X", "text": "로그 파일을 열었다"},
            {"id": "Y", "text": "경고 줄을 검색했다"},
            {"id": "Z", "text": "검색 결과를 닫았다"},
        ],
        "rewards": [0.0] * REPS,
    },
    {
        "name": "extinction",
        "purpose": "P -> Q -> R, 처음 25회는 보상 1, 이후 25회는 보상 제거(0). TD는 R의 값을 다시 잊어야 한다.",
        "cues": [
            {"id": "P", "text": "빌드 캐시를 지웠다"},
            {"id": "Q", "text": "의존성을 다시 설치했다"},
            {"id": "R", "text": "빌드를 다시 돌렸다"},
        ],
        "rewards": [1.0] * 25 + [0.0] * 25,
    },
    {
        "name": "single",
        "purpose": "S -> 보상 1, 50회. 단서가 하나뿐이라 TD와 RW가 같아야 한다 (TD가 이점이 없는 경우).",
        "cues": [
            {"id": "S", "text": "사용자가 고맙다고 했다"},
        ],
        "rewards": [1.0] * REPS,
    },
]


def main() -> None:
    out = Path(__file__).with_name("td_chains.json")
    out.write_text(json.dumps({"chains": CHAINS}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
