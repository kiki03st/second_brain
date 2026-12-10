from dataclasses import dataclass

from brain.model import MATCH_RULES, Brain
from brain.pathway import Arrival, Hop, passable


@dataclass(frozen=True)
class Enhanced:
    region: str
    path: tuple[Hop, ...]


@dataclass(frozen=True)
class NotEnhanced:
    reason: str


@dataclass(frozen=True)
class EnhancementFailed:
    region: str
    reason: str
    path: tuple[Hop, ...]


def attend(brain: Brain, focus: str, arrival: Arrival | None) -> Enhanced | NotEnhanced | EnhancementFailed:
    if arrival is None:
        return NotEnhanced("도착한 입력이 없습니다")
    match = brain.attention_match
    if match is not None and not MATCH_RULES[match.rule](focus, arrival.content):
        return NotEnhanced(f"내용이 설정과 일치하지 않습니다 (설정={focus}, 규칙={match.rule})")
    route = next((r for r in brain.attention_routes if r.path[-1] == arrival.region), None)
    if route is None:
        return NotEnhanced(f"{arrival.region}로 가는 주의 경로가 없습니다")

    path: tuple[Hop, ...] = ()
    for a, b in zip(route.path, route.path[1:]):
        connection = passable(brain, a, b)
        if connection is None:
            return EnhancementFailed(arrival.region, f"{a}에서 {b}로 지나갈 수 있는 연결이 구조에 없습니다", path)
        path += (Hop(a, b, connection),)
    return Enhanced(arrival.region, path)
