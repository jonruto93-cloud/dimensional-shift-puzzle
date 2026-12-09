from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol
import pygame

from castle_map_data import (
    CASTLE_CLUE_CATALOG,
    CHARACTER_DIR,
    DEFAULT_FLOOR_Y,
    FPS,
    FRAME_H,
    FRAME_W,
    HEIGHT,
    MOVE_SPEED,
    RUN_SPEED,
    SCALE,
    START_FULLSCREEN,
    WIDTH,
    CastleRoomData,
    CharacterAnimator,
    ClueData,
    DoorData,
    PropData,
    PuzzleResult,
    PuzzleTrigger,
    WindowSnow,
    apply_office_a_opened,
    create_castle_rooms,
    create_window_snow,
    load_character_animator,
    load_clue_image,
    load_scroll_ui_assets,
    spawn_at,
)
from bgm import DEFAULT_VOLUME, MusicPlayer
from snow_prologue import SnowPrologueScene
from deduction_link_puzzle import DeductionLinkPuzzleScene
from scenes.prologue_scene import PrologueConfig, PrologueScene
from scenes.servant_gate_guide import ServantGuideConfig, ServantGuideScene


BASE_DIR = Path(__file__).resolve().parent


@dataclass
class GameSettings:
    fullscreen: bool = START_FULLSCREEN
    music_volume: float = DEFAULT_VOLUME


# 프롤로그 재생 순서. 맨 앞부터 차례대로 진행된다.
#   "prologue"      : 게임 시작 직후 프롤로그(의뢰 장면)       (scenes/prologue_scene.py)
#   "servant_guide" : 의뢰 후 하인이 앞서 걸으며 성 정문 안내  (scenes/servant_gate_guide.py)
#   "snow_prologue" : 설산 → 설원 → 성벽 도착                (snow_prologue.py)
PROLOGUE_CHAIN: tuple[str, ...] = ("prologue", "servant_guide", "snow_prologue")


def _next_prologue_scene(current: str) -> str:
    """프롤로그 체인에서 다음 장면. 체인이 끝났으면 본편 탐색으로."""
    idx = PROLOGUE_CHAIN.index(current)
    return PROLOGUE_CHAIN[idx + 1] if idx + 1 < len(PROLOGUE_CHAIN) else "exploration"


def apply_display_mode(fullscreen: bool) -> pygame.Surface:
    if fullscreen:
        return pygame.display.set_mode((WIDTH, HEIGHT), pygame.FULLSCREEN)
    return pygame.display.set_mode((WIDTH, HEIGHT))


# ==============================================================================
# [퍼즐 모듈 인터페이스 계약]
# ==============================================================================
class PuzzleSceneProtocol(Protocol):
    def start(self, trigger: PuzzleTrigger, owned_clues: set[str]) -> None: ...
    def handle_event(self, event: pygame.event.Event) -> PuzzleResult | None: ...
    def update(self, dt: float) -> None: ...
    def draw(self, screen: pygame.Surface) -> None: ...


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


def wrap_text(text: str, font: pygame.font.Font, max_width: int) -> list[str]:
    """한글을 포함한 긴 문장을 글자 단위로 줄바꿈한다."""

    lines: list[str] = []
    current_line = ""

    for char in text:
        test_line = current_line + char

        if font.size(test_line)[0] <= max_width:
            current_line = test_line
        else:
            if current_line:
                lines.append(current_line)
            current_line = char

    if current_line:
        lines.append(current_line)

    return lines


def draw_speech_box(
    screen: pygame.Surface,
    font: pygame.font.Font,
    message: str,
    anchor_rect: pygame.Rect,
    bg_color: tuple[int, int, int],
    border_color: tuple[int, int, int],
    text_color: tuple[int, int, int] = (245, 245, 250),
    speaker: str = "",
    max_width: int = 520,
) -> None:
    """대상 위쪽에 말풍선을 그리고 공간이 부족하면 아래쪽에 배치한다."""

    padding_x = 20
    padding_y = 15
    name_height = 26 if speaker else 0

    text_lines = wrap_text(message, font, max_width) or [""]

    line_height = font.get_linesize()
    text_height = line_height * len(text_lines)

    box_w = max(
        180,
        max(font.size(line)[0] for line in text_lines) + padding_x * 2,
    )

    box_h = text_height + padding_y * 2 + name_height

    box_w = min(box_w, WIDTH - 32)

    box_x = anchor_rect.centerx - box_w // 2
    box_x = max(16, min(WIDTH - box_w - 16, box_x))

    # 상단 HUD(76px)와 겹치지 않도록 여유 공간 확보
    min_top_y = 84
    box_y = anchor_rect.top - box_h - 20

    tail_direction = "up"

    if box_y < min_top_y:
        box_y = anchor_rect.bottom + 20
        tail_direction = "down"

    box_y = max(min_top_y, min(HEIGHT - box_h - 16, box_y))

    box_rect = pygame.Rect(box_x, box_y, box_w, box_h)

    # 말풍선 배경과 테두리
    pygame.draw.rect(
        screen, bg_color, box_rect, border_radius=8
    )
    pygame.draw.rect(
        screen, border_color, box_rect, 2, border_radius=8
    )

    # 말풍선 꼬리
    center_x = max(
        box_x + 18,
        min(box_x + box_w - 18, anchor_rect.centerx),
    )

    if tail_direction == "up":
        tip_y = max(box_rect.bottom + 4, anchor_rect.top - 5)
        points = [
            (center_x - 9, box_rect.bottom - 1),
            (center_x + 9, box_rect.bottom - 1),
            (anchor_rect.centerx, tip_y),
        ]
    else:
        tip_y = min(box_rect.top - 4, anchor_rect.bottom + 5)
        points = [
            (center_x - 9, box_rect.top + 1),
            (center_x + 9, box_rect.top + 1),
            (anchor_rect.centerx, tip_y),
        ]

    pygame.draw.polygon(screen, bg_color, points)
    pygame.draw.polygon(screen, border_color, points, 2)

    # 이름표
    text_y = box_y + padding_y

    if speaker:
        name_surface = font.render(
            speaker, True, text_color
        )
        screen.blit(name_surface, (box_x + padding_x, text_y))
        text_y += name_height

    # 대사 출력
    for line in text_lines:
        text_surface = font.render(line, True, text_color)
        screen.blit(text_surface, (box_x + padding_x, text_y))
        text_y += line_height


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
# [게임 시작 타이틀 화면]
# ==============================================================================
class TitleMenuScene:
    def __init__(self, font: pygame.font.Font, title_font: pygame.font.Font, animator: CharacterAnimator):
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
# [성채 탐색 씬 - 횡스크롤 카메라, 통로 이동, 단서 조사, 잠긴 문, 퍼즐 연동]
# ==============================================================================
class CastleExplorationScene:
    """성채 맵 탐색 씬 - 횡스크롤 카메라, 좌우 통로 이동, 단서 조사, 잠긴 문 해금"""

    def __init__(
        self,
        rooms: dict[str, CastleRoomData],
        animator: CharacterAnimator,
        font: pygame.font.Font,
        title_font: pygame.font.Font,
        theme: UITheme,
        sound: SoundHooks,
        settings: GameSettings,
        start_room_id: str = "lobby_a",
        start_x: float = 200.0,
    ):
        self.rooms = rooms
        self.animator = animator
        self.font = font
        self.title_font = title_font
        self.theme = theme
        self.sound = sound
        self.settings = settings

        self.current_room_id = start_room_id
        self.draw_w, self.draw_h = self.animator.get_current_frame().get_size()
        self.x = start_x
        self.y = float(self.current_room.floor_y - self.draw_h)
        self.camera_x = 0.0
        self._update_camera(snap=True)

        self.active_prop: PropData | None = None
        self.dialogue_index: int | None = None
        self.collected_clues: set[str] = set()
        self.status_banner: str = ""
        self.unlocked_rooms: set[str] = set()

        self.clue_catalog: dict[str, ClueData] = dict(CASTLE_CLUE_CATALOG)
        self.clue_order: list[str] = []
        self.inventory_open: bool = False
        self.selected_clue_idx: int = 0

        self.paused_settings_open: bool = False
        self.settings_screen = SettingsScreen(font, title_font, settings)

        # 창문 눈 파티클 레이어 (방마다 하나씩 만들어 두고 재사용)
        self._snow_layers: dict[str, WindowSnow | None] = {}
        # 단서함 상세 그림은 처음 펼쳐볼 때 한 번만 불러와서 재사용한다.
        self._clue_images: dict[str, pygame.Surface | None] = {}

    @property
    def current_room(self) -> CastleRoomData:
        return self.rooms[self.current_room_id]

    def _window_snow(self) -> WindowSnow | None:
        """현재 방의 창문 눈 레이어를 가져온다(없으면 만들어 캐시)."""
        rid = self.current_room_id
        if rid not in self._snow_layers:
            self._snow_layers[rid] = create_window_snow(self.current_room)
        return self._snow_layers[rid]

    def _update_camera(self, snap: bool = False) -> None:
        max_cam = max(0.0, float(self.current_room.world_w - WIDTH))
        target_cam = max(0.0, min(max_cam, self.x + self.draw_w / 2.0 - WIDTH / 2.0))
        if snap:
            self.camera_x = target_cam
        else:
            self.camera_x += (target_cam - self.camera_x) * 0.25

    def _player_rect(self) -> pygame.Rect:
        sprite = self.animator.get_current_frame()
        bbox = sprite.get_bounding_rect()
        if bbox.width > 0 and bbox.height > 0:
            return pygame.Rect(int(self.x) + bbox.x, int(self.y) + bbox.y, bbox.width, bbox.height)
        return pygame.Rect(int(self.x), int(self.y), self.draw_w, self.draw_h)

    def _find_nearby_door(self, player_rect: pygame.Rect) -> DoorData | None:
        for door in self.current_room.doors:
            if player_rect.colliderect(door.rect):
                return door
        return None

    def _find_nearby_prop(self, player_rect: pygame.Rect) -> PropData | None:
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

    def _unlock_door(self, door_id: str) -> bool:
        for room in self.rooms.values():
            for door in room.doors:
                if door.door_id == door_id and door.locked:
                    door.locked = False
                    return True
        return False

    def _unlock_room(self, room_id: str) -> bool:
        if room_id in self.rooms and room_id not in self.unlocked_rooms:
            self.unlocked_rooms.add(room_id)
            return True
        return False

    def apply_puzzle_result(self, result: PuzzleResult) -> None:
        """퍼즐 씬 완료 후 결과 처리 - 단서 획득 및 문/방 해금"""
        if result.cleared:
            for clue_id in result.unlocked_clues:
                self._register_clue(clue_id, found_at=f"퍼즐 ({result.puzzle_id})")

            for room in self.rooms.values():
                for door in room.doors:
                    if door.puzzle_trigger and door.puzzle_trigger.puzzle_id == result.puzzle_id:
                        door.locked = False
                        self._unlock_room(door.target_room_id)

            for did in getattr(result, "unlocked_doors", []):
                self._unlock_door(did)

            # 비밀 서재 봉인이 풀리면 집무실 배경을 '책장 뒤 통로가 열린' 그림으로 교체
            secret = next(
                (d for r in self.rooms.values() for d in r.doors if d.door_id == "door_office_a_to_office_b"),
                None,
            )
            if secret is not None and not secret.locked:
                apply_office_a_opened(self.rooms)

            parts: list[str] = []
            if result.unlocked_clues:
                titles = [self.clue_catalog[c].title if c in self.clue_catalog else c for c in result.unlocked_clues]
                parts.append(f"획득 단서: {', '.join(titles)}")
            detail = " | ".join(parts) if parts else "잠금 해제 완료"
            self.status_banner = f"초지능 추론 성공! {detail}"
        else:
            self.status_banner = "추론을 보류하고 탐색으로 복귀했습니다."

    def _try_edge_transition(self, direction: str) -> PuzzleTrigger | None:
        """화면 끝 좌우 통로 이동."""
        room = self.current_room
        target: str | None = None
        trigger: PuzzleTrigger | None = None

        if direction == "left":
            target = room.exit_left
            trigger = room.locked_exits.get("left")
        elif direction == "right":
            target = room.exit_right
            trigger = room.locked_exits.get("right")

        if target is None:
            return None

        if trigger is not None:
            if target in self.unlocked_rooms:
                pass
            elif "clue_secret_room_key" in self.collected_clues and "basement" in target:
                self._unlock_room(target)
            else:
                self.status_banner = f"잠긴 통로: {trigger.title}"
                self.sound.on_puzzle_enter(trigger.puzzle_id)
                return trigger

        target_room = self.rooms.get(target)
        if target_room is not None:
            # 문으로 들어왔던 방으로 되돌아 나갈 때는 화면 끝이 아니라 그 문 앞에 세운다.
            back_door = next(
                (d for d in target_room.doors if d.target_room_id == room.room_id), None
            )
            if back_door is not None:
                self.x = spawn_at(back_door.rect.centerx)
            elif direction == "left":
                self.x = float(target_room.world_w - self.draw_w - 40)
            else:
                self.x = 40.0
            self.current_room_id = target
            self.y = float(target_room.floor_y - self.draw_h)
            self._update_camera(snap=True)
            self.animator.set_state("idle")
            self._reset_dialogue()
            self.sound.on_door_enter()

        return None

    def handle_event(
        self,
        event: pygame.event.Event,
        on_toggle_fullscreen: Callable[[], None],
    ) -> PuzzleTrigger | None:
        if self.paused_settings_open:
            action = self.settings_screen.handle_event(event, on_toggle_fullscreen)
            if action == "resume":
                self.paused_settings_open = False
            return None

        if event.type != pygame.KEYDOWN:
            return None

        if event.key == pygame.K_i and self.dialogue_index is None:
            self.inventory_open = not self.inventory_open
            return None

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
            if near_door.locked:
                if near_door.puzzle_trigger is not None:
                    self.animator.set_state("idle")
                    self.sound.on_puzzle_enter(near_door.puzzle_trigger.puzzle_id)
                    self.status_banner = f"잠긴 문: {near_door.locked_label or '해금 필요'}"
                    return near_door.puzzle_trigger
                self.status_banner = "잠겨 있는 문입니다."
                return None

            target_room = self.rooms.get(near_door.target_room_id)
            if target_room is not None:
                self.current_room_id = near_door.target_room_id
                self.x = max(0.0, min(float(target_room.world_w - self.draw_w), near_door.spawn_x))
                self.y = float(target_room.floor_y - self.draw_h)
                self._update_camera(snap=True)
                self.animator.set_state("idle")
                self._reset_dialogue()
                self.sound.on_door_enter()
            return None

        if event.key == pygame.K_e:
            if self.dialogue_index is None and near_prop is not None:
                self.active_prop = near_prop
                self.dialogue_index = 0
                self.sound.on_interact_start()

                if near_prop.clue_id and self._register_clue(near_prop.clue_id, found_at=self.current_room.name):
                    clue_title = self.clue_catalog[near_prop.clue_id].title
                    self.status_banner = f"단서 수집: {clue_title} (I키로 확인)"
                return None

            if self.dialogue_index is not None and self.active_prop is not None:
                if self.dialogue_index + 1 < len(self.active_prop.lines):
                    self.dialogue_index += 1
                    self.sound.on_dialogue_next()
                    return None

                trigger = self.active_prop.puzzle_trigger
                self._reset_dialogue()
                if trigger is not None:
                    self.sound.on_puzzle_enter(trigger.puzzle_id)
                    return trigger
                return None

            if near_door is not None and near_door.locked:
                self.status_banner = near_door.locked_label or "잠긴 문입니다. [W / ↑]로 해제 시도"
                return None

        if event.key == pygame.K_ESCAPE:
            if self.dialogue_index is not None:
                self._reset_dialogue()
            else:
                self.animator.set_state("idle")
                self.paused_settings_open = True
                self.settings_screen.selected_idx = 0

        return None

    def update(self, dt: float) -> None:
        if self.paused_settings_open:
            return

        snow = self._window_snow()
        if snow is not None:
            snow.update(dt)

        if self.inventory_open:
            self.animator.set_state("idle")
            self.animator.update(dt)
            return

        player_rect = self._player_rect()
        near_prop = self._find_nearby_prop(player_rect)
        if self.dialogue_index is not None and (self.active_prop is None or near_prop is not self.active_prop):
            self._reset_dialogue()

        keys = pygame.key.get_pressed()
        move_x = 0.0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            move_x -= 1.0
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            move_x += 1.0

        if self.dialogue_index is not None:
            move_x = 0.0

        is_running = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
        speed = RUN_SPEED if is_running else MOVE_SPEED
        move_anim = "run" if is_running else "walk"

        if move_x < 0:
            self.animator.set_state(move_anim, "left")
        elif move_x > 0:
            self.animator.set_state(move_anim, "right")
        else:
            self.animator.set_state("idle")

        self.x += move_x * speed * dt

        room = self.current_room
        if move_x < 0 and self.x <= 0 and room.exit_left:
            self._try_edge_transition("left")
        elif move_x > 0 and self.x + self.draw_w >= room.world_w and room.exit_right:
            self._try_edge_transition("right")

        room = self.current_room
        self.x = max(0.0, min(float(room.world_w - self.draw_w), self.x))
        self.y = float(room.floor_y - self.draw_h)
        self._update_camera(snap=False)
        self.animator.update(dt)

    def draw(self, screen: pygame.Surface) -> None:
        room = self.current_room
        cam_x = int(self.camera_x)
        player_rect = self._player_rect()
        near_door = self._find_nearby_door(player_rect)
        near_prop = self._find_nearby_prop(player_rect)

        if room.bg_image is not None:
            screen.blit(room.bg_image, (-cam_x, 0))
        else:
            screen.fill(room.bg_color)
            pygame.draw.line(screen, (150, 155, 175), (0, room.floor_y), (WIDTH, room.floor_y), 3)

        snow = self._window_snow()
        if snow is not None:
            snow.draw(screen, cam_x, "far")

        for door in room.doors:
            screen_door = door.rect.move(-cam_x, 0)
            if screen_door.right < -50 or screen_door.left > WIDTH + 50:
                continue

            is_near = near_door is not None and near_door.door_id == door.door_id

            if door.visible:
                fill_color = (118, 96, 128) if door.locked else (245, 245, 250)
                border_color = (255, 195, 110) if (door.locked and is_near) else ((255, 220, 90) if is_near else (120, 125, 140))
                pygame.draw.rect(screen, fill_color, screen_door)
                pygame.draw.rect(screen, border_color, screen_door, 3)

            if is_near and self.dialogue_index is None and not self.inventory_open and not self.paused_settings_open:
                door_prompt = (door.locked_label or "잠긴 문") if door.locked else door.label
                prompt_surf = self.font.render(door_prompt, True, (255, 220, 140) if door.locked else (255, 240, 140))
                px = screen_door.centerx - prompt_surf.get_width() // 2
                py = screen_door.top - 30
                screen.blit(prompt_surf, (px, py))

        for prop in room.props:
            screen_prop = prop.rect.move(-cam_x, 0)
            if screen_prop.right < -50 or screen_prop.left > WIDTH + 50:
                continue

            is_near = near_prop is not None and near_prop.prop_id == prop.prop_id

            if not prop.visible:
                prompt_anchor = screen_prop
            elif prop.icon is not None:
                icon_rect = prop.icon.get_rect(midbottom=screen_prop.midbottom)
                if is_near and prop.icon_outline is not None:
                    screen.blit(prop.icon_outline, prop.icon_outline.get_rect(center=icon_rect.center))
                screen.blit(prop.icon, icon_rect)
                prompt_anchor = icon_rect
            else:
                pygame.draw.rect(screen, (55, 205, 115), screen_prop)
                pygame.draw.rect(screen, (190, 255, 210) if is_near else (25, 110, 60), screen_prop, 3)
                prompt_anchor = screen_prop

            if is_near and self.dialogue_index is None and not self.inventory_open and not self.paused_settings_open:
                prop_prompt = self.font.render(prop.prompt, True, (195, 255, 215))
                px = prompt_anchor.centerx - prop_prompt.get_width() // 2
                py = prompt_anchor.top - 30
                screen.blit(prop_prompt, (px, py))

        if room.exit_left and cam_x <= 60:
            hint = self.font.render("← 좌측 통로로 이동", True, (200, 220, 255))
            screen.blit(hint, (20, room.floor_y - 60))
        if room.exit_right and cam_x >= room.world_w - WIDTH - 60:
            hint = self.font.render("우측 통로로 이동 →", True, (200, 220, 255))
            screen.blit(hint, (WIDTH - hint.get_width() - 20, room.floor_y - 60))

        current_sprite = self.animator.get_current_frame()
        screen_player_x = int(self.x) - cam_x
        screen_player_y = int(self.y)
        screen.blit(current_sprite, (screen_player_x, screen_player_y))

        if snow is not None:
            snow.draw(screen, cam_x, "near")

        if self.dialogue_index is not None and self.active_prop is not None:
            line = self.active_prop.lines[self.dialogue_index]
            if line.speaker == "player":
                screen_player_rect = pygame.Rect(screen_player_x, screen_player_y, self.draw_w, self.draw_h)
                head_anchor = get_character_head_anchor(screen_player_rect, current_sprite)
                draw_speech_box(
                    screen,
                    self.font,
                    line.text,
                    head_anchor,
                    bg_color=self.theme.player_bubble_bg,
                    border_color=self.theme.player_bubble_border,
                    text_color=self.theme.text_color,
                    speaker="필립",
                )
            else:
                screen_prop_rect = self.active_prop.rect.move(-cam_x, 0)
                speaker_label = (
                    self.active_prop.label
                    if line.speaker == "prop" and self.active_prop.label
                    else ("" if line.speaker == "prop" else line.speaker)
                )
                draw_speech_box(
                    screen,
                    self.font,
                    line.text,
                    screen_prop_rect,
                    bg_color=self.theme.prop_bubble_bg,
                    border_color=self.theme.prop_bubble_border,
                    text_color=self.theme.text_color,
                    speaker=speaker_label,
                )

        hud_panel = pygame.Surface((WIDTH, 76), pygame.SRCALPHA)
        hud_panel.fill((12, 14, 22, 165))
        screen.blit(hud_panel, (0, 0))

        info_text = self.font.render(
            f"{room.name} (단서 {len(self.collected_clues)}개) | 이동: ←/→ | 달리기: Shift | 문: W/↑ | 조사: E | 단서함: I | 설정: ESC",
            True,
            self.theme.hud_text_color,
        )
        screen.blit(info_text, (20, 14))

        if self.status_banner:
            banner_surf = self.font.render(self.status_banner, True, (175, 235, 255))
            screen.blit(banner_surf, (20, 44))

        if self.inventory_open:
            self._draw_clue_inventory(screen)

        if self.paused_settings_open:
            self.settings_screen.draw(screen)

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
            empty = self.font.render("아직 수집한 단서가 없습니다.", True, (180, 185, 200))
            screen.blit(empty, (list_box.x + 18, list_box.y + 20))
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

        screen.blit(self.font.render(f"단서명: {selected_clue.title}", True, (255, 230, 140)), (detail_box.x + 20, detail_box.y + 20))
        screen.blit(self.font.render(f"ID: {selected_clue.clue_id}", True, (155, 165, 190)), (detail_box.x + 20, detail_box.y + 56))
        screen.blit(self.font.render(f"발견 위치: {selected_clue.found_at or '미기록'}", True, (175, 225, 205)), (detail_box.x + 20, detail_box.y + 92))

        text_y = detail_box.y + 136
        for line in self._wrap_text(f"내용: {selected_clue.summary}", detail_box.width - 40):
            screen.blit(self.font.render(line, True, (240, 242, 248)), (detail_box.x + 20, text_y))
            text_y += 28

        clue_pic = self._clue_image(selected_clue)
        if clue_pic is not None:
            pic_rect = clue_pic.get_rect(midbottom=(detail_box.centerx, detail_box.bottom - 18))
            frame = pic_rect.inflate(16, 16)
            pygame.draw.rect(screen, (24, 28, 40), frame)
            pygame.draw.rect(screen, (120, 132, 160), frame, 1)
            screen.blit(clue_pic, pic_rect)

    def _clue_image(self, clue: ClueData) -> pygame.Surface | None:
        image_file = getattr(clue, "image_file", "")
        if not image_file:
            return None
        if clue.clue_id not in self._clue_images:
            self._clue_images[clue.clue_id] = load_clue_image(image_file)
        return self._clue_images[clue.clue_id]

    def _wrap_text(self, text: str, max_width: int) -> list[str]:
        lines: list[str] = []
        current = ""
        for ch in text:
            if self.font.size(current + ch)[0] > max_width and current:
                lines.append(current)
                current = ch if ch != " " else ""
            else:
                current += ch
        if current:
            lines.append(current)
        return lines or [""]


# ==============================================================================
# [조원 모듈 조립 지점]
# ==============================================================================
@dataclass
class GameAssembly:
    puzzle_scene: PuzzleSceneProtocol
    theme: UITheme
    sound: SoundHooks


def assemble_game(font: pygame.font.Font) -> GameAssembly:
    puzzle_scene: PuzzleSceneProtocol = DeductionLinkPuzzleScene(font, overlay=True)
    theme = UITheme()
    sound = SoundHooks()

    return GameAssembly(
        puzzle_scene=puzzle_scene,
        theme=theme,
        sound=sound,
    )


# ==============================================================================
# [메인 진입점] - 타이틀 -> 프롤로그 -> 하인 안내 -> 본편 탐색/퍼즐 씬 전환
# ==============================================================================
def main(assembly_builder: Callable[[pygame.font.Font], GameAssembly] = assemble_game) -> None:
    pygame.init()
    settings = GameSettings(fullscreen=START_FULLSCREEN)
    screen = apply_display_mode(settings.fullscreen)
    pygame.display.set_caption("폭설로 고립된 성채의 진실")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("malgungothic", 20)
    title_font = pygame.font.SysFont("malgungothic", 42, bold=True)

    def toggle_fullscreen() -> None:
        nonlocal screen
        settings.fullscreen = not settings.fullscreen
        screen = apply_display_mode(settings.fullscreen)

    music = MusicPlayer(volume=settings.music_volume)

    animator = load_character_animator(
        character_name="philip",
        char_dir=CHARACTER_DIR,
        scale=SCALE,
    )
    assembly = assembly_builder(font)

    title_menu = TitleMenuScene(
        font=font,
        title_font=title_font,
        animator=animator,
    )

    snow_prologue = SnowPrologueScene(
        font=font,
        title_font=title_font,
        animator=animator,
        scroll_ui=load_scroll_ui_assets(),
    )
    prologue = PrologueScene(
        font=font,
        title_font=title_font,
        animator=animator,
        theme=assembly.theme,
        config=PrologueConfig(
            width=WIDTH,
            height=HEIGHT,
            floor_y=DEFAULT_FLOOR_Y,
            frame_w=FRAME_W,
            frame_h=FRAME_H,
            scale=SCALE,
            asset_dir=BASE_DIR / "assets",
        ),
    )
    servant_guide = ServantGuideScene(
        player_animator=animator,
        font=font,
        config=ServantGuideConfig(
            width=WIDTH,
            height=HEIGHT,
            floor_y=DEFAULT_FLOOR_Y,
            asset_dir=BASE_DIR / "assets",
        ),
    )

    def enter_prologue_scene(name: str) -> str:
        """프롤로그 장면에 들어가기 전 준비. 장면 이름을 그대로 돌려준다."""
        if name == "prologue":
            prologue.start()
        elif name == "servant_guide":
            servant_guide.start()
        return name

    def create_castle_exploration() -> CastleExplorationScene:
        animator.set_state("idle", "right")
        castle_rooms = create_castle_rooms(floor_y=DEFAULT_FLOOR_Y)
        return CastleExplorationScene(
            rooms=castle_rooms,
            animator=animator,
            font=font,
            title_font=title_font,
            theme=assembly.theme,
            sound=assembly.sound,
            settings=settings,
            start_room_id="lobby_a",
            start_x=200.0,
        )

    exploration = create_castle_exploration()
    puzzle_scene = assembly.puzzle_scene
    scene_mode = "title"

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0

        music.set_volume(settings.music_volume)
        if scene_mode == "exploration":
            music.play_for_room(exploration.current_room_id)
        else:
            music.play(scene_mode)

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
                    scene_mode = enter_prologue_scene(PROLOGUE_CHAIN[0])
                elif action == "quit":
                    running = False

            elif scene_mode == "prologue":
                if prologue.handle_event(event):
                    scene_mode = enter_prologue_scene(_next_prologue_scene("prologue"))
                    if scene_mode == "exploration":
                        exploration = create_castle_exploration()

            elif scene_mode == "servant_guide":
                if servant_guide.handle_event(event):
                    scene_mode = enter_prologue_scene(_next_prologue_scene("servant_guide"))
                    if scene_mode == "exploration":
                        exploration = create_castle_exploration()

            elif scene_mode == "snow_prologue":
                if snow_prologue.handle_event(event):
                    scene_mode = enter_prologue_scene(_next_prologue_scene("snow_prologue"))
                    if scene_mode == "exploration":
                        exploration = create_castle_exploration()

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
        elif scene_mode == "prologue":
            if prologue.update(dt):
                scene_mode = enter_prologue_scene(_next_prologue_scene("prologue"))
                if scene_mode == "exploration":
                    exploration = create_castle_exploration()
                    exploration.draw(screen)
                elif scene_mode == "servant_guide":
                    servant_guide.draw(screen)
                else:
                    snow_prologue.draw(screen)
            else:
                prologue.draw(screen)
        elif scene_mode == "servant_guide":
            servant_guide.update(dt)
            if servant_guide.finished:
                scene_mode = enter_prologue_scene(_next_prologue_scene("servant_guide"))
                if scene_mode == "exploration":
                    exploration = create_castle_exploration()
                    exploration.draw(screen)
                else:
                    snow_prologue.draw(screen)
            else:
                servant_guide.draw(screen)
        elif scene_mode == "snow_prologue":
            snow_prologue.update(dt)
            if snow_prologue.finished:
                scene_mode = enter_prologue_scene(_next_prologue_scene("snow_prologue"))
                if scene_mode == "exploration":
                    exploration = create_castle_exploration()
                    exploration.draw(screen)
                else:
                    prologue.draw(screen)
            else:
                snow_prologue.draw(screen)
        elif scene_mode == "exploration":
            exploration.update(dt)
            exploration.draw(screen)
        elif scene_mode == "puzzle":
            if getattr(puzzle_scene, "is_overlay", False):
                exploration.draw(screen)
            puzzle_scene.update(dt)
            puzzle_scene.draw(screen)

        pygame.display.flip()

    pygame.quit()


from ui_screens import apply_ui; apply_ui(globals())

if __name__ == "__main__":
    main()