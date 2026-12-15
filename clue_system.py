from __future__ import annotations

from dataclasses import dataclass, field
import math
import pygame


# [AI: Gemini] 시작 - 홍준서: ClueItem, ClueManager, create_default_clues, draw_glowing_clue - 단서 관리·글로우 마커 모듈
@dataclass
class ClueItem:
    clue_id: str
    title: str
    stage: str          # "early" | "mid" | "late"
    room_id: str
    x: float
    y: float
    summary: str
    detail_lines: list[str]
    collected: bool = False
    unlocked: bool = True


@dataclass
class ClueManager:
    clues: dict[str, ClueItem] = field(default_factory=dict)
    mid_cutscene_pending: bool = False
    mid_cutscene_played: bool = False

    def __post_init__(self) -> None:
        if not self.clues:
            self.clues = create_default_clues()
        self._sync_unlock_states()

    def _sync_unlock_states(self) -> None:
        for clue in self.clues.values():
            if clue.stage == "early":
                clue.unlocked = True
            elif clue.stage == "mid":
                clue.unlocked = self.mid_cutscene_played
            else:
                clue.unlocked = False

    def early_clues(self) -> list[ClueItem]:
        return [c for c in self.clues.values() if c.stage == "early"]

    def all_early_collected(self) -> bool:
        early = self.early_clues()
        return bool(early) and all(c.collected for c in early)

    def collect_clue(self, clue_id: str) -> ClueItem | None:
        clue = self.clues.get(clue_id)
        if clue is None or not clue.unlocked or clue.collected:
            return None
        clue.collected = True
        if self.all_early_collected() and not self.mid_cutscene_played:
            self.mid_cutscene_pending = True
        return clue

    def complete_mid_cutscene(self) -> None:
        self.mid_cutscene_pending = False
        self.mid_cutscene_played = True
        self._sync_unlock_states()

    def active_room_clues(self, room_id: str) -> list[ClueItem]:
        return [
            c for c in self.clues.values()
            if c.room_id == room_id and c.unlocked and not c.collected
        ]

    def collected_count(self, stage: str | None = None) -> tuple[int, int]:
        items = [c for c in self.clues.values() if stage is None or c.stage == stage]
        return sum(1 for c in items if c.collected), len(items)


def create_default_clues() -> dict[str, ClueItem]:
    """초반·중반 단서 배치 데이터를 생성한다. (방 ID와 좌표는 맵 데이터에 맞춰 조정)"""
    raw = [
        # [초반 - 클라라를 의심하게 유도하는 단서]
        ClueItem(
            clue_id="debt_notice",
            title="빛바랜 빚 독촉장",
            stage="early",
            room_id="servant_quarters",
            x=420.0,
            y=0.0,
            summary="빚과 가족 문제로 절박했던 클라라의 동기 암시",
            detail_lines=[
                "구겨진 채 서랍 구석에 버려진 빚 독촉장이다.",
                "가족의 치료비와 밀린 빚 때문에 쫓기던 정황이 적혀 있다.",
            ],
        ),
        ClueItem(
            clue_id="poison_vial",
            title="독약이 묻은 약병",
            stage="early",
            room_id="guest_room_1",
            x=560.0,
            y=0.0,
            summary="독살 정황과 맞물려 클라라를 의심하게 만드는 미끼 단서",
            detail_lines=[
                "바닥에 굴러다니던 작은 약병에서 독성 잔흔이 감지된다.",
                "하인들의 동선과 겹쳐 클라라를 범인으로 지목하게 만든다.",
            ],
        ),
        ClueItem(
            clue_id="broken_wineglass",
            title="부서진 와인잔",
            stage="early",
            room_id="hall_c",
            x=640.0,
            y=0.0,
            summary="연회 중 지연성 독이 유입된 경로 추적용 단서",
            detail_lines=[
                "연회 테이블 근처에 깨진 와인잔 조각이 남아 있다.",
                "잔 안쪽에서 희미한 잔여 반응이 확인된다.",
            ],
        ),
        ClueItem(
            clue_id="tyrant_ledger",
            title="악덕 귀족 소문 장부",
            stage="early",
            room_id="lord_study",
            x=510.0,
            y=0.0,
            summary="헨리 마크로프트가 영민을 수탈하던 폭군처럼 묘사된 초기 기록",
            detail_lines=[
                "헨리 마크로프트 자작의 가혹한 징세와 악행을 기록한 장부다.",
                "원한을 품은 이들이 많았음을 보여주는 기록이다.",
            ],
        ),
        # [중반 - 정황 모순 발견 (초반 4개 수집 후 컷신 뒤 해금)]
        ClueItem(
            clue_id="locked_satchel",
            title="잠긴 가방/밀서함",
            stage="mid",
            room_id="guest_room_1",
            x=740.0,
            y=0.0,
            summary="헨리 마크로프트가 숨기던 비밀·음모 추적 흔적",
            detail_lines=[
                "귀빈실 1호의 잠긴 밀서함에서 누군가의 계획을 추적하던 흔적이 나온다.",
                "헨리 마크로프트가 단순한 폭군만은 아니었음을 시사한다.",
            ],
        ),
        ClueItem(
            clue_id="rare_delayed_poison",
            title="희귀 지연성 독약",
            stage="mid",
            room_id="guest_room_3",
            x=530.0,
            y=0.0,
            summary="하녀 클라라가 쉽게 구할 수 없는 희귀 독성 재료 흔적",
            detail_lines=[
                "발효 시간과 작용 시점을 정밀하게 조율한 희귀 독성 물질이다.",
                "일개 하녀가 단독으로 구하거나 다루기엔 지나치게 정교하다.",
            ],
        ),
        ClueItem(
            clue_id="double_seal_letter",
            title="이중 인장 편지 조각",
            stage="mid",
            room_id="guest_room_3",
            x=760.0,
            y=0.0,
            summary="모란트 머서 영주와 모티어 바스커 사이의 거래·계획 증거",
            detail_lines=[
                "찢어진 편지 끝자락에 두 개의 문장 인장이 겹쳐 찍혀 있다.",
                "성 내부 고위 인물과 외부 세력 사이의 접점을 암시한다.",
            ],
        ),
        ClueItem(
            clue_id="blizzard_access_log",
            title="폭설 고립 및 출입 기록",
            stage="mid",
            room_id="entrance_hall",
            x=480.0,
            y=0.0,
            summary="외부 침입 가능성 배제 및 성 내부 인물 범위 확정",
            detail_lines=[
                "폭설 경보 이후 성문 출입이 통제된 시각이 정확히 기록되어 있다.",
                "외부 침입자 설보다 성 내부 관계자의 개입 가능성이 높아진다.",
            ],
        ),
    ]
    return {c.clue_id: c for c in raw}


def draw_glowing_clue(
    screen: pygame.Surface,
    font: pygame.font.Font,
    clue: ClueItem,
    draw_x: int,
    draw_y: int,
    time_sec: float,
    is_nearby: bool = False,
) -> None:
    """맵 위 단서를 은은하게 빛나는 오브젝트와 상호작용 힌트로 그린다."""
    pulse = 0.5 + 0.5 * math.sin(time_sec * 4.2)
    radius_outer = int(18 + pulse * 10)
    alpha_outer = int(55 + pulse * 65)

    glow_surf = pygame.Surface((radius_outer * 2 + 12, radius_outer * 2 + 12), pygame.SRCALPHA)
    cx = glow_surf.get_width() // 2
    cy = glow_surf.get_height() // 2
    pygame.draw.circle(glow_surf, (255, 225, 120, alpha_outer), (cx, cy), radius_outer)
    pygame.draw.circle(glow_surf, (255, 248, 190, int(110 + pulse * 80)), (cx, cy), 9)
    screen.blit(glow_surf, (draw_x - cx, draw_y - cy))

    core_color = (255, 245, 175) if is_nearby else (245, 205, 95)
    pygame.draw.circle(screen, core_color, (draw_x, draw_y), 6)
    pygame.draw.circle(screen, (255, 255, 255), (draw_x, draw_y), 2)

    if is_nearby:
        tag = font.render(f"[E] {clue.title}", True, (255, 245, 180))
        pad_x, pad_y = 8, 4
        box = pygame.Rect(0, 0, tag.get_width() + pad_x * 2, tag.get_height() + pad_y * 2)
        box.centerx = draw_x
        box.bottom = draw_y - 18

        bg = pygame.Surface((box.w, box.h), pygame.SRCALPHA)
        bg.fill((18, 20, 30, 210))
        screen.blit(bg, box.topleft)
        pygame.draw.rect(screen, (235, 195, 95), box, width=1, border_radius=4)
        screen.blit(tag, (box.x + pad_x, box.y + pad_y))
# [AI] 끝