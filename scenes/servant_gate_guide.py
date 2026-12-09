from __future__ import annotations

from dataclasses import dataclass, field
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
    # 플레이어 속도(MOVE_SPEED, RUN_SPEED)와 같은 기준으로 동기화
    servant_walk_speed: float = MOVE_SPEED
    servant_run_speed: float = RUN_SPEED
    gate_x: float = 1860.0
    arrival_radius: float = 70.0
    transition_stop_x_list: tuple[float, ...] = field(default_factory=tuple)
    call_line: str = "빨리 가셔야합니다!!"
    snow_count: int = 120
    asset_dir: Path = Path(__file__).resolve().parent.parent / "assets"


def _find_castle_front_room(floor_y: int) -> CastleRoomData | None:
    """castle_map_data에서 '성 앞 길' 방 데이터를 찾는다."""
    rooms = create_castle_rooms(floor_y=floor_y)
    for room in rooms.values():
        if "성 앞 길" in room.name or "front" in room.room_id.lower() or "gate" in room.room_id.lower():
            return room
    return rooms.get("lobby_a")


class ServantGuideScene:
    """'성 앞 길' 공간에서 남자 하인이 플레이어와 같은 속도 체계로 앞서가며 성 정문까지 안내하는 씬."""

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

        self.draw_w, self.draw_h = self.player_animator.get_current_frame().get_size()
        self.room_data = _find_castle_front_room(self.config.floor_y)
        self.world_w = self.room_data.world_w if self.room_data is not None else self.config.world_w
        self.floor_y = self.room_data.floor_y if self.room_data is not None else self.config.floor_y
        self.bg_image = self.room_data.bg_image if self.room_data is not None else self._load_fallback_bg()
        self.window_snow: WindowSnow | None = create_window_snow(self.room_data) if self.room_data is not None else None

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
        self.camera_x: float = 0.0
        self.player_x: float = 140.0
        self.servant_x: float = 285.0
        self.start()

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

    def _effective_gate_x(self) -> float:
        max_valid_x = max(200.0, float(self.world_w - self.draw_w - 60))
        return min(self.config.gate_x, max_valid_x)

    def _get_stop_checkpoints(self) -> list[float]:
        """화면 전환 구간 경계와 성 정문 앞 대기 지점 목록."""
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

    def start(self) -> None:
        self.finished = False
        self.player_x = 140.0
        gate_x = self._effective_gate_x()
        initial_x = min(gate_x - 40.0, self.player_x + self.config.follow_distance)
        self.servant_x = max(0.0, min(self._next_stop_limit(), initial_x))
        self.player_animator.set_state("idle", "right")
        self.servant_animator.set_state("idle", "right")
        self._update_camera(snap=True)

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
        cam_x = int(self.camera_x)
        servant_left = int(self.servant_x) - cam_x
        servant_right = servant_left + self.draw_w
        if servant_right < 0:
            return "left"
        if servant_left > self.config.width:
            return "right"
        return None

    def handle_event(self, event: pygame.event.Event) -> bool:
        if self.finished:
            return True
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_TAB):
            self.finished = True
            return True
        return False

    def update(self, dt: float) -> bool:
        if self.finished:
            return True

        if self.window_snow is not None:
            self.window_snow.update(dt)

        keys = pygame.key.get_pressed()
        move_x = 0.0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            move_x -= 1.0
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            move_x += 1.0

        is_running = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
        player_speed = RUN_SPEED if is_running else MOVE_SPEED

        if move_x < 0:
            self.player_animator.set_state("run" if is_running else "walk", "left")
        elif move_x > 0:
            self.player_animator.set_state("run" if is_running else "walk", "right")
        else:
            self.player_animator.set_state("idle")

        self.player_x += move_x * player_speed * dt
        self.player_x = max(0.0, min(float(self.world_w - self.draw_w), self.player_x))

        # 하인 앞서 걷기: 뒤로 가지 않으며, 화면 전환 지점 또는 성 정문 앞에 먼저 닿으면 멈춤
        gate_x = self._effective_gate_x()
        stop_limit = self._next_stop_limit()
        desired_x = min(stop_limit, self.player_x + self.config.follow_distance)
        target_servant_x = min(stop_limit, max(self.servant_x, desired_x))

        diff_x = target_servant_x - self.servant_x
        if diff_x > self.config.deadzone and self.servant_x < stop_limit:
            servant_speed = self.config.servant_run_speed if is_running else self.config.servant_walk_speed
            step = min(diff_x, servant_speed * dt)
            self.servant_x = min(stop_limit, self.servant_x + step)
            self.servant_animator.set_state("run" if is_running else "walk", "right")
        else:
            if abs(stop_limit - self.servant_x) <= self.config.deadzone:
                self.servant_x = min(stop_limit, max(self.servant_x, stop_limit))
            self.servant_animator.set_state("idle", "left" if self.player_x < self.servant_x else "right")

        self.servant_x = max(0.0, min(gate_x, self.servant_x))

        self.player_animator.update(dt)
        self.servant_animator.update(dt)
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

        servant_at_gate = self.servant_x >= gate_x - 4.0
        player_near_gate = self.player_x >= gate_x - self.config.arrival_radius - 30.0
        if servant_at_gate and player_near_gate:
            self.finished = True

        return self.finished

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

    def draw(self, screen: pygame.Surface) -> None:
        cam_x = int(self.camera_x)

        if self.bg_image is not None:
            screen.blit(self.bg_image, (-cam_x, 0))
        else:
            screen.fill((28, 38, 58))
            pygame.draw.line(screen, (140, 155, 180), (0, self.floor_y), (self.config.width, self.floor_y), 3)

        if self.window_snow is not None:
            self.window_snow.draw(screen, cam_x, "far")

        y = int(self._player_y())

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

        offscreen_side = self._is_servant_offscreen()
        if offscreen_side is not None:
            self._draw_distant_call_bubble(screen, offscreen_side)

        hud = pygame.Surface((self.config.width, 46), pygame.SRCALPHA)
        hud.fill((12, 14, 22, 165))
        screen.blit(hud, (0, 0))
        guide = self.font.render(
            "성 앞 길  |  하인을 따라 성 정문까지 이동하세요  |  이동: ←/→ (A/D)  |  달리기: Shift",
            True,
            (235, 240, 250),
        )
        screen.blit(guide, (20, 12))