from __future__ import annotations

import math
import random
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Callable

import pygame

from castle_map_data import (
    CHARACTER_DIR,
    SCALE,
    load_character_animator,
)
from ui.dialogue import DEFAULT_CHARS_PER_SEC, TypewriterState, UITheme, draw_speech_box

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
ACT1_CARD_T = 2.4            # 프롤로그 종료 직후 1막 타이틀 카드 표시 시간
FADE_T = 0.8
TYPEWRITER_CPS = DEFAULT_CHARS_PER_SEC

ACT1_TITLE = "1막  도착과 위화감"
ACT1_SUBTITLE = "“너무 깔끔하게 끝난 사건”"

FOLLOW_DISTANCE = 145.0      # 하인이 플레이어보다 앞서가는 거리
DEADZONE = 20.0
SERVANT_EXIT_SPEED = 145.0   # 하인이 왼쪽으로 퇴장하는 속도
GATE_DOOR_CENTER_X = 819.0   # castle_map_data.py 의 door_garden_to_lobby_a 중앙 좌표
GUARD_SCALE = 0.75           # 경비병 크기 배율
GUARD_OFFSET_X = 145.0       # 정문 중심 기준 좌/우 경비병 거리
GUARD_TALK_GAP = 105.0       # 왼쪽 경비병 앞 필립이 멈출 거리
CALL_LINE = "빨리 가셔야합니다!!"

BASE_DIR = Path(__file__).resolve().parent
PROLOGUE_ASSET_DIR = BASE_DIR / "assets" / "Prologue"


# ==============================================================================
# [대사 스크립트 데이터]
# ==============================================================================
@dataclass(frozen=True)
class PrologueGateLine:
    stage_key: str           # "approach" | "garden" | "front_gate"
    speaker_key: str         # "philip" | "servant" | "guard_left" | "guard_right"
    speaker_label: str       # "필립" | "하인" | "경비병"
    text: str
    servant_exit_left_after: bool = False
    requires_reach_guard: bool = False
    enter_castle_after: bool = False


STAGE_DIALOGUE_LINES: tuple[PrologueGateLine, ...] = (
    # [성 앞 길]
    PrologueGateLine("approach", "philip", "필립", "이틀이나 걸렸군.. 이 정도의 폭설은 처음인걸"),
    PrologueGateLine("approach", "servant", "하인", "유례없는 폭설에 다리가 끊겨 이 영지는 완전히 고립되었습니다."),
    PrologueGateLine("approach", "philip", "필립", "흠.. 그렇다면 이 성에서 아무도 나가지 못했겠군"),
    PrologueGateLine("approach", "servant", "하인", "그것은 저택의 사람에게 물어보시면 자세하게 알 수 있을 겁니다."),
    PrologueGateLine("approach", "servant", "하인", "이쪽으로 오시죠 안내하겠습니다."),
    # [눈 덮인 정원]
    PrologueGateLine("garden", "philip", "필립", "살인 사건이라고 했지 누가 죽었다고 하던가?"),
    PrologueGateLine("garden", "servant", "하인", "헨리 마크로프트 자작님이십니다."),
    PrologueGateLine("garden", "philip", "필립", "뭐 특별한 게 있는 귀족이었나?"),
    PrologueGateLine("garden", "servant", "하인", "평판이 굉장히 안 좋았습니다, 영민을 수탈하는 악덕귀족이었다는군요"),
    PrologueGateLine("garden", "philip", "필립", "그렇군.. 죽이고 싶은 사람이 많았겠어"),
    PrologueGateLine("garden", "servant", "하인", "곧 정문 앞입니다."),
    # [성 정문]
    PrologueGateLine("front_gate", "servant", "하인", "저는 여기까지 안내하도록 하겠습니다."),
    PrologueGateLine("front_gate", "servant", "하인", "부디 진상을 밝혀주시길 바랍니다."),
    PrologueGateLine("front_gate", "philip", "필립", "수고했네, 걱정하지말게"),
    PrologueGateLine(
        "front_gate",
        "philip",
        "필립",
        "난 의뢰를 해결 못한 적이 없거든",
        servant_exit_left_after=True,
    ),
    # [하인 퇴장 -> 필립 이동 -> 왼쪽 경비병 앞 정지 & 대화 -> 성 내부 전환]
    PrologueGateLine(
        "front_gate",
        "guard_left",
        "경비병",
        "필립경이십니까, 소식은 전달받았습니다.",
        requires_reach_guard=True,
    ),
    PrologueGateLine("front_gate", "philip", "필립", "그래 내가 필립일세"),
    PrologueGateLine("front_gate", "guard_left", "경비병", "제가 영주님께 안내해드리겠습니다"),
    PrologueGateLine(
        "front_gate",
        "guard_left",
        "경비병",
        "이쪽으로 따라오시죠",
        enter_castle_after=True,
    ),
)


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
    # [AI: Claude] 시작 - 김병준: StageDef.card_image 필드
    card_image: str = ""
    # [AI] 끝


# [AI: Claude] 시작 - 김병준: build_stage_defs() - 하인이 성 앞 길 → 정원 → 성 정문 문 앞까지 안내하는 스테이지 구성
def build_stage_defs() -> list[StageDef]:
    """하인이 성 앞 길 → 정원 → 성 정문 문 앞까지 안내하는 구성."""
    approach = StageDef(
        key="approach",
        location="성 앞 길",
        card_title="프롤로그",
        card_subtitle="폭설에 고립된 변방의 성채로 향하다",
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
# [AI] 끝


# ==============================================================================
# [시차 배경 레이어 & 눈 효과]
# ==============================================================================
# [AI: Claude] 시작 - 김병준: ParallaxLayer, SnowField - 설산/설원 시차 배경 및 눈 파티클 효과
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
    def __init__(
        self,
        count: int,
        wind: float,
        colors: tuple[tuple[int, int, int], tuple[int, int, int]],
        seed: int = 7,
    ) -> None:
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
# [AI] 끝


# ==============================================================================
# [성 정문 안내 프롤로그 씬]
# ==============================================================================
# [AI: Gemini] 시작 - 홍준서: SnowPrologueScene - 프롤로그 스테이지/페이즈 전환·대화·렌더링 통합
class SnowPrologueScene:
    def __init__(
        self,
        font: pygame.font.Font,
        title_font: pygame.font.Font,
        animator,
        scroll_ui: "ScrollUIAssets | None" = None,
        speech_box_fn: Callable[..., None] | None = None,
        asset_dir: Path = PROLOGUE_ASSET_DIR,
        act1_on_finish: bool = True,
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
        self.guard_animator = self._load_guard_animator()
        self.scroll_ui = scroll_ui
        self.speech_box_fn = speech_box_fn or draw_speech_box
        self.asset_dir = asset_dir
        self.act1_on_finish = act1_on_finish

        self.stage_defs = build_stage_defs()
        self.stage_idx = 0
        self.finished = False

        # intro | play | fade_out | card | fade_in | act1_card
        self.phase = "intro"
        self.phase_t = 0.0
        self.fade_next = ""
        self.time = 0.0
        self.stage_time = 0.0

        self.dialogue_typewriter = TypewriterState(chars_per_sec=TYPEWRITER_CPS)
        self.call_typewriter = TypewriterState(chars_per_sec=TYPEWRITER_CPS)
        self._was_offscreen = False

        self.line_idx: int = 0
        self.dialogue_active: bool = False
        self.servant_visible: bool = True
        self.servant_exiting_left: bool = False
        self.waiting_for_guard_approach: bool = False
        self.locked_at_guard: bool = False

        self.guard_left_x: float = GATE_DOOR_CENTER_X - GUARD_OFFSET_X
        self.guard_right_x: float = GATE_DOOR_CENTER_X + GUARD_OFFSET_X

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

        self.start()

    def start(self) -> None:
        """씬을 처음부터 다시 시작한다."""
        self.finished = False
        self.phase = "intro"
        self.phase_t = 0.0
        self.fade_next = ""
        self.time = 0.0
        self._load_stage(0)

    def _load_guard_animator(self):
        for name in ("guard", "soldier", "castle_guard"):
            p = CHARACTER_DIR / f"{name}_idle.png"
            if p.exists():
                try:
                    return load_character_animator(
                        character_name=name,
                        char_dir=CHARACTER_DIR,
                        scale=SCALE * GUARD_SCALE,
                    )
                except Exception:
                    pass
        return None

    def _guard_facing(self, side: str) -> str:
        """대화 중인 경비병만 필립(왼쪽)을 바라보게 한다."""
        line = self.current_line
        if line is not None and self.phase == "play":
            if side == "left" and line.speaker_key == "guard_left":
                return "left"
            if side == "right" and line.speaker_key == "guard_right":
                return "left"
        return "left" if side == "left" else "right"

    def _guard_frame(self, side: str) -> pygame.Surface | None:
        base_frame = self.animator.get_current_frame()
        gw = max(24, int(base_frame.get_width() * GUARD_SCALE))
        gh = max(24, int(base_frame.get_height() * GUARD_SCALE))
        facing = self._guard_facing(side)

        if self.guard_animator is not None:
            frame = self.guard_animator.get_current_frame()
            if frame.get_size() != (gw, gh):
                frame = pygame.transform.scale(frame, (gw, gh))
            # 원본 프레임이 오른쪽을 바라보는 기준일 때:
            # facing == "left"(필립 쪽)이면 좌우 반전, facing == "right"면 원본 유지
            if facing == "left":
                return pygame.transform.flip(frame, True, False)
            return frame
        return None

    @property
    def stage(self) -> StageDef:
        return self.stage_defs[self.stage_idx]

    @property
    def current_line(self) -> PrologueGateLine | None:
        if not self.dialogue_active:
            return None
        if 0 <= self.line_idx < len(STAGE_DIALOGUE_LINES):
            line = STAGE_DIALOGUE_LINES[self.line_idx]
            if line.stage_key == self.stage.key:
                return line
        return None

    def _first_line_index_for_stage(self, stage_key: str) -> int | None:
        for i, line in enumerate(STAGE_DIALOGUE_LINES):
            if line.stage_key == stage_key:
                return i
        return None

    def _activate_line(self, line: PrologueGateLine) -> None:
        self.dialogue_active = True
        self.waiting_for_guard_approach = False
        self.dialogue_typewriter.set_text(line.text, reveal_first_char=True)

        self.animator.set_state("idle", self.facing)
        if self.servant_visible:
            self.servant_animator.set_state("idle", "left" if self.px < self.servant_x else "right")

        if line.speaker_key == "philip":
            target_x = self.guard_left_x if self.locked_at_guard else self.servant_x
            self.facing = "right" if target_x >= self.px else "left"
            self.animator.set_state("idle", self.facing)
        elif line.speaker_key == "servant" and self.servant_visible:
            self.servant_animator.set_state("idle", "left" if self.px < self.servant_x else "right")
        elif line.speaker_key in ("guard_left", "guard_right"):
            self.facing = "right"
            self.animator.set_state("idle", "right")

    def _ensure_stage_dialogue_ready(self) -> None:
        if self.waiting_for_guard_approach or self.servant_exiting_left:
            return
        if 0 <= self.line_idx < len(STAGE_DIALOGUE_LINES):
            line = STAGE_DIALOGUE_LINES[self.line_idx]
            if line.stage_key == self.stage.key and not line.requires_reach_guard:
                self.dialogue_active = True
                if self.dialogue_typewriter.full_text != line.text:
                    self.dialogue_typewriter.set_text(line.text, reveal_first_char=True)
                elif self.dialogue_typewriter.progress < 1.0 and len(line.text) > 0:
                    self.dialogue_typewriter.progress = 1.0

    def _load_image(self, filename: str) -> pygame.Surface | None:
        path = self.asset_dir / filename
        if not path.exists():
            return None
        return pygame.image.load(str(path)).convert_alpha()

    def _stop_x_for_stage(self) -> float:
        """현재 스테이지에서 하인이 먼저 도착해 멈춰 기다릴 x 좌표."""
        if self.stage.is_final_gate:
            return self.guard_left_x - 165.0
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

        self.guard_left_x = GATE_DOOR_CENTER_X - GUARD_OFFSET_X
        self.guard_right_x = GATE_DOOR_CENTER_X + GUARD_OFFSET_X

        self.servant_visible = True
        self.servant_exiting_left = False
        self.waiting_for_guard_approach = False
        self.locked_at_guard = False

        self.px = st.start_x
        self.servant_x = min(self._stop_x_for_stage(), self.px + FOLLOW_DISTANCE)
        self.facing = "right"
        self.cam_x = self._camera_target()
        self._prev_cam = self.cam_x
        self.stage_time = 0.0
        self._was_offscreen = False
        self.call_typewriter.reset()
        self.animator.set_state("idle", "right")
        self.servant_animator.set_state("idle", "right")

        first_idx = self._first_line_index_for_stage(st.key)
        if first_idx is not None:
            self.line_idx = first_idx
            self._activate_line(STAGE_DIALOGUE_LINES[first_idx])
        else:
            self.dialogue_active = False
            self.dialogue_typewriter.reset()

    def _begin_next_stage(self) -> None:
        if self.stage_idx + 1 < len(self.stage_defs):
            self._load_stage(self.stage_idx + 1)
        else:
            self._enter_act1_or_finish()

    def _enter_act1_or_finish(self) -> None:
        self.animator.set_state("idle", "right")
        if self.act1_on_finish:
            self.phase = "act1_card"
            self.phase_t = 0.0
        else:
            self.finished = True

    def _min_x(self) -> float:
        return 110.0

    def _max_x(self) -> float:
        if self.stage.is_final_gate:
            return self.guard_left_x - GUARD_TALK_GAP
        return float(self.stage.world_w - 120)

    def _camera_target(self) -> float:
        target = self.px - WIDTH * CAMERA_LEAD
        return max(0.0, min(float(self.stage.world_w - WIDTH), target))

    def _advance_dialogue(self) -> None:
        if (
            self.phase != "play"
            or self.servant_exiting_left
            or self.waiting_for_guard_approach
        ):
            return

        line = self.current_line
        if line is None:
            return

        if not self.dialogue_typewriter.is_done:
            self.dialogue_typewriter.finish_now()
            return

        if line.servant_exit_left_after:
            self.servant_exiting_left = True
            self.servant_visible = True
            self.dialogue_active = False
            self.dialogue_typewriter.reset()
            self.facing = "right"
            self.animator.set_state("idle", "right")
            self.servant_animator.set_state("walk", "left")
            return

        if line.enter_castle_after:
            self.dialogue_active = False
            self.dialogue_typewriter.reset()
            self._start_fade_out("finish")
            return

        next_idx = self.line_idx + 1
        if next_idx < len(STAGE_DIALOGUE_LINES) and STAGE_DIALOGUE_LINES[next_idx].stage_key == self.stage.key:
            next_line = STAGE_DIALOGUE_LINES[next_idx]
            self.line_idx = next_idx
            if next_line.requires_reach_guard and not self.locked_at_guard:
                self.dialogue_active = False
                self.waiting_for_guard_approach = True
                self.dialogue_typewriter.reset()
            else:
                self._activate_line(next_line)
            return

        self.line_idx = next_idx
        self.dialogue_active = False
        self.dialogue_typewriter.reset()

    def handle_event(self, event: pygame.event.Event) -> str | None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self._enter_act1_or_finish()
                return "act1_card" if self.phase == "act1_card" else "done"
            if event.key in (pygame.K_e, pygame.K_SPACE, pygame.K_RETURN):
                if self.phase == "intro":
                    self.phase_t = max(self.phase_t, INTRO_T)
                elif self.phase == "card":
                    self.phase_t = max(self.phase_t, CARD_T)
                elif self.phase == "act1_card":
                    self.phase_t = max(self.phase_t, ACT1_CARD_T)
                elif self.phase == "play" and self.dialogue_active:
                    self._advance_dialogue()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.phase == "intro":
                self.phase_t = max(self.phase_t, INTRO_T)
            elif self.phase == "card":
                self.phase_t = max(self.phase_t, CARD_T)
            elif self.phase == "act1_card":
                self.phase_t = max(self.phase_t, ACT1_CARD_T)
            elif self.phase == "play" and self.dialogue_active:
                self._advance_dialogue()
        return None

    def _start_fade_out(self, next_action: str) -> None:
        if self.phase == "fade_out":
            return
        self.phase = "fade_out"
        self.phase_t = 0.0
        self.fade_next = next_action
        self.animator.set_state("idle", self.facing)
        if self.servant_visible:
            self.servant_animator.set_state("idle", "left")

    def update(self, dt: float) -> None:
        dt = min(dt, 0.05)
        self.time += dt

        if self.phase == "intro":
            self.phase_t += dt
            if self.phase_t >= INTRO_T:
                self.phase, self.phase_t = "fade_in", 0.0
                self._ensure_stage_dialogue_ready()
            return

        if self.phase == "card":
            self.phase_t += dt
            if self.phase_t >= CARD_T:
                self.phase, self.phase_t = "fade_in", 0.0
                self._ensure_stage_dialogue_ready()
            return

        if self.phase == "act1_card":
            self.phase_t += dt
            if self.phase_t >= ACT1_CARD_T:
                self.finished = True
            return

        if self.phase == "fade_out":
            self.phase_t += dt
            self._update_world(dt, allow_input=False)
            if self.phase_t >= FADE_T:
                if self.fade_next == "finish":
                    self._enter_act1_or_finish()
                else:
                    self._begin_next_stage()
                    if not self.finished and self.phase != "act1_card":
                        self.phase, self.phase_t = "card", 0.0
            return

        if self.phase == "fade_in":
            self.phase_t += dt
            self._update_world(dt, allow_input=False)
            if self.phase_t >= FADE_T:
                self.phase, self.phase_t = "play", 0.0
                self._ensure_stage_dialogue_ready()
            return

        if self.servant_exiting_left:
            self._update_world(dt, allow_input=False)
            self.servant_animator.set_state("walk", "left")
            self.servant_x -= SERVANT_EXIT_SPEED * dt
            s_w = self.servant_animator.get_current_frame().get_width()
            if self.servant_x - self.cam_x + s_w < -20.0 or self.servant_x < -float(s_w):
                self.servant_visible = False
                self.servant_exiting_left = False
                self.line_idx += 1
                if (
                    self.line_idx < len(STAGE_DIALOGUE_LINES)
                    and STAGE_DIALOGUE_LINES[self.line_idx].stage_key == self.stage.key
                ):
                    next_line = STAGE_DIALOGUE_LINES[self.line_idx]
                    if next_line.requires_reach_guard:
                        self.waiting_for_guard_approach = True
                        self.dialogue_active = False
                        self.dialogue_typewriter.reset()
                    else:
                        self._activate_line(next_line)
            return

        if self.dialogue_active or self.locked_at_guard:
            self._update_world(dt, allow_input=False)
            if self.dialogue_active:
                self._ensure_stage_dialogue_ready()
                self.dialogue_typewriter.update(dt)
            return

        self._update_world(dt, allow_input=True)

        guard_stop_x = self.guard_left_x - GUARD_TALK_GAP
        if self.waiting_for_guard_approach and self.px >= guard_stop_x:
            self.px = guard_stop_x
            self.waiting_for_guard_approach = False
            self.locked_at_guard = True
            self.facing = "right"
            self.animator.set_state("idle", "right")
            if self.line_idx < len(STAGE_DIALOGUE_LINES):
                self._activate_line(STAGE_DIALOGUE_LINES[self.line_idx])
            return

        if not self.stage.is_final_gate and self.px >= self.stage.world_w - 175.0:
            self._start_fade_out("next")
    # [AI] 끝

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

        if self.servant_visible and not self.servant_exiting_left:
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
        if self.servant_visible:
            self.servant_animator.update(dt)
        if self.guard_animator is not None:
            self.guard_animator.update(dt)
        if self.snow is not None:
            self.snow.update(dt, self.cam_x - self._prev_cam)
        self.stage_time += dt

        offside = self._is_servant_offscreen()
        if (
            offside is not None
            and self.phase == "play"
            and not self.dialogue_active
            and not self.servant_exiting_left
            and not self.waiting_for_guard_approach
            and not self.locked_at_guard
        ):
            if not self._was_offscreen:
                self.call_typewriter.set_text(CALL_LINE, reveal_first_char=True)
                self._was_offscreen = True
            self.call_typewriter.update(dt)
        else:
            self._was_offscreen = False
            self.call_typewriter.reset()

    # [AI: Gemini] 시작 - 홍준서: SnowPrologueScene - 말풍선 앵커·배경/경비병/페이드 렌더링 통합
    def _is_servant_offscreen(self) -> str | None:
        if not self.servant_visible:
            return None
        sprite = self.servant_animator.get_current_frame()
        sx = int(self.servant_x - self.cam_x - sprite.get_width() / 2)
        if sx + sprite.get_width() < 0:
            return "left"
        if sx > WIDTH:
            return "right"
        return None

    def _speaker_anchor_rect(self, speaker_key: str) -> pygame.Rect:
        floor_y = self.stage.floor_y
        if speaker_key == "philip":
            sprite = self.animator.get_current_frame()
            cx = self.px - self.cam_x
        elif speaker_key == "servant":
            sprite = self.servant_animator.get_current_frame()
            cx = self.servant_x - self.cam_x
        elif speaker_key == "guard_right":
            g = self._guard_frame("right")
            sprite = g if g is not None else self.servant_animator.get_current_frame()
            cx = self.guard_right_x - self.cam_x
        else:
            g = self._guard_frame("left")
            sprite = g if g is not None else self.servant_animator.get_current_frame()
            cx = self.guard_left_x - self.cam_x

        sx = int(cx - sprite.get_width() / 2)
        sy = floor_y - sprite.get_height()
        bbox = sprite.get_bounding_rect()
        if bbox.width > 0 and bbox.height > 0:
            return pygame.Rect(sx + bbox.x, sy + bbox.y, bbox.width, bbox.height)
        return pygame.Rect(sx, sy, sprite.get_width(), sprite.get_height())

    def _draw_distant_call_bubble(self, screen: pygame.Surface, side: str) -> None:
        if not self.call_typewriter.visible_text:
            return
        anchor_x = (WIDTH - 90) if side == "right" else 90
        anchor = pygame.Rect(anchor_x - 24, 420, 48, 80)
        self.speech_box_fn(
            screen,
            self.font,
            self.call_typewriter.full_text,
            anchor,
            bg_color=UITheme.prop_bubble_bg,
            border_color=UITheme.player_bubble_border,
            text_color=UITheme.text_color,
            speaker="하인 (멀리서)",
            typewriter=self.call_typewriter,
        )

    def _draw_guard_fallback(self, screen: pygame.Surface, center_x: float, floor_y: int) -> None:
        base_frame = self.animator.get_current_frame()
        gw = max(24, int(base_frame.get_width() * GUARD_SCALE))
        gh = max(24, int(base_frame.get_height() * GUARD_SCALE))
        sx = int(center_x - gw / 2)
        sy = floor_y - gh
        pygame.draw.rect(
            screen,
            (72, 86, 112),
            (sx + int(gw * 0.28), sy + int(gh * 0.34), int(gw * 0.44), int(gh * 0.62)),
            border_radius=5,
        )
        pygame.draw.circle(screen, (222, 198, 170), (sx + gw // 2, sy + int(gh * 0.22)), int(gw * 0.13))

    def draw(self, screen: pygame.Surface) -> None:
        if self.phase == "intro":
            st0 = self.stage_defs[0]
            self._draw_title_card(screen, st0.card_title, st0.card_subtitle, INTRO_T, st0.card_image)
            return
        if self.phase == "card":
            self._draw_title_card(screen, self.stage.card_title, self.stage.card_subtitle, CARD_T, self.stage.card_image)
            return
        if self.phase == "act1_card":
            self._draw_title_card(screen, ACT1_TITLE, ACT1_SUBTITLE, ACT1_CARD_T, "")
            return

        st = self.stage
        screen.fill(st.fallback_color)
        for layer in self.layers:
            layer.draw(screen, self.cam_x)

        if st.is_final_gate:
            for side, gx in (("left", self.guard_left_x), ("right", self.guard_right_x)):
                screen_cx = gx - self.cam_x
                g_sprite = self._guard_frame(side)
                if g_sprite is not None:
                    screen.blit(
                        g_sprite,
                        (int(screen_cx - g_sprite.get_width() / 2), st.floor_y - g_sprite.get_height()),
                    )
                else:
                    self._draw_guard_fallback(screen, screen_cx, st.floor_y)

        if self.servant_visible:
            s_sprite = self.servant_animator.get_current_frame()
            screen.blit(
                s_sprite,
                (int(self.servant_x - self.cam_x - s_sprite.get_width() / 2), st.floor_y - s_sprite.get_height()),
            )

        sprite = self.animator.get_current_frame()
        screen.blit(
            sprite,
            (int(self.px - self.cam_x - sprite.get_width() / 2), st.floor_y - sprite.get_height()),
        )

        if self.snow is not None:
            self.snow.draw(screen)

        line = self.current_line
        if line is not None and self.phase == "play" and not self.servant_exiting_left:
            is_philip = line.speaker_key == "philip"
            self.speech_box_fn(
                screen,
                self.font,
                line.text,
                self._speaker_anchor_rect(line.speaker_key),
                UITheme.player_bubble_bg if is_philip else UITheme.prop_bubble_bg,
                UITheme.player_bubble_border if is_philip else UITheme.prop_bubble_border,
                text_color=UITheme.text_color,
                speaker=line.speaker_label,
                typewriter=self.dialogue_typewriter,
            )

        offside = self._is_servant_offscreen()
        if (
            offside is not None
            and self.phase == "play"
            and not self.dialogue_active
            and not self.servant_exiting_left
            and not self.waiting_for_guard_approach
            and not self.locked_at_guard
        ):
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
    # [AI] 끝

    # [AI: Claude] 시작 - 김병준: _card_background() - 타이틀 카드 배경 이미지 로딩/캐싱/음영 처리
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
    # [AI] 끝

    # [AI: Claude] 시작 - 김병준: _draw_title_card() - 타이틀 카드 렌더링 (배경 이미지, 타이틀, 부제목, 페이드인/아웃)
    def _draw_title_card(
        self,
        screen: pygame.Surface,
        title: str,
        subtitle: str,
        total: float,
        card_image: str = "",
    ) -> None:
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
    # [AI] 끝

    # [AI: Gemini] 시작 - 홍준서: SnowPrologueScene - 위치 태그 및 하단 조작 힌트 렌더링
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
        if self.dialogue_active:
            action_hint = "대사 진행: Space / Enter / E / 클릭"
        elif self.servant_exiting_left:
            action_hint = "하인이 물러나는 중..."
        elif self.waiting_for_guard_approach:
            action_hint = "성 정문 앞 경비병에게 다가가세요 (→)"
        else:
            action_hint = "오른쪽으로 이동하여 계속 진행하세요 (→)"

        text = f"{action_hint}  |  ←/→ 이동   Shift 달리기   ESC 일시정지"
        shadow = self.small_font.render(text, True, (10, 16, 26))
        main = self.small_font.render(text, True, (236, 242, 252))
        x = WIDTH // 2 - main.get_width() // 2
        screen.blit(shadow, (x + 1, HEIGHT - 39))
        screen.blit(main, (x, HEIGHT - 40))
    # [AI] 끝