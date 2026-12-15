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
    SCALE,
    WIDTH,
    CastleRoomData,
    CharacterAnimator,
    WindowSnow,
    create_castle_rooms,
    create_window_snow,
    get_room_floor_y,
    load_character_animator,
    load_maid_extra_frames,
    load_male_servant_frames,
)
from ui.dialogue import DEFAULT_CHARS_PER_SEC, TypewriterState, UITheme, draw_speech_box


@dataclass
# [AI: Gemini] 시작 - 홍준서: MidgameOfficeTransitionScene - 중반 집무실 전환 연출, 등장인물 흑백 연출 및 대사 라우터 모듈
class TransitionLine:
    speaker_id: str  # "philip" | "mercer" | "clara" | "sebastian" | "male_servant" | "female_servant" | "mortimer" | "narration"
    speaker_name: str
    text: str
    is_monologue: bool = False
    hide_interaction_hint: bool = False
    visible_actors: tuple[str, ...] | None = None
    camera_focus_id: str | None = None
    camera_offset_x: float | None = None
    facings: dict[str, str] | None = None


@dataclass
class TransitionStep:
    room_id: str
    lines: list[TransitionLine]
    visible_actors: tuple[str, ...]
    camera_focus_id: str = "clara"
    camera_offset_x: float = 0.0
    hide_all_hints: bool = False
    default_facings: dict[str, str] | None = None


def build_midgame_transition_steps() -> list[TransitionStep]:
    """연단 추궁 → 퇴장/독백 → 암전 후 집무실 밀담 → 암전 후 계단 이동 및 수사 시작."""
    noble_cast = ("noble_female", "noble_male")
    podium_cast = (
        *noble_cast,
        "female_servant",
        "male_servant",
        "philip",
        "clara",
        "mercer",
        "mortimer",
        "sebastian",
    )
    after_mortimer_cast = (
        *noble_cast,
        "female_servant",
        "male_servant",
        "philip",
        "clara",
        "mercer",
        "sebastian",
    )
    after_mercer_cast = (
        *noble_cast,
        "female_servant",
        "male_servant",
        "philip",
        "clara",
        "sebastian",
    )
    office_cast = ("mercer", "mortimer")
    stair_cast = ("philip",)

    part1_lines: list[TransitionLine] = [
        TransitionLine("mercer", "모란트 머서", "죄인 클라라는 들어라. 해결사 필립경의 수사로 드러난 증거들이 전부 너를 범인으로 가리키고 있다."),
        TransitionLine("mercer", "모란트 머서", "얌전히 죄를 인정하고 판결을 받도록."),
        TransitionLine("clara", "클라라", "저는 범인이 아닙니다!! 정말 억울해요!!!"),
        TransitionLine("mercer", "모란트 머서", "이미 모든 증거가 범인이 너임을 가리키고 있다!!!"),
        TransitionLine("mercer", "모란트 머서", "필립경, 수사 내용을 말씀해주게."),
        TransitionLine("philip", "필립", "첫 번째, 하녀 클라라는 헨리 마크로프트 자작님에게 빚진 15실링을 갚으라는 독촉장을 받았습니다."),
        TransitionLine("philip", "필립", "평민으로서는 감당하기 어려운 큰 금액이므로 범행 동기로 충분합니다."),
        TransitionLine("philip", "필립", "두 번째, 헨리 마크로프트 자작님께서 머무르시던 방에서 독이 묻은 독병이 발견되었습니다."),
        TransitionLine("philip", "필립", "자작님께서 독으로 살해당하셨고, 방에 자연스럽게 드나들며 음료를 챙길 수 있는 하녀 클라라가 유력한 용의자가 됩니다."),
        TransitionLine("philip", "필립", "세 번째, 깨진 와인잔입니다. 클라라는 당일에 와인잔을 다루다 깨뜨렸다는 증거와 증언이 확인되었습니다."),
        TransitionLine("philip", "필립", "자작님께 독을 자연스럽게 먹이기 위한 정황으로 보입니다."),
        TransitionLine("philip", "필립", "이 증거와 정황들을 종합하면 하녀 클라라가 범인일 가능성이 매우 높다고 판단합니다."),
        TransitionLine("mercer", "모란트 머서", "하녀 클라라!!! 이렇게 증거와 정황이 명백한데 아직도 심판을 받지 않겠단 말인가!!!"),
        TransitionLine("clara", "클라라", "저는 정말 억울합니다...!!"),
        TransitionLine("mortimer", "모티어 바스커", "자, 진정해보게 머서 자작."),
        TransitionLine("mortimer", "모티어 바스커", "증거와 정황이 명백하다곤 하나, 아직 죄가 확정된 것은 아니지 않은가."),
        TransitionLine("mercer", "모란트 머서", "바스커 후작님.."),
        TransitionLine("philip", "필립", "바스커 후작이라... 저 정도의 고위 귀족이 어째서 변방 자작의 파티에 참석한 거지..?", is_monologue=True),
        TransitionLine("philip", "필립", "성에 도착했을 때부터 마치 내가 필요 없다는 듯한 분위기였지...", is_monologue=True),
        TransitionLine("philip", "필립", "내가 성에 온 건 사건 당일 기준 이틀 후... 그동안 범인이 방에서 독병 하나 못 치웠을까...?", is_monologue=True),
        TransitionLine("philip", "필립", "마치 정해진 범인을 판결하는 연극 같군...", is_monologue=True),
        TransitionLine("philip", "필립", "독... 클라라는 연회장에서 와인잔에 독을 넣거나 묻혀 피해자를 살해한 셈인데...", is_monologue=True),
        TransitionLine("philip", "필립", "하지만 피해자는 스스로 귀빈실까지 걸어가서 방에서 숨을 거뒀다..", is_monologue=True),
        TransitionLine("philip", "필립", "클라라가 와인잔을 깨뜨렸다면, 많은 귀족이 모인 파티에서 실수한 하녀를 연회장에 계속 뒀을 리가 없어.", is_monologue=True),
        TransitionLine("philip", "필립", "그렇다면 클라라는 파티가 한창 진행되던 와중에 독을 썼다는 얘긴데... 지연성 독이라니 일개 하녀가 구할 물건도 가격도 아니야.", is_monologue=True),
        TransitionLine("philip", "필립", "15실링조차 갚지 못해 독촉장을 받는 하녀라면 더더욱...", is_monologue=True),
        TransitionLine("philip", "필립", "연극... 마치 모든 게 클라라를 범인으로 몰아가기 위해 짜인 대본 같아.", is_monologue=True),
        TransitionLine("mortimer", "모티어 바스커", "모두도 알다시피 헨리 자작은 평소 품행이 바르지 못했지 않은가."),
        TransitionLine("mortimer", "모티어 바스커", "귀족이라 할지라도 그런 만행들은 용서받지 못할 일이었으니."),
        TransitionLine("mortimer", "모티어 바스커", "클라라, 네가 모든 것을 사실대로 말하고 인정한다면 내가 감형을 약속하마."),
        TransitionLine("mercer", "모란트 머서", "바스커 후작님, 어찌 평민에게..."),
        TransitionLine("mortimer", "모티어 바스커", "사람이 있어야 우리 귀족도 있는 거 아니겠나. 평민을 이끄는 것도 귀족의 의무이니."),
        TransitionLine("mercer", "모란트 머서", "알겠습니다.. 그러면 죄인 클라라!! 그대는 그대의 죄를 사실대로 고하고 인정할 것인가!!!"),
        TransitionLine("philip", "필립", "뭔가 이상해...", is_monologue=True),
        TransitionLine("clara", "클라라", "네.. 사실 제가..."),
        TransitionLine("philip", "필립", "잠깐!"),
        TransitionLine("philip", "필립", "저의 수사가 부족했던 것 같군요."),
        TransitionLine("philip", "필립", "하녀 클라라는 범인이 아니라 아직 용의자에 불과합니다!"),
        TransitionLine("mercer", "모란트 머서", "갑자기 그게 무슨 말인가!! 이미 모든 증거가 그녀를 가리키고 있건만!"),
        TransitionLine("philip", "필립", "저에게 수사 시간을 조금 더 주시길 바랍니다."),
        TransitionLine("philip", "필립", "제가 반드시 진실을 밝혀보겠습니다!"),
        TransitionLine("mortimer", "모티어 바스커", "나는 이 자비를 두 번 베풀지 않을 거다. 네 판단으로 인해 저 아이가 더 큰 화를 입을 수도 있어."),
        TransitionLine("philip", "필립", "저의 해결사 인생을 걸고, 진실이라 확신할 수 없다면 결코 범인을 확정할 수 없습니다."),
        TransitionLine("mercer", "모란트 머서", "후작님의 자비를 감히..!"),
        TransitionLine("mortimer", "모티어 바스커", "그만. 그게 유능한 해결사의 자부심인가. 그 자부심이 끝까지 남아 있길 바라지."),
    ]

    part2_lines: list[TransitionLine] = [
        TransitionLine(
            "narration",
            "",
            "바스커 후작이 자리를 떠난다.",
            hide_interaction_hint=True,
            visible_actors=after_mortimer_cast,
            camera_focus_id="mercer",
            camera_offset_x=-60.0,
        ),
        TransitionLine(
            "mercer",
            "모란트 머서",
            "큭.. 죄인 클라라는 하인 숙소에서 나오지 말고 다음 심판을 기다리도록.",
            visible_actors=after_mortimer_cast,
            camera_focus_id="mercer",
            camera_offset_x=-60.0,
        ),
        TransitionLine(
            "mercer",
            "모란트 머서",
            "필립경은 기한 내에 반드시 수사를 마치셔야 할 거요. 아니면 저 하녀가 죄인인 걸 인정하시던가.",
            visible_actors=after_mortimer_cast,
            camera_focus_id="mercer",
            camera_offset_x=-60.0,
        ),
        TransitionLine(
            "narration",
            "",
            "모란트 머서 자작도 자리를 뜬다.",
            hide_interaction_hint=True,
            visible_actors=after_mercer_cast,
            camera_focus_id="clara",
            camera_offset_x=140.0,
        ),
        TransitionLine(
            "clara",
            "클라라",
            "어째서...?",
            visible_actors=after_mercer_cast,
            camera_focus_id="clara",
            camera_offset_x=140.0,
            facings={"clara": "face_philip", "philip": "right"},
        ),
        TransitionLine(
            "philip",
            "필립",
            "난 해결 못 해본 사건이 없거든.",
            visible_actors=after_mercer_cast,
            camera_focus_id="clara",
            camera_offset_x=140.0,
        ),
        TransitionLine(
            "philip",
            "필립",
            "바스커 후작... 겉으로는 자비를 베푸는 척하지만, 클라라의 자백을 받아내려던 게 너무 노골적이었어.",
            is_monologue=True,
            visible_actors=after_mercer_cast,
            camera_focus_id="clara",
            camera_offset_x=140.0,
        ),
        TransitionLine(
            "philip",
            "필립",
            "머서 자작과의 관계도 신경 쓰이는군...",
            is_monologue=True,
            visible_actors=after_mercer_cast,
            camera_focus_id="clara",
            camera_offset_x=140.0,
        ),
        TransitionLine(
            "philip",
            "필립",
            "좋아, 일단 다시 수사부터 해보자..",
            is_monologue=True,
            visible_actors=after_mercer_cast,
            camera_focus_id="clara",
            camera_offset_x=140.0,
        ),
    ]

    part3_office_lines: list[TransitionLine] = [
        TransitionLine("mortimer", "모티어 바스커", "자네가 저 평민이 아무것도 못 할 거라 하지 않았나?"),
        TransitionLine("mercer", "모란트 머서", "죄.. 죄... 죄송합니다... 바스커 후작님.."),
        TransitionLine("mortimer", "모티어 바스커", "이게 얼마나 중요한 일인지 자네도 알고 있지 않은가."),
        TransitionLine("mortimer", "모티어 바스커", "그런데 이게 어떻게 된 거지?"),
        TransitionLine("mercer", "모란트 머서", "제.. 제가 반드시 놈이 아무것도 못 하게 만들겠습니다....!"),
        TransitionLine("mortimer", "모티어 바스커", "주인에게 필요 없는 개가 어떻게 되는지는 잘 알 거라고 믿네."),
        TransitionLine("mortimer", "모티어 바스커", "모란트."),
        TransitionLine("mercer", "모란트 머서", "예... 예...!"),
    ]

    part4_stair_lines: list[TransitionLine] = [
        TransitionLine(
            "philip",
            "필립",
            "자, 다시 수사를 해볼까.",
            hide_interaction_hint=True,
        ),
    ]

    return [
        TransitionStep(
            room_id="hall_y",
            lines=part1_lines,
            visible_actors=podium_cast,
            camera_focus_id="clara",
            camera_offset_x=180.0,
        ),
        TransitionStep(
            room_id="hall_y",
            lines=part2_lines,
            visible_actors=after_mortimer_cast,
            camera_focus_id="mercer",
            camera_offset_x=-60.0,
        ),
        TransitionStep(
            room_id="office_a",
            lines=part3_office_lines,
            visible_actors=office_cast,
            camera_focus_id="mercer",
            camera_offset_x=40.0,
            default_facings={"mercer": "face_right", "mortimer": "face_left"},
        ),
        TransitionStep(
            room_id="hall_y",
            lines=part4_stair_lines,
            visible_actors=stair_cast,
            camera_focus_id="philip",
            camera_offset_x=-140.0,
            hide_all_hints=True,
        ),
    ]


def _build_fallback_portrait(
    body_color: tuple[int, int, int],
    trim_color: tuple[int, int, int],
    reference_size: tuple[int, int] | None = None,
    scale: float = SCALE,
) -> pygame.Surface:
    if reference_size is not None and reference_size[0] > 0 and reference_size[1] > 0:
        w, h = reference_size
    else:
        w = max(64, int(128 * scale))
        h = max(128, int(192 * scale))

    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.ellipse(surf, (0, 0, 0, 105), (w // 2 - int(w * 0.18), h - 14, int(w * 0.36), 12))

    body_w = max(24, int(w * 0.28))
    body_h = max(48, int(h * 0.42))
    body_rect = pygame.Rect(w // 2 - body_w // 2, int(h * 0.42), body_w, body_h)
    pygame.draw.rect(surf, body_color, body_rect, border_radius=8)
    pygame.draw.rect(surf, trim_color, body_rect, 2, border_radius=8)

    head_r = max(12, int(min(w, h) * 0.11))
    head_center = (w // 2, int(h * 0.30))
    pygame.draw.circle(surf, (232, 206, 182), head_center, head_r)
    pygame.draw.circle(surf, trim_color, head_center, head_r, 2)
    return surf


def _to_grayscale_surface(src: pygame.Surface) -> pygame.Surface:
    """현재 화면을 흑백(그레이스케일) 서피스로 변환한다."""
    if hasattr(pygame.transform, "grayscale"):
        return pygame.transform.grayscale(src)

    gray = pygame.Surface(src.get_size(), pygame.SRCALPHA)
    arr3d = pygame.surfarray.pixels3d(gray)
    src3d = pygame.surfarray.array3d(src)
    lum = (
        0.299 * src3d[:, :, 0]
        + 0.587 * src3d[:, :, 1]
        + 0.114 * src3d[:, :, 2]
    ).astype("uint8")
    arr3d[:, :, 0] = lum
    arr3d[:, :, 1] = lum
    arr3d[:, :, 2] = lum
    del arr3d
    return gray


class MidgameOfficeTransitionScene:
    """
    연단 추궁 → 퇴장/독백 → 암전 후 자작의 집무실 대화 → 암전 후 계단 이동 및 수사 복귀를 처리하는 컷신.
    """

    def __init__(
        self,
        font: pygame.font.Font,
        title_font: pygame.font.Font,
        animator: CharacterAnimator | None = None,
        rooms: dict[str, CastleRoomData] | None = None,
        char_dir: Path = CHARACTER_DIR,
        theme: UITheme | None = None,
        steps: list[TransitionStep] | None = None,
        small_font: pygame.font.Font | None = None,
    ) -> None:
        self.font = font
        self.title_font = title_font
        self.small_font = small_font or font
        self.char_dir = char_dir
        self.theme = theme or UITheme()

        self.philip_animator = animator or load_character_animator(
            character_name="philip",
            char_dir=self.char_dir,
            scale=SCALE,
        )
        self.rooms = rooms if rooms is not None else create_castle_rooms(floor_y=DEFAULT_FLOOR_Y)
        self.custom_steps = steps

        self.draw_w, self.draw_h = self.philip_animator.get_current_frame().get_size()
        self.current_room_id = "hall_y"
        self.camera_x = 0.0
        self._snow_layers: dict[str, WindowSnow | None] = {}

        self.room_positions: dict[str, dict[str, float]] = {
            "hall_y": {
                "noble_female": 95.0,
                "noble_male": 160.0,
                "female_servant": 330.0,
                "male_servant": 405.0,
                "philip": 545.0,
                "clara": 635.0,
                "mercer": 945.0,
                "mortimer": 1035.0,
                "sebastian": 1205.0,
            },
            "office_a": {
                "mercer": 540.0,
                "mortimer": 670.0,
            },
        }
        self.y_offsets: dict[str, dict[str, float]] = {
            "hall_y": {
                "noble_female": 0.0,
                "noble_male": 0.0,
                "female_servant": 0.0,
                "male_servant": 0.0,
                "philip": 22.0,
                "clara": 22.0,
                "mercer": -18.0,
                "mortimer": -18.0,
                "sebastian": 0.0,
            },
            "office_a": {
                "mercer": 0.0,
                "mortimer": 0.0,
            },
        }

        # 각 캐릭터의 "현재 화면 기준 반전 모드"
        # "default": 연단 기준 원본 스프라이트 방향 (philip, 좌측 엑스트라, clara, mercer, mortimer, sebastian 모두 우측 향함)
        # "flipped": 좌우 반전 (좌측 향함)
        self.default_modes: dict[str, str] = {
            "philip": "default",          # 클라라 왼쪽 -> 오른쪽(클라라 쪽)
            "noble_female": "default",    # 클라라 왼쪽 -> 오른쪽
            "noble_male": "default",      # 클라라 왼쪽 -> 오른쪽
            "female_servant": "default",  # 클라라 왼쪽 -> 오른쪽
            "male_servant": "default",    # 클라라 왼쪽 -> 오른쪽
            "clara": "default",           # 클라라 오른쪽(영주·후작 쪽)을 봄
            "mercer": "flipped",          # 클라라 오른쪽 -> 필립 쪽(왼쪽)
            "mortimer": "flipped",        # 클라라 오른쪽 -> 필립 쪽(왼쪽)
            "sebastian": "flipped",       # 클라라 오른쪽 -> 필립 쪽(왼쪽)
        }
        self.locked_modes: dict[str, str] = dict(self.default_modes)
        self.active_modes: dict[str, str] = dict(self.default_modes)

        self.animators: dict[str, CharacterAnimator] = {}
        self.sprites: dict[str, pygame.Surface] = {}
        self._load_cast_sprites()

        self.steps: list[TransitionStep] = []
        self._step_index: int = 0
        self._line_index: int = 0
        self.finished: bool = False
        self.typewriter = TypewriterState(chars_per_sec=DEFAULT_CHARS_PER_SEC)

        self._fade_active: bool = False
        self._fade_phase: str = "idle"
        self._fade_alpha: int = 0
        self._fade_timer: float = 0.0
        self._fade_out_dur: float = 0.42
        self._fade_hold_dur: float = 0.22
        self._fade_in_dur: float = 0.42
        self._pending_step_index: int | None = None
        self._fade_surface = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self._hud_surface = pygame.Surface((WIDTH, 48), pygame.SRCALPHA)
        self._hud_surface.fill((12, 14, 22, 165))
        self._scene_buffer = pygame.Surface((WIDTH, HEIGHT))

        self.start()

    def _resolve_mode_from_tag(self, actor_id: str, tag: str) -> str:
        """대사/스텝에서 지정한 방향 태그를 실제 서피스 반전 모드('default' / 'flipped')로 변환한다."""
        if tag == "face_philip":
            # 클라라(x=635)가 왼쪽의 필립(x=545)을 보려면 반전("flipped")
            return "flipped" if actor_id == "clara" else "default"
        if tag == "face_right":
            # 오른쪽을 보게 함 ("default")
            return "default"
        if tag == "face_left":
            # 왼쪽을 보게 함 ("flipped")
            return "flipped"
        if tag == "right":
            return "default"
        if tag == "left":
            return "flipped"
        return self.locked_modes.get(actor_id, self.default_modes.get(actor_id, "default"))

    def _apply_mode_to_sprite(self, actor_id: str, base_surf: pygame.Surface, mode: str) -> pygame.Surface:
        if mode == "flipped":
            return pygame.transform.flip(base_surf, True, False)
        return base_surf

    @property
    def current_room(self) -> CastleRoomData:
        return self.rooms.get(self.current_room_id) or next(iter(self.rooms.values()))

    @property
    def current_step(self) -> TransitionStep | None:
        if 0 <= self._step_index < len(self.steps):
            return self.steps[self._step_index]
        return None

    @property
    def current_line(self) -> TransitionLine | None:
        step = self.current_step
        if step is None or not (0 <= self._line_index < len(step.lines)):
            return None
        return step.lines[self._line_index]

    def _active_visible_actors(self) -> tuple[str, ...]:
        line = self.current_line
        if line is not None and line.visible_actors is not None:
            return line.visible_actors
        step = self.current_step
        return step.visible_actors if step is not None else ()

    def _sync_line_facings(self) -> None:
        self.active_modes = dict(self.locked_modes)
        step = self.current_step
        if step is not None and step.default_facings:
            for actor_id, tag in step.default_facings.items():
                self.active_modes[actor_id] = self._resolve_mode_from_tag(actor_id, tag)
        line = self.current_line
        if line is not None and line.facings:
            for actor_id, tag in line.facings.items():
                resolved = self._resolve_mode_from_tag(actor_id, tag)
                self.active_modes[actor_id] = resolved
                self.locked_modes[actor_id] = resolved

    def _window_snow(self) -> WindowSnow | None:
        rid = self.current_room_id
        if rid not in self._snow_layers:
            self._snow_layers[rid] = create_window_snow(self.current_room)
        return self._snow_layers[rid]

    def _try_load_animator(self, candidates: tuple[str, ...]) -> CharacterAnimator | None:
        for name in candidates:
            if (self.char_dir / f"{name}_idle.png").exists():
                return load_character_animator(
                    character_name=name,
                    char_dir=self.char_dir,
                    scale=SCALE,
                )
        return None

    def _load_cast_sprites(self) -> None:
        self.animators.clear()
        self.animators["philip"] = self.philip_animator
        philip_frame = self.philip_animator.get_current_frame()
        ref_size = (philip_frame.get_width(), philip_frame.get_height())
        self.sprites["philip"] = philip_frame

        cast_candidates: dict[str, tuple[str, ...]] = {
            "mercer": ("morant_mercer", "mercer", "morant"),
            "mortimer": ("mortier_basker", "mortimer", "basker"),
            "clara": ("clara",),
            "sebastian": ("sebastian", "butler"),
        }
        for actor_id, candidates in cast_candidates.items():
            anim = self._try_load_animator(candidates)
            if anim is not None:
                anim.set_state("idle", "right")
                self.animators[actor_id] = anim
                self.sprites[actor_id] = anim.get_current_frame()

        if "mercer" not in self.sprites:
            self.sprites["mercer"] = _build_fallback_portrait(
                (82, 42, 54), (215, 180, 95), reference_size=ref_size
            )
        if "mortimer" not in self.sprites:
            self.sprites["mortimer"] = _build_fallback_portrait(
                (54, 34, 78), (205, 165, 95), reference_size=ref_size
            )
        if "clara" not in self.sprites:
            maid_frames = load_maid_extra_frames(self.char_dir / "Maid_extra_idle.png", cols=10, scale=SCALE)
            self.sprites["clara"] = (
                maid_frames[0] if maid_frames else _build_fallback_portrait((65, 78, 108), (225, 225, 235), ref_size)
            )
        if "sebastian" not in self.sprites:
            self.sprites["sebastian"] = _build_fallback_portrait(
                (42, 46, 62), (210, 195, 150), reference_size=ref_size
            )

        maid_frames = load_maid_extra_frames(self.char_dir / "Maid_extra_idle.png", cols=10, scale=SCALE)
        self.sprites["female_servant"] = (
            maid_frames[0] if maid_frames else _build_fallback_portrait((72, 88, 102), (210, 215, 225), ref_size)
        )

        servant_frames = load_male_servant_frames(self.char_dir / "male_servant_idle.png", scale=SCALE)
        self.sprites["male_servant"] = (
            servant_frames[0] if servant_frames else _build_fallback_portrait((78, 66, 54), (195, 175, 140), ref_size)
        )

        noble_female_frames = load_maid_extra_frames(
            self.char_dir / "Noble_female_extra_idle.png", cols=10, scale=SCALE
        )
        self.sprites["noble_female"] = (
            noble_female_frames[0]
            if noble_female_frames
            else _build_fallback_portrait((118, 48, 72), (230, 195, 130), reference_size=ref_size)
        )

        noble_male_frames = load_maid_extra_frames(
            self.char_dir / "Noble_male_extra_idle.png", cols=10, scale=SCALE
        )
        self.sprites["noble_male"] = (
            noble_male_frames[0]
            if noble_male_frames
            else _build_fallback_portrait((46, 62, 98), (215, 185, 115), reference_size=ref_size)
        )

    def _actor_pos(self, actor_id: str) -> float:
        room_map = self.room_positions.get(self.current_room_id, {})
        if actor_id in room_map:
            return room_map[actor_id]
        hall_map = self.room_positions.get("hall_y", {})
        return hall_map.get(actor_id, WIDTH * 0.5)

    def _actor_y_offset(self, actor_id: str) -> float:
        room_map = self.y_offsets.get(self.current_room_id, {})
        return room_map.get(actor_id, 0.0)

    def _update_camera(self, snap: bool = False) -> None:
        step = self.current_step
        line = self.current_line
        world_w = self.current_room.world_w
        max_cam = max(0.0, float(world_w - WIDTH))

        if step is not None:
            focus_id = line.camera_focus_id if (line and line.camera_focus_id) else step.camera_focus_id
            offset_x = line.camera_offset_x if (line and line.camera_offset_x is not None) else step.camera_offset_x
            focus_x = self._actor_pos(focus_id) + offset_x
        else:
            focus_x = WIDTH * 0.5

        target = max(0.0, min(max_cam, focus_x - WIDTH * 0.5))
        if snap:
            self.camera_x = target
        else:
            self.camera_x += (target - self.camera_x) * 0.16

    def _apply_step(self, step_idx: int, snap_camera: bool = True) -> None:
        self._step_index = step_idx
        self._line_index = 0
        step = self.current_step
        if step is None:
            self.finished = True
            self.typewriter.reset()
            return

        if step.room_id in self.rooms:
            self.current_room_id = step.room_id

        self._sync_line_facings()

        if step.lines:
            self.typewriter.set_text(step.lines[0].text, reveal_first_char=True)
        else:
            self.typewriter.reset()

        self._update_camera(snap=snap_camera)

    def _begin_blackout_to_step(self, next_step_idx: int) -> None:
        self._pending_step_index = next_step_idx
        self._fade_active = True
        self._fade_phase = "fade_out"
        self._fade_alpha = 0
        self._fade_timer = 0.0

    def start(self) -> None:
        self.locked_modes = dict(self.default_modes)
        self.active_modes = dict(self.default_modes)
        self.steps = list(self.custom_steps) if self.custom_steps is not None else build_midgame_transition_steps()
        self.finished = False
        self._fade_active = False
        self._fade_phase = "idle"
        self._fade_alpha = 0
        self._fade_timer = 0.0
        self._pending_step_index = None
        self._apply_step(0, snap_camera=True)

    def _advance(self) -> None:
        if self.finished or self._fade_active:
            return
        if not self.typewriter.is_done:
            self.typewriter.finish_now()
            return

        step = self.current_step
        if step is None:
            self.finished = True
            return

        if self._line_index + 1 < len(step.lines):
            self._line_index += 1
            self._sync_line_facings()
            self.typewriter.set_text(step.lines[self._line_index].text, reveal_first_char=True)
            return

        if self._step_index + 1 < len(self.steps):
            self._begin_blackout_to_step(self._step_index + 1)
        else:
            self.finished = True
            self.typewriter.reset()

    def handle_event(self, event: pygame.event.Event) -> None:
        if self._fade_active or self.finished:
            return
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_e):
            self._advance()

    def _update_fade(self, dt: float) -> None:
        if not self._fade_active:
            return
        self._fade_timer += dt

        if self._fade_phase == "fade_out":
            ratio = min(1.0, self._fade_timer / self._fade_out_dur)
            self._fade_alpha = int(255 * ratio)
            if ratio >= 1.0:
                self._fade_alpha = 255
                self._fade_phase = "hold"
                self._fade_timer = 0.0
                if self._pending_step_index is not None:
                    self._apply_step(self._pending_step_index, snap_camera=True)
                    self._pending_step_index = None

        elif self._fade_phase == "hold":
            self._fade_alpha = 255
            if self._fade_timer >= self._fade_hold_dur:
                self._fade_phase = "fade_in"
                self._fade_timer = 0.0

        elif self._fade_phase == "fade_in":
            ratio = min(1.0, self._fade_timer / self._fade_in_dur)
            self._fade_alpha = int(255 * (1.0 - ratio))
            if ratio >= 1.0:
                self._fade_active = False
                self._fade_phase = "idle"
                self._fade_alpha = 0
                self._fade_timer = 0.0

    def update(self, dt: float) -> bool:
        if self.finished:
            return True

        dt = min(dt, 0.05)
        snow = self._window_snow()
        if snow is not None:
            snow.update(dt)

        for actor_id, anim in self.animators.items():
            anim.set_state("idle", "right")
            anim.update(dt)
            self.sprites[actor_id] = anim.get_current_frame()

        if not self._fade_active:
            self.typewriter.update(dt)
            self._update_camera(snap=False)
        else:
            self._update_fade(dt)

        return self.finished

    def _draw_narration_box(self, screen: pygame.Surface, text: str) -> None:
        box = pygame.Rect(160, HEIGHT - 165, WIDTH - 320, 95)
        pygame.draw.rect(screen, (18, 21, 32), box, border_radius=6)
        pygame.draw.rect(screen, (195, 175, 120), box, 2, border_radius=6)
        surf = self.font.render(text, True, (240, 242, 248))
        screen.blit(surf, (box.centerx - surf.get_width() // 2, box.centery - surf.get_height() // 2))

    def draw(self, screen: pygame.Surface) -> None:
        room = self.current_room
        cam_x = int(self.camera_x)
        step = self.current_step
        cur_line = self.current_line
        visible_ids = set(self._active_visible_actors())
        hide_hints = bool(step.hide_all_hints) if step is not None else False
        is_monologue = bool(cur_line.is_monologue) and not self.finished

        target_surf = self._scene_buffer if is_monologue else screen

        if room.bg_image is not None:
            target_surf.blit(room.bg_image, (-cam_x, 0))
        else:
            target_surf.fill(room.bg_color)
            pygame.draw.line(target_surf, (150, 155, 175), (0, room.floor_y), (WIDTH, room.floor_y), 3)

        snow = self._window_snow()
        if snow is not None:
            snow.draw(target_surf, cam_x, "far")

        active_speaker = cur_line.speaker_id if cur_line is not None else ""
        anchors: dict[str, pygame.Rect] = {}

        for actor_id in self._active_visible_actors():
            if actor_id not in visible_ids:
                continue
            raw_sprite = self.sprites.get(actor_id)
            if raw_sprite is None:
                continue
            mode = self.active_modes.get(actor_id, self.default_modes.get(actor_id, "default"))
            draw_sprite = self._apply_mode_to_sprite(actor_id, raw_sprite, mode)
            world_x = self._actor_pos(actor_id)
            y_offset = self._actor_y_offset(actor_id)
            floor_y = get_room_floor_y(room, world_x, draw_sprite.get_width()) + y_offset
            draw_x = int(world_x - cam_x - draw_sprite.get_width() * 0.5)
            draw_y = int(floor_y - draw_sprite.get_height())
            target_surf.blit(draw_sprite, (draw_x, draw_y))
            anchors[actor_id] = pygame.Rect(draw_x, draw_y, draw_sprite.get_width(), draw_sprite.get_height())

        if snow is not None:
            snow.draw(target_surf, cam_x, "near")

        if is_monologue:
            gray_world = _to_grayscale_surface(self._scene_buffer)
            screen.blit(gray_world, (0, 0))

        if cur_line is not None and not self.finished:
            if cur_line.speaker_id == "narration":
                self._draw_narration_box(screen, cur_line.text)
            else:
                anchor = anchors.get(
                    active_speaker,
                    pygame.Rect(WIDTH // 2 - 40, DEFAULT_FLOOR_Y - 180, 80, 160),
                )
                is_philip = active_speaker == "philip"
                draw_speech_box(
                    screen=screen,
                    font=self.font,
                    message=cur_line.text,
                    anchor_rect=anchor,
                    bg_color=self.theme.player_bubble_bg if is_philip else self.theme.prop_bubble_bg,
                    border_color=self.theme.player_bubble_border if is_philip else (215, 185, 105),
                    text_color=self.theme.text_color,
                    speaker=cur_line.speaker_name,
                    typewriter=self.typewriter,
                    monologue=cur_line.is_monologue,
                )

            if not hide_hints and not cur_line.hide_interaction_hint:
                hint = self.small_font.render("E / Space / Enter 대사 진행   ESC 일시정지", True, (220, 228, 240))
                screen.blit(hint, (WIDTH // 2 - hint.get_width() // 2, HEIGHT - 34))

        if not hide_hints:
            screen.blit(self._hud_surface, (0, 0))
            info = self.font.render(f"{room.name}", True, (235, 240, 250))
            screen.blit(info, (20, 12))

        if self._fade_active and self._fade_alpha > 0:
            self._fade_surface.fill((0, 0, 0, self._fade_alpha))
            screen.blit(self._fade_surface, (0, 0))


if __name__ == "__main__":
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("MidgameOfficeTransitionScene 단독 테스트")
    clock = pygame.time.Clock()

    font = pygame.font.Font(None, 24)
    title_font = pygame.font.Font(None, 44)
    for candidate in ("malgungothic", "nanumgothic", "gulim", "arial"):
        matched = pygame.font.match_font(candidate)
        if matched:
            font = pygame.font.Font(matched, 20)
            title_font = pygame.font.Font(matched, 42)
            break

    scene = MidgameOfficeTransitionScene(
        font=font,
        title_font=title_font,
        small_font=font,
        rooms=create_castle_rooms(floor_y=DEFAULT_FLOOR_Y),
    )

    running = True
    while running:
        pygame.event.pump()
        dt = clock.tick(60) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False
            else:
                scene.handle_event(event)

        if scene.update(dt):
            print("MidgameOfficeTransitionScene 완료 -> 2차 자유 수사 전환")
            running = False

        scene.draw(screen)
        pygame.display.flip()

    pygame.quit()# [AI] 끝
