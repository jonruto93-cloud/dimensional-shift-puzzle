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
    get_room_floor_y,
    load_character_animator,
    load_clue_image,
    load_scroll_ui_assets,
    spawn_at,
)
# [AI: Claude] 시작 - 김병준: BGM 모듈 및 MusicPlayer 연동
from bgm import DEFAULT_VOLUME, MusicPlayer
# [AI] 끝
from early_clues_flow import (
    LORD_NPC_ID,
    OFFICE_GUARD_NPC_ID,
    EarlyClueFlowController,
    build_morant_mercer_dialogue,
    draw_clue_beacon,
    draw_dialogue_box,
    draw_investigation_notebook,
    draw_ledger_puzzle_modal,
    ensure_mercer_npc,
    ensure_office_guard_npc,
    strip_secret_study_doors,
)
from snow_prologue import SnowPrologueScene
from deduction_link_puzzle import DeductionLinkPuzzleScene
from scenes.henry_death import HenryDeathScene
from scenes.prologue_scene import PrologueConfig, PrologueScene
from scenes.banquet_escort import BanquetEscortScene
from scenes.mercer_audience import MercerAudienceScene, PHILIP_AUDIENCE_X
from scenes.midgame_office_transition import MidgameOfficeTransitionScene
from midgame_investigation import MidgameInvestigationController
from ui.dialogue import DEFAULT_CHARS_PER_SEC, TypewriterState, UITheme, draw_speech_box, wrap_text


BASE_DIR = Path(__file__).resolve().parent


@dataclass
class GameSettings:
    fullscreen: bool = START_FULLSCREEN
    # [AI: Claude] 시작 - 김병준: music_volume 설정 및 BGM 연동
    music_volume: float = DEFAULT_VOLUME
    # [AI] 끝


PROLOGUE_CHAIN: tuple[str, ...] = ("henry_death", "prologue", "snow_prologue")


def _next_prologue_scene(current: str) -> str:
    """프롤로그 체인에서 다음 장면."""
    if current not in PROLOGUE_CHAIN:
        return "escort"
    idx = PROLOGUE_CHAIN.index(current)
    return PROLOGUE_CHAIN[idx + 1] if idx + 1 < len(PROLOGUE_CHAIN) else "escort"


def apply_display_mode(fullscreen: bool) -> pygame.Surface:
    if fullscreen:
        return pygame.display.set_mode((WIDTH, HEIGHT), pygame.FULLSCREEN)
    return pygame.display.set_mode((WIDTH, HEIGHT))


# ==============================================================================
# [퍼즐 모듈 인터페이스 계약]
# ==============================================================================
# [AI: Gemini] 시작 - 홍준서: 퍼즐 모듈 인터페이스 계약(PuzzleSceneProtocol) 및 사운드 훅(SoundHooks)
class PuzzleSceneProtocol(Protocol):
    def start(self, trigger: PuzzleTrigger, owned_clues: set[str]) -> None: ...
    def handle_event(self, event: pygame.event.Event) -> PuzzleResult | None: ...
    def update(self, dt: float) -> None: ...
    def draw(self, screen: pygame.Surface) -> None: ...


# ==============================================================================
# [사운드 훅]
# ==============================================================================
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
# [AI] 끝


def get_character_head_anchor(player_rect: pygame.Rect, sprite: pygame.Surface) -> pygame.Rect:
    bbox = sprite.get_bounding_rect()
    if bbox.width > 0 and bbox.height > 0:
        return pygame.Rect(player_rect.x + bbox.x, player_rect.y + bbox.y, bbox.width, bbox.height)
    return player_rect


# ==============================================================================
# [암전 전환 컨트롤러] - 영주 접견 종료 -> 탐색 전환용 페이드 인/아웃
# ==============================================================================
# [AI: Gemini] 시작 - 홍준서: SceneFadeTransition - 씬 전환용 페이드 인/아웃 컨트롤러
class SceneFadeTransition:
    def __init__(
        self,
        fade_out_duration: float = 0.45,
        hold_duration: float = 0.22,
        fade_in_duration: float = 0.45,
    ) -> None:
        self.fade_out_duration = max(0.05, fade_out_duration)
        self.hold_duration = max(0.0, hold_duration)
        self.fade_in_duration = max(0.05, fade_in_duration)

        self.active: bool = False
        self.phase: str = "idle"
        self.alpha: int = 0
        self._timer: float = 0.0
        self._on_midway: Callable[[], None] | None = None
        self._midway_called: bool = False
        self._overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)

    def start(self, on_midway: Callable[[], None]) -> None:
        self.active = True
        self.phase = "fade_out"
        self.alpha = 0
        self._timer = 0.0
        self._on_midway = on_midway
        self._midway_called = False

    def reset(self) -> None:
        self.active = False
        self.phase = "idle"
        self.alpha = 0
        self._timer = 0.0
        self._on_midway = None
        self._midway_called = False

    def update(self, dt: float) -> bool:
        if not self.active:
            return False

        dt = min(dt, 0.05)
        self._timer += dt

        if self.phase == "fade_out":
            ratio = min(1.0, self._timer / self.fade_out_duration)
            self.alpha = int(255 * ratio)
            if ratio >= 1.0:
                self.alpha = 255
                self.phase = "hold"
                self._timer = 0.0
                if not self._midway_called and self._on_midway is not None:
                    self._midway_called = True
                    self._on_midway()
            return False

        if self.phase == "hold":
            self.alpha = 255
            if self._timer >= self.hold_duration:
                self.phase = "fade_in"
                self._timer = 0.0
            return False

        if self.phase == "fade_in":
            ratio = min(1.0, self._timer / self.fade_in_duration)
            self.alpha = int(255 * (1.0 - ratio))
            if ratio >= 1.0:
                self.reset()
                return True
            return False

        return False

    def draw(self, screen: pygame.Surface) -> None:
        if not self.active or self.alpha <= 0:
            return
        self._overlay.fill((0, 0, 0, self.alpha))
        screen.blit(self._overlay, (0, 0))
# [AI] 끝


# ==============================================================================
# [설정 화면] - 전체화면 / 창화면 전환 전용
# ==============================================================================
# [AI: Claude] 시작 - 최지훈/김병준: SettingsScreen, TitleMenuScene - 일시정지/설정 메뉴 UI 및 메인 타이틀 씬 이벤트 컨트롤러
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
        title_surf = self.title_font.render("Re:trace -하얀 성의 가면극-", True, (245, 235, 205))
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
# [성채 탐색 씬]
# ==============================================================================
# [AI] 끝
class CastleExplorationScene:
    def __init__(
        self,
        rooms: dict[str, CastleRoomData],
        animator: CharacterAnimator,
        font: pygame.font.Font,
        title_font: pygame.font.Font,
        theme: UITheme,
        sound: SoundHooks,
        settings: GameSettings,
        early_flow: EarlyClueFlowController | None = None,
        start_room_id: str = "lobby_a",
        start_x: float = 200.0,
    ):
        self.rooms = rooms
        strip_secret_study_doors(self.rooms)
        ensure_office_guard_npc(self.rooms)
        ensure_mercer_npc(self.rooms)

        self.animator = animator
        self.font = font
        self.title_font = title_font
        self.theme = theme
        self.sound = sound
        self.settings = settings
        self.early_flow = early_flow if early_flow is not None else EarlyClueFlowController()

        self.current_room_id = start_room_id
        self.draw_w, self.draw_h = self.animator.get_current_frame().get_size()
        self.x = start_x
        self.y = float(get_room_floor_y(self.current_room, self.x, self.draw_w) - self.draw_h)
        self.camera_x = 0.0
        self._update_camera(snap=True)

        self.active_prop: PropData | None = None
        self.dialogue_index: int | None = None
        self.typewriter = TypewriterState(chars_per_sec=DEFAULT_CHARS_PER_SEC)
        self.collected_clues: set[str] = set()
        self.status_banner: str = ""
        self.unlocked_rooms: set[str] = set()

        self.clue_catalog: dict[str, ClueData] = dict(CASTLE_CLUE_CATALOG)
        self.clue_order: list[str] = []
        self.inventory_open: bool = False
        self.selected_clue_idx: int = 0

        self.paused_settings_open: bool = False
        self.settings_screen = SettingsScreen(font, title_font, settings)

        self._snow_layers: dict[str, WindowSnow | None] = {}
        self._clue_images: dict[str, pygame.Surface | None] = {}
        self._saved_npc_facings: dict[tuple[str, str], str] = {}

    @property
    def current_room(self) -> CastleRoomData:
        r = self.rooms[self.current_room_id]
        r.doors = [d for d in r.doors if not _is_secret_door(d)]
        return r

    def start_free_investigation_monologue(self) -> None:
        self.animator.set_state("idle", "right")
        self.early_flow.start_free_investigation()

    def _window_snow(self) -> WindowSnow | None:
        # [AI: Claude] 시작 - 김병준: 창문 눈 파티클 레이어 생성/캐싱
        rid = self.current_room_id
        if rid not in self._snow_layers:
            self._snow_layers[rid] = create_window_snow(self.current_room)
        return self._snow_layers[rid]
        # [AI] 끝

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
            if _is_secret_door(door):
                continue
            if player_rect.colliderect(door.rect.inflate(24, 12)):
                return door
        return None

    def _find_nearby_prop(self, player_rect: pygame.Rect) -> PropData | None:
        for prop in self.current_room.props:
            if player_rect.colliderect(prop.rect):
                return prop
        return None

    def _find_nearby_office_guard(self):
        for npc in self.current_room.npcs:
            if npc.npc_id == OFFICE_GUARD_NPC_ID and npc.visible:
                if abs((self.x + self.draw_w * 0.5) - (npc.x + 64.0)) <= 130.0:
                    return npc
        return None

    def _restore_npc_facings(self) -> None:
        if not self._saved_npc_facings:
            return
        for (r_id, n_id), orig_f in self._saved_npc_facings.items():
            target_r = self.rooms.get(r_id)
            if target_r is None:
                continue
            for npc in target_r.npcs:
                if npc.npc_id == n_id:
                    npc.facing = orig_f
                    if npc.animator is not None:
                        npc.animator.set_state(npc.anim_state, orig_f)
        self._saved_npc_facings.clear()

    def _apply_face_to_face(self, speaker: str) -> None:
        if speaker == "필립":
            return
        visible_npcs = [n for n in self.current_room.npcs if n.visible]
        target = next((n for n in visible_npcs if n.name == speaker), None)
        if target is None and visible_npcs:
            target = min(visible_npcs, key=lambda n: abs((n.x + 64.0) - (self.x + self.draw_w * 0.5)))
        if target is None:
            return
        key = (self.current_room_id, target.npc_id)
        if key not in self._saved_npc_facings:
            self._saved_npc_facings[key] = target.facing
        p_cx = self.x + self.draw_w * 0.5
        n_cx = target.x + 64.0
        if p_cx <= n_cx:
            target.facing = "left"
            self.animator.set_state("idle", "right")
        else:
            target.facing = "right"
            self.animator.set_state("idle", "left")
        if target.animator is not None:
            target.animator.set_state(target.anim_state, target.facing)

    def _reset_dialogue(self) -> None:
        self.active_prop = None
        self.dialogue_index = None
        self.typewriter.reset()

    def _set_dialogue_line(self, index: int) -> None:
        if self.active_prop is None or not (0 <= index < len(self.active_prop.lines)):
            self._reset_dialogue()
            return
        self.dialogue_index = index
        self.typewriter.set_text(self.active_prop.lines[index].text, reveal_first_char=True)

    def _advance_active_dialogue(self) -> PuzzleTrigger | None:
        if self.dialogue_index is None or self.active_prop is None:
            return None
        if not self.typewriter.is_done:
            self.typewriter.finish_now()
            return None
        if self.dialogue_index + 1 < len(self.active_prop.lines):
            self._set_dialogue_line(self.dialogue_index + 1)
            self.sound.on_dialogue_next()
            return None

        trigger = self.active_prop.puzzle_trigger
        self._reset_dialogue()
        if trigger is not None:
            self.sound.on_puzzle_enter(trigger.puzzle_id)
            return trigger
        return None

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
            self.y = float(get_room_floor_y(target_room, self.x, self.draw_w) - self.draw_h)
            self._update_camera(snap=True)
            self.animator.set_state("idle")
            self._reset_dialogue()
            self._restore_npc_facings()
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

        if self.early_flow.is_transitioning_to_black:
            return None

        if self.early_flow.is_puzzle_open:
            result = self.early_flow.handle_puzzle_event(event, current_px=self.x)
            if result is not None and result.cleared:
                for cid in result.unlocked_clues:
                    self._register_clue(cid, found_at=self.current_room.name)
                self.status_banner = "단서 조합 완료! [악덕 귀족 소문 장부]를 획득했습니다."
            return None

        if event.type != pygame.KEYDOWN:
            return None

        if self.early_flow.is_speaking:
            if event.key in (pygame.K_e, pygame.K_SPACE, pygame.K_RETURN):
                still = self.early_flow.advance_dialogue()
                if not still:
                    self._restore_npc_facings()
                    self.early_flow.on_dialogue_finished(current_px=self.x)
                    if self.early_flow.office_unlocked_by_guard and not self.early_flow.guard_gone:
                        self.early_flow.guard_exiting = True
                    if (
                        self.early_flow.mercer_arrived
                        and not self.early_flow.mercer_dialogue_done
                        and not self.early_flow.is_speaking
                    ):
                        self.early_flow.start_dialogue(build_morant_mercer_dialogue())
                self.sound.on_dialogue_next()
            return None

        if event.key == pygame.K_i and self.dialogue_index is None:
            self.early_flow.notebook.toggle()
            self.inventory_open = self.early_flow.notebook.is_open
            return None

        if self.early_flow.notebook.is_open or self.inventory_open:
            if event.key == pygame.K_ESCAPE:
                self.early_flow.notebook.is_open = False
                self.inventory_open = False
            elif event.key in (pygame.K_UP, pygame.K_w):
                self.early_flow.notebook.move_selection(-1)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.early_flow.notebook.move_selection(1)
            return None

        player_rect = self._player_rect()
        near_door = self._find_nearby_door(player_rect)
        near_prop = self._find_nearby_prop(player_rect)
        near_clue = self.early_flow.find_nearby_clue(self.current_room_id, self.x, self.draw_w)
        near_guard = self._find_nearby_office_guard()

        if event.key in (pygame.K_UP, pygame.K_w) and near_door is not None and self.dialogue_index is None:
            if self.current_room_id == "hall_e1" and near_door.target_room_id == "office_a":
                if not self.early_flow.has_all_prereqs() or not self.early_flow.guard_gone:
                    self.early_flow.talk_to_office_guard(block_only=True)
                    return None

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
                self.y = float(get_room_floor_y(target_room, self.x, self.draw_w) - self.draw_h)
                self._update_camera(snap=True)
                self.animator.set_state("idle")
                self._reset_dialogue()
                self._restore_npc_facings()
                self.sound.on_door_enter()
            return None

        if self.dialogue_index is not None and event.key in (pygame.K_SPACE, pygame.K_RETURN):
            return self._advance_active_dialogue()

        if event.key == pygame.K_e:
            if near_clue is not None:
                collected, msg = self.early_flow.try_collect_clue(near_clue.clue_id, current_px=self.x)
                if collected:
                    self._register_clue(near_clue.clue_id, found_at=self.current_room.name)
                    self.sound.on_interact_start()
                self.status_banner = msg
                return None

            if near_guard is not None:
                self.early_flow.talk_to_office_guard(block_only=False)
                self.sound.on_interact_start()
                return None

            if self.dialogue_index is None and near_prop is not None:
                self.active_prop = near_prop
                self._set_dialogue_line(0)
                self.sound.on_interact_start()

                if near_prop.clue_id and self._register_clue(near_prop.clue_id, found_at=self.current_room.name):
                    clue_title = self.clue_catalog[near_prop.clue_id].title
                    self.status_banner = f"단서 수집: {clue_title} (I키로 확인)"
                return None

            if self.dialogue_index is not None and self.active_prop is not None:
                return self._advance_active_dialogue()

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

        self.early_flow.update(dt)

        snow = self._window_snow()
        if snow is not None:
            snow.update(dt)

        hall_e1 = self.rooms.get("hall_e1")
        if hall_e1 is not None and self.early_flow.guard_exiting and not self.early_flow.guard_gone:
            guard_npc = next((n for n in hall_e1.npcs if n.npc_id == OFFICE_GUARD_NPC_ID), None)
            if guard_npc is not None:
                guard_npc.facing = "right"
                guard_npc.anim_state = "walk"
                if guard_npc.animator is not None:
                    guard_npc.animator.set_state("walk", "right")
                guard_npc.x += MOVE_SPEED * 0.9 * dt
                if guard_npc.x > WIDTH + 80.0:
                    guard_npc.visible = False
                    guard_npc.anim_state = "idle"
                    self.early_flow.guard_exiting = False
                    self.early_flow.guard_gone = True
                    self.status_banner = "남자 하인이 자리를 비웠습니다. 집무실로 들어가세요!"

        office_a = self.rooms.get("office_a")
        if office_a is not None:
            mercer_npc = next((n for n in office_a.npcs if n.npc_id == LORD_NPC_ID), None)
            if self.early_flow.mercer_entering and mercer_npc is not None:
                mercer_npc.visible = True
                mercer_npc.facing = "right"
                mercer_npc.anim_state = "walk"
                if mercer_npc.animator is not None:
                    mercer_npc.animator.set_state("walk", "right")
                target_mercer_x = 260.0
                if mercer_npc.x < target_mercer_x:
                    mercer_npc.x = min(target_mercer_x, mercer_npc.x + MOVE_SPEED * 0.85 * dt)
                else:
                    mercer_npc.anim_state = "idle"
                    if mercer_npc.animator is not None:
                        mercer_npc.animator.set_state("idle", "right")
                    self.early_flow.mercer_entering = False
                    self.early_flow.mercer_arrived = True
                    if self.current_room_id == "office_a" and not self.early_flow.is_speaking:
                        self.early_flow.start_dialogue(build_morant_mercer_dialogue())

        for npc in self.current_room.npcs:
            if npc.visible and npc.animator is not None:
                npc.animator.set_state(npc.anim_state, npc.facing)
                npc.animator.update(dt)

        if self.early_flow.notebook.is_open or self.inventory_open:
            self.animator.set_state("idle")
            self.animator.update(dt)
            return

        if self.early_flow.is_speaking:
            step = self.early_flow.current_step()
            if step is not None:
                self._apply_face_to_face(step.speaker)
            self.animator.set_state("idle")
            self.animator.update(dt)
            return

        if self.early_flow.is_puzzle_open or self.early_flow.mercer_entering or self.early_flow.is_transitioning_to_black:
            self.animator.set_state("idle")
            self.animator.update(dt)
            return

        self._restore_npc_facings()

        player_rect = self._player_rect()
        near_prop = self._find_nearby_prop(player_rect)
        if self.dialogue_index is not None and (self.active_prop is None or near_prop is not self.active_prop):
            self._reset_dialogue()

        if self.dialogue_index is not None:
            self.typewriter.update(dt)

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
        self.y = float(get_room_floor_y(room, self.x, self.draw_w) - self.draw_h)
        self._update_camera(snap=False)
        self.animator.update(dt)

        self.early_flow.notify_player_moved(self.x)

    def draw(self, screen: pygame.Surface) -> None:
        room = self.current_room
        cam_x = int(self.camera_x)
        t_sec = pygame.time.get_ticks() / 1000.0
        player_rect = self._player_rect()
        near_door = self._find_nearby_door(player_rect)
        near_prop = self._find_nearby_prop(player_rect)
        near_clue = self.early_flow.find_nearby_clue(self.current_room_id, self.x, self.draw_w)

        if room.bg_image is not None:
            screen.blit(room.bg_image, (-cam_x, 0))
        else:
            screen.fill(room.bg_color)
            pygame.draw.line(screen, (150, 155, 175), (0, room.floor_y), (WIDTH, room.floor_y), 3)

        snow = self._window_snow()
        if snow is not None:
            snow.draw(screen, cam_x, "far")

        for door in room.doors:
            if _is_secret_door(door):
                continue
            screen_door = door.rect.move(-cam_x, 0)
            if screen_door.right < -50 or screen_door.left > WIDTH + 50:
                continue

            is_near = near_door is not None and near_door.door_id == door.door_id

            # [AI: Claude] 시작 - 김병준: door.visible 조건부 문 상자 그리기
            if door.visible:
                fill_color = (118, 96, 128) if door.locked else (245, 245, 250)
                border_color = (255, 195, 110) if (door.locked and is_near) else ((255, 220, 90) if is_near else (120, 125, 140))
                pygame.draw.rect(screen, fill_color, screen_door)
                pygame.draw.rect(screen, border_color, screen_door, 3)
            # [AI] 끝

            if (
                is_near
                and self.dialogue_index is None
                and not self.early_flow.is_speaking
                and not self.inventory_open
                and not self.early_flow.notebook.is_open
                and not self.paused_settings_open
            ):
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
                # [AI: Claude] 시작 - 김병준: 조사 오브젝트 아이콘·외곽선 그리기
                icon_rect = prop.icon.get_rect(midbottom=screen_prop.midbottom)
                if is_near and prop.icon_outline is not None:
                    screen.blit(prop.icon_outline, prop.icon_outline.get_rect(center=icon_rect.center))
                screen.blit(prop.icon, icon_rect)
                prompt_anchor = icon_rect
                # [AI] 끝
            else:
                pygame.draw.rect(screen, (55, 205, 115), screen_prop)
                pygame.draw.rect(screen, (190, 255, 210) if is_near else (25, 110, 60), screen_prop, 3)
                prompt_anchor = screen_prop

            if (
                is_near
                and self.dialogue_index is None
                and not self.early_flow.is_speaking
                and not self.inventory_open
                and not self.early_flow.notebook.is_open
                and not self.paused_settings_open
            ):
                prop_prompt = self.font.render(prop.prompt, True, (195, 255, 215))
                px = prompt_anchor.centerx - prop_prompt.get_width() // 2
                py = prompt_anchor.top - 30
                screen.blit(prop_prompt, (px, py))

        for clue in self.early_flow.active_clues_in_room(self.current_room_id):
            c_floor_y = int(room.floor_y_at(clue.x))
            is_locked = clue.requires_prereqs and not self.early_flow.can_obtain_ledger()
            is_puzzle_ready = (
                clue.requires_prereqs
                and self.early_flow.can_obtain_ledger()
                and clue.puzzle_trigger is not None
                and not self.early_flow.ledger_puzzle.solved
            )
            draw_clue_beacon(
                screen=screen,
                small_font=self.font,
                clue=clue,
                screen_x=int(clue.x) - cam_x,
                floor_y=c_floor_y,
                time_sec=t_sec,
                nearby=(near_clue is clue and not self.early_flow.is_speaking),
                locked_hint=is_locked,
                puzzle_ready=is_puzzle_ready,
            )

        if not self.early_flow.is_speaking:
            if room.exit_left and cam_x <= 60:
                hint = self.font.render("← 좌측 통로로 이동", True, (200, 220, 255))
                screen.blit(hint, (20, room.floor_y - 60))
            if room.exit_right and cam_x >= room.world_w - WIDTH - 60:
                hint = self.font.render("우측 통로로 이동 →", True, (200, 220, 255))
                screen.blit(hint, (WIDTH - hint.get_width() - 20, room.floor_y - 60))

        for npc in room.npcs:
            if npc.visible and npc.animator is not None:
                n_frame = npc.animator.get_current_frame()
                n_floor_y = room.floor_y_at(npc.x + n_frame.get_width() * 0.5)
                n_draw_y = int(n_floor_y - n_frame.get_height())
                screen.blit(n_frame, (int(npc.x) - cam_x, n_draw_y))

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
                    typewriter=self.typewriter,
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
                    typewriter=self.typewriter,
                )

        if self.early_flow.is_speaking:
            screen_player_rect = pygame.Rect(screen_player_x, screen_player_y, self.draw_w, self.draw_h)
            draw_dialogue_box(
                screen,
                self.font,
                self.font,
                self.early_flow,
                room=room,
                player_rect=screen_player_rect,
            )

        hud_panel = pygame.Surface((WIDTH, 76), pygame.SRCALPHA)
        hud_panel.fill((12, 14, 22, 165))
        screen.blit(hud_panel, (0, 0))

        done, total = self.early_flow.collected_prereq_count()
        info_text = self.font.render(
            f"{room.name} (초기단서 {done}/{total} · 수첩 {len(self.early_flow.notebook.entries)}개) | 이동: ←/→ | 문: W/↑ | 조사: E | 수첩: I | 설정: ESC",
            True,
            self.theme.hud_text_color,
        )
        screen.blit(info_text, (20, 14))

        if self.status_banner and not self.early_flow.is_transitioning_to_black:
            banner_surf = self.font.render(self.status_banner, True, (175, 235, 255))
            screen.blit(banner_surf, (20, 44))

        draw_ledger_puzzle_modal(screen, self.font, self.font, self.early_flow)
        if self.early_flow.notebook.is_open:
            draw_investigation_notebook(screen, self.font, self.font, self.early_flow, self.rooms)
        elif self.inventory_open:
            self._draw_clue_inventory(screen)

        if self.paused_settings_open:
            self.settings_screen.draw(screen)

        self.early_flow.draw_blackout_overlay(screen)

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
        for line in wrap_text(f"내용: {selected_clue.summary}", self.font, detail_box.width - 40):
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
        # [AI: Claude] 시작 - 김병준: 단서 상세 그림 로딩 및 캐싱
        image_file = getattr(clue, "image_file", "")
        if not image_file:
            return None
        if clue.clue_id not in self._clue_images:
            self._clue_images[clue.clue_id] = load_clue_image(image_file)
        return self._clue_images[clue.clue_id]
        # [AI] 끝


def _is_secret_door(door) -> bool:
    d_id = str(getattr(door, "door_id", "") or "").lower()
    target_id = str(getattr(door, "target_room_id", "") or "").lower()
    label = str(getattr(door, "label", "") or "")
    locked_label = str(getattr(door, "locked_label", "") or "")
    combined = f"{label} {locked_label}"
    return "secret" in d_id or "secret" in target_id or "비밀" in combined or "서재" in combined


# ==============================================================================
# [조원 모듈 조립 지점]
# ==============================================================================
# [AI: Gemini] 시작 - 홍준서: GameAssembly, assemble_game() - 조원 모듈 조립 및 의존성 주입 인터페이스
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
# [AI] 끝


# ==============================================================================
# [메인 진입점]
# ==============================================================================
def main(assembly_builder: Callable[[pygame.font.Font], GameAssembly] = assemble_game) -> None:
    pygame.init()
    settings = GameSettings(fullscreen=START_FULLSCREEN)
    screen = apply_display_mode(settings.fullscreen)
    pygame.display.set_caption("Re:trace -하얀 성의 가면극-")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("malgungothic", 20)
    title_font = pygame.font.SysFont("malgungothic", 42, bold=True)

    def toggle_fullscreen() -> None:
        nonlocal screen
        settings.fullscreen = not settings.fullscreen
        screen = apply_display_mode(settings.fullscreen)

    # [AI: Claude] 시작 - 김병준: MusicPlayer 생성 및 재생 로직
    music = MusicPlayer(volume=settings.music_volume)
    # [AI] 끝

    animator = load_character_animator(
        character_name="philip",
        char_dir=CHARACTER_DIR,
        scale=SCALE,
    )
    # [AI: Gemini] 시작 - 홍준서: 씬 인스턴스 생성 및 모듈 조립
    assembly = assembly_builder(font)

    title_menu = TitleMenuScene(
        font=font,
        title_font=title_font,
        animator=animator,
    )

    henry_death = HenryDeathScene(
        font=font,
        title_font=title_font,
        speech_box_fn=draw_speech_box,
    )
    snow_prologue = SnowPrologueScene(
        font=font,
        title_font=title_font,
        animator=animator,
        scroll_ui=load_scroll_ui_assets(),
        speech_box_fn=draw_speech_box,
        act1_on_finish=True,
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
    escort_scene = BanquetEscortScene(
        font=font,
        title_font=title_font,
        animator=animator,
        rooms=create_castle_rooms(floor_y=DEFAULT_FLOOR_Y),
    )
    mercer_audience_scene = MercerAudienceScene(
        font=font,
        title_font=title_font,
        animator=animator,
        rooms=create_castle_rooms(floor_y=DEFAULT_FLOOR_Y),
        theme=assembly.theme,
    )
    midgame_transition_scene = MidgameOfficeTransitionScene(
        font=font,
        title_font=title_font,
        animator=animator,
        rooms=create_castle_rooms(floor_y=DEFAULT_FLOOR_Y),
        theme=assembly.theme,
        small_font=font,
    )
    midgame_investigation: MidgameInvestigationController | None = None
    midgame_demo_finished = False
    fade_transition = SceneFadeTransition(
        fade_out_duration=0.45,
        hold_duration=0.22,
        fade_in_duration=0.45,
    )

    prologue_settings = SettingsScreen(
        font=font,
        title_font=title_font,
        settings=settings,
    )
    prologue_paused = False
    # [AI] 끝

    # [AI: Gemini] 시작 - 홍준서: 프롤로그/탐색/퍼즐/2차 수사 간 씬 전환 및 이벤트 라우팅 통합
    def enter_prologue_scene(name: str) -> str:
        nonlocal prologue_paused
        prologue_paused = False
        if name == "henry_death":
            henry_death.start()
        elif name == "prologue":
            prologue.start()
        elif name == "snow_prologue":
            snow_prologue.start()
        return name

    def handle_after_mercer_blackout() -> None:
        nonlocal scene_mode, prologue_paused
        prologue_paused = False
        midgame_transition_scene.start()
        scene_mode = "midgame_transition"

    early_flow = EarlyClueFlowController(on_next_scene=handle_after_mercer_blackout)

    def create_castle_exploration(
        start_room_id: str = "lobby_a",
        start_x: float = 200.0,
    ) -> CastleExplorationScene:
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
            early_flow=early_flow,
            start_room_id=start_room_id,
            start_x=start_x,
        )

    exploration = create_castle_exploration()
    puzzle_scene = assembly.puzzle_scene
    scene_mode = "title"

    def switch_to_hall_x_exploration() -> None:
        nonlocal exploration, scene_mode
        hall_x_room = mercer_audience_scene.rooms.get("hall_x")
        hall_x_world_w = float(hall_x_room.world_w) if hall_x_room is not None else float(WIDTH)
        spawn_x = max(260.0, min(hall_x_world_w - 220.0, hall_x_world_w * 0.45))
        exploration = create_castle_exploration(start_room_id="hall_x", start_x=spawn_x)
        exploration.start_free_investigation_monologue()
        scene_mode = "exploration"

    def enter_midgame_investigation() -> None:
        nonlocal midgame_investigation, midgame_demo_finished, prologue_paused, scene_mode
        animator.set_state("idle", "right")
        prologue_paused = False
        midgame_demo_finished = False
        midgame_investigation = MidgameInvestigationController.from_early_flow(
            early_flow=early_flow,
            font=font,
            small_font=font,
            animator=animator,
            rooms=create_castle_rooms(floor_y=DEFAULT_FLOOR_Y),
            start_room_id=midgame_transition_scene.current_room_id,
            start_x=midgame_transition_scene._actor_pos("philip"),
            play_opening_monologue=True,
        )
        scene_mode = "midgame_investigation"
    # [AI] 끝

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0

        # [AI: Claude] 시작 - 김병준: 씬·방별 BGM 볼륨 및 트랙 재생 연동
        music.set_volume(settings.music_volume)
        if scene_mode == "exploration":
            music.play_for_room(exploration.current_room_id)
        elif scene_mode == "midgame_transition":
            music.play_for_room(midgame_transition_scene.current_room_id)
        elif scene_mode == "midgame_investigation" and midgame_investigation is not None:
            music.play_for_room(midgame_investigation.current_room_id)
        else:
            music.play(scene_mode if scene_mode != "next_scene" else "exploration")
        # [AI] 끝

        # [AI: Gemini] 시작 - 홍준서: 전역 이벤트 및 씬별 이벤트 라우팅 통합
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                continue

            if event.type == pygame.USEREVENT and getattr(event, "action", "") == "demo_return_title":
                midgame_demo_finished = False
                midgame_investigation = None
                prologue_paused = False
                fade_transition.reset()
                scene_mode = "title"
                continue

            if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
                toggle_fullscreen()
                continue

            if fade_transition.active:
                continue

            if scene_mode in ("henry_death", "prologue", "snow_prologue", "midgame_transition"):
                if prologue_paused:
                    action = prologue_settings.handle_event(event, toggle_fullscreen)
                    if action == "resume":
                        prologue_paused = False
                    elif action == "quit":
                        running = False
                    continue

                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_TAB:
                        continue
                    if event.key == pygame.K_ESCAPE:
                        prologue_paused = True
                        prologue_settings.selected_idx = 0
                        continue

            if scene_mode == "title":
                action = title_menu.handle_event(event)
                if action == "start":
                    scene_mode = enter_prologue_scene(PROLOGUE_CHAIN[0])
                elif action == "quit":
                    running = False

            elif scene_mode == "henry_death":
                if henry_death.handle_event(event):
                    next_scene = _next_prologue_scene("henry_death")
                    if next_scene == "escort":
                        escort_scene.start()
                        scene_mode = "escort"
                    else:
                        scene_mode = enter_prologue_scene(next_scene)

            elif scene_mode == "prologue":
                if prologue.handle_event(event):
                    next_scene = _next_prologue_scene("prologue")
                    if next_scene == "escort":
                        escort_scene.start()
                        scene_mode = "escort"
                    else:
                        scene_mode = enter_prologue_scene(next_scene)

            elif scene_mode == "snow_prologue":
                snow_prologue.handle_event(event)
                if snow_prologue.finished:
                    escort_scene.start()
                    scene_mode = "escort"

            elif scene_mode == "escort":
                escort_scene.handle_event(event)

            elif scene_mode == "mercer_audience":
                mercer_audience_scene.handle_event(event)

            elif scene_mode == "midgame_transition":
                midgame_transition_scene.handle_event(event)

            elif scene_mode == "midgame_investigation" and midgame_investigation is not None:
                if prologue_paused:
                    action = prologue_settings.handle_event(event, toggle_fullscreen)
                    if action == "resume":
                        prologue_paused = False
                    elif action == "quit":
                        running = False
                    continue

                if midgame_investigation.demo_end_shown:
                    midgame_investigation.handle_event(event)
                    continue

                modal_open = (
                    midgame_investigation.letterbox_overlay.is_open
                    or midgame_investigation.puzzle.is_open
                    or midgame_investigation.notebook_open
                )
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE and not modal_open:
                    prologue_paused = True
                    prologue_settings.selected_idx = 0
                else:
                    midgame_investigation.handle_event(event)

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
        # [AI] 끝

        # [AI: Gemini] 시작 - 홍준서: 프롤로그/탐색/퍼즐/2차 수사 간 씬 전환 및 이벤트 라우팅 통합 (업데이트/드로우 단계)
        if scene_mode == "title":
            title_menu.update(dt)
            title_menu.draw(screen)
        elif scene_mode == "henry_death":
            if not prologue_paused:
                if henry_death.update(dt):
                    next_scene = _next_prologue_scene("henry_death")
                    if next_scene == "escort":
                        escort_scene.start()
                        scene_mode = "escort"
                        escort_scene.draw(screen)
                    else:
                        scene_mode = enter_prologue_scene(next_scene)
                        prologue.draw(screen)
                else:
                    henry_death.draw(screen)
            else:
                henry_death.draw(screen)
                prologue_settings.draw(screen)
        elif scene_mode == "prologue":
            if not prologue_paused:
                if prologue.update(dt):
                    next_scene = _next_prologue_scene("prologue")
                    if next_scene == "escort":
                        escort_scene.start()
                        scene_mode = "escort"
                        escort_scene.draw(screen)
                    else:
                        scene_mode = enter_prologue_scene(next_scene)
                        snow_prologue.draw(screen)
                else:
                    prologue.draw(screen)
            else:
                prologue.draw(screen)
                prologue_settings.draw(screen)
        elif scene_mode == "snow_prologue":
            if not prologue_paused:
                snow_prologue.update(dt)
                if snow_prologue.finished:
                    escort_scene.start()
                    scene_mode = "escort"
                    escort_scene.draw(screen)
                else:
                    snow_prologue.draw(screen)
            else:
                snow_prologue.draw(screen)
                prologue_settings.draw(screen)
        elif scene_mode == "escort":
            if escort_scene.update(dt):
                mercer_audience_scene.start(start_x=PHILIP_AUDIENCE_X)
                scene_mode = "mercer_audience"
                mercer_audience_scene.draw(screen)
            else:
                escort_scene.draw(screen)
        elif scene_mode == "mercer_audience":
            if fade_transition.active:
                fade_transition.update(dt)
                mercer_audience_scene.draw(screen)
                fade_transition.draw(screen)
            elif mercer_audience_scene.update(dt):
                fade_transition.start(switch_to_hall_x_exploration)
                mercer_audience_scene.draw(screen)
                fade_transition.draw(screen)
            else:
                mercer_audience_scene.draw(screen)
        elif scene_mode == "midgame_transition":
            if fade_transition.active:
                fade_transition.update(dt)
                midgame_transition_scene.draw(screen)
                fade_transition.draw(screen)
            elif not prologue_paused:
                if midgame_transition_scene.update(dt):
                    fade_transition.start(enter_midgame_investigation)
                    midgame_transition_scene.draw(screen)
                    fade_transition.draw(screen)
                else:
                    midgame_transition_scene.draw(screen)
            else:
                midgame_transition_scene.draw(screen)
                prologue_settings.draw(screen)
        elif scene_mode == "midgame_investigation" and midgame_investigation is not None:
            if not prologue_paused:
                if not midgame_demo_finished and midgame_investigation.update(dt):
                    midgame_demo_finished = True
                midgame_investigation.draw(screen)
                if fade_transition.active:
                    fade_transition.update(dt)
                    fade_transition.draw(screen)
            else:
                midgame_investigation.draw(screen)
                prologue_settings.draw(screen)
        elif scene_mode == "exploration":
            if fade_transition.active:
                fade_transition.update(dt)
                exploration.draw(screen)
                fade_transition.draw(screen)
            else:
                exploration.update(dt)
                exploration.draw(screen)
        elif scene_mode == "puzzle":
            if getattr(puzzle_scene, "is_overlay", False):
                exploration.draw(screen)
            puzzle_scene.update(dt)
            puzzle_scene.draw(screen)
        elif scene_mode == "next_scene":
            screen.fill((0, 0, 0))
        # [AI] 끝

        pygame.display.flip()

    pygame.quit()


# [AI: Claude] 시작 - 최지훈: apply_ui()를 통한 탐험/중반 수사/프롤로그 일시정지 및 단서 수첩 오버레이 패치
from ui_screens import apply_ui
apply_ui(globals())
# [AI] 끝

if __name__ == "__main__":
    main()