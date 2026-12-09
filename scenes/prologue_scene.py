from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
import math
from pathlib import Path
import random
from typing import Protocol
import pygame

try:
  from ui.dialogue import (
      UITheme as SharedUITheme,
      draw_speech_box as shared_draw_speech_box,
  )
except ImportError:
  SharedUITheme = None
  shared_draw_speech_box = None


# ==============================================================================
# [공통 기본 상수] - MainStory_game.py 기준 해상도 및 스프라이트 규격 유지
# ==============================================================================
WIDTH, HEIGHT = 1280, 720
FPS = 60
DEFAULT_FLOOR_Y = int(HEIGHT * 0.72)  # 518px
MOVE_SPEED = 260.0

FRAME_W = 128
FRAME_H = 128
SCALE = 2.0

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_ASSET_DIR = BASE_DIR / "assets"
DEFAULT_CHARACTERS_DIR = DEFAULT_ASSET_DIR / "characters"
DEFAULT_GANGSTER_DIR = DEFAULT_CHARACTERS_DIR / "Gangsters_1"
DEFAULT_PROLOGUE_DIR = DEFAULT_ASSET_DIR / "map" / "prologue"

SPEAKER_PHILIP = "필립"
SPEAKER_SERVANT = "하인"


class PrologueState(Enum):
    BLACK_INTRO = auto()
    OFFICE_INTRO = auto()
    SERVANT_ENTER = auto()
    OFFICE_DIALOGUE = auto()
    BLACK_TRANSITION = auto()
    CASTLE_VIEW = auto()
    CASTLE_EXIT = auto()
    COMPLETED = auto()


@dataclass(frozen=True)
class PrologueDialogueStep:
    speaker: str  # "player" | "servant" | "narrator"
    speaker_label: str
    text: str


# ==============================================================================
# [프롤로그 대사 데이터] - 출력 로직과 분리된 확정 스크립트
# ==============================================================================
OFFICE_INTRO_DIALOGUE: tuple[PrologueDialogueStep, ...] = (
    PrologueDialogueStep(
        speaker="player",
        speaker_label=SPEAKER_PHILIP,
        text="요 근래 내가 직접 나설 만한 사건이 없단 말이지…….",
    ),
    PrologueDialogueStep(
        speaker="player",
        speaker_label=SPEAKER_PHILIP,
        text="이렇게 눈이 내리는 날엔, 으레 흥미로운 사건이 생기기 마련인데.",
    ),
)

OFFICE_REQUEST_DIALOGUE: tuple[PrologueDialogueStep, ...] = (
    PrologueDialogueStep(
        speaker="servant",
        speaker_label=SPEAKER_SERVANT,
        text="실례합니다. 이곳이 필립 경의 거처가 맞습니까?",
    ),
    PrologueDialogueStep(
        speaker="player",
        speaker_label=SPEAKER_PHILIP,
        text="내가 필립일세. 의뢰를 하러 왔는가?",
    ),
    PrologueDialogueStep(
        speaker="servant",
        speaker_label=SPEAKER_SERVANT,
        text="예, 맞습니다. 북쪽 국경에 위치한 모란트 머서 자작님의 성에서 살인사건이 발생했습니다.",
    ),
    PrologueDialogueStep(
        speaker="servant",
        speaker_label=SPEAKER_SERVANT,
        text="필립 경의 명성을 익히 들은 왕실에서, 직접 사건의 진상을 밝혀 주시길 원하고 계십니다.",
    ),
    PrologueDialogueStep(
        speaker="player",
        speaker_label=SPEAKER_PHILIP,
        text="하하, 내 이름이 벌써 왕실까지 닿았는가? 하긴, 내가 좀 유능하긴 하지.",
    ),
    PrologueDialogueStep(
        speaker="servant",
        speaker_label=SPEAKER_SERVANT,
        text="부디 의뢰를 받아주시겠습니까?",
    ),
    PrologueDialogueStep(
        speaker="player",
        speaker_label=SPEAKER_PHILIP,
        text="유능한 해결사는 찾아온 의뢰를 마다하지 않는 법이지.",
    ),
    PrologueDialogueStep(
        speaker="servant",
        speaker_label=SPEAKER_SERVANT,
        text="감사합니다. 현재 폭설이 거세져 성으로 향하는 다리가 곧 끊길 우려가 있습니다. 지체 없이 출발하셔야 합니다.",
    ),
    PrologueDialogueStep(
        speaker="player",
        speaker_label=SPEAKER_PHILIP,
        text="알겠네. 당장 채비를 하지.",
    ),
    PrologueDialogueStep(
        speaker="player",
        speaker_label=SPEAKER_PHILIP,
        text="……그나저나 오늘 내리는 눈은 유난히 차갑군. 왠지 불길한 예감이 들어.",
    ),
)


@dataclass
class SnowParticle:
    x: float
    y: float
    speed_y: float
    drift_amp: float
    drift_freq: float
    phase: float
    radius: int
    alpha: int


@dataclass
class PrologueConfig:
    width: int = WIDTH
    height: int = HEIGHT
    floor_y: int = DEFAULT_FLOOR_Y
    office_floor_y: int = int(HEIGHT * 0.92)  # 662px (office.png 레드 카펫 위치)
    frame_w: int = FRAME_W
    frame_h: int = FRAME_H
    scale: float = SCALE
    servant_walk_speed: float = 175.0
    knock_duration: float = 1.15
    black_intro_hold: float = 0.85
    fade_duration: float = 0.75
    black_between_hold: float = 0.9
    castle_view_duration: float = 3.2
    snow_count: int = 130
    asset_dir: Path = DEFAULT_ASSET_DIR


# ==============================================================================
# [말풍선 UI 인터페이스 및 렌더러] - 본편 draw_speech_box / UITheme 통일
# ==============================================================================
class _FallbackUITheme:
    prop_bubble_bg = (27, 29, 37)
    prop_bubble_border = (190, 180, 155)
    player_bubble_bg = (35, 31, 48)
    player_bubble_border = (225, 190, 110)
    text_color = (245, 240, 225)
    name_color = (235, 205, 145)


def _wrap_bubble_text(text: str, font: pygame.font.Font, max_width: int) -> list[str]:
    """본편 UI와 동일한 글자 단위 줄바꿈."""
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
    return lines or [""]


def _fallback_draw_speech_box(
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
    padding_x = 20
    padding_y = 15
    name_height = 26 if speaker else 0

    text_lines = _wrap_bubble_text(message, font, max_width)
    line_height = font.get_linesize()
    text_height = line_height * len(text_lines)

    box_w = max(180, max(font.size(line)[0] for line in text_lines) + padding_x * 2)
    box_h = text_height + padding_y * 2 + name_height
    box_w = min(box_w, WIDTH - 32)

    box_x = anchor_rect.centerx - box_w // 2
    box_x = max(16, min(WIDTH - box_w - 16, box_x))

    box_y = anchor_rect.top - box_h - 20
    tail_direction = "up"
    if box_y < 16:
        box_y = anchor_rect.bottom + 20
        tail_direction = "down"

    box_y = max(16, min(HEIGHT - box_h - 16, box_y))
    box_rect = pygame.Rect(box_x, box_y, box_w, box_h)

    pygame.draw.rect(screen, bg_color, box_rect, border_radius=8)
    pygame.draw.rect(screen, border_color, box_rect, 2, border_radius=8)

    center_x = max(box_x + 18, min(box_x + box_w - 18, anchor_rect.centerx))
    if tail_direction == "up":
        points = [
            (center_x - 9, box_rect.bottom - 1),
            (center_x + 9, box_rect.bottom - 1),
            (anchor_rect.centerx, anchor_rect.top - 5),
        ]
    else:
        points = [
            (center_x - 9, box_rect.top + 1),
            (center_x + 9, box_rect.top + 1),
            (anchor_rect.centerx, anchor_rect.bottom + 5),
        ]

    pygame.draw.polygon(screen, bg_color, points)
    pygame.draw.polygon(screen, border_color, points, 2)

    text_y = box_y + padding_y
    if speaker:
        name_surface = font.render(speaker, True, (235, 205, 145))
        screen.blit(name_surface, (box_x + padding_x, text_y))
        text_y += name_height

    for line in text_lines:
        text_surface = font.render(line, True, text_color)
        screen.blit(text_surface, (box_x + padding_x, text_y))
        text_y += line_height


class DialogueRendererProtocol(Protocol):
    def draw_dialogue(
        self,
        screen: pygame.Surface,
        step: PrologueDialogueStep,
        anchor_rect: pygame.Rect,
        hint_text: str = "다음 [Space / Enter / 클릭]",
    ) -> None: ...


class SpeechBubbleDialogueRenderer:
    """본편과 동일한 말풍선(draw_speech_box) 스타일로 화자 머리 위에 대사를 출력한다."""

    def __init__(
        self,
        font: pygame.font.Font,
        theme: object | None = None,
        max_width: int = 460,
    ):
        self.font = font
        self.theme = theme or SharedUITheme or _FallbackUITheme
        self.max_width = max_width

    def draw_dialogue(
        self,
        screen: pygame.Surface,
        step: PrologueDialogueStep,
        anchor_rect: pygame.Rect,
        hint_text: str = "다음 [Space / Enter / 클릭]",
    ) -> None:
        if not step.text:
            return

        is_player = step.speaker == "player"
        if is_player:
            bg_color = getattr(self.theme, "player_bubble_bg", (35, 31, 48))
            border_color = getattr(self.theme, "player_bubble_border", (225, 190, 110))
        else:
            bg_color = getattr(self.theme, "prop_bubble_bg", (27, 29, 37))
            border_color = getattr(self.theme, "prop_bubble_border", (190, 180, 155))

        text_color = getattr(self.theme, "text_color", (245, 240, 225))
        draw_fn = shared_draw_speech_box or _fallback_draw_speech_box

        draw_fn(
            screen,
            self.font,
            step.text,
            anchor_rect,
            bg_color,
            border_color,
            text_color=text_color,
            speaker=step.speaker_label,
            max_width=self.max_width,
        )


# ==============================================================================
# [유틸리티 / 안전 리소스 로더]
# ==============================================================================
def _slice_strip(
    sheet: pygame.Surface,
    frame_w: int,
    frame_h: int,
    scale: float,
) -> list[pygame.Surface]:
    sheet_w, sheet_h = sheet.get_size()
    cols = max(1, sheet_w // frame_w)
    frames: list[pygame.Surface] = []
    for i in range(cols):
        rect = pygame.Rect(i * frame_w, 0, frame_w, min(frame_h, sheet_h))
        frame = sheet.subsurface(rect).copy()
        if scale != 1.0:
            frame = pygame.transform.scale(frame, (int(frame_w * scale), int(frame_h * scale)))
        frames.append(frame)
    return frames


def _build_placeholder_frames(
    frame_w: int,
    frame_h: int,
    scale: float,
    body_color: tuple[int, int, int],
    accent_color: tuple[int, int, int],
) -> list[pygame.Surface]:
    w = int(frame_w * scale)
    h = int(frame_h * scale)
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    torso = pygame.Rect(int(w * 0.36), int(h * 0.56), int(w * 0.28), int(h * 0.34))
    head_center = (w // 2, int(h * 0.49))
    pygame.draw.rect(surf, body_color, torso, border_radius=6)
    pygame.draw.circle(surf, accent_color, head_center, int(w * 0.09))
    pygame.draw.rect(surf, (20, 22, 28), torso, 2, border_radius=6)
    return [surf]


class SimpleSpriteAnimator:
    """프롤로그 NPC 및 폴백 캐릭터용 경량 애니메이터."""

    def __init__(
        self,
        idle_right: list[pygame.Surface],
        walk_right: list[pygame.Surface],
        idle_duration: float = 0.14,
        walk_duration: float = 0.09,
    ):
        self.animations = {
            "idle": {
                "right": idle_right,
                "left": [pygame.transform.flip(f, True, False) for f in idle_right],
                "frame_duration": idle_duration,
            },
            "walk": {
                "right": walk_right,
                "left": [pygame.transform.flip(f, True, False) for f in walk_right],
                "frame_duration": walk_duration,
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
        frames = anim[self.facing]
        if len(frames) <= 1:
            self.frame_index = 0
            return
        self.elapsed += dt
        duration = anim["frame_duration"]
        while self.elapsed >= duration:
            self.elapsed -= duration
            self.frame_index = (self.frame_index + 1) % len(frames)

    def get_current_frame(self) -> pygame.Surface:
        frames = self.animations[self.state][self.facing]
        return frames[self.frame_index % len(frames)]


def _load_sprite_frames(
    directory: Path,
    filename: str,
    frame_w: int,
    frame_h: int,
    scale: float,
) -> list[pygame.Surface] | None:
    path = directory / filename
    if not path.exists():
        return None
    try:
        sheet = pygame.image.load(str(path)).convert_alpha()
        return _slice_strip(sheet, frame_w, frame_h, scale)
    except (pygame.error, OSError):
        return None


def _build_fallback_office_bg(width: int, height: int, floor_y: int) -> pygame.Surface:
    surf = pygame.Surface((width, height))
    surf.fill((34, 42, 46))
    pygame.draw.rect(surf, (78, 30, 36), (0, floor_y, width, height - floor_y))
    pygame.draw.line(surf, (150, 140, 125), (0, floor_y), (width, floor_y), 3)
    door_rect = pygame.Rect(60, floor_y - 260, 150, 260)
    pygame.draw.rect(surf, (92, 62, 42), door_rect)
    pygame.draw.rect(surf, (185, 165, 130), door_rect, 4)
    shelf_rect = pygame.Rect(330, floor_y - 240, 190, 240)
    pygame.draw.rect(surf, (72, 48, 32), shelf_rect)
    pygame.draw.rect(surf, (130, 95, 62), shelf_rect, 3)
    for row_y in range(shelf_rect.top + 48, shelf_rect.bottom - 20, 52):
        pygame.draw.line(surf, (110, 78, 50), (shelf_rect.left + 8, row_y), (shelf_rect.right - 8, row_y), 3)
    return surf


def _build_fallback_castle_bg(width: int, height: int) -> pygame.Surface:
    surf = pygame.Surface((width, height))
    surf.fill((36, 52, 76))
    pygame.draw.polygon(surf, (72, 94, 122), [(0, height), (280, 230), (620, height)])
    pygame.draw.polygon(surf, (64, 84, 112), [(460, height), (920, 190), (width, height)])
    castle_body = pygame.Rect(width // 2 - 90, height // 2 - 40, 180, 150)
    pygame.draw.rect(surf, (52, 64, 82), castle_body)
    pygame.draw.polygon(
        surf,
        (210, 224, 240),
        [(castle_body.left - 10, castle_body.top), (castle_body.centerx, castle_body.top - 55), (castle_body.right + 10, castle_body.top)],
    )
    pygame.draw.rect(surf, (235, 175, 95), (castle_body.centerx - 12, castle_body.centery, 24, 38))
    return surf


def _load_background_image(
    path: Path,
    target_size: tuple[int, int],
    fallback_surface: pygame.Surface,
) -> tuple[pygame.Surface, bool]:
    """배경 이미지를 로드하고 실패 시 폴백 서피스를 반환한다. (서피스, 실제에셋로드여부)"""
    if path.exists():
        try:
            raw = pygame.image.load(str(path)).convert()
            scaled = pygame.transform.smoothscale(raw, target_size)
            return scaled, True
        except (pygame.error, OSError):
            pass
    return fallback_surface, False


def _resolve_characters_dir(asset_dir: Path) -> Path:
    candidates = [
        asset_dir / "characters",
        DEFAULT_CHARACTERS_DIR,
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def _resolve_prologue_dir(asset_dir: Path) -> Path:
    candidates = [
        asset_dir / "map" / "prologue",
        asset_dir / "prologue",
        DEFAULT_PROLOGUE_DIR,
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


# ==============================================================================
# [프롤로그 씬]
# ==============================================================================
class PrologueScene:
    """검은화면 -> 사무소(책장 독백/노크 및 하인 등장/의뢰 대화) -> 검은화면 -> 성 원경 -> 본편 전환."""

    def __init__(
        self,
        font: pygame.font.Font,
        title_font: pygame.font.Font | None = None,
        animator: object | None = None,
        theme: object | None = None,
        config: PrologueConfig | None = None,
        dialogue_renderer: DialogueRendererProtocol | None = None,
    ):
        self.font = font
        self.title_font = title_font or font
        self.config = config or PrologueConfig()
        self.theme = theme

        self.width = self.config.width
        self.height = self.config.height
        self.draw_w = int(self.config.frame_w * self.config.scale)
        self.draw_h = int(self.config.frame_h * self.config.scale)

        self.dialogue_renderer: DialogueRendererProtocol = (
            dialogue_renderer
            if dialogue_renderer is not None
            else SpeechBubbleDialogueRenderer(font, theme=theme)
        )

        # 새 캐릭터 에셋 폴더(assets/characters) 및 배경 폴더(assets/map/prologue) 연결
        self.characters_dir = _resolve_characters_dir(self.config.asset_dir)
        self.gangster_dir = self.characters_dir / "Gangsters_1"
        self.prologue_dir = _resolve_prologue_dir(self.config.asset_dir)

        fallback_office = _build_fallback_office_bg(self.width, self.height, self.config.floor_y)
        self.office_bg, self._has_office_asset = _load_background_image(
            self.prologue_dir / "office.png",
            (self.width, self.height),
            fallback_office,
        )
        self.active_floor_y = (
            self.config.office_floor_y if self._has_office_asset else self.config.floor_y
        )

        castle_zoom_size = (int(self.width * 1.10), int(self.height * 1.10))
        fallback_castle = _build_fallback_castle_bg(castle_zoom_size[0], castle_zoom_size[1])
        self.castle_bg, _ = _load_background_image(
            self.prologue_dir / "prologue_castle.png",
            castle_zoom_size,
            fallback_castle,
        )

        self.player_animator = self._create_player_animator(animator)
        self.servant_animator = self._create_servant_animator(self.player_animator)

        self.office_intro_steps: tuple[PrologueDialogueStep, ...] = OFFICE_INTRO_DIALOGUE
        self.office_dialogue_steps: tuple[PrologueDialogueStep, ...] = OFFICE_REQUEST_DIALOGUE

        self._rng = random.Random(2026)
        self.snow_particles: list[SnowParticle] = self._init_snow_particles()

        self.state = PrologueState.BLACK_INTRO
        self.state_elapsed = 0.0
        self.fade_alpha = 255.0
        self.castle_elapsed = 0.0

        self.player_x = 395.0
        self.servant_x = 30.0
        self.servant_target_x = 240.0
        self.servant_alpha = 0.0

        self.office_intro_idx = 0
        self.office_dialogue_idx = 0

        self.start()

    def set_dialogue_renderer(self, renderer: DialogueRendererProtocol) -> None:
        """외부 조원 UI 모듈의 대화창 렌더러로 런타임 교체할 수 있는 연결 지점."""
        self.dialogue_renderer = renderer

    def _create_player_animator(self, shared_animator: object | None) -> SimpleSpriteAnimator:
        # 1순위: assets/characters/philip_idle.png, philip_walk.png
        idle_frames = _load_sprite_frames(
            self.characters_dir, "philip_idle.png", self.config.frame_w, self.config.frame_h, self.config.scale
        )
        walk_frames = _load_sprite_frames(
            self.characters_dir, "philip_walk.png", self.config.frame_w, self.config.frame_h, self.config.scale
        )

        # 2순위: 외부 전달 애니메이터
        if (idle_frames is None or walk_frames is None) and shared_animator is not None and hasattr(shared_animator, "animations"):
            try:
                anims = shared_animator.animations
                if idle_frames is None:
                    idle_frames = [f.copy() for f in anims["idle"]["right"]]
                if walk_frames is None:
                    walk_frames = [f.copy() for f in anims["walk"]["right"]]
            except (KeyError, AttributeError, TypeError):
                pass

        # 3순위: 기존 Gangsters_1 폴백
        if idle_frames is None:
            idle_frames = _load_sprite_frames(
                self.gangster_dir, "Idle.png", self.config.frame_w, self.config.frame_h, self.config.scale
            )
        if walk_frames is None:
            walk_frames = _load_sprite_frames(
                self.gangster_dir, "Walk.png", self.config.frame_w, self.config.frame_h, self.config.scale
            )

        if idle_frames is None and walk_frames is not None:
            idle_frames = [walk_frames[0]]
        if walk_frames is None and idle_frames is not None:
            walk_frames = idle_frames
        if idle_frames is None or walk_frames is None:
            placeholder = _build_placeholder_frames(
                self.config.frame_w,
                self.config.frame_h,
                self.config.scale,
                body_color=(96, 86, 78),
                accent_color=(220, 195, 165),
            )
            idle_frames = placeholder
            walk_frames = placeholder
        return SimpleSpriteAnimator(idle_frames, walk_frames)

    def _create_servant_animator(self, fallback_player: SimpleSpriteAnimator) -> SimpleSpriteAnimator:
        # 1순위: assets/characters/male_servant_idle.png, male_servant_walk.png
        idle_frames = _load_sprite_frames(
            self.characters_dir, "male_servant_idle.png", self.config.frame_w, self.config.frame_h, self.config.scale
        )
        walk_frames = _load_sprite_frames(
            self.characters_dir, "male_servant_walk.png", self.config.frame_w, self.config.frame_h, self.config.scale
        )

        # 2순위: 기존 Gangsters_1 폴백
        if idle_frames is None:
            idle_frames = _load_sprite_frames(
                self.gangster_dir, "Idle_2.png", self.config.frame_w, self.config.frame_h, self.config.scale
            )
        if idle_frames is None:
            idle_frames = _load_sprite_frames(
                self.gangster_dir, "Idle.png", self.config.frame_w, self.config.frame_h, self.config.scale
            )
        if walk_frames is None:
            walk_frames = _load_sprite_frames(
                self.gangster_dir, "Walk.png", self.config.frame_w, self.config.frame_h, self.config.scale
            )

        if idle_frames is None:
            idle_frames = fallback_player.animations["idle"]["right"]
        if walk_frames is None:
            walk_frames = fallback_player.animations["walk"]["right"]

        return SimpleSpriteAnimator(idle_frames, walk_frames, idle_duration=0.15, walk_duration=0.10)

    def _init_snow_particles(self) -> list[SnowParticle]:
        particles: list[SnowParticle] = []
        for _ in range(self.config.snow_count):
            particles.append(
                SnowParticle(
                    x=self._rng.uniform(0.0, float(self.width)),
                    y=self._rng.uniform(0.0, float(self.height)),
                    speed_y=self._rng.uniform(110.0, 260.0),
                    drift_amp=self._rng.uniform(30.0, 85.0),
                    drift_freq=self._rng.uniform(1.2, 3.0),
                    phase=self._rng.uniform(0.0, math.tau),
                    radius=self._rng.choice([2, 2, 3, 4]),
                    alpha=self._rng.randint(150, 240),
                )
            )
        return particles

    def start(self) -> None:
        self.state = PrologueState.BLACK_INTRO
        self.state_elapsed = 0.0
        self.fade_alpha = 255.0
        self.castle_elapsed = 0.0

        self.player_x = 395.0
        self.player_animator.set_state("idle", "right")

        self.servant_x = 30.0
        self.servant_target_x = 240.0
        self.servant_alpha = 0.0
        self.servant_animator.set_state("idle", "right")

        self.office_intro_idx = 0
        self.office_dialogue_idx = 0

    @property
    def is_finished(self) -> bool:
        return self.state == PrologueState.COMPLETED

    @property
    def current_dialogue_step(self) -> PrologueDialogueStep | None:
        if self.state == PrologueState.OFFICE_INTRO and self.fade_alpha < 80:
            if 0 <= self.office_intro_idx < len(self.office_intro_steps):
                return self.office_intro_steps[self.office_intro_idx]
        elif self.state == PrologueState.OFFICE_DIALOGUE:
            if 0 <= self.office_dialogue_idx < len(self.office_dialogue_steps):
                return self.office_dialogue_steps[self.office_dialogue_idx]
        return None

    def _transition_to(self, next_state: PrologueState) -> None:
        self.state = next_state
        self.state_elapsed = 0.0

        if next_state == PrologueState.OFFICE_INTRO:
            self.fade_alpha = 255.0
            self.office_intro_idx = 0
            self.player_animator.set_state("idle", "right")
        elif next_state == PrologueState.SERVANT_ENTER:
            self.fade_alpha = 0.0
            self.servant_x = 30.0
            self.servant_alpha = 0.0
            self.servant_animator.set_state("idle", "right")
            self.player_animator.set_state("idle", "left")
        elif next_state == PrologueState.OFFICE_DIALOGUE:
            self.servant_alpha = 255.0
            self.servant_animator.set_state("idle", "right")
            self.player_animator.set_state("idle", "left")
            self.office_dialogue_idx = 0
        elif next_state == PrologueState.BLACK_TRANSITION:
            self.fade_alpha = 0.0
        elif next_state == PrologueState.CASTLE_VIEW:
            self.fade_alpha = 255.0
            self.castle_elapsed = 0.0
        elif next_state == PrologueState.CASTLE_EXIT:
            self.fade_alpha = 0.0
        elif next_state == PrologueState.COMPLETED:
            self.fade_alpha = 255.0

    def _advance_step(self) -> None:
        if self.state == PrologueState.BLACK_INTRO:
            self._transition_to(PrologueState.OFFICE_INTRO)
        elif self.state == PrologueState.OFFICE_INTRO:
            if self.fade_alpha > 40.0:
                self.fade_alpha = 0.0
                self.state_elapsed = self.config.fade_duration
            elif self.office_intro_idx + 1 < len(self.office_intro_steps):
                self.office_intro_idx += 1
            else:
                self._transition_to(PrologueState.SERVANT_ENTER)
        elif self.state == PrologueState.SERVANT_ENTER:
            self.servant_x = self.servant_target_x
            self._transition_to(PrologueState.OFFICE_DIALOGUE)
        elif self.state == PrologueState.OFFICE_DIALOGUE:
            if self.office_dialogue_idx + 1 < len(self.office_dialogue_steps):
                self.office_dialogue_idx += 1
            else:
                self._transition_to(PrologueState.BLACK_TRANSITION)
        elif self.state == PrologueState.BLACK_TRANSITION:
            self._transition_to(PrologueState.CASTLE_VIEW)
        elif self.state == PrologueState.CASTLE_VIEW:
            self._transition_to(PrologueState.CASTLE_EXIT)
        elif self.state == PrologueState.CASTLE_EXIT:
            self._transition_to(PrologueState.COMPLETED)

    def handle_event(self, event: pygame.event.Event) -> bool:
        """입력 처리. 프롤로그가 종료(스킵 포함)되면 True 반환."""
        if self.state == PrologueState.COMPLETED:
            return True

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_TAB):
                self._transition_to(PrologueState.COMPLETED)
                return True
            if event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_e):
                self._advance_step()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._advance_step()

        return self.is_finished

    def update(self, dt: float) -> bool:
        """상태 머신 및 애니메이션 업데이트. 종료 시 True 반환."""
        if self.state == PrologueState.COMPLETED:
            return True

        self.state_elapsed += dt
        self.player_animator.update(dt)
        self.servant_animator.update(dt)

        if self.state == PrologueState.BLACK_INTRO:
            self.fade_alpha = 255.0
            if self.state_elapsed >= self.config.black_intro_hold:
                self._transition_to(PrologueState.OFFICE_INTRO)

        elif self.state == PrologueState.OFFICE_INTRO:
            progress = min(1.0, self.state_elapsed / max(0.01, self.config.fade_duration))
            self.fade_alpha = 255.0 * (1.0 - progress)

        elif self.state == PrologueState.SERVANT_ENTER:
            if self.state_elapsed < self.config.knock_duration:
                self.servant_alpha = 0.0
                self.servant_animator.set_state("idle", "right")
            else:
                self.servant_animator.set_state("walk", "right")
                self.servant_alpha = min(255.0, self.servant_alpha + 420.0 * dt)
                self.servant_x += self.config.servant_walk_speed * dt
                if self.servant_x >= self.servant_target_x:
                    self.servant_x = self.servant_target_x
                    self._transition_to(PrologueState.OFFICE_DIALOGUE)

        elif self.state == PrologueState.OFFICE_DIALOGUE:
            self.fade_alpha = 0.0

        elif self.state == PrologueState.BLACK_TRANSITION:
            fade_t = self.config.fade_duration
            if self.state_elapsed < fade_t:
                self.fade_alpha = 255.0 * (self.state_elapsed / max(0.01, fade_t))
            else:
                self.fade_alpha = 255.0
                if self.state_elapsed >= fade_t + self.config.black_between_hold:
                    self._transition_to(PrologueState.CASTLE_VIEW)

        elif self.state in (PrologueState.CASTLE_VIEW, PrologueState.CASTLE_EXIT):
            self.castle_elapsed += dt
            self._update_snow(dt)
            if self.state == PrologueState.CASTLE_VIEW:
                progress = min(1.0, self.state_elapsed / max(0.01, self.config.fade_duration))
                self.fade_alpha = 255.0 * (1.0 - progress)
                if self.state_elapsed >= self.config.fade_duration + self.config.castle_view_duration:
                    self._transition_to(PrologueState.CASTLE_EXIT)
            else:
                progress = min(1.0, self.state_elapsed / max(0.01, self.config.fade_duration))
                self.fade_alpha = 255.0 * progress
                if progress >= 1.0:
                    self._transition_to(PrologueState.COMPLETED)

        return self.is_finished

    def _update_snow(self, dt: float) -> None:
        for p in self.snow_particles:
            wind = math.sin(self.castle_elapsed * p.drift_freq + p.phase) * p.drift_amp
            p.x += (wind - 65.0) * dt
            p.y += p.speed_y * dt
            if p.y > self.height + 8:
                p.y = -8.0
                p.x = self._rng.uniform(0.0, float(self.width))
            if p.x < -12:
                p.x += self.width + 24
            elif p.x > self.width + 12:
                p.x -= self.width + 24

    def _get_player_rect(self) -> pygame.Rect:
        y = int(self.active_floor_y - self.draw_h)
        return pygame.Rect(int(self.player_x), y, self.draw_w, self.draw_h)

    def _get_servant_rect(self) -> pygame.Rect:
        y = int(self.active_floor_y - self.draw_h)
        return pygame.Rect(int(self.servant_x), y, self.draw_w, self.draw_h)

    def _get_bubble_anchor_rect(self, speaker: str) -> pygame.Rect:
        """스프라이트 상단 투명 여백을 보정해 캐릭터 머리 바로 위를 가리키는 anchor_rect를 반환한다."""
        base_rect = self._get_player_rect() if speaker == "player" else self._get_servant_rect()
        head_offset = int(self.draw_h * 0.36)
        return pygame.Rect(
            base_rect.x,
            base_rect.y + head_offset,
            base_rect.width,
            max(32, base_rect.height - head_offset),
        )

    def _draw_knock_cue(self, screen: pygame.Surface) -> None:
        """왼쪽 큰 문 쪽 노크 연출 표시."""
        pulse = 0.5 + 0.5 * math.sin(self.state_elapsed * 14.0)
        offset_y = int(-4 * pulse)
        door_x = 135
        door_y = max(140, self.active_floor_y - 250 + offset_y)

        cue_surf = self.font.render("똑, 똑…", True, (255, 232, 165))
        pad_x, pad_y = 14, 8
        box_rect = pygame.Rect(
            door_x - (cue_surf.get_width() + pad_x * 2) // 2,
            door_y,
            cue_surf.get_width() + pad_x * 2,
            cue_surf.get_height() + pad_y * 2,
        )
        panel = pygame.Surface((box_rect.width, box_rect.height), pygame.SRCALPHA)
        panel.fill((18, 20, 28, 205))
        screen.blit(panel, box_rect.topleft)
        pygame.draw.rect(screen, (235, 205, 130), box_rect, 2)
        screen.blit(cue_surf, (box_rect.x + pad_x, box_rect.y + pad_y))

    def _draw_dialogue_ui(self, screen: pygame.Surface) -> None:
        step = self.current_dialogue_step
        if step is not None:
            anchor_rect = self._get_bubble_anchor_rect(step.speaker)
            self.dialogue_renderer.draw_dialogue(screen, step, anchor_rect)

    def _draw_office_scene(self, screen: pygame.Surface) -> None:
        screen.blit(self.office_bg, (0, 0))

        player_rect = self._get_player_rect()
        player_sprite = self.player_animator.get_current_frame()

        if self.state == PrologueState.SERVANT_ENTER and self.state_elapsed < self.config.knock_duration:
            self._draw_knock_cue(screen)

        if self.state in (PrologueState.SERVANT_ENTER, PrologueState.OFFICE_DIALOGUE, PrologueState.BLACK_TRANSITION):
            if self.servant_alpha > 1.0:
                servant_rect = self._get_servant_rect()
                servant_sprite = self.servant_animator.get_current_frame().copy()
                servant_sprite.set_alpha(int(self.servant_alpha))
                screen.blit(servant_sprite, servant_rect.topleft)

        screen.blit(player_sprite, player_rect.topleft)
        self._draw_dialogue_ui(screen)

    def _draw_castle_scene(self, screen: pygame.Surface) -> None:
        max_dx = max(0, self.castle_bg.get_width() - self.width)
        max_dy = max(0, self.castle_bg.get_height() - self.height)
        pan_ratio = min(1.0, self.castle_elapsed / 6.0)
        cam_x = int(max_dx * 0.35 + max_dx * 0.45 * pan_ratio)
        cam_y = int(max_dy * 0.45 * (1.0 - pan_ratio * 0.4))
        screen.blit(self.castle_bg, (-cam_x, -cam_y))

        snow_layer = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        for p in self.snow_particles:
            pygame.draw.circle(snow_layer, (240, 246, 255, p.alpha), (int(p.x), int(p.y)), p.radius)
        screen.blit(snow_layer, (0, 0))

    def draw(self, screen: pygame.Surface) -> None:
        if self.state in (PrologueState.BLACK_INTRO, PrologueState.COMPLETED):
            screen.fill((0, 0, 0))
        elif self.state in (
            PrologueState.OFFICE_INTRO,
            PrologueState.SERVANT_ENTER,
            PrologueState.OFFICE_DIALOGUE,
            PrologueState.BLACK_TRANSITION,
        ):
            self._draw_office_scene(screen)
        elif self.state in (PrologueState.CASTLE_VIEW, PrologueState.CASTLE_EXIT):
            self._draw_castle_scene(screen)

        if self.fade_alpha > 1.0:
            fade_surf = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
            fade_surf.fill((0, 0, 0, int(max(0.0, min(255.0, self.fade_alpha)))))
            screen.blit(fade_surf, (0, 0))

        if self.state != PrologueState.COMPLETED:
            skip_surf = self.font.render("건너뛰기 [ESC / Tab]  |  진행 [Space / Enter]", True, (205, 210, 225))
            screen.blit(skip_surf, (self.width - skip_surf.get_width() - 20, 18))


def main() -> None:
    """prologue_scene.py 단독 실행 테스트 진입점."""
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Prologue Scene Standalone Test")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("malgungothic", 20)
    title_font = pygame.font.SysFont("malgungothic", 42, bold=True)

    prologue = PrologueScene(font=font, title_font=title_font)
    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif prologue.handle_event(event):
                running = False
        if prologue.update(dt):
            running = False
        prologue.draw(screen)
        pygame.display.flip()
    pygame.quit()


if __name__ == "__main__":
    main()