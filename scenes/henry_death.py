from __future__ import annotations

from pathlib import Path
import sys
from typing import Callable
import pygame

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ui.dialogue import TypewriterState, UITheme, draw_speech_box

WIDTH, HEIGHT = 1280, 720
FLOOR_Y = 645

BLACKOUT_HOLD_T = 1.5     # [게임 시작] 클릭 후 검은 화면 유지 시간(초)
FADE_IN_T = 1.2           # 검은 화면에서 서서히 밝아지는 시간(초)
WALK_FRAME_DUR = 0.12     # 걷기 애니메이션 프레임 간격(초)

DOOR_EXIT_X = 165.0       # 왼쪽 문 위치
SEBASTIAN_START_X = 540.0
HENRY_START_X = 780.0
HENRY_DESK_X = 505.0      # 왼쪽 문과 창문 사이 책상 부근 위치

SEBASTIAN_WALK_SPEED = 115.0
HENRY_WALK_SPEED = 95.0

# 캐릭터별 스프라이트 시트 기본 방향 보정:
# 원본 시트가 오른쪽을 향하고 있으면 True, 왼쪽을 향하고 있으면 False
SEBASTIAN_FLIP_WHEN_LEFT = True
HENRY_FLIP_WHEN_LEFT = True

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_BGM_DIR = BASE_DIR / "assets" / "bgm"
DEFAULT_MAP_DIR = BASE_DIR / "assets" / "map" / "rooms"
DEFAULT_CHAR_DIR = BASE_DIR / "assets" / "characters"


# [AI: Claude] 시작 - 김병준: HenryDeathScene - 헨리 마크로프트 시신 발견 씬 연출 및 대사/사운드 연동
class CharacterMotion:
    """대기(idle)와 걷기(walk) 프레임을 관리하고 이동 중 walk 모션을 재생한다."""

    def __init__(
        self,
        idle_frames: list[pygame.Surface],
        walk_frames: list[pygame.Surface],
        walk_frame_dur: float = WALK_FRAME_DUR,
        flip_when_left: bool = False,
    ) -> None:
        self.idle_frames = idle_frames or [pygame.Surface((80, 140), pygame.SRCALPHA)]
        self.walk_frames = walk_frames or self.idle_frames
        self.walk_frame_dur = walk_frame_dur
        self.flip_when_left = flip_when_left

        self.mode = "idle"    # "idle" | "walk"
        self.facing = "left"  # "left" | "right"
        self.frame_idx = 0
        self.anim_timer = 0.0

    def set_mode(self, mode: str) -> None:
        if self.mode != mode:
            self.mode = mode
            self.frame_idx = 0
            self.anim_timer = 0.0

    def set_facing(self, facing: str) -> None:
        if facing in ("left", "right"):
            self.facing = facing

    def update(self, dt: float) -> None:
        if self.mode != "walk":
            self.frame_idx = 0
            self.anim_timer = 0.0
            return

        if len(self.walk_frames) <= 1:
            self.frame_idx = 0
            return

        self.anim_timer += min(max(dt, 0.0), 0.05)
        while self.anim_timer >= self.walk_frame_dur:
            self.anim_timer -= self.walk_frame_dur
            self.frame_idx = (self.frame_idx + 1) % len(self.walk_frames)

    def current_sprite(self) -> pygame.Surface:
        if self.mode == "walk":
            return self.walk_frames[self.frame_idx % len(self.walk_frames)]
        return self.idle_frames[0]


class HenryDeathScene:
    """
    마주 보고 대화("그럼 이만 나가보겠습니다." -> "그래 알겠네")
    -> 세바스찬 뒤돌아 왼쪽 문으로 퇴장
    -> 헨리 왼쪽 책상 쪽으로 이동
    -> 헨리 대사("오늘 와인은 유난히 쓰군" -> "컥..!")
    -> 검은 화면 + 효과음 후 종료
    """

    def __init__(
        self,
        font: pygame.font.Font,
        title_font: pygame.font.Font,
        scroll_ui: object | None = None,
        speech_box_fn: Callable[..., None] | None = None,
        bgm_dir: Path = DEFAULT_BGM_DIR,
        map_dir: Path = DEFAULT_MAP_DIR,
        char_dir: Path = DEFAULT_CHAR_DIR,
    ) -> None:
        self.font = font
        self.title_font = title_font
        self.scroll_ui = scroll_ui
        self.speech_box_fn = speech_box_fn or draw_speech_box
        self.bgm_dir = bgm_dir
        self.map_dir = map_dir
        self.char_dir = char_dir

        self.finished = False
        self.phase = "blackout_hold"
        self.timer = 0.0

        self.sebastian_visible = True
        self.sebastian_x = SEBASTIAN_START_X
        self.henry_x = HENRY_START_X

        self.current_speaker = ""
        self.typewriter = TypewriterState()
        self.intro_lines: list[tuple[str, str]] = []
        self.intro_idx = 0
        self.post_exit_lines: list[tuple[str, str, bool]] = []
        self.post_exit_idx = 0

        self._fade_surf = pygame.Surface((WIDTH, HEIGHT))
        self._fade_surf.fill((0, 0, 0))

        self.bg_image = self._load_bg()
        self.henry_motion = self._load_character_motion(
            ["henry", "lord"],
            flip_when_left=HENRY_FLIP_WHEN_LEFT,
        )
        self.sebastian_motion = self._load_character_motion(
            ["sebastian", "butler"],
            flip_when_left=SEBASTIAN_FLIP_WHEN_LEFT,
        )

        self.glass_sfx = self._load_sound("glass_breaking.mp3", volume=0.85)
        self.crash_sfx = self._load_sound("fall_crush.mp3", volume=0.95)
        self.glass_played = False
        self.crash_played = False

    def _load_bg(self) -> pygame.Surface | None:
        for name in (
            "guest_room_red.png",
            "guest_room_blue.png",
            "guest_room_green.png",
            "office_b.png",
            "office_a.png",
        ):
            p = self.map_dir / name
            if p.exists():
                img = pygame.image.load(str(p)).convert()
                return pygame.transform.smoothscale(img, (WIDTH, HEIGHT))
        return None

    def _slice_sheet_frames(self, sheet: pygame.Surface) -> list[pygame.Surface]:
        sw, sh = sheet.get_size()
        if sh <= 0 or sw <= 0:
            return []
        fw = sh if (sw >= sh and sw % sh == 0) else min(128, sw)
        cols = max(1, sw // fw)
        frames: list[pygame.Surface] = []
        for idx in range(cols):
            rect = pygame.Rect(idx * fw, 0, fw, sh)
            frame = sheet.subsurface(rect).copy()
            scaled = pygame.transform.scale(frame, (int(fw * 2.0), int(sh * 2.0)))
            frames.append(scaled)
        return frames

    def _load_character_motion(
        self,
        keywords: list[str],
        flip_when_left: bool = False,
    ) -> CharacterMotion:
        idle_frames: list[pygame.Surface] = []
        walk_frames: list[pygame.Surface] = []

        if self.char_dir.exists():
            for kw in keywords:
                walk_matches = sorted(self.char_dir.glob(f"*{kw}*walk*.png"))
                if walk_matches:
                    sheet = pygame.image.load(str(walk_matches[0])).convert_alpha()
                    walk_frames = self._slice_sheet_frames(sheet)

                idle_matches = [
                    p
                    for p in sorted(self.char_dir.glob(f"*{kw}*.png"))
                    if "walk" not in p.stem.lower()
                ]
                if idle_matches:
                    sheet = pygame.image.load(str(idle_matches[0])).convert_alpha()
                    idle_frames = self._slice_sheet_frames(sheet)

                if idle_frames or walk_frames:
                    break

        if not walk_frames and len(idle_frames) > 1:
            walk_frames = idle_frames[1:]
        if not walk_frames and idle_frames:
            walk_frames = idle_frames

        return CharacterMotion(
            idle_frames=idle_frames,
            walk_frames=walk_frames,
            flip_when_left=flip_when_left,
        )

    def _load_sound(self, filename: str, volume: float = 0.9) -> pygame.mixer.Sound | None:
        p = self.bgm_dir / filename
        if not p.exists():
            return None
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            snd = pygame.mixer.Sound(str(p))
            snd.set_volume(volume)
            return snd
        except pygame.error:
            return None

    def _set_line(self, speaker: str, text: str) -> None:
        self.current_speaker = speaker
        self.typewriter.set_text(text)

    def _complete_or_advance_dialogue(self) -> None:
        if not self.typewriter.is_done:
            self.typewriter.finish_now()
            return

        if self.phase == "facing_dialogue":
            if self.intro_idx + 1 < len(self.intro_lines):
                self.intro_idx += 1
                spk, txt = self.intro_lines[self.intro_idx]
                self._set_line(spk, txt)
            else:
                # 헨리가 "그래 알겠네"라고 답한 뒤 세바스찬이 왼쪽으로 돌아 방 밖으로 걸어나감
                self.phase = "sebastian_exit"
                self.sebastian_motion.set_facing("left")
                self.sebastian_motion.set_mode("walk")
                self.henry_motion.set_facing("left")
                self.henry_motion.set_mode("idle")
                self.timer = 0.0
        elif self.phase == "henry_lines":
            _, _, trigger_blackout = self.post_exit_lines[self.post_exit_idx]
            if trigger_blackout:
                self._enter_blackout()
                return
            if self.post_exit_idx + 1 < len(self.post_exit_lines):
                self.post_exit_idx += 1
                spk, txt, _ = self.post_exit_lines[self.post_exit_idx]
                self._set_line(spk, txt)
            else:
                self._enter_blackout()

    def _enter_blackout(self) -> None:
        self.phase = "blackout"
        self.henry_motion.set_mode("idle")
        self.sebastian_motion.set_mode("idle")
        self.timer = 0.0
        self.glass_played = False
        self.crash_played = False

    def start(self) -> None:
        self.finished = False
        self.phase = "blackout_hold"
        self.timer = 0.0

        self.sebastian_visible = True
        self.sebastian_x = SEBASTIAN_START_X
        self.henry_x = HENRY_START_X

        # 마주 보기: 세바스찬은 오른쪽(헨리 방향), 헨리는 왼쪽(세바스찬 방향)
        self.sebastian_motion.set_facing("right")
        self.henry_motion.set_facing("left")
        self.sebastian_motion.set_mode("idle")
        self.henry_motion.set_mode("idle")

        self.intro_lines = [
            ("세바스찬", "그럼 이만 나가보겠습니다."),
            ("헨리", "그래 알겠네"),
        ]
        self.intro_idx = 0

        self.post_exit_lines = [
            ("헨리", "오늘 와인은 유난히 쓰군", False),
            ("헨리", "컥..!", True),
        ]
        self.post_exit_idx = 0

        spk, txt = self.intro_lines[0]
        self._set_line(spk, txt)

        self.glass_played = False
        self.crash_played = False

    def handle_event(self, event: pygame.event.Event) -> bool:
        if self.finished:
            return True
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.finished = True
                return True
            if self.phase in ("facing_dialogue", "henry_lines") and event.key in (
                pygame.K_SPACE,
                pygame.K_RETURN,
                pygame.K_e,
            ):
                self._complete_or_advance_dialogue()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.phase in ("facing_dialogue", "henry_lines"):
                self._complete_or_advance_dialogue()
        return self.finished

    def update(self, dt: float) -> bool:
        dt = min(dt, 0.05)
        if self.finished:
            return True

        self.henry_motion.update(dt)
        self.sebastian_motion.update(dt)

        if self.phase == "blackout_hold":
            self.timer += dt
            if self.timer >= BLACKOUT_HOLD_T:
                self.phase = "fade_in"
                self.timer = 0.0
            return False

        if self.phase == "fade_in":
            self.timer += dt
            if self.timer >= FADE_IN_T:
                self.phase = "facing_dialogue"
                self.timer = 0.0
                if not self.typewriter.full_text:
                    spk, txt = self.intro_lines[0]
                    self._set_line(spk, txt)
                else:
                    self.typewriter.set_text(self.typewriter.full_text)
            return False

        if self.phase == "facing_dialogue":
            self.sebastian_motion.set_facing("right")
            self.henry_motion.set_facing("left")
            self.sebastian_motion.set_mode("idle")
            self.henry_motion.set_mode("idle")
            self.typewriter.update(dt)
            return False

        if self.phase == "sebastian_exit":
            if self.sebastian_visible:
                self.sebastian_motion.set_facing("left")
                self.sebastian_motion.set_mode("walk")
                self.sebastian_x -= SEBASTIAN_WALK_SPEED * dt
                if self.sebastian_x <= DOOR_EXIT_X:
                    self.sebastian_visible = False
                    self.sebastian_motion.set_mode("idle")
                    self.phase = "henry_move"
                    self.henry_motion.set_facing("left")
                    self.henry_motion.set_mode("walk")
                    self.timer = 0.0
            return False

        if self.phase == "henry_move":
            if self.henry_x > HENRY_DESK_X:
                self.henry_motion.set_facing("left")
                self.henry_motion.set_mode("walk")
                self.henry_x = max(HENRY_DESK_X, self.henry_x - HENRY_WALK_SPEED * dt)
            else:
                self.henry_motion.set_facing("left")
                self.henry_motion.set_mode("idle")
                self.phase = "henry_lines"
                self.post_exit_idx = 0
                spk, txt, _ = self.post_exit_lines[0]
                self._set_line(spk, txt)
            return False

        if self.phase == "henry_lines":
            self.henry_motion.set_facing("left")
            self.henry_motion.set_mode("idle")
            self.typewriter.update(dt)
            return False

        if self.phase == "blackout":
            self.timer += dt
            if not self.glass_played and self.timer >= 0.12:
                if self.glass_sfx is not None:
                    self.glass_sfx.play()
                self.glass_played = True

            if not self.crash_played and self.timer >= 0.42:
                if self.crash_sfx is not None:
                    self.crash_sfx.play()
                self.crash_played = True

            if self.timer >= 2.2:
                self.phase = "done"
                self.finished = True
                return True

        return False

    def _oriented_sprite(self, motion: CharacterMotion) -> pygame.Surface:
        """
        캐릭터별 원본 시트 방향(flip_when_left)에 맞춰
        현재 facing("left" / "right") 방향으로 스프라이트를 정렬해 반환한다.
        """
        sprite = motion.current_sprite()
        should_flip = (motion.facing == "left") if motion.flip_when_left else (motion.facing == "right")
        if should_flip:
            return pygame.transform.flip(sprite, True, False)
        return sprite

    def _draw_oriented_sprite(
        self,
        screen: pygame.Surface,
        motion: CharacterMotion,
        center_x: float,
    ) -> None:
        oriented = self._oriented_sprite(motion)
        sx = int(center_x - oriented.get_width() // 2)
        sy = FLOOR_Y - oriented.get_height()
        screen.blit(oriented, (sx, sy))

    def _get_head_anchor(self, motion: CharacterMotion, center_x: float) -> pygame.Rect:
        """투명 여백을 제외한 실제 캐릭터 머리 상단 기준 앵커 박스를 반환한다."""
        oriented = self._oriented_sprite(motion)
        sx = int(center_x - oriented.get_width() // 2)
        sy = FLOOR_Y - oriented.get_height()
        bbox = oriented.get_bounding_rect()
        if bbox.width > 0 and bbox.height > 0:
            return pygame.Rect(sx + bbox.x, sy + bbox.y, bbox.width, bbox.height)
        return pygame.Rect(sx, sy, oriented.get_width(), oriented.get_height())

    def _draw_speech_bubble(self, screen: pygame.Surface, speaker: str) -> None:
        is_sebastian = speaker == "세바스찬"
        target_x = self.sebastian_x if is_sebastian else self.henry_x
        motion = self.sebastian_motion if is_sebastian else self.henry_motion
        anchor = self._get_head_anchor(motion, target_x)

        self.speech_box_fn(
            screen,
            self.font,
            self.typewriter.full_text,
            anchor,
            UITheme.prop_bubble_bg if is_sebastian else UITheme.player_bubble_bg,
            UITheme.prop_bubble_border if is_sebastian else UITheme.player_bubble_border,
            text_color=UITheme.text_color,
            speaker=speaker,
            typewriter=self.typewriter,
        )

    def draw(self, screen: pygame.Surface) -> None:
        if self.phase in ("blackout_hold", "blackout", "done"):
            screen.fill((0, 0, 0))
            return

        if self.bg_image is not None:
            screen.blit(self.bg_image, (0, 0))
        else:
            screen.fill((22, 18, 24))
            pygame.draw.line(screen, (110, 95, 75), (0, FLOOR_Y), (WIDTH, FLOOR_Y), 3)

        self._draw_oriented_sprite(screen, self.henry_motion, self.henry_x)

        if self.sebastian_visible:
            self._draw_oriented_sprite(screen, self.sebastian_motion, self.sebastian_x)

        if self.phase in ("facing_dialogue", "henry_lines"):
            self._draw_speech_bubble(screen, self.current_speaker)

        if self.phase == "fade_in":
            alpha = max(0, min(255, int(255 * (1.0 - self.timer / FADE_IN_T))))
            self._fade_surf.set_alpha(alpha)
            screen.blit(self._fade_surf, (0, 0))


if __name__ == "__main__":
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("HenryDeathScene 단독 테스트")
    clock = pygame.time.Clock()

    font = pygame.font.SysFont("malgungothic", 20)
    title_font = pygame.font.SysFont("malgungothic", 36, bold=True)

    scene = HenryDeathScene(font=font, title_font=title_font)
    scene.start()

    running = True
    while running:
        dt = clock.tick(60) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif scene.handle_event(event):
                running = False

        if scene.update(dt):
            running = False

        scene.draw(screen)
        pygame.display.flip()

    pygame.quit()# [AI] 끝
