from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Any
import pygame

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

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
    get_room_floor_y,
    load_character_animator,
    spawn_at,
)
from ui.dialogue import DEFAULT_CHARS_PER_SEC, TypewriterState, UITheme, draw_speech_box


ESCORT_LEAD_GAP = 150.0       # 전 맵에서 경비병과 필립이 유지하는 기본 간격
FOLLOW_CATCH_GAP = 220.0      # 이 거리보다 멀어지면 경비병이 멈춰 기다림
REENGAGE_RADIUS = 195.0       # 대기 중 필립이 이 거리 안으로 다가오면 다시 앞장섬
GUARD_SCALE = 0.75            # 성 정문에서 맞춘 경비병 크기 배율
MERCER_SCALE = 1.00           # 연단 위 모란트 머서 크기 배율
MERCER_X = 870.0              # 연단(hall_y) 위 모란트 머서 위치
GUARD_PODIUM_X = 750.0        # 연단(hall_y)에서 경비병 위치
PHILIP_PODIUM_X = 520.0       # 연단(hall_y)에서 경비병과 겹치지 않도록 떨어뜨린 필립 위치
PHILIP_AFTER_EXIT_X = 650.0   # 경비병 퇴장 후 필립이 영주 앞에 적당한 간격을 두고 멈출 위치
STAIR_ENTER_X = 620.0         # 상층 계단(hall_x)에서 W/↑로 올라갈 수 있는 x 기준

# 진행 경로: 로비 A -> 로비 B -> 로비 C -> 연회장 서쪽 -> 만찬 홀 -> 계단 -> 연단
ESCORT_ROUTE: tuple[str, ...] = (
    "lobby_a",
    "lobby_b",
    "lobby_c",
    "hall_w",
    "hall_c",
    "hall_x",
    "hall_y",
)


@dataclass
# [AI: Gemini] 시작 - 홍준서: BanquetEscortScene - 연회장 에스코트 씬 이벤트 라우터 및 이동·대사 연동 어댑터
class EscortLine:
    speaker: str  # "guard" | "philip" | "mercer"
    text: str


@dataclass
class EscortStop:
    room_id: str
    trigger_x: float
    lines: list[EscortLine]
    triggered: bool = False


def build_escort_stops() -> list[EscortStop]:
    """방별로 조금 걷다가 멈춰서 출력할 대사 구간 목록을 생성한다."""
    return [
        EscortStop(
            room_id="lobby_a",
            trigger_x=430.0,
            lines=[
                EscortLine("philip", "어디로 가는겐가?"),
                EscortLine("guard", "영주님께 안내해드리겠습니다."),
                EscortLine("philip", "알겠네, 가는 길에 사건에 대해서 좀 얘기해줄 수 있겠는가?"),
                EscortLine("guard", "자세한 것은 영주님께 듣는 게 나으실 겁니다."),
                EscortLine("philip", "대략적인 얘기라도 좋네. 상황을 좀 파악해 두고 싶어서 말이네."),
                EscortLine("guard", "알겠습니다. 가면서 말씀드리겠습니다."),
            ],
        ),
        EscortStop(
            room_id="lobby_b",
            trigger_x=450.0,
            lines=[
                EscortLine("guard", "이틀 전에 헨리 마크로프트 자작님의 시신이 자작께서 머무셨던 귀빈실에서 발견되었습니다."),
                EscortLine("guard", "사인은 밝혀진 것이 없고, 시신은 수습이 된 상태입니다."),
                EscortLine("philip", "마크로프트 자작은 어째서 이 성에 방문한 건가?"),
                EscortLine("guard", "영주님께서 여러 귀족들을 초대해 파티를 개최하셨습니다. 자작님도 그중 한 분이십니다."),
            ],
        ),
        EscortStop(
            room_id="lobby_c",
            trigger_x=450.0,
            lines=[
                EscortLine("philip", "그렇군. 이틀 동안 영지에서 나간 사람은 있었는가?"),
                EscortLine("guard", "사건 당일부터 폭설이 심해져 마차가 이동할 수 없었기 때문에 나간 사람은 없습니다."),
                EscortLine("philip", "그렇다면 이 성 안에 범인이 남아 있겠군. 현재 용의자로 의심받는 사람이 있나?"),
                EscortLine("guard", "외상이 없어 독을 이용한 살인이 의심되고, 음식이나 음료에 손을 댈 수 있는 하인들과 집사가 의심받고 있습니다."),
            ],
        ),
        EscortStop(
            room_id="hall_w",
            trigger_x=460.0,
            lines=[
                EscortLine("philip", "마크로프트 자작의 죽음 후에 성은 어떤가?"),
                EscortLine("guard", "처음엔 많이 어수선했습니다만, 하루 전부터 다시 아무렇지 않게 파티가 지속되고 있습니다."),
                EscortLine("philip", "사람이 죽었는데도 말인가?"),
                EscortLine("guard", "이런 말을 드려도 될 진 모르겠지만 워낙 악명이 높은 사람이라 애도하는 분위기가 아니었습니다."),
            ],
        ),
        EscortStop(
            room_id="hall_c",
            trigger_x=140.0,
            lines=[
                EscortLine("philip", "정말 파티를 즐기고 있군..."),
                EscortLine("guard", "영주님께서 귀족들이 동요하면 권위가 낮아진다며 평정을 유지하기 위함이라고 하셨습니다."),
                EscortLine("philip", "더 해줄 얘기 있는가?"),
                EscortLine("guard", "곧 영주님이 계시는 연단입니다. 자세한 것은 그 쪽에서 들으시면 될 것 같습니다."),
            ],
        ),
        EscortStop(
            room_id="hall_x",
            trigger_x=470.0,
            lines=[
                EscortLine("philip", "이쪽인가?"),
                EscortLine("guard", "네, 이쪽입니다. 연단 위에 영주님께서 기다리고 계십니다."),
                EscortLine("philip", "알겠네. 남은 얘기는 영주님께 직접 듣도록 하지."),
            ],
        ),
        EscortStop(
            room_id="hall_y",
            trigger_x=PHILIP_PODIUM_X - 10.0,
            lines=[
                EscortLine("guard", "영주님 필립경을 모셔왔습니다."),
                EscortLine("mercer", "수고했네, 이만 물러가게"),
            ],
        ),
    ]


class BanquetEscortScene:
    """경비병이 필립을 앞서 안내하며 대연회장 연단까지 이끄는 씬."""

    def __init__(
        self,
        font: pygame.font.Font,
        title_font: pygame.font.Font,
        animator: CharacterAnimator | None = None,
        rooms: dict[str, CastleRoomData] | None = None,
        char_dir: Path = CHARACTER_DIR,
        theme: UITheme | None = None,
    ) -> None:
        self.font = font
        self.title_font = title_font
        self.small_font = pygame.font.SysFont("malgungothic", 16)
        self.char_dir = char_dir
        self.theme = theme or UITheme()

        self.animator = animator or load_character_animator(
            character_name="philip",
            char_dir=self.char_dir,
            scale=SCALE,
        )
        self.guard_animator = self._load_guard_animator()
        self.mercer_animator = self._load_mercer_animator()
        self.rooms = rooms if rooms is not None else create_castle_rooms(floor_y=DEFAULT_FLOOR_Y)

        self.draw_w, self.draw_h = self.animator.get_current_frame().get_size()
        self.finished = False
        self.current_room_id = "lobby_a"
        self.px = 200.0
        self.py = float(DEFAULT_FLOOR_Y - self.draw_h)
        self.p_facing = "right"

        self.guard_x = self.px + ESCORT_LEAD_GAP
        self.guard_y = float(DEFAULT_FLOOR_Y)
        self.guard_facing = "right"
        self.guard_waiting = False
        self.guard_visible = True

        self.auto_podium_walk = False
        self._podium_exit_phase: str | None = None  # "pause" | "walk_out" | "philip_step"
        self._podium_pause_timer: float = 0.0

        self.camera_x = 0.0
        self._snow_layers: dict[str, WindowSnow | None] = {}

        self.stops: list[EscortStop] = []
        self._active_stop: EscortStop | None = None
        self._active_lines: list[EscortLine] = []
        self._line_index: int | None = None
        self.typewriter = TypewriterState(chars_per_sec=DEFAULT_CHARS_PER_SEC)

        self.start()

    def _load_guard_animator(self) -> CharacterAnimator:
        for name in ("Guard", "guard", "soldier", "castle_guard"):
            if (self.char_dir / f"{name}_idle.png").exists():
                return load_character_animator(
                    character_name=name,
                    char_dir=self.char_dir,
                    scale=SCALE * GUARD_SCALE,
                )
        return load_character_animator(
            character_name="male_servant",
            char_dir=self.char_dir,
            scale=SCALE * GUARD_SCALE,
        )

    def _load_mercer_animator(self) -> CharacterAnimator | None:
        for name in ("morant_mercer", "mercer", "morant"):
            if (self.char_dir / f"{name}_idle.png").exists():
                return load_character_animator(
                    character_name=name,
                    char_dir=self.char_dir,
                    scale=SCALE * MERCER_SCALE,
                )
        return None

    @property
    def current_room(self) -> CastleRoomData:
        return self.rooms[self.current_room_id]

    def _window_snow(self) -> WindowSnow | None:
        rid = self.current_room_id
        if rid not in self._snow_layers:
            self._snow_layers[rid] = create_window_snow(self.current_room)
        return self._snow_layers[rid]

    def _start_stop_dialogue(self, stop: EscortStop) -> None:
        stop.triggered = True
        self._active_stop = stop
        self._active_lines = list(stop.lines)
        if self._active_lines:
            self._line_index = 0
            self.typewriter.set_text(self._active_lines[0].text, reveal_first_char=True)
        else:
            self._line_index = None
            self.typewriter.reset()

    def _advance_dialogue(self) -> None:
        if self._line_index is None:
            return
        if not self.typewriter.is_done:
            self.typewriter.finish_now()
            return
        if self._line_index + 1 < len(self._active_lines):
            self._line_index += 1
            self.typewriter.set_text(self._active_lines[self._line_index].text, reveal_first_char=True)
        else:
            finished_stop = self._active_stop
            self._active_stop = None
            self._line_index = None
            self._active_lines = []
            self.typewriter.reset()

            if finished_stop is not None and finished_stop.room_id == "hall_y":
                self._podium_exit_phase = "pause"
                self._podium_pause_timer = 0.65
                self.guard_facing = "left"
                self.guard_animator.set_state("idle", "left")

    def start(self) -> None:
        self.finished = False
        self.current_room_id = "lobby_a"
        self.px = 200.0
        self.p_facing = "right"
        self.py = self._philip_floor_y(self.current_room, self.px, self.draw_w) - self.draw_h

        self.guard_x = self.px + ESCORT_LEAD_GAP
        self.guard_facing = "right"
        self.guard_waiting = False
        self.guard_visible = True
        self.auto_podium_walk = False
        self._podium_exit_phase = None
        self._podium_pause_timer = 0.0
        self._sync_guard_floor()

        self.stops = build_escort_stops()
        self._active_stop = None
        self._active_lines = []
        self._line_index = None
        self.typewriter.reset()

        self.animator.set_state("idle", "right")
        self.guard_animator.set_state("idle", "right")
        if self.mercer_animator is not None:
            self.mercer_animator.set_state("idle", "left")
        self._update_camera(snap=True)

    def _philip_floor_y(self, room: CastleRoomData, x_pos: float, width: float) -> float:
        """필립이 계단을 자동 등반하지 않도록 hall_x에서는 평탄 바닥을 유지한다."""
        if room.room_id == "hall_x":
            return float(DEFAULT_FLOOR_Y)
        return float(get_room_floor_y(room, x_pos, width))

    def _sync_guard_floor(self) -> None:
        """경비병은 실제 방/계단 바닥 높이(floor_y_at)를 따라 이동한다."""
        g_frame = self.guard_animator.get_current_frame()
        floor_y = float(self.current_room.floor_y_at(self.guard_x))
        self.guard_y = floor_y - g_frame.get_height()

    def _update_camera(self, snap: bool = False) -> None:
        world_w = self.current_room.world_w
        max_cam = max(0.0, float(world_w - WIDTH))
        target = max(0.0, min(max_cam, self.px + self.draw_w * 0.5 - WIDTH * 0.4))
        if snap:
            self.camera_x = target
        else:
            self.camera_x += (target - self.camera_x) * 0.22

    def _room_advance_limit_x(self) -> float:
        room = self.current_room
        if room.room_id == "hall_y":
            return GUARD_PODIUM_X
        if room.exit_right:
            return float(room.world_w - 90)
        return float(room.world_w - 120)

    def _place_in_room(self, room_id: str, x_pos: float) -> None:
        room = self.rooms.get(room_id)
        if room is None:
            return
        self.current_room_id = room_id
        self.px = max(40.0, min(float(room.world_w - self.draw_w - 40), float(x_pos)))
        self.p_facing = "right"
        self.py = self._philip_floor_y(room, self.px, self.draw_w) - self.draw_h

        if room_id == "hall_y":
            self.guard_x = max(self.px + ESCORT_LEAD_GAP, GUARD_PODIUM_X - 90.0)
            self.guard_x = min(GUARD_PODIUM_X, self.guard_x)
        else:
            self.guard_x = min(self._room_advance_limit_x(), self.px + ESCORT_LEAD_GAP)

        self.guard_facing = "right"
        self.guard_waiting = False
        self.auto_podium_walk = room_id == "hall_y"
        self._sync_guard_floor()
        self._update_camera(snap=True)

        # 방 진입 직후 시작 구간(trigger_x <= player_center)이면 바로 대사를 연다.
        player_center = self.px + self.draw_w * 0.5
        for stop in self.stops:
            if not stop.triggered and stop.room_id == room_id and player_center >= stop.trigger_x:
                self._start_stop_dialogue(stop)
                break

    def _find_nearby_door(self) -> Any:
        p_rect = pygame.Rect(int(self.px), int(self.py), self.draw_w, self.draw_h)
        for door in self.current_room.doors:
            if p_rect.colliderect(door.rect):
                return door
        return None

    def _get_stair_prompt(self, cam_x: int) -> tuple[str, int, int] | None:
        """상층 계단(hall_x) 진입 구간에서만 계단 이동 안내 문구를 반환한다."""
        if self._line_index is not None or self._podium_exit_phase is not None or self.auto_podium_walk:
            return None

        if self.current_room_id == "hall_x" and self.px >= STAIR_ENTER_X:
            p_draw_x = int(self.px) - cam_x + self.draw_w // 2
            p_draw_y = int(self.py) - 30
            return "계단을 올라 연단으로 [W / ↑]", p_draw_x, p_draw_y

        return None

    def _enter_door_target(self, door: Any) -> bool:
        target_room_id = getattr(door, "target_room_id", None)
        if not target_room_id or target_room_id not in self.rooms:
            return False
        if target_room_id == "hall_y":
            start_x = 180.0
        elif getattr(door, "spawn_x", None) is not None:
            start_x = float(door.spawn_x)
        else:
            start_x = 180.0
        self._place_in_room(target_room_id, start_x)
        self.animator.set_state("idle", self.p_facing)
        self.guard_animator.set_state("idle", self.guard_facing)
        return True

    def _advance_right_exit(self) -> None:
        room = self.current_room
        next_room_id = getattr(room, "exit_right", None)
        if not next_room_id or next_room_id not in self.rooms:
            return

        next_room = self.rooms[next_room_id]
        entry_door = next(
            (d for d in next_room.doors if d.target_room_id == self.current_room_id),
            None,
        )
        if next_room_id == "hall_y":
            start_x = 180.0
        elif entry_door is not None and getattr(entry_door, "spawn_x", None) is not None:
            start_x = float(entry_door.spawn_x)
        else:
            start_x = spawn_at(60.0)

        self._place_in_room(next_room_id, start_x)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return None

        if self._line_index is not None:
            if event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_e):
                self._advance_dialogue()
            return None

        if self.auto_podium_walk or self._podium_exit_phase is not None:
            return None

        if event.key in (pygame.K_w, pygame.K_UP):
            if self.current_room_id == "hall_x" and self.px >= STAIR_ENTER_X:
                self._place_in_room("hall_y", 180.0)
                self.animator.set_state("idle", self.p_facing)
                self.guard_animator.set_state("idle", self.guard_facing)
        return None

    def update(self, dt: float) -> bool:
        if self.finished:
            return True

        dt = min(dt, 0.05)
        snow = self._window_snow()
        if snow is not None:
            snow.update(dt)

        for npc in self.current_room.npcs:
            if npc.visible and npc.animator is not None:
                npc.animator.set_state(npc.anim_state, npc.facing)
                npc.animator.update(dt)

        if self.mercer_animator is not None:
            self.mercer_animator.set_state("idle", "left")
            self.mercer_animator.update(dt)

        if self._line_index is not None:
            self.typewriter.update(dt)
            self.animator.set_state("idle", "right")
            self.guard_animator.set_state("idle", "right")
            self.animator.update(dt)
            self.guard_animator.update(dt)
            return False

        room = self.current_room

        if self._podium_exit_phase is not None:
            if self._podium_exit_phase == "pause":
                self.animator.set_state("idle", "right")
                self._podium_pause_timer -= dt
                self.guard_animator.set_state("idle", "left")
                if self._podium_pause_timer <= 0.0:
                    self._podium_exit_phase = "walk_out"
            elif self._podium_exit_phase == "walk_out":
                self.animator.set_state("idle", "right")
                self.guard_x -= MOVE_SPEED * 0.95 * dt
                self.guard_animator.set_state("walk", "left")
                self._sync_guard_floor()
                if self.guard_x + 80.0 < self.camera_x or self.guard_x < -120.0:
                    self.guard_visible = False
                    self._podium_exit_phase = "philip_step"
            elif self._podium_exit_phase == "philip_step":
                if self.px < PHILIP_AFTER_EXIT_X - 2.0:
                    self.px = min(PHILIP_AFTER_EXIT_X, self.px + MOVE_SPEED * 0.85 * dt)
                    self.p_facing = "right"
                    self.animator.set_state("walk", "right")
                    self.py = self._philip_floor_y(room, self.px, self.draw_w) - self.draw_h
                    self._update_camera(snap=False)
                else:
                    self.px = PHILIP_AFTER_EXIT_X
                    self.p_facing = "right"
                    self.animator.set_state("idle", "right")
                    self._podium_exit_phase = None
                    self.finished = True
                    self.animator.update(dt)
                    self.guard_animator.update(dt)
                    return True

            self.animator.update(dt)
            self.guard_animator.update(dt)
            return False

        if self.auto_podium_walk and self.current_room_id == "hall_y":
            p_done = self.px >= PHILIP_PODIUM_X - 2.0
            g_done = self.guard_x >= GUARD_PODIUM_X - 2.0

            if not p_done:
                self.px = min(PHILIP_PODIUM_X, self.px + MOVE_SPEED * dt)
                self.p_facing = "right"
                self.animator.set_state("walk", "right")
            else:
                self.px = PHILIP_PODIUM_X
                self.p_facing = "right"
                self.animator.set_state("idle", "right")

            if not g_done:
                self.guard_x = min(GUARD_PODIUM_X, self.guard_x + MOVE_SPEED * dt)
                self.guard_facing = "right"
                self.guard_animator.set_state("walk", "right")
            else:
                self.guard_x = GUARD_PODIUM_X
                self.guard_facing = "right"
                self.guard_animator.set_state("idle", "right")

            self.py = self._philip_floor_y(room, self.px, self.draw_w) - self.draw_h
            self._sync_guard_floor()
            self._update_camera(snap=False)
            self.animator.update(dt)
            self.guard_animator.update(dt)

            if p_done and g_done:
                self.auto_podium_walk = False
                for stop in self.stops:
                    if not stop.triggered and stop.room_id == "hall_y":
                        self._start_stop_dialogue(stop)
                        break
            return False

        keys = pygame.key.get_pressed()
        move_x = 0.0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            move_x -= 1.0
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            move_x += 1.0

        running_fast = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
        p_speed = RUN_SPEED if running_fast else MOVE_SPEED

        if move_x < 0:
            self.p_facing = "left"
            self.animator.set_state("run" if running_fast else "walk", "left")
        elif move_x > 0:
            self.p_facing = "right"
            self.animator.set_state("run" if running_fast else "walk", "right")
        else:
            self.animator.set_state("idle", self.p_facing)

        self.px += move_x * p_speed * dt
        self.px = max(24.0, min(float(room.world_w - self.draw_w - 24), self.px))
        self.py = self._philip_floor_y(room, self.px, self.draw_w) - self.draw_h

        player_center = self.px + self.draw_w * 0.5
        distance_to_guard = self.guard_x - player_center

        if move_x < 0 or distance_to_guard > FOLLOW_CATCH_GAP:
            self.guard_waiting = True

        if self.guard_waiting and distance_to_guard <= REENGAGE_RADIUS and move_x >= 0:
            self.guard_waiting = False

        desired_x = min(self._room_advance_limit_x(), player_center + ESCORT_LEAD_GAP)
        if not self.guard_waiting and desired_x > self.guard_x + 2.0:
            gap_err = desired_x - self.guard_x
            base_follow_speed = max(p_speed * 1.15, MOVE_SPEED * 1.2) + gap_err * 3.0
            step = min(gap_err, base_follow_speed * dt)
            self.guard_x += step
            self.guard_facing = "right"
            self.guard_animator.set_state("run" if running_fast and gap_err > 40.0 else "walk", "right")
        else:
            self.guard_animator.set_state("idle", "left" if player_center < self.guard_x else "right")

        self._sync_guard_floor()
        self._update_camera(snap=False)
        self.animator.update(dt)
        self.guard_animator.update(dt)

        for stop in self.stops:
            if not stop.triggered and stop.room_id == self.current_room_id and player_center >= stop.trigger_x:
                self._start_stop_dialogue(stop)
                return False

        if self.current_room_id != "hall_y" and room.exit_right and self.px + self.draw_w >= room.world_w - 24.0:
            self._advance_right_exit()

        return self.finished

    def draw(self, screen: pygame.Surface) -> None:
        room = self.current_room
        cam_x = int(self.camera_x)

        if room.bg_image is not None:
            screen.blit(room.bg_image, (-cam_x, 0))
        else:
            screen.fill(room.bg_color)
            pygame.draw.line(screen, (150, 155, 175), (0, room.floor_y), (WIDTH, room.floor_y), 3)

        snow = self._window_snow()
        if snow is not None:
            snow.draw(screen, cam_x, "far")

        for npc in room.npcs:
            if npc.visible and npc.animator is not None:
                n_frame = npc.animator.get_current_frame()
                n_floor_y = room.floor_y_at(npc.x + n_frame.get_width() * 0.5)
                n_draw_y = int(n_floor_y - n_frame.get_height())
                screen.blit(n_frame, (int(npc.x) - cam_x, n_draw_y))

        mercer_rect: pygame.Rect | None = None
        if room.room_id == "hall_y" and self.mercer_animator is not None:
            m_sprite = self.mercer_animator.get_current_frame()
            m_draw_x = int(MERCER_X - cam_x - m_sprite.get_width() * 0.5)
            m_draw_y = int(room.floor_y_at(MERCER_X) - m_sprite.get_height())
            screen.blit(m_sprite, (m_draw_x, m_draw_y))
            mercer_rect = pygame.Rect(m_draw_x, m_draw_y, m_sprite.get_width(), m_sprite.get_height())

        g_sprite = self.guard_animator.get_current_frame()
        g_draw_x = int(self.guard_x - cam_x - g_sprite.get_width() * 0.5)
        g_draw_y = int(self.guard_y)
        if self.guard_visible:
            screen.blit(g_sprite, (g_draw_x, g_draw_y))

        p_sprite = self.animator.get_current_frame()
        p_draw_x = int(self.px) - cam_x
        p_draw_y = int(self.py)
        screen.blit(p_sprite, (p_draw_x, p_draw_y))

        if snow is not None:
            snow.draw(screen, cam_x, "near")

        prompt = self._get_stair_prompt(cam_x)
        if prompt is not None:
            p_text, px, py = prompt
            p_surf = self.font.render(p_text, True, (255, 240, 140))
            screen.blit(p_surf, (px - p_surf.get_width() // 2, py))

        if self._line_index is not None and 0 <= self._line_index < len(self._active_lines):
            cur = self._active_lines[self._line_index]
            if cur.speaker == "philip":
                anchor = pygame.Rect(p_draw_x, p_draw_y, p_sprite.get_width(), p_sprite.get_height())
                draw_speech_box(
                    screen,
                    self.font,
                    cur.text,
                    anchor,
                    bg_color=self.theme.player_bubble_bg,
                    border_color=self.theme.player_bubble_border,
                    text_color=self.theme.text_color,
                    speaker="필립",
                    typewriter=self.typewriter,
                )
            elif cur.speaker == "mercer":
                anchor = mercer_rect or pygame.Rect(
                    int(MERCER_X - cam_x) - 40,
                    int(room.floor_y_at(MERCER_X)) - 180,
                    80,
                    160,
                )
                draw_speech_box(
                    screen,
                    self.font,
                    cur.text,
                    anchor,
                    bg_color=self.theme.prop_bubble_bg,
                    border_color=(215, 185, 105),
                    text_color=self.theme.text_color,
                    speaker="모란트 머서",
                    typewriter=self.typewriter,
                )
            else:
                anchor = pygame.Rect(g_draw_x, g_draw_y, g_sprite.get_width(), g_sprite.get_height())
                draw_speech_box(
                    screen,
                    self.font,
                    cur.text,
                    anchor,
                    bg_color=self.theme.prop_bubble_bg,
                    border_color=self.theme.prop_bubble_border,
                    text_color=self.theme.text_color,
                    speaker="경비병",
                    typewriter=self.typewriter,
                )

        hud = pygame.Surface((WIDTH, 48), pygame.SRCALPHA)
        hud.fill((12, 14, 22, 160))
        screen.blit(hud, (0, 0))

        if self._line_index is not None:
            status = "대화 중 (E / Space / Enter로 진행)"
        elif self._podium_exit_phase == "philip_step":
            status = "연단 앞으로 이동 중"
        elif self._podium_exit_phase is not None:
            status = "경비병 퇴장 중"
        elif self.auto_podium_walk:
            status = "연단으로 이동 중"
        elif self.guard_waiting:
            status = "경비병 대기 중 (다가가면 다시 안내)"
        else:
            status = "경비병 안내 따라가는 중"

        info = self.font.render(f"{room.name}  |  {status}", True, (235, 240, 250))
        screen.blit(info, (20, 12))

        hint = self.small_font.render(
            "←/→ 이동   Shift 달리기   W/↑ 계단 진입   E / Space / Enter 대사",
            True,
            (220, 228, 240),
        )
        screen.blit(hint, (WIDTH // 2 - hint.get_width() // 2, HEIGHT - 34))


if __name__ == "__main__":
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("BanquetEscortScene 단독 테스트")
    clock = pygame.time.Clock()

    font = pygame.font.SysFont("malgungothic", 20)
    title_font = pygame.font.SysFont("malgungothic", 42, bold=True)

    start_room = sys.argv[1] if len(sys.argv) > 1 else "lobby_a"
    start_x = float(sys.argv[2]) if len(sys.argv) > 2 else 200.0

    scene = BanquetEscortScene(
        font=font,
        title_font=title_font,
        rooms=create_castle_rooms(floor_y=DEFAULT_FLOOR_Y),
    )
    if start_room in scene.rooms:
        scene._place_in_room(start_room, start_x)

    running = True
    while running:
        dt = clock.tick(60) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False
            else:
                scene.handle_event(event)

        done = scene.update(dt)
        scene.draw(screen)
        pygame.display.flip()

        if done:
            print("BanquetEscortScene 완료 (연단 퇴장 및 필립 이동 종료)")
            running = False

    pygame.quit()# [AI] 끝
