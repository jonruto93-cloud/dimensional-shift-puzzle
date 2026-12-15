from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
import math
from pathlib import Path
import random
from typing import Protocol
import pygame

from ui.dialogue import TypewriterState, UITheme, draw_speech_box


WIDTH, HEIGHT = 1280, 720
DEFAULT_FLOOR_Y = int(HEIGHT * 0.72)
FRAME_W, FRAME_H, SCALE = 128, 128, 2.0

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_ASSET_DIR = BASE_DIR / "assets"


# [AI: Gemini] 시작 - 홍준서: PrologueScene, SpeechBubbleDialogueRenderer - 설산 프롤로그 씬 컨트롤러 및 말풍선 UI 연동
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
    speaker: str
    speaker_label: str
    text: str


OFFICE_INTRO_DIALOGUE: tuple[PrologueDialogueStep, ...] = (
    PrologueDialogueStep("player", "필립", "요 근래 내가 직접 나설 만한 사건이 없단 말이지……."),
    PrologueDialogueStep("player", "필립", "이렇게 눈이 내리는 날엔, 으레 흥미로운 사건이 생기기 마련인데."),
)

OFFICE_REQUEST_DIALOGUE: tuple[PrologueDialogueStep, ...] = (
    PrologueDialogueStep("servant", "하인", "실례합니다. 이곳이 필립 경의 거처가 맞습니까?"),
    PrologueDialogueStep("player", "필립", "내가 필립일세. 의뢰를 하러 왔는가?"),
    PrologueDialogueStep("servant", "하인", "예, 맞습니다. 북쪽 국경에 위치한 모란트 머서 자작님의 성에서 살인사건이 발생했습니다."),
    PrologueDialogueStep("servant", "하인", "필립 경의 명성을 익히 들은 왕실에서, 직접 사건의 진상을 밝혀 주시길 원하고 계십니다."),
    PrologueDialogueStep("player", "필립", "하하, 내 이름이 벌써 왕실까지 닿았는가? 하긴, 내가 좀 유능하긴 하지."),
    PrologueDialogueStep("servant", "하인", "부디 의뢰를 받아주시겠습니까?"),
    PrologueDialogueStep("player", "필립", "유능한 해결사는 찾아온 의뢰를 마다하지 않는 법이지."),
    PrologueDialogueStep("servant", "하인", "감사합니다. 현재 폭설이 거세져 성으로 향하는 다리가 곧 끊길 우려가 있습니다. 지체 없이 출발하셔야 합니다."),
    PrologueDialogueStep("player", "필립", "알겠네. 당장 채비를 하지."),
    PrologueDialogueStep("player", "필립", "……그나저나 오늘 내리는 눈은 유난히 차갑군. 왠지 불길한 예감이 들어."),
)


@dataclass
class PrologueConfig:
    width: int = WIDTH
    height: int = HEIGHT
    floor_y: int = DEFAULT_FLOOR_Y
    office_floor_y: int = int(HEIGHT * 0.92)
    frame_w: int = FRAME_W
    frame_h: int = FRAME_H
    scale: float = SCALE
    servant_walk_speed: float = 175.0
    knock_duration: float = 1.15
    black_intro_hold: float = 1.1
    fade_duration: float = 0.85
    black_between_hold: float = 0.9
    castle_view_duration: float = 3.2
    snow_count: int = 130
    asset_dir: Path = DEFAULT_ASSET_DIR


class DialogueRendererProtocol(Protocol):
    def draw_dialogue(
        self,
        screen: pygame.Surface,
        step: PrologueDialogueStep,
        anchor_rect: pygame.Rect,
        typewriter: TypewriterState | None = None,
    ) -> None: ...


class SpeechBubbleDialogueRenderer:
    def __init__(self, font: pygame.font.Font, theme: object | None = None, max_width: int = 460) -> None:
        self.font = font
        self.theme = theme or UITheme
        self.max_width = max_width

    def draw_dialogue(
        self,
        screen: pygame.Surface,
        step: PrologueDialogueStep,
        anchor_rect: pygame.Rect,
        typewriter: TypewriterState | None = None,
    ) -> None:
        if not step.text:
            return
        if typewriter is not None and not typewriter.visible_text:
            return
        is_player = step.speaker == "player"
        bg = getattr(
            self.theme,
            "player_bubble_bg" if is_player else "prop_bubble_bg",
            UITheme.prop_bubble_bg,
        )
        border = getattr(
            self.theme,
            "player_bubble_border" if is_player else "prop_bubble_border",
            UITheme.prop_bubble_border,
        )
        color = getattr(self.theme, "text_color", UITheme.text_color)
        draw_speech_box(
            screen,
            self.font,
            step.text,
            anchor_rect,
            bg,
            border,
            text_color=color,
            speaker=step.speaker_label,
            max_width=self.max_width,
            typewriter=typewriter,
        )


def _load_frames(path: Path, frame_w: int, frame_h: int, scale: float) -> list[pygame.Surface] | None:
    if not path.exists():
        return None
    sheet = pygame.image.load(str(path)).convert_alpha()
    cols = max(1, sheet.get_width() // frame_w)
    out: list[pygame.Surface] = []
    for i in range(cols):
        frame = sheet.subsurface(pygame.Rect(i * frame_w, 0, frame_w, min(frame_h, sheet.get_height()))).copy()
        if scale != 1.0:
            frame = pygame.transform.scale(frame, (int(frame_w * scale), int(frame_h * scale)))
        out.append(frame)
    return out


class SimpleSpriteAnimator:
    def __init__(self, idle_right: list[pygame.Surface], walk_right: list[pygame.Surface]) -> None:
        self.animations = {
            "idle": {
                "right": idle_right,
                "left": [pygame.transform.flip(f, True, False) for f in idle_right],
                "dur": 0.14,
            },
            "walk": {
                "right": walk_right,
                "left": [pygame.transform.flip(f, True, False) for f in walk_right],
                "dur": 0.09,
            },
        }
        self.state = "idle"
        self.facing = "right"
        self.idx = 0
        self.elapsed = 0.0

    def set_state(self, state: str, facing: str | None = None) -> None:
        if facing:
            self.facing = facing
        if state != self.state:
            self.state = state
            self.idx = 0
            self.elapsed = 0.0

    def update(self, dt: float) -> None:
        frames = self.animations[self.state][self.facing]
        if len(frames) <= 1:
            return
        self.elapsed += dt
        dur = self.animations[self.state]["dur"]
        while self.elapsed >= dur:
            self.elapsed -= dur
            self.idx = (self.idx + 1) % len(frames)

    def get_current_frame(self) -> pygame.Surface:
        frames = self.animations[self.state][self.facing]
        return frames[self.idx % len(frames)]


class PrologueScene:
    def __init__(
        self,
        font: pygame.font.Font,
        title_font: pygame.font.Font | None = None,
        animator: object | None = None,
        theme: object | None = None,
        config: PrologueConfig | None = None,
        dialogue_renderer: DialogueRendererProtocol | None = None,
    ) -> None:
        self.font = font
        self.title_font = title_font or font
        self.config = config or PrologueConfig()
        self.width, self.height = self.config.width, self.config.height
        self.draw_w = int(self.config.frame_w * self.config.scale)
        self.draw_h = int(self.config.frame_h * self.config.scale)

        self.dialogue_renderer: DialogueRendererProtocol = (
            dialogue_renderer or SpeechBubbleDialogueRenderer(font, theme=theme)
        )
        self.typewriter = TypewriterState()

        # 매 프레임 풀스크린 SRCALPHA 서피스를 생성하지 않도록 재사용 서피스 캐싱
        self._fade_surface = pygame.Surface((self.width, self.height))
        self._fade_surface.fill((0, 0, 0))
        self._snow_dot_cache: dict[tuple[int, int], pygame.Surface] = {}

        char_dir = self.config.asset_dir / "characters"
        pro_dir = self.config.asset_dir / "map" / "prologue"

        office_path = pro_dir / "office.png"
        if office_path.exists():
            self.office_bg = pygame.transform.smoothscale(
                pygame.image.load(str(office_path)).convert(),
                (self.width, self.height),
            )
            self.active_floor_y = self.config.office_floor_y
        else:
            self.office_bg = pygame.Surface((self.width, self.height))
            self.office_bg.fill((34, 42, 46))
            self.active_floor_y = self.config.floor_y

        zoom_size = (int(self.width * 1.1), int(self.height * 1.1))
        castle_path = pro_dir / "prologue_castle.png"
        if castle_path.exists():
            self.castle_bg = pygame.transform.smoothscale(
                pygame.image.load(str(castle_path)).convert(),
                zoom_size,
            )
        else:
            self.castle_bg = pygame.Surface(zoom_size)
            self.castle_bg.fill((36, 52, 76))

        p_idle = _load_frames(
            char_dir / "philip_idle.png",
            self.config.frame_w,
            self.config.frame_h,
            self.config.scale,
        ) or [pygame.Surface((self.draw_w, self.draw_h), pygame.SRCALPHA)]
        p_walk = (
            _load_frames(
                char_dir / "philip_walk.png",
                self.config.frame_w,
                self.config.frame_h,
                self.config.scale,
            )
            or p_idle
        )
        s_idle = (
            _load_frames(
                char_dir / "male_servant_idle.png",
                self.config.frame_w,
                self.config.frame_h,
                self.config.scale,
            )
            or p_idle
        )
        s_walk = (
            _load_frames(
                char_dir / "male_servant_walk.png",
                self.config.frame_w,
                self.config.frame_h,
                self.config.scale,
            )
            or p_walk
        )

        self.player_animator = SimpleSpriteAnimator(p_idle, p_walk)
        self.servant_animator = SimpleSpriteAnimator(s_idle, s_walk)

        self._rng = random.Random(2026)
        self.snow = [
            [
                self._rng.uniform(0, self.width),
                self._rng.uniform(0, self.height),
                self._rng.uniform(110, 260),
                self._rng.uniform(30, 85),
                self._rng.uniform(1.2, 3.0),
                self._rng.uniform(0, math.tau),
                self._rng.choice([2, 3, 4]),
                self._rng.randint(150, 240),
            ]
            for _ in range(self.config.snow_count)
        ]

        self.office_intro_idx = 0
        self.office_dialogue_idx = 0
        self.start()

    @property
    def is_finished(self) -> bool:
        return self.state == PrologueState.COMPLETED

    @property
    def current_dialogue_step(self) -> PrologueDialogueStep | None:
        if self.state == PrologueState.OFFICE_INTRO and self.fade_alpha < 80:
            if self.office_intro_idx < len(OFFICE_INTRO_DIALOGUE):
                return OFFICE_INTRO_DIALOGUE[self.office_intro_idx]
        elif self.state == PrologueState.OFFICE_DIALOGUE:
            if self.office_dialogue_idx < len(OFFICE_REQUEST_DIALOGUE):
                return OFFICE_REQUEST_DIALOGUE[self.office_dialogue_idx]
        return None

    def _sync_typewriter(self) -> None:
        step = self.current_dialogue_step
        if step is None:
            self.typewriter.reset()
        elif self.typewriter.full_text != step.text:
            self.typewriter.set_text(step.text)
            self.typewriter.progress = 1.0  # 첫 글자 즉시 노출

    def start(self) -> None:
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
        self.player_animator.set_state("idle", "right")
        self.servant_animator.set_state("idle", "right")
        self.typewriter.reset()

    def _transition_to(self, next_state: PrologueState) -> None:
        self.state = next_state
        self.state_elapsed = 0.0
        self.typewriter.reset()

        if next_state == PrologueState.OFFICE_INTRO:
            self.fade_alpha = 255.0
            self.office_intro_idx = 0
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
            self._sync_typewriter()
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
                self._sync_typewriter()
                return
            if self.current_dialogue_step and not self.typewriter.is_done:
                self.typewriter.finish_now()
                return
            if self.office_intro_idx + 1 < len(OFFICE_INTRO_DIALOGUE):
                self.office_intro_idx += 1
                self._sync_typewriter()
            else:
                self._transition_to(PrologueState.SERVANT_ENTER)
        elif self.state == PrologueState.SERVANT_ENTER:
            self.servant_x = self.servant_target_x
            self._transition_to(PrologueState.OFFICE_DIALOGUE)
        elif self.state == PrologueState.OFFICE_DIALOGUE:
            if self.current_dialogue_step and not self.typewriter.is_done:
                self.typewriter.finish_now()
                return
            if self.office_dialogue_idx + 1 < len(OFFICE_REQUEST_DIALOGUE):
                self.office_dialogue_idx += 1
                self._sync_typewriter()
            else:
                self._transition_to(PrologueState.BLACK_TRANSITION)
        elif self.state == PrologueState.BLACK_TRANSITION:
            self._transition_to(PrologueState.CASTLE_VIEW)
        elif self.state == PrologueState.CASTLE_VIEW:
            self._transition_to(PrologueState.CASTLE_EXIT)
        elif self.state == PrologueState.CASTLE_EXIT:
            self._transition_to(PrologueState.COMPLETED)

    def handle_event(self, event: pygame.event.Event) -> bool:
        if self.is_finished:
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
        if self.is_finished:
            return True

        dt = min(max(dt, 0.0), 0.05)
        self.state_elapsed += dt
        self.player_animator.update(dt)
        self.servant_animator.update(dt)

        if self.state == PrologueState.BLACK_INTRO:
            self.fade_alpha = 255.0
            if self.state_elapsed >= self.config.black_intro_hold:
                self._transition_to(PrologueState.OFFICE_INTRO)

        elif self.state == PrologueState.OFFICE_INTRO:
            self.fade_alpha = 255.0 * (
                1.0 - min(1.0, self.state_elapsed / max(0.01, self.config.fade_duration))
            )
            if self.current_dialogue_step:
                self._sync_typewriter()
                self.typewriter.update(dt)

        elif self.state == PrologueState.SERVANT_ENTER:
            if self.state_elapsed < self.config.knock_duration:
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
            self._sync_typewriter()
            self.typewriter.update(dt)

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
            for p in self.snow:
                wind = math.sin(self.castle_elapsed * p[4] + p[5]) * p[3]
                p[0] = (p[0] + (wind - 65.0) * dt) % self.width
                p[1] = (p[1] + p[2] * dt) % self.height

            if self.state == PrologueState.CASTLE_VIEW:
                self.fade_alpha = 255.0 * (
                    1.0 - min(1.0, self.state_elapsed / max(0.01, self.config.fade_duration))
                )
                if self.state_elapsed >= self.config.fade_duration + self.config.castle_view_duration:
                    self._transition_to(PrologueState.CASTLE_EXIT)
            else:
                progress = min(1.0, self.state_elapsed / max(0.01, self.config.fade_duration))
                self.fade_alpha = 255.0 * progress
                if progress >= 1.0:
                    self._transition_to(PrologueState.COMPLETED)

        return self.is_finished

    def _anchor_rect(self, speaker: str) -> pygame.Rect:
        x = int(self.player_x if speaker == "player" else self.servant_x)
        frame = (
            self.player_animator.get_current_frame()
            if speaker == "player"
            else self.servant_animator.get_current_frame()
        )
        y = int(self.active_floor_y - self.draw_h)
        bbox = frame.get_bounding_rect()
        if bbox.width > 0 and bbox.height > 0:
            return pygame.Rect(x + bbox.x, y + bbox.y, bbox.width, bbox.height)
        return pygame.Rect(x, int(self.active_floor_y - self.draw_h + self.draw_h * 0.36), self.draw_w, max(32, int(self.draw_h * 0.64)))

    def _get_snow_dot(self, radius: int, alpha: int) -> pygame.Surface:
        key = (radius, alpha)
        surf = self._snow_dot_cache.get(key)
        if surf is None:
            surf = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            pygame.draw.circle(surf, (240, 246, 255, alpha), (radius, radius), radius)
            self._snow_dot_cache[key] = surf
        return surf

    def draw(self, screen: pygame.Surface) -> None:
        if self.state in (PrologueState.BLACK_INTRO, PrologueState.COMPLETED):
            screen.fill((0, 0, 0))
        elif self.state in (
            PrologueState.OFFICE_INTRO,
            PrologueState.SERVANT_ENTER,
            PrologueState.OFFICE_DIALOGUE,
            PrologueState.BLACK_TRANSITION,
        ):
            screen.blit(self.office_bg, (0, 0))
            y = int(self.active_floor_y - self.draw_h)
            if self.state == PrologueState.SERVANT_ENTER and self.state_elapsed < self.config.knock_duration:
                cue = self.font.render("똑, 똑…", True, (255, 232, 165))
                screen.blit(cue, (115, max(140, self.active_floor_y - 240)))
            if (
                self.state in (PrologueState.SERVANT_ENTER, PrologueState.OFFICE_DIALOGUE, PrologueState.BLACK_TRANSITION)
                and self.servant_alpha > 1.0
            ):
                s_img = self.servant_animator.get_current_frame().copy()
                s_img.set_alpha(int(self.servant_alpha))
                screen.blit(s_img, (int(self.servant_x), y))
            screen.blit(self.player_animator.get_current_frame(), (int(self.player_x), y))
            step = self.current_dialogue_step
            if step:
                self.dialogue_renderer.draw_dialogue(
                    screen,
                    step,
                    self._anchor_rect(step.speaker),
                    typewriter=self.typewriter,
                )
        else:
            max_dx = max(0, self.castle_bg.get_width() - self.width)
            max_dy = max(0, self.castle_bg.get_height() - self.height)
            pan = min(1.0, self.castle_elapsed / 6.0)
            screen.blit(
                self.castle_bg,
                (-int(max_dx * (0.35 + 0.45 * pan)), -int(max_dy * 0.45 * (1.0 - pan * 0.4))),
            )
            for x, y, _, _, _, _, r, a in self.snow:
                screen.blit(self._get_snow_dot(r, a), (int(x), int(y)))

        if self.fade_alpha > 1.0:
            self._fade_surface.set_alpha(int(max(0.0, min(255.0, self.fade_alpha))))
            screen.blit(self._fade_surface, (0, 0))

        if not self.is_finished:
            hint = self.font.render("일시정지 [ESC]  |  진행 [Space / Enter / E / 클릭]", True, (205, 210, 225))
            screen.blit(hint, (self.width - hint.get_width() - 20, 18))# [AI] 끝
