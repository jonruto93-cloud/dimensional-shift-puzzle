from __future__ import annotations

from dataclasses import dataclass
import math
import pygame


WIDTH, HEIGHT = 1280, 720
FPS = 60

# [AI: Gemini] 시작 - 홍준서: SuperIntellectPuzzleLogic, PuzzleTestScene - 단서 스캔·가설 슬롯·인과 연결 추론 퍼즐 모듈
FILTER_SPECS: dict[str, tuple[str, tuple[int, int, int]]] = {
    "uv_ink": ("자외선 잉크 필터", (95, 225, 210)),
    "chrono_audit": ("시간·기록 대조 필터", (245, 195, 95)),
    "glyph_align": ("문양·기하 정렬 필터", (205, 135, 250)),
}


@dataclass(frozen=True)
class ScannableClue:
    clue_id: str
    label: str
    category: str
    detail: str
    pos: tuple[float, float]
    required_filter: str
    scan_radius: float = 0.11


@dataclass(frozen=True)
class HypothesisSlotSpec:
    slot_id: str
    role_title: str
    accepted_clue_ids: frozenset[str]


@dataclass(frozen=True)
class CausalRelationTarget:
    source_id: str
    target_id: str
    relation_label: str


@dataclass(frozen=True)
class SuperIntellectPuzzleSpec:
    puzzle_id: str
    title: str
    purpose: str
    available_filters: tuple[str, ...]
    scannable_clues: tuple[ScannableClue, ...]
    slots: tuple[HypothesisSlotSpec, ...]
    required_links: tuple[CausalRelationTarget, ...]
    max_attempts: int = 3
    reward_clue_id: str | None = None
    reward_clue_title: str = ""
    unlocks_door_id: str | None = None
    unlocks_door_label: str = ""
    preset_clues: tuple[ScannableClue, ...] = ()


@dataclass(frozen=True)
class PuzzleTestResult:
    puzzle_id: str
    cleared: bool
    stage_reached: str
    scanned_clue_ids: list[str]
    unlocked_clues: list[str]
    unlocked_doors: list[str]
    attempts_used: int
    attempts_remaining: int
    aborted: bool = False
    note: str = ""


class SuperIntellectPuzzleLogic:
    def __init__(self, spec: SuperIntellectPuzzleSpec):
        self.spec = spec
        self._scan_map: dict[str, ScannableClue] = {c.clue_id: c for c in spec.scannable_clues}
        self._all_clue_map: dict[str, ScannableClue] = {
            c.clue_id: c for c in (*spec.preset_clues, *spec.scannable_clues)
        }
        self.reset()

    def reset(self) -> None:
        self.phase: str = "scan"  # "scan" | "hypothesis" | "solved" | "failed"
        self.active_filter: str = (
            self.spec.available_filters[0] if self.spec.available_filters else "uv_ink"
        )
        self.lens_pos: tuple[float, float] = (0.50, 0.50)
        self.revealed_clue_ids: set[str] = set()
        self.collected_clue_ids: list[str] = []

        self.slot_assignments: dict[str, str] = {}
        self.active_clue_id: str | None = None
        self.link_source_id: str | None = None
        self.causal_links: list[tuple[str, str]] = []

        self.attempts_used: int = 0
        self.attempts_remaining: int = self.spec.max_attempts
        self.status_kind: str = "info"
        self.status_message: str = (
            "1단계: 필터(1/2)를 선택하고 렌즈로 흔적을 찾아 클릭/F로 단서를 모으세요."
        )

    def available_pool_clue_ids(self) -> list[str]:
        preset_ids = [c.clue_id for c in self.spec.preset_clues]
        return preset_ids + list(self.collected_clue_ids)

    def get_clue(self, clue_id: str) -> ScannableClue | None:
        return self._all_clue_map.get(clue_id)

    def set_filter(self, filter_key: str) -> None:
        if filter_key not in self.spec.available_filters:
            return
        self.active_filter = filter_key
        if self.phase == "scan":
            self._refresh_scan()
            if self.status_kind != "found":
                f_name, _ = FILTER_SPECS[filter_key]
                self.status_kind = "info"
                self.status_message = f"[{f_name}] 적용됨. 렌즈를 움직여 숨겨진 단서를 찾으세요."

    def cycle_filter(self) -> None:
        filters = self.spec.available_filters
        if not filters:
            return
        idx = filters.index(self.active_filter) if self.active_filter in filters else 0
        self.set_filter(filters[(idx + 1) % len(filters)])

    def move_lens(self, nx: float, ny: float) -> None:
        self.lens_pos = (max(0.06, min(0.94, nx)), max(0.08, min(0.92, ny)))
        if self.phase == "scan":
            self._refresh_scan()

    def nudge_lens(self, dx: float, dy: float) -> None:
        self.move_lens(self.lens_pos[0] + dx, self.lens_pos[1] + dy)

    def _refresh_scan(self) -> None:
        found: list[str] = []
        lx, ly = self.lens_pos
        for c in self.spec.scannable_clues:
            if c.clue_id in self.collected_clue_ids:
                continue
            if c.required_filter != self.active_filter:
                continue
            if math.hypot(lx - c.pos[0], ly - c.pos[1]) <= c.scan_radius:
                found.append(c.clue_id)
        self.revealed_clue_ids = set(found)
        if found:
            names = ", ".join(self._scan_map[cid].label for cid in found)
            self.status_kind = "found"
            self.status_message = f"흔적 발견: [{names}] -> 클릭 또는 [F] 키로 단서 수집"

    def collect_clue(self, clue_id: str) -> None:
        if self.phase != "scan" or clue_id not in self._scan_map:
            return
        if clue_id in self.collected_clue_ids:
            return
        clue = self._scan_map[clue_id]
        if clue.required_filter != self.active_filter:
            f_name, _ = FILTER_SPECS[clue.required_filter]
            self.status_kind = "info"
            self.status_message = f"[{f_name}]로 바꿔야 이 단서를 해독할 수 있습니다."
            return

        self.collected_clue_ids.append(clue_id)
        self.revealed_clue_ids.discard(clue_id)
        if self.active_clue_id is None:
            self.active_clue_id = clue_id

        cnt = len(self.collected_clue_ids)
        total = len(self.spec.scannable_clues)
        if cnt >= total:
            self.phase = "hypothesis"
            self.status_kind = "correct"
            self.status_message = (
                "단서 수집 완료! 2단계: 단서 클릭 후 슬롯 클릭으로 배치하고, 인과(A -> B)를 이은 뒤 [가설 검증]을 누르세요."
            )
        else:
            self.status_kind = "correct"
            self.status_message = f"[{clue.label}] 수집 완료 ({cnt}/{total})"

    def collect_at_lens(self) -> None:
        if self.phase != "scan":
            return
        for cid in list(self.revealed_clue_ids):
            self.collect_clue(cid)
            return
        self.status_kind = "info"
        self.status_message = "현재 렌즈 위치에 포착된 단서가 없습니다."

    def go_to_hypothesis(self) -> None:
        if self.phase in ("solved", "failed"):
            return
        if not self.available_pool_clue_ids():
            self.status_kind = "info"
            self.status_message = "단서를 먼저 1개 이상 수집하세요."
            return
        self.phase = "hypothesis"
        if self.active_clue_id is None:
            self.active_clue_id = self.available_pool_clue_ids()[0]
        self.status_kind = "info"
        self.status_message = "2단계: 단서를 고른 뒤 슬롯을 클릭해 배치하고, 인과(A -> B)를 연결하세요."

    def select_clue(self, clue_id: str) -> None:
        if clue_id not in self._all_clue_map:
            return
        self.active_clue_id = clue_id
        clue = self._all_clue_map[clue_id]
        self.status_kind = "info"
        self.status_message = f"선택된 단서: [{clue.label}] -> 슬롯을 클릭해 배치하거나 인과 출발점으로 쓰세요."

    def toggle_or_assign_slot(self, slot_id: str) -> None:
        if self.phase != "hypothesis":
            return
        if self.active_clue_id is not None:
            current = self.slot_assignments.get(slot_id)
            if current == self.active_clue_id:
                del self.slot_assignments[slot_id]
                self.status_kind = "info"
                self.status_message = f"슬롯 [{slot_id}] 배치를 해제했습니다."
            else:
                self.slot_assignments[slot_id] = self.active_clue_id
                c_label = self._all_clue_map[self.active_clue_id].label
                self.status_kind = "info"
                self.status_message = f"슬롯에 [{c_label}] 배치됨."
            return

        if slot_id in self.slot_assignments:
            del self.slot_assignments[slot_id]
            self.status_kind = "info"
            self.status_message = "슬롯 배치를 비웠습니다."

    def click_causal_target(self, clue_id: str) -> None:
        if self.phase != "hypothesis" or clue_id not in self._all_clue_map:
            return
        if self.link_source_id is None:
            self.link_source_id = clue_id
            src_label = self._all_clue_map[clue_id].label
            self.status_kind = "info"
            self.status_message = f"인과 출발 [{src_label}] 선택됨 -> 이어질 도착 단서를 클릭하세요."
            return

        if self.link_source_id == clue_id:
            self.link_source_id = None
            self.status_kind = "info"
            self.status_message = "인과 연결 선택을 취소했습니다."
            return

        pair = (self.link_source_id, clue_id)
        self.link_source_id = None
        if pair in self.causal_links:
            self.causal_links.remove(pair)
            self.status_kind = "info"
            self.status_message = "해당 인과 연결을 삭제했습니다."
        else:
            self.causal_links.append(pair)
            a_lbl = self._all_clue_map[pair[0]].label
            b_lbl = self._all_clue_map[pair[1]].label
            self.status_kind = "info"
            self.status_message = f"인과 연결 추가: {a_lbl} -> {b_lbl}"

    def remove_link_at(self, index: int) -> None:
        if 0 <= index < len(self.causal_links):
            self.causal_links.pop(index)
            self.status_kind = "info"
            self.status_message = "연결선을 제거했습니다."

    def verify_hypothesis(self) -> None:
        if self.phase in ("solved", "failed"):
            return
        if self.phase != "hypothesis":
            self.status_kind = "info"
            self.status_message = "먼저 스캔 단계에서 단서를 모으세요."
            return

        errors: list[str] = []
        for slot in self.spec.slots:
            assigned = self.slot_assignments.get(slot.slot_id)
            if not assigned or assigned not in slot.accepted_clue_ids:
                errors.append(f"[{slot.role_title}] 확인 필요")

        link_set = set(self.causal_links)
        for req in self.spec.required_links:
            if (req.source_id, req.target_id) not in link_set:
                errors.append(f"[{req.relation_label}] 누락")

        self.attempts_used += 1
        self.attempts_remaining = max(0, self.spec.max_attempts - self.attempts_used)

        if not errors:
            self.phase = "solved"
            self.status_kind = "solved"
            if self.spec.purpose == "secret_room" and self.spec.unlocks_door_label:
                self.status_message = f"성공! [{self.spec.unlocks_door_label}] 잠금이 해제되었습니다."
            elif self.spec.reward_clue_title:
                self.status_message = f"성공! 핵심 증거 [{self.spec.reward_clue_title}]를 획득했습니다."
            else:
                self.status_message = "추리 검증에 성공했습니다!"
            return

        if self.attempts_remaining <= 0:
            self.phase = "failed"
            self.status_kind = "failed"
            self.status_message = "시도 횟수를 모두 썼습니다. [재시도 (R)]를 누르세요."
            return

        self.status_kind = "wrong"
        self.status_message = (
            f"불일치 ({', '.join(errors[:2])}) - 남은 시도: {self.attempts_remaining}회"
        )

    def retry_hypothesis(self) -> None:
        self.slot_assignments.clear()
        self.link_source_id = None
        self.causal_links.clear()
        self.attempts_used = 0
        self.attempts_remaining = self.spec.max_attempts
        self.phase = "hypothesis"
        self.status_kind = "info"
        self.status_message = "가설과 인과 연결을 초기화했습니다. 다시 배치하고 [가설 검증]을 누르세요."

    def build_result(self, aborted: bool = False) -> PuzzleTestResult:
        cleared = (self.phase == "solved") and not aborted
        return PuzzleTestResult(
            puzzle_id=self.spec.puzzle_id,
            cleared=cleared,
            stage_reached=self.phase,
            scanned_clue_ids=list(self.collected_clue_ids),
            unlocked_clues=[self.spec.reward_clue_id] if (cleared and self.spec.reward_clue_id) else [],
            unlocked_doors=[self.spec.unlocks_door_id] if (cleared and self.spec.unlocks_door_id) else [],
            attempts_used=self.attempts_used,
            attempts_remaining=self.attempts_remaining,
            aborted=aborted,
            note=self.status_message if not aborted else "테스트 창 종료",
        )


# ==============================================================================
# [테스트 샘플 2종] - 1: 증거 도출 / 2: 비밀의 방 개방
# ==============================================================================
SAMPLE_EVIDENCE_PUZZLE = SuperIntellectPuzzleSpec(
    puzzle_id="test_evidence_poison_ledger",
    title="초지능 수사 01 : 약품 장부와 독살 가설",
    purpose="evidence",
    available_filters=("uv_ink", "chrono_audit"),
    preset_clues=(
        ScannableClue(
            clue_id="c_testimony",
            label="시종의 자정 증언",
            category="testimony",
            detail="자정 무렵 서재에서 유리 깨지는 소리를 들었다.",
            pos=(0.5, 0.5),
            required_filter="chrono_audit",
        ),
    ),
    scannable_clues=(
        ScannableClue(
            clue_id="c_vial",
            label="청색 약병 파편",
            category="clue",
            detail="책상 밑 그림자에서 자외선 필터로 드러난 청색 유리 조각.",
            pos=(0.24, 0.36),
            required_filter="uv_ink",
        ),
        ScannableClue(
            clue_id="c_ledger",
            label="긁힌 약품 출납부",
            category="record",
            detail="시간·기록 대조 필터로 복원된 '청색 시약 반출' 기록.",
            pos=(0.72, 0.34),
            required_filter="chrono_audit",
        ),
        ScannableClue(
            clue_id="c_watch",
            label="12시 10분 회중시계",
            category="record",
            detail="자외선 필터로 확인된 12시 10분 정지 시각.",
            pos=(0.50, 0.72),
            required_filter="uv_ink",
        ),
    ),
    slots=(
        HypothesisSlotSpec(
            slot_id="slot_cause",
            role_title="1. 범행 수단(독물)",
            accepted_clue_ids=frozenset({"c_vial"}),
        ),
        HypothesisSlotSpec(
            slot_id="slot_proof",
            role_title="2. 반출·시각 근거",
            accepted_clue_ids=frozenset({"c_ledger", "c_watch"}),
        ),
    ),
    required_links=(
        CausalRelationTarget("c_ledger", "c_vial", "반출 기록 -> 독물 출처"),
        CausalRelationTarget("c_testimony", "c_watch", "자정 증언 -> 범행 시각"),
    ),
    max_attempts=3,
    reward_clue_id="evidence_forged_poison_ledger",
    reward_clue_title="조작된 약품 반출 장부",
)

SAMPLE_SECRET_ROOM_PUZZLE = SuperIntellectPuzzleSpec(
    puzzle_id="test_secret_room_seal",
    title="초지능 해독 02 : 비밀 서재 봉인 해제",
    purpose="secret_room",
    available_filters=("glyph_align", "uv_ink"),
    preset_clues=(),
    scannable_clues=(
        ScannableClue(
            clue_id="s_wolf",
            label="벽난로 늑대 문양",
            category="symbol",
            detail="문양 정렬 필터로 드러난 늑대 시선 방향.",
            pos=(0.24, 0.36),
            required_filter="glyph_align",
        ),
        ScannableClue(
            clue_id="s_diary",
            label="자작의 밀서 메모",
            category="record",
            detail="자외선 필터로 떠오른 '두 번째 촛대와 반달 홈' 지시.",
            pos=(0.72, 0.34),
            required_filter="uv_ink",
        ),
        ScannableClue(
            clue_id="s_moon",
            label="바닥 반달 잠금홈",
            category="symbol",
            detail="문양 정렬 필터로 확인된 반달 회전 홈.",
            pos=(0.50, 0.72),
            required_filter="glyph_align",
        ),
    ),
    slots=(
        HypothesisSlotSpec(
            slot_id="slot_trigger",
            role_title="1. 기믹 작동 단서",
            accepted_clue_ids=frozenset({"s_diary"}),
        ),
        HypothesisSlotSpec(
            slot_id="slot_lock",
            role_title="2. 잠금 해제 대상",
            accepted_clue_ids=frozenset({"s_moon"}),
        ),
    ),
    required_links=(
        CausalRelationTarget("s_wolf", "s_diary", "늑대 문양 -> 밀서 지시"),
        CausalRelationTarget("s_diary", "s_moon", "밀서 지시 -> 반달 잠금홈"),
    ),
    max_attempts=3,
    unlocks_door_id="secret_room_north_archive",
    unlocks_door_label="북쪽 비밀 서재 문",
)

TEST_SAMPLES = (SAMPLE_EVIDENCE_PUZZLE, SAMPLE_SECRET_ROOM_PUZZLE)


# ==============================================================================
# [Pygame 독립 테스트 씬] - 한눈에 보이는 클릭 배치 & 연결
# ==============================================================================
class PuzzleTestScene:
    def __init__(self, font: pygame.font.Font, width: int = WIDTH, height: int = HEIGHT):
        self.font = font
        self.width = width
        self.height = height

        self.panel = pygame.Rect(36, 24, width - 72, height - 48)
        self.left_box = pygame.Rect(self.panel.x + 20, self.panel.y + 82, 560, 512)
        self.right_top_box = pygame.Rect(self.left_box.right + 18, self.panel.y + 82, 588, 224)
        self.right_bot_box = pygame.Rect(self.left_box.right + 18, self.right_top_box.bottom + 14, 588, 274)

        self.logic = SuperIntellectPuzzleLogic(SAMPLE_EVIDENCE_PUZZLE)
        self.mouse_pos: tuple[int, int] = self.left_box.center
        self.elapsed: float = 0.0

        self.filter_rects: list[tuple[str, pygame.Rect]] = []
        self.scan_rects: dict[str, pygame.Rect] = {}
        self.clue_btn_rects: dict[str, pygame.Rect] = {}
        self.slot_rects: dict[str, pygame.Rect] = {}
        self.causal_btn_rects: dict[str, pygame.Rect] = {}
        self.link_del_rects: list[tuple[int, pygame.Rect]] = []

        footer_y = self.panel.bottom - 52
        self.btn_exit = pygame.Rect(self.panel.right - 134, footer_y, 114, 38)
        self.btn_retry = pygame.Rect(self.btn_exit.x - 140, footer_y, 128, 38)
        self.btn_verify = pygame.Rect(self.btn_retry.x - 166, footer_y, 154, 38)
        self.btn_to_hypo = pygame.Rect(self.left_box.right - 166, self.left_box.y + 10, 154, 30)

    def load_spec(self, spec: SuperIntellectPuzzleSpec) -> None:
        self.logic = SuperIntellectPuzzleLogic(spec)

    def _norm_to_left(self, pos: tuple[float, float]) -> tuple[int, int]:
        area_top = self.left_box.y + 52
        area_h = self.left_box.height - 64
        area_x = self.left_box.x + 14
        area_w = self.left_box.width - 28
        return (area_x + int(pos[0] * area_w), area_top + int(pos[1] * area_h))

    def _left_to_norm(self, px: int, py: int) -> tuple[float, float]:
        area_top = self.left_box.y + 52
        area_h = max(1, self.left_box.height - 64)
        area_x = self.left_box.x + 14
        area_w = max(1, self.left_box.width - 28)
        return ((px - area_x) / area_w, (py - area_top) / area_h)

    def handle_event(self, event: pygame.event.Event) -> PuzzleTestResult | None:
        if event.type == pygame.MOUSEMOTION:
            self.mouse_pos = event.pos
            if self.logic.phase == "scan" and self.left_box.collidepoint(event.pos):
                nx, ny = self._left_to_norm(event.pos[0], event.pos[1])
                self.logic.move_lens(nx, ny)
            return None

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            self.mouse_pos = pos

            if self.btn_exit.collidepoint(pos):
                return self.logic.build_result(aborted=self.logic.phase != "solved")
            if self.btn_retry.collidepoint(pos):
                if self.logic.phase in ("hypothesis", "wrong", "failed"):
                    self.logic.retry_hypothesis()
                else:
                    self.logic.reset()
                return None
            if self.btn_verify.collidepoint(pos):
                self.logic.verify_hypothesis()
                return None
            if self.logic.phase == "scan" and self.btn_to_hypo.collidepoint(pos):
                self.logic.go_to_hypothesis()
                return None

            for f_key, rect in self.filter_rects:
                if rect.collidepoint(pos):
                    self.logic.set_filter(f_key)
                    return None

            if self.logic.phase == "scan":
                for cid, rect in self.scan_rects.items():
                    if rect.collidepoint(pos):
                        self.logic.collect_clue(cid)
                        return None
                if self.left_box.collidepoint(pos):
                    nx, ny = self._left_to_norm(pos[0], pos[1])
                    self.logic.move_lens(nx, ny)
                    self.logic.collect_at_lens()
                    return None

            for cid, rect in self.clue_btn_rects.items():
                if rect.collidepoint(pos):
                    self.logic.select_clue(cid)
                    return None

            for slot_id, rect in self.slot_rects.items():
                if rect.collidepoint(pos):
                    self.logic.toggle_or_assign_slot(slot_id)
                    return None

            for cid, rect in self.causal_btn_rects.items():
                if rect.collidepoint(pos):
                    self.logic.click_causal_target(cid)
                    return None

            for idx, rect in self.link_del_rects:
                if rect.collidepoint(pos):
                    self.logic.remove_link_at(idx)
                    return None

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return self.logic.build_result(aborted=self.logic.phase != "solved")
            if event.key == pygame.K_r:
                self.logic.reset()
                return None
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                if self.logic.phase == "solved":
                    return self.logic.build_result(aborted=False)
                self.logic.verify_hypothesis()
                return None
            if event.key == pygame.K_TAB:
                self.logic.cycle_filter()
                return None
            if event.key == pygame.K_f:
                self.logic.collect_at_lens()
                return None

            step = 0.04
            if event.key in (pygame.K_LEFT, pygame.K_a):
                self.logic.nudge_lens(-step, 0.0)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self.logic.nudge_lens(step, 0.0)
            elif event.key in (pygame.K_UP, pygame.K_w):
                self.logic.nudge_lens(0.0, -step)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.logic.nudge_lens(0.0, step)

        return None

    def update(self, dt: float) -> None:
        self.elapsed += dt

    def draw(self, screen: pygame.Surface) -> None:
        screen.fill((12, 16, 26))
        pygame.draw.rect(screen, (17, 23, 38), self.panel, border_radius=12)
        pygame.draw.rect(screen, (95, 138, 205), self.panel, 2, border_radius=12)

        self._draw_header(screen)
        self._draw_left_panel(screen)
        self._draw_slots_panel(screen)
        self._draw_causal_panel(screen)
        self._draw_footer(screen)

    def _draw_header(self, screen: pygame.Surface) -> None:
        spec = self.logic.spec
        step_badge = {
            "scan": ("1단계: 스캔", (90, 215, 195)),
            "hypothesis": ("2단계: 슬롯·인과", (245, 195, 90)),
            "solved": ("완료", (120, 235, 155)),
            "failed": ("실패", (235, 95, 105)),
        }.get(self.logic.phase, ("진행", (170, 190, 220)))

        b_surf = self.font.render(step_badge[0], True, (15, 20, 30))
        b_rect = pygame.Rect(self.panel.x + 20, self.panel.y + 14, b_surf.get_width() + 20, 28)
        pygame.draw.rect(screen, step_badge[1], b_rect, border_radius=6)
        screen.blit(b_surf, (b_rect.x + 10, b_rect.y + 4))

        t_surf = self.font.render(spec.title, True, (245, 242, 232))
        screen.blit(t_surf, (b_rect.right + 14, self.panel.y + 16))

        st_surf = self.font.render(
            f"수집 {len(self.logic.collected_clue_ids)}/{len(spec.scannable_clues)} | 시도 {self.logic.attempts_used}/{spec.max_attempts}",
            True,
            (235, 215, 145),
        )
        screen.blit(st_surf, (self.panel.right - st_surf.get_width() - 22, self.panel.y + 16))

        sub = "1) 단서 클릭 후 슬롯 클릭으로 배치   2) 인과(출발 -> 도착) 클릭으로 연결   3) [가설 검증] 클릭"
        screen.blit(self.font.render(sub, True, (175, 192, 218)), (self.panel.x + 20, self.panel.y + 48))

    def _draw_left_panel(self, screen: pygame.Surface) -> None:
        pygame.draw.rect(screen, (20, 27, 44), self.left_box, border_radius=10)
        pygame.draw.rect(screen, (68, 92, 132), self.left_box, 2, border_radius=10)

        self.filter_rects = []
        fx = self.left_box.x + 12
        fy = self.left_box.y + 10
        for key in self.logic.spec.available_filters:
            label, col = FILTER_SPECS.get(key, (key, (180, 195, 220)))
            active = self.logic.active_filter == key
            w = self.font.size(label)[0] + 20
            r = pygame.Rect(fx, fy, w, 30)
            pygame.draw.rect(screen, (38, 56, 86) if active else (25, 33, 50), r, border_radius=6)
            pygame.draw.rect(screen, col if active else (75, 92, 120), r, 2 if active else 1, border_radius=6)
            screen.blit(self.font.render(label, True, col if active else (185, 196, 216)), (r.x + 10, r.y + 5))
            self.filter_rects.append((key, r))
            fx += w + 8

        if self.logic.phase == "scan" and self.logic.available_pool_clue_ids():
            pygame.draw.rect(screen, (42, 66, 56), self.btn_to_hypo, border_radius=6)
            pygame.draw.rect(screen, (125, 225, 175), self.btn_to_hypo, 1, border_radius=6)
            txt = self.font.render("2단계로 넘어가기", True, (220, 250, 235))
            screen.blit(txt, (self.btn_to_hypo.centerx - txt.get_width() // 2, self.btn_to_hypo.centery - txt.get_height() // 2))

        self.scan_rects = {}
        if self.logic.phase == "scan":
            lx, ly = self._norm_to_left(self.logic.lens_pos)
            pulse = 0.5 + 0.5 * math.sin(self.elapsed * 6.0)
            for clue in self.logic.spec.scannable_clues:
                cx, cy = self._norm_to_left(clue.pos)
                done = clue.clue_id in self.logic.collected_clue_ids
                found = clue.clue_id in self.logic.revealed_clue_ids
                _, fcol = FILTER_SPECS.get(clue.required_filter, ("", (180, 195, 220)))
                if done:
                    pygame.draw.circle(screen, (48, 88, 68), (cx, cy), 14)
                    lbl = self.font.render(f"[확보] {clue.label}", True, (150, 235, 180))
                    screen.blit(lbl, (cx - lbl.get_width() // 2, cy + 18))
                elif found:
                    pygame.draw.circle(screen, fcol, (cx, cy), int(20 + pulse * 5), 2)
                    pygame.draw.circle(screen, (32, 46, 68), (cx, cy), 14)
                    lbl = self.font.render(f"[클릭 수집] {clue.label}", True, (255, 245, 195))
                    screen.blit(lbl, (cx - lbl.get_width() // 2, cy + 18))
                    self.scan_rects[clue.clue_id] = pygame.Rect(cx - 48, cy - 32, 96, 64)
                else:
                    pygame.draw.circle(screen, (45, 55, 75), (cx, cy), 6)

            _, acol = FILTER_SPECS.get(self.logic.active_filter, ("", (150, 210, 255)))
            pygame.draw.circle(screen, acol, (lx, ly), 52, 2)
            pygame.draw.line(screen, acol, (lx - 9, ly), (lx + 9, ly), 1)
            pygame.draw.line(screen, acol, (lx, ly - 9), (lx, ly + 9), 1)

        pool_y = self.left_box.bottom - 178
        pygame.draw.line(screen, (55, 72, 104), (self.left_box.x + 12, pool_y - 8), (self.left_box.right - 12, pool_y - 8), 1)
        screen.blit(self.font.render("수집 단서 (클릭해서 선택):", True, (150, 215, 245)), (self.left_box.x + 14, pool_y))

        self.clue_btn_rects = {}
        bx = self.left_box.x + 14
        by = pool_y + 28
        for cid in self.logic.available_pool_clue_ids():
            clue = self.logic.get_clue(cid)
            if not clue:
                continue
            sel = self.logic.active_clue_id == cid
            w = max(150, self.font.size(clue.label)[0] + 20)
            if bx + w > self.left_box.right - 14:
                bx = self.left_box.x + 14
                by += 38
            r = pygame.Rect(bx, by, w, 32)
            pygame.draw.rect(screen, (45, 68, 96) if sel else (28, 36, 54), r, border_radius=6)
            pygame.draw.rect(screen, (250, 225, 130) if sel else (88, 112, 148), r, 2 if sel else 1, border_radius=6)
            screen.blit(self.font.render(clue.label, True, (245, 246, 250)), (r.x + 10, r.y + 6))
            self.clue_btn_rects[cid] = r
            bx += w + 8

        cur_clue = self.logic.get_clue(self.logic.active_clue_id) if self.logic.active_clue_id else None
        if cur_clue:
            screen.blit(
                self.font.render(f"설명: {cur_clue.detail}", True, (205, 216, 236)),
                (self.left_box.x + 14, self.left_box.bottom - 34),
            )

    def _draw_slots_panel(self, screen: pygame.Surface) -> None:
        pygame.draw.rect(screen, (20, 27, 44), self.right_top_box, border_radius=10)
        pygame.draw.rect(screen, (72, 94, 134), self.right_top_box, 2, border_radius=10)

        active_lbl = (
            self.logic.get_clue(self.logic.active_clue_id).label
            if self.logic.active_clue_id and self.logic.get_clue(self.logic.active_clue_id)
            else "없음"
        )
        screen.blit(
            self.font.render(f"가설 슬롯 (선택 단서: {active_lbl} -> 클릭으로 배치/해제)", True, (245, 215, 130)),
            (self.right_top_box.x + 14, self.right_top_box.y + 12),
        )

        self.slot_rects = {}
        sy = self.right_top_box.y + 44
        for slot in self.logic.spec.slots:
            r = pygame.Rect(self.right_top_box.x + 14, sy, self.right_top_box.width - 28, 72)
            placed_id = self.logic.slot_assignments.get(slot.slot_id)
            placed = self.logic.get_clue(placed_id) if placed_id else None
            pygame.draw.rect(screen, (30, 42, 64) if placed else (24, 32, 48), r, border_radius=8)
            pygame.draw.rect(screen, (120, 210, 175) if placed else (75, 92, 122), r, 2, border_radius=8)

            screen.blit(self.font.render(slot.role_title, True, (165, 200, 240)), (r.x + 14, r.y + 10))
            val_txt = f"배치됨: {placed.label}  (다시 클릭하면 해제)" if placed else "클릭하여 선택 단서 배치"
            val_col = (245, 242, 215) if placed else (135, 152, 180)
            screen.blit(self.font.render(val_txt, True, val_col), (r.x + 14, r.y + 38))
            self.slot_rects[slot.slot_id] = r
            sy += 84

    def _draw_causal_panel(self, screen: pygame.Surface) -> None:
        pygame.draw.rect(screen, (20, 27, 44), self.right_bot_box, border_radius=10)
        pygame.draw.rect(screen, (72, 94, 134), self.right_bot_box, 2, border_radius=10)

        src_lbl = (
            self.logic.get_clue(self.logic.link_source_id).label
            if self.logic.link_source_id and self.logic.get_clue(self.logic.link_source_id)
            else "출발 단서 선택 대기"
        )
        screen.blit(
            self.font.render(f"인과 연결 (출발 -> 도착 2번 클릭 | 현재: {src_lbl})", True, (135, 220, 210)),
            (self.right_bot_box.x + 14, self.right_bot_box.y + 12),
        )

        self.causal_btn_rects = {}
        bx = self.right_bot_box.x + 14
        by = self.right_bot_box.y + 42
        for cid in self.logic.available_pool_clue_ids():
            clue = self.logic.get_clue(cid)
            if not clue:
                continue
            w = max(145, self.font.size(clue.label)[0] + 18)
            if bx + w > self.right_bot_box.right - 14:
                bx = self.right_bot_box.x + 14
                by += 38
            r = pygame.Rect(bx, by, w, 32)
            is_src = self.logic.link_source_id == cid
            pygame.draw.rect(screen, (52, 74, 68) if is_src else (26, 35, 54), r, border_radius=6)
            pygame.draw.rect(screen, (115, 240, 205) if is_src else (86, 108, 142), r, 2 if is_src else 1, border_radius=6)
            screen.blit(self.font.render(clue.label, True, (240, 246, 250)), (r.x + 10, r.y + 6))
            self.causal_btn_rects[cid] = r
            bx += w + 8

        self.link_del_rects = []
        ly = by + 44
        for idx, (a_id, b_id) in enumerate(self.logic.causal_links):
            if ly + 28 > self.right_bot_box.bottom - 8:
                break
            a_lbl = self.logic.get_clue(a_id).label if self.logic.get_clue(a_id) else a_id
            b_lbl = self.logic.get_clue(b_id).label if self.logic.get_clue(b_id) else b_id
            line_txt = f"{idx + 1}. {a_lbl}  --->  {b_lbl}"
            screen.blit(self.font.render(line_txt, True, (245, 225, 140)), (self.right_bot_box.x + 16, ly + 4))
            del_r = pygame.Rect(self.right_bot_box.right - 76, ly, 60, 26)
            pygame.draw.rect(screen, (58, 32, 38), del_r, border_radius=5)
            pygame.draw.rect(screen, (215, 125, 135), del_r, 1, border_radius=5)
            d_txt = self.font.render("삭제", True, (250, 210, 215))
            screen.blit(d_txt, (del_r.centerx - d_txt.get_width() // 2, del_r.centery - d_txt.get_height() // 2))
            self.link_del_rects.append((idx, del_r))
            ly += 32

    def _draw_footer(self, screen: pygame.Surface) -> None:
        msg_rect = pygame.Rect(self.panel.x + 20, self.panel.bottom - 52, self.btn_verify.x - self.panel.x - 32, 38)
        palette = {
            "info": ((24, 32, 48), (95, 125, 175), (225, 234, 248)),
            "found": ((24, 48, 56), (95, 225, 210), (215, 252, 245)),
            "correct": ((24, 50, 42), (105, 225, 165), (215, 255, 235)),
            "wrong": ((58, 25, 30), (235, 95, 105), (255, 212, 215)),
            "solved": ((42, 50, 24), (245, 215, 105), (255, 246, 200)),
            "failed": ((58, 22, 28), (240, 85, 95), (255, 205, 210)),
        }
        bg, bd, fg = palette.get(self.logic.status_kind, palette["info"])
        pygame.draw.rect(screen, bg, msg_rect, border_radius=8)
        pygame.draw.rect(screen, bd, msg_rect, 2, border_radius=8)
        ms = self.font.render(self.logic.status_message, True, fg)
        screen.blit(ms, (msg_rect.x + 12, msg_rect.centery - ms.get_height() // 2))

        self._draw_btn(screen, self.btn_verify, "가설 검증 [Enter]", (44, 78, 56), (135, 230, 165))
        self._draw_btn(screen, self.btn_retry, "재시도 [R]", (42, 48, 68), (140, 165, 205))
        self._draw_btn(screen, self.btn_exit, "복귀 [ESC]", (54, 34, 42), (215, 130, 145))

    def _draw_btn(
        self,
        screen: pygame.Surface,
        rect: pygame.Rect,
        label: str,
        bg: tuple[int, int, int],
        border: tuple[int, int, int],
    ) -> None:
        hover = rect.collidepoint(self.mouse_pos)
        fill = tuple(min(255, c + 16) for c in bg) if hover else bg
        pygame.draw.rect(screen, fill, rect, border_radius=8)
        pygame.draw.rect(screen, border, rect, 2, border_radius=8)
        txt = self.font.render(label, True, (245, 246, 250))
        screen.blit(txt, (rect.centerx - txt.get_width() // 2, rect.centery - txt.get_height() // 2))
# [AI] 끝


# ==============================================================================
# [본편 게임 연동 어댑터 씬] - MainStory_game.py 호환
# ==============================================================================
# [AI: Gemini] 시작 - 홍준서: DeductionLinkPuzzleScene - MainStory_game PuzzleSceneProtocol 연동 어댑터
class DeductionLinkPuzzleScene:
    """MainStory_game.py 의 PuzzleSceneProtocol에 맞춘 초지능 추론 퍼즐 씬"""

    def __init__(
        self,
        font: pygame.font.Font,
        width: int = WIDTH,
        height: int = HEIGHT,
        overlay: bool = False,
    ):
        self.font = font
        self.width = width
        self.height = height
        self.overlay = overlay
        self._inner = PuzzleTestScene(font=font, width=width, height=height)
        self._trigger_id: str = ""
        self._reward_clue_id: str | None = None

    def _build_spec_from_trigger(self, trigger: object, owned_clues: set[str]) -> SuperIntellectPuzzleSpec:
        puzzle_id = getattr(trigger, "puzzle_id", "deduction_puzzle")
        req_ids = list(getattr(trigger, "required_clues", ()) or [])
        reward_id = getattr(trigger, "reward_clue_id", None)

        base_sample = next((s for s in TEST_SAMPLES if s.puzzle_id == puzzle_id), None)
        if base_sample is not None:
            return SuperIntellectPuzzleSpec(
                puzzle_id=puzzle_id,
                title=base_sample.title,
                purpose=base_sample.purpose,
                available_filters=base_sample.available_filters,
                scannable_clues=base_sample.scannable_clues,
                slots=base_sample.slots,
                required_links=base_sample.required_links,
                max_attempts=base_sample.max_attempts,
                reward_clue_id=reward_id if reward_id is not None else base_sample.reward_clue_id,
                reward_clue_title=base_sample.reward_clue_title or (reward_id or ""),
                unlocks_door_id=base_sample.unlocks_door_id,
                unlocks_door_label=base_sample.unlocks_door_label,
                preset_clues=base_sample.preset_clues,
            )

        filters = ("uv_ink", "chrono_audit", "glyph_align")
        clue_source_ids = req_ids if req_ids else ["clue_01", "clue_02"]
        scan_positions = [
            (0.24, 0.34),
            (0.72, 0.34),
            (0.32, 0.70),
            (0.68, 0.70),
        ]
        scannable = tuple(
            ScannableClue(
                clue_id=cid,
                label=cid,
                category="clue",
                detail=f"수집/조사 단서: {cid}",
                pos=scan_positions[idx % len(scan_positions)],
                required_filter=filters[idx % len(filters)],
            )
            for idx, cid in enumerate(clue_source_ids)
        )

        slots: list[HypothesisSlotSpec] = []
        for idx in range(min(2, len(scannable))):
            slots.append(
                HypothesisSlotSpec(
                    slot_id=f"slot_{idx + 1}",
                    role_title=f"{idx + 1}. 핵심 근거 슬롯",
                    accepted_clue_ids=frozenset({scannable[idx].clue_id}),
                )
            )

        links: list[CausalRelationTarget] = []
        for idx in range(len(scannable) - 1):
            a_id = scannable[idx].clue_id
            b_id = scannable[idx + 1].clue_id
            links.append(CausalRelationTarget(a_id, b_id, f"{a_id} -> {b_id}"))

        return SuperIntellectPuzzleSpec(
            puzzle_id=puzzle_id,
            title=f"초지능 추론 : {puzzle_id}",
            purpose="evidence",
            available_filters=filters,
            scannable_clues=scannable,
            slots=tuple(slots),
            required_links=tuple(links),
            max_attempts=3,
            reward_clue_id=reward_id,
            reward_clue_title=reward_id or "도출된 단서",
        )

    def start(self, trigger: object, owned_clues: set[str]) -> None:
        self._trigger_id = getattr(trigger, "puzzle_id", "deduction_puzzle")
        self._reward_clue_id = getattr(trigger, "reward_clue_id", None)
        spec = self._build_spec_from_trigger(trigger, owned_clues)
        self._inner.load_spec(spec)

    def handle_event(self, event: pygame.event.Event) -> object | None:
        test_res = self._inner.handle_event(event)
        if test_res is None:
            return None

        try:
            from MainStory_game import PuzzleResult as MainPuzzleResult
            return MainPuzzleResult(
                puzzle_id=test_res.puzzle_id,
                cleared=test_res.cleared,
                unlocked_clues=list(test_res.unlocked_clues),
                note=test_res.note,
            )
        except ImportError:
            return test_res

    def update(self, dt: float) -> None:
        self._inner.update(dt)

    def draw(self, screen: pygame.Surface) -> None:
        self._inner.draw(screen)
# [AI] 끝


def main() -> None:
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("초지능 스캔 & 추론 퍼즐 (독립 테스트)")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("malgungothic", 17)

    scene = PuzzleTestScene(font=font)
    idx = 0
    scene.load_spec(TEST_SAMPLES[idx])

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                continue
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_1:
                    idx = 0
                    scene.load_spec(TEST_SAMPLES[idx])
                    continue
                if event.key == pygame.K_2:
                    idx = 1
                    scene.load_spec(TEST_SAMPLES[idx])
                    continue

            result = scene.handle_event(event)
            if result is not None:
                print("[단독 퍼즐 테스트 결과]", result)
                if result.cleared:
                    idx = (idx + 1) % len(TEST_SAMPLES)
                    scene.load_spec(TEST_SAMPLES[idx])
                else:
                    running = False

        scene.update(dt)
        scene.draw(screen)
        bar = font.render(
            f"[1: 증거 도출 | 2: 비밀의 방] 현재: {TEST_SAMPLES[idx].puzzle_id}",
            True,
            (160, 192, 232),
        )
        screen.blit(bar, (48, HEIGHT - 22))
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()