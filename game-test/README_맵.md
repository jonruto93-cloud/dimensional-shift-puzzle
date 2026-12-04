# 새 성채 맵 (구성도 반영)

## 넣는 위치 (프로젝트 폴더에 덮어쓰기/추가)
- `castle_map_data.py`  → 새 맵 데이터 추가 (`create_castle_rooms()` 가 새 맵을 만듭니다. 기존 맵은 `create_legacy_castle_rooms()` 로 남겨 두었고, castle_map_data 단독 테스트 실행기는 기존 맵을 그대로 씁니다)
- `MainStory_game.py`   → 아래 "엔진에서 바뀐 곳 3가지"가 들어간 버전 (프롤로그 연결도 포함)
- `prologue_scene.py`   → 지난번과 동일 (프롤로그 → 이 맵의 정원 & 정문에서 시작)
- `assets/Map_Rooms/`   → 방 배경 20장(1280x720) 폴더째 `assets` 안에 복사

## 맵 구성 (화면 한 장 = 방 하나, 문 = W/↑, 화면 끝 ◀ ▶ = 옆 화면으로 이어짐)
```
[눈 덮인 성 정원 & 정문] ← 시작 (프롤로그 끝 지점)
   ↑ 정문
[성 입구 복도(로비)]  ① 정문 안쪽 ▶ ② 창가 ▶ ③ 대연회장 앞 ▶
   ▼
[대연회장]  서쪽(주방 문) ▶ 중앙 홀 ▶ 동쪽(집무실 문) ▶ 동쪽 끝(귀빈실 통로)
   ├ 서쪽 문 ↑ [주방] ↓(계단) [하인 숙소]
   ├ 동쪽 끝 아치 ↑ [귀빈실 복도 ① ▶ ② ▶ ③]  문1 → 귀빈실 1호(사건 현장)
   │                                           문2 → 귀빈실 2호(페이크 용의자)
   │                                           문3 → 귀빈실 3호(흑막 귀족)
   └ 동쪽 금장 이중문 ↑ [영주의 집무실 ① 입구 ▶ ② 책상]
          └ (후반부 해금) ↓ [집무실 비밀 지하실]
```
지도 그림: `map_overview.png` (빨간 상자 = 문 상호작용 영역, 노란 삼각형 = 화면 끝 통로)

## 방 id 와 배경 파일
| 방 id | 배경 파일 | 비고 |
|---|---|---|
| lobby_a / b / c | lobby_a/b/c.png | 정문 안쪽 / 창가 / 대연회장 앞 |
| hall_w / c / e1 / e2 | hall_w/c/e1/e2.png | 대연회장 4화면 |
| kitchen / servants | kitchen.png / servants.png | 주방 / 하인 숙소 |
| guest_c1 / c2 / c3 | guest_c1/c2/c3.png | 귀빈실 복도 (문 1·2·3) |
| guest_room_1 / 2 / 3 | guest_room_red / green / blue.png | **1호=붉은 방, 2호=초록 방, 3호=푸른 방** (바꾸려면 `GUEST_ROOM_BG` 수정) |
| lord_office_a / b | office_a.png(+office_a_open.png) / office_b.png | a 는 해금 전/후 배경이 다름 |
| basement | basement.png | 해금 전에는 도달 불가 |

## 후반부 해금 (비밀 지하실)
퍼즐/열쇠를 풀었을 때 한 줄만 호출하세요: `unlock_secret_basement(rooms)`
→ 집무실 책장이 밀려 비밀 계단이 드러나고, 지하실로 가는 문이 생깁니다. (`assembly.rooms` 를 넘기면 됩니다)

## 엔진(MainStory_game.py)에서 바뀐 곳 3가지
1. `_try_screen_exit()` 추가 — 화면 끝으로 걸어가면 `left_exit` / `right_exit` 방으로 이동
2. 문 그리기 — `DoorData.visible=False` 이면 흰 상자를 덮지 않고, 가까이 가면 얇은 노란 테두리만
3. 바닥 디버그 선 — 배경 그림이 있으면 그리지 않음

## NPC / 물건 넣을 때
각 방의 `props` 는 비어 있습니다. `create_castle_rooms()` 가 돌려준 방의 `props` 에 PropData 를 추가하면 됩니다.
바닥 높이(`floor_y`)는 방마다 `_castle_map_specs()` 에 있습니다 (복도·방 655, 주방·정원 665, 지하실 645).

## 변경 (2차)
- 캐릭터 크기: 투명 여백을 잘라낸 뒤 기존의 2배로 확대 (3배에서 1.5배 축소, `castle_map_data.py`의 `PLAYER_SIZE_MULT`, 최대 높이 `PLAYER_MAX_H`)
- 잠긴 문: 로비② 창가(왼쪽 문), 로비③ 대연회장 앞 문 — W/↑ 누르면 "문이 잠겨 있다." 표시. 문 데이터에 `locked=True`, `locked_msg="..."`
- 그림 속 문에 뜨던 노란 테두리 제거

## 변경 (3차)
- 정원&정문 맵 삭제: 프롤로그 직후 바로 성 입구 복도①(lobby_a)에서 시작
- 로비① 왼쪽 정문은 작동하지 않음(문 데이터 없음)
- 본편 캐릭터는 프롤로그 크기의 1.3배 (`MainStory_game.py`의 `EXPLORE_SIZE_RATIO`)
- 잠긴 문 메시지는 프롤로그처럼 주인공(필립) 머리 위 양피지 말풍선으로 표시

## 변경 (4차)
- 1.3배가 적용 안 되던 원인 수정: 캐릭터 최대 높이 상한(PLAYER_MAX_H 600)에 걸려 프롤로그/본편 크기가 거의 같아졌음 → 상한 700으로 상향

## 변경 (5차)
- 크기 기준 정정: 프롤로그 = 패치 전 원래 크기(×1.0), 본편 = 원래 크기의 ×1.3 (`PROLOGUE_SIZE_MULT`, `EXPLORE_SIZE_MULT`)
