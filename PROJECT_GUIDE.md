# Re:trace -하얀 성의 가면극- 코드 가이드

> 이 문서는 저장소(`dimensional-shift-puzzle`)의 실제 코드 기준으로 작성되었습니다.
> 기준 해상도 1280×720, pygame 기반 2D 추리 어드벤처입니다.

## 목차

1. [프로젝트 개요](#1-프로젝트-개요)
2. [실행 흐름과 씬 전환](#2-실행-흐름과-씬-전환)
3. [폴더·파일 구조와 역할](#3-폴더파일-구조와-역할)
4. [핵심 시스템](#4-핵심-시스템)
   - 4.1 데이터 계층 (`castle_map_data.py`)
   - 4.2 화면 전환 · 페이드/암전
   - 4.3 대화·독백 시스템과 조작 키
   - 4.4 단서 수집 · 수사 수첩 · 퍼즐 연동 · 상태 관리
   - 4.5 사운드 (`bgm.py`)
   - 4.6 UI 오버레이 패치 (`ui_screens.apply_ui`)
5. [씬별 상세](#5-씬별-상세)
6. [코드 수정·추가 시 참고 포인트](#6-코드-수정추가-시-참고-포인트)
7. [단독 실행 가능한 파일](#7-단독-실행-가능한-파일)

---

## 1. 프로젝트 개요

| 항목 | 내용 |
|------|------|
| 게임 제목 | `Re:trace -하얀 성의 가면극-` (창 로드 시 `pygame.display.set_caption`에 표시) |
| 엔진 | Python + pygame (pygame-ce 2.5.8 환경에서 검증) |
| 기준 해상도 | 1280×720 (`WIDTH`, `HEIGHT`), 60 FPS |
| 진입점 | `MainStory_game.py` → 모듈 하단에서 `apply_ui(globals())` 실행 후 `main()` 호출 |
| 실행 방법 | 프로젝트 루트에서 `python MainStory_game.py` |
| 폰트 | `pygame.font.SysFont("malgungothic", ...)` (Windows 맑은고딕) |

진입 구조의 핵심은 **의존성 주입**입니다. `main(assembly_builder=assemble_game)`이
`GameAssembly(puzzle_scene, theme, sound)`를 조립해 씬들에 주입하며,
모듈 최하단의 `apply_ui(globals())`가 타이틀/설정/인벤토리/프롤로그 일시정지 UI를
`ui_screens.py` 구현으로 교체·패치합니다 (자세한 내용은 [4.6](#46-ui-오버레이-패치-ui_screensapply_ui) 참조).

```python
# MainStory_game.py 모듈 하단
from ui_screens import apply_ui
apply_ui(globals())

if __name__ == "__main__":
    main()
```

## 2. 실행 흐름과 씬 전환

게임 상태는 `MainStory_game.main()`의 지역 변수 `scene_mode` 하나로 관리됩니다.
매 프레임 이벤트를 처리하고, `scene_mode`별로 씬의 `handle_event / update / draw`를 호출합니다.

```
title ──시작──▶ henry_death ──▶ prologue ──▶ snow_prologue ──▶ escort(연회장 안내)
      ──▶ mercer_audience(영주 대면) ──페이드──▶ exploration(hall_x, 초기 단서 수사)
      ──▶ (암전 전환) midgame_transition(클라라 재판·계단 독백)
      ──페이드──▶ midgame_investigation(2차 자유 수사)
      
exploration ──PuzzleTrigger 발생──▶ puzzle(단서 연결 퍼즐) ──결과──▶ exploration 복귀
```

| `scene_mode` | 담당 클래스 | 진입 조건 | 종료/전환 조건 |
|---|---|---|---|
| `title` | `TitleMenuScene` (ui_screens판) | 초기값 | 시작 선택 → 프롤로그 체인 첫 씬 |
| `henry_death` | `HenryDeathScene` | 타이틀 시작 | `update(dt)`가 `True` (또는 이벤트) → 체인 다음 |
| `prologue` | `PrologueScene` | 체인 순서 | 완료 → 체인 다음 |
| `snow_prologue` | `SnowPrologueScene` | 체인 순서 | `finished` → escort 시작 |
| `escort` | `BanquetEscortScene` | 프롤로그 체인 종료 후 | `update(dt)` `True` → mercer 시작 |
| `mercer_audience` | `MercerAudienceScene` | escort 완료 | `update(dt)` `True` → 페이드 후 exploration(hall_x) |
| `exploration` | `CastleExplorationScene` + `EarlyClueFlowController` | mercer 종료 | 퍼즐 트리거 시 `puzzle`; 암전 흐름 완료 시 콜백으로 midgame 전환 |
| `puzzle` | `DeductionLinkPuzzleScene` | `PuzzleTrigger` 반환 | `PuzzleResult` → `exploration.apply_puzzle_result()` 후 복귀 |
| `midgame_transition` | `MidgameOfficeTransitionScene` | 초기 단서+암전 완료 콜백 | 마지막 독백 종료 → 페이드 후 midgame_investigation |
| `midgame_investigation` | `MidgameInvestigationController` | 페이드 중간 콜백 | 데모 완료 (`completed`) 시 완료 배너 표시 |

프롤로그 체인 정의:

```python
PROLOGUE_CHAIN: tuple[str, ...] = ("henry_death", "prologue", "snow_prologue")

def _next_prologue_scene(current: str) -> str:
    if current not in PROLOGUE_CHAIN:
        return "escort"
    idx = PROLOGUE_CHAIN.index(current)
    return PROLOGUE_CHAIN[idx + 1] if idx + 1 < len(PROLOGUE_CHAIN) else "escort"
```

## 3. 폴더·파일 구조와 역할

### 3.1 루트 파일

| 파일 | 핵심 클래스/함수 | 역할 |
|------|------------------|------|
| `MainStory_game.py` | `main()`, `CastleExplorationScene`, `SceneFadeTransition`, `GameSettings`, `assemble_game()` | 진입점. 전체 게임 루프, 타이틀, 탐색 씬(횡스크롤 이동·문·조사·대화·HUD), 설정 화면(원본), 페이드 전환 |
| `castle_map_data.py` | `create_castle_rooms()`, `CharacterAnimator`, `WindowSnow`, 각종 데이터클래스 | 맵 데이터(방 21개·문·조사 오브젝트·NPC), 캐릭터 애니메이터 로더, 배경/아이콘 이미지 로더, 눈 파티클, 단서 카탈로그 |
| `ui_screens.py` | `TitleMenuScene`, `SettingsScreen`, `ClueInventoryOverlay`, `apply_ui()` | 실제 타이틀/설정 화면 구현 + `MainStory_game`에 대한 패치 함수 |
| `snow_prologue.py` | `SnowPrologueScene`, `ParallaxLayer`, `SnowField`, `StageDef` | 설산→설원→성벽 도착 프롤로그 (패럴랙스 배경) |
| `early_clues_flow.py` | `EarlyClueFlowController`, `InvestigationNotebook`, `OfficePuzzleOverlay` | 1차 수사 흐름: 초기 단서 수집, 수사 수첩, 장부 퍼즐, 경비병/머서 이벤트, 암전 전환 |
| `midgame_investigation.py` | `MidgameInvestigationController`, `LetterboxRoomOverlay`, `LockedBagDeductionPuzzle` | 2차 자유 수사: 단서 스폿, 경비병 설득, 클라라 증언, 잠긴 가방 퍼즐, 완료 판정 |
| `bgm.py` | `MusicPlayer` | 배경음악 재생부 (곡별 페이드인, 방별 곡 매핑) |
| `clue_system.py` | `ClueItem`, `ClueManager`, `create_default_clues()` | 별도 단서 시스템. **메인 실행 흐름에서는 import되지 않음** (독립/레거시 모듈) |
| `puzzle_test_runner.py` | - | `super_intellect_puzzle` 단독 테스트 러너 |
| `puzzle_test.py` | 테스트 씬 | 퍼즐 단독 테스트 하니스 |

### 3.2 퍼즐 모듈

| 파일 | 핵심 클래스 | 역할 |
|------|------------|------|
| `deduction_link_puzzle.py` | `DeductionLinkPuzzleScene`, `SuperIntellectPuzzleLogic`, `PuzzleTestScene` | 메인 게임이 사용하는 단서 연결 퍼즐 씬 + 핵심 로직. `PuzzleSceneProtocol(start/handle_event/update/draw)` 구현 |
| `super_intellect_puzzle.py` | `SuperIntellectScene`, `SuperIntellectLogic` | 퍼즐의 단독 실행 원형. 메인 게임 경로에서는 미사용 |
| `guest_room_puzzle.py` | `GuestRoomPuzzleScene`, `GuestRoomScene(RoomScene)`, `Button` | 방 조사 퍼즐 씬. 중반부 잠긴 가방 오버레이 연동 + 단독 실행 모드 지원 (`standalone` 분기) |
| `yeongju_office.py` | `OfficeScene(RoomScene)`, `RoomScene`, `Button` | 영주 집무실 장부 퍼즐 장면. `early_clues_flow.OfficePuzzleOverlay`가 감싸서 사용 |

### 3.3 `scenes/` — 컷신 전용 씬들

| 파일 | 핵심 클래스 | 역할 |
|------|------------|------|
| `scenes/henry_death.py` | `HenryDeathScene`, `CharacterMotion` | 헨리 사망 연출 (대화→암전→페이드인) |
| `scenes/prologue_scene.py` | `PrologueScene`, `PrologueState`, `PrologueConfig`, `SpeechBubbleDialogueRenderer` | 집무실→성채 도착 프롤로그 (상태 머신 방식 대화 진행) |
| `scenes/banquet_escort.py` | `BanquetEscortScene`, `EscortLine`, `EscortStop` | 경비병 안내로 로비→연회장→계단→연단까지 이동하는 안내 씬 |
| `scenes/mercer_audience.py` | `MercerAudienceScene`, `AudienceLine` | 영주 대면: 대화→필립 퇴장→영주 독백 |
| `scenes/midgame_office_transition.py` | `MidgameOfficeTransitionScene`, `TransitionStep`, `TransitionLine` | 클라라 재판 이후 집무실→연단→계단 이동 컷신, 마지막 독백으로 2차 수사 진입 |
| `scenes/servant_gate_guide.py` | `ServantGuideScene`, `GuideArea` | 하인 안내 씬. **현재 `MainStory_game` 체인에 포함되지 않음** (미사용 독립 씬) |

> `scenes/` 폴더에는 `__init__.py`가 없습니다. Python namespace package로
> `from scenes.xxx import ...` 임포트가 동작합니다.

### 3.4 `ui/` — 공통 대화 UI

| 파일 | 핵심 클래스/함수 | 역할 |
|------|------------------|------|
| `ui/dialogue.py` | `UITheme`, `TypewriterState`, `wrap_text()`, `draw_speech_box()` | 말풍선 공통 렌더링. 타이핑 효과와 독백(흑백) 스타일 지원 |
| `ui/__init__.py` | - | 패키지 마커 (빈 파일) |

### 3.5 `assets/` — 리소스 폴더

| 폴더 | 내용 |
|------|------|
| `assets/bgm/` | 배경음악 파일 (`bgm.py`의 `BGM_DIR`) |
| `assets/characters/Detective_Custom`, `Gangsters_1`, `Guard` | 플레이어/NPC 스프라이트 시트 |
| `assets/map/rooms/` | 방 배경 그림 (`<room_id>.png`, office_a_open 등) |
| `assets/map/props/` | 조사 오브젝트 픽셀 아트 아이콘 |
| `assets/map/prologue/` | 프롤로그 배경 |
| `assets/ui/`, `assets/ui/clues/` | 양피지 UI 이미지, 단서 상세 그림 |
| `assets/Prologue/`, `assets/rooms/` | 구/보조 리소스 |

## 4. 핵심 시스템

### 4.1 데이터 계층 (`castle_map_data.py`)

모든 맵·캐릭터·단서 데이터는 이 모듈이 소유합니다.

**기본 상수**

```python
WIDTH, HEIGHT = 1280, 720
FPS = 60
DEFAULT_FLOOR_Y = 645
MOVE_SPEED, RUN_SPEED = 280.0, 420.0
FRAME_W, FRAME_H, SCALE = 128, 128, 2.0
CHARACTER_DIR = BASE_DIR / "assets" / "characters"
PROP_ASSET_DIR / CLUE_ASSET_DIR = .../map/props, .../ui/clues
```

> `BASE_DIR`는 `game-test` 폴더에서 실행될 때 상위 폴더를 가리키는 레거시 분기가 있습니다.

**데이터클래스**

| 클래스 | 주요 필드 | 용도 |
|--------|----------|------|
| `PuzzleTrigger` | `puzzle_id`, `required_clues`, `reward_clue_id`, `unlocks_door_id`, `title` | 퍼즐 진입 계약 |
| `PuzzleResult` | `puzzle_id`, `cleared`, `unlocked_clues`, `unlocked_doors` | 퍼즐 결과 계약 |
| `ClueData` | `clue_id`, `title`, `summary`, `found_at`, `image_file` | 단서 카탈로그 항목 |
| `DialogueLine` | `speaker`("prop"/"player"/"npc"), `text` | 조사 오브젝트 대사 |
| `PropData` | `rect`, `lines`, `clue_id`, `puzzle_trigger`, `icon`, `icon_outline`, `visible` | 조사 오브젝트 (`visible=False`면 배경 그림 위에 안내만 표시) |
| `DoorData` | `rect`, `target_room_id`, `spawn_x`, `locked`, `puzzle_trigger`, `visible` | 문 트리거 (기본 `visible=False`: 배경 그림의 문 위에 얹음) |
| `NpcData` | - | 방 배치 NPC |
| `RoomData` | `bg_image`, `floor_y`, `doors`, `props`, `npcs`, `windows`, `outdoor` | 방 기본 구조 |
| `CastleRoomData` | `exit_left/right`, `world_w`, `locked_exits` | 좌우 통로(횡스크롤) 확장 구조 |

**방 구성 (21개)**: `lobby_a/b/c`, `hall_w`, `hall_c`, `hall_x`, `hall_y`, `hall_e1`, `hall_e2`,
`guest_c1~c3`, `guest_room_blue/green/red`, `kitchen`, `servants`, `basement`, `office_a/b`, `garden_gate`

**로더/헬퍼**

| 함수 | 역할 |
|------|------|
| `create_castle_rooms(floor_y)` | 위 방들을 이미지 로딩과 함께 생성. 내부 헬퍼 `door_rect()`, `spawn_at()`, `windows_of()`, `icon()` 사용 |
| `DOOR_RECTS` + `door_rect(id)` | 배경 그림 속 실제 문 위치 표 (1280×720 기준) |
| `spawn_at(center_x)` | 문 중심 기준 캐릭터 시작 x |
| `load_room_background()` | 방 배경 로딩 (한 화면 방은 스케일, `allow_tile` 시 반복 타일링) |
| `load_prop_icon()` / `make_icon_outline()` | 오브젝트 아이콘 + 근접 시 테두리 |
| `apply_blizzard_look()` | 실외 방 배경에 폭설 흐림/안개 적용 |
| `load_clue_image()` | 단서함 상세 그림 |
| `load_character_animator(name, char_dir, scale)` | `<이름>_idle.png`, `<이름>_walk.png` 스트립 로더 |
| `load_gangsters_animator()` | `Detective_Custom` 우선, `Gangsters_1` 폴백 로더 |
| `load_maid_extra_frames()` / `load_male_servant_frames()` | NPC 추가 프레임 |
| `get_room_floor_y(room, player_x, sprite_w)` | 방 바닥 높이 (계단 구간 포함) |
| `CharacterAnimator` | 상태(`idle/walk/run/inspect/deduce/action/hurt`)별 좌/우 프레임 재생 |
| `WindowSnow` / `create_window_snow()` | 창문 영역 눈 파티클 (`WINDOW_SNOW` 좌표표, `OUTDOOR_SNOW_ROOMS={garden_gate}`) |
| `apply_office_a_opened(rooms)` | 비밀 서재 해금 시 집무실 배경을 `office_a_open.png`로 교체 |
| `CASTLE_CLUE_CATALOG` | `clue_test_01`(은잔), `clue_cyanide_ledger`(장부), `clue_broken_pendant`(펜던트), `clue_secret_room_key`, `clue_true_mastermind`(밀서) |

### 4.2 화면 전환 · 페이드/암전

**`SceneFadeTransition`** (`MainStory_game.py`) — 페이드 아웃 → 유지(콜백) → 페이드 인:

```python
class SceneFadeTransition:
    phase: "idle" | "fade_out" | "hold" | "fade_in"
    def start(on_midway): ...   # 타이머/alpha 리셋, 콜백 등록
    def update(dt): ...         # fade_out 완료 시점에 on_midway 1회 호출 → 완료 시 reset()
    def draw(screen):           # 검은 오버레이 alpha 렌더링
```

표준 사용 패턴 (mercer_audience / midgame_transition 브랜치):

```python
if fade_transition.active:
    fade_transition.update(dt)
    scene.draw(screen)
    fade_transition.draw(screen)
elif scene.update(dt):                      # 종료 신호
    fade_transition.start(enter_next_scene) # 정확히 1회만
    scene.draw(screen)
    fade_transition.draw(screen)
```

> **주의**: `start()`는 타이머를 0으로 리셋합니다. `update()` 반환값이 `True`인 동안
> 매 프레임 `start()`를 부르면 페이드가 영원히 끝나지 않고, 이벤트 루프 상단의
> `if fade_transition.active: continue` 가드가 **모든 입력을 차단**해 화면이 멈춘 것처럼 보입니다.
> 반드시 위 패턴으로 `active` 가드를 거쳐야 합니다.

**암전 전환**은 씬 내부에 구현됩니다:

- `EarlyClueFlowController`: `is_transitioning_to_black`, `draw_blackout_overlay()` —
  초기 수사 종료 후 검은 화면 + `on_next_scene` 콜백으로 `midgame_transition` 진입
- `MidgameInvestigationController`: `_fade_alpha` 기반 내부 페이드 (클라라 퇴장 시 방 전환)
- `ServantGuideScene`, `MidgameOfficeTransitionScene`: 씬 자체 `fade_alpha` 전환 구간

### 4.3 대화·독백 시스템과 조작 키

**공통 대화 UI** — `ui/dialogue.py`:

```python
@dataclass
class UITheme:
    prop_bubble_bg / prop_bubble_border      # 조사 대상 말풍선
    player_bubble_bg / player_bubble_border  # 필립 말풍선
    monologue_bubble_*                       # 독백 전용 (흑백 톤)
    name_color, hud_text_color ...

class TypewriterState:
    chars_per_sec, visible_text, is_done
    set_text(text, reveal_first_char=False) / finish_now() / update(dt) / reset()

def draw_speech_box(screen, font, message, anchor_rect, bg_color, border_color,
                    text_color=..., speaker="", max_width=520,
                    typewriter=None, monologue=False) -> None
```

대화 진행 규칙 (대부분 씬 공통): 타이핑 중 키 입력 → 즉시 전체 출력, 완료 후 입력 → 다음 줄.

**씬별 실제 조작 키** (표시 문구와 구현을 대조해 검증된 내용):

| 씬 | 이동 | 대화/조사 진행 | ESC | 기타 |
|----|------|---------------|-----|------|
| 타이틀 | ↑/↓ (W/S) | Enter/Space/클릭 | 종료 | F11 전체화면 |
| 프롤로그류 (henry/prologue/snow) | ←/→ (snow play 구간) | Space/Enter/E/클릭 | 일시정지 메뉴 | Tab 차단됨, Shift 달리기(snow) |
| escort | ←/→, Shift | E/Space/Enter | 무동작 | W/↑ 계단 진입 |
| mercer_audience | 없음 (자동 연출) | E/Space/Enter | 무동작 | - |
| midgame_transition | 없음 (자동 연출) | E/Space/Enter | 일시정지 메뉴 | 독백 구간은 화면 그레이스케일 |
| exploration | ←/→·A/D, Shift | E 조사, Space/Enter/E 대화 | 설정 메뉴 | W/↑ 문, I/Tab 단서창, F11 |
| midgame_investigation | A/D·←/→, Shift | E 조사/대화 | 메뉴 (수첩 열림 시 닫기) | W/↑ 문, I/Tab 단서창 |
| puzzle | 마우스 중심 | 선택/배치 | 닫기 (퍼즐별) | R 다시 하기 (방 조사 퍼즐) |

전역 키: `F11` 전체화면 토글은 `main()` 이벤트 루프에서 모든 씬보다 먼저 처리됩니다.

### 4.4 단서 수집 · 수사 수첩 · 퍼즐 연동 · 상태 관리

**상태 소유 구조가 씬마다 다릅니다.** 수정 시 이 구분이 중요합니다.

| 데이터 | 소유자 | 저장 위치 |
|--------|--------|----------|
| 초기 단서 수집 여부, 수사 수첩 항목 | `EarlyClueFlowController` (`clues: dict[str, ClueEntry]`, `InvestigationNotebook`) | `main()`이 생성해 모든 `CastleExplorationScene`에 공유 주입 |
| 탐색 단서 (`CASTLE_CLUE_CATALOG`) | `CastleExplorationScene.collected_clues` + `clue_order` | 탐색 씬 인스턴스 |
| 중반부 단서/스폿 진행 | `MidgameInvestigationController` (`found_clues`, `completed`, 경찰 설득 플래그 등) | `from_early_flow()`로 초기 단서 상태를 시드로 받음 |
| 퍼즐 스냅샷 전달 | `exploration.collected_clues` (set) | `puzzle_scene.start(trigger, owned_clues)`로 복사 전달 |

**흐름**:

1. `CastleExplorationScene.handle_event()`가 잠긴 문/조사 오브젝트에서 `PuzzleTrigger`를 반환
2. `main()`이 `puzzle_scene.start(trigger, exploration.collected_clues)` 호출 → `scene_mode = "puzzle"`
3. `DeductionLinkPuzzleScene`는 오버레이 모드(`overlay=True`)로 탐색 화면 위에 그려짐
4. 결과 `PuzzleResult` → `exploration.apply_puzzle_result(result)`:
   신규 단서 등록, `unlocked_doors` 해금, 비밀 서재 해금 시 `apply_office_a_opened()` 호출
5. `scene_mode = "exploration"` 복귀

**초기 단서 흐름 (`EarlyClueFlowController`)**:

- `CastleExplorationScene`은 매 입력/갱신마다 `early_flow`에 위임합니다
  (대화 중 `advance_dialogue()`, 퍼즐 열림 `handle_puzzle_event()`, 수첩 `I` 토글, E로 단서 수집 등)
- 단서 스폿은 `create_early_and_ledger_clues()`가 생성하고, 방에 `draw_clue_beacon()`으로 표시
- 장부 퍼즐은 `OfficePuzzleOverlay`가 `yeongju_office.OfficeScene`을 감싸 실행
- 경비병(`ensure_office_guard_npc`) 설득·퇴장, 머서(`ensure_mercer_npc`) 도착 이벤트가 상태 머신으로 진행
- 완료 시 `is_transitioning_to_black` 암전 → `on_next_scene` 콜백(`handle_after_mercer_blackout`) → `midgame_transition`

**2차 수사 흐름 (`MidgameInvestigationController`)**:

- `build_default_spots()`의 조사 스폿들을 탐색, 선행 단서(`MIDGAME_PREREQ_CLUE_IDS`) 누적 시 집무실 진입 가능
- 클라라 증언 스폿(`spot_clara_testimony`) → 퇴장 연출 시퀀스
- 집무실 잠긴 가방 → `LetterboxRoomOverlay` → `LockedBagDeductionPuzzle` 완료 시 `completed = True`
- `main()`은 `completed`가 되면 데모 완료 배너를 표시

### 4.5 사운드 (`bgm.py`)

```python
DEFAULT_VOLUME = 0.55
class MusicPlayer:
    def play(track_key, restart=False)   # 곡 교체 시 FADE_IN_MS=1200 페이드인
    def play_for_room(room_id)           # 방별 곡 매핑 (기본값 DEFAULT_ROOM_TRACK="castle")
    def set_volume(volume) / stop() / current_track
```

`main()`은 매 프레임 `music.set_volume(settings.music_volume)` 후,
탐색/중반 씬은 `play_for_room(current_room_id)`, 그 외 씬은 `play(scene_mode)`를 호출합니다.
같은 곡이면 내부에서 아무것도 하지 않으므로 매 프레임 호출해도 안전합니다.

효과음은 `SoundHooks`(`on_door_enter`, `on_interact_start`, `on_clue_acquired` 등 no-op 훅)로
대체 가능하게 설계되어 있습니다.

### 4.6 UI 오버레이 패치 (`ui_screens.apply_ui`)

`main()` 실행 전에 `apply_ui(globals())`가 한 번 실행되어 다음을 연결합니다:

1. **클래스 교체**: 전역의 `TitleMenuScene`, `SettingsScreen`, `TypewriterState`, `UITheme`,
   `DEFAULT_CHARS_PER_SEC`를 `ui_screens`/`ui.dialogue` 구현으로 교체
   → `MainStory_game.py`에 정의된 동명 클래스(`SettingsScreen`, `TitleMenuScene`)를 수정해도
   **실행 시에는 ui_screens판이 사용됩니다**
2. **탐색 씬 패치**: `CastleExplorationScene.handle_event`를 감싸
   설정 메뉴(ESC) + "단서창 열기(`open_clues`)" 액션, Tab/I 단서창 오버레이(`ClueInventoryOverlay`) 연결.
   `_draw_clue_inventory`도 오버레이 렌더링으로 교체
3. **프롤로그 일시정지 패치**: `HenryDeathScene`, `PrologueScene`, `SnowPrologueScene`의
   `handle_event/update/draw`를 감싸 Tab/ESC 스킵을 차단하고 ESC 시 일시정지 메뉴 표시.
   단독 테스트 시에도 패치가 적용되므로 씬 자체의 ESC 스킵 로직은 통합 게임에서 닿지 않습니다

## 5. 씬별 상세

### `CastleExplorationScene` (MainStory_game.py)
횡스크롤 탐색의 중심. `rooms`, `animator`, `early_flow`를 주입받아 동작.
대화(`dialogue_index`), 단서 인벤토리(`inventory_open`), 설정(`paused_settings_open`) 상태를 자체 보유.
`handle_event(event, on_toggle_fullscreen) -> PuzzleTrigger | None`가 계약입니다.
HUD에 방 이름·단서 진행·조작 힌트를 표시하며, `apply_puzzle_result()`로 퍼즐 결과를 적용합니다.

### `MidgameOfficeTransitionScene` (scenes/midgame_office_transition.py)
`TransitionStep` 목록(방·등장인물·대사) 기반 컷신. 각 스텝은 방 이동/카메라/인물 배치를 선언하고,
`_apply_step()`이 단계 진입 시 적용합니다. 독백 대사(`is_monologue=True`)가 있는 동안은
화면을 그레이스케일 버퍼에 렌더링합니다. 마지막 스텝 종료 시 `finished=True` →
메인이 페이드를 시작하고, 페이드 중간 콜백에서 위치(`hall_y`, x=545)를 그대로 넘겨 2차 수사를 엽니다.

### `MidgameInvestigationController` (midgame_investigation.py)
`from_early_flow()` 생성자가 초기 단서 상태를 승계합니다. 스폿 조사, 경비병 차단/설득 대사,
클라라 퇴장 연출(`_clara_exit_phase` 상태 머신), 수첩 모달, 배너(`set_banner`)를 자체 관리합니다.
`update(dt) -> bool`은 `completed`일 때 `True`를 반환합니다.

### `BanquetEscortScene` (scenes/banquet_escort.py)
`ESCORT_ROUTE`를 따라 경비병 NPC가 앞서고 필립이 뒤따릅니다. `EscortStop`(대사 지점)에서 대화가 열리고,
`hall_x` 계단 구간에서 W/↑로 `hall_y` 연단에 진입합니다. 전 구간 `WindowSnow` 오버레이 지원.

### `MercerAudienceScene` (scenes/mercer_audience.py)
대화 → 필립 퇴장(`philip_exit`) → 독백(`monologue`) 페이즈 머신. 완료 시 `finished=True` →
메인이 페이드 후 `hall_x` 탐색 씬으로 교체합니다.

### `SnowPrologueScene` (snow_prologue.py)
`intro → card → act1_card → play → fade_out` 페이즈. `play` 구간만 자유 이동(패럴랙스 `ParallaxLayer` +
눈 `SnowField`). 타이틀 카드 대사는 E/Space/Enter/클릭으로 넘깁니다.

### `PrologueScene` (scenes/prologue_scene.py)
`PrologueState` 열거형 상태 머신으로 단계가 전이되며, `PrologueConfig`에 화면 크기·바닥선·에셋 경로를 넘겨 생성.
대사 렌더러는 `SpeechBubbleDialogueRenderer`를 기본값으로 주입 가능합니다 (`DialogueRendererProtocol`).

### `HenryDeathScene` (scenes/henry_death.py)
`CharacterMotion` 기반 인물 모션과 대사 단계(`facing_dialogue`, `henry_lines`, `blackout_hold`, `fade_in`)로 진행.
조작 힌트 문구는 표시하지 않습니다.

## 6. 코드 수정·추가 시 참고 포인트

**씬 간 상태 전달**

- `early_flow`와 `animator`는 `main()`이 만든 **단일 인스턴스**를 모든 씬이 공유합니다.
  씬을 새로 만들어도(`create_castle_exploration` 재생성) 같은 객체를 넘기므로 진행 상태가 유지됩니다.
- 반면 `rooms`는 `create_castle_rooms()`로 **매번 새로 생성**됩니다. 따라서 방/문 해금 상태는
  탐색 씬 인스턴스에 귀속되며, 재생성 시 초기화됩니다 (현재 흐름에서는 의도된 시점에만 재생성됨).
- 중반부 진입 시 `midgame_transition_scene.current_room_id`와 `_actor_pos("philip")`를
  그대로 넘겨 위치를 잇습니다 (`enter_midgame_investigation` 참조).

**화면/UI 오버레이 구조**

- HUD는 각 씬이 직접 그립니다 (공통 HUD 클래스 없음). 조작 힌트 문구는 씬별 하드코딩이므로
  키를 바꾸면 각 씬의 힌트 문자열도 함께 고쳐야 합니다.
- 전역 일시정지 정책이 이원화되어 있습니다: 프롤로그류는 `main()`의 `prologue_paused` +
  `apply_ui` 패치가, 탐색은 `paused_settings_open` + 패치 래퍼가 담당합니다.
- `apply_ui`가 교체하는 클래스(`TitleMenuScene`, `SettingsScreen` 등)는
  `MainStory_game.py` 쪽 정의를 고쳐도 반영되지 않습니다. 수정은 `ui_screens.py`에서 하세요.

**주의할 의존성·특이사항**

1. `SceneFadeTransition.start()`를 프레임마다 반복 호출하면 페이드가 영원히 끝나지 않습니다 ([4.2](#42-화면-전환--페이드암전) 참조).
2. 프롤로그류 씬의 ESC/Tab 스킵은 메인 루프와 `apply_ui`가 가로채므로, 씬 자체 `handle_event`의
   ESC 처리는 단독 실행 전용입니다. 힌트 문구는 통합 게임 기준(ESC=일시정지)으로 적혀 있습니다.
3. `create_castle_rooms()`는 디스플레이 초기화 전에 호출되면 이미지 로딩을 건너뜁니다 (`has_display` 가드).
4. 콘솔의 `libpng warning: sBIT: bad length`는 무해한 이미지 경고입니다.
5. 퍼즐 씬 교체 지점은 `assemble_game()` 하나입니다. 테스트용 대체 씬을 끼울 때는
   `PuzzleSceneProtocol`(`start/handle_event/update/draw`)만 만족하면 됩니다.
6. `clue_system.py`, `super_intellect_puzzle.py`, `scenes/servant_gate_guide.py`는
   메인 실행 흐름에 연결되지 않은 독립 모듈입니다. 수정 시 혼동에 주의하세요.

## 7. 단독 실행 가능한 파일

대부분의 씬/퍼즐 파일은 `if __name__ == "__main__":` 블록을 갖추고 있어 파일 단위로 실행해
해당 씬만 테스트할 수 있습니다. 단독 모드에서는 ESC가 프로그램 종료로 동작하며,
일부 파일(`guest_room_puzzle.py`)은 `standalone` 분기로 문구까지 구분합니다.

| 파일 | 단독 실행 시 내용 |
|------|------------------|
| `scenes/henry_death.py`, `scenes/prologue_scene.py` 등 `scenes/*` | 해당 컷신 단독 재생 |
| `snow_prologue.py` | 설산 프롤로그 단독 재생 |
| `deduction_link_puzzle.py` | `PuzzleTestScene` 기반 퍼즐 테스트 |
| `guest_room_puzzle.py` | 게스트룸 조사 퍼즐 (`GuestRoomScene(standalone=True)`) |
| `yeongju_office.py` | 집무실 장부 퍼즐 단독 실행 |
| `early_clues_flow.py` | 초기 수사 흐름 단독 테스트 (ESC 종료) |
| `midgame_investigation.py` | 2차 수사 단독 테스트 |
| `puzzle_test_runner.py` | `super_intellect_puzzle` 테스트 러너 |
