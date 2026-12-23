"""Recall to reject: the memory found first says the opposite of the question.

A question word that is missing from the memory is weak evidence against it. Its opposite in the same
place is strong evidence: "가입" where the question says "탈퇴", "highest" where it says "lowest"."""

_NOT = ("불", "비", "무", "미")
# Everyday opposites, written down from general knowledge to fill the gaps of a learner's dictionary.
PAIRS = tuple(tuple(p.split("/")) for p in """
판매/구매 판매/구입 매도/매수 매각/매입 허용/금지 허가/불허 승인/거부 승인/반려 수락/거절 옹호/비판 칭찬/비난 찬성/반대 지지/반대
승리/패배 우승/준우승 처음/마지막 첫/마지막 시작/끝 시작/종료 개막/폐막 개장/폐장 개업/폐업 개통/폐쇄 설립/해산 창설/해체 결성/해체
취임/퇴임 임명/해임 임명/경질 채용/해고 입사/퇴사 입학/자퇴 입대/제대 입원/퇴원 입장/퇴장 입국/출국 전입/전출 복귀/이탈
합의/결렬 체결/파기 연결/단절 통합/분리 합병/분할 결혼/이혼 출생/사망 탄생/죽음 생존/사망 구속/석방 유죄/무죄 체포/석방 기소/불기소
상승/하락 상승/하강 급등/급락 증가/감소 확대/축소 인상/인하 강화/완화 가속/감속 흑자/적자 이익/손실 이득/손해 수익/비용 수출/수입
공급/수요 생산/소비 생산/폐기 저축/지출 대출/상환 공개/비공개 공개/은폐 인정/부인 시인/부인 긍정/부정 가능/불가능 합법/불법
최대/최소 최고/최저 최초/최후 장점/단점 강점/약점 유리/불리 안전/위험 정상/비정상 자연/인공 공격/방어 공격/수비
전진/후퇴 진입/철수 파견/철수 점령/해방 침략/방어 독립/종속 해방/구속 여당/야당 보수/진보 좌파/우파 민주/독재 도입/폐지 신설/폐지
북쪽/남쪽 동쪽/서쪽 북부/남부 동부/서부 북한/남한 오전/오후 낮/밤 여름/겨울 봄/가을 전반/후반 전기/후기 초기/말기 초반/후반
남자/여자 남성/여성 아들/딸 형/동생 누나/동생 아버지/어머니 할아버지/할머니 부모/자식 선배/후배 스승/제자 원고/피고 가해자/피해자
주연/조연 원인/결과 이론/실천 내부/외부 국내/국외 국내/해외 도시/농촌 정부/민간 공립/사립 단기/장기 일시/영구 임시/상설
늘리다/줄이다 올리다/내리다 오르다/내리다 넓히다/좁히다 높이다/낮추다 얻다/잃다 이기다/지다 사다/팔다 열다/닫다
켜다/끄다 붙이다/떼다 밀다/당기다 태어나다/죽다 빠르다/느리다 길다/짧다 넓다/좁다 두껍다/얇다
무겁다/가볍다 강하다/약하다 밝다/어둡다 뜨겁다/차갑다 덥다/춥다 쉽다/어렵다 좋다/나쁘다 같다/다르다 젊다/늙다 새롭다/낡다
""".split())


def widened(table):
    """`table` ({word: opposite words}) with PAIRS added, both ways."""
    out = {w: set(o) for w, o in table.items()}
    for a, b in PAIRS:
        out.setdefault(a, set()).add(b)
        out.setdefault(b, set()).add(a)
    return out


def prefixed(a, b):
    """True when one Korean word is the other with a negating prefix (가능 / 불가능)."""
    short, long = sorted((a, b), key=len)
    return len(short) >= 2 and len(long) == len(short) + 1 and long[0] in _NOT and long[1:] == short


def opposed(missing, have, table):
    """The words of `missing` (question words the text lacks) whose opposite is in `have` (the words of the
    text). `table`: {word: opposite words}."""
    return [w for w in missing if any(o in have for o in table.get(w, ())) or any(prefixed(w, h) for h in have)]
