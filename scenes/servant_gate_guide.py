from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
import math
from pathlib import Path
import random
import pygame

from castle_map_data import (
    CHARACTER_DIR,
    DEFAULT_FLOOR_Y,
    HEIGHT,
    MOVE_SPEED,
    RUN_SPEED,
    SCALE,
    WIDTH,
    CastleRoomData,
    CharacterAnimator,
    WindowSnow,
    create_castle_rooms,
    create_window_snow,
    load_character_animator,
)
from ui.dialogue import TypewriterState, UITheme, draw_speech_box


# [AI: Gemini] 시작 - 홍준서: ServantGuideScene - 성문 하인 안내 씬 컨트롤러 및 설원 배경 이동/대사 라우터
class GuideArea(Enum):
    APPROACH_ROAD = auto()  # 성 앞 길
    GARDEN = auto()         # 정원
    MAIN_GATE = auto()      # 성 정문


@dataclass(frozen=True)
class GuideLine:
    area: GuideArea
    speaker_key: str        # "philip" | "servant" | "guard_left" | "guard_right"
    speaker_label: str      # "필립" | "하인" | "경비병"
    text: str
    servant_exit_left_after: bool = False
    requires_reach_guard: bool = False
    enter_castle_after: bool = False


GATE_GUIDE_LINES: tuple[GuideLine, ...] = (
    # [성 앞 길]
    GuideLine(GuideArea.APPROACH_ROAD, "philip", "필립", "이틀이나 걸렸군.. 이 정도의 폭설은 처음인걸"),
    GuideLine(GuideArea.APPROACH_ROAD, "servant", "하인", "유례없는 폭설에 다리가 끊겨 이 영지는 완전히 고립되었습니다."),
    GuideLine(GuideArea.APPROACH_ROAD, "philip", "필립", "흠.. 그렇다면 이 성에서 아무도 나가지 못했겠군"),
    GuideLine(GuideArea.APPROACH_ROAD, "servant", "하인", "그것은 저택의 사람에게 물어보시면 자세하게 알 수 있을 겁니다."),
    GuideLine(GuideArea.APPROACH_ROAD, "servant", "하인", "이쪽으로 오시죠 안내하겠습니다."),
    # [정원]
    GuideLine(GuideArea.GARDEN, "philip", "필립", "살인 사건이라고 했지 누가 죽었다고 하던가?"),
    GuideLine(GuideArea.GARDEN, "servant", "하인", "헨리 마크로프트 자작님이십니다."),
    GuideLine(GuideArea.GARDEN, "philip", "필립", "뭐 특별한 게 있는 귀족이었나?"),
    GuideLine(GuideArea.GARDEN, "servant", "하인", "평판이 굉장히 안 좋았습니다, 영민을 수탈하는 악덕귀족이었다는군요"),
    GuideLine(GuideArea.GARDEN, "philip", "필립", "그렇군.. 죽이고 싶은 사람이 많았겠어"),
    GuideLine(GuideArea.GARDEN, "servant", "하인", "곧 정문 앞입니다."),
    # [성 정문]
    GuideLine(GuideArea.MAIN_GATE, "servant", "하인", "저는 여기까지 안내하도록 하겠습니다."),
    GuideLine(GuideArea.MAIN_GATE, "servant", "하인", "부디 진상을 밝혀주시길 바랍니다."),
    GuideLine(GuideArea.MAIN_GATE, "philip", "필립", "수고했네, 걱정하지말게"),
    GuideLine(
        GuideArea.MAIN_GATE,
        "philip",
        "필립",
        "난 의뢰를 해결 못한 적이 없거든",
        servant_exit_left_after=True,
    ),
    # [하인 퇴장 후 이동 -> 왼쪽 경비병 앞에 도달해 멈춘 뒤 대화 -> 성 내부 전환]
    GuideLine(
        GuideArea.MAIN_GATE,
        "guard_left",
        "경비병",
        "필립경이십니까, 소식은 전달받았습니다.",
        requires_reach_guard=True,
    ),
    GuideLine(GuideArea.MAIN_GATE, "philip", "필립", "그래 내가 필립일세"),
    GuideLine(GuideArea.MAIN_GATE, "guard_left", "경비병", "제가 영주님께 안내해드리겠습니다"),
    GuideLine(
        GuideArea.MAIN_GATE,
        "guard_left",
        "경비병",
        "이쪽으로 따라오시죠",
        enter_castle_after=True,
    ),
)


AREA_ORDER: tuple[GuideArea, ...] = (
    GuideArea.APPROACH_ROAD,
    GuideArea.GARDEN,
    GuideArea.MAIN_GATE,
)


@dataclass
class _GuideSnow:
    x: float
    y: float
    speed_y: float
    drift_amp: float
    drift_freq: float
    phase: float
    radius: int
    alpha: int


@dataclass
class ServantGuideConfig:
    width: int = WIDTH
    height: int = HEIGHT
    floor_y: int = DEFAULT_FLOOR_Y
    world_w: int = 2200
    follow_distance: float = 145.0
    deadzone: float = 24.0
    servant_walk_speed: float = MOVE_SPEED
    servant_run_speed: float = RUN_SPEED
    servant_exit_speed: float = 145.0
    guard_scale: float = 0.95
    gate_door_x: float = 1280.0
    gate_guard_offset_x: float = 155.0
    guard_stop_reach_x: float = 990.0
    gate_x: float = 1860.0
    arrival_radius: float = 70.0
    transition_stop_x_list: tuple[float, ...] = field(default_factory=tuple)
    call_line: str = "빨리 가셔야합니다!!"
    snow_count: int = 120
    asset_dir: Path = Path(__file__).resolve().parent.parent / "assets"


def _find_castle_front_room(floor_y: int) -> CastleRoomData | None:
    rooms = create_castle_rooms(floor_y=floor_y)
    for room in rooms.values():
        if "성 앞 길" in room.name or "front" in room.room_id.lower() or "gate" in room.room_id.lower():
            return room
    return rooms.get("lobby_a")


class ServantGuideScene:
    """성 앞 길 -> 정원 -> 성 정문 흐름으로 대사와 이동을 진행하고, 정문 경비병 대화 후 성 내부로 전환한다."""

    AREA_LABELS = {
        GuideArea.APPROACH_ROAD: "성 앞 길",
        GuideArea.GARDEN: "정원",
        GuideArea.MAIN_GATE: "성 정문",
    }

    def __init__(
        self,
        player_animator: CharacterAnimator,
        font: pygame.font.Font,
        config: ServantGuideConfig | None = None,
    ):
        self.player_animator = player_animator
        self.font = font
        self.config = config or ServantGuideConfig()

        self.servant_animator = load_character_animator(
            character_name="male_servant",
            char_dir=CHARACTER_DIR,
            scale=SCALE,
        )
        self.guard_animator = self._load_guard_animator()

        self.draw_w, self.draw_h = self.player_animator.get_current_frame().get_size()
        self.room_data = _find_castle_front_room(self.config.floor_y)
        self.world_w = self.room_data.world_w if self.room_data is not None else self.config.world_w
        self.floor_y = self.room_data.floor_y if self.room_data is not None else self.config.floor_y
        self.bg_image = self.room_data.bg_image if self.room_data is not None else self._load_fallback_bg()
        self.area_backgrounds = self._load_area_backgrounds()
        self.window_snow: WindowSnow | None = create_window_snow(self.room_data) if self.room_data is not None else None

        self.typewriter = TypewriterState()
        self._fade_surf = pygame.Surface((self.config.width, self.config.height))
        self._fade_surf.fill((0, 0, 0))

        self._rng = random.Random(2026)
        self.snow_particles: list[_GuideSnow] = [
            _GuideSnow(
                x=self._rng.uniform(0.0, float(self.world_w)),
                y=self._rng.uniform(0.0, float(self.config.height)),
                speed_y=self._rng.uniform(110.0, 250.0),
                drift_amp=self._rng.uniform(25.0, 75.0),
                drift_freq=self._rng.uniform(1.2, 2.8),
                phase=self._rng.uniform(0.0, math.tau),
                radius=self._rng.choice([2, 2, 3, 4]),
                alpha=self._rng.randint(145, 235),
            )
            for _ in range(self.config.snow_count)
        ]

        self.finished: bool = False
        self.area: GuideArea = GuideArea.APPROACH_ROAD
        self.line_idx: int = 0
        self.dialogue_active: bool = True
        self.can_move_to_next_area: bool = False
        self.waiting_for_guard_approach: bool = False
        self.locked_at_guard: bool = False

        self.camera_x: float = 0.0
        self.player_x: float = 140.0
        self.servant_x: float = 285.0
        self.servant_visible: bool = True

        gw, _ = self.guard_size()
        door_center = min(float(self.world_w - 260), max(540.0, self.config.gate_door_x))
        self.guard_left_x: float = door_center - self.config.gate_guard_offset_x - gw * 0.5
        self.guard_right_x: float = door_center + self.config.gate_guard_offset_x - gw * 0.5

        self.servant_exiting_left: bool = False
        self.enter_castle_pending: bool = False

        self.fade_phase: str | None = None  # None | "out" | "in"
        self.fade_alpha: float = 0.0
        self.pending_area: GuideArea | None = None

        self.start()

    def guard_size(self) -> tuple[int, int]:
        w = max(24, int(self.draw_w * self.config.guard_scale))
        h = max(24, int(self.draw_h * self.config.guard_scale))
        return w, h

    def _load_guard_animator(self) -> CharacterAnimator | None:
        for name in ("guard", "soldier", "castle_guard"):
            p = CHARACTER_DIR / f"{name}_idle.png"
            if p.exists():
                try:
                    return load_character_animator(
                        character_name=name,
                        char_dir=CHARACTER_DIR,
                        scale=SCALE * self.config.guard_scale,
                    )
                except Exception:
                    pass
        return None

    def _get_guard_frame(self, facing: str = "left") -> pygame.Surface | None:
        gw, gh = self.guard_size()
        if self.guard_animator is not None:
            frame = self.guard_animator.get_current_frame()
            if frame.get_size() != (gw, gh):
                frame = pygame.transform.scale(frame, (gw, gh))
            if facing == "right":
                return pygame.transform.flip(frame, True, False)
            return frame
        return None

    def _load_fallback_bg(self) -> pygame.Surface | None:
        candidates = [
            self.config.asset_dir / "map" / "prologue" / "prologue_castle.png",
            self.config.asset_dir / "prologue" / "prologue_castle.png",
        ]
        for path in candidates:
            if path.exists():
                try:
                    raw = pygame.image.load(str(path)).convert()
                    target_h = self.config.height
                    scale_h = target_h / max(1, raw.get_height())
                    target_w = max(self.config.width, int(raw.get_width() * scale_h))
                    if target_w < self.world_w:
                        target_w = self.world_w
                    return pygame.transform.smoothscale(raw, (target_w, target_h))
                except (pygame.error, OSError):
                    pass
        return None

    def _load_area_backgrounds(self) -> dict[GuideArea, pygame.Surface | None]:
        pro_castle = self.config.asset_dir / "map" / "prologue" / "prologue_castle.png"
        base_road = self.bg_image
        if pro_castle.exists():
            try:
                raw = pygame.image.load(str(pro_castle)).convert()
                target_h = self.config.height
                scale_h = target_h / max(1, raw.get_height())
                target_w = max(self.world_w, int(raw.get_width() * scale_h))
                base_road = pygame.transform.smoothscale(raw, (target_w, target_h))
            except (pygame.error, OSError):
                pass

        candidates = {
            GuideArea.GARDEN: [
                self.config.asset_dir / "map" / "prologue" / "garden.png",
                self.config.asset_dir / "map" / "rooms" / "garden.png",
            ],
            GuideArea.MAIN_GATE: [
                self.config.asset_dir / "map" / "prologue" / "main_gate.png",
                self.config.asset_dir / "map" / "rooms" / "main_gate.png",
            ],
        }
        result: dict[GuideArea, pygame.Surface | None] = {
            GuideArea.APPROACH_ROAD: base_road,
            GuideArea.GARDEN: base_road,
            GuideArea.MAIN_GATE: base_road,
        }
        for area, paths in candidates.items():
            for p in paths:
                if p.exists():
                    try:
                        raw = pygame.image.load(str(p)).convert()
                        target_h = self.config.height
                        scale_h = target_h / max(1, raw.get_height())
                        target_w = max(self.world_w, int(raw.get_width() * scale_h))
                        result[area] = pygame.transform.smoothscale(raw, (target_w, target_h))
                        break
                    except (pygame.error, OSError):
                        pass
        return result

    @property
    def current_line(self) -> GuideLine | None:
        if not self.dialogue_active:
            return None
        if 0 <= self.line_idx < len(GATE_GUIDE_LINES):
            return GATE_GUIDE_LINES[self.line_idx]
        return None

    def _next_area(self) -> GuideArea | None:
        try:
            idx = AREA_ORDER.index(self.area)
        except ValueError:
            return None
        if idx + 1 < len(AREA_ORDER):
            return AREA_ORDER[idx + 1]
        return None

    def _first_line_index_for_area(self, area: GuideArea) -> int | None:
        for i, line in enumerate(GATE_GUIDE_LINES):
            if line.area == area:
                return i
        return None

    def _effective_gate_x(self) -> float:
        max_valid_x = max(200.0, float(self.world_w - self.draw_w - 60))
        return min(self.config.gate_x, max_valid_x)

    def _get_stop_checkpoints(self) -> list[float]:
        gate_x = self._effective_gate_x()
        max_cam = max(0.0, float(self.world_w - self.config.width))
        screen_transition_x = min(gate_x, max_cam + self.config.width * 0.65)
        raw_points = [
            screen_transition_x,
            gate_x,
            *self.config.transition_stop_x_list,
        ]
        return sorted(max(0.0, min(gate_x, float(pt))) for pt in raw_points)

    def _next_stop_limit(self) -> float:
        gate_x = self._effective_gate_x()
        for cp in self._get_stop_checkpoints():
            if self.servant_x < cp - 4.0:
                return cp
        return gate_x

    def _activate_line(self, line: GuideLine) -> None:
        self.dialogue_active = True
        self.waiting_for_guard_approach = False
        self.typewriter.set_text(line.text)
        if len(line.text) > 0 and self.typewriter.progress < 1.0:
            self.typewriter.progress = 1.0

        self.player_animator.set_state("idle")
        if self.servant_visible:
            self.servant_animator.set_state("idle")

        if line.speaker_key == "philip":
            target_x = self.guard_left_x if self.locked_at_guard else self.servant_x
            self.player_animator.set_state("idle", "right" if target_x >= self.player_x else "left")
        elif line.speaker_key == "servant" and self.servant_visible:
            self.servant_animator.set_state("idle", "left" if self.player_x < self.servant_x else "right")
        elif line.speaker_key in ("guard_left", "guard_right"):
            self.player_animator.set_state("idle", "right")

    def _apply_area_layout(self, area: GuideArea) -> None:
        self.area = area
        self.servant_exiting_left = False
        self.servant_visible = True
        self.can_move_to_next_area = False
        self.waiting_for_guard_approach = False
        self.locked_at_guard = False
        self.enter_castle_pending = False

        self.player_x = 140.0
        gate_x = self._effective_gate_x()
        initial_x = min(gate_x - 40.0, self.player_x + self.config.follow_distance)
        self.servant_x = max(0.0, min(self._next_stop_limit(), initial_x))

        gw, _ = self.guard_size()
        door_center = min(float(self.world_w - 260), max(540.0, self.config.gate_door_x))
        self.guard_left_x = door_center - self.config.gate_guard_offset_x - gw * 0.5
        self.guard_right_x = door_center + self.config.gate_guard_offset_x - gw * 0.5

        self.player_animator.set_state("idle", "right")
        self.servant_animator.set_state("idle", "right")
        self._update_camera(snap=True)

        first_idx = self._first_line_index_for_area(area)
        if first_idx is not None:
            self.line_idx = first_idx
            self._activate_line(GATE_GUIDE_LINES[first_idx])
        else:
            self.dialogue_active = False
            self.typewriter.reset()
            self.can_move_to_next_area = True

    def _begin_area_transition(self, target_area: GuideArea) -> None:
        self.pending_area = target_area
        self.fade_phase = "out"
        self.dialogue_active = False
        self.can_move_to_next_area = False
        self.waiting_for_guard_approach = False
        self.typewriter.reset()

    def _begin_castle_entry(self) -> None:
        self.enter_castle_pending = True
        self.pending_area = None
        self.fade_phase = "out"
        self.dialogue_active = False
        self.can_move_to_next_area = False
        self.waiting_for_guard_approach = False
        self.typewriter.reset()

    def start(self) -> None:
        self.finished = False
        self.fade_phase = None
        self.fade_alpha = 0.0
        self.pending_area = None
        self._apply_area_layout(GuideArea.APPROACH_ROAD)

    def _player_y(self) -> float:
        return float(self.floor_y - self.draw_h)

    def _update_camera(self, snap: bool = False) -> None:
        max_cam = max(0.0, float(self.world_w - self.config.width))
        target_cam = max(0.0, min(max_cam, self.player_x + self.draw_w * 0.5 - self.config.width * 0.42))
        if snap:
            self.camera_x = target_cam
        else:
            self.camera_x += (target_cam - self.camera_x) * 0.25

    def _is_servant_offscreen(self) -> str | None:
        if not self.servant_visible:
            return None
        cam_x = int(self.camera_x)
        servant_left = int(self.servant_x) - cam_x
        servant_right = servant_left + self.draw_w
        if servant_right < 0:
            return "left"
        if servant_left > self.config.width:
            return "right"
        return None

    def _advance_dialogue(self) -> None:
        if (
            self.finished
            or self.fade_phase is not None
            or self.servant_exiting_left
            or self.waiting_for_guard_approach
        ):
            return
        line = self.current_line
        if line is None:
            return

        if not self.typewriter.is_done:
            self.typewriter.finish_now()
            return

        if line.servant_exit_left_after:
            self.servant_exiting_left = True
            self.servant_visible = True
            self.dialogue_active = False
            self.typewriter.reset()
            self.player_animator.set_state("idle", "right")
            self.servant_animator.set_state("walk", "left")
            return

        if line.enter_castle_after:
            self._begin_castle_entry()
            return

        next_idx = self.line_idx + 1
        if next_idx < len(GATE_GUIDE_LINES) and GATE_GUIDE_LINES[next_idx].area == self.area:
            next_line = GATE_GUIDE_LINES[next_idx]
            self.line_idx = next_idx
            if next_line.requires_reach_guard and not self.locked_at_guard:
                self.dialogue_active = False
                self.waiting_for_guard_approach = True
                self.typewriter.reset()
            else:
                self._activate_line(next_line)
            return

        self.line_idx = next_idx
        self.dialogue_active = False
        self.typewriter.reset()
        self.can_move_to_next_area = True

    def handle_event(self, event: pygame.event.Event) -> bool:
        if self.finished:
            return True
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_TAB):
                self.finished = True
                return True
            if event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_e):
                self._advance_dialogue()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._advance_dialogue()
        return self.finished

    def update(self, dt: float) -> bool:
        if self.finished:
            return True

        dt = min(max(dt, 0.0), 0.05)

        if self.window_snow is not None:
            self.window_snow.update(dt)

        if self.fade_phase == "out":
            self.fade_alpha = min(255.0, self.fade_alpha + 620.0 * dt)
            if self.fade_alpha >= 255.0:
                if self.enter_castle_pending:
                    self.enter_castle_pending = False
                    self.finished = True
                    return True
                if self.pending_area is not None:
                    next_area = self.pending_area
                    self.pending_area = None
                    self._apply_area_layout(next_area)
                self.fade_phase = "in"
            self.player_animator.update(dt)
            if self.servant_visible:
                self.servant_animator.update(dt)
            if self.guard_animator is not None:
                self.guard_animator.update(dt)
            return False

        if self.fade_phase == "in":
            self.fade_alpha = max(0.0, self.fade_alpha - 620.0 * dt)
            if self.fade_alpha <= 0.0:
                self.fade_phase = None
            self.player_animator.update(dt)
            if self.servant_visible:
                self.servant_animator.update(dt)
            if self.guard_animator is not None:
                self.guard_animator.update(dt)
            if self.dialogue_active:
                self.typewriter.update(dt)
            return False

        if self.servant_exiting_left:
            self.player_animator.set_state("idle", "right")
            self.servant_animator.set_state("walk", "left")
            self.servant_x -= self.config.servant_exit_speed * dt

            self.player_animator.update(dt)
            self.servant_animator.update(dt)
            if self.guard_animator is not None:
                self.guard_animator.update(dt)

            if self.servant_x + self.draw_w < self.camera_x - 30.0 or self.servant_x < -float(self.draw_w):
                self.servant_visible = False
                self.servant_exiting_left = False
                self.line_idx += 1
                if self.line_idx < len(GATE_GUIDE_LINES) and GATE_GUIDE_LINES[self.line_idx].area == self.area:
                    next_line = GATE_GUIDE_LINES[self.line_idx]
                    if next_line.requires_reach_guard:
                        self.waiting_for_guard_approach = True
                        self.dialogue_active = False
                        self.typewriter.reset()
                    else:
                        self._activate_line(next_line)
                else:
                    self.can_move_to_next_area = True
            return False

        if self.dialogue_active or self.locked_at_guard:
            self.player_animator.set_state("idle")
            if self.servant_visible:
                self.servant_animator.set_state("idle")
            if self.dialogue_active:
                line = self.current_line
                if line is not None and self.typewriter.full_text != line.text:
                    self._activate_line(line)
                self.typewriter.update(dt)
            self.player_animator.update(dt)
            if self.servant_visible:
                self.servant_animator.update(dt)
            if self.guard_animator is not None:
                self.guard_animator.update(dt)
            self._update_camera(snap=False)
            return False

        keys = pygame.key.get_pressed()
        move_x = 0.0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            move_x -= 1.0
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            move_x += 1.0

        is_running = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
        player_speed = RUN_SPEED if is_running else MOVE_SPEED

        max_player_x = float(self.world_w - self.draw_w)
        if self.waiting_for_guard_approach:
            max_player_x = max(200.0, self.guard_left_x - self.draw_w * 0.75)
        elif not self.can_move_to_next_area:
            max_player_x = max(140.0, float(self.world_w - self.draw_w - 80))

        if move_x < 0:
            self.player_animator.set_state("run" if is_running else "walk", "left")
        elif move_x > 0:
            self.player_animator.set_state("run" if is_running else "walk", "right")
        else:
            self.player_animator.set_state("idle")

        self.player_x += move_x * player_speed * dt
        self.player_x = max(0.0, min(max_player_x, self.player_x))

        stop_trigger_x = min(
            self.config.guard_stop_reach_x,
            self.guard_left_x - self.draw_w * 0.78,
        )
        if self.waiting_for_guard_approach and self.player_x >= stop_trigger_x:
            self.player_x = stop_trigger_x
            self.waiting_for_guard_approach = False
            self.locked_at_guard = True
            self.player_animator.set_state("idle", "right")
            if self.line_idx < len(GATE_GUIDE_LINES):
                self._activate_line(GATE_GUIDE_LINES[self.line_idx])
            self.player_animator.update(dt)
            if self.guard_animator is not None:
                self.guard_animator.update(dt)
            self._update_camera(snap=False)
            return False

        gate_x = self._effective_gate_x()
        stop_limit = self._next_stop_limit()
        desired_x = min(stop_limit, self.player_x + self.config.follow_distance)
        target_servant_x = min(stop_limit, max(self.servant_x, desired_x))

        diff_x = target_servant_x - self.servant_x
        if self.servant_visible and diff_x > self.config.deadzone and self.servant_x < stop_limit:
            servant_speed = self.config.servant_run_speed if is_running else self.config.servant_walk_speed
            step = min(diff_x, servant_speed * dt)
            self.servant_x = min(stop_limit, self.servant_x + step)
            self.servant_animator.set_state("run" if is_running else "walk", "right")
        elif self.servant_visible:
            if abs(stop_limit - self.servant_x) <= self.config.deadzone:
                self.servant_x = min(stop_limit, max(self.servant_x, stop_limit))
            self.servant_animator.set_state("idle", "left" if self.player_x < self.servant_x else "right")

        self.servant_x = max(0.0, min(gate_x, self.servant_x))

        self.player_animator.update(dt)
        if self.servant_visible:
            self.servant_animator.update(dt)
        if self.guard_animator is not None:
            self.guard_animator.update(dt)
        self._update_camera(snap=False)

        if self.window_snow is None:
            for p in self.snow_particles:
                wind = math.sin(pygame.time.get_ticks() * 0.001 * p.drift_freq + p.phase) * p.drift_amp
                p.x += (wind - 45.0) * dt
                p.y += p.speed_y * dt
                if p.y > self.config.height + 8:
                    p.y = -8.0
                    p.x = self._rng.uniform(0.0, float(self.world_w))
                if p.x < -12:
                    p.x += self.world_w + 24
                elif p.x > self.world_w + 12:
                    p.x -= self.world_w + 24

        right_edge_x = float(self.world_w - self.draw_w - 16)
        if self.can_move_to_next_area and self.player_x >= right_edge_x:
            nxt = self._next_area()
            if nxt is not None:
                self._begin_area_transition(nxt)
            else:
                self._begin_castle_entry()

        return self.finished

    def _speaker_screen_rect(self, speaker_key: str) -> pygame.Rect:
        cam_x = int(self.camera_x)
        y = int(self._player_y())
        gw, gh = self.guard_size()
        gy = int(self.floor_y - gh)

        if speaker_key == "philip":
            sx = int(self.player_x) - cam_x
            frame = self.player_animator.get_current_frame()
            base_y = y
        elif speaker_key == "servant":
            sx = int(self.servant_x) - cam_x
            frame = self.servant_animator.get_current_frame()
            base_y = y
        elif speaker_key == "guard_right":
            sx = int(self.guard_right_x) - cam_x
            g_frame = self._get_guard_frame("right")
            frame = g_frame if g_frame is not None else self.servant_animator.get_current_frame()
            base_y = gy
        else:
            sx = int(self.guard_left_x) - cam_x
            g_frame = self._get_guard_frame("left")
            frame = g_frame if g_frame is not None else self.servant_animator.get_current_frame()
            base_y = gy

        bbox = frame.get_bounding_rect()
        if bbox.width > 0 and bbox.height > 0:
            return pygame.Rect(sx + bbox.x, base_y + bbox.y, bbox.width, bbox.height)
        return pygame.Rect(sx, base_y, frame.get_width(), frame.get_height())

    def _draw_distant_call_bubble(self, screen: pygame.Surface, side: str) -> None:
        speaker_surf = self.font.render("하인 (멀리서)", True, (235, 205, 145))
        msg_surf = self.font.render(self.config.call_line, True, (245, 240, 225))

        pad_x, pad_y = 18, 12
        box_w = max(speaker_surf.get_width(), msg_surf.get_width()) + pad_x * 2
        box_h = speaker_surf.get_height() + msg_surf.get_height() + pad_y * 2 + 4

        y_pos = max(72, int(self._player_y()) - box_h - 36)
        x_pos = (self.config.width - box_w - 28) if side == "right" else 28

        box_rect = pygame.Rect(x_pos, y_pos, box_w, box_h)
        pygame.draw.rect(screen, (27, 29, 37), box_rect, border_radius=8)
        pygame.draw.rect(screen, (225, 190, 110), box_rect, 2, border_radius=8)

        if side == "right":
            tail = [
                (box_rect.right - 26, box_rect.bottom - 1),
                (box_rect.right - 10, box_rect.bottom - 1),
                (box_rect.right + 10, box_rect.bottom + 14),
            ]
        else:
            tail = [
                (box_rect.left + 10, box_rect.bottom - 1),
                (box_rect.left + 26, box_rect.bottom - 1),
                (box_rect.left - 10, box_rect.bottom + 14),
            ]
        pygame.draw.polygon(screen, (27, 29, 37), tail)
        pygame.draw.polygon(screen, (225, 190, 110), tail, 2)

        screen.blit(speaker_surf, (box_rect.x + pad_x, box_rect.y + pad_y))
        screen.blit(
            msg_surf,
            (box_rect.x + pad_x, box_rect.y + pad_y + speaker_surf.get_height() + 4),
        )

    def _draw_guard_fallback(self, screen: pygame.Surface, screen_x: int) -> None:
        gw, gh = self.guard_size()
        gy = int(self.floor_y - gh)
        pygame.draw.rect(
            screen,
            (72, 86, 112),
            (screen_x + int(gw * 0.28), gy + int(gh * 0.34), int(gw * 0.44), int(gh * 0.62)),
            border_radius=5,
        )
        pygame.draw.circle(screen, (222, 198, 170), (screen_x + gw // 2, gy + int(gh * 0.22)), int(gw * 0.13))

    def draw(self, screen: pygame.Surface) -> None:
        cam_x = int(self.camera_x)
        bg = self.area_backgrounds.get(self.area)

        if bg is not None:
            screen.blit(bg, (-cam_x, 0))
        else:
            screen.fill((28, 38, 58))
            pygame.draw.line(screen, (140, 155, 180), (0, self.floor_y), (self.config.width, self.floor_y), 3)

        if self.window_snow is not None:
            self.window_snow.draw(screen, cam_x, "far")

        y = int(self._player_y())

        if self.area == GuideArea.MAIN_GATE:
            gw, gh = self.guard_size()
            gy = int(self.floor_y - gh)
            for gx, facing in ((self.guard_left_x, "left"), (self.guard_right_x, "right")):
                gsx = int(gx) - cam_x
                if -gw <= gsx <= self.config.width:
                    g_frame = self._get_guard_frame(facing)
                    if g_frame is not None:
                        screen.blit(g_frame, (gsx, gy))
                    else:
                        self._draw_guard_fallback(screen, gsx)

        if self.servant_visible:
            servant_screen_x = int(self.servant_x) - cam_x
            if -self.draw_w <= servant_screen_x <= self.config.width:
                screen.blit(self.servant_animator.get_current_frame(), (servant_screen_x, y))

        player_screen_x = int(self.player_x) - cam_x
        screen.blit(self.player_animator.get_current_frame(), (player_screen_x, y))

        if self.window_snow is not None:
            self.window_snow.draw(screen, cam_x, "near")
        else:
            snow_surf = pygame.Surface((self.config.width, self.config.height), pygame.SRCALPHA)
            for p in self.snow_particles:
                sx = int(p.x) - cam_x
                if -10 <= sx <= self.config.width + 10:
                    pygame.draw.circle(snow_surf, (240, 246, 255, p.alpha), (sx, int(p.y)), p.radius)
            screen.blit(snow_surf, (0, 0))

        line = self.current_line
        if line is not None and not self.servant_exiting_left and self.fade_phase != "out":
            is_philip = line.speaker_key == "philip"
            draw_speech_box(
                screen,
                self.font,
                line.text,
                self._speaker_screen_rect(line.speaker_key),
                UITheme.player_bubble_bg if is_philip else UITheme.prop_bubble_bg,
                UITheme.player_bubble_border if is_philip else UITheme.prop_bubble_border,
                text_color=UITheme.text_color,
                speaker=line.speaker_label,
                typewriter=self.typewriter,
            )

        offscreen_side = self._is_servant_offscreen()
        if offscreen_side is not None and not self.servant_exiting_left:
            self._draw_distant_call_bubble(screen, offscreen_side)

        hud = pygame.Surface((self.config.width, 46), pygame.SRCALPHA)
        hud.fill((12, 14, 22, 165))
        screen.blit(hud, (0, 0))

        if self.servant_exiting_left:
            status_hint = "하인이 떠나는 중..."
        elif self.waiting_for_guard_approach:
            status_hint = "정문 앞 경비병 쪽으로 이동하세요  →"
        elif self.can_move_to_next_area:
            status_hint = "오른쪽 끝으로 이동해 다음 구역으로 넘어가세요  →"
        else:
            status_hint = "대사 진행: Space/Enter/E/클릭"

        guide = self.font.render(
            f"{self.AREA_LABELS[self.area]}  |  이동: ←/→ (A/D)  |  달리기: Shift  |  {status_hint}",
            True,
            (235, 240, 250),
        )
        screen.blit(guide, (20, 12))

        if self.fade_alpha > 1.0:
            self._fade_surf.set_alpha(int(max(0.0, min(255.0, self.fade_alpha))))
            screen.blit(self._fade_surf, (0, 0))# [AI] 끝
