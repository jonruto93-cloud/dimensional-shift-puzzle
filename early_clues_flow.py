from __future__ import annotations

from dataclasses import dataclass, field
import importlib.util
import math
from pathlib import Path
import sys
from typing import Callable
import pygame

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from castle_map_data import (
    CHARACTER_DIR,
    DEFAULT_FLOOR_Y,
    FRAME_H,
    FRAME_W,
    HEIGHT,
    MOVE_SPEED,
    ROOM_WALK_BOUNDS,
    RUN_SPEED,
    SCALE,
    WIDTH,
    CastleRoomData,
    CharacterAnimator,
    NpcData,
    PuzzleResult,
    PuzzleTrigger,
    WindowSnow,
    create_castle_rooms,
    create_window_snow,
    get_room_floor_y,
    load_character_animator,
    load_male_servant_frames,
    slice_strip,
)
from ui.dialogue import (
    DEFAULT_CHARS_PER_SEC,
    TypewriterState,
    UITheme,
    draw_speech_box,
)


PREREQUISITE_CLUE_IDS: tuple[str, ...] = (
    "debt_notice",
    "broken_wineglass",
    "poison_vial",
)
LEDGER_CLUE_ID = "tyrant_ledger"
LEDGER_DETAIL_TEXT = "자작의 집무실에서 확보한 장부. 헨리 마크로프트가 얼마나 악덕 귀족인 지 적혀있다."
OFFICE_GUARD_NPC_ID = "servant_office_guard"
LORD_NPC_ID = "lord_office_a"
THREE_CLUES_WALK_DISTANCE: float = 65.0


def _load_yeongju_office_module():
    candidates = [
        PROJECT_ROOT / "yeongju_office.py",
        PROJECT_ROOT / "puzzles" / "yeongju_office.py",
        PROJECT_ROOT / "scenes" / "yeongju_office.py",
        PROJECT_ROOT.parent / "yeongju_office.py",
    ]
    for path in candidates:
        if path.exists():
            spec = importlib.util.spec_from_file_location("yeongju_office_ext", str(path))
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                return mod
    return None


_EXT_OFFICE = _load_yeongju_office_module()


@dataclass
class DialogueStep:
    speaker: str  # "필립" | "하녀" | "남자 하인" | "모란트 머서"
    text: str


@dataclass
class ClueEntry:
    clue_id: str
    title: str
    room_id: str
    x: float
    detail: str
    dialogue: list[DialogueStep] = field(default_factory=list)
    requires_prereqs: bool = False
    puzzle_trigger: PuzzleTrigger | None = None
    collected: bool = False


# [AI: Gemini] 시작 - 홍준서: OfficePuzzleOverlay, InvestigationNotebook - 초기 수사 퍼즐 오버레이 및 수첩 데이터 구조
class OfficePuzzleOverlay:
    """yeongju_office.py의 OfficeScene(진술과 증거 대조 -> 거짓말한 사람 지목 -> 장부 회수)을 연동하는 오버레이."""

    PUZZLE_W, PUZZLE_H = 1240, 720

    def __init__(self, trigger: PuzzleTrigger) -> None:
        self.trigger = trigger
        self.is_open: bool = False
        self.solved: bool = False
        self.offset_x: int = max(0, (WIDTH - self.PUZZLE_W) // 2)
        self.offset_y: int = max(0, (HEIGHT - self.PUZZLE_H) // 2)
        self.scene = None

    def _ensure_scene(self) -> None:
        if self.scene is not None:
            return
        if _EXT_OFFICE is not None and hasattr(_EXT_OFFICE, "OFFICE") and hasattr(_EXT_OFFICE, "OfficeScene"):
            load_fn = getattr(_EXT_OFFICE, "load_font", None)
            if callable(load_fn):
                fonts = (load_fn(20), load_fn(17), load_fn(28))
            else:
                fonts = (
                    pygame.font.SysFont("malgungothic", 20),
                    pygame.font.SysFont("malgungothic", 17),
                    pygame.font.SysFont("malgungothic", 28, bold=True),
                )
            office_data = dict(_EXT_OFFICE.OFFICE)
            if "reward" in office_data and isinstance(office_data["reward"], dict):
                reward_copy = dict(office_data["reward"])
                reward_copy["desc"] = LEDGER_DETAIL_TEXT
                office_data["reward"] = reward_copy
            self.scene = _EXT_OFFICE.OfficeScene(office_data, fonts)

    def open(self) -> None:
        self._ensure_scene()
        self.is_open = True
        if self.scene is not None and not self.solved:
            self.scene.reset()

    def close(self) -> None:
        self.is_open = False

    def _to_local_pos(self, pos: tuple[int, int]) -> tuple[int, int]:
        return (pos[0] - self.offset_x, pos[1] - self.offset_y)

    def handle_event(self, event: pygame.event.Event) -> PuzzleResult | None:
        if not self.is_open:
            return None

        self._ensure_scene()
        if self.scene is None:
            # yeongju_office.py를 찾지 못했을 때의 안전 폴백
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.close()
                elif event.key in (pygame.K_e, pygame.K_SPACE, pygame.K_RETURN):
                    self.solved = True
                    self.close()
                    return PuzzleResult(
                        puzzle_id=self.trigger.puzzle_id,
                        cleared=True,
                        unlocked_clues=[self.trigger.reward_clue_id] if self.trigger.reward_clue_id else [],
                        note="악덕 귀족 소문 장부 확보",
                    )
            return None

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.close()
                return None
            self.scene.handle_key(event.key)
            if getattr(self.scene, "done", False):
                self.solved = True
                self.close()
                return PuzzleResult(
                    puzzle_id=self.trigger.puzzle_id,
                    cleared=True,
                    unlocked_clues=[self.trigger.reward_clue_id] if self.trigger.reward_clue_id else [],
                    note="영주의 집무실 진술·증거 대조 완료",
                )

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            local_pos = self._to_local_pos(event.pos)
            if getattr(self.scene, "done", False):
                if hasattr(self.scene, "retry_btn") and self.scene.retry_btn.hit(local_pos):
                    self.scene.reset()
                    return None
                self.solved = True
                self.close()
                return PuzzleResult(
                    puzzle_id=self.trigger.puzzle_id,
                    cleared=True,
                    unlocked_clues=[self.trigger.reward_clue_id] if self.trigger.reward_clue_id else [],
                    note="영주의 집무실 진술·증거 대조 완료",
                )

            self.scene.handle_click(local_pos)
            if getattr(self.scene, "done", False):
                self.solved = True
                self.close()
                return PuzzleResult(
                    puzzle_id=self.trigger.puzzle_id,
                    cleared=True,
                    unlocked_clues=[self.trigger.reward_clue_id] if self.trigger.reward_clue_id else [],
                    note="영주의 집무실 진술·증거 대조 완료",
                )

        return None

    def draw(self, screen: pygame.Surface) -> None:
        if not self.is_open:
            return

        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 185))
        screen.blit(shade, (0, 0))

        self._ensure_scene()
        if self.scene is None:
            return

        canvas = pygame.Surface((self.PUZZLE_W, self.PUZZLE_H))
        canvas.fill((20, 16, 14))
        t = pygame.time.get_ticks() / 1000.0
        self.scene.draw(canvas, t)
        screen.blit(canvas, (self.offset_x, self.offset_y))


@dataclass
class InvestigationNotebook:
    """획득한 단서를 보관하는 수사 수첩."""

    entries: list[ClueEntry] = field(default_factory=list)
    is_open: bool = False
    selected_idx: int = 0

    def add_clue(self, clue: ClueEntry) -> bool:
        if any(item.clue_id == clue.clue_id for item in self.entries):
            return False
        self.entries.append(clue)
        self.selected_idx = len(self.entries) - 1
        return True

    def toggle(self) -> None:
        self.is_open = not self.is_open

    def move_selection(self, delta: int) -> None:
        if not self.entries:
            self.selected_idx = 0
            return
        self.selected_idx = (self.selected_idx + delta) % len(self.entries)


# [AI] 끝
def build_investigation_start_monologue() -> list[DialogueStep]:
    """연단에서 영주와 대화 종료 후 자유 추리 시작 시 필립 독백."""
    return [
        DialogueStep("필립", '"좋아, 이제 수사를 시작해볼까"'),
    ]


def build_all_three_clues_monologue() -> list[DialogueStep]:
    """초반 단서 3개를 전부 모은 뒤 필립이 조금 이동했을 때 나오는 독백."""
    return [
        DialogueStep("필립", '"얼추 수사가 다 진행이 된 것 같군.."'),
        DialogueStep("필립", '"영주를 찾아가야겠어"'),
    ]


def build_morant_mercer_dialogue() -> list[DialogueStep]:
    """소문 장부 획득 후 필립과 모란트 머서 자작의 대화."""
    return [
        DialogueStep("모란트 머서", "'필립경, 수사가 끝났는가?'"),
        DialogueStep("필립", '"네, 끝난 것 같습니다...!"'),
        DialogueStep("모란트 머서", "'오, 역시 유능한 해결사라고 불리는 이유가 있어'"),
        DialogueStep("필립", '"하하, 제가 유능한 편이긴"'),
        DialogueStep("필립", '"클라라라는 이름의 하녀를 불러주실 수 있을까요?"'),
        DialogueStep("모란트 머서", "'범인을 찾았나보군, 알겠네.'"),
    ]


# [AI: Gemini] 시작 - 홍준서: EarlyClueFlowController - 초기 단서 수집 흐름, 씬 페이드 트랜지션 및 대사 진행 연동 어댑터
class EarlyClueFlowController:
    """초반 3개 단서 수집 -> 집무실 앞 하인 대화/퇴장 -> 영주의 집무실(yeongju_office.py) 퍼즐 -> 필립 & 영주 대화 -> 검은 화면 후 다음 씬 전환."""

    def __init__(
        self,
        clues: dict[str, ClueEntry] | None = None,
        chars_per_sec: float = DEFAULT_CHARS_PER_SEC,
        on_next_scene: Callable[[], None] | None = None,
        auto_start_monologue: bool = False,
    ) -> None:
        self.clues: dict[str, ClueEntry] = clues if clues is not None else create_early_and_ledger_clues()
        self.notebook = InvestigationNotebook()
        self.last_banner: str = "주변의 빛나는 단서를 찾아 [E]로 조사하세요. ([I] 수사 수첩)"
        self.banner_timer: float = 4.0
        self.on_next_scene = on_next_scene

        self.active_steps: list[DialogueStep] = []
        self.line_index: int = 0
        self.typewriter = TypewriterState(chars_per_sec=chars_per_sec)

        # 자유 추리 진입 독백 및 3단서 완료 독백(이동 후 출력) 상태
        self.investigation_started_monologue_shown: bool = False
        self.pending_three_clues_monologue: bool = False
        self.three_clues_walk_waiting: bool = False
        self.three_clues_anchor_x: float | None = None
        self.three_clues_moved_dist: float = 0.0
        self.three_clues_monologue_shown: bool = False

        # 집무실 앞 남자 하인 / 모란트 머서 / 검은 화면 전환 상태
        self.office_unlocked_by_guard: bool = False
        self.guard_exiting: bool = False
        self.guard_gone: bool = False

        self.pending_mercer_after_ledger_dialogue: bool = False
        self.mercer_entering: bool = False
        self.mercer_arrived: bool = False
        self.mercer_dialogue_done: bool = False

        # 영주 마지막 대사 후 검은 화면 전환 상태
        self.blackout_active: bool = False
        self.blackout_alpha: float = 0.0
        self.blackout_hold_timer: float = 0.0
        self.next_scene_triggered: bool = False

        ledger_clue = self.clues.get(LEDGER_CLUE_ID)
        default_trigger = (
            ledger_clue.puzzle_trigger
            if ledger_clue is not None and ledger_clue.puzzle_trigger is not None
            else PuzzleTrigger(
                puzzle_id="puzzle_yeongju_office",
                required_clues=list(PREREQUISITE_CLUE_IDS),
                reward_clue_id=LEDGER_CLUE_ID,
                title="영주의 집무실 — 진술과 증거 대조",
                question="어젯밤 집무실에서 장부를 숨긴 사람을 진술과 증거로 찾아내십시오.",
            )
        )
        self.ledger_puzzle = OfficePuzzleOverlay(default_trigger)

        if auto_start_monologue:
            self.start_free_investigation()

    def start_free_investigation(self) -> None:
        """연단에서 영주와의 대화 종료 후 자유 추리 시작 시 필립 독백을 출력한다."""
        if self.investigation_started_monologue_shown:
            return
        self.investigation_started_monologue_shown = True
        self.start_dialogue(build_investigation_start_monologue())

    def arm_three_clues_walk_monologue(self, start_px: float) -> None:
        """3번째 단서 조사 대사가 끝난 뒤 필립이 조금 이동하면 독백이 뜨도록 대기시킨다."""
        if self.three_clues_monologue_shown:
            return
        self.three_clues_walk_waiting = True
        self.three_clues_anchor_x = start_px
        self.three_clues_moved_dist = 0.0

    def notify_player_moved(self, current_px: float, min_walk_dist: float = THREE_CLUES_WALK_DISTANCE) -> None:
        """플레이어 이동 거리를 누적해 기준치 이상 움직이면 3단서 완료 독백을 시작한다."""
        if not self.three_clues_walk_waiting or self.three_clues_monologue_shown:
            return
        if self.three_clues_anchor_x is None:
            self.three_clues_anchor_x = current_px
            return
        delta = abs(current_px - self.three_clues_anchor_x)
        self.three_clues_moved_dist = max(self.three_clues_moved_dist, delta)
        if self.three_clues_moved_dist >= min_walk_dist and not self.is_speaking:
            self.three_clues_walk_waiting = False
            self.three_clues_monologue_shown = True
            self.start_dialogue(build_all_three_clues_monologue())

    @property
    def is_puzzle_open(self) -> bool:
        return self.ledger_puzzle.is_open

    @property
    def is_speaking(self) -> bool:
        return bool(self.active_steps) and 0 <= self.line_index < len(self.active_steps)

    @property
    def is_transitioning_to_black(self) -> bool:
        return self.blackout_active or self.next_scene_triggered

    def current_step(self) -> DialogueStep | None:
        if not self.is_speaking:
            return None
        return self.active_steps[self.line_index]

    def start_dialogue(self, steps: list[DialogueStep]) -> None:
        cleaned = [s for s in steps if s.text.strip()]
        if not cleaned:
            self.active_steps = []
            self.line_index = 0
            self.typewriter.reset()
            return
        self.active_steps = cleaned
        self.line_index = 0
        self.typewriter.set_text(self.active_steps[0].text, reveal_first_char=True)

    def advance_dialogue(self) -> bool:
        """대사 진행. 아직 대사가 남아 있으면 True, 모두 끝나면 False 반환."""
        step = self.current_step()
        if step is None:
            return False
        if not self.typewriter.is_done:
            self.typewriter.finish_now()
            return True

        if self.line_index + 1 < len(self.active_steps):
            self.line_index += 1
            self.typewriter.set_text(self.active_steps[self.line_index].text, reveal_first_char=True)
            return True

        self.active_steps = []
        self.line_index = 0
        self.typewriter.reset()
        return False

    def begin_blackout_transition(self, hold_duration: float = 0.65) -> None:
        """영주 마지막 대사 종료 후 검은 화면으로 암전한 뒤 다음 씬으로 넘어간다."""
        if self.blackout_active or self.next_scene_triggered:
            return
        self.blackout_active = True
        self.blackout_alpha = max(self.blackout_alpha, 18.0)
        self.blackout_hold_timer = hold_duration
        self.banner_timer = 0.0

    def reset_blackout(self) -> None:
        """암전 전환 상태를 초기화한다."""
        self.blackout_active = False
        self.blackout_alpha = 0.0
        self.blackout_hold_timer = 0.0
        self.next_scene_triggered = False

    def on_dialogue_finished(self, current_px: float | None = None) -> None:
        """현재 말풍선 대사가 끝난 뒤 이동 대기 독백, 영주 등장, 또는 검은 화면 전환을 처리한다."""
        if self.pending_three_clues_monologue and not self.three_clues_monologue_shown:
            self.pending_three_clues_monologue = False
            self.arm_three_clues_walk_monologue(current_px if current_px is not None else 0.0)
            return

        if self.pending_mercer_after_ledger_dialogue:
            self.pending_mercer_after_ledger_dialogue = False
            self.mercer_entering = True
            self.set_banner("모란트 머서 자작이 집무실로 들어옵니다...", 3.0)
            return

        if self.mercer_arrived and not self.mercer_dialogue_done:
            self.mercer_dialogue_done = True
            self.begin_blackout_transition()

    def set_banner(self, text: str, duration: float = 3.5) -> None:
        if self.is_transitioning_to_black:
            return
        self.last_banner = text
        self.banner_timer = duration

    def update(self, dt: float) -> None:
        if self.banner_timer > 0.0:
            self.banner_timer = max(0.0, self.banner_timer - dt)
        if self.is_speaking:
            self.typewriter.update(dt)

        if self.blackout_active:
            fade_speed = 460.0
            if self.blackout_alpha < 255.0:
                self.blackout_alpha = min(255.0, self.blackout_alpha + fade_speed * dt)
            else:
                self.blackout_hold_timer -= dt
                if self.blackout_hold_timer <= 0.0 and not self.next_scene_triggered:
                    self.next_scene_triggered = True
                    if self.on_next_scene is not None:
                        self.on_next_scene()

    def draw_blackout_overlay(self, screen: pygame.Surface) -> None:
        """검은 화면 전환 오버레이를 그린다(텍스트 없이 순수 검은 화면만 출력)."""
        if self.blackout_alpha <= 0.0 and not self.next_scene_triggered:
            return
        alpha = 255 if self.next_scene_triggered else max(0, min(255, int(self.blackout_alpha)))
        black_surf = pygame.Surface((WIDTH, HEIGHT))
        black_surf.fill((0, 0, 0))
        black_surf.set_alpha(alpha)
        screen.blit(black_surf, (0, 0))

    def prereq_clues(self) -> list[ClueEntry]:
        return [self.clues[cid] for cid in PREREQUISITE_CLUE_IDS if cid in self.clues]

    def collected_prereq_count(self) -> tuple[int, int]:
        items = self.prereq_clues()
        return sum(1 for c in items if c.collected), len(items)

    def has_all_prereqs(self) -> bool:
        done, total = self.collected_prereq_count()
        return total > 0 and done == total

    def can_obtain_ledger(self) -> bool:
        return self.has_all_prereqs()

    def active_clues_in_room(self, room_id: str) -> list[ClueEntry]:
        return [c for c in self.clues.values() if c.room_id == room_id and not c.collected]

    def find_nearby_clue(self, room_id: str, px: float, draw_w: int, interact_range: float = 84.0) -> ClueEntry | None:
        p_center = px + draw_w * 0.5
        best: ClueEntry | None = None
        best_dist = interact_range
        for clue in self.active_clues_in_room(room_id):
            dist = abs(clue.x - p_center)
            if dist <= best_dist:
                best_dist = dist
                best = clue
        return best

    def talk_to_office_guard(self, block_only: bool = False) -> tuple[bool, str]:
        """자작의 집무실 문 상호작용(W/↑) 또는 하인 대화(E) 처리."""
        if self.guard_gone or self.guard_exiting:
            return False, "남자 하인은 이미 영주를 부르러 갔습니다."

        if not self.has_all_prereqs():
            done, total = self.collected_prereq_count()
            self.start_dialogue([
                DialogueStep("남자 하인", "'영주님께서 수사가 끝나면 부르신다고 하셨습니다.'"),
            ])
            msg = f"초기 단서 3개를 모두 모아야 집무실에 들어갈 수 있습니다. ({done}/{total})"
            if block_only:
                self.set_banner(msg, 3.0)
            return True, msg

        if not self.office_unlocked_by_guard:
            self.office_unlocked_by_guard = True
            self.start_dialogue([
                DialogueStep("필립", '"수사가 끝났네."'),
                DialogueStep("남자 하인", "'아, 그렇다면 영주님을 불러오겠습니다, 집무실 안에서 대기해주시죠.'"),
            ])
            msg = "대화가 끝나면 남자 하인이 걸어갑니다. 집무실로 들어가 소문 장부를 확인하세요."
            self.set_banner(msg, 4.0)
            return True, msg

        self.start_dialogue([
            DialogueStep("남자 하인", "'아, 그렇다면 영주님을 불러오겠습니다, 집무실 안에서 대기해주시죠.'"),
        ])
        return True, ""

    def _finalize_clue_collection(self, clue: ClueEntry, current_px: float | None = None) -> tuple[bool, str]:
        clue.collected = True
        self.notebook.add_clue(clue)

        if clue.clue_id in PREREQUISITE_CLUE_IDS and self.has_all_prereqs() and not self.three_clues_monologue_shown:
            self.pending_three_clues_monologue = True

        if clue.clue_id == LEDGER_CLUE_ID:
            self.pending_mercer_after_ledger_dialogue = True

        if clue.dialogue:
            self.start_dialogue(clue.dialogue)
        else:
            self.on_dialogue_finished(current_px=current_px)

        if clue.clue_id in PREREQUISITE_CLUE_IDS and self.has_all_prereqs():
            msg = f"[{clue.title}] 획득! 초기 단서 3개 수집 완료 — 조금 이동한 뒤 집무실 앞 남자 하인에게 가보세요."
        elif clue.clue_id == LEDGER_CLUE_ID:
            msg = f"[{clue.title}] 획득! 모란트 머서 자작이 곧 집무실로 들어옵니다."
        else:
            msg = f"[{clue.title}] 획득! 수사 수첩에 기록되었습니다."

        self.set_banner(msg, 4.0)
        return True, msg

    def try_collect_clue(self, clue_id: str, current_px: float | None = None) -> tuple[bool, str]:
        clue = self.clues.get(clue_id)
        if clue is None:
            return False, "알 수 없는 단서입니다."
        if clue.collected:
            return False, f"[{clue.title}]은(는) 이미 수사 수첩에 기록되어 있습니다."

        if clue.requires_prereqs and not self.can_obtain_ledger():
            done, total = self.collected_prereq_count()
            msg = f"[{clue.title}]의 단서를 조사하려면 먼저 초기 단서 3개를 모두 수집해야 합니다. ({done}/{total})"
            self.set_banner(msg, 3.5)
            return False, msg

        if clue.puzzle_trigger is not None and not self.ledger_puzzle.solved:
            self.notebook.is_open = False
            self.ledger_puzzle.open()
            msg = "영주의 집무실 진술·증거 대조 퍼즐을 해결해 장부를 확보하세요."
            self.set_banner(msg, 3.5)
            return False, msg

        return self._finalize_clue_collection(clue, current_px=current_px)

    def handle_puzzle_event(self, event: pygame.event.Event, current_px: float | None = None) -> PuzzleResult | None:
        """yeongju_office.py 퍼즐 창이 열려 있을 때 키보드/마우스 이벤트 처리."""
        if not self.ledger_puzzle.is_open:
            return None

        was_open = self.ledger_puzzle.is_open
        result = self.ledger_puzzle.handle_event(event)
        if result is not None and result.cleared:
            ledger_clue = self.clues.get(LEDGER_CLUE_ID)
            if ledger_clue is not None and not ledger_clue.collected:
                self._finalize_clue_collection(ledger_clue, current_px=current_px)
        elif was_open and not self.ledger_puzzle.is_open:
            self.set_banner("집무실 조사를 잠시 중단했습니다.", 2.5)
        return result

    def handle_puzzle_key(self, key: int, current_px: float | None = None) -> PuzzleResult | None:
        """기존 키 입력 호출부와의 하위 호환 메서드."""
        if not self.ledger_puzzle.is_open:
            return None
        fake_event = pygame.event.Event(pygame.KEYDOWN, key=key)
        return self.handle_puzzle_event(fake_event, current_px=current_px)


# [AI] 끝
# [AI: Claude] 시작 - 최지훈/김병준: 단서 에셋 정의, NPC 스프라이트 로더, 단서 비콘 렌더링, 말풍선 UI, 장부 퍼즐 모달 및 조사 수첩 UI
def create_early_and_ledger_clues() -> dict[str, ClueEntry]:
    """초반 단서 3개와 yeongju_office.py 퍼즐이 연결된 [악덕 귀족 소문 장부]를 생성한다."""
    ledger_trigger = PuzzleTrigger(
        puzzle_id="puzzle_yeongju_office",
        required_clues=list(PREREQUISITE_CLUE_IDS),
        reward_clue_id=LEDGER_CLUE_ID,
        title="영주의 집무실 — 진술과 증거 대조",
        question="어젯밤 집무실에서 장부를 숨긴 사람을 진술과 증거로 찾아내십시오.",
    )

    items = [
        ClueEntry(
            clue_id="debt_notice",
            title="빛바랜 빚 독촉장",
            room_id="servants",
            x=560.0,
            detail="헨리 마크로프트 자작에게 15실링을 갚으라고 독촉하는 문서다. 빛이 바랠 정도로 수없이 꺼내 본 흔적이 남아 있다.",
            dialogue=[
                DialogueStep("필립", '"이건 빚 독촉장인가..?"'),
                DialogueStep("필립", '"15실링? 평민에겐 꽤나 큰 돈이군.."'),
                DialogueStep("필립", '"클라라..라고 적혀있군, 클라라라는 하녀의 빚인가?"'),
                DialogueStep("필립", '"공교롭게도 마크로프트 자작에게 진 빚이군.. 이건 단서가 될 수 있겠어."'),
            ],
            requires_prereqs=False,
        ),
        ClueEntry(
            clue_id="broken_wineglass",
            title="부서진 와인잔",
            room_id="kitchen",
            x=640.0,
            detail="주방에 모여있던 깨진 와인잔. 하녀 한 명이 깨뜨렸던 모양이다.",
            dialogue=[
                DialogueStep("필립", '"깨진 와인잔이군, 독이라..."'),
                DialogueStep("필립", '"이 잔들은 어쩌다 이리 되었는가?"'),
                DialogueStep("하녀", "'연회 중에 깨진 유리잔들을 모아둔 것입니다.'"),
                DialogueStep("필립", '"어떻게 깨졌는지 기억하고 있는가?"'),
                DialogueStep("하녀", "'잘 기억이 나지 않습니다.. 아, 하녀 한 명이 잔을 깨뜨려 혼났던 것 같습니다.'"),
            ],
            requires_prereqs=False,
        ),
        ClueEntry(
            clue_id="poison_vial",
            title="독약이 묻은 약병",
            room_id="guest_room_blue",
            x=540.0,
            detail="귀빈실 1호에서 발견된 약병. 독약이 들어있던 것 같다.",
            dialogue=[
                DialogueStep("필립", '"이건..! 독인가?"'),
                DialogueStep("필립", '"여기가 마크로프트 자작이 사용하던 방이라더니"'),
                DialogueStep("필립", '"정말 정석적인 단서로군.."'),
            ],
            requires_prereqs=False,
        ),
        ClueEntry(
            clue_id=LEDGER_CLUE_ID,
            title="악덕 귀족 소문 장부",
            room_id="office_a",
            x=560.0,
            detail=LEDGER_DETAIL_TEXT,
            dialogue=[
                DialogueStep("필립", '"이건.. 마크로프트 자작의 장부잖아? 왜 이걸 머서 자작이.."'),
                DialogueStep("필립", '"정말 폭군이었나보군, 영민을 이리 수탈하다니..."'),
            ],
            requires_prereqs=True,
            puzzle_trigger=ledger_trigger,
        ),
    ]
    return {c.clue_id: c for c in items}


def _is_secret_study_door(door) -> bool:
    d_id = str(getattr(door, "door_id", "") or "").lower()
    target_id = str(getattr(door, "target_room_id", "") or "").lower()
    label = str(getattr(door, "label", "") or "")
    locked_label = str(getattr(door, "locked_label", "") or "")
    combined_text = f"{label} {locked_label}"
    return (
        "secret" in d_id
        or "secret" in target_id
        or "비밀" in combined_text
        or "서재" in combined_text
    )


def strip_secret_study_doors(rooms: dict[str, CastleRoomData]) -> None:
    """책장 뒤 비밀 서재 문 상호작용 텍스트 및 이동 트리거를 제거한다."""
    for room in rooms.values():
        room.doors = [d for d in room.doors if not _is_secret_study_door(d)]


def _load_trimmed_strip(path: Path, scale: float = SCALE) -> list[pygame.Surface]:
    if not path.exists():
        return []
    sheet = pygame.image.load(str(path)).convert_alpha()
    sw, sh = sheet.get_size()
    if sw <= 0 or sh <= 0:
        return []
    if sh > 0 and sw >= sh and sw % sh == 0:
        fw = sh
    elif sw % FRAME_W == 0:
        fw = FRAME_W
    else:
        cols = max(1, round(sw / max(1, sh)))
        fw = max(1, sw // cols)
    cols = max(1, sw // fw)
    raw_cells: list[pygame.Surface] = []
    union: pygame.Rect | None = None
    for i in range(cols):
        x = i * fw
        if x + fw > sw:
            break
        cell = sheet.subsurface(pygame.Rect(x, 0, fw, sh)).copy()
        raw_cells.append(cell)
        bbox = cell.get_bounding_rect()
        if bbox.width > 0 and bbox.height > 0:
            union = bbox.copy() if union is None else union.union(bbox)
    if not raw_cells or union is None:
        return slice_strip(sheet, fw, sh, scale)
    out: list[pygame.Surface] = []
    for cell in raw_cells:
        crop = cell.subsurface(union).copy()
        new_size = (
            max(1, round(crop.get_width() * scale)),
            max(1, round(crop.get_height() * scale)),
        )
        out.append(pygame.transform.scale(crop, new_size))
    return out


def _build_male_servant_animator(facing: str = "left", scale: float = SCALE) -> CharacterAnimator | None:
    """male_servant_idle.png / male_servant_walk.png로 남자 하인 애니메이터를 생성한다."""
    has_display = pygame.display.get_init() and pygame.display.get_surface() is not None
    if not has_display:
        return None

    idle_path = CHARACTER_DIR / "male_servant_idle.png"
    walk_path = CHARACTER_DIR / "male_servant_walk.png"

    idle_frames = load_male_servant_frames(idle_path, scale=scale) if idle_path.exists() else []
    walk_frames = load_male_servant_frames(walk_path, scale=scale) if walk_path.exists() else []

    if not idle_frames and walk_frames:
        idle_frames = list(walk_frames)
    if not walk_frames and idle_frames:
        walk_frames = list(idle_frames)

    if not idle_frames:
        fallback = load_character_animator(character_name="philip", char_dir=CHARACTER_DIR, scale=scale)
        fallback.set_state("idle", facing)
        return fallback

    anim = CharacterAnimator({
        "idle": (idle_frames, 0.14),
        "walk": (walk_frames, 0.09),
    })
    anim.set_state("idle", facing)
    return anim


def _build_lord_animator(facing: str = "right", scale: float = SCALE) -> CharacterAnimator | None:
    """morant_mercer_idle.png / morant_mercer_walk.png로 영주 애니메이터를 생성한다."""
    has_display = pygame.display.get_init() and pygame.display.get_surface() is not None
    if not has_display:
        return None

    idle_path = CHARACTER_DIR / "morant_mercer_idle.png"
    walk_path = CHARACTER_DIR / "morant_mercer_walk.png"

    idle_frames = _load_trimmed_strip(idle_path, scale=scale) if idle_path.exists() else []
    walk_frames = _load_trimmed_strip(walk_path, scale=scale) if walk_path.exists() else []

    if not idle_frames and walk_frames:
        idle_frames = list(walk_frames)
    if not walk_frames and idle_frames:
        walk_frames = list(idle_frames)

    if not idle_frames:
        fallback = load_character_animator(character_name="philip", char_dir=CHARACTER_DIR, scale=scale)
        fallback.set_state("idle", facing)
        return fallback

    anim = CharacterAnimator({
        "idle": (idle_frames, 0.14),
        "walk": (walk_frames, 0.09),
    })
    anim.set_state("idle", facing)
    return anim


def ensure_office_guard_npc(rooms: dict[str, CastleRoomData]) -> None:
    """대연회장 동쪽(hall_e1) 집무실 문 앞에 남자 하인을 배치한다."""
    hall_e1 = rooms.get("hall_e1")
    if hall_e1 is None:
        return
    existing = next((n for n in hall_e1.npcs if n.npc_id == OFFICE_GUARD_NPC_ID), None)
    if existing is None:
        hall_e1.npcs.append(
            NpcData(
                npc_id=OFFICE_GUARD_NPC_ID,
                name="남자 하인",
                x=755.0,
                facing="left",
                character_name="male_servant",
                animator=_build_male_servant_animator(facing="left", scale=SCALE),
                anim_state="idle",
                visible=True,
            )
        )
    else:
        existing.character_name = "male_servant"
        existing.visible = True
        existing.animator = _build_male_servant_animator(facing=existing.facing, scale=existing.scale)
        existing.anim_state = "idle"


def ensure_mercer_npc(rooms: dict[str, CastleRoomData]) -> None:
    """자작의 집무실(office_a)에 모란트 머서(영주) NPC를 영주 에셋으로 배치한다."""
    office = rooms.get("office_a")
    if office is None:
        return
    existing = next((n for n in office.npcs if n.npc_id == LORD_NPC_ID), None)
    if existing is None:
        office.npcs.append(
            NpcData(
                npc_id=LORD_NPC_ID,
                name="모란트 머서",
                x=60.0,
                facing="right",
                character_name="morant_mercer",
                animator=_build_lord_animator(facing="right", scale=SCALE),
                anim_state="idle",
                visible=False,
            )
        )
    else:
        existing.character_name = "morant_mercer"
        existing.animator = _build_lord_animator(facing=existing.facing, scale=existing.scale)
        existing.anim_state = "idle"


def draw_clue_beacon(
    screen: pygame.Surface,
    small_font: pygame.font.Font,
    clue: ClueEntry,
    screen_x: int,
    floor_y: int,
    time_sec: float,
    nearby: bool,
    locked_hint: bool = False,
    puzzle_ready: bool = False,
) -> None:
    """맵 바닥 위에 은은하게 빛나는 단서 마커와 [E] 프롬프트를 그린다."""
    pulse = 0.5 + 0.5 * math.sin(time_sec * 4.0)
    marker_y = floor_y - 26

    glow_r = int(20 + pulse * 10)
    glow_alpha = int(50 + pulse * 65)
    glow_surf = pygame.Surface((glow_r * 2 + 8, glow_r * 2 + 8), pygame.SRCALPHA)
    gc = glow_surf.get_width() // 2
    if locked_hint:
        glow_rgb = (165, 165, 180)
    elif puzzle_ready:
        glow_rgb = (130, 210, 255)
    else:
        glow_rgb = (255, 222, 115)

    pygame.draw.circle(glow_surf, (*glow_rgb, glow_alpha), (gc, gc), glow_r)
    pygame.draw.circle(glow_surf, (*glow_rgb, int(105 + pulse * 75)), (gc, gc), 9)
    screen.blit(glow_surf, (screen_x - gc, marker_y - gc))

    core_color = (
        (255, 248, 190)
        if nearby and not locked_hint
        else ((190, 195, 210) if locked_hint else ((155, 225, 255) if puzzle_ready else (245, 200, 85)))
    )
    pygame.draw.circle(screen, core_color, (screen_x, marker_y), 6)
    pygame.draw.circle(screen, (255, 255, 255), (screen_x, marker_y), 2)

    if nearby:
        if locked_hint:
            label = f"[E] {clue.title} (단서 3개 필요)"
        elif puzzle_ready:
            label = f"[E] {clue.title} — 집무실 조사 퍼즐"
        else:
            label = f"[E] {clue.title} 조사"

        txt_col = (225, 175, 165) if locked_hint else ((175, 230, 255) if puzzle_ready else (255, 238, 150))
        tag = small_font.render(label, True, txt_col)
        box = pygame.Rect(0, 0, tag.get_width() + 14, tag.get_height() + 8)
        box.centerx = screen_x
        box.bottom = marker_y - 16
        bg = pygame.Surface((box.w, box.h), pygame.SRCALPHA)
        bg.fill((16, 18, 28, 220))
        screen.blit(bg, box.topleft)
        border = (170, 130, 120) if locked_hint else ((120, 195, 245) if puzzle_ready else (235, 195, 95))
        pygame.draw.rect(screen, border, box, width=1, border_radius=4)
        screen.blit(tag, (box.x + 7, box.y + 4))


def _npc_center_x(room: CastleRoomData, npc: NpcData) -> float:
    if npc.animator is not None:
        nw = npc.animator.get_current_frame().get_width()
    else:
        nw = int(128 * npc.scale)
    return npc.x + nw * 0.5


def _find_dialogue_target_npc(
    room: CastleRoomData,
    speaker: str,
    player_center_x: float,
) -> NpcData | None:
    visible_npcs = [n for n in room.npcs if n.visible]
    if not visible_npcs:
        return None
    if speaker != "필립":
        for npc in visible_npcs:
            if npc.name == speaker:
                return npc
    return min(visible_npcs, key=lambda n: abs(_npc_center_x(room, n) - player_center_x))


def _resolve_speaker_anchor(
    step: DialogueStep,
    room: CastleRoomData,
    player_rect: pygame.Rect,
) -> tuple[pygame.Rect, bool]:
    if step.speaker == "필립":
        return player_rect, True

    matched_npc = _find_dialogue_target_npc(room, step.speaker, player_rect.centerx)
    if matched_npc is None:
        return player_rect, True

    if matched_npc.animator is not None:
        n_frame = matched_npc.animator.get_current_frame()
        nw, nh = n_frame.get_size()
    else:
        nw = int(128 * matched_npc.scale)
        nh = int(FRAME_H * matched_npc.scale)

    n_floor_y = room.floor_y_at(matched_npc.x + nw * 0.5)
    n_top_y = int(n_floor_y - nh)
    npc_rect = pygame.Rect(int(matched_npc.x), n_top_y, nw, nh)
    return npc_rect, False


def draw_dialogue_box(
    screen: pygame.Surface,
    font: pygame.font.Font,
    small_font: pygame.font.Font,
    flow: EarlyClueFlowController,
    room: CastleRoomData | None = None,
    player_rect: pygame.Rect | None = None,
) -> None:
    """ui.dialogue의 draw_speech_box를 사용해 모든 대사를 동일한 말풍선 UI로 출력한다."""
    step = flow.current_step()
    if step is None:
        return

    fallback_player = player_rect or pygame.Rect(WIDTH // 2 - 64, DEFAULT_FLOOR_Y - 195, 128, 195)
    if room is not None:
        anchor_rect, is_player = _resolve_speaker_anchor(step, room, fallback_player)
    else:
        anchor_rect, is_player = fallback_player, (step.speaker == "필립")

    if is_player:
        bg_color = UITheme.player_bubble_bg
        border_color = UITheme.player_bubble_border
    else:
        bg_color = UITheme.prop_bubble_bg
        border_color = UITheme.prop_bubble_border

    draw_speech_box(
        screen=screen,
        font=font,
        message=step.text,
        anchor_rect=anchor_rect,
        bg_color=bg_color,
        border_color=border_color,
        text_color=UITheme.text_color,
        speaker=step.speaker,
        max_width=520,
        typewriter=flow.typewriter,
    )

    progress_txt = f"{flow.line_index + 1}/{len(flow.active_steps)}   [E / Space / Enter] 다음"
    prog_surf = small_font.render(progress_txt, True, (220, 224, 232))
    screen.blit(prog_surf, (WIDTH - prog_surf.get_width() - 24, HEIGHT - 56))


def _wrap_korean_text(text: str, font: pygame.font.Font, max_w: int) -> list[str]:
    lines: list[str] = []
    cur = ""
    for ch in text:
        if font.size(cur + ch)[0] > max_w:
            if cur:
                lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def draw_ledger_puzzle_modal(
    screen: pygame.Surface,
    font: pygame.font.Font,
    small_font: pygame.font.Font,
    flow: EarlyClueFlowController,
) -> None:
    """yeongju_office.py의 OfficeScene 퍼즐 화면을 그린다."""
    flow.ledger_puzzle.draw(screen)


def draw_investigation_notebook(
    screen: pygame.Surface,
    font: pygame.font.Font,
    small_font: pygame.font.Font,
    flow: EarlyClueFlowController,
    rooms: dict[str, CastleRoomData],
) -> None:
    """수사 수첩([I] 키 토글) 오버레이를 그린다."""
    nb = flow.notebook
    if not nb.is_open:
        return

    shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 165))
    screen.blit(shade, (0, 0))

    panel = pygame.Rect(160, 110, WIDTH - 320, HEIGHT - 220)
    pygame.draw.rect(screen, (28, 24, 22), panel, border_radius=10)
    pygame.draw.rect(screen, (215, 180, 95), panel, width=2, border_radius=10)

    done, total = flow.collected_prereq_count()
    ledger_done = flow.clues[LEDGER_CLUE_ID].collected if LEDGER_CLUE_ID in flow.clues else False
    ledger_label = "획득 완료" if ledger_done else ("퍼즐 해금됨" if flow.has_all_prereqs() else "잠김")
    header = font.render(
        f"수사 수첩 [I]   |   초기 단서 {done}/{total}   |   소문 장부: {ledger_label}",
        True,
        (250, 225, 140),
    )
    screen.blit(header, (panel.x + 24, panel.y + 18))

    list_box = pygame.Rect(panel.x + 24, panel.y + 62, 270, panel.h - 110)
    detail_box = pygame.Rect(panel.x + 310, panel.y + 62, panel.w - 334, panel.h - 110)
    pygame.draw.rect(screen, (38, 33, 30), list_box, border_radius=6)
    pygame.draw.rect(screen, (95, 82, 68), list_box, width=1, border_radius=6)
    pygame.draw.rect(screen, (38, 33, 30), detail_box, border_radius=6)
    pygame.draw.rect(screen, (95, 82, 68), detail_box, width=1, border_radius=6)

    if not nb.entries:
        empty = small_font.render("아직 수집한 단서가 없습니다.", True, (185, 185, 195))
        screen.blit(empty, (list_box.x + 16, list_box.y + 18))
    else:
        for idx, entry in enumerate(nb.entries):
            row = pygame.Rect(list_box.x + 10, list_box.y + 10 + idx * 44, list_box.w - 20, 38)
            selected = idx == nb.selected_idx
            if selected:
                pygame.draw.rect(screen, (72, 58, 42), row, border_radius=5)
                pygame.draw.rect(screen, (235, 195, 95), row, width=1, border_radius=5)
            title_surf = small_font.render(f"• {entry.title}", True, (255, 240, 185) if selected else (230, 230, 238))
            screen.blit(title_surf, (row.x + 10, row.y + 10))

        cur = nb.entries[max(0, min(len(nb.entries) - 1, nb.selected_idx))]
        room_title = rooms[cur.room_id].name if cur.room_id in rooms else cur.room_id
        screen.blit(font.render(cur.title, True, (255, 232, 145)), (detail_box.x + 20, detail_box.y + 18))
        screen.blit(small_font.render(f"발견 위치: {room_title}", True, (180, 190, 210)), (detail_box.x + 20, detail_box.y + 54))

        y_cursor = 94
        for line in _wrap_korean_text(cur.detail, small_font, detail_box.w - 40):
            screen.blit(small_font.render(line, True, (238, 238, 244)), (detail_box.x + 20, detail_box.y + y_cursor))
            y_cursor += 24

    foot = small_font.render("↑/↓ 단서 선택   I 수첩 닫기", True, (195, 200, 215))
    screen.blit(foot, (panel.x + 24, panel.bottom - 30))


# ---------------------------------------------------------------------------
# [AI] 끝
# 단독 테스트용 실행 루프 (영주 마지막 대사 후 검은 화면 전환 -> 다음 씬)
# ---------------------------------------------------------------------------
def main() -> None:
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("초반 단서 3개 -> 집무실 하인 -> yeongju_office 퍼즐 -> 필립 & 영주 대화 -> 다음 씬")
    clock = pygame.time.Clock()

    font = pygame.font.SysFont("malgungothic", 20)
    small_font = pygame.font.SysFont("malgungothic", 16)

    rooms = create_castle_rooms(floor_y=DEFAULT_FLOOR_Y)
    strip_secret_study_doors(rooms)
    ensure_office_guard_npc(rooms)
    ensure_mercer_npc(rooms)

    next_scene_started = False

    def handle_next_scene() -> None:
        nonlocal next_scene_started
        next_scene_started = True

    flow = EarlyClueFlowController(on_next_scene=handle_next_scene, auto_start_monologue=True)
    animator = load_character_animator(character_name="philip", char_dir=CHARACTER_DIR, scale=SCALE)
    draw_w, draw_h = animator.get_current_frame().get_size()

    current_room_id = "lobby_a"
    px = 240.0
    facing = "right"
    snow_cache: dict[str, WindowSnow | None] = {}
    saved_npc_facings: dict[tuple[str, str], str] = {}

    def get_room() -> CastleRoomData:
        r = rooms[current_room_id]
        r.doors = [d for d in r.doors if not _is_secret_study_door(d)]
        return r

    def clamp_room_px(r: CastleRoomData, x_val: float) -> float:
        min_x, max_x = ROOM_WALK_BOUNDS.get(r.room_id, (24.0, float(r.world_w - draw_w - 24.0)))
        upper = min(float(r.world_w - draw_w - 24.0), max_x)
        lower = max(24.0, min(min_x, upper))
        return max(lower, min(upper, x_val))

    def get_py(r: CastleRoomData) -> float:
        return float(get_room_floor_y(r, px, draw_w) - draw_h)

    def find_nearby_door(r: CastleRoomData):
        p_rect = pygame.Rect(int(px), int(get_py(r)), draw_w, draw_h)
        for d in r.doors:
            if _is_secret_study_door(d):
                continue
            if p_rect.colliderect(d.rect.inflate(48, 24)):
                return d
        return None

    def find_office_guard(r: CastleRoomData) -> NpcData | None:
        for n in r.npcs:
            if n.npc_id == OFFICE_GUARD_NPC_ID and n.visible:
                return n
        return None

    def restore_npc_facings() -> None:
        if not saved_npc_facings:
            return
        for (r_id, n_id), orig_f in saved_npc_facings.items():
            target_r = rooms.get(r_id)
            if target_r is None:
                continue
            for npc in target_r.npcs:
                if npc.npc_id == n_id:
                    npc.facing = orig_f
                    if npc.animator is not None:
                        npc.animator.set_state(npc.anim_state, orig_f)
        saved_npc_facings.clear()

    def apply_face_to_face(r: CastleRoomData, speaker: str) -> str:
        target_npc = _find_dialogue_target_npc(r, speaker, px + draw_w * 0.5)
        if target_npc is None:
            return facing

        key = (r.room_id, target_npc.npc_id)
        if key not in saved_npc_facings:
            saved_npc_facings[key] = target_npc.facing

        p_cx = px + draw_w * 0.5
        n_cx = _npc_center_x(r, target_npc)

        if p_cx <= n_cx:
            npc_face = "left"
            philip_face = "right"
        else:
            npc_face = "right"
            philip_face = "left"

        target_npc.facing = npc_face
        if target_npc.animator is not None:
            target_npc.animator.set_state(target_npc.anim_state, npc_face)
        return philip_face

    def try_enter_door(r: CastleRoomData, door) -> None:
        nonlocal current_room_id, px
        if _is_secret_study_door(door):
            return
        if door.locked:
            flow.set_banner(door.locked_label or "문이 잠겨 있다.", 2.5)
            return

        if r.room_id == "hall_e1" and door.target_room_id == "office_a":
            if not flow.has_all_prereqs():
                flow.talk_to_office_guard(block_only=True)
                return
            if not flow.guard_gone:
                flow.talk_to_office_guard(block_only=True)
                return

        if door.target_room_id in rooms:
            restore_npc_facings()
            current_room_id = door.target_room_id
            px = clamp_room_px(rooms[current_room_id], float(door.spawn_x))

    running = True
    while running:
        dt = clock.tick(60) / 1000.0
        t_sec = pygame.time.get_ticks() / 1000.0
        flow.update(dt)
        room = get_room()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif flow.is_transitioning_to_black:
                continue
            elif flow.is_puzzle_open:
                result = flow.handle_puzzle_event(event, current_px=px)
                if result is not None and result.cleared and flow.is_speaking:
                    cur_step = flow.current_step()
                    if cur_step is not None:
                        facing = apply_face_to_face(room, cur_step.speaker)
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif flow.is_speaking:
                    if event.key in (pygame.K_e, pygame.K_SPACE, pygame.K_RETURN):
                        still_speaking = flow.advance_dialogue()
                        if not still_speaking:
                            restore_npc_facings()
                            flow.on_dialogue_finished(current_px=px)
                            if flow.office_unlocked_by_guard and not flow.guard_gone:
                                flow.guard_exiting = True
                            if flow.mercer_arrived and not flow.mercer_dialogue_done and not flow.is_speaking:
                                flow.start_dialogue(build_morant_mercer_dialogue())
                elif event.key == pygame.K_i:
                    flow.notebook.toggle()
                elif flow.notebook.is_open:
                    if event.key == pygame.K_UP:
                        flow.notebook.move_selection(-1)
                    elif event.key == pygame.K_DOWN:
                        flow.notebook.move_selection(1)
                elif event.key == pygame.K_e:
                    near_clue = flow.find_nearby_clue(room.room_id, px, draw_w)
                    if near_clue is not None:
                        collected, _ = flow.try_collect_clue(near_clue.clue_id, current_px=px)
                        if collected and flow.is_speaking:
                            cur_step = flow.current_step()
                            if cur_step is not None:
                                facing = apply_face_to_face(room, cur_step.speaker)
                    else:
                        guard = find_office_guard(room)
                        if guard is not None:
                            p_cx = px + draw_w * 0.5
                            g_cx = _npc_center_x(room, guard)
                            if abs(p_cx - g_cx) <= 130.0:
                                flow.talk_to_office_guard(block_only=False)
                elif event.key in (pygame.K_w, pygame.K_UP):
                    door = find_nearby_door(room)
                    if door is not None:
                        try_enter_door(room, door)

        room = get_room()
        if room.room_id not in snow_cache:
            snow_cache[room.room_id] = create_window_snow(room)
        snow = snow_cache[room.room_id]
        if snow is not None:
            snow.update(dt)

        hall_e1 = rooms.get("hall_e1")
        if hall_e1 is not None and flow.guard_exiting and not flow.guard_gone:
            guard_npc = next((n for n in hall_e1.npcs if n.npc_id == OFFICE_GUARD_NPC_ID), None)
            if guard_npc is not None:
                if guard_npc.animator is None:
                    guard_npc.animator = _build_male_servant_animator(facing="right", scale=guard_npc.scale)
                guard_npc.facing = "right"
                guard_npc.anim_state = "walk"
                if guard_npc.animator is not None:
                    guard_npc.animator.set_state("walk", "right")
                guard_npc.x += MOVE_SPEED * 0.9 * dt
                if guard_npc.x > WIDTH + 80.0:
                    guard_npc.visible = False
                    guard_npc.anim_state = "idle"
                    if guard_npc.animator is not None:
                        guard_npc.animator.set_state("idle", "right")
                    flow.guard_exiting = False
                    flow.guard_gone = True
                    flow.set_banner("남자 하인이 자리를 비웠습니다. 집무실로 들어가세요!", 3.5)

        office_a = rooms.get("office_a")
        if office_a is not None:
            mercer_npc = next((n for n in office_a.npcs if n.npc_id == LORD_NPC_ID), None)
            if flow.mercer_entering and mercer_npc is not None:
                if mercer_npc.animator is None:
                    mercer_npc.animator = _build_lord_animator(facing="right", scale=mercer_npc.scale)
                mercer_npc.visible = True
                mercer_npc.facing = "right"
                mercer_npc.anim_state = "walk"
                if mercer_npc.animator is not None:
                    mercer_npc.animator.set_state("walk", "right")
                target_mercer_x = 260.0
                if mercer_npc.x < target_mercer_x:
                    mercer_npc.x = min(target_mercer_x, mercer_npc.x + MOVE_SPEED * 0.85 * dt)
                else:
                    mercer_npc.anim_state = "idle"
                    if mercer_npc.animator is not None:
                        mercer_npc.animator.set_state("idle", "right")
                    flow.mercer_entering = False
                    flow.mercer_arrived = True
                    if room.room_id == "office_a" and not flow.is_speaking:
                        flow.start_dialogue(build_morant_mercer_dialogue())

        busy_scene = (
            flow.notebook.is_open
            or flow.is_speaking
            or flow.is_puzzle_open
            or flow.mercer_entering
            or flow.is_transitioning_to_black
        )

        if not busy_scene:
            restore_npc_facings()
            keys = pygame.key.get_pressed()
            move_x = 0.0
            if keys[pygame.K_LEFT] or keys[pygame.K_a]:
                move_x -= 1.0
            if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
                move_x += 1.0

            running_fast = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
            speed = RUN_SPEED if running_fast else MOVE_SPEED

            if move_x < 0:
                facing = "left"
                animator.set_state("run" if running_fast else "walk", "left")
            elif move_x > 0:
                facing = "right"
                animator.set_state("run" if running_fast else "walk", "right")
            else:
                animator.set_state("idle", facing)

            px += move_x * speed * dt

            if px + draw_w >= room.world_w - 20.0 and room.exit_right in rooms:
                next_id = room.exit_right
                next_room = rooms[next_id]
                entry_door = next((d for d in next_room.doors if d.target_room_id == room.room_id), None)
                current_room_id = next_id
                px = clamp_room_px(next_room, float(entry_door.spawn_x) if entry_door is not None else 60.0)
            elif px <= 20.0 and room.exit_left in rooms:
                prev_id = room.exit_left
                prev_room = rooms[prev_id]
                entry_door = next((d for d in prev_room.doors if d.target_room_id == room.room_id), None)
                current_room_id = prev_id
                px = clamp_room_px(
                    prev_room,
                    float(entry_door.spawn_x) if entry_door is not None else float(prev_room.world_w - draw_w - 80.0),
                )
            else:
                px = clamp_room_px(room, px)

            flow.notify_player_moved(px)
        else:
            active_speaker = None
            if flow.is_speaking:
                f_step = flow.current_step()
                if f_step is not None:
                    active_speaker = f_step.speaker
            if active_speaker is not None:
                facing = apply_face_to_face(room, active_speaker)
            animator.set_state("deduce" if flow.is_puzzle_open else "idle", facing)

        animator.update(dt)
        for npc in room.npcs:
            if npc.visible and npc.animator is not None:
                npc.animator.set_state(npc.anim_state, npc.facing)
                npc.animator.update(dt)

        room = get_room()
        py = get_py(room)

        if room.bg_image is not None:
            screen.blit(room.bg_image, (0, 0))
        else:
            screen.fill(room.bg_color)
            pygame.draw.line(screen, (140, 130, 120), (0, room.floor_y), (WIDTH, room.floor_y), 3)

        if snow is not None:
            snow.draw(screen, 0, "far")

        near_clue = flow.find_nearby_clue(room.room_id, px, draw_w)
        for clue in flow.active_clues_in_room(room.room_id):
            c_floor_y = int(room.floor_y_at(clue.x))
            is_locked = clue.requires_prereqs and not flow.can_obtain_ledger()
            is_puzzle_ready = (
                clue.requires_prereqs
                and flow.can_obtain_ledger()
                and clue.puzzle_trigger is not None
                and not flow.ledger_puzzle.solved
            )
            draw_clue_beacon(
                screen=screen,
                small_font=small_font,
                clue=clue,
                screen_x=int(clue.x),
                floor_y=c_floor_y,
                time_sec=t_sec,
                nearby=(near_clue is clue),
                locked_hint=is_locked,
                puzzle_ready=is_puzzle_ready,
            )

        near_door = find_nearby_door(room)
        if near_door is not None and near_clue is None and not flow.is_speaking:
            d_label = near_door.locked_label if (near_door.locked and near_door.locked_label) else near_door.label
            d_surf = small_font.render(d_label, True, (255, 240, 160))
            d_rect = pygame.Rect(0, 0, d_surf.get_width() + 14, d_surf.get_height() + 8)
            d_rect.centerx = int(px + draw_w * 0.5)
            d_rect.bottom = int(py) - 12
            d_bg = pygame.Surface((d_rect.w, d_rect.h), pygame.SRCALPHA)
            d_bg.fill((16, 18, 28, 215))
            screen.blit(d_bg, d_rect.topleft)
            pygame.draw.rect(screen, (220, 190, 105), d_rect, width=1, border_radius=4)
            screen.blit(d_surf, (d_rect.x + 7, d_rect.y + 4))

        for npc in room.npcs:
            if npc.visible and npc.animator is not None:
                n_frame = npc.animator.get_current_frame()
                n_floor_y = room.floor_y_at(npc.x + n_frame.get_width() * 0.5)
                n_draw_y = int(n_floor_y - n_frame.get_height())
                screen.blit(n_frame, (int(npc.x), n_draw_y))

        screen.blit(animator.get_current_frame(), (int(px), int(py)))

        if snow is not None:
            snow.draw(screen, 0, "near")

        hud = pygame.Surface((WIDTH, 48), pygame.SRCALPHA)
        hud.fill((12, 14, 22, 175))
        screen.blit(hud, (0, 0))

        done, total = flow.collected_prereq_count()
        ledger_done = flow.clues[LEDGER_CLUE_ID].collected
        if next_scene_started:
            ledger_state = "다음 씬 전환"
        elif ledger_done:
            ledger_state = "획득 완료"
        elif flow.can_obtain_ledger():
            ledger_state = "퍼즐 해금"
        else:
            ledger_state = "잠김"
        status_txt = f"{room.name}  |  초기 단서 {done}/{total}  |  소문 장부: {ledger_state}  |  수첩 {len(flow.notebook.entries)}개"
        screen.blit(font.render(status_txt, True, (238, 242, 248)), (20, 12))

        if flow.banner_timer > 0.0 and not flow.is_transitioning_to_black:
            banner_surf = small_font.render(flow.last_banner, True, (255, 236, 155))
            b_rect = pygame.Rect(0, 56, banner_surf.get_width() + 24, 30)
            b_rect.centerx = WIDTH // 2
            b_bg = pygame.Surface((b_rect.w, b_rect.h), pygame.SRCALPHA)
            b_bg.fill((18, 20, 30, 215))
            screen.blit(b_bg, b_rect.topleft)
            pygame.draw.rect(screen, (220, 185, 90), b_rect, width=1, border_radius=5)
            screen.blit(banner_surf, banner_surf.get_rect(center=b_rect.center))

        hint = small_font.render("←/→ 이동   W/↑ 문 이동   E 단서 수집/퍼즐/대화   I 수사 수첩   ESC 종료", True, (220, 228, 240))
        screen.blit(hint, (WIDTH // 2 - hint.get_width() // 2, HEIGHT - 32))

        player_rect = pygame.Rect(int(px), int(py), draw_w, draw_h)
        draw_dialogue_box(screen, font, small_font, flow, room=room, player_rect=player_rect)
        draw_ledger_puzzle_modal(screen, font, small_font, flow)
        draw_investigation_notebook(screen, font, small_font, flow, rooms)
        flow.draw_blackout_overlay(screen)

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()