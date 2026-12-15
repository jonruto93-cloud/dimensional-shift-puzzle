from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
import math
import pygame


# ==============================================================================
# [독립 퍼즐 상수] - 1280x720 기준 (기존 게임 파일 의존성 없음)
# ==============================================================================
WIDTH, HEIGHT = 1280, 720
FPS = 60

FILTER_INFO: dict[int, tuple[str, tuple[int, int, int]]] = {
    1: ("1. UV 스펙트럼", (85, 215, 245)),
    2: ("2. 잔향·진동", (250, 200, 95)),
    3: ("3. 문양·암호", (205, 135, 250)),
}


class PuzzleStage(Enum):
    SCAN_LAYER = auto()
    HYPOTHESIS_CAUSALITY = auto()


# ==============================================================================
# [1. 데이터 모델 & 결과 계약]
# ==============================================================================
@dataclass(frozen=True)
class ClueFragment:
    fragment_id: str
    label: str
    category: str
    detail: str
    is_decoy: bool = False


@dataclass(frozen=True)
class ScanTarget:
    target_id: str
    pos: tuple[float, float]  # 스캔 영역 내 정규화 좌표 (0.0 ~ 1.0)
    radius: float             # 정규화 감지 반경 (예: 0.08)
    required_filter: int      # 1 | 2 | 3
    hint_label: str
    fragment: ClueFragment


@dataclass(frozen=True)
class HypothesisSlotSpec:
    slot_id: str
    title: str
    role_hint: str
    expected_fragment_id: str


@dataclass(frozen=True)
class SuperIntellectSpec:
    puzzle_id: str
    title: str
    subtitle: str
    purpose: str  # "evidence" | "secret_room"
    scan_targets: tuple[ScanTarget, ...]
    slots: tuple[HypothesisSlotSpec, ...]
    expected_links: tuple[tuple[str, str], ...]  # 유향 인과 연결 (slot_from -> slot_to)
    max_attempts: int = 3
    reward_clue_id: str | None = None
    reward_clue_title: str = ""
    unlocks_door_id: str | None = None
    unlocks_door_label: str = ""
    min_required_scans: int | None = None  # None이면 미끼 제외 모든 핵심 흔적 수집 필요


@dataclass(frozen=True)
class SuperIntellectResult:
    puzzle_id: str
    solved: bool
    reward_clue_id: str | None = None
    unlocks_door_id: str | None = None
    unlocked_clues: list[str] = field(default_factory=list)
    unlocked_doors: list[str] = field(default_factory=list)
    attempts_used: int = 0
    attempts_remaining: int = 0
    aborted: bool = False
    note: str = ""


# ==============================================================================
# [2. 순수 퍼즐 로직 엔진] - 렌더링과 완전 분리
# ==============================================================================
class SuperIntellectLogic:
    """1단계(초지능 스캔) + 2단계(가설 슬롯 배치 & 인과 연결 검증) 상태/판정 엔진."""

    def __init__(self, spec: SuperIntellectSpec):
        self.spec = spec
        self._target_map: dict[str, ScanTarget] = {t.target_id: t for t in spec.scan_targets}
        self._fragment_map: dict[str, ClueFragment] = {
            t.fragment.fragment_id: t.fragment for t in spec.scan_targets
        }
        self._slot_map: dict[str, HypothesisSlotSpec] = {s.slot_id: s for s in spec.slots}

        self.stage: PuzzleStage = PuzzleStage.SCAN_LAYER
        self.active_filter: int = 1
        self.lens_pos: tuple[float, float] = (0.50, 0.50)

        self.collected_fragment_ids: list[str] = []
        self.slot_assignments: dict[str, str | None] = {}
        self.causal_links: list[tuple[str, str]] = []

        self.selected_fragment_id: str | None = None
        self.link_source_slot_id: str | None = None

        self.attempts_remaining: int = spec.max_attempts
        self.attempts_used: int = 0
        self.solved: bool = False
        self.failed: bool = False

        self.status_kind: str = "info"
        self.status_message: str = ""
        self.reset_all()

    @property
    def core_targets(self) -> list[ScanTarget]:
        return [t for t in self.spec.scan_targets if not t.fragment.is_decoy]

    @property
    def required_scan_count(self) -> int:
        if self.spec.min_required_scans is not None:
            return self.spec.min_required_scans
        return len(self.core_targets)

    @property
    def collected_core_count(self) -> int:
        core_ids = {t.fragment.fragment_id for t in self.core_targets}
        return sum(1 for fid in self.collected_fragment_ids if fid in core_ids)

    @property
    def can_proceed_to_hypothesis(self) -> bool:
        return self.collected_core_count >= self.required_scan_count

    def reset_all(self) -> None:
        self.stage = PuzzleStage.SCAN_LAYER
        self.active_filter = 1
        self.lens_pos = (0.50, 0.50)
        self.collected_fragment_ids = []
        self.reset_hypothesis(keep_stage=True)
        self.status_kind = "info"
        self.status_message = (
            f"1단계: 필터(1/2/3)를 바꾸며 렌즈를 움직여 핵심 단서 {self.required_scan_count}개를 스캔·수집하세요."
        )

    def reset_hypothesis(self, keep_stage: bool = False) -> None:
        if not keep_stage:
            self.stage = PuzzleStage.HYPOTHESIS_CAUSALITY
        self.slot_assignments = {s.slot_id: None for s in self.spec.slots}
        self.causal_links = []
        self.selected_fragment_id = None
        self.link_source_slot_id = None
        self.attempts_remaining = self.spec.max_attempts
        self.attempts_used = 0
        self.solved = False
        self.failed = False
        if not keep_stage:
            self.status_kind = "info"
            self.status_message = "2단계: 수집한 단서를 슬롯에 배치하고 인과 관계(A → B)를 연결한 뒤 [가설 검증]을 누르세요."

    def set_filter(self, filter_id: int) -> None:
        if filter_id in FILTER_INFO and self.stage == PuzzleStage.SCAN_LAYER:
            self.active_filter = filter_id
            fname = FILTER_INFO[filter_id][0]
            self.status_kind = "info"
            self.status_message = f"분석 필터 전환: {fname}"

    def move_lens(self, nx: float, ny: float) -> None:
        self.lens_pos = (max(0.04, min(0.96, nx)), max(0.05, min(0.95, ny)))

    def get_fragment(self, fragment_id: str) -> ClueFragment | None:
        return self._fragment_map.get(fragment_id)

    def is_target_collected(self, target: ScanTarget) -> bool:
        return target.fragment.fragment_id in self.collected_fragment_ids

    def get_scan_resonance(self, target: ScanTarget) -> float:
        """현재 필터와 렌즈 위치 기준으로 타겟의 공명 강도(0.0 ~ 1.0)를 계산한다."""
        if target.required_filter != self.active_filter:
            return 0.0
        dist = math.hypot(self.lens_pos[0] - target.pos[0], self.lens_pos[1] - target.pos[1])
        if dist >= target.radius * 1.8:
            return 0.0
        if dist <= target.radius * 0.55:
            return 1.0
        return max(0.0, 1.0 - (dist - target.radius * 0.55) / (target.radius * 1.25))

    def get_locked_target(self) -> ScanTarget | None:
        best_target: ScanTarget | None = None
        best_res = 0.65  # 65% 이상 공명 시 포착 가능
        for t in self.spec.scan_targets:
            if self.is_target_collected(t):
                continue
            res = self.get_scan_resonance(t)
            if res >= best_res:
                best_res = res
                best_target = t
        return best_target

    def collect_under_lens(self) -> str:
        if self.stage != PuzzleStage.SCAN_LAYER:
            return "wrong_stage"
        target = self.get_locked_target()
        if target is None:
            self.status_kind = "info"
            self.status_message = "포착된 흔적이 없습니다. 다른 필터(1/2/3)나 위치를 탐색하세요."
            return "none"

        self.collected_fragment_ids.append(target.fragment.fragment_id)
        if target.fragment.is_decoy:
            self.status_kind = "info"
            self.status_message = f"단서 수집: [{target.fragment.label}] (참고용/함정 정보일 수 있음)"
        else:
            self.status_kind = "correct"
            if self.can_proceed_to_hypothesis:
                self.status_message = (
                    f"[{target.fragment.label}] 확보! 핵심 단서를 모두 찾았습니다. "
                    f"[2단계: 가설 추론]으로 이동하세요."
                )
            else:
                self.status_message = (
                    f"[{target.fragment.label}] 확보! "
                    f"({self.collected_core_count}/{self.required_scan_count})"
                )
        return "collected"

    def enter_hypothesis_stage(self) -> bool:
        if not self.can_proceed_to_hypothesis:
            self.status_kind = "wrong"
            self.status_message = (
                f"아직 핵심 단서가 부족합니다. "
                f"({self.collected_core_count}/{self.required_scan_count})"
            )
            return False
        self.stage = PuzzleStage.HYPOTHESIS_CAUSALITY
        self.status_kind = "info"
        self.status_message = "단서를 슬롯에 배치한 뒤 인과 연결(A → B)을 만들고 [가설 검증]을 실행하세요."
        return True

    def return_to_scan_stage(self) -> None:
        if self.solved or self.failed:
            return
        self.stage = PuzzleStage.SCAN_LAYER
        self.selected_fragment_id = None
        self.link_source_slot_id = None
        self.status_kind = "info"
        self.status_message = "1단계 스캔 화면으로 돌아왔습니다."

    def select_fragment(self, fragment_id: str) -> None:
        if self.stage != PuzzleStage.HYPOTHESIS_CAUSALITY or self.solved or self.failed:
            return
        if fragment_id not in self.collected_fragment_ids:
            return
        self.link_source_slot_id = None
        if self.selected_fragment_id == fragment_id:
            self.selected_fragment_id = None
            self.status_kind = "info"
            self.status_message = "단서 선택을 해제했습니다."
        else:
            self.selected_fragment_id = fragment_id
            frag = self._fragment_map[fragment_id]
            self.status_kind = "info"
            self.status_message = f"[{frag.label}] 선택됨 — 배치할 가설 슬롯을 클릭하세요."

    def assign_to_slot(self, slot_id: str, fragment_id: str | None = None) -> str:
        if self.stage != PuzzleStage.HYPOTHESIS_CAUSALITY or self.solved or self.failed:
            return "locked"
        if slot_id not in self._slot_map:
            return "invalid"

        fid = fragment_id if fragment_id is not None else self.selected_fragment_id
        if fid is None:
            return "no_selection"
        if fid not in self.collected_fragment_ids:
            return "invalid"

        # 같은 단서가 다른 슬롯에 이미 배치돼 있다면 이동
        for other_slot, assigned in self.slot_assignments.items():
            if assigned == fid:
                self.slot_assignments[other_slot] = None

        self.slot_assignments[slot_id] = fid
        self.selected_fragment_id = None
        frag = self._fragment_map[fid]
        slot = self._slot_map[slot_id]
        self.status_kind = "info"
        self.status_message = f"[{slot.title}] 슬롯에 [{frag.label}] 배치됨."
        return "assigned"

    def clear_slot(self, slot_id: str) -> bool:
        if self.stage != PuzzleStage.HYPOTHESIS_CAUSALITY or self.solved or self.failed:
            return False
        if slot_id not in self.slot_assignments or self.slot_assignments[slot_id] is None:
            return False
        self.slot_assignments[slot_id] = None
        self.status_kind = "info"
        self.status_message = f"[{self._slot_map[slot_id].title}] 슬롯을 비웠습니다."
        return True

    def toggle_link_slot(self, slot_id: str) -> str:
        """유향 인과 연결(A -> B)의 시작/끝 슬롯을 선택하거나 연결한다."""
        if self.stage != PuzzleStage.HYPOTHESIS_CAUSALITY or self.solved or self.failed:
            return "locked"
        if slot_id not in self._slot_map:
            return "invalid"

        self.selected_fragment_id = None
        if self.link_source_slot_id is None:
            self.link_source_slot_id = slot_id
            self.status_kind = "info"
            self.status_message = f"[{self._slot_map[slot_id].title}] → 연결할 결과 슬롯을 선택하세요."
            return "source_selected"

        if self.link_source_slot_id == slot_id:
            self.link_source_slot_id = None
            self.status_kind = "info"
            self.status_message = "인과 연결 선택을 취소했습니다."
            return "cancelled"

        edge = (self.link_source_slot_id, slot_id)
        self.link_source_slot_id = None
        if edge in self.causal_links:
            self.causal_links.remove(edge)
            self.status_kind = "info"
            self.status_message = "기존 인과 연결을 해제했습니다."
            return "unlinked"

        self.causal_links.append(edge)
        src_title = self._slot_map[edge[0]].title
        dst_title = self._slot_map[edge[1]].title
        self.status_kind = "info"
        self.status_message = f"인과 연결 생성: [{src_title}] → [{dst_title}]"
        return "linked"

    def remove_link(self, edge: tuple[str, str]) -> bool:
        if self.stage != PuzzleStage.HYPOTHESIS_CAUSALITY or self.solved or self.failed:
            return False
        if edge not in self.causal_links:
            return False
        self.causal_links.remove(edge)
        self.status_kind = "info"
        self.status_message = "인과 연결을 제거했습니다."
        return True

    def verify_hypothesis(self) -> tuple[bool, str]:
        """2단계 가설(슬롯 배치 + 유향 인과 연결)을 일괄 판정한다."""
        if self.stage != PuzzleStage.HYPOTHESIS_CAUSALITY:
            return False, "먼저 2단계 가설 추론으로 이동하세요."
        if self.solved:
            return True, self.status_message
        if self.failed:
            return False, self.status_message

        # 빈 슬롯 확인은 시도 차감 전에 안내
        empty_slots = [s.title for s in self.spec.slots if self.slot_assignments.get(s.slot_id) is None]
        if empty_slots:
            self.status_kind = "wrong"
            self.status_message = f"비어 있는 슬롯이 있습니다: {', '.join(empty_slots)}"
            return False, self.status_message

        slot_matches = sum(
            1 for s in self.spec.slots if self.slot_assignments.get(s.slot_id) == s.expected_fragment_id
        )
        all_slots_ok = slot_matches == len(self.spec.slots)

        expected_set = set(self.spec.expected_links)
        actual_set = set(self.causal_links)
        links_ok = actual_set == expected_set

        if all_slots_ok and links_ok:
            self.solved = True
            self.status_kind = "solved"
            if self.spec.purpose == "secret_room" and self.spec.unlocks_door_label:
                self.status_message = (
                    f"가설 검증 성공! [{self.spec.unlocks_door_label}]의 잠금이 해제되었습니다."
                )
            elif self.spec.reward_clue_title:
                self.status_message = (
                    f"가설 검증 성공! 핵심 증거 [{self.spec.reward_clue_title}]를 획득했습니다."
                )
            else:
                self.status_message = "가설 검증 성공! 추리가 완성되었습니다."
            return True, self.status_message

        self.attempts_used += 1
        self.attempts_remaining = max(0, self.attempts_remaining - 1)

        if self.attempts_remaining <= 0:
            self.failed = True
            self.status_kind = "failed"
            self.status_message = "검증 횟수를 모두 소진했습니다. [다시 시도 (R)] 또는 [종료 (ESC)]를 선택하세요."
            return False, self.status_message

        hints: list[str] = []
        if not all_slots_ok:
            hints.append(f"슬롯 일치 {slot_matches}/{len(self.spec.slots)}")
        if not links_ok:
            hints.append("인과 연결 방향/구성 불일치")
        self.status_kind = "wrong"
        self.status_message = f"가설 검증 실패 ({', '.join(hints)}). 남은 기회: {self.attempts_remaining}회"
        return False, self.status_message

    def get_result(self, aborted: bool = False) -> SuperIntellectResult:
        is_solved = self.solved and not aborted
        reward_clue = self.spec.reward_clue_id if is_solved else None
        unlocks_door = self.spec.unlocks_door_id if is_solved else None
        return SuperIntellectResult(
            puzzle_id=self.spec.puzzle_id,
            solved=is_solved,
            reward_clue_id=reward_clue,
            unlocks_door_id=unlocks_door,
            unlocked_clues=[reward_clue] if reward_clue else [],
            unlocked_doors=[unlocks_door] if unlocks_door else [],
            attempts_used=self.attempts_used,
            attempts_remaining=self.attempts_remaining,
            aborted=aborted,
            note=self.status_message if not aborted else "플레이어가 퍼즐을 중단함",
        )


# ==============================================================================
# [3. Pygame 퍼즐 씬 / 오버레이 렌더러 & 입력 처리]
# ==============================================================================
# [AI: Gemini] 시작 - 홍준서: SuperIntellectScene - 초지능 추론 퍼즐 렌더링, 입력 처리 및 MainStory_game 연동 UI 어댑터
def _wrap_text(font: pygame.font.Font, text: str, max_width: int) -> list[str]:
    if max_width <= 0:
        return [text]
    lines: list[str] = []
    for paragraph in text.splitlines() or [""]:
        words = paragraph.split(" ")
        current = ""
        for word in words:
            cand = word if not current else f"{current} {word}"
            if font.size(cand)[0] <= max_width:
                current = cand
                continue
            if current:
                lines.append(current)
                current = ""
            if font.size(word)[0] <= max_width:
                current = word
            else:
                chunk = ""
                for ch in word:
                    if font.size(chunk + ch)[0] <= max_width or not chunk:
                        chunk += ch
                    else:
                        lines.append(chunk)
                        chunk = ch
                current = chunk
        if current or not paragraph:
            lines.append(current)
    return lines or [""]


def _dist_point_to_segment(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    seg_sq = dx * dx + dy * dy
    if seg_sq <= 1e-6:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / seg_sq))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _draw_arrow_line(
    screen: pygame.Surface,
    color: tuple[int, int, int],
    start: tuple[int, int],
    end: tuple[int, int],
    width: int = 3,
) -> None:
    pygame.draw.line(screen, color, start, end, width)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    head_len = 13
    p1 = (
        int(end[0] - head_len * math.cos(angle - 0.42)),
        int(end[1] - head_len * math.sin(angle - 0.42)),
    )
    p2 = (
        int(end[0] - head_len * math.cos(angle + 0.42)),
        int(end[1] - head_len * math.sin(angle + 0.42)),
    )
    pygame.draw.polygon(screen, color, [end, p1, p2])


class SuperIntellectScene:
    """초지능 스캔 + 가설 인과 추론 퍼즐 Pygame 씬/오버레이."""

    def __init__(
        self,
        spec: SuperIntellectSpec,
        font: pygame.font.Font,
        title_font: pygame.font.Font | None = None,
        overlay: bool = False,
        width: int = WIDTH,
        height: int = HEIGHT,
    ):
        self.font = font
        self.title_font = title_font or font
        self.is_overlay = overlay
        self.width = width
        self.height = height

        self.logic = SuperIntellectLogic(spec)
        self.elapsed = 0.0
        self.mouse_pos: tuple[int, int] = (width // 2, height // 2)
        self.link_mode = False  # False=배치 모드, True=인과 연결 모드

        # 레이아웃
        self.panel_rect = pygame.Rect(46, 28, width - 92, height - 56)
        self.content_rect = pygame.Rect(
            self.panel_rect.x + 22,
            self.panel_rect.y + 92,
            self.panel_rect.width - 336,
            self.panel_rect.height - 208,
        )
        self.side_rect = pygame.Rect(
            self.content_rect.right + 16,
            self.content_rect.y,
            self.panel_rect.right - self.content_rect.right - 38,
            self.content_rect.height,
        )

        self.filter_btn_rects: dict[int, pygame.Rect] = {}
        self.btn_stage_rect = pygame.Rect(0, 0, 0, 0)
        self.btn_mode_rect = pygame.Rect(0, 0, 0, 0)
        self.btn_verify_rect = pygame.Rect(0, 0, 0, 0)
        self.btn_reset_rect = pygame.Rect(0, 0, 0, 0)
        self.btn_close_rect = pygame.Rect(0, 0, 0, 0)
        self.btn_confirm_rect = pygame.Rect(0, 0, 0, 0)

        self.tray_rects: dict[str, pygame.Rect] = {}
        self.slot_rects: dict[str, pygame.Rect] = {}
        self.slot_port_rects: dict[str, pygame.Rect] = {}
        self._layout_controls()

    def set_spec(self, spec: SuperIntellectSpec, overlay: bool | None = None) -> None:
        if overlay is not None:
            self.is_overlay = overlay
        self.logic = SuperIntellectLogic(spec)
        self.link_mode = False
        self._layout_controls()

    def _layout_controls(self) -> None:
        # 1단계 필터 버튼
        fx = self.content_rect.x + 12
        fy = self.content_rect.y + 12
        for fid in (1, 2, 3):
            self.filter_btn_rects[fid] = pygame.Rect(fx + (fid - 1) * 184, fy, 174, 34)

        # 하단 제어 버튼
        by = self.panel_rect.bottom - 56
        bh = 40
        self.btn_close_rect = pygame.Rect(self.panel_rect.right - 144, by, 122, bh)
        self.btn_reset_rect = pygame.Rect(self.btn_close_rect.x - 148, by, 136, bh)
        self.btn_stage_rect = pygame.Rect(self.panel_rect.x + 22, by, 210, bh)
        self.btn_mode_rect = pygame.Rect(self.btn_stage_rect.right + 12, by, 200, bh)
        self.btn_verify_rect = pygame.Rect(self.btn_mode_rect.right + 12, by, 176, bh)
        self.btn_confirm_rect = pygame.Rect(self.btn_reset_rect.x - 178, by, 166, bh)

    def _scan_field_rect(self) -> pygame.Rect:
        return pygame.Rect(
            self.content_rect.x + 12,
            self.content_rect.y + 56,
            self.content_rect.width - 24,
            self.content_rect.height - 68,
        )

    def _target_screen_pos(self, target: ScanTarget) -> tuple[int, int]:
        field = self._scan_field_rect()
        return (
            field.x + int(target.pos[0] * field.width),
            field.y + int(target.pos[1] * field.height),
        )

    def _compute_slot_rects(self) -> None:
        self.slot_rects.clear()
        self.slot_port_rects.clear()
        slots = self.logic.spec.slots
        if not slots:
            return
        area = self.content_rect
        count = len(slots)
        slot_w = min(250, (area.width - 36 - (count - 1) * 26) // count)
        slot_h = 136
        total_w = count * slot_w + (count - 1) * 26
        start_x = area.centerx - total_w // 2
        y = area.y + 84

        for idx, slot in enumerate(slots):
            rect = pygame.Rect(start_x + idx * (slot_w + 26), y, slot_w, slot_h)
            self.slot_rects[slot.slot_id] = rect
            # 슬롯 우측 하단 인과 연결 포트 (클릭 시 바로 A -> B 연결 시작)
            self.slot_port_rects[slot.slot_id] = pygame.Rect(rect.right - 34, rect.bottom - 30, 26, 22)

    def _compute_tray_rects(self) -> None:
        self.tray_rects.clear()
        fids = self.logic.collected_fragment_ids
        if not fids:
            return
        area = self.content_rect
        cols = 2
        card_w = (area.width - 48) // cols
        card_h = 54
        start_y = area.y + 268
        for idx, fid in enumerate(fids):
            row = idx // cols
            col = idx % cols
            self.tray_rects[fid] = pygame.Rect(
                area.x + 16 + col * (card_w + 16),
                start_y + row * (card_h + 10),
                card_w,
                card_h,
            )

    def _slot_link_center(self, slot_id: str) -> tuple[int, int]:
        r = self.slot_rects[slot_id]
        return (r.centerx, r.bottom + 8)

    def _hit_test_causal_link(self, pos: tuple[int, int]) -> tuple[str, str] | None:
        for edge in self.logic.causal_links:
            if edge[0] in self.slot_rects and edge[1] in self.slot_rects:
                p1 = self._slot_link_center(edge[0])
                p2 = self._slot_link_center(edge[1])
                if _dist_point_to_segment(pos[0], pos[1], p1[0], p1[1], p2[0], p2[1]) <= 12.0:
                    return edge
        return None

    def handle_event(self, event: pygame.event.Event) -> SuperIntellectResult | None:
        if event.type == pygame.MOUSEMOTION:
            self.mouse_pos = event.pos
            if self.logic.stage == PuzzleStage.SCAN_LAYER:
                field = self._scan_field_rect()
                if field.collidepoint(event.pos):
                    nx = (event.pos[0] - field.x) / max(1, field.width)
                    ny = (event.pos[1] - field.y) / max(1, field.height)
                    self.logic.move_lens(nx, ny)
            return None

        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 3:
                self.logic.selected_fragment_id = None
                self.logic.link_source_slot_id = None
                if self.logic.stage == PuzzleStage.HYPOTHESIS_CAUSALITY:
                    self._compute_slot_rects()
                    for sid, rect in self.slot_rects.items():
                        if rect.collidepoint(event.pos):
                            self.logic.clear_slot(sid)
                            break
                return None

            if event.button == 1:
                if self.btn_close_rect.collidepoint(event.pos):
                    return self.logic.get_result(aborted=not self.logic.solved)

                if self.btn_reset_rect.collidepoint(event.pos):
                    if self.logic.stage == PuzzleStage.HYPOTHESIS_CAUSALITY and self.logic.failed:
                        self.logic.reset_hypothesis()
                    else:
                        self.logic.reset_all()
                    return None

                if self.logic.solved and self.btn_confirm_rect.collidepoint(event.pos):
                    return self.logic.get_result(aborted=False)

                if self.btn_stage_rect.collidepoint(event.pos):
                    if self.logic.stage == PuzzleStage.SCAN_LAYER:
                        self.logic.enter_hypothesis_stage()
                    else:
                        self.logic.return_to_scan_stage()
                    return None

                if self.logic.stage == PuzzleStage.SCAN_LAYER:
                    for fid, rect in self.filter_btn_rects.items():
                        if rect.collidepoint(event.pos):
                            self.logic.set_filter(fid)
                            return None
                    field = self._scan_field_rect()
                    if field.collidepoint(event.pos):
                        nx = (event.pos[0] - field.x) / max(1, field.width)
                        ny = (event.pos[1] - field.y) / max(1, field.height)
                        self.logic.move_lens(nx, ny)
                        self.logic.collect_under_lens()
                    return None

                # 2단계: 가설·인과 추론
                if self.btn_mode_rect.collidepoint(event.pos) and not self.logic.solved and not self.logic.failed:
                    self.link_mode = not self.link_mode
                    self.logic.selected_fragment_id = None
                    self.logic.link_source_slot_id = None
                    return None

                if self.btn_verify_rect.collidepoint(event.pos):
                    self.logic.verify_hypothesis()
                    return None

                self._compute_slot_rects()
                self._compute_tray_rects()

                # 연결 포트 직접 클릭 시 바로 인과 연결 모드 동작
                for sid, port_rect in self.slot_port_rects.items():
                    if port_rect.collidepoint(event.pos):
                        self.logic.toggle_link_slot(sid)
                        return None

                for fid, rect in self.tray_rects.items():
                    if rect.collidepoint(event.pos):
                        self.link_mode = False
                        self.logic.select_fragment(fid)
                        return None

                for sid, rect in self.slot_rects.items():
                    if rect.collidepoint(event.pos):
                        if self.link_mode or self.logic.link_source_slot_id is not None:
                            self.logic.toggle_link_slot(sid)
                        elif self.logic.selected_fragment_id is not None:
                            self.logic.assign_to_slot(sid)
                        else:
                            self.logic.toggle_link_slot(sid)
                        return None

                clicked_edge = self._hit_test_causal_link(event.pos)
                if clicked_edge is not None:
                    self.logic.remove_link(clicked_edge)
                    return None

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return self.logic.get_result(aborted=not self.logic.solved)

            if event.key == pygame.K_r:
                if self.logic.stage == PuzzleStage.HYPOTHESIS_CAUSALITY and self.logic.failed:
                    self.logic.reset_hypothesis()
                else:
                    self.logic.reset_all()
                return None

            if event.key == pygame.K_TAB:
                if self.logic.stage == PuzzleStage.SCAN_LAYER:
                    self.logic.enter_hypothesis_stage()
                else:
                    self.logic.return_to_scan_stage()
                return None

            if self.logic.stage == PuzzleStage.SCAN_LAYER:
                if event.key == pygame.K_1:
                    self.logic.set_filter(1)
                elif event.key == pygame.K_2:
                    self.logic.set_filter(2)
                elif event.key == pygame.K_3:
                    self.logic.set_filter(3)
                elif event.key in (pygame.K_SPACE, pygame.K_RETURN):
                    self.logic.collect_under_lens()
                return None

            # 2단계 키보드 단축키
            if event.key == pygame.K_e:
                self.link_mode = not self.link_mode
            elif event.key == pygame.K_v:
                self.logic.verify_hypothesis()
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.logic.solved:
                    return self.logic.get_result(aborted=False)
                if self.logic.failed:
                    self.logic.reset_hypothesis()
                else:
                    self.logic.verify_hypothesis()

        return None

    def update(self, dt: float) -> None:
        self.elapsed += dt
        if self.logic.stage == PuzzleStage.SCAN_LAYER:
            keys = pygame.key.get_pressed()
            dx = (1.0 if (keys[pygame.K_RIGHT] or keys[pygame.K_d]) else 0.0) - (
                1.0 if (keys[pygame.K_LEFT] or keys[pygame.K_a]) else 0.0
            )
            dy = (1.0 if (keys[pygame.K_DOWN] or keys[pygame.K_s]) else 0.0) - (
                1.0 if (keys[pygame.K_UP] or keys[pygame.K_w]) else 0.0
            )
            if dx != 0.0 or dy != 0.0:
                nx = self.logic.lens_pos[0] + dx * 0.45 * dt
                ny = self.logic.lens_pos[1] + dy * 0.45 * dt
                self.logic.move_lens(nx, ny)

    def _draw_header(self, screen: pygame.Surface) -> None:
        spec = self.logic.spec
        is_room = spec.purpose == "secret_room"
        badge_text = "비밀의 방 해독" if is_room else "핵심 증거 도출"
        badge_color = (195, 138, 248) if is_room else (88, 215, 180)
        badge_surf = self.font.render(badge_text, True, (18, 22, 32))
        badge_rect = pygame.Rect(self.panel_rect.x + 22, self.panel_rect.y + 16, badge_surf.get_width() + 22, 30)
        pygame.draw.rect(screen, badge_color, badge_rect, border_radius=6)
        screen.blit(badge_surf, (badge_rect.x + 11, badge_rect.y + 4))

        screen.blit(self.font.render(spec.title, True, (245, 240, 225)), (badge_rect.right + 14, self.panel_rect.y + 18))
        screen.blit(self.font.render(spec.subtitle, True, (175, 190, 215)), (self.panel_rect.x + 22, self.panel_rect.y + 54))

        stage_label = "1단계: 스캔·수집" if self.logic.stage == PuzzleStage.SCAN_LAYER else "2단계: 가설·인과 추론"
        info_str = f"{stage_label}  |  남은 검증 {self.logic.attempts_remaining}/{spec.max_attempts}"
        info_surf = self.font.render(info_str, True, (245, 222, 138))
        screen.blit(info_surf, (self.panel_rect.right - info_surf.get_width() - 24, self.panel_rect.y + 18))

    def _draw_scan_stage(self, screen: pygame.Surface) -> None:
        pygame.draw.rect(screen, (16, 22, 34), self.content_rect, border_radius=10)
        pygame.draw.rect(screen, (66, 86, 120), self.content_rect, 2, border_radius=10)

        # 필터 버튼
        for fid, rect in self.filter_btn_rects.items():
            fname, fcolor = FILTER_INFO[fid]
            is_active = self.logic.active_filter == fid
            pygame.draw.rect(screen, (36, 48, 72) if is_active else (22, 28, 42), rect, border_radius=7)
            pygame.draw.rect(screen, fcolor if is_active else (76, 90, 118), rect, 2, border_radius=7)
            txt = self.font.render(fname, True, fcolor if is_active else (180, 190, 210))
            screen.blit(txt, (rect.centerx - txt.get_width() // 2, rect.centery - txt.get_height() // 2))

        field = self._scan_field_rect()
        pygame.draw.rect(screen, (12, 17, 28), field, border_radius=8)
        pygame.draw.rect(screen, (52, 68, 98), field, 1, border_radius=8)

        # 은은한 격자
        for gx in range(field.x + 56, field.right, 56):
            pygame.draw.line(screen, (22, 30, 46), (gx, field.y + 4), (gx, field.bottom - 4), 1)
        for gy in range(field.y + 56, field.bottom, 56):
            pygame.draw.line(screen, (22, 30, 46), (field.x + 4, gy), (field.right - 4, gy), 1)

        # 숨겨진 단서 흔적 렌더링 (필터 일치 시 공명 반응)
        pulse = 0.5 + 0.5 * math.sin(self.elapsed * 6.0)
        locked_target = self.logic.get_locked_target()

        for target in self.logic.spec.scan_targets:
            tx, ty = self._target_screen_pos(target)
            collected = self.logic.is_target_collected(target)
            fcolor = FILTER_INFO[target.required_filter][1]

            if collected:
                pygame.draw.circle(screen, (40, 82, 72), (tx, ty), 18)
                pygame.draw.circle(screen, (120, 235, 195), (tx, ty), 18, 2)
                lbl = self.font.render(f"✓ {target.fragment.label}", True, (185, 245, 220))
                screen.blit(lbl, (tx - lbl.get_width() // 2, ty + 22))
                continue

            res = self.logic.get_scan_resonance(target)
            if res > 0.05:
                r = int(14 + res * 16 + pulse * 4)
                pygame.draw.circle(screen, fcolor, (tx, ty), r, 2)
                if res >= 0.65:
                    pygame.draw.circle(screen, fcolor, (tx, ty), 7)
                    lbl = self.font.render(f"[포착] {target.hint_label}", True, fcolor)
                    screen.blit(lbl, (tx - lbl.get_width() // 2, ty + 24))
            else:
                # 아주 희미한 잔상 힌트
                pygame.draw.circle(screen, (36, 46, 66), (tx, ty), 5)

        # 스캔 렌즈 커서
        lx = field.x + int(self.logic.lens_pos[0] * field.width)
        ly = field.y + int(self.logic.lens_pos[1] * field.height)
        active_color = FILTER_INFO[self.logic.active_filter][1]
        lens_r = 54 if locked_target is None else 58 + int(pulse * 4)
        pygame.draw.circle(screen, active_color, (lx, ly), lens_r, 2)
        pygame.draw.line(screen, active_color, (lx - 14, ly), (lx + 14, ly), 1)
        pygame.draw.line(screen, active_color, (lx, ly - 14), (lx, ly + 14), 1)

        if locked_target is not None:
            tip = self.font.render("클릭 / Space : 흔적 수집", True, (255, 245, 175))
            screen.blit(tip, (max(field.x + 8, min(field.right - tip.get_width() - 8, lx - tip.get_width() // 2)), max(field.y + 8, ly - lens_r - 26)))

    def _draw_hypothesis_stage(self, screen: pygame.Surface) -> None:
        pygame.draw.rect(screen, (16, 22, 34), self.content_rect, border_radius=10)
        pygame.draw.rect(screen, (66, 86, 120), self.content_rect, 2, border_radius=10)

        self._compute_slot_rects()
        self._compute_tray_rects()

        guide = self.font.render(
            "① 하단 단서를 클릭해 슬롯에 배치   ② 슬롯 하단 [연결▶] 또는 연결 모드로 A → B 인과 연결   ③ [가설 검증]",
            True,
            (175, 205, 235),
        )
        screen.blit(guide, (self.content_rect.x + 16, self.content_rect.y + 14))

        # 인과 연결선 (A -> B)
        for idx, edge in enumerate(self.logic.causal_links):
            if edge[0] in self.slot_rects and edge[1] in self.slot_rects:
                p1 = self._slot_link_center(edge[0])
                p2 = self._slot_link_center(edge[1])
                offset = 14 + (idx % 2) * 10
                mid1 = (p1[0], p1[1] + offset)
                mid2 = (p2[0], p2[1] + offset)
                color = (245, 210, 105) if self.logic.solved else (95, 225, 210)
                pygame.draw.line(screen, color, p1, mid1, 3)
                pygame.draw.line(screen, color, mid1, mid2, 3)
                _draw_arrow_line(screen, color, mid2, p2, 3)

        # 연결 중인 미리보기 선
        if self.logic.link_source_slot_id is not None and self.logic.link_source_slot_id in self.slot_rects:
            start = self._slot_link_center(self.logic.link_source_slot_id)
            pygame.draw.line(screen, (130, 225, 255), start, self.mouse_pos, 2)

        # 가설 슬롯 카드
        for slot in self.logic.spec.slots:
            rect = self.slot_rects[slot.slot_id]
            assigned_id = self.logic.slot_assignments.get(slot.slot_id)
            frag = self.logic.get_fragment(assigned_id) if assigned_id else None
            is_src = self.logic.link_source_slot_id == slot.slot_id

            border = (115, 235, 255) if is_src else ((245, 215, 115) if self.logic.solved else ((95, 195, 165) if frag else (82, 98, 130)))
            pygame.draw.rect(screen, (26, 36, 54) if frag else (20, 26, 40), rect, border_radius=9)
            pygame.draw.rect(screen, border, rect, 2, border_radius=9)

            screen.blit(self.font.render(slot.title, True, (245, 220, 140)), (rect.x + 12, rect.y + 10))
            screen.blit(self.font.render(slot.role_hint, True, (150, 168, 198)), (rect.x + 12, rect.y + 36))

            if frag is not None:
                f_surf = self.font.render(frag.label, True, (235, 250, 245))
                screen.blit(f_surf, (rect.x + 12, rect.y + 72))
            else:
                empty_surf = self.font.render("(비어 있음 - 우클릭 비우기)", True, (115, 128, 152))
                screen.blit(empty_surf, (rect.x + 12, rect.y + 72))

            port_rect = self.slot_port_rects[slot.slot_id]
            pygame.draw.rect(screen, (38, 62, 86), port_rect, border_radius=4)
            pygame.draw.rect(screen, (125, 220, 255), port_rect, 1, border_radius=4)
            p_txt = self.font.render("▶", True, (215, 245, 255))
            screen.blit(p_txt, (port_rect.centerx - p_txt.get_width() // 2, port_rect.centery - p_txt.get_height() // 2))

        # 수집한 단서 트레이
        tray_title = self.font.render("수집한 단서·증언 트레이", True, (155, 225, 250))
        screen.blit(tray_title, (self.content_rect.x + 16, self.content_rect.y + 236))

        placed_ids = {fid for fid in self.logic.slot_assignments.values() if fid is not None}
        for fid, rect in self.tray_rects.items():
            frag = self.logic.get_fragment(fid)
            if frag is None:
                continue
            is_sel = self.logic.selected_fragment_id == fid
            is_used = fid in placed_ids
            bg = (42, 62, 92) if is_sel else ((26, 44, 46) if is_used else (26, 32, 48))
            border = (120, 235, 255) if is_sel else ((95, 210, 165) if is_used else (82, 96, 128))
            pygame.draw.rect(screen, bg, rect, border_radius=8)
            pygame.draw.rect(screen, border, rect, 2, border_radius=8)

            tag = "[배치됨] " if is_used else ""
            screen.blit(self.font.render(f"{tag}{frag.label}", True, (240, 244, 250)), (rect.x + 12, rect.y + 6))
            screen.blit(self.font.render(frag.category, True, (165, 185, 215)), (rect.x + 12, rect.y + 28))

    def _draw_side_panel(self, screen: pygame.Surface) -> None:
        pygame.draw.rect(screen, (20, 26, 40), self.side_rect, border_radius=10)
        pygame.draw.rect(screen, (70, 88, 122), self.side_rect, 2, border_radius=10)

        header = self.font.render("수집 단서 & 분석 노트", True, (145, 225, 255))
        screen.blit(header, (self.side_rect.x + 14, self.side_rect.y + 14))

        y = self.side_rect.y + 48
        if self.logic.stage == PuzzleStage.SCAN_LAYER:
            progress = self.font.render(
                f"핵심 단서 확보: {self.logic.collected_core_count} / {self.logic.required_scan_count}",
                True,
                (140, 240, 190) if self.logic.can_proceed_to_hypothesis else (245, 220, 138),
            )
            screen.blit(progress, (self.side_rect.x + 14, y))
            y += 32

        # 최근 수집 혹은 선택된 단서 상세 표시
        inspect_fid = self.logic.selected_fragment_id
        if inspect_fid is None and self.logic.collected_fragment_ids:
            inspect_fid = self.logic.collected_fragment_ids[-1]
        if inspect_fid is not None:
            frag = self.logic.get_fragment(inspect_fid)
            if frag is not None:
                screen.blit(self.font.render(f"[{frag.label}]", True, (250, 235, 175)), (self.side_rect.x + 14, y))
                y += 28
                for line in _wrap_text(self.font, frag.detail, self.side_rect.width - 28):
                    screen.blit(self.font.render(line, True, (210, 220, 236)), (self.side_rect.x + 14, y))
                    y += self.font.get_linesize() + 2
                y += 12

        # 수집 목록 요약
        screen.blit(self.font.render("확보 목록:", True, (165, 185, 215)), (self.side_rect.x + 14, y))
        y += 26
        for fid in self.logic.collected_fragment_ids:
            frag = self.logic.get_fragment(fid)
            if frag is not None and y < self.side_rect.bottom - 110:
                screen.blit(self.font.render(f"• {frag.label}", True, (220, 232, 245)), (self.side_rect.x + 18, y))
                y += 24

        # 조작 안내
        gy = self.side_rect.bottom - 96
        pygame.draw.line(screen, (55, 68, 95), (self.side_rect.x + 12, gy - 8), (self.side_rect.right - 12, gy - 8), 1)
        guides = (
            "1/2/3: 필터 | 이동/마우스: 스캔",
            "Tab: 1↔2단계 | R: 초기화",
            "ESC: 중단/복귀",
        )
        for i, line in enumerate(guides):
            screen.blit(self.font.render(line, True, (165, 180, 205)), (self.side_rect.x + 14, gy + i * 26))

    def _draw_footer(self, screen: pygame.Surface) -> None:
        status_rect = pygame.Rect(
            self.panel_rect.x + 22,
            self.content_rect.bottom + 12,
            self.panel_rect.width - 44,
            38,
        )
        colors = {
            "info": ((24, 32, 48), (95, 120, 165), (225, 232, 245)),
            "correct": ((22, 50, 42), (90, 225, 175), (210, 255, 235)),
            "wrong": ((58, 24, 28), (235, 95, 95), (255, 210, 210)),
            "solved": ((42, 48, 22), (245, 215, 110), (255, 245, 200)),
            "failed": ((56, 20, 26), (240, 85, 95), (255, 200, 205)),
        }
        bg, border, fg = colors.get(self.logic.status_kind, colors["info"])
        pygame.draw.rect(screen, bg, status_rect, border_radius=8)
        pygame.draw.rect(screen, border, status_rect, 2, border_radius=8)
        msg = self.font.render(self.logic.status_message, True, fg)
        screen.blit(msg, (status_rect.x + 14, status_rect.centery - msg.get_height() // 2))

        # 단계 전환 버튼
        if self.logic.stage == PuzzleStage.SCAN_LAYER:
            can_next = self.logic.can_proceed_to_hypothesis
            self._draw_button(
                screen,
                self.btn_stage_rect,
                "2단계: 가설 추론 →" if can_next else f"가설 추론 ({self.logic.collected_core_count}/{self.logic.required_scan_count})",
                (38, 72, 62) if can_next else (34, 38, 52),
                (120, 235, 185) if can_next else (85, 95, 120),
            )
        else:
            self._draw_button(screen, self.btn_stage_rect, "← 1단계: 스캔 복귀", (34, 44, 66), (130, 165, 215))
            mode_label = "모드: 인과 연결 [E]" if self.link_mode else "모드: 슬롯 배치 [E]"
            self._draw_button(screen, self.btn_mode_rect, mode_label, (38, 48, 72), (125, 210, 245))
            self._draw_button(screen, self.btn_verify_rect, "가설 검증 [V]", (58, 52, 28), (245, 215, 115))

        if self.logic.solved:
            self._draw_button(screen, self.btn_confirm_rect, "완료 확정 [Enter]", (42, 86, 54), (140, 240, 168))

        reset_lbl = "다시 시도 [R]" if self.logic.failed else "초기화 [R]"
        self._draw_button(screen, self.btn_reset_rect, reset_lbl, (42, 48, 68), (140, 165, 205))
        self._draw_button(screen, self.btn_close_rect, "종료 [ESC]", (54, 34, 42), (210, 130, 145))

    def _draw_button(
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
        txt = self.font.render(label, True, (245, 245, 250))
        screen.blit(txt, (rect.centerx - txt.get_width() // 2, rect.centery - txt.get_height() // 2))

    def draw(self, screen: pygame.Surface) -> None:
        if self.is_overlay:
            dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
            dim.fill((6, 10, 20, 190))
            screen.blit(dim, (0, 0))
        else:
            screen.fill((10, 14, 24))

        pygame.draw.rect(screen, (14, 19, 32), self.panel_rect, border_radius=12)
        pygame.draw.rect(screen, (110, 155, 225), self.panel_rect, 2, border_radius=12)

        self._draw_header(screen)
        if self.logic.stage == PuzzleStage.SCAN_LAYER:
            self._draw_scan_stage(screen)
        else:
            self._draw_hypothesis_stage(screen)
        self._draw_side_panel(screen)
        self._draw_footer(screen)
# [AI] 끝
