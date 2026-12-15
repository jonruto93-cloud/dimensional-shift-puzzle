from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys
import pygame

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from castle_map_data import (
    CHARACTER_DIR,
    DEFAULT_FLOOR_Y,
    HEIGHT,
    MOVE_SPEED,
    SCALE,
    WIDTH,
    CastleRoomData,
    CharacterAnimator,
    WindowSnow,
    create_castle_rooms,
    create_window_snow,
    get_room_floor_y,
    load_character_animator,
)
from ui.dialogue import DEFAULT_CHARS_PER_SEC, TypewriterState, UITheme, draw_speech_box


MERCER_SCALE = 1.00
MERCER_X = 870.0
PHILIP_AUDIENCE_X = 650.0


@dataclass
# [AI: Gemini] 시작 - 홍준서: MercerAudienceScene - 머서 영주 알현실 씬 컨트롤러 및 대사 이벤트 연동 어댑터
class AudienceLine:
    speaker: str  # "philip" | "mercer"
    text: str


def build_audience_lines() -> list[AudienceLine]:
    """연단에서 모란트 머서와 나누는 대사 목록."""
    return [
        AudienceLine("mercer", "먼길 오느라 수고했네, 필립경."),
        AudienceLine("mercer", "사건에 대해서는 들었는가?"),
        AudienceLine("philip", "예, 자작님"),
        AudienceLine("philip", "오는 길에 대략적인 얘기는 전해들었습니다."),
        AudienceLine("mercer", "그렇다면 얘기가 빠르겠군."),
        AudienceLine("mercer", "범인은 아마 하인들과 집사 사이에 있을걸세."),
        AudienceLine("mercer", "귀족이 같은 귀족을 죽일리가 없지 않은가"),
        AudienceLine("philip", "확실히 현재로선 그렇게 생각하는게 타당하지요."),
        AudienceLine("mercer", "나로선 너무 쉬운 사건이라 필립경까지 올 필요는 없었을 것 같네만... 굳이 여기까지 왔으니 뭐라 하겠나."),
        AudienceLine("philip", "쉬운 사건이란건 없죠, 중요한 건 어디까지나 진실을 밝히는 것 아니겠습니까."),
        AudienceLine("mercer", "진실이라... 파헤칠 것도 없어보인다만, 성 내부는 둘러보게 해주겠네. 괜히 소란만 피우지 말게."),
        AudienceLine("mercer", "편히 수사하시게나"),
        AudienceLine("philip", "예, 그럼 수사를 진행하러 가보겠습니다. 자작님"),
    ]


def build_mercer_monologue_lines() -> list[AudienceLine]:
    """필립 퇴장 후 연단에 남은 모란트 머서의 독백."""
    return [
        AudienceLine("mercer", "유명한 해결사라더니... 결국 평민에 불과하지 않은가."),
        AudienceLine("mercer", "왕실이 직접 보냈다길래 어떤 사람인가 했더니, 왕실도 이제 권위가 땅에 떨어졌군."),
    ]


class MercerAudienceScene:
    """경비병 퇴장 후 연단(hall_y)에서 모란트 머서와 대화하고, 필립 퇴장 뒤 머서 독백으로 마무리되는 씬."""

    def __init__(
        self,
        font: pygame.font.Font,
        title_font: pygame.font.Font,
        animator: CharacterAnimator | None = None,
        rooms: dict[str, CastleRoomData] | None = None,
        char_dir: Path = CHARACTER_DIR,
        theme: UITheme | None = None,
        lines: list[AudienceLine] | None = None,
        monologue_lines: list[AudienceLine] | None = None,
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
        self.mercer_animator = self._load_mercer_animator()
        self.rooms = rooms if rooms is not None else create_castle_rooms(floor_y=DEFAULT_FLOOR_Y)
        self.custom_lines = lines
        self.custom_monologue_lines = monologue_lines

        self.draw_w, self.draw_h = self.animator.get_current_frame().get_size()
        self.finished = False
        self.phase = "dialogue"  # "dialogue" | "philip_exit" | "monologue_pause" | "monologue"
        self._pause_timer = 0.0
        self.philip_visible = True

        self.current_room_id = "hall_y"
        self.px = PHILIP_AUDIENCE_X
        self.py = float(DEFAULT_FLOOR_Y - self.draw_h)
        self.camera_x = 0.0
        self._snow_layers: dict[str, WindowSnow | None] = {}

        self.lines: list[AudienceLine] = []
        self._line_index: int | None = None
        self.typewriter = TypewriterState(chars_per_sec=DEFAULT_CHARS_PER_SEC)

        self.start()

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
        return self.rooms.get(self.current_room_id) or next(iter(self.rooms.values()))

    def _window_snow(self) -> WindowSnow | None:
        rid = self.current_room_id
        if rid not in self._snow_layers:
            self._snow_layers[rid] = create_window_snow(self.current_room)
        return self._snow_layers[rid]

    def _update_camera(self, snap: bool = False) -> None:
        world_w = self.current_room.world_w
        max_cam = max(0.0, float(world_w - WIDTH))
        target = max(0.0, min(max_cam, self.px + self.draw_w * 0.5 - WIDTH * 0.42))
        if snap:
            self.camera_x = target
        else:
            self.camera_x += (target - self.camera_x) * 0.16

    def _set_line_list(self, new_lines: list[AudienceLine], idx: int = 0) -> None:
        self.lines = new_lines
        if 0 <= idx < len(self.lines):
            self._line_index = idx
            self.typewriter.set_text(self.lines[idx].text, reveal_first_char=True)
        else:
            self._line_index = None
            self.typewriter.reset()

    def _begin_philip_exit(self) -> None:
        self._line_index = None
        self.typewriter.reset()
        self.phase = "philip_exit"
        self.animator.set_state("walk", "left")

    def _begin_monologue(self) -> None:
        mono = (
            list(self.custom_monologue_lines)
            if self.custom_monologue_lines is not None
            else build_mercer_monologue_lines()
        )
        self.phase = "monologue"
        self._set_line_list(mono, 0)

    def start(self, start_x: float = PHILIP_AUDIENCE_X) -> None:
        self.finished = False
        self.phase = "dialogue"
        self._pause_timer = 0.0
        self.philip_visible = True
        self.current_room_id = "hall_y" if "hall_y" in self.rooms else self.current_room.room_id
        room = self.current_room

        self.px = max(40.0, min(float(room.world_w - self.draw_w - 40), float(start_x)))
        self.py = float(get_room_floor_y(room, self.px, self.draw_w) - self.draw_h)
        self.animator.set_state("idle", "right")
        if self.mercer_animator is not None:
            self.mercer_animator.set_state("idle", "left")

        base_lines = list(self.custom_lines) if self.custom_lines is not None else build_audience_lines()
        self._update_camera(snap=True)
        self._set_line_list(base_lines, 0)

    def _advance(self) -> None:
        if self.phase not in ("dialogue", "monologue") or self._line_index is None:
            return
        if not self.typewriter.is_done:
            self.typewriter.finish_now()
            return

        next_idx = self._line_index + 1
        if next_idx < len(self.lines):
            self._set_line_list(self.lines, next_idx)
        else:
            if self.phase == "dialogue":
                self._begin_philip_exit()
            elif self.phase == "monologue":
                self._line_index = None
                self.typewriter.reset()
                self.finished = True

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_e):
            self._advance()
        return None

    def update(self, dt: float) -> bool:
        if self.finished:
            return True

        dt = min(dt, 0.05)
        snow = self._window_snow()
        if snow is not None:
            snow.update(dt)

        if self.mercer_animator is not None:
            self.mercer_animator.set_state("idle", "left")
            self.mercer_animator.update(dt)

        if self.phase == "philip_exit":
            room = self.current_room
            self.px -= MOVE_SPEED * 0.9 * dt
            self.py = float(get_room_floor_y(room, self.px, self.draw_w) - self.draw_h)
            self.animator.set_state("walk", "left")
            self.animator.update(dt)
            self._update_camera(snap=False)

            if self.px + self.draw_w < self.camera_x - 20.0 or self.px < -float(self.draw_w) - 40.0:
                self.philip_visible = False
                self.phase = "monologue_pause"
                self._pause_timer = 0.55
            return False

        if self.phase == "monologue_pause":
            self._pause_timer -= dt
            if self._pause_timer <= 0.0:
                self._begin_monologue()
            return False

        self.typewriter.update(dt)
        if self.philip_visible:
            self.animator.set_state("idle", "right")
            self.animator.update(dt)
        self._update_camera(snap=False)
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

        mercer_rect: pygame.Rect | None = None
        if self.mercer_animator is not None:
            m_sprite = self.mercer_animator.get_current_frame()
            m_draw_x = int(MERCER_X - cam_x - m_sprite.get_width() * 0.5)
            m_draw_y = int(room.floor_y_at(MERCER_X) - m_sprite.get_height())
            screen.blit(m_sprite, (m_draw_x, m_draw_y))
            mercer_rect = pygame.Rect(m_draw_x, m_draw_y, m_sprite.get_width(), m_sprite.get_height())

        p_sprite = self.animator.get_current_frame()
        p_draw_x = int(self.px) - cam_x
        p_draw_y = int(self.py)
        if self.philip_visible:
            screen.blit(p_sprite, (p_draw_x, p_draw_y))

        if snow is not None:
            snow.draw(screen, cam_x, "near")

        if self.phase in ("dialogue", "monologue") and self._line_index is not None and 0 <= self._line_index < len(self.lines):
            cur = self.lines[self._line_index]
            if cur.speaker == "philip" and self.philip_visible:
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
            else:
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

        hud = pygame.Surface((WIDTH, 48), pygame.SRCALPHA)
        hud.fill((12, 14, 22, 160))
        screen.blit(hud, (0, 0))

        if self.phase == "philip_exit":
            status = "필립 이동 중"
        elif self.phase in ("monologue_pause", "monologue"):
            status = "영주 독백"
        else:
            status = "영주 접견 중"

        info = self.font.render(f"{room.name}  |  {status}", True, (235, 240, 250))
        screen.blit(info, (20, 12))

        hint = self.small_font.render("E / Space / Enter 대사 진행", True, (220, 228, 240))
        screen.blit(hint, (WIDTH // 2 - hint.get_width() // 2, HEIGHT - 34))


if __name__ == "__main__":
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("MercerAudienceScene 단독 테스트")
    clock = pygame.time.Clock()

    font = pygame.font.SysFont("malgungothic", 20)
    title_font = pygame.font.SysFont("malgungothic", 42, bold=True)

    scene = MercerAudienceScene(
        font=font,
        title_font=title_font,
        rooms=create_castle_rooms(floor_y=DEFAULT_FLOOR_Y),
    )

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
            print("MercerAudienceScene 완료 (독백 종료 후 탐색 진입 지점)")
            running = False

    pygame.quit()# [AI] 끝
