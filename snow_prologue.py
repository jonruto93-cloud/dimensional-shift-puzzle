from __future__ import annotations

import math
import random
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import pygame

from castle_map_data import (
    CHARACTER_DIR,
    SCALE,
    load_character_animator,
)

if TYPE_CHECKING:
    from castle_map_data import ScrollUIAssets


# ==============================================================================
# [설정]
# ==============================================================================
WIDTH, HEIGHT = 1280, 720
MOVE_SPEED = 280.0           # castle_map_data.MOVE_SPEED 와 동일
RUN_SPEED = 420.0            # castle_map_data.RUN_SPEED 와 동일
CAMERA_FOLLOW = 7.0
CAMERA_LEAD = 0.42

INTRO_T = 2.6
CARD_T = 2.0
FADE_T = 0.8

FOLLOW_DISTANCE = 145.0      # 하인이 플레이어보다 앞서가는 거리
DEADZONE = 20.0
GATE_DOOR_CENTER_X = 819.0   # castle_map_data.py 의 door_garden_to_lobby_a 중앙 좌표
CALL_LINE = "빨리 가셔야합니다!!"

BASE_DIR = Path(__file__).resolve().parent
PROLOGUE_ASSET_DIR = BASE_DIR / "assets" / "Prologue"


# ==============================================================================
# [데이터 구조]
# ==============================================================================
@dataclass
class LayerSpec:
    filename: str
    factor: float
    opaque: bool = False
    mirror: bool = True


@dataclass
class StageDef:
    key: str
    location: str
    card_title: str
    card_subtitle: str
    world_w: int
    floor_y: int
    start_x: float
    layers: list[LayerSpec]
    snow_count: int
    snow_wind: float
    snow_colors: tuple[tuple[int, int, int], tuple[int, int, int]]
    fallback_color: tuple[int, int, int]
    is_final_gate: bool = False
    haze_strength: int = 0
    card_image: str = ""


def build_stage_defs() -> list[StageDef]:
    """이동 중 거리별 대사 없이, 하인이 성 앞 길 → 정원 → 성 정문 문 앞까지 안내하는 구성."""
    approach = StageDef(
        key="approach",
        location="성 앞 길",
        card_title="1막  도착과 위화감",
        card_subtitle="“너무 깔끔하게 끝난 사건”",
        world_w=1280,
        floor_y=672,
        start_x=180.0,
        layers=[
            LayerSpec("p_approach.png", 1.00, opaque=True, mirror=False),
        ],
        snow_count=280,
        snow_wind=28.0,
        snow_colors=((206, 220, 240), (248, 251, 255)),
        fallback_color=(26, 32, 46),
    )

    garden = StageDef(
        key="garden",
        location="눈 덮인 정원",
        card_title="정  원",
        card_subtitle="분수대마저 얼어붙었다",
        world_w=1280,
        floor_y=672,
        start_x=180.0,
        layers=[
            LayerSpec("p_garden.png", 1.00, opaque=True, mirror=False),
        ],
        snow_count=320,
        snow_wind=36.0,
        snow_colors=((206, 220, 240), (248, 251, 255)),
        fallback_color=(26, 32, 46),
        card_image="card_garden.png",
    )

    gate = StageDef(
        key="front_gate",
        location="성 정문",
        card_title="성  정문",
        card_subtitle="등불은 켜져 있으나, 문은 굳게 닫혀 있다",
        world_w=1280,
        floor_y=672,
        start_x=180.0,
        layers=[
            LayerSpec("p_gate.png", 1.00, opaque=True, mirror=False),
        ],
        snow_count=360,
        snow_wind=48.0,
        snow_colors=((200, 214, 236), (248, 251, 255)),
        fallback_color=(24, 29, 42),
        is_final_gate=True,
        card_image="card_gate.png",
    )
    return [approach, garden, gate]


# ==============================================================================
# [시차 배경 레이어 & 눈 효과]
# ==============================================================================
class ParallaxLayer:
    def __init__(self, image: pygame.Surface, factor: float, opaque: bool, mirror: bool = True) -> None:
        self.factor = factor
        bbox = image.get_bounding_rect()
        self.valid = bbox.width > 0 and bbox.height > 0
        self.y = 0
        self.tile: pygame.Surface | None = None
        if not self.valid:
            return

        self.y = bbox.y
        cropped = image.subsurface(pygame.Rect(0, bbox.y, WIDTH, bbox.height)).copy()
        if mirror:
            flipped = pygame.transform.flip(cropped, True, False)
            tile = pygame.Surface((WIDTH * 2, bbox.height), pygame.SRCALPHA)
            tile.blit(cropped, (0, 0))
            tile.blit(flipped, (WIDTH, 0))
        else:
            tile = cropped
        self.tile = tile.convert() if opaque else tile.convert_alpha()

    def draw(self, screen: pygame.Surface, cam_x: float) -> None:
        if self.tile is None:
            return
        tile_w = self.tile.get_width()
        x = -(int(cam_x * self.factor) % tile_w)
        while x < WIDTH:
            screen.blit(self.tile, (x, self.y))
            x += tile_w


class SnowField:
    def __init__(self, count: int, wind: float, colors: tuple[tuple[int, int, int], tuple[int, int, int]], seed: int = 7) -> None:
        self.rnd = random.Random(seed)
        self.wind = wind
        self.far_color, self.near_color = colors
        self.flakes: list[list[float]] = [
            [self.rnd.uniform(0, WIDTH), self.rnd.uniform(0, HEIGHT), self.rnd.random(), self.rnd.uniform(0, 6.283)]
            for _ in range(count)
        ]
        self.t = 0.0

    def update(self, dt: float, cam_dx: float) -> None:
        self.t += dt
        gust = 1.0 + 0.45 * math.sin(self.t * 0.45)
        for f in self.flakes:
            depth = f[2]
            f[1] += (45.0 + 150.0 * depth) * dt
            f[3] += dt * (1.1 + depth)
            f[0] += (self.wind * gust * (0.4 + depth) + math.sin(f[3]) * 16.0) * dt - cam_dx * (0.25 + 0.75 * depth)
            if f[1] > HEIGHT + 6:
                f[1] = -6.0
                f[0] = self.rnd.uniform(0, WIDTH)
            if f[0] < -8:
                f[0] += WIDTH + 16
            elif f[0] > WIDTH + 8:
                f[0] -= WIDTH + 16

    def draw(self, screen: pygame.Surface) -> None:
        for x, y, depth, _ in self.flakes:
            size = 1 + int(depth * 3.2)
            color = self.far_color if depth < 0.45 else self.near_color
            pygame.draw.rect(screen, color, (int(x), int(y), size, size))


# ==============================================================================
# [성 정문 안내 프롤로그 씬]
# ==============================================================================
class SnowPrologueScene:
    def __init__(
        self,
        font: pygame.font.Font,
        title_font: pygame.font.Font,
        animator,
        scroll_ui: "ScrollUIAssets | None" = None,
        asset_dir: Path = PROLOGUE_ASSET_DIR,
    ) -> None:
        self.font = font
        self.title_font = title_font
        self.small_font = pygame.font.SysFont("malgungothic", 16)
        self.animator = animator
        self.servant_animator = load_character_animator(
            character_name="male_servant",
            char_dir=CHARACTER_DIR,
            scale=SCALE,
        )
        self.scroll_ui = scroll_ui
        self.asset_dir = asset_dir

        self.stage_defs = build_stage_defs()
        self.stage_idx = 0
        self.finished = False

        self.phase = "intro"          # intro | play | fade_out | card | fade_in
        self.phase_t = 0.0
        self.fade_next = ""
        self.time = 0.0
        self.stage_time = 0.0

        self._fade_surf = pygame.Surface((WIDTH, HEIGHT))
        self._fade_surf.fill((8, 12, 20))
        self._card_bgs: dict[str, pygame.Surface | None] = {}

        self.layers: list[ParallaxLayer] = []
        self.snow: SnowField | None = None
        self.px = 0.0
        self.servant_x = 0.0
        self.facing = "right"
        self.cam_x = 0.0
        self._prev_cam = 0.0

        self._load_stage(0)

    @property
    def stage(self) -> StageDef:
        return self.stage_defs[self.stage_idx]

    def _load_image(self, filename: str) -> pygame.Surface | None:
        path = self.asset_dir / filename
        if not path.exists():
            return None
        return pygame.image.load(str(path)).convert_alpha()

    def _stop_x_for_stage(self) -> float:
        """현재 스테이지에서 하인이 먼저 도착해 멈춰 기다릴 x 좌표."""
        if self.stage.is_final_gate:
            return GATE_DOOR_CENTER_X + 75.0
        return float(self.stage.world_w - 150)

    def _load_stage(self, idx: int) -> None:
        self.stage_idx = idx
        st = self.stage
        self.layers = []
        for spec in st.layers:
            img = self._load_image(spec.filename)
            if img is None:
                continue
            img = pygame.transform.scale(img, (WIDTH, HEIGHT))
            layer = ParallaxLayer(img, spec.factor, spec.opaque, spec.mirror)
            if layer.valid:
                self.layers.append(layer)

        self.snow = SnowField(st.snow_count, st.snow_wind, st.snow_colors, seed=7 + idx)

        self.px = st.start_x
        self.servant_x = min(self._stop_x_for_stage(), self.px + FOLLOW_DISTANCE)
        self.facing = "right"
        self.cam_x = self._camera_target()
        self._prev_cam = self.cam_x
        self.stage_time = 0.0
        self.animator.set_state("idle", "right")
        self.servant_animator.set_state("idle", "right")

    def _begin_next_stage(self) -> None:
        if self.stage_idx + 1 < len(self.stage_defs):
            self._load_stage(self.stage_idx + 1)
        else:
            self.finished = True

    def _min_x(self) -> float:
        return 110.0

    def _max_x(self) -> float:
        if self.stage.is_final_gate:
            return GATE_DOOR_CENTER_X + 35.0
        return float(self.stage.world_w - 120)

    def _camera_target(self) -> float:
        target = self.px - WIDTH * CAMERA_LEAD
        return max(0.0, min(float(self.stage.world_w - WIDTH), target))

    def _is_player_at_gate_door(self) -> bool:
        return self.stage.is_final_gate and abs(self.px - GATE_DOOR_CENTER_X) <= 115.0

    def handle_event(self, event: pygame.event.Event) -> str | None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.finished = True
                return "done"
            if event.key in (pygame.K_e, pygame.K_SPACE, pygame.K_RETURN):
                if self.phase == "intro":
                    self.phase_t = max(self.phase_t, INTRO_T)
                elif self.phase == "card":
                    self.phase_t = max(self.phase_t, CARD_T)
            if self.phase == "play" and event.key in (pygame.K_UP, pygame.K_w):
                if self._is_player_at_gate_door():
                    self._start_fade_out("finish")
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.phase == "intro":
                self.phase_t = max(self.phase_t, INTRO_T)
            elif self.phase == "card":
                self.phase_t = max(self.phase_t, CARD_T)
        return None

    def _start_fade_out(self, next_action: str) -> None:
        if self.phase == "fade_out":
            return
        self.phase = "fade_out"
        self.phase_t = 0.0
        self.fade_next = next_action
        self.animator.set_state("idle", self.facing)
        self.servant_animator.set_state("idle", "left")

    def update(self, dt: float) -> None:
        dt = min(dt, 0.05)
        self.time += dt

        if self.phase == "intro":
            self.phase_t += dt
            if self.phase_t >= INTRO_T:
                self.phase, self.phase_t = "fade_in", 0.0
            return

        if self.phase == "card":
            self.phase_t += dt
            if self.phase_t >= CARD_T:
                self.phase, self.phase_t = "fade_in", 0.0
            return

        if self.phase == "fade_out":
            self.phase_t += dt
            self._update_world(dt, allow_input=False)
            if self.phase_t >= FADE_T:
                if self.fade_next == "finish":
                    self.animator.set_state("idle", "right")
                    self.finished = True
                else:
                    self._begin_next_stage()
                    if not self.finished:
                        self.phase, self.phase_t = "card", 0.0
            return

        if self.phase == "fade_in":
            self.phase_t += dt
            self._update_world(dt, allow_input=False)
            if self.phase_t >= FADE_T:
                self.phase, self.phase_t = "play", 0.0
            return

        self._update_world(dt, allow_input=True)
        if not self.stage.is_final_gate and self.px >= self.stage.world_w - 175.0:
            self._start_fade_out("next")

    def _update_world(self, dt: float, allow_input: bool) -> None:
        move = 0.0
        run = False
        if allow_input:
            keys = pygame.key.get_pressed()
            if keys[pygame.K_LEFT] or keys[pygame.K_a]:
                move -= 1.0
            if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
                move += 1.0
            run = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])

        if move != 0.0:
            self.facing = "right" if move > 0 else "left"
            self.animator.set_state("run" if run else "walk", self.facing)
        else:
            self.animator.set_state("idle", self.facing)

        speed = RUN_SPEED if run else MOVE_SPEED
        self.px += move * speed * dt
        self.px = max(self._min_x(), min(self._max_x(), self.px))

        # 하인은 플레이어와 동일한 속도로 앞서 걸으며, 화면 전환 경계/정문 앞에서 먼저 닿으면 멈춘다.
        # 플레이어가 뒤로 가도 하인은 뒤로 물러서지 않는다.
        stop_x = self._stop_x_for_stage()
        desired_x = min(stop_x, self.px + FOLLOW_DISTANCE)
        target_servant_x = min(stop_x, max(self.servant_x, desired_x))
        diff = target_servant_x - self.servant_x
        if diff > DEADZONE and self.servant_x < stop_x:
            step = min(diff, speed * dt)
            self.servant_x = min(stop_x, self.servant_x + step)
            self.servant_animator.set_state("run" if run else "walk", "right")
        else:
            if abs(stop_x - self.servant_x) <= DEADZONE:
                self.servant_x = stop_x
            self.servant_animator.set_state("idle", "left" if self.px < self.servant_x else "right")

        self._prev_cam = self.cam_x
        target = self._camera_target()
        self.cam_x += (target - self.cam_x) * min(1.0, CAMERA_FOLLOW * dt)

        self.animator.update(dt)
        self.servant_animator.update(dt)
        if self.snow is not None:
            self.snow.update(dt, self.cam_x - self._prev_cam)
        self.stage_time += dt

    def _is_servant_offscreen(self) -> str | None:
        sprite = self.servant_animator.get_current_frame()
        sx = int(self.servant_x - self.cam_x - sprite.get_width() / 2)
        if sx + sprite.get_width() < 0:
            return "left"
        if sx > WIDTH:
            return "right"
        return None

    def _draw_distant_call_bubble(self, screen: pygame.Surface, side: str) -> None:
        speaker_surf = self.font.render("하인 (멀리서)", True, (235, 205, 145))
        msg_surf = self.font.render(CALL_LINE, True, (245, 240, 225))
        pad_x, pad_y = 18, 12
        box_w = max(speaker_surf.get_width(), msg_surf.get_width()) + pad_x * 2
        box_h = speaker_surf.get_height() + msg_surf.get_height() + pad_y * 2 + 4

        y_pos = 340
        x_pos = (WIDTH - box_w - 28) if side == "right" else 28
        box_rect = pygame.Rect(x_pos, y_pos, box_w, box_h)
        pygame.draw.rect(screen, (27, 29, 37), box_rect, border_radius=8)
        pygame.draw.rect(screen, (225, 190, 110), box_rect, 2, border_radius=8)
        screen.blit(speaker_surf, (box_rect.x + pad_x, box_rect.y + pad_y))
        screen.blit(msg_surf, (box_rect.x + pad_x, box_rect.y + pad_y + speaker_surf.get_height() + 4))

    def draw(self, screen: pygame.Surface) -> None:
        if self.phase == "intro":
            st0 = self.stage_defs[0]
            self._draw_title_card(screen, st0.card_title, st0.card_subtitle, INTRO_T, st0.card_image)
            return
        if self.phase == "card":
            self._draw_title_card(screen, self.stage.card_title, self.stage.card_subtitle, CARD_T, self.stage.card_image)
            return

        st = self.stage
        screen.fill(st.fallback_color)
        for layer in self.layers:
            layer.draw(screen, self.cam_x)

        s_sprite = self.servant_animator.get_current_frame()
        screen.blit(s_sprite, (int(self.servant_x - self.cam_x - s_sprite.get_width() / 2), st.floor_y - s_sprite.get_height()))

        sprite = self.animator.get_current_frame()
        screen.blit(sprite, (int(self.px - self.cam_x - sprite.get_width() / 2), st.floor_y - sprite.get_height()))

        if self.snow is not None:
            self.snow.draw(screen)

        if self._is_player_at_gate_door() and self.phase == "play":
            prompt = self.font.render("성채 안으로 들어가기 [W / ↑]", True, (255, 240, 140))
            screen.blit(prompt, (int(GATE_DOOR_CENTER_X - self.cam_x) - prompt.get_width() // 2, 288))

        offside = self._is_servant_offscreen()
        if offside is not None and self.phase == "play":
            self._draw_distant_call_bubble(screen, offside)

        self._draw_location_tag(screen)
        self._draw_hint(screen)

        if self.phase == "fade_out":
            self._blit_fade(screen, min(1.0, self.phase_t / FADE_T))
        elif self.phase == "fade_in":
            self._blit_fade(screen, max(0.0, 1.0 - self.phase_t / FADE_T))

    def _blit_fade(self, screen: pygame.Surface, amount: float) -> None:
        if amount <= 0.0:
            return
        self._fade_surf.set_alpha(int(255 * amount))
        screen.blit(self._fade_surf, (0, 0))

    def _card_background(self, filename: str) -> pygame.Surface | None:
        if not filename:
            return None
        if filename not in self._card_bgs:
            img = self._load_image(filename)
            if img is not None:
                img = pygame.transform.smoothscale(img, (WIDTH, HEIGHT)).convert()
                shade = pygame.Surface((WIDTH, HEIGHT))
                shade.fill((8, 12, 20))
                shade.set_alpha(150)
                img.blit(shade, (0, 0))
            self._card_bgs[filename] = img
        return self._card_bgs[filename]

    def _draw_title_card(self, screen: pygame.Surface, title: str, subtitle: str, total: float,
                         card_image: str = "") -> None:
        bg = self._card_background(card_image)
        if bg is not None:
            screen.blit(bg, (0, 0))
        else:
            screen.fill((8, 12, 20))
        t = self.phase_t
        k = max(0.0, min(1.0, t / 0.9, (total - t) / 0.9))
        title_surf = self.title_font.render(title, True, (245, 235, 205))
        sub_surf = self.font.render(subtitle, True, (185, 175, 150))
        title_surf.set_alpha(int(255 * k))
        sub_surf.set_alpha(int(255 * k))
        cx, cy = WIDTH // 2, HEIGHT // 2
        screen.blit(title_surf, (cx - title_surf.get_width() // 2, cy - 50))
        line = pygame.Surface((420, 2))
        line.fill((110, 95, 62))
        line.set_alpha(int(255 * k))
        screen.blit(line, (cx - 210, cy + 12))
        screen.blit(sub_surf, (cx - sub_surf.get_width() // 2, cy + 30))

    def _draw_location_tag(self, screen: pygame.Surface) -> None:
        if self.stage_time > 5.0:
            return
        k = max(0.0, min(1.0, self.stage_time / 0.8, (5.0 - self.stage_time) / 0.8))
        text = self.stage.location
        shadow = self.title_font.render(text, True, (10, 16, 26))
        main = self.title_font.render(text, True, (246, 240, 222))
        shadow.set_alpha(int(200 * k))
        main.set_alpha(int(255 * k))
        screen.blit(shadow, (42, 34))
        screen.blit(main, (40, 32))

    def _draw_hint(self, screen: pygame.Surface) -> None:
        if self.phase != "play":
            return
        text = "하인을 따라 성 정문으로 이동하세요  |  ←/→ 이동   Shift 달리기   W/↑ 문 열기   ESC 건너뛰기"
        shadow = self.small_font.render(text, True, (10, 16, 26))
        main = self.small_font.render(text, True, (236, 242, 252))
        x = WIDTH // 2 - main.get_width() // 2
        screen.blit(shadow, (x + 1, HEIGHT - 39))
        screen.blit(main, (x, HEIGHT - 40))