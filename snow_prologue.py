"""
설원 프롤로그 씬 - 1막 "도착과 위화감" 도입부

  (팀의 prologue_scene.py 와는 별개의 파일입니다. 그쪽은 집무실/성채 도착 장면입니다.)

  설산 지대(장면 1)  →  설원(장면 2)  →  성벽 도착  →  본편 탐색 씬

- 횡스크롤 시차(패럴랙스) 배경: 레이어마다 이동 비율(factor)이 달라서 걸을수록 원근감이 생깁니다.
- 눈 내리는 효과(SnowField), 필립의 독백(양피지 말풍선), 장면 전환 페이드 포함.
- 에셋 위치: assets/Prologue/*.png  (없으면 경고만 출력하고 단색 배경으로 계속 실행)

[MainStory_game.py 연결 방법]
    prologue = SnowPrologueScene(font, title_font, animator, scroll_ui)
    ...
    prologue.handle_event(event)   # ESC 로 건너뛰면 "done" 반환
    prologue.update(dt); prologue.draw(screen)
    if prologue.finished: -> 본편 탐색 씬으로 전환
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

import pygame

if TYPE_CHECKING:  # 타입 힌트 전용 (실행 시 import 하지 않음)
    from castle_map_data import ScrollUIAssets


# ==============================================================================
# [설정] 값을 바꿔가며 분위기/속도를 조절하세요
# ==============================================================================
WIDTH, HEIGHT = 1280, 720
MOVE_SPEED = 260.0           # 걷기 속도 (px/초)
RUN_SPEED = 420.0            # Shift 달리기 속도
CAMERA_FOLLOW = 7.0          # 카메라가 주인공을 따라가는 부드러움 (클수록 빠름)
CAMERA_LEAD = 0.42           # 주인공이 화면 가로 몇 % 위치에 오도록 할지

INTRO_T = 3.6                # 막 제목 카드 시간(초)
CARD_T = 3.0                 # 장면 전환 카드 시간(초)
FADE_T = 1.0                 # 페이드 인/아웃 시간(초)
TYPE_SPEED = 46.0            # 대사 글자 표시 속도 (글자/초)

BASE_DIR = Path(__file__).resolve().parent
PROLOGUE_ASSET_DIR = BASE_DIR / "assets" / "Prologue"


# ==============================================================================
# [데이터 구조]
# ==============================================================================
@dataclass
class LayerSpec:
    filename: str
    factor: float            # 0 = 화면 고정(하늘), 1 = 월드와 같은 속도(걷는 땅), 작을수록 멀리 있는 느낌
    opaque: bool = False     # 투명 부분이 없는 레이어(하늘 등)는 True → 더 빠르게 그려짐
    mirror: bool = True      # True: 좌우 반전해서 이어붙임 / False: 그대로 반복(이음새 없게 만든 이미지 전용)


@dataclass
class NarrationLine:
    speaker: str
    text: str


@dataclass
class NarrationTrigger:
    x: float                                  # 주인공이 이 x(월드 좌표)를 지나면 대사 시작
    lines: list[NarrationLine]
    then: str = ""                            # "finish" 면 대사가 끝난 뒤 프롤로그 종료
    fired: bool = False


@dataclass
class StageDef:
    key: str
    location: str                             # 화면 왼쪽 위에 잠깐 표시되는 장소 이름
    card_title: str                           # 장면 전환 카드 제목
    card_subtitle: str
    world_w: int                              # 장면 전체 가로 길이(px)
    floor_y: int                              # 주인공 발이 닿는 y
    start_x: float
    layers: list[LayerSpec]
    triggers: list[NarrationTrigger]
    snow_count: int
    snow_wind: float
    snow_colors: tuple[tuple[int, int, int], tuple[int, int, int]]   # (멀리 있는 눈, 가까운 눈)
    fallback_color: tuple[int, int, int]
    wall_file: str | None = None              # 월드 오른쪽 끝에 세우는 성벽 이미지
    end_to_next: bool = False                 # 끝까지 걸어가면 다음 장면으로
    haze_strength: int = 0                    # 끝으로 갈수록 짙어지는 눈안개 (0~255)
    card_image: str = ""                      # 장면 전환 카드 뒤에 어둡게 깔 그림


def build_stage_defs() -> list[StageDef]:
    """장면 구성. 배경 한 장이 한 화면이고, 좌우로 걸어서 지나간다.

    배경을 바꾸려면 LayerSpec 의 파일 이름만, 대사는 NarrationTrigger 안을 고치면 된다.
    NarrationTrigger 의 첫 숫자는 '플레이어가 이 x를 지나면 대사가 나온다'는 뜻이다.
    """
    approach = StageDef(
        key="approach",
        location="성 앞 길",
        card_title="1막  도착과 위화감",
        card_subtitle="“너무 깔끔하게 끝난 사건”",
        world_w=1280,
        floor_y=672,
        start_x=200.0,
        layers=[
            LayerSpec("p_approach.png", 1.00, opaque=True, mirror=False),   # 성벽 바깥 길
        ],
        triggers=[
            NarrationTrigger(430, [
                NarrationLine("필립", "눈보라를 뚫고 꼬박 이틀… 저 탑이 모란트 머서 자작의 성인가."),
                NarrationLine("필립", "연회에서 귀족이 독살당했다. 내가 들은 소식은 거기까지야."),
            ]),
            NarrationTrigger(830, [
                NarrationLine("필립", "사건 당일부터 아무도 성을 빠져나가지 못했다고 했지."),
            ]),
        ],
        snow_count=280,
        snow_wind=28.0,
        snow_colors=((206, 220, 240), (248, 251, 255)),
        fallback_color=(26, 32, 46),
        end_to_next=True,
    )

    garden = StageDef(
        key="garden",
        location="눈 덮인 정원",
        card_title="정  원",
        card_subtitle="분수대마저 얼어붙었다",
        world_w=1280,
        floor_y=672,
        start_x=200.0,
        layers=[
            LayerSpec("p_garden.png", 1.00, opaque=True, mirror=False),     # 눈 덮인 정원
        ],
        triggers=[
            NarrationTrigger(420, [
                NarrationLine("필립", "정원까지 통째로 눈에 파묻혔어. 길이 끊겼다는 말이 사실이었군."),
            ]),
            NarrationTrigger(820, [
                NarrationLine("필립", "이 추위에 손님들은 전부 성 안에 갇혀 있었겠지."),
                NarrationLine("필립", "그 말은… 범인도 아직 저 안에 있다는 뜻이야."),
            ]),
        ],
        snow_count=320,
        snow_wind=36.0,
        snow_colors=((206, 220, 240), (248, 251, 255)),
        fallback_color=(26, 32, 46),
        end_to_next=True,
        card_image="card_garden.png",
    )

    gate = StageDef(
        key="front_gate",
        location="성 정문",
        card_title="성  정문",
        card_subtitle="등불은 켜져 있으나, 문은 굳게 닫혀 있다",
        world_w=1280,
        floor_y=672,
        start_x=200.0,
        layers=[
            LayerSpec("p_gate.png", 1.00, opaque=True, mirror=False),       # 성 정문
        ],
        triggers=[
            NarrationTrigger(380, [
                NarrationLine("필립", "정문이다. 등불은 켜 두었는데 인기척이 없군."),
            ]),
            NarrationTrigger(700, [
                NarrationLine("필립", "이틀이나 지났으니 현장은 이미 정리됐겠지. 서둘러야 해."),
                NarrationLine("필립", "좋아. 사건의 진상이 무엇이든, 내 눈으로 직접 확인해 보자."),
            ], then="finish"),
        ],
        snow_count=360,
        snow_wind=48.0,
        snow_colors=((200, 214, 236), (248, 251, 255)),
        fallback_color=(24, 29, 42),
        card_image="card_gate.png",
    )
    return [approach, garden, gate]


# ==============================================================================
# [시차 배경 레이어]
# ==============================================================================
class ParallaxLayer:
    """1280x720 레이어를 가로로 무한 반복. 기본은 좌우 반전 이어붙이기(이음새가 생기지 않음).
    투명한 위/아래 줄은 잘라내서 그리기 비용을 줄입니다."""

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


# ==============================================================================
# [눈 내리는 효과]
# ==============================================================================
class SnowField:
    """가까운 눈은 크고 빠르게, 먼 눈은 작고 느리게. 카메라가 움직이면 눈도 시차를 두고 흘러감."""

    def __init__(self, count: int, wind: float, colors: tuple[tuple[int, int, int], tuple[int, int, int]], seed: int = 7) -> None:
        self.rnd = random.Random(seed)
        self.wind = wind
        self.far_color, self.near_color = colors
        # [x, y, depth(0~1), 흔들림 위상]
        self.flakes: list[list[float]] = [
            [self.rnd.uniform(0, WIDTH), self.rnd.uniform(0, HEIGHT), self.rnd.random(), self.rnd.uniform(0, 6.283)]
            for _ in range(count)
        ]
        self.t = 0.0

    def update(self, dt: float, cam_dx: float) -> None:
        self.t += dt
        gust = 1.0 + 0.45 * math.sin(self.t * 0.45)          # 바람이 세졌다 약해졌다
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
            size = 1 + int(depth * 3.2)                       # 1~4px
            color = self.far_color if depth < 0.45 else self.near_color
            pygame.draw.rect(screen, color, (int(x), int(y), size, size))


# ==============================================================================
# [텍스트 도우미]
# ==============================================================================
def wrap_text(text: str, font: pygame.font.Font, max_width: int) -> list[str]:
    lines: list[str] = []
    for para in text.split("\n"):
        current = ""
        for word in para.split(" "):
            test = f"{current} {word}".strip()
            if font.size(test)[0] <= max_width:
                current = test
            else:
                if current:
                    lines.append(current)
                current = word
        lines.append(current)
    return lines or [text]


# ==============================================================================
# [프롤로그 씬]
# ==============================================================================
class SnowPrologueScene:
    def __init__(
        self,
        font: pygame.font.Font,
        title_font: pygame.font.Font,
        animator,                                   # castle_map_data.CharacterAnimator 와 같은 인터페이스
        scroll_ui: "ScrollUIAssets | None" = None,
        asset_dir: Path = PROLOGUE_ASSET_DIR,
    ) -> None:
        self.font = font
        self.title_font = title_font
        self.small_font = pygame.font.SysFont("malgungothic", 16)
        self.animator = animator
        self.scroll_ui = scroll_ui
        self.asset_dir = asset_dir

        self.stage_defs = build_stage_defs()
        self.stage_idx = 0
        self.finished = False

        self.phase = "intro"          # intro | play | fade_out | card | fade_in
        self.phase_t = 0.0
        self.fade_next = ""           # fade_out 이 끝난 뒤 할 일: "next" | "finish"
        self.time = 0.0
        self.stage_time = 0.0

        self._fade_surf = pygame.Surface((WIDTH, HEIGHT))
        self._fade_surf.fill((8, 12, 20))
        self._haze_surf = pygame.Surface((WIDTH, HEIGHT))
        self._haze_surf.fill((226, 235, 248))
        self._box_cache: dict[tuple[int, int], pygame.Surface | None] = {}
        self._card_bgs: dict[str, pygame.Surface | None] = {}

        self.active: NarrationTrigger | None = None
        self.line_idx = 0
        self.text_t = 0.0

        self.layers: list[ParallaxLayer] = []
        self.wall_img: pygame.Surface | None = None
        self.snow: SnowField | None = None
        self.px = 0.0
        self.facing = "right"
        self.cam_x = 0.0
        self._prev_cam = 0.0

        self._load_stage(0)

    # ------------------------------------------------------------------ 장면 로딩
    @property
    def stage(self) -> StageDef:
        return self.stage_defs[self.stage_idx]

    def _load_image(self, filename: str) -> pygame.Surface | None:
        path = self.asset_dir / filename
        if not path.exists():
            print(f"[프롤로그] 에셋 없음(건너뜀): {path}")
            return None
        return pygame.image.load(str(path)).convert_alpha()

    def _load_stage(self, idx: int) -> None:
        self.stage_idx = idx
        st = self.stage
        self.layers = []
        for spec in st.layers:
            img = self._load_image(spec.filename)
            if img is None:
                continue
            img = pygame.transform.scale(img, (WIDTH, HEIGHT))      # 576x324 → 1280x720 (도트 유지)
            layer = ParallaxLayer(img, spec.factor, spec.opaque, spec.mirror)
            if layer.valid:
                self.layers.append(layer)

        self.wall_img = self._load_image(st.wall_file) if st.wall_file else None
        self.snow = SnowField(st.snow_count, st.snow_wind, st.snow_colors, seed=7 + idx)

        self.px = st.start_x
        self.facing = "right"
        self.cam_x = self._camera_target()
        self._prev_cam = self.cam_x
        self.active = None
        self.line_idx = 0
        self.stage_time = 0.0
        self.animator.set_state("idle", "right")

    def _begin_next_stage(self) -> None:
        if self.stage_idx + 1 < len(self.stage_defs):
            self._load_stage(self.stage_idx + 1)
        else:
            self.finished = True

    # ------------------------------------------------------------------ 이동 범위/카메라
    def _min_x(self) -> float:
        return 140.0

    def _max_x(self) -> float:
        st = self.stage
        if self.wall_img is not None:
            return st.world_w - self.wall_img.get_width() - 50.0     # 성벽 앞에서 멈춤
        return st.world_w - 120.0

    def _camera_target(self) -> float:
        target = self.px - WIDTH * CAMERA_LEAD
        return max(0.0, min(float(self.stage.world_w - WIDTH), target))

    # ------------------------------------------------------------------ 입력
    def handle_event(self, event: pygame.event.Event) -> str | None:
        """반환값: 'done'(건너뛰기) | None"""
        pressed_next = False
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.finished = True
                return "done"
            pressed_next = event.key in (pygame.K_e, pygame.K_SPACE, pygame.K_RETURN)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pressed_next = True

        if not pressed_next:
            return None

        if self.phase == "intro":
            self.phase_t = max(self.phase_t, INTRO_T)
        elif self.phase == "card":
            self.phase_t = max(self.phase_t, CARD_T)
        elif self.phase == "play" and self.active is not None:
            self._advance_narration()
        return None

    def _current_text(self) -> str:
        if self.active is None:
            return ""
        return self.active.lines[self.line_idx].text

    def _advance_narration(self) -> None:
        if self.active is None:
            return
        full = len(self._current_text())
        if int(self.text_t * TYPE_SPEED) < full:          # 아직 글자가 나오는 중이면 한 번에 다 보여주기
            self.text_t = full / TYPE_SPEED + 0.01
            return
        if self.line_idx + 1 < len(self.active.lines):
            self.line_idx += 1
            self.text_t = 0.0
            return
        finished_trigger = self.active
        self.active = None
        self.line_idx = 0
        if finished_trigger.then == "finish":
            self._start_fade_out("finish")

    def _start_fade_out(self, next_action: str) -> None:
        self.phase = "fade_out"
        self.phase_t = 0.0
        self.fade_next = next_action
        self.animator.set_state("idle", self.facing)

    # ------------------------------------------------------------------ 갱신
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

        # play
        self._update_world(dt, allow_input=True)
        self._check_triggers()

    def _update_world(self, dt: float, allow_input: bool) -> None:
        move = 0.0
        run = False
        if allow_input and self.active is None:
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

        self.px += move * (RUN_SPEED if run else MOVE_SPEED) * dt
        self.px = max(self._min_x(), min(self._max_x(), self.px))

        self._prev_cam = self.cam_x
        target = self._camera_target()
        self.cam_x += (target - self.cam_x) * min(1.0, CAMERA_FOLLOW * dt)

        self.animator.update(dt)
        if self.snow is not None:
            self.snow.update(dt, self.cam_x - self._prev_cam)
        self.text_t += dt
        self.stage_time += dt

    def _check_triggers(self) -> None:
        st = self.stage
        if self.active is None:
            for trig in st.triggers:
                if not trig.fired and self.px >= trig.x:
                    trig.fired = True
                    self.active = trig
                    self.line_idx = 0
                    self.text_t = 0.0
                    self.animator.set_state("idle", self.facing)
                    return
            if st.end_to_next and self.px >= st.world_w - 180:
                self._start_fade_out("next")

    # ------------------------------------------------------------------ 그리기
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

        if self.wall_img is not None:
            wall_x = st.world_w - self.wall_img.get_width() - int(self.cam_x)
            screen.blit(self.wall_img, (wall_x, HEIGHT - self.wall_img.get_height()))

        sprite = self.animator.get_current_frame()
        screen.blit(sprite, (int(self.px - self.cam_x - sprite.get_width() / 2), st.floor_y - sprite.get_height()))

        if self.snow is not None:
            self.snow.draw(screen)

        if st.haze_strength > 0:                                 # 성에 가까워질수록 눈안개가 짙어짐
            progress = max(0.0, min(1.0, (self.px - 1500.0) / max(1.0, self._max_x() - 1500.0)))
            alpha = int(st.haze_strength * progress * progress)
            if alpha > 0:
                self._haze_surf.set_alpha(alpha)
                screen.blit(self._haze_surf, (0, 0))

        self._draw_location_tag(screen)
        if self.active is not None and self.phase == "play":
            self._draw_narration(screen)
        else:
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
        """장면 전환 카드 뒤에 깔 그림. 한 번만 불러서 어둡게 만들어 둔다."""
        if not filename:
            return None
        if filename not in self._card_bgs:
            img = self._load_image(filename)
            if img is not None:
                img = pygame.transform.smoothscale(img, (WIDTH, HEIGHT)).convert()
                shade = pygame.Surface((WIDTH, HEIGHT))
                shade.fill((8, 12, 20))
                shade.set_alpha(150)                 # 글씨가 읽히도록 눌러 준다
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
        k = max(0.0, min(1.0, t / 0.9, (total - t) / 0.9))        # 서서히 나타났다 사라짐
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
        if self.phase != "play" or self.stage_time > 9.0 or self.stage_idx > 0:
            return
        text = "←/→ 이동   Shift 달리기   E · Space · 클릭: 대사 넘기기   ESC: 건너뛰기"
        shadow = self.small_font.render(text, True, (10, 16, 26))
        main = self.small_font.render(text, True, (236, 242, 252))
        x = WIDTH // 2 - main.get_width() // 2
        screen.blit(shadow, (x + 1, HEIGHT - 39))
        screen.blit(main, (x, HEIGHT - 40))

    def _box_surface(self, w: int, h: int) -> pygame.Surface | None:
        key = (w, h)
        if key not in self._box_cache:
            surf = self.scroll_ui.get_parchment((w, h)) if self.scroll_ui is not None else None
            self._box_cache[key] = surf
        return self._box_cache[key]

    def _draw_narration(self, screen: pygame.Surface) -> None:
        assert self.active is not None
        st = self.stage
        line = self.active.lines[self.line_idx]
        wrapped = wrap_text(line.text, self.font, 640)
        box_w = 840
        box_h = max(150, len(wrapped) * 30 + 104)

        # 주인공 머리 위에 띄움 (캐릭터가 가려지지 않게)
        sprite = self.animator.get_current_frame()
        bbox = sprite.get_bounding_rect()
        head_x = int(self.px - self.cam_x)
        head_top = st.floor_y - sprite.get_height() + bbox.y
        box_x = max(16, min(WIDTH - box_w - 16, head_x - box_w // 2))
        box_y = max(70, head_top - box_h - 30)

        bg = self._box_surface(box_w, box_h)
        if bg is not None:
            screen.blit(bg, (box_x, box_y))
        else:                                                     # 양피지 이미지가 없을 때의 대체 상자
            pygame.draw.rect(screen, (235, 215, 175), (box_x, box_y, box_w, box_h), border_radius=10)
            pygame.draw.rect(screen, (110, 65, 25), (box_x, box_y, box_w, box_h), 2, border_radius=10)

        # 말풍선 꼬리 (주인공 모자 쪽을 가리킴)
        tail_x = max(box_x + 90, min(box_x + box_w - 90, head_x))
        tail = [(tail_x - 12, box_y + box_h - 20), (tail_x + 12, box_y + box_h - 20), (head_x, head_top - 6)]
        pygame.draw.polygon(screen, (235, 218, 185), tail)
        pygame.draw.polygon(screen, (110, 65, 25), tail, 2)

        ink_title = (85, 30, 15)
        ink_body = (40, 24, 15)
        header = f"{line.speaker}  ({self.line_idx + 1}/{len(self.active.lines)})"
        screen.blit(self.small_font.render(header, True, ink_title), (box_x + 92, box_y + 34))

        remaining = int(self.text_t * TYPE_SPEED)                 # 타자 효과
        ty = box_y + 62
        for row in wrapped:
            if remaining <= 0:
                break
            shown = row[:remaining]
            remaining -= len(row)
            screen.blit(self.font.render(shown, True, ink_body), (box_x + 92, ty))
            ty += 30

        if int(self.text_t * TYPE_SPEED) >= len(line.text):
            blink = 0.5 + 0.5 * math.sin(self.time * 6.0)
            hint = self.small_font.render("E / Space ▶", True, ink_title)
            hint.set_alpha(int(120 + 135 * blink))
            screen.blit(hint, (box_x + box_w - hint.get_width() - 96, box_y + box_h - 54))
