"""Deterministic generator for the combination benchmark data (bench/data/combo/combo.json).

Every episode text and query text below is written by hand. The seeded RNG only picks
runs for episodes whose day does not matter, `now` for queries whose time does not matter,
the dev/test split, and the output order.

Calendar convention (stored in meta): run 1 = 2026-03-02 (a Monday), one run per day,
so March = runs 1..30, April = 31..60, May = 61..91, June = 92..120. Weeks run Monday to
Sunday. Canonical windows for the time expressions used in queries:
  오늘 = [now, now]; 어제 = [now-1]; 그저께 = [now-2]; 이틀 전 = [now-2]; N일 전 / 닷새 전 /
  일주일 전 = [now-N]; 지난주 = the Monday..Sunday week before the week of now;
  지난달 = the calendar month before the month of now; N월 = calendar month N.

Run: python3 bench/data/combo/make_combo.py   (rewrites combo.json next to this file)
"""

import datetime
import json
import os
import random

SEED = 20261216
DAY1 = datetime.date(2026, 3, 2)  # run 1, a Monday
MAX_RUN = 120

# ---------------------------------------------------------------- episodes

EPISODES = []  # dicts: key, text, run (None = random), important, topic, entities, family, series, version_group, dup_group


def ep(key, text, run=None, imp=False, topic="", ents=(), family="", series=None, vg=None, dg=None):
    EPISODES.append(dict(key=key, text=text, run=run, important=imp, topic=topic, entities=list(ents),
                         family=family, series=series, version_group=vg, dup_group=dg))


# T1 golds: (key, topic, entities, important, text, exact query, morph query or None, paraphrase query or None)
T1 = [
    ("pho", "food", ["쌀국수집"], False,
     "점심에 회사 앞 쌀국수집에서 양지쌀국수를 먹었는데 국물이 너무 짰다.",
     "양지쌀국수를 먹었던 쌀국수집에서 국물 어땠더라?",
     "양지쌀국수 먹은 쌀국수집 국물 짠 거 기억나?",
     "사무실 근처 베트남 식당 점심, 맛이 어땠더라?"),
    ("dentist", "health", ["치과"], True,
     "오후 반차 내고 치과에서 사랑니 발치했다. 의사 선생님이 이틀은 빨대 쓰지 말래.",
     "사랑니 뽑으러 치과에서 하지 말라고 들은 거 뭐였지?", None,
     "이 뽑은 날 조심하라고 들은 게 뭐였지?"),
    ("passport", "admin", ["구청"], True,
     "구청 가서 여권 재발급 신청했다. 수령은 2주 뒤, 수수료 5만 3천 원.",
     "여권 재발급 수수료 얼마 냈지?",
     "여권을 재발급할 때 수수료가 얼마였지?", None),
    ("laptop", "gadget", ["서비스센터"], False,
     "노트북 키보드에 커피 쏟아서 서비스센터 맡겼다. 메인보드 교체 견적 38만 원 나옴.",
     "노트북 메인보드 교체 견적 얼마 나왔지?", None,
     "컴퓨터에 음료 엎질러서 수리 맡긴 거 비용 얼마였지?"),
    ("plant", "home", ["몬스테라"], False,
     "베란다 몬스테라 잎이 노랗게 변해서 물 주는 걸 열흘에 한 번으로 줄였다.",
     "몬스테라 물 주는 주기 얼마로 줄였지?",
     "몬스테라에 물을 줄 때 주기를 어떻게 바꿨더라?", None),
    ("bike", "repair", ["자전거"], False,
     "한강 가다가 자전거 뒷바퀴 펑크 나서 근처 수리점에서 튜브 갈았다. 만 오천 원.",
     "자전거 뒷바퀴 펑크 났을 때 튜브 가는 데 얼마 들었지?",
     "뒷바퀴에 펑크가 났을 때 튜브를 가는 데 얼마 줬더라?", None),
    ("grandma", "family", ["외할머니", "수원"], False,
     "외할머니 팔순 잔치를 수원 한정식집에서 했다. 사촌들 다 모임.",
     "외할머니 팔순 잔치 어디서 했지?", None,
     "외할머니 여든 생신 때 밥 먹은 데가 어디였지?"),
    ("tax", "finance", ["인사팀"], True,
     "연말정산 서류 중에 기부금 영수증이 빠져서 인사팀에 다시 냈다.",
     "연말정산 기부금 영수증 어디에 다시 냈지?",
     "연말정산에서 기부금이 빠졌던 거 영수증 어디로 냈지?", None),
    ("sneakers", "shopping", ["러닝화"], False,
     "온라인에서 산 러닝화가 반 사이즈 작아서 교환 신청했다. 270으로 다시 받기로.",
     "러닝화가 작아서 교환 신청한 거 몇으로 바꿨지?",
     "러닝화 사이즈가 작았던 거 교환하면서 몇으로 받았지?", None),
    ("concert", "culture", ["아이유", "잠실"], False,
     "잠실에서 아이유 콘서트 봤다. 앵콜 마지막 곡이 '너의 의미'였다.",
     "아이유 콘서트 앵콜 마지막 곡 뭐였지?", None,
     "아이유 공연 앙코르 때 맨 끝에 부른 노래가 뭐였지?"),
    ("wallet", "daily", ["2호선", "시청역"], False,
     "지하철 2호선에 지갑을 두고 내려서 유실물센터에 전화했다. 시청역에서 찾음.",
     "지갑을 두고 내렸을 때 어느 역에서 찾았지?", None, None),
    ("jangjorim", "food", ["장조림"], False,
     "주말에 소고기 장조림 처음 만들어 봤다. 간장이 부족해서 좀 싱거웠다.",
     "소고기 장조림 처음 만들었을 때 간 어땠지?", None, None),
    ("insurance", "finance", ["실손보험"], True,
     "실손보험 청구하려고 진료비 세부내역서 떼러 병원에 다시 갔다.",
     "실손보험 청구하려고 병원에서 뭐 뗐더라?", None, None),
    ("dune", "culture", ["CGV 용산", "듄 파트2"], False,
     "CGV 용산에서 '듄 파트2' 아이맥스로 봤다. 사운드가 압도적이었다.",
     "듄 파트2 아이맥스로 어디서 봤지?", None, None),
    ("bank", "finance", ["토스뱅크"], True,
     "주거래 은행 바꿨다. 급여 통장을 토스뱅크로 옮기고 자동이체 세 개 변경.",
     "급여 통장 토스뱅크로 옮기면서 자동이체 몇 개 바꿨지?", None, None),
    ("cat", "pet", ["보리"], False,
     "고양이 보리가 구토를 해서 동물병원 데려갔다. 헤어볼이라고 함.",
     "고양이 보리가 구토해서 동물병원 갔을 때 뭐라고 했지?", None,
     "우리 냥이 토했을 때 수의사가 원인을 뭐라고 했지?"),
    ("baegundae", "outdoor", ["북한산", "백운대"], False,
     "북한산 백운대 올라갔다. 정상에서 먹은 컵라면이 최고.",
     "백운대 정상에서 뭐 먹었지?", None, None),
    ("license", "admin", ["경찰서"], True,
     "운전면허 적성검사 기간이라 경찰서 가서 갱신했다. 사진 새로 찍음.",
     "운전면허 적성검사 어디 가서 갱신했지?", None, None),
    ("dadphone", "family", ["아빠"], False,
     "아빠 휴대폰을 갤럭시 S24로 바꿔드렸다. 카톡 백업하는 데 한 시간 걸림.",
     "아빠 휴대폰을 바꿔드렸을 때 카톡 백업 몇 시간 걸렸지?", None, None),
    ("coffeemachine", "home", ["드롱기"], False,
     "드롱기 전자동 커피머신 디스케일링 했다. 석 달에 한 번은 해야 한다고.",
     "커피머신 디스케일링 몇 달에 한 번 해야 하지?", None, None),
    ("umbrella", "daily", ["편의점"], False,
     "퇴근길에 갑자기 소나기가 와서 편의점에서 우산을 또 샀다. 집에 우산만 다섯 개.",
     "편의점에서 우산을 또 산 날 집에 우산이 몇 개였지?", None, None),
    ("haircut", "daily", ["미용실"], False,
     "단골 미용실에서 투블럭으로 짧게 잘랐다. 디자이너가 다음엔 다운펌 하자고.",
     "투블럭으로 자를 때 디자이너가 다음엔 뭐 하자고 했지?", None,
     "머리 하러 갔을 때 헤어 선생님이 추천한 시술 뭐였지?"),
    ("parkingfine", "car", ["마트"], False,
     "마트 앞 이면도로에 잠깐 세웠다가 주차 위반 과태료 4만 원 고지서가 날아왔다.",
     "주차 위반 과태료 얼마 나왔지?", None, None),
    ("livingbox", "shopping", ["다이소"], False,
     "이사 대비해서 다이소에서 리빙박스 여섯 개 샀다.",
     "다이소에서 리빙박스 몇 개 샀지?", None, None),
    ("tetanus", "health", ["보건소"], False,
     "보건소에서 파상풍 예방접종 맞았다. 팔이 좀 뻐근함.",
     "파상풍 예방접종 어디서 맞았지?", None, None),
    ("ebook", "finance", ["밀리의 서재"], False,
     "밀리의 서재 연간 구독 결제했다. 11만 9천 원.",
     "밀리의 서재 연간 구독 얼마였지?", None, None),
    ("aircon", "home", ["에어컨"], False,
     "에어컨 필터 청소하고 실외기 위에 쌓인 낙엽 치웠다.",
     "에어컨 필터 청소할 때 실외기 위에 뭐 치웠지?",
     "에어컨의 필터를 청소했던 날 실외기에 뭐가 쌓여 있었지?", None),
    ("nephew", "family", ["서윤", "조카"], False,
     "조카 서윤이 돌잔치. 돌잡이에서 마이크를 잡았다.",
     "서윤이 돌잔치 때 돌잡이로 뭐 잡았지?", None, None),
    ("running", "sport", ["한강 공원"], False,
     "한강 공원에서 10km 달리기 기록 58분. 처음으로 1시간 안에 들어왔다.",
     "10km 달리기 기록 몇 분 나왔지?",
     "10km를 달렸을 때 기록이 몇 분이었지?", None),
    ("fridge", "home", ["냉장고"], False,
     "냉장고 수리 기사님 오심. 냉매 부족이라 충전하고 출장비 포함 12만 원.",
     "냉장고 냉매 충전 비용 얼마 들었지?",
     "냉장고에 냉매가 부족했을 때 수리비 얼마 냈지?", None),
    ("jeju", "travel", ["제주항공"], True,
     "제주도 항공권 예약했다. 제주항공 왕복 9만 8천 원, 다음 달 셋째 주.",
     "제주항공 왕복 항공권 얼마에 예약했지?", None,
     "제주 가는 비행기 표 값이 얼마였더라?"),
    ("eye", "health", ["안과"], False,
     "안과 정기검진. 안압은 정상인데 시력이 좀 떨어졌다고 함.",
     "안과 정기검진 결과 안압은 어땠지?",
     "안압이랑 시력 검사했을 때 결과가 어땠지?", None),
    ("wineclass", "hobby", ["와인 클래스"], False,
     "원데이 와인 클래스 들었다. 피노누아랑 까베르네 차이를 드디어 알겠다.",
     "와인 클래스에서 피노누아랑 뭐 비교했지?", None, None),
    ("sushi", "food", ["회전초밥"], False,
     "팀 점심으로 회전초밥 먹었다. 나 혼자 열두 접시.",
     "회전초밥 먹은 날 나 몇 접시 먹었지?", None, None),
    ("rent", "home", ["집주인"], True,
     "집주인이랑 전세 계약 연장했다. 보증금 2천만 원 올려서 2년 더.",
     "전세 계약 연장하면서 보증금 얼마 올렸지?", None, None),
    ("printer", "gadget", ["프린터"], False,
     "프린터 잉크 다 떨어져서 정품 카트리지 주문. 검정 하나에 2만 4천 원.",
     "프린터 잉크 카트리지 검정 얼마였지?", None, None),
    ("glasses", "daily", ["안경점"], False,
     "안경테 부러져서 안경점에서 티타늄 테로 바꿨다.",
     "안경테 부러져서 무슨 테로 바꿨지?", None, None),
    ("bowling", "hobby", ["볼링"], False,
     "회사 사람들이랑 볼링 쳤는데 최고 점수 142. 스트라이크 네 번.",
     "볼링 쳤을 때 최고 점수 몇 점이었지?", None, None),
    ("dogsit", "pet", ["콩이"], False,
     "친구 강아지 콩이를 주말 동안 맡아줬다. 산책 하루 세 번.",
     "강아지 콩이를 맡아줬을 때 산책 하루 몇 번 했지?", None, None),
    ("cold", "health", ["이비인후과"], False,
     "목감기 걸려서 이비인후과 갔다. 항생제 사흘치 받음.",
     "목감기 때 이비인후과에서 항생제 며칠치 받았지?", None,
     "인후염으로 의원 들렀을 때 약을 며칠 분량 줬더라?"),
    ("marathon", "sport", ["춘천마라톤"], False,
     "가을 춘천마라톤 10km 부문 신청 완료. 참가비 4만 원.",
     "춘천마라톤 참가비 얼마였지?", None, None),
    ("couple", "relationship", ["여자친구", "도우룸", "성수"], False,
     "여자친구랑 1000일. 성수 레스토랑 '도우룸'에서 코스 먹었다.",
     "여자친구랑 1000일 때 간 레스토랑 이름이 뭐였지?", None,
     "애인이랑 천 일 기념으로 저녁 먹은 식당 이름이 뭐였지?"),
    ("tire", "car", ["정비소"], False,
     "자동차 타이어 공기압 경고등 떠서 정비소 갔다. 못이 박혀 있어서 때움.",
     "타이어 공기압 경고등 떴을 때 원인 뭐였지?",
     "타이어에서 공기압이 빠져 경고등이 켜졌던 원인이 뭐였어?", None),
    ("netflix", "culture", ["넷플릭스", "흑백요리사"], False,
     "넷플릭스 '흑백요리사' 정주행 끝. 최애는 나폴리 맛피아.",
     "흑백요리사 정주행 끝내고 최애는 누구였지?", None, None),
    ("stock", "finance", ["삼성전자"], False,
     "삼성전자 주식 열 주 추가 매수. 평단 7만 1천 원.",
     "삼성전자 주식 평단 얼마였지?",
     "삼성전자를 추가로 매수했을 때 평단이 얼마였지?", None),
    ("library", "culture", ["구립도서관", "코스모스"], False,
     "구립도서관에서 '코스모스' 대출. 반납일은 2주 뒤.",
     "구립도서관에서 빌린 코스모스 반납일 언제였지?",
     "구립 도서관에서 코스모스를 빌렸을 때 반납일이 언제야?", None),
    ("phonescreen", "gadget", ["사설 수리점"], False,
     "휴대폰 액정 깨져서 사설 수리점에서 교체. 12만 원.",
     "휴대폰 액정 깨진 거 교체 비용 얼마였지?",
     "액정이 깨졌을 때 교체하는 데 얼마 줬지?", None),
    ("yoga", "sport", ["요가원"], False,
     "회사 근처 요가원 체험 수업. 생각보다 너무 힘들어서 땀범벅.",
     "요가원 체험 수업 어땠지?", None, None),
    ("tteokbokki", "food", ["엽기떡볶이"], False,
     "엽기떡볶이 시켰다가 너무 매워서 반도 못 먹었다.",
     "엽기떡볶이 너무 매워서 반도 못 먹었던 거 언제야?", None, None),
    ("conference", "work", ["판교", "AI 컨퍼런스"], False,
     "판교에서 AI 컨퍼런스 참석. 발표 중에 RAG 평가 세션이 제일 유익했다.",
     "판교에서 AI 컨퍼런스 참석했을 때 제일 유익했던 세션 뭐였지?", None, None),
    ("dryer", "home", ["건조기"], False,
     "건조기 먼지 필터에 구멍 나서 부품 주문했다.",
     "건조기 먼지 필터에 구멍 났을 때 뭐 주문했지?", None, None),
    ("shelter", "volunteer", ["유기견 보호소"], False,
     "주말에 유기견 보호소 봉사 다녀왔다. 견사 청소랑 산책 담당.",
     "유기견 보호소 봉사 때 뭐 담당했지?", None,
     "버려진 강아지들 쉼터에서 자원봉사 했을 때 내가 맡은 일 뭐였지?"),
    ("baseball", "culture", ["LG", "잠실 야구장"], False,
     "잠실 야구장에서 LG 경기 직관. 9회말 끝내기 안타로 이겼다.",
     "LG 경기 직관 갔을 때 어떻게 이겼지?", None, None),
    ("piano", "shopping", ["중고나라"], False,
     "중고나라에서 디지털 피아노 팔았다. 35만 원에 직거래.",
     "디지털 피아노 중고나라에서 얼마에 팔았지?", None, None),
    ("allergy", "health", ["새우"], True,
     "새우 먹고 두드러기 올라와서 알레르기 검사 예약했다.",
     "새우 먹고 두드러기 났을 때 뭐 예약했지?", None,
     "갑각류 때문에 피부 뒤집어진 날 무슨 예약 잡았지?"),
    ("lunchbox", "food", ["도시락"], False,
     "오늘부터 도시락 싸 다니기 시작. 첫 메뉴는 제육볶음.",
     "도시락 싸 다니기 시작한 첫 메뉴 뭐였지?", None, None),
    ("handbag", "family", ["엄마", "백화점"], False,
     "백화점에서 엄마 선물로 가죽 핸드백 샀다.",
     "엄마 선물로 산 가죽 핸드백 어디서 샀지?", None, None),
    ("scale", "health", ["체중계"], False,
     "체중계 새로 샀는데 체지방률이 22%로 나와서 충격.",
     "체중계 새로 샀을 때 체지방률이 몇 퍼센트였지?",
     "체중계를 새로 사서 체지방률을 쟀더니 몇 나왔지?", None),
    ("sleep", "health", ["멜라토닌"], False,
     "요즘 잠이 안 와서 멜라토닌 처방받았다.",
     "잠이 안 와서 처방받은 약 이름이 뭐였지?", None,
     "불면증 때문에 받은 약 뭐였더라?"),
    ("cushion", "work", ["회사"], False,
     "회사 의자가 너무 딱딱해서 허리 쿠션 하나 가져다 놨다.",
     "회사 의자 때문에 가져다 놓은 쿠션 어디용이었지?", None, None),
    ("buscard", "daily", ["교통카드"], False,
     "교통카드 잃어버려서 새로 사고 잔액 환불 신청했다.",
     "교통카드 잃어버렸을 때 잔액 환불 신청했나?", None, None),
    ("gasbill", "home", ["도시가스"], False,
     "도시가스 요금이 지난달보다 두 배 나왔다. 보일러 점검 신청함.",
     "도시가스 요금이 두 배 나왔을 때 뭐 신청했지?", None, None),
    ("museum", "culture", ["국립중앙박물관", "반가사유상"], False,
     "국립중앙박물관 '사유의 방' 반가사유상 보고 왔다. 조명 미쳤음.",
     "국립중앙박물관 사유의 방에서 뭐 봤지?", None,
     "용산에 있는 큰 박물관에서 감명받은 불상이 뭐였지?"),
    ("noise", "home", ["윗집", "관리사무소"], False,
     "윗집 층간소음 때문에 관리사무소에 민원 넣었다.",
     "층간소음 민원 어디에 넣었지?",
     "층간소음으로 민원을 넣은 게 어디였지?", None),
    ("blood", "health", ["헌혈의 집"], False,
     "헌혈의 집에서 전혈 헌혈. 30번째라 은장 받았다.",
     "전혈 헌혈 30번째라 뭐 받았지?",
     "헌혈을 30번째로 했을 때 뭘 받았지?", None),
    ("camping", "outdoor", ["가평"], False,
     "가평 캠핑장에서 1박. 밤에 텐트 폴대 하나 부러짐.",
     "가평 캠핑장에서 텐트 뭐가 부러졌지?",
     "가평에 있는 캠핑장으로 갔을 때 텐트의 폴대가 부러진 거 언제였지?", None),
    ("toeic", "study", ["토익 스피킹"], False,
     "토익 스피킹 시험 봤다. IM3 목표.",
     "토익 스피킹 목표 등급 뭐였지?", None, None),
    ("newhire", "work", ["김하은"], False,
     "우리 팀에 신입 김하은 씨 입사. 사수는 내가 맡게 됨.",
     "신입 김하은 씨 사수 누가 맡았지?", None, None),
    ("cleaning", "home", ["깔끔이네"], False,
     "입주 청소 업체 '깔끔이네' 불러서 대청소. 25만 원.",
     "깔끔이네 대청소 비용 얼마였지?", None, None),
    ("naengmyeon", "food", ["평양냉면"], False,
     "평양냉면 처음 먹어봤는데 밍밍해서 식초 잔뜩 넣었다.",
     "평양냉면 처음 먹었을 때 뭐 넣었지?", None, None),
    ("watch", "gadget", ["애플워치"], False,
     "애플워치 배터리 성능이 78%라 교체 예약 잡았다.",
     "애플워치 배터리 성능 몇 퍼센트였지?", None, None),
    ("kickboard", "daily", ["공유 킥보드"], False,
     "공유 킥보드 타다가 보도블록에 걸려 넘어졌다. 무릎 까짐.",
     "공유 킥보드 타다 넘어졌을 때 어디 다쳤지?", None, None),
]
for key, topic, ents, imp, text, _q, _m, _p in T1:
    ep("t_" + key, text, imp=imp, topic=topic, ents=ents, family="single")

# Distractor clusters: 6 topics x 4 episodes; 3 per cluster are golds.
CLUSTERS = {
    "cafe": [
        ("cafe1", "망원동 카페 '오후세시'에서 아이스 라떼 마시면서 보고서 마무리했다.", ["오후세시", "망원동"]),
        ("cafe2", "성수동 카페에서 라떼 마시다가 노트북 충전기를 두고 나왔다. 내일 찾으러 가야 함.", ["성수동"]),
        ("cafe3", "회사 1층 카페 라떼가 오늘따라 너무 써서 반 남겼다.", ["회사 1층 카페"]),
        ("cafe4", "지은이랑 연희동 카페 투어. 핸드드립 마시고 원두 한 봉지 샀다.", ["지은", "연희동"]),
    ],
    "parcel": [
        ("ship1", "쿠팡에서 시킨 무선 청소기 택배가 옆 동으로 잘못 배송됐다.", ["쿠팡"]),
        ("ship2", "택배 상자가 젖은 채로 와서 안에 든 책 표지가 다 울었다.", []),
        ("ship3", "무신사에서 산 셔츠 택배 반품 접수했다. 회수는 모레.", ["무신사"]),
        ("ship4", "택배 기사님이 문 앞에 둔 생수 묶음을 누가 가져갔다. CCTV 확인 요청함.", []),
    ],
    "movie": [
        ("mov1", "혼자 조조로 '파묘' 봤다. 생각보다 무서워서 팝콘을 거의 못 먹음.", ["파묘"]),
        ("mov2", "동생이랑 영화 보러 갔는데 예매 시간을 착각해서 30분 늦었다.", ["동생"]),
        ("mov3", "영화관에서 영화 끝나고 쿠키 영상 기다렸는데 없었다. 괜히 기다림.", []),
        ("mov4", "영화관 팝콘 가격이 또 올랐다. 콤보가 만 원 넘음.", []),
    ],
    "dinner": [
        ("din1", "팀 회식으로 삼겹살집 갔다. 2차는 노래방, 새벽 1시에 귀가.", []),
        ("din2", "회식 자리에서 팀장님이 하반기 조직 개편 얘기를 슬쩍 꺼냈다.", ["팀장님"]),
        ("din3", "부서 회식 장소 예약 담당이 됐다. 을지로 노포 고깃집으로 12명 예약.", ["을지로"]),
        ("din4", "회식 끝나고 대리운전 불렀는데 기사님이 40분 만에 옴.", []),
    ],
    "hike": [
        ("hike1", "관악산 연주대까지 올랐다. 내려오는 길에 발목을 살짝 삐끗했다.", ["관악산"]),
        ("hike2", "등산화 새로 사서 처음 산에 갔다. 뒤꿈치에 물집이 잡혔다.", []),
        ("hike3", "청계산 올랐다가 내려와서 막걸리에 파전 먹었다.", ["청계산"]),
        ("hike4", "산악회 따라 설악산 대청봉 당일치기 산행. 왕복 11시간 걸렸다.", ["설악산"]),
    ],
    "client": [
        ("work1", "고객사 미팅에서 견적서 단가를 10% 낮춰 달라는 요청을 받았다.", ["고객사"]),
        ("work2", "견적서 양식이 바뀌어서 지난 견적 전부 새 양식으로 다시 만들었다.", []),
        ("work3", "고객사에 보낸 메일에 첨부 파일을 빼먹어서 다시 보냈다. 민망.", ["고객사"]),
        ("work4", "고객사 담당자가 바뀌었다. 새 담당자는 오지훈 과장.", ["고객사", "오지훈"]),
    ],
}
for topic, items in CLUSTERS.items():
    for key, text, ents in items:
        ep("c_" + key, text, topic=topic, ents=ents, family="cluster")

DISTRACTOR_Q = [
    ("cafe2", "카페에서 라떼 마시다가 충전기 두고 온 데가 어디였지?"),
    ("cafe1", "카페에서 라떼 마시면서 보고서 끝낸 데가 어디였지?"),
    ("cafe4", "카페 가서 원두 한 봉지 사 온 게 어디였지?"),
    ("ship1", "택배가 옆 동으로 잘못 간 거 뭐 시킨 거였지?"),
    ("ship3", "셔츠 택배 반품 회수 언제라고 했지?"),
    ("ship4", "문 앞에 둔 택배 없어졌을 때 뭐였지?"),
    ("mov2", "영화 보러 갔다가 예매 시간 착각했던 거 누구랑 갔지?"),
    ("mov4", "영화관 팝콘 콤보 가격 얼마였지?"),
    ("mov1", "혼자 영화 보다가 무서워서 팝콘 못 먹은 거 제목이 뭐였지?"),
    ("din2", "회식 때 팀장님이 꺼낸 얘기 뭐였지?"),
    ("din3", "회식 장소 예약할 때 몇 명으로 잡았지?"),
    ("din4", "회식 끝나고 대리운전 얼마나 기다렸지?"),
    ("hike2", "새로 산 등산화 신고 산에 갔을 때 어디 물집 잡혔지?"),
    ("hike3", "산에 올랐다가 내려와서 막걸리 마신 데가 어디였지?"),
    ("hike1", "산 내려오다가 발목 삐끗했던 데가 어디였지?"),
    ("work1", "고객사 미팅에서 견적 단가 얼마나 낮춰 달라고 했지?"),
    ("work3", "고객사에 메일 보낼 때 뭘 빼먹었지?"),
    ("work4", "고객사 새 담당자 이름이 뭐였지?"),
]

# Duplicate groups: members are rewrites (some exact copies) recorded within 0..2 days.
DUPS = [
    ("park", "car", ["B2"], False, "주차장 몇 번 기둥 옆에 차 세웠지?", [
        "지하 주차장 B2 37번 기둥 옆에 차 세웠다.",
        "지하 주차장 B2 37번 기둥 옆에 차 세웠다.",
        "차는 B2층 37번 기둥 근처에 세워 둠."]),
    ("wedding", "friend", ["혜진", "라움"], True, "혜진이 결혼식 몇 시였지?", [
        "대학 동기 혜진이 결혼식이 5월 16일 토요일 정오, 강남 라움.",
        "혜진이 결혼식 5/16(토) 12시 강남 라움 아트센터.",
        "혜진 결혼식 5월 16일 12시, 라움!"]),
    ("derm", "health", ["피부과"], True, "피부과 약 언제 먹어야 하지?", [
        "피부과에서 받은 약은 아침저녁 식후 30분에 먹으라고 함.",
        "피부과 약 아침저녁 식후 30분 복용."]),
    ("charger", "family", ["동생"], False, "동생이 사다 달라던 충전기 몇 W짜리였지?", [
        "동생이 부탁한 노트북 충전기, C타입 65W짜리로 사다 주기.",
        "동생 부탁: 65W C타입 충전기 사 가기."]),
    ("tuition", "family", ["누나", "조카"], False, "조카 피아노 학원비 얼마 보냈지?", [
        "누나 부탁으로 조카 피아노 학원비 18만 원 국민은행으로 이체.",
        "조카 피아노 학원비 18만 원 이체 완료 (누나 부탁, 국민은행)."]),
    ("omega", "health", ["오메가3"], False, "오메가3 언제 먹기로 했지?", [
        "오메가3는 아침 식사 직후에 먹기로 했다.",
        "오메가3 아침 식사 직후 복용으로 정함.",
        "오메가3는 아침 식사 직후에 먹기로 했다."]),
    ("badge", "work", ["총무팀"], False, "출입증 다시 발급받는 비용 얼마였지?", [
        "회사 출입증 잃어버려서 총무팀에 다시 발급해 달라고 신청. 비용 만 원.",
        "출입증 다시 발급 신청함 (총무팀, 만 원)."]),
    ("housewarming", "friend", ["수빈"], False, "수빈이 집들이에 뭐 사 가기로 했지?", [
        "토요일 저녁 7시에 수빈이네 집들이. 휴지 말고 와인 사 가기로.",
        "수빈이 집들이 토요일 7시! 선물은 와인."]),
    ("appidea", "idea", [], False, "냉장고 재료로 레시피 추천하는 앱 아이디어 언제 적었지?", [
        "앱 아이디어: 냉장고 재료 사진 찍으면 레시피 추천해 주기.",
        "아이디어 메모 - 냉장고 재료 사진으로 레시피 추천해 주는 앱."]),
    ("rentacar", "travel", ["김포공항"], True, "렌터카 반납 몇 시까지였지?", [
        "렌터카 반납은 일요일 오후 6시까지, 김포공항 지점.",
        "렌터카 일요일 18시 김포공항 지점 반납."]),
    ("laundry", "daily", ["세탁소"], False, "세탁소에 맡긴 코트 언제 찾으러 가지?", [
        "세탁소에 겨울 코트 두 벌 맡김. 찾는 날은 다음 주 수요일.",
        "겨울 코트 2벌 세탁소 맡겼고 수요일에 찾기.",
        "세탁소에 겨울 코트 두 벌 맡김. 찾는 날은 다음 주 수요일."]),
    ("hotel", "travel", [], False, "호텔 예약 취소하고 환불 며칠 걸린다고 했지?", [
        "호텔 예약 취소했는데 환불까지 영업일 기준 5일 걸린다고 함.",
        "호텔 예약 취소, 환불은 영업일 5일 소요.",
        "호텔 예약 취소 완료. 환불은 영업일 기준 5일."]),
    ("dadgift", "family", ["아빠"], False, "아빠 생신 선물 후보 뭐 적어 뒀지?", [
        "아빠 생신 선물 후보: 등산 스틱, 블루투스 이어폰.",
        "아빠 생신 선물로 등산 스틱이랑 블루투스 이어폰 중 고민."]),
    ("python", "study", ["인프런"], False, "파이썬 강의 몇 강까지 들었지?", [
        "인프런 파이썬 강의 3강까지 들음. 리스트 컴프리헨션 헷갈림.",
        "파이썬 강의 3강까지 수강. 리스트 컴프리헨션이 헷갈린다."]),
    ("recycle", "home", [], False, "아파트 분리수거 무슨 요일이지?", [
        "우리 아파트 분리수거는 화요일 저녁이랑 토요일 오전.",
        "분리수거 요일: 화 저녁, 토 오전.",
        "아파트 분리수거 화요일 저녁, 토요일 오전."]),
    ("workshop", "work", ["양평"], False, "워크숍 어디로 가지?", [
        "다음 달 워크숍은 양평 리조트, 1박 2일.",
        "워크숍 장소 양평 리조트로 확정, 1박 2일."]),
    ("bp", "health", [], True, "아침 혈압 얼마 나왔었지?", [
        "아침 혈압 128/84. 커피 줄여야겠다.",
        "아침 혈압 128/84. 커피 줄여야겠다."]),
    ("malatang", "food", ["신림", "라화쿵부"], False, "추천받은 마라탕 집 어디였지?", [
        "직장 동료가 추천한 마라탕 집: 신림 '라화쿵부'.",
        "마라탕 맛집 추천받음 - 신림 라화쿵부."]),
]
for g, topic, ents, imp, _q, texts in DUPS:
    for i, text in enumerate(texts):
        ep("d_%s_%d" % (g, i + 1), text, imp=imp, topic=topic, ents=ents, family="dup", dg=g)

# Recurring situations (series), fixed runs.
SERIES = {
    "pt": ("exercise", ["PT", "트레이너"], [
        (9, "PT 첫 수업. 인바디 재고 트레이너랑 3개월 목표 잡았다. 체지방 5kg 감량."),
        (30, "PT 수업에서 하체 위주로 스쿼트랑 런지. 트레이너가 무릎이 안으로 모인다고 지적함."),
        (40, "PT 수업 등 운동 날. 랫풀다운 하다가 광배에 자극 오는 느낌을 처음 알았다."),
        (44, "PT 수업에서 벤치프레스 40kg 성공. 트레이너가 다음엔 42.5kg 가자고 함."),
        (85, "PT 수업 마지막 회차. 인바디 다시 쟀더니 체지방 4.2kg 빠짐."),
    ]),
    "mom": ("family", ["엄마"], [
        (3, "저녁에 엄마랑 통화. 아빠 허리가 또 안 좋으시다고 걱정하셨다."),
        (20, "엄마랑 통화했는데 이번 주말에 반찬 보내 주신다고 함. 멸치볶음이랑 깻잎."),
        (47, "엄마랑 통화. 이모가 다음 달에 미국에서 들어오신대."),
        (75, "엄마랑 한참 통화했다. 동네 친구분들이랑 제주도 여행 다녀오셨다고 자랑."),
        (110, "엄마랑 통화. 여름휴가 때 같이 강릉 가자고 하셔서 일정 맞춰 보기로 했다."),
    ]),
    "meeting": ("work", ["주간 회의"], [
        (15, "팀 주간 회의. 2분기 KPI 초안 공유, 내 담당은 고객 이탈률 분석."),
        (22, "주간 회의에서 이탈률 분석 중간 결과 발표. 팀장님이 코호트로 쪼개 보자고 함."),
        (64, "주간 회의. 신규 프로젝트 킥오프 일정이 6월 첫째 주로 잡혔다."),
        (71, "주간 회의에서 내가 회의록 담당으로 지정됨. 매주 월요일 오후에 공유해야 함."),
        (106, "주간 회의. 상반기 성과 리뷰 자료를 금요일까지 내라고 함."),
    ]),
    "english": ("study", ["영어 회화", "제이슨"], [
        (11, "영어 회화 학원 첫날. 레벨 테스트 결과 중급반 배정."),
        (18, "영어 회화 수업에서 자기소개를 했는데 선생님 제이슨이 발음 좋다고 칭찬."),
        (25, "영어 회화 수업 주제는 여행. 공항에서 쓰는 표현 위주로 연습."),
        (58, "영어 회화 수업 결석. 야근 때문에 못 갔다. 보강은 목요일."),
        (95, "영어 회화 수업에서 프레젠테이션 실습. 슬라이드 세 장으로 3분 발표."),
    ]),
    "physio": ("health", ["도수치료", "정형외과"], [
        (33, "정형외과에서 도수치료 첫 회. 골반이 틀어져 있다고 함."),
        (36, "도수치료 2회차. 치료사님이 엎드려 자는 습관 고치라고 했다."),
        (50, "도수치료 받고 나니 허리가 한결 가벼움. 실비 청구용 영수증 챙김."),
        (54, "도수치료 갔는데 담당 치료사님이 바뀌었다. 새 선생님은 압이 더 셈."),
        (99, "도수치료 마지막 회차. 이제 집에서 스트레칭만 꾸준히 하라고 함."),
    ]),
    "bookclub": ("hobby", ["독서 모임"], [
        (13, "독서 모임 3월 책은 '불편한 편의점'. 다들 결말이 좀 뻔하다는 의견."),
        (41, "독서 모임에서 '아몬드' 토론. 내가 발제 맡았다."),
        (69, "독서 모임 장소가 강남역 스터디카페로 바뀜. 이번 책은 '물고기는 존재하지 않는다'."),
        (97, "독서 모임 회식. 다음 책 고르기 투표에서 '이처럼 사소한 것들'이 뽑혔다."),
        (118, "독서 모임 '이처럼 사소한 것들' 토론. 분량이 짧아서 다들 다 읽어 옴."),
    ]),
    "grocery": ("shopping", ["마트"], [
        (6, "동네 마트에서 장 봤다. 계란 한 판, 두부, 대파, 우유."),
        (27, "마트 장보기. 삼겹살 세일해서 두 근 샀다."),
        (55, "마트에서 장 보는데 수박이 한 통에 3만 원이라 그냥 내려놓음."),
        (83, "마트 장보기. 다음 주 도시락 재료로 닭가슴살 열 팩."),
        (112, "마트에서 장 봤다. 캠핑 갈 거라 숯이랑 목살, 쌈채소."),
    ]),
    "soccer": ("exercise", ["조기축구"], [
        (7, "조기축구 첫 참가. 오른쪽 수비 봤는데 숨이 턱까지 참."),
        (14, "조기축구에서 첫 골 넣었다. 코너킥 세컨볼 발리."),
        (49, "조기축구 하다가 발목 접질림. 한 주 쉬어야 할 듯."),
        (56, "조기축구 복귀. 테이핑하고 뛰었는데 괜찮았다."),
        (105, "조기축구 회비 정산. 상반기 회비 6만 원 냄."),
    ]),
}
for s, (topic, ents, items) in SERIES.items():
    for run, text in items:
        ep("s_%s_%03d" % (s, run), text, run=run, topic=topic, ents=ents, family="series", series=s,
           imp=(s == "physio" and run == 33) or (s == "soccer" and run == 49))

# Facts that change over time (version groups), fixed runs.
VERSIONS = {
    "wifi": ("work", ["회사 와이파이"], [
        (10, "회사 와이파이 비밀번호가 바뀌었다. 새 비번은 sky2026!"),
        (52, "회사 와이파이 비밀번호 또 변경됨. 이번엔 blue0421"),
        (96, "회사 와이파이 비밀번호 바뀜. 새 비밀번호 green0605"),
    ]),
    "locker": ("exercise", ["헬스장 사물함"], [
        (9, "헬스장 개인 사물함 배정받음. 112번, 비번은 0731."),
        (48, "헬스장 사물함 자리 옮김. 이제 205번."),
        (88, "헬스장 사물함 다시 바꿨다. 1층 37번으로."),
    ]),
    "doorlock": ("home", ["도어락"], [
        (2, "이사 와서 현관 도어락 비밀번호 설정. 4729*"),
        (63, "현관 도어락 비밀번호 바꿨다. 새 번호 8153*"),
        (101, "도어락 배터리 갈면서 비밀번호도 변경. 이제 3906*"),
    ]),
    "desk": ("work", ["우리 팀 자리"], [
        (19, "우리 팀 자리가 7층 동쪽으로 이동했다."),
        (67, "조직 개편으로 우리 팀 자리가 9층 창가 쪽으로 옮겨졌다."),
        (103, "우리 팀 자리 또 이동. 이번엔 5층 라운지 옆."),
    ]),
    "sibphone": ("family", ["동생"], [
        (24, "동생 새 번호 저장. 010-4821-7730"),
        (79, "동생이 알뜰폰으로 옮기면서 번호 바꿨다. 010-9375-1048"),
    ]),
    "scaling": ("health", ["치과", "스케일링"], [
        (28, "치과 스케일링 예약. 4월 15일 오후 2시."),
        (34, "치과에서 전화 와서 스케일링 예약을 4월 17일 오전 10시로 변경."),
        (39, "스케일링 예약 다시 옮김. 4월 22일 저녁 7시."),
    ]),
    "commute": ("daily", ["출근"], [
        (17, "출근할 때 이제 273번 버스 타고 신촌에서 2호선 환승."),
        (66, "출근 경로 바꿈. 집 앞에서 7016번 타면 회사까지 한 번에 간다."),
        (108, "회사 셔틀버스 생겨서 출근은 이제 셔틀로. 7시 40분에 역 앞에서 탑승."),
    ]),
    "meal": ("work", ["식대 지원"], [
        (21, "회사 식대 지원이 한 끼 8천 원으로 정해졌다."),
        (81, "식대 지원 한 끼 1만 원으로 인상!"),
    ]),
}
for g, (topic, ents, items) in VERSIONS.items():
    for run, text in items:
        ep("v_%s_%03d" % (g, run), text, run=run, topic=topic, ents=ents, family="version", vg=g, imp=True)

# Multihop: (name, query entity, bridge run, bridge text, bridge entities, gold run, gold text, gold entities, query)
MULTIHOP = [
    ("minsu", "민수", 12, "민수 형 와이프가 연남동에 '밀담'이라는 빵집을 열었다.", ["민수", "밀담"],
     26, "밀담 들러서 소금빵이랑 무화과 깜빠뉴 포장해 왔다.", ["밀담"],
     "민수 형네 가게에서 내가 뭐 샀더라?"),
    ("jieun", "지은", 30, "지은이가 '파친코' 꼭 읽어 보라고 추천해 줬다.", ["지은", "파친코"],
     58, "파친코 2권까지 다 읽었다. 선자 이야기가 오래 남는다.", ["파친코"],
     "지은이가 권한 소설 어디까지 봤지?"),
    ("junho", "준호", 70, "입사 동기 준호가 6월 첫 토요일에 '더채플 청담'에서 결혼한다고 청첩장을 줬다.", ["준호", "더채플 청담"],
     97, "더채플 청담 도착. 주차가 지옥이었고 식사는 뷔페였다.", ["더채플 청담"],
     "준호 결혼식 밥 어땠지?"),
    ("teamlead", "박 팀장", 15, "박 팀장님은 칠레 와인 '몬테스 알파'만 드신다고 한다.", ["박 팀장", "몬테스 알파"],
     62, "몬테스 알파 한 병 포장해서 승진 축하 선물로 드림.", ["몬테스 알파"],
     "박 팀장님 좋아하는 술, 무슨 일 때문에 챙겼었지?"),
    ("daeun", "다은", 44, "회사 후배 다은이가 부산 해운대 근처 '모모스 커피'를 강력 추천했다.", ["다은", "모모스 커피"],
     51, "모모스 커피 원두 택배로 주문. 에티오피아 게샤.", ["모모스 커피"],
     "다은이가 추천한 데서 뭐 시켰지?"),
    ("sister", "누나", 23, "누나네 가족이 세종시 한뜰마을 아파트로 이사했다.", ["누나", "한뜰마을"],
     46, "세종 한뜰마을 놀러 감. 2층 침대 들여놨는데 조카가 신나서 안 내려옴.", ["한뜰마을", "조카"],
     "누나네 새 아파트 방문했을 때 아이 방에 뭐가 있었지?"),
    ("seojin", "서진", 35, "대학원 서진 선배가 '오롯'이라는 도예 공방을 차렸다.", ["서진", "오롯"],
     65, "오롯에서 물레 체험. 머그컵 하나 만들었는데 비뚤어짐.", ["오롯"],
     "서진 선배가 차린 곳에서 내 작품 어떻게 나왔지?"),
    ("hyunwoo", "현우", 18, "옆자리 현우 씨 고향이 전주인데, 거기 '조점례 피순대'가 원조라고 했다.", ["현우", "전주", "조점례 피순대"],
     87, "전주 여행 둘째 날 조점례 피순대에서 순대국밥. 웨이팅 40분.", ["전주", "조점례 피순대"],
     "현우 씨 고향 가서 먹은 게 뭐였지?"),
    ("yogateacher", "요가 선생님", 57, "요가 선생님이 추천해 준 폼롤러는 '트리거포인트' 제품.", ["요가 선생님", "트리거포인트"],
     61, "트리거포인트 폼롤러 도착. 종아리 문질렀더니 아파서 비명 지름.", ["트리거포인트"],
     "요가 선생님이 권한 운동 도구 써 보니 어땠지?"),
    ("dongwook", "동욱", 38, "회사 선배 동욱 형이 봉천동에 '라이언 치킨' 가맹점을 냈다.", ["동욱", "라이언 치킨"],
     80, "라이언 치킨 봉천점에서 반반 치킨 포장. 양념이 달달했다.", ["라이언 치킨"],
     "동욱 형이 차린 가게 메뉴 맛 어땠지?"),
    ("yuna", "윤아", 66, "윤아가 다니는 필라테스 센터 이름이 '코어앤밸런스'래.", ["윤아", "코어앤밸런스"],
     72, "코어앤밸런스 원데이 클래스 들음. 리포머 기구가 생각보다 어렵다.", ["코어앤밸런스"],
     "윤아가 다니는 운동 센터 가 봤을 때 어땠지?"),
    ("gyeongsu", "경수", 8, "중학교 동창 경수가 '해담'이라는 한우 오마카세 셰프로 일한다.", ["경수", "해담"],
     47, "해담 다녀옴. 한우 오마카세 1인 12만 원인데 서비스로 육회까지 받았다.", ["해담"],
     "경수네 가게 가서 밥값 얼마 나왔지?"),
    ("neighbor", "옆집 할머니", 4, "옆집 할머니가 키우시는 진돗개 이름은 백구라고 한다.", ["옆집 할머니", "백구"],
     90, "백구가 현관 앞에 와서 꼬리 흔들길래 육포 하나 나눠 먹음.", ["백구"],
     "옆집 할머니 강아지랑 무슨 일 있었지?"),
    ("taehyun", "태현", 53, "대학 동기 태현이가 성수동에 '종이숲'이라는 문구점을 열었다.", ["태현", "종이숲"],
     102, "성수동 종이숲에서 만년필 잉크 두 병이랑 노트 샀다.", ["종이숲"],
     "태현이가 연 가게에서 뭐 골랐지?"),
]
for name, _qe, brun, btext, bents, grun, gtext, gents, _q in MULTIHOP:
    ep("m_%s_bridge" % name, btext, run=brun, topic="people", ents=bents, family="multihop_bridge")
    ep("m_%s_gold" % name, gtext, run=grun, topic="people", ents=gents, family="multihop_gold")

# Fillers: ordinary days that share words with the no-answer queries (near misses).
FILLERS = [
    ("pool", "동네에 새 수영장이 생긴다는 현수막이 붙었다. 개장은 7월."),
    ("sibling", "동생이 이사 도와주러 와서 같이 짜장면 시켜 먹었다."),
    ("taco", "쌀국수집 옆에 새로 생긴 타코집 줄이 엄청 길었다."),
    ("carwash", "세차장 앞을 지나가는데 줄이 너무 길어서 그냥 지나쳤다."),
    ("cake", "카페에서 케이크 사진만 찍고 먹지는 않았다. 다이어트 중."),
    ("courier", "택배 기사님이 늘 친절하셔서 음료수 하나 드렸다."),
    ("karaoke", "회식 2차 노래방에서 팀장님이 발라드만 부르셨다."),
    ("pianoshop", "피아노 학원 앞을 지나는데 아이들 연주 소리가 들려서 괜히 배우고 싶어졌다."),
    ("dermwait", "피부과 대기실에서 한 시간 기다렸다. 진료는 5분."),
    ("parkreg", "아파트 주차 등록하려고 관리사무소 갔는데 점심시간이라 허탕."),
    ("bikecommute", "자전거 타고 출근해 볼까 고민 중. 왕복 18km."),
    ("iusong", "아이유 신곡 나와서 출근길 내내 들었다."),
]
for key, text in FILLERS:
    ep("f_" + key, text, topic="filler", family="filler")

# ---------------------------------------------------------------- queries

QUERIES = []  # dicts: tier, kinds, text, now (None = random), gold spec, hidden


def q(tier, kinds, text, gold, now=None, **hidden):
    QUERIES.append(dict(tier=tier, kinds=kinds, text=text, now=now, gold=gold, hidden=hidden))


for key, topic, ents, imp, text, exact_q, morph_q, para_q in T1:
    q("T1", ["exact"], exact_q, ("ep", "t_" + key))
    if morph_q:
        q("T2", ["morph"], morph_q, ("ep", "t_" + key))
    if para_q:
        q("T3", ["paraphrase"], para_q, ("ep", "t_" + key))

for key, text in DISTRACTOR_Q:
    q("T2", ["distractor"], text, ("ep", "c_" + key))

for g, topic, ents, imp, text, texts in DUPS:
    q("T2", ["duplicate"], text, ("dup", g))

RECENT_Q = [
    ("pt", 35, "마지막으로 PT 받았을 때 뭐 했지?"),
    ("pt", 50, "가장 최근 PT 수업에서 트레이너가 뭐래?"),
    ("mom", 25, "엄마랑 마지막으로 통화했을 때 무슨 얘기했지?"),
    ("mom", 60, "최근에 엄마랑 통화한 내용이 뭐였지?"),
    ("mom", 115, "엄마랑 제일 최근 통화에서 뭐라셨지?"),
    ("meeting", 26, "지난번 주간 회의에서 뭐 했지?"),
    ("meeting", 75, "가장 최근 주간 회의 내용이 뭐였지?"),
    ("english", 21, "영어 회화 수업 최근에 뭐 했더라?"),
    ("english", 70, "마지막 영어 회화 수업 때 무슨 일 있었지?"),
    ("physio", 40, "최근 도수치료 때 치료사님이 뭐라셨지?"),
    ("physio", 57, "마지막으로 도수치료 받았을 때 어땠지?"),
    ("physio", 105, "제일 최근 도수치료 때 들은 말이 뭐였지?"),
    ("bookclub", 50, "최근 독서 모임에서 무슨 책 했지?"),
    ("bookclub", 100, "지난번 독서 모임에서 뭐 했지?"),
    ("grocery", 30, "최근에 마트에서 뭐 샀지?"),
    ("grocery", 90, "마지막으로 장 볼 때 뭐 샀더라?"),
    ("soccer", 60, "최근 조기축구 어땠지?"),
    ("soccer", 110, "지난번 조기축구 때 무슨 일 있었지?"),
]
for s, now, text in RECENT_Q:
    q("T2", ["recent"], text, ("recent", s), now=now, series=s)

# time expressions: ("today",) ("days_ago", n) ("last_week",) ("last_month",) ("month", m)
TEMPORAL_Q = [
    ("pt", 45, ("days_ago", 5), "5일 전 PT 수업에서 뭐 배웠지?"),
    ("pt", 33, ("days_ago", 3), "3일 전 PT 때 트레이너가 뭐 지적했지?"),
    ("mom", 80, ("last_month",), "지난달에 엄마랑 통화했을 때 무슨 얘기했지?"),
    ("mom", 77, ("days_ago", 2), "그저께 엄마랑 통화한 내용이 뭐였지?"),
    ("meeting", 73, ("last_week",), "지난주 주간 회의에서 뭐 정해졌지?"),
    ("meeting", 24, ("last_week",), "지난주 주간 회의 때 내 담당이 뭐였지?"),
    ("english", 25, ("days_ago", 7), "일주일 전 영어 회화 수업에서 뭐 했지?"),
    ("english", 100, ("month", 4), "4월 영어 회화 수업 때 무슨 일 있었지?"),
    ("physio", 55, ("days_ago", 5), "5일 전 도수치료 받았을 때 어땠지?"),
    ("physio", 38, ("days_ago", 2), "이틀 전 도수치료에서 치료사님이 뭐라고 했지?"),
    ("bookclub", 60, ("month", 3), "3월 독서 모임 책이 뭐였지?"),
    ("bookclub", 80, ("last_month",), "지난달 독서 모임에서 무슨 책 토론했지?"),
    ("grocery", 84, ("days_ago", 1), "어제 마트에서 뭐 샀지?"),
    ("grocery", 60, ("last_week",), "지난주 마트에서 장 볼 때 무슨 일 있었지?"),
    ("soccer", 52, ("last_week",), "지난주 조기축구에서 무슨 일 있었지?"),
    ("grocery", 112, ("today",), "오늘 마트에서 뭐 샀지?"),
]
for s, now, expr, text in TEMPORAL_Q:
    q("T3", ["temporal"], text, ("temporal", s, expr), now=now, series=s, expr=list(expr))

UPDATE_Q = [
    ("wifi", 60, "회사 와이파이 비밀번호 뭐였지?"),
    ("wifi", 100, "회사 와이파이 비번 지금 뭐지?"),
    ("locker", 50, "헬스장 사물함 몇 번이지?"),
    ("locker", 119, "헬스장 사물함 번호 뭐였더라?"),
    ("doorlock", 70, "현관 도어락 비밀번호 뭐였지?"),
    ("doorlock", 110, "도어락 비밀번호 지금 뭐로 돼 있지?"),
    ("desk", 80, "우리 팀 자리 지금 몇 층이지?"),
    ("desk", 115, "우리 팀 자리 어디로 옮겼지?"),
    ("sibphone", 90, "동생 전화번호 뭐였지?"),
    ("scaling", 36, "치과 스케일링 예약 언제로 돼 있지?"),
    ("scaling", 42, "스케일링 예약 몇 시로 바꿨지?"),
    ("commute", 70, "출근할 때 몇 번 버스 타지?"),
    ("commute", 115, "요즘 출근 어떻게 하지?"),
    ("meal", 90, "회사 식대 지원 한 끼에 얼마지?"),
]
for g, now, text in UPDATE_Q:
    q("T3", ["update"], text, ("update", g), now=now, version_group=g)

for name, qent, brun, btext, bents, grun, gtext, gents, text in MULTIHOP:
    q("T3", ["multihop"], text, ("ep", "m_%s_gold" % name), bridge="m_%s_bridge" % name, query_entity=qent)

COMBINED_TP = [  # temporal + paraphrase
    ("mom", 100, ("last_month",), "지난달 어머니랑 전화했을 때 무슨 얘기 나눴더라?"),
    ("bookclub", 105, ("last_month",), "지난달 북클럽에서 다룬 소설 뭐였지?"),
    ("grocery", 29, ("days_ago", 2), "그저께 슈퍼에서 뭘 장바구니에 담았더라?"),
    ("english", 97, ("days_ago", 2), "이틀 전 어학원에서 뭘 연습했더라?"),
    ("soccer", 58, ("last_week",), "지난주 동호회 경기 나갔을 때 몸 상태 어땠지?"),
]
for s, now, expr, text in COMBINED_TP:
    q("T3", ["combined", "temporal", "paraphrase"], text, ("temporal", s, expr), now=now, series=s, expr=list(expr))

COMBINED_UP = [  # update + paraphrase
    ("wifi", 30, "사무실 무선 인터넷 암호가 뭐더라?"),
    ("doorlock", 40, "집 현관문 번호키 암호 뭐로 해 놨더라?"),
    ("sibphone", 100, "남동생 연락처가 어떻게 되더라?"),
    ("scaling", 30, "이 청소 진료 잡아 둔 날짜가 언제지?"),
    ("meal", 90, "점심값 회사에서 얼마 보조해 주지?"),
]
for g, now, text in COMBINED_UP:
    q("T3", ["combined", "update", "paraphrase"], text, ("update", g), now=now, version_group=g)

COMBINED_UT = [  # update + temporal: the version in effect during the named window
    ("wifi", 110, ("month", 5), "5월에 쓰던 회사 와이파이 비밀번호 뭐였지?"),
    ("desk", 90, ("month", 3), "3월에 우리 팀 자리 어디였지?"),
    ("commute", 100, ("month", 4), "4월에는 출근할 때 어떻게 다녔지?"),
    ("meal", 100, ("month", 4), "4월에 식대 지원 한 끼 얼마였지?"),
]
for g, now, expr, text in COMBINED_UT:
    q("T3", ["combined", "update", "temporal"], text, ("update_at", g, expr), now=now, version_group=g, expr=list(expr))

NO_ANSWER = [
    ("T1", None, "동생 생일 선물로 뭐 샀지?"),
    ("T1", None, "수영장 자유수영 몇 시에 끝나지?"),
    ("T1", None, "제주도 숙소 체크인 몇 시였지?"),
    ("T1", None, "노트북 배터리 교체 비용 얼마였지?"),
    ("T1", None, "회사 앞 쌀국수집 사장님 이름이 뭐였지?"),
    ("T1", None, "파상풍 주사 2차 접종 언제였지?"),
    ("T1", None, "자전거 앞바퀴 브레이크 수리 언제 했지?"),
    ("T1", None, "아이유 콘서트 티켓 예매 몇 시에 열렸지?"),
    ("T2", None, "마지막으로 세차한 게 언제였지?"),
    ("T2", None, "가장 최근에 수영 강습 받은 날 뭐 배웠지?"),
    ("T2", None, "카페에서 케이크 먹다가 쏟은 거 어디였지?"),
    ("T2", None, "택배 기사님한테 받은 쿠폰 어디 뒀지?"),
    ("T2", None, "회식 때 노래방에서 누가 1등 했지?"),
    ("T2", None, "피아노 학원 상담 받았을 때 뭐래?"),
    ("T2", None, "최근에 피부과 가서 받은 시술이 뭐였지?"),
    ("T2", None, "동생이 빌려 간 책 제목이 뭐였지?"),
    ("T3", 47, "어제 PT에서 뭐 했지?"),
    ("T3", 40, "지난주 엄마랑 통화했을 때 뭐라셨지?"),
    ("T3", 110, "3월 도수치료 때 치료사님이 뭐라고 했지?"),
    ("T3", None, "민수 형네 빵집 쉬는 날이 언제였지?"),
    ("T3", None, "회사 주차 등록 비용 지금 얼마지?"),
    ("T3", 60, "그저께 독서 모임에서 뭐 읽었지?"),
    ("T3", None, "준호 신혼여행 어디로 갔지?"),
    ("T3", 95, "지난달 조기축구 회비 얼마 냈지?"),
]
for tier, now, text in NO_ANSWER:
    q(tier, ["no_answer"], text, ("none",), now=now)

# ---------------------------------------------------------------- build


def run_date(run):
    return DAY1 + datetime.timedelta(days=run - 1)


def date_run(d):
    return (d - DAY1).days + 1


def window(expr, now):
    """Canonical [lo, hi] run window of a time expression at run `now`."""
    kind = expr[0]
    if kind == "today":
        return [now, now]
    if kind == "days_ago":
        return [now - expr[1], now - expr[1]]
    if kind == "last_week":
        monday = now - run_date(now).weekday()
        return [monday - 7, monday - 1]
    if kind in ("last_month", "month"):
        d = run_date(now)
        if kind == "last_month":
            y, m = (d.year, d.month - 1) if d.month > 1 else (d.year - 1, 12)
        else:
            y, m = d.year, expr[1]
        first = datetime.date(y, m, 1)
        nxt = datetime.date(y + (m == 12), m % 12 + 1, 1)
        return [date_run(first), date_run(nxt) - 1]
    raise ValueError(expr)


def build():
    rng = random.Random(SEED)
    by_key = {e["key"]: e for e in EPISODES}
    assert len(by_key) == len(EPISODES), "duplicate episode key"

    # runs for episodes whose day does not matter
    for e in EPISODES:
        if e["run"] is None and e["family"] in ("single", "cluster", "filler"):
            e["run"] = rng.randint(1, MAX_RUN)
    for g, *_ in DUPS:
        members = [e for e in EPISODES if e["dup_group"] == g]
        base = rng.randint(1, MAX_RUN - 2)
        for i, e in enumerate(members):
            e["run"] = base if i == 0 else base + rng.randint(0, 2)
    assert all(e["run"] is not None and 1 <= e["run"] <= MAX_RUN for e in EPISODES)

    # ids in run order
    order = sorted(EPISODES, key=lambda e: (e["run"], e["key"]))
    for i, e in enumerate(order, 1):
        e["id"] = "e%03d" % i
    kid = {e["key"]: e["id"] for e in EPISODES}

    def members(field, value):
        return [e for e in EPISODES if e[field] == value]

    out_q = []
    for qq in QUERIES:
        spec = qq["gold"]
        hidden = dict(qq["hidden"])
        now = qq["now"]
        if now is None:
            if spec[0] == "ep":
                lo = by_key[spec[1]]["run"]
                if "bridge" in hidden:
                    lo = max(lo, by_key[hidden["bridge"]]["run"])
            elif spec[0] == "dup":
                lo = max(e["run"] for e in members("dup_group", spec[1]))
            else:
                lo = 1
            now = rng.randint(lo, MAX_RUN)
        if spec[0] == "ep":
            gold = [spec[1]]
        elif spec[0] == "dup":
            gold = [e["key"] for e in members("dup_group", spec[1])]
        elif spec[0] == "recent":
            before = [e for e in members("series", spec[1]) if e["run"] < now]
            gold = [max(before, key=lambda e: e["run"])["key"]]
        elif spec[0] == "temporal":
            lo, hi = window(spec[2], now)
            hidden["window"] = [lo, hi]
            gold = [e["key"] for e in members("series", spec[1]) if lo <= e["run"] <= hi]
            assert len(gold) == 1, (qq["text"], gold)
        elif spec[0] == "update":
            valid = [e for e in members("version_group", spec[1]) if e["run"] <= now]
            gold = [max(valid, key=lambda e: e["run"])["key"]]
        elif spec[0] == "update_at":
            lo, hi = window(spec[2], now)
            hidden["window"] = [lo, hi]
            valid = [e for e in members("version_group", spec[1]) if e["run"] <= hi]
            gold = [max(valid, key=lambda e: e["run"])["key"]]
            # unambiguous: either no version changes inside the window, or the only change
            # inside it is the first version ever recorded
            inside = [e for e in members("version_group", spec[1]) if lo < e["run"] <= hi]
            assert not inside or (len(inside) == 1 and len(valid) == 1), ("ambiguous window", qq["text"])
        elif spec[0] == "none":
            gold = []
        else:
            raise ValueError(spec)
        if "bridge" in hidden:
            hidden["bridge"] = kid[hidden["bridge"]]
        out_q.append(dict(tier=qq["tier"], kinds=qq["kinds"], text=qq["text"], now=now,
                          gold=sorted(kid[k] for k in gold), hidden=hidden))

    # dev/test split: half of each (tier, kinds[0]) group, seeded
    groups = {}
    for x in out_q:
        groups.setdefault((x["tier"], x["kinds"][0]), []).append(x)
    for key in sorted(groups):
        items = groups[key]
        idx = list(range(len(items)))
        rng.shuffle(idx)
        ndev = (len(items) + 1) // 2
        for rank, i in enumerate(idx):
            items[i]["split"] = "dev" if rank < ndev else "test"
    # balance dev/test to 40/40 per tier by moving odd extras from dev to test
    for tier in ("T1", "T2", "T3"):
        tq = [x for x in out_q if x["tier"] == tier]
        ndev = sum(x["split"] == "dev" for x in tq)
        target = len(tq) // 2
        if ndev > target:
            odd = sorted({k for (t, k) in groups if t == tier and len(groups[(t, k)]) % 2 == 1})
            for k in odd[:ndev - target]:
                devs = [x for x in groups[(tier, k)] if x["split"] == "dev"]
                devs[-1]["split"] = "test"

    final_q = []
    for tier in ("T1", "T2", "T3"):
        for split in ("dev", "test"):
            part = [x for x in out_q if x["tier"] == tier and x["split"] == split]
            rng.shuffle(part)
            final_q.extend(part)
    for i, x in enumerate(final_q, 1):
        x["id"] = "q%03d" % i

    episodes = [dict(id=e["id"], run=e["run"], text=e["text"], important=e["important"],
                     hidden=dict(key=e["key"], family=e["family"], topic=e["topic"], entities=e["entities"],
                                 series=e["series"], version_group=e["version_group"], dup_group=e["dup_group"]))
                for e in order]
    queries = [dict(id=x["id"], tier=x["tier"], kinds=x["kinds"], split=x["split"], text=x["text"],
                    now=x["now"], gold=x["gold"], hidden=x["hidden"]) for x in final_q]
    meta = dict(
        seed=SEED,
        generator="bench/data/combo/make_combo.py",
        run_1_date=DAY1.isoformat(),
        calendar="one run per day; run 1 is Monday 2026-03-02; weeks Monday..Sunday; "
                 "March = runs 1..30, April 31..60, May 61..91, June 92..120",
        time_windows="오늘=[now]; 어제=[now-1]; 그저께/이틀 전=[now-2]; N일 전/닷새 전/일주일 전=[now-N]; "
                     "지난주=Mon..Sun week before the week of now; 지난달=calendar month before now's month; "
                     "N월=calendar month N",
        gold_rules=dict(
            exact="the one episode the query was written for",
            morph="the one episode the query was written for",
            distractor="the one episode the query was written for",
            duplicate="every member of the duplicate group",
            recent="the latest episode of the series with run < now",
            temporal="the series episode whose run lies in hidden.window",
            update="the latest version with run <= now",
            multihop="the one episode the query was written for; hidden.bridge links it to the query entity",
            paraphrase="the one episode the query was written for",
            combined="kinds[1:] name the two parts; update+temporal = latest version with run <= window end "
                     "(the version in effect during the window; no other version starts inside it)",
            no_answer="gold is empty: nothing in the store answers it",
        ),
        hidden_fields="episode.hidden and query.hidden are labels for scoring and audit only, never inputs",
        kinds_note="kinds[0] is the primary kind used for counting; combined queries list their two parts after it",
    )
    return dict(meta=meta, episodes=episodes, queries=queries)


def main():
    data = build()
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "combo.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("episodes", len(data["episodes"]), "queries", len(data["queries"]), "->", path)


if __name__ == "__main__":
    main()
