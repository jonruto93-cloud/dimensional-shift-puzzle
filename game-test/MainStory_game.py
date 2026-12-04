from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Protocol
import pygame
from castle_map_data import (
    CASTLE_CLUE_CATALOG,
    ScrollUIAssets,
    create_castle_rooms,
    load_gangsters_animator,
    load_scroll_ui_assets,
    run_map_test,
)
from prologue_scene import PrologueScene


# ==============================================================================
# [공통 설정 영역] - 기준 해상도(1280x720) 및 전체화면/물리/애니메이션 상수
# ==============================================================================
WIDTH, HEIGHT = 1280, 720
FPS = 60
START_FULLSCREEN = False
DEFAULT_FLOOR_Y = int(HEIGHT * 0.72)  # 518px
MOVE_SPEED = 260.0
RUN_SPEED = 420.0
PROLOGUE_SIZE_MULT = 1.0   # 프롤로그/타이틀 캐릭터 크기 (패치 전 원래 크기 = 1.0)
EXPLORE_SIZE_MULT = 1.3    # 프롤로그가 끝난 뒤 본편 캐릭터 크기 (패치 전 원래 크기 기준 1.3배)
PLAY_PROLOGUE = True   # True: 게임 시작 후 프롤로그(설산→설원→성벽) 재생 / False: 바로 본편 시작

FRAME_W = 128
FRAME_H = 128
SCALE = 2.0

BASE_DIR = Path(__file__).resolve().parent
ASSET_DIR = BASE_DIR / "assets" / "Gangsters_1"


@dataclass
class GameSettings:
    fullscreen: bool = START_FULLSCREEN


def apply_display_mode(fullscreen: bool) -> pygame.Surface:
    if fullscreen:
        return pygame.display.set_mode((WIDTH, HEIGHT), pygame.FULLSCREEN)
    return pygame.display.set_mode((WIDTH, HEIGHT))


# ==============================================================================
# [퍼즐 모듈 인터페이스 계약]
# ==============================================================================
@dataclass
class PuzzleTrigger:
    puzzle_id: str
    required_clues: list[str] = field(default_factory=list)
    reward_clue_id: str | None = None


@dataclass
class PuzzleResult:
    puzzle_id: str
    cleared: bool
    unlocked_clues: list[str] = field(default_factory=list)
    note: str = ""


@dataclass
class ClueData:
    clue_id: str
    title: str
    summary: str
    found_at: str = ""


class PuzzleTriggerLike(Protocol):
    @property
    def puzzle_id(self) -> str: ...

    @property
    def required_clues(self) -> Sequence[str]: ...

    @property
    def reward_clue_id(self) -> str | None: ...


class DialogueLineLike(Protocol):
    @property
    def speaker(self) -> str: ...

    @property
    def text(self) -> str: ...


class PropLike(Protocol):
    @property
    def prop_id(self) -> str: ...

    @property
    def rect(self) -> pygame.Rect: ...

    @property
    def lines(self) -> Sequence[DialogueLineLike]: ...

    @property
    def prompt(self) -> str: ...

    @property
    def clue_id(self) -> str | None: ...

    @property
    def puzzle_trigger(self) -> PuzzleTriggerLike | None: ...

    @property
    def label(self) -> str: ...

    @property
    def color(self) -> tuple[int, int, int]: ...

    @property
    def scroll_style(self) -> str | None: ...

    @property
    def interact_anim(self) -> str: ...


class DoorLike(Protocol):
    @property
    def door_id(self) -> str: ...

    @property
    def rect(self) -> pygame.Rect: ...

    @property
    def target_room_id(self) -> str: ...

    @property
    def spawn_x(self) -> float: ...

    @property
    def label(self) -> str: ...


class RoomLike(Protocol):
    @property
    def room_id(self) -> str: ...

    @property
    def name(self) -> str: ...

    @property
    def bg_color(self) -> tuple[int, int, int]: ...

    @property
    def floor_y(self) -> int: ...

    @property
    def doors(self) -> Sequence[DoorLike]: ...

    @property
    def props(self) -> Sequence[PropLike]: ...

    @property
    def bg_image(self) -> pygame.Surface | None: ...


class AnimatorLike(Protocol):
    def set_state(self, new_state: str, new_facing: str | None = None) -> None: ...
    def update(self, dt: float) -> None: ...
    def get_current_frame(self) -> pygame.Surface: ...


DEFAULT_CLUE_CATALOG: dict[str, ClueData] = {
    "clue_test_01": ClueData(
        clue_id="clue_test_01",
        title="파란 방의 수상한 흔적",
        summary="방 2의 초록 오브젝트에서 확인한 초기 조사 단서.",
        found_at="방 2 (파란 방)",
    ),
}


class PuzzleSceneProtocol(Protocol):
    def start(self, trigger: PuzzleTriggerLike, owned_clues: set[str]) -> None: ...
    def handle_event(self, event: pygame.event.Event) -> PuzzleResult | None: ...
    def update(self, dt: float) -> None: ...
    def draw(self, screen: pygame.Surface) -> None: ...


class DummyPuzzleScene:
    def __init__(self, font: pygame.font.Font):
        self.font = font
        self.active_trigger: PuzzleTriggerLike | None = None
        self.owned_clues: set[str] = set()

    def start(self, trigger: PuzzleTriggerLike, owned_clues: set[str]) -> None:
        self.active_trigger = trigger
        self.owned_clues = set(owned_clues)

    def handle_event(self, event: pygame.event.Event) -> PuzzleResult | None:
        if self.active_trigger is None:
            return None

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                reward = [self.active_trigger.reward_clue_id] if self.active_trigger.reward_clue_id else []
                result = PuzzleResult(
                    puzzle_id=self.active_trigger.puzzle_id,
                    cleared=True,
                    unlocked_clues=reward,
                    note="임시 퍼즐 클리어 처리됨",
                )
                self.active_trigger = None
                return result
            if event.key == pygame.K_ESCAPE:
                result = PuzzleResult(
                    puzzle_id=self.active_trigger.puzzle_id,
                    cleared=False,
                    unlocked_clues=[],
                    note="플레이어가 퍼즐을 취소함",
                )
                self.active_trigger = None
                return result
        return None

    def update(self, dt: float) -> None:
        pass

    def draw(self, screen: pygame.Surface) -> None:
        screen.fill((36, 24, 48))
        title = self.font.render("[임시 퍼즐 모듈 연결 테스트 화면]", True, (255, 225, 130))
        pid = self.active_trigger.puzzle_id if self.active_trigger else "NONE"
        reward = self.active_trigger.reward_clue_id if self.active_trigger else "NONE"
        info1 = self.font.render(f"진입한 퍼즐 ID: {pid} | 완료 시 해금 단서: {reward}", True, (235, 235, 245))
        info2 = self.font.render("퍼즐 완료 시뮬레이션: [Enter / Space] | 중단 후 복귀: [ESC] | 화면 전환: [F11]", True, (180, 235, 195))

        screen.blit(title, (40, 60))
        screen.blit(info1, (40, 110))
        screen.blit(info2, (40, 150))


# ==============================================================================
# [맵/데이터 영역]
# ==============================================================================
@dataclass
class DialogueLine:
    speaker: str
    text: str


@dataclass
class PropData:
    prop_id: str
    rect: pygame.Rect
    lines: list[DialogueLine] = field(default_factory=list)
    prompt: str = "조사하기 [E]"
    clue_id: str | None = None
    puzzle_trigger: PuzzleTrigger | None = None
    label: str = ""
    color: tuple[int, int, int] = (55, 205, 115)
    scroll_style: str | None = None
    interact_anim: str = "inspect"


@dataclass
class DoorData:
    door_id: str
    rect: pygame.Rect
    target_room_id: str
    spawn_x: float
    label: str = "이동 [W / ↑]"


@dataclass
class RoomData:
    room_id: str
    name: str
    bg_color: tuple[int, int, int]
    floor_y: int = DEFAULT_FLOOR_Y
    doors: list[DoorData] = field(default_factory=list)
    props: list[PropData] = field(default_factory=list)
    bg_image: pygame.Surface | None = None


def create_test_rooms() -> dict[str, RoomData]:
    door_w, door_h = 72, 124
    door_y = DEFAULT_FLOOR_Y - door_h

    prop_w, prop_h = 44, 44
    blue_room_clue_prop = PropData(
        prop_id="prop_blue_01",
        rect=pygame.Rect(620, DEFAULT_FLOOR_Y - prop_h, prop_w, prop_h),
        lines=[
            DialogueLine(speaker="prop", text="상호작용 테스트"),
            DialogueLine(speaker="player", text="이건... 중요한 단서가 될 수 있겠군."),
        ],
        prompt="상호작용 [E]",
        clue_id="clue_test_01",
    )

    return {
        "room_1": RoomData(
            room_id="room_1",
            name="방 1 (어두운 방)",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            doors=[
                DoorData(
                    door_id="door_r1_to_r2",
                    rect=pygame.Rect(980, door_y, door_w, door_h),
                    target_room_id="room_2",
                    spawn_x=200.0,
                    label="파란 방으로 이동 [W / ↑]",
                )
            ],
            props=[],
        ),
        "room_2": RoomData(
            room_id="room_2",
            name="방 2 (파란 방)",
            bg_color=(24, 58, 118),
            floor_y=DEFAULT_FLOOR_Y,
            doors=[
                DoorData(
                    door_id="door_r2_to_r1",
                    rect=pygame.Rect(200, door_y, door_w, door_h),
                    target_room_id="room_1",
                    spawn_x=980.0,
                    label="이전 방으로 이동 [W / ↑]",
                )
            ],
            props=[blue_room_clue_prop],
        ),
    }


# ==============================================================================
# [애니메이션 영역]
# ==============================================================================
def slice_strip(sheet: pygame.Surface, frame_w: int, frame_h: int, scale: float = 1.0) -> list[pygame.Surface]:
    sheet_w, sheet_h = sheet.get_size()
    cols = max(1, sheet_w // frame_w)
    frames: list[pygame.Surface] = []

    for i in range(cols):
        rect = pygame.Rect(i * frame_w, 0, frame_w, min(frame_h, sheet_h))
        frame = sheet.subsurface(rect).copy()
        if scale != 1.0:
            new_size = (int(frame_w * scale), int(frame_h * scale))
            frame = pygame.transform.scale(frame, new_size)
        frames.append(frame)

    return frames


def build_flipped_frames(frames: list[pygame.Surface]) -> list[pygame.Surface]:
    return [pygame.transform.flip(frame, True, False) for frame in frames]


class CharacterAnimator:
    def __init__(self, idle_right: list[pygame.Surface], walk_right: list[pygame.Surface]):
        self.animations = {
            "idle": {
                "right": idle_right,
                "left": build_flipped_frames(idle_right),
                "frame_duration": 0.14,
            },
            "walk": {
                "right": walk_right,
                "left": build_flipped_frames(walk_right),
                "frame_duration": 0.08,
            },
        }
        self.state = "idle"
        self.facing = "right"
        self.frame_index = 0
        self.elapsed = 0.0

    def set_state(self, new_state: str, new_facing: str | None = None) -> None:
        if new_facing and new_facing != self.facing:
            self.facing = new_facing

        if new_state != self.state:
            self.state = new_state
            self.frame_index = 0
            self.elapsed = 0.0

    def update(self, dt: float) -> None:
        anim = self.animations[self.state]
        frames = anim["right"] if self.facing == "right" else anim["left"]
        if len(frames) <= 1:
            self.frame_index = 0
            return

        self.elapsed += dt
        duration = anim["frame_duration"]
        while self.elapsed >= duration:
            self.elapsed -= duration
            self.frame_index = (self.frame_index + 1) % len(frames)

    def get_current_frame(self) -> pygame.Surface:
        frames = self.animations[self.state]["right" if self.facing == "right" else "left"]
        return frames[self.frame_index % len(frames)]


# ==============================================================================
# [UI 및 사운드 영역]
# ==============================================================================
@dataclass
class UITheme:
    prop_bubble_bg: tuple[int, int, int] = (20, 22, 28)
    prop_bubble_border: tuple[int, int, int] = (220, 230, 245)
    player_bubble_bg: tuple[int, int, int] = (28, 24, 38)
    player_bubble_border: tuple[int, int, int] = (255, 220, 120)
    text_color: tuple[int, int, int] = (245, 245, 250)
    hud_text_color: tuple[int, int, int] = (235, 240, 250)


class SoundHooks:
    def on_door_enter(self) -> None:
        pass

    def on_interact_start(self) -> None:
        pass

    def on_dialogue_next(self) -> None:
        pass

    def on_clue_acquired(self, clue_id: str) -> None:
        pass

    def on_puzzle_enter(self, puzzle_id: str) -> None:
        pass


def draw_speech_box(
    screen: pygame.Surface,
    font: pygame.font.Font,
    message: str,
    anchor_rect: pygame.Rect,
    bg_color: tuple[int, int, int],
    border_color: tuple[int, int, int],
    text_color: tuple[int, int, int] = (245, 245, 250),
    background: pygame.Surface | None = None,
) -> None:
    pad_x, pad_y = 18, 12
    text_surf = font.render(message, True, text_color)
    box_w = text_surf.get_width() + pad_x * 2
    box_h = text_surf.get_height() + pad_y * 2

    box_x = anchor_rect.centerx - box_w // 2
    box_x = max(16, min(WIDTH - box_w - 16, box_x))
    box_y = anchor_rect.top - box_h - 18

    box_rect = pygame.Rect(box_x, box_y, box_w, box_h)

    tail_tip = (anchor_rect.centerx, anchor_rect.top - 6)
    tail_left = (anchor_rect.centerx - 8, box_rect.bottom - 1)
    tail_right = (anchor_rect.centerx + 8, box_rect.bottom - 1)
    pygame.draw.polygon(screen, bg_color, [tail_left, tail_right, tail_tip])
    pygame.draw.polygon(screen, border_color, [tail_left, tail_right, tail_tip], 2)

    if background is not None:
        screen.blit(pygame.transform.smoothscale(background, box_rect.size), box_rect)
    else:
        pygame.draw.rect(screen, bg_color, box_rect)
        pygame.draw.rect(screen, border_color, box_rect, 2)

    screen.blit(text_surf, (box_x + pad_x, box_y + pad_y))


def get_character_head_anchor(player_rect: pygame.Rect, sprite: pygame.Surface) -> pygame.Rect:
    bbox = sprite.get_bounding_rect()
    if bbox.width > 0 and bbox.height > 0:
        return pygame.Rect(player_rect.x + bbox.x, player_rect.y + bbox.y, bbox.width, bbox.height)
    return player_rect


# ==============================================================================
# [설정 화면] - 전체화면 / 창화면 전환 전용
# ==============================================================================
class SettingsScreen:
    def __init__(self, font: pygame.font.Font, title_font: pygame.font.Font, settings: GameSettings):
        self.font = font
        self.title_font = title_font
        self.settings = settings
        self.selected_idx: int = 0
        self.option_rects: list[pygame.Rect] = []

    def handle_event(self, event: pygame.event.Event, on_toggle_fullscreen: Callable[[], None]) -> str | None:
        """'resume' 반환 시 설정 화면 닫기"""
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return "resume"
            if event.key in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s):
                self.selected_idx = (self.selected_idx + 1) % 2
            elif event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
                if self.selected_idx == 0:
                    on_toggle_fullscreen()
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.selected_idx == 0:
                    on_toggle_fullscreen()
                else:
                    return "resume"

        elif event.type == pygame.MOUSEMOTION:
            for idx, rect in enumerate(self.option_rects):
                if rect.collidepoint(event.pos):
                    self.selected_idx = idx

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for idx, rect in enumerate(self.option_rects):
                if rect.collidepoint(event.pos):
                    self.selected_idx = idx
                    if idx == 0:
                        on_toggle_fullscreen()
                    else:
                        return "resume"

        return None

    def draw(self, screen: pygame.Surface) -> None:
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((8, 10, 16, 195))
        screen.blit(dim, (0, 0))

        panel = pygame.Rect(340, 195, WIDTH - 680, HEIGHT - 390)
        pygame.draw.rect(screen, (24, 28, 40), panel)
        pygame.draw.rect(screen, (225, 200, 130), panel, 2)

        heading = self.title_font.render("일시정지 · 설정", True, (255, 228, 140))
        screen.blit(heading, (panel.centerx - heading.get_width() // 2, panel.y + 26))

        mode_label = "전체화면" if self.settings.fullscreen else "창화면 (1280x720)"
        rows = [
            ("화면 모드", mode_label),
            ("계속하기", "게임 재개"),
        ]

        self.option_rects = []
        for idx, (left_txt, right_txt) in enumerate(rows):
            row = pygame.Rect(panel.x + 48, panel.y + 108 + idx * 72, panel.width - 96, 52)
            self.option_rects.append(row)
            is_sel = idx == self.selected_idx

            pygame.draw.rect(screen, (48, 60, 92) if is_sel else (32, 37, 52), row)
            pygame.draw.rect(screen, (255, 225, 135) if is_sel else (85, 95, 120), row, 2 if is_sel else 1)

            l_surf = self.font.render(left_txt, True, (255, 246, 215) if is_sel else (225, 230, 240))
            r_surf = self.font.render(right_txt, True, (185, 238, 205) if is_sel else (190, 200, 220))
            screen.blit(l_surf, (row.x + 20, row.centery - l_surf.get_height() // 2))
            screen.blit(r_surf, (row.right - r_surf.get_width() - 20, row.centery - r_surf.get_height() // 2))

        guide = self.font.render("Enter / 클릭: 화면 전환 · 재개  |  ESC: 게임 재개", True, (170, 180, 205))
        screen.blit(guide, (panel.centerx - guide.get_width() // 2, panel.bottom - 34))


# ==============================================================================
# [게임 시작 타이틀 화면] - 게임 시작, 게임 종료만 구성
# ==============================================================================
class TitleMenuScene:
    def __init__(self, font: pygame.font.Font, title_font: pygame.font.Font, animator: AnimatorLike):
        self.font = font
        self.title_font = title_font
        self.animator = animator

        self.items = [
            ("start", "게임 시작"),
            ("quit", "게임 종료"),
        ]
        self.selected_idx: int = 0
        self.button_rects: list[pygame.Rect] = []

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """반환값: 'start' | 'quit' | None"""
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s):
                self.selected_idx = (self.selected_idx + 1) % len(self.items)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                return self.items[self.selected_idx][0]
            elif event.key == pygame.K_ESCAPE:
                return "quit"

        elif event.type == pygame.MOUSEMOTION:
            for idx, rect in enumerate(self.button_rects):
                if rect.collidepoint(event.pos):
                    self.selected_idx = idx

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for idx, rect in enumerate(self.button_rects):
                if rect.collidepoint(event.pos):
                    self.selected_idx = idx
                    return self.items[idx][0]

        return None

    def update(self, dt: float) -> None:
        self.animator.set_state("idle", "right")
        self.animator.update(dt)

    def draw(self, screen: pygame.Surface) -> None:
        screen.fill((18, 17, 24))

        pygame.draw.line(screen, (110, 95, 62), (240, 215), (WIDTH - 240, 215), 2)
        sub_surf = self.font.render("PYGAME 2D 추리 어드벤처", True, (185, 175, 150))
        title_surf = self.title_font.render("폭설로 고립된 성채의 진실", True, (245, 235, 205))
        screen.blit(sub_surf, (WIDTH // 2 - sub_surf.get_width() // 2, 110))
        screen.blit(title_surf, (WIDTH // 2 - title_surf.get_width() // 2, 150))

        sprite = self.animator.get_current_frame()
        char_x = 270
        char_y = 460 - sprite.get_height()
        pygame.draw.line(screen, (95, 92, 110), (190, 460), (430, 460), 2)
        screen.blit(sprite, (char_x, char_y))

        self.button_rects = []
        btn_w, btn_h = 340, 60
        btn_x = 640
        start_y = 300

        for idx, (_, label) in enumerate(self.items):
            rect = pygame.Rect(btn_x, start_y + idx * 82, btn_w, btn_h)
            self.button_rects.append(rect)
            is_sel = idx == self.selected_idx

            bg = (58, 50, 34) if is_sel else (30, 32, 44)
            border = (245, 210, 115) if is_sel else (115, 120, 145)
            fg = (255, 248, 220) if is_sel else (225, 228, 238)

            pygame.draw.rect(screen, bg, rect)
            pygame.draw.rect(screen, border, rect, 2)

            txt = self.font.render(label, True, fg)
            screen.blit(txt, (rect.centerx - txt.get_width() // 2, rect.centery - txt.get_height() // 2))

        footer = self.font.render("↑/↓ 선택  |  Enter / 클릭 실행  |  F11 전체화면", True, (150, 155, 175))
        screen.blit(footer, (WIDTH // 2 - footer.get_width() // 2, HEIGHT - 48))


# ==============================================================================
# [추리 본편 탐색 씬]
# ==============================================================================
class ExplorationScene:
    def __init__(
        self,
        rooms: Mapping[str, RoomLike],
        animator: AnimatorLike,
        font: pygame.font.Font,
        title_font: pygame.font.Font,
        theme: UITheme,
        sound: SoundHooks,
        settings: GameSettings,
        scroll_ui: ScrollUIAssets | None = None,
        start_room_id: str = "lobby_a",
        start_x: float = 180.0,
    ):
        self.rooms = rooms
        self.animator = animator
        self.font = font
        self.title_font = title_font
        self.theme = theme
        self.sound = sound
        self.settings = settings
        self.scroll_ui = scroll_ui if scroll_ui is not None else ScrollUIAssets()

        self.current_room_id = start_room_id if start_room_id in rooms else next(iter(rooms))
        self.draw_w, self.draw_h = self.animator.get_current_frame().get_size()
        self.x = start_x
        self.y = float(self.current_room.floor_y - self.draw_h)

        self.active_prop: PropLike | None = None
        self.dialogue_index: int | None = None
        self.collected_clues: set[str] = set()
        self.status_banner: str = ""
        self.toast_text: str = ""          # 잠긴 문 등 짧게 뜨는 안내 문구
        self.toast_time: float = 0.0

        self.clue_catalog: dict[str, ClueData] = dict(DEFAULT_CLUE_CATALOG)
        self.clue_catalog.update({
            clue_id: ClueData(
                clue_id=clue.clue_id,
                title=clue.title,
                summary=clue.summary,
                found_at=clue.found_at,
            )
            for clue_id, clue in CASTLE_CLUE_CATALOG.items()
        })
        self.clue_order: list[str] = []       # 획득 순서 유지용
        self.inventory_open: bool = False
        self.selected_clue_idx: int = 0

        self.paused_settings_open: bool = False
        self.settings_screen = SettingsScreen(font, title_font, settings)

    @property
    def current_room(self) -> RoomLike:
        return self.rooms[self.current_room_id]

    def _player_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.draw_w, self.draw_h)

    def _find_nearby_door(self, player_rect: pygame.Rect) -> DoorLike | None:
        for door in self.current_room.doors:
            if player_rect.colliderect(door.rect):
                return door
        return None

    def _find_nearby_prop(self, player_rect: pygame.Rect) -> PropLike | None:
        for prop in self.current_room.props:
            if player_rect.colliderect(prop.rect):
                return prop
        return None

    def _reset_dialogue(self) -> None:
        self.active_prop = None
        self.dialogue_index = None

    def _register_clue(self, clue_id: str, found_at: str = "") -> bool:
        if not clue_id or clue_id in self.collected_clues:
            return False
        self.collected_clues.add(clue_id)
        self.clue_order.append(clue_id)
        if clue_id not in self.clue_catalog:
            self.clue_catalog[clue_id] = ClueData(
                clue_id=clue_id,
                title=clue_id,
                summary="상세 설명이 아직 등록되지 않은 단서입니다.",
                found_at=found_at,
            )
        elif found_at and not self.clue_catalog[clue_id].found_at:
            self.clue_catalog[clue_id].found_at = found_at
        self.sound.on_clue_acquired(clue_id)
        return True

    def apply_puzzle_result(self, result: PuzzleResult) -> None:
        if result.cleared:
            for clue_id in result.unlocked_clues:
                self._register_clue(clue_id, found_at=f"퍼즐 ({result.puzzle_id})")
            self.status_banner = f"퍼즐 해결({result.puzzle_id})! 획득 단서: {result.unlocked_clues}"
        else:
            self.status_banner = f"퍼즐 미완료({result.puzzle_id})로 탐색 복귀"

    def handle_event(
        self,
        event: pygame.event.Event,
        on_toggle_fullscreen: Callable[[], None],
    ) -> PuzzleTriggerLike | None:
        if self.paused_settings_open:
            action = self.settings_screen.handle_event(event, on_toggle_fullscreen)
            if action == "resume":
                self.paused_settings_open = False
            return None
        if event.type != pygame.KEYDOWN:
            return None

        # 단서 인벤토리 토글 (대화 중이 아닐 때)
        if event.key == pygame.K_i and self.dialogue_index is None:
            self.inventory_open = not self.inventory_open
            return None

        # 인벤토리 열려 있을 때 전용 조작
        if self.inventory_open:
            if event.key == pygame.K_ESCAPE:
                self.inventory_open = False
            elif event.key in (pygame.K_UP, pygame.K_w) and self.clue_order:
                self.selected_clue_idx = (self.selected_clue_idx - 1) % len(self.clue_order)
            elif event.key in (pygame.K_DOWN, pygame.K_s) and self.clue_order:
                self.selected_clue_idx = (self.selected_clue_idx + 1) % len(self.clue_order)
            return None

        player_rect = self._player_rect()
        near_door = self._find_nearby_door(player_rect)
        near_prop = self._find_nearby_prop(player_rect)

        if event.key in (pygame.K_UP, pygame.K_w) and near_door is not None and self.dialogue_index is None:
            if getattr(near_door, "locked", False):                    # 잠긴 문: 이동하지 않고 안내만 표시
                self.toast_text = getattr(near_door, "locked_message", "잠겨 있다.")
                self.toast_time = 2.0
                return None
            target_room = self.rooms.get(near_door.target_room_id)
            if target_room is not None:
                self.current_room_id = target_room.room_id
                arrive_cx = getattr(near_door, "arrive_cx", None)
                spawn = arrive_cx - self.draw_w / 2 if arrive_cx is not None else near_door.spawn_x
                self.x = max(0.0, min(WIDTH - self.draw_w, spawn))
                self.y = float(target_room.floor_y - self.draw_h)
                self.animator.set_state("idle")
                self._reset_dialogue()
                self.sound.on_door_enter()
            return None

        if event.key == pygame.K_e:
            if self.dialogue_index is None and near_prop is not None:
                self.active_prop = near_prop
                self.dialogue_index = 0
                self.sound.on_interact_start()
                player_center = player_rect.centerx
                facing = "right" if near_prop.rect.centerx >= player_center else "left"
                self.animator.set_state(near_prop.interact_anim, facing)

                if near_prop.clue_id and self._register_clue(near_prop.clue_id, found_at=self.current_room.name):
                    clue_title = self.clue_catalog[near_prop.clue_id].title
                    self.status_banner = f"단서 수집: {clue_title} ({near_prop.clue_id})"
                return None

            if self.dialogue_index is not None and self.active_prop is not None:
                total_lines = len(self.active_prop.lines)
                if self.dialogue_index + 1 < total_lines:
                    self.dialogue_index += 1
                    self.sound.on_dialogue_next()
                    return None

                trigger = self.active_prop.puzzle_trigger
                self._reset_dialogue()
                self.animator.set_state("idle")
                if trigger is not None:
                    self.sound.on_puzzle_enter(trigger.puzzle_id)
                    return trigger
                return None

        if event.key == pygame.K_ESCAPE:
            if self.dialogue_index is not None:
                self._reset_dialogue()
                self.animator.set_state("idle")
            else:
                self.animator.set_state("idle")
                self.paused_settings_open = True
                self.settings_screen.selected_idx = 0

        return None

    def update(self, dt: float) -> None:
        if self.toast_time > 0:
            self.toast_time = max(0.0, self.toast_time - dt)
        if self.paused_settings_open:
            return

        if self.inventory_open:
            self.animator.set_state("idle")
            self.animator.update(dt)
            return

        player_rect = self._player_rect()
        near_prop = self._find_nearby_prop(player_rect)

        if self.dialogue_index is not None and (self.active_prop is None or near_prop is not self.active_prop):
            self._reset_dialogue()

        keys = pygame.key.get_pressed()
        is_running = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
        move_x = 0.0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            move_x -= 1.0
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            move_x += 1.0

        if self.dialogue_index is not None and self.active_prop is not None:
            move_x = 0.0
            self.animator.set_state(self.active_prop.interact_anim)

        if self.dialogue_index is None:
            move_anim = "run" if is_running else "walk"
            if move_x < 0:
                self.animator.set_state(move_anim, "left")
            elif move_x > 0:
                self.animator.set_state(move_anim, "right")
            else:
                self.animator.set_state("idle")

        speed = RUN_SPEED if is_running and self.dialogue_index is None else MOVE_SPEED
        self.x += move_x * speed * dt
        self.x = max(0.0, min(WIDTH - self.draw_w, self.x))
        self.y = float(self.current_room.floor_y - self.draw_h)
        self._try_screen_exit(move_x)

        self.animator.update(dt)

    def _try_screen_exit(self, move_x: float) -> None:
        """화면 끝으로 계속 걸어가면 옆 화면으로 이어집니다 (RoomData.left_exit / right_exit).
        오른쪽 끝 → 다음 방의 왼쪽 끝에서 시작, 왼쪽 끝 → 이전 방의 오른쪽 끝에서 시작"""
        if self.dialogue_index is not None:
            return
        room = self.current_room
        if move_x > 0 and self.x >= WIDTH - self.draw_w - 1:
            target_id, spawn_x = getattr(room, "right_exit", None), 4.0
        elif move_x < 0 and self.x <= 1:
            target_id, spawn_x = getattr(room, "left_exit", None), float(WIDTH - self.draw_w - 4)
        else:
            return
        target_room = self.rooms.get(target_id) if target_id else None
        if target_room is None:
            return
        self.current_room_id = target_room.room_id
        self.x = spawn_x
        self.y = float(target_room.floor_y - self.draw_h)
        self._reset_dialogue()
        self.sound.on_door_enter()

    def _draw_clue_inventory(self, screen: pygame.Surface) -> None:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 12, 18, 185))
        screen.blit(overlay, (0, 0))

        panel = pygame.Rect(140, 110, WIDTH - 280, HEIGHT - 220)
        pygame.draw.rect(screen, (26, 30, 42), panel)
        pygame.draw.rect(screen, (220, 200, 130), panel, 2)

        header = self.font.render(
            f"수사 단서 목록 ({len(self.clue_order)}개)  |  선택: ↑/↓  |  닫기: I 또는 ESC",
            True,
            (255, 225, 135),
        )
        screen.blit(header, (panel.x + 24, panel.y + 20))

        list_box = pygame.Rect(panel.x + 24, panel.y + 64, 340, panel.height - 92)
        detail_box = pygame.Rect(panel.x + 384, panel.y + 64, panel.width - 408, panel.height - 92)
        pygame.draw.rect(screen, (18, 21, 30), list_box)
        pygame.draw.rect(screen, (95, 105, 130), list_box, 1)
        pygame.draw.rect(screen, (18, 21, 30), detail_box)
        pygame.draw.rect(screen, (95, 105, 130), detail_box, 1)

        if not self.clue_order:
            empty_surf = self.font.render("아직 수집한 단서가 없습니다.", True, (180, 185, 200))
            screen.blit(empty_surf, (list_box.x + 18, list_box.y + 20))
            return

        self.selected_clue_idx = max(0, min(self.selected_clue_idx, len(self.clue_order) - 1))

        for idx, clue_id in enumerate(self.clue_order):
            clue = self.clue_catalog[clue_id]
            row_rect = pygame.Rect(list_box.x + 10, list_box.y + 12 + idx * 42, list_box.width - 20, 36)
            is_selected = idx == self.selected_clue_idx
            if is_selected:
                pygame.draw.rect(screen, (52, 68, 105), row_rect)
                pygame.draw.rect(screen, (255, 225, 135), row_rect, 1)
            label = self.font.render(
                f"{idx + 1}. {clue.title}",
                True,
                (255, 245, 210) if is_selected else (225, 230, 240),
            )
            screen.blit(label, (row_rect.x + 10, row_rect.y + 8))

        selected_clue = self.clue_catalog[self.clue_order[self.selected_clue_idx]]
        title_surf = self.font.render(f"단서명: {selected_clue.title}", True, (255, 230, 140))
        id_surf = self.font.render(f"ID: {selected_clue.clue_id}", True, (155, 165, 190))
        loc_surf = self.font.render(
            f"발견 위치: {selected_clue.found_at or '미기록'}",
            True,
            (175, 225, 205),
        )
        summary_surf = self.font.render(f"내용: {selected_clue.summary}", True, (240, 242, 248))

        screen.blit(title_surf, (detail_box.x + 20, detail_box.y + 20))
        screen.blit(id_surf, (detail_box.x + 20, detail_box.y + 56))
        screen.blit(loc_surf, (detail_box.x + 20, detail_box.y + 92))
        screen.blit(summary_surf, (detail_box.x + 20, detail_box.y + 136))

    def _draw_hero_line(self, screen: pygame.Surface, text: str, player_rect: pygame.Rect, sprite: pygame.Surface) -> None:
        """프롤로그처럼 주인공 머리 위에 양피지 말풍선으로 혼잣말을 표시"""
        head = get_character_head_anchor(player_rect, sprite)
        text_surf = self.font.render(text, True, (40, 24, 15))
        name_surf = self.font.render("필립", True, (85, 30, 15))
        box_w = max(360, text_surf.get_width() + 184)
        box_h = 150
        box_x = max(16, min(WIDTH - box_w - 16, head.centerx - box_w // 2))
        box_y = max(10, head.top - box_h - 24)
        bg = self.scroll_ui.get_parchment((box_w, box_h)) if hasattr(self.scroll_ui, "get_parchment") else None
        if bg is not None:
            screen.blit(bg, (box_x, box_y))
        else:
            pygame.draw.rect(screen, (235, 215, 175), (box_x, box_y, box_w, box_h), border_radius=10)
            pygame.draw.rect(screen, (110, 65, 25), (box_x, box_y, box_w, box_h), 2, border_radius=10)
        tail_x = max(box_x + 90, min(box_x + box_w - 90, head.centerx))
        tail = [(tail_x - 12, box_y + box_h - 20), (tail_x + 12, box_y + box_h - 20), (head.centerx, max(box_y + box_h, head.top - 6))]
        pygame.draw.polygon(screen, (235, 218, 185), tail)
        pygame.draw.polygon(screen, (110, 65, 25), tail, 2)
        screen.blit(name_surf, (box_x + 92, box_y + 34))
        screen.blit(text_surf, (box_x + 92, box_y + 66))

    def draw(self, screen: pygame.Surface) -> None:
        room = self.current_room
        player_rect = self._player_rect()
        near_door = self._find_nearby_door(player_rect)
        near_prop = self._find_nearby_prop(player_rect)

        if room.bg_image is not None:
            screen.blit(room.bg_image, (0, 0))
        else:
            screen.fill(room.bg_color)
        if room.bg_image is None:                                  # 배경 그림이 있으면 바닥 디버그 선은 생략
            pygame.draw.line(screen, (150, 155, 175), (0, room.floor_y), (WIDTH, room.floor_y), 3)

        for door in room.doors:
            is_near = near_door is not None and near_door.door_id == door.door_id
            if getattr(door, "visible", True):
                pygame.draw.rect(screen, (245, 245, 250), door.rect)
                pygame.draw.rect(screen, (255, 220, 90) if is_near else (120, 125, 140), door.rect, 3)

            if is_near and self.dialogue_index is None and not self.inventory_open and not self.paused_settings_open:
                prompt_surf = self.font.render(door.label, True, (255, 240, 140))
                px = door.rect.centerx - prompt_surf.get_width() // 2
                py = door.rect.top - 30
                screen.blit(prompt_surf, (px, py))

        for prop in room.props:
            is_near = near_prop is not None and near_prop.prop_id == prop.prop_id
            pedestal_rect = pygame.Rect(
                prop.rect.x,
                prop.rect.y + prop.rect.height // 2,
                prop.rect.width,
                prop.rect.height // 2,
            )
            pygame.draw.rect(screen, (45, 38, 52), pedestal_rect, border_radius=6)
            pygame.draw.rect(screen, (160, 145, 120), pedestal_rect, 2, border_radius=6)

            icon_size = (prop.rect.width, max(1, int(prop.rect.height * 0.72)))
            if prop.scroll_style == "gold":
                prop_image = self.scroll_ui.get_gold(icon_size)
            elif prop.scroll_style == "parchment":
                prop_image = self.scroll_ui.get_parchment(icon_size)
            else:
                prop_image = None

            if prop_image is not None:
                screen.blit(prop_image, prop.rect.topleft)
            else:
                pygame.draw.rect(screen, prop.color, prop.rect, border_radius=6)
            pygame.draw.rect(
                screen,
                (255, 240, 130) if is_near else (25, 110, 60),
                prop.rect,
                2 if is_near else 1,
                border_radius=8,
            )

            if prop.label:
                label_surf = self.font.render(prop.label, True, (255, 245, 215))
                screen.blit(label_surf, (prop.rect.centerx - label_surf.get_width() // 2, prop.rect.bottom + 4))

            if is_near and self.dialogue_index is None and not self.inventory_open and not self.paused_settings_open:
                prop_prompt = self.font.render(prop.prompt, True, (195, 255, 215))
                px = prop.rect.centerx - prop_prompt.get_width() // 2
                py = prop.rect.top - 30
                screen.blit(prop_prompt, (px, py))

        current_sprite = self.animator.get_current_frame()
        screen.blit(current_sprite, (int(self.x), int(self.y)))
        if self.toast_time > 0 and self.toast_text:
            self._draw_hero_line(screen, self.toast_text, player_rect, current_sprite)

        if self.dialogue_index is not None and self.active_prop is not None:
            line = self.active_prop.lines[self.dialogue_index]
            if line.speaker == "player":
                head_anchor = get_character_head_anchor(player_rect, current_sprite)
                speech_background = self.scroll_ui.gold_raw
                draw_speech_box(
                    screen,
                    self.font,
                    line.text,
                    head_anchor,
                    bg_color=self.theme.player_bubble_bg,
                    border_color=self.theme.player_bubble_border,
                    text_color=self.theme.text_color,
                    background=speech_background,
                )
            else:
                if self.active_prop.scroll_style == "gold":
                    speech_background = self.scroll_ui.gold_raw
                elif self.active_prop.scroll_style == "parchment":
                    speech_background = self.scroll_ui.parchment_raw
                else:
                    speech_background = None
                draw_speech_box(
                    screen,
                    self.font,
                    line.text,
                    self.active_prop.rect,
                    bg_color=self.theme.prop_bubble_bg,
                    border_color=self.theme.prop_bubble_border,
                    text_color=self.theme.text_color,
                    background=speech_background,
                )

        info_text = self.font.render(
            f"{room.name} | 이동 ←/→ A/D | 달리기 Shift | 문 W/↑ | 조사 E | 단서 I({len(self.clue_order)}) | 설정 ESC | 화면 F11",
            True,
            self.theme.hud_text_color,
        )
        screen.blit(info_text, (20, 20))

        if self.status_banner:
            banner_surf = self.font.render(self.status_banner, True, (175, 235, 255))
            screen.blit(banner_surf, (20, 48))

        if self.inventory_open:
            self._draw_clue_inventory(screen)

        if self.paused_settings_open:
            self.settings_screen.draw(screen)


# ==============================================================================
# [조원 모듈 조립 지점] - 각 파트가 완성되면 아래 로더/팩토리만 갈아 끼움
# ==============================================================================
@dataclass
class GameAssembly:
    rooms: Mapping[str, RoomLike]
    puzzle_scene: PuzzleSceneProtocol
    theme: UITheme
    sound: SoundHooks
    scroll_ui: ScrollUIAssets = field(default_factory=ScrollUIAssets)


def load_animator(asset_dir: Path = ASSET_DIR) -> CharacterAnimator:
    """[맵/에셋 담당 연결] 캐릭터 스프라이트 시트 로딩"""
    idle_path = asset_dir / "Idle.png"
    walk_path = asset_dir / "Walk.png"
    if not idle_path.exists() or not walk_path.exists():
        raise FileNotFoundError(f"에셋 파일을 찾을 수 없습니다:\n- {idle_path}\n- {walk_path}")

    idle_sheet = pygame.image.load(str(idle_path)).convert_alpha()
    walk_sheet = pygame.image.load(str(walk_path)).convert_alpha()

    walk_frames = slice_strip(walk_sheet, FRAME_W, FRAME_H, SCALE)
    idle_cols = max(1, idle_sheet.get_width() // FRAME_W)
    idle_frame_w = idle_sheet.get_width() // idle_cols if idle_sheet.get_width() % FRAME_W != 0 else FRAME_W
    idle_frames = slice_strip(idle_sheet, idle_frame_w, idle_sheet.get_height(), SCALE)
    return CharacterAnimator(idle_frames, walk_frames)


def assemble_game(font: pygame.font.Font) -> GameAssembly:
    """
    성채 맵 데이터와 UI 에셋을 본편 게임 씬에 연결합니다.
    퍼즐 씬과 사운드 훅은 현재 테스트 구현을 사용합니다.
    """
    rooms = create_castle_rooms()
    puzzle_scene: PuzzleSceneProtocol = DummyPuzzleScene(font)  # <- [퍼즐 담당] 실제 퍼즐 씬으로 교체
    theme = UITheme()                            # <- [UI 담당] 커스텀 UITheme로 교체
    sound = SoundHooks()                         # <- [사운드 담당] 실제 사운드 재생 SoundHooks로 교체
    scroll_ui = load_scroll_ui_assets()

    return GameAssembly(
        rooms=rooms,
        puzzle_scene=puzzle_scene,
        theme=theme,
        sound=sound,
        scroll_ui=scroll_ui,
    )


# ==============================================================================
# [메인 진입점] - 타이틀/탐색/퍼즐 씬 전환 및 화면 모드 관리
# ==============================================================================
def main(assembly_builder: Callable[[pygame.font.Font], GameAssembly] = assemble_game) -> None:
    pygame.init()
    settings = GameSettings(fullscreen=START_FULLSCREEN)
    screen = apply_display_mode(settings.fullscreen)
    pygame.display.set_caption("중세 추리 어드벤처")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("malgungothic", 20)
    title_font = pygame.font.SysFont("malgungothic", 42, bold=True)

    def toggle_fullscreen() -> None:
        nonlocal screen
        settings.fullscreen = not settings.fullscreen
        screen = apply_display_mode(settings.fullscreen)

    animator = load_gangsters_animator(ASSET_DIR, size_mult=PROLOGUE_SIZE_MULT)
    assembly = assembly_builder(font)

    title_menu = TitleMenuScene(
        font=font,
        title_font=title_font,
        animator=animator,
    )

    exploration = ExplorationScene(
        rooms=assembly.rooms,
        animator=animator,
        font=font,
        title_font=title_font,
        theme=assembly.theme,
        sound=assembly.sound,
        settings=settings,
        scroll_ui=assembly.scroll_ui,
    )
    puzzle_scene = assembly.puzzle_scene
    scene_mode = "title"  # "title" | "prologue" | "exploration" | "puzzle"
    prologue: PrologueScene | None = None
    explore_animator = None

    def begin_exploration() -> None:
        """프롤로그(또는 타이틀)가 끝나면 본편 탐색 씬을 새로 시작"""
        nonlocal exploration, scene_mode
        nonlocal explore_animator
        if explore_animator is None:       # 프롤로그가 끝난 뒤: 본편 캐릭터를 1.3배로 키워 로드
            explore_animator = load_gangsters_animator(ASSET_DIR, size_mult=EXPLORE_SIZE_MULT)
        explore_animator.set_state("idle", "right")
        exploration = ExplorationScene(
            rooms=assembly.rooms,
            animator=explore_animator,
            font=font,
            title_font=title_font,
            theme=assembly.theme,
            sound=assembly.sound,
            settings=settings,
            scroll_ui=assembly.scroll_ui,
        )
        scene_mode = "exploration"

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                continue

            if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
                toggle_fullscreen()
                continue

            if scene_mode == "title":
                action = title_menu.handle_event(event)
                if action == "start":
                    if PLAY_PROLOGUE:
                        animator.set_state("idle", "right")
                        prologue = PrologueScene(
                            font=font,
                            title_font=title_font,
                            animator=animator,
                            scroll_ui=assembly.scroll_ui,
                        )
                        scene_mode = "prologue"
                    else:
                        begin_exploration()
                elif action == "quit":
                    running = False

            elif scene_mode == "prologue":
                if prologue is not None and prologue.handle_event(event) == "done":   # ESC 로 건너뛰기
                    begin_exploration()

            elif scene_mode == "exploration":
                trigger = exploration.handle_event(event, toggle_fullscreen)
                if trigger is not None:
                    puzzle_scene.start(trigger, exploration.collected_clues)
                    scene_mode = "puzzle"

            elif scene_mode == "puzzle":
                result = puzzle_scene.handle_event(event)
                if result is not None:
                    exploration.apply_puzzle_result(result)
                    scene_mode = "exploration"

        if scene_mode == "title":
            title_menu.update(dt)
            title_menu.draw(screen)
        elif scene_mode == "prologue" and prologue is not None:
            prologue.update(dt)
            prologue.draw(screen)
            if prologue.finished:
                begin_exploration()
        elif scene_mode == "exploration":
            exploration.update(dt)
            exploration.draw(screen)
        elif scene_mode == "puzzle":
            puzzle_scene.update(dt)
            puzzle_scene.draw(screen)

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()