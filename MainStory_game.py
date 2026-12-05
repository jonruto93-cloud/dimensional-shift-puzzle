from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Protocol
import pygame

from deduction_link_puzzle import DeductionLinkPuzzleScene
from prologue_scene import PrologueConfig, PrologueScene


# ==============================================================================
# [공통 설정 영역] - 기준 해상도(1280x720) 및 전체화면/물리/애니메이션 상수
# ==============================================================================
WIDTH, HEIGHT = 1280, 720
FPS = 60
START_FULLSCREEN = False
DEFAULT_FLOOR_Y = int(HEIGHT * 0.72)  # 518px
MOVE_SPEED = 260.0

FRAME_W = 128
FRAME_H = 128
SCALE = 2.0

BASE_DIR = Path(__file__).resolve().parent
ASSET_DIR = BASE_DIR / "assets" / "characters" / "Gangsters_1"


@dataclass
class GameSettings:
    fullscreen: bool = START_FULLSCREEN


def apply_display_mode(fullscreen: bool) -> pygame.Surface:
    if fullscreen:
        return pygame.display.set_mode((WIDTH, HEIGHT), pygame.FULLSCREEN)
    return pygame.display.set_mode((WIDTH, HEIGHT))


# ==============================================================================
# [퍼즐 모듈 인터페이스 계약]
# ==============================================================================
@dataclass
class PuzzleTrigger:
    puzzle_id: str
    required_clues: list[str] = field(default_factory=list)
    reward_clue_id: str | None = None
    unlocks_door_id: str | None = None


@dataclass
class PuzzleResult:
    puzzle_id: str
    cleared: bool
    unlocked_clues: list[str] = field(default_factory=list)
    unlocked_doors: list[str] = field(default_factory=list)
    note: str = ""


@dataclass
class ClueData:
    clue_id: str
    title: str
    summary: str
    found_at: str = ""


DEFAULT_CLUE_CATALOG: dict[str, ClueData] = {
    "clue_test_01": ClueData(
        clue_id="clue_test_01",
        title="파란 방의 수상한 흔적",
        summary="방 2의 초록 오브젝트에서 확인한 초기 조사 단서.",
        found_at="방 2 (파란 방)",
    ),
    "clue_cyanide_ledger": ClueData(
        clue_id="clue_cyanide_ledger",
        title="조작된 약품 장부",
        summary="깨진 청색 약병과 서고 기록, 야간 증언을 연결해 규명한 독극물 핵심 증거.",
        found_at="초지능 추론 (방 2)",
    ),
    "clue_secret_room_key": ClueData(
        clue_id="clue_secret_room_key",
        title="비밀 서재 개방 장치 해독",
        summary="늑대 문양과 자작의 일기, 촛대와 반달 각인을 연결해 비밀의 방 봉인을 풀었다.",
        found_at="초지능 추론 (비밀 문)",
    ),
}


class PuzzleSceneProtocol(Protocol):
    def start(self, trigger: PuzzleTrigger, owned_clues: set[str]) -> None: ...
    def handle_event(self, event: pygame.event.Event) -> PuzzleResult | None: ...
    def update(self, dt: float) -> None: ...
    def draw(self, screen: pygame.Surface) -> None: ...


class DummyPuzzleScene:
    def __init__(self, font: pygame.font.Font):
        self.font = font
        self.active_trigger: PuzzleTrigger | None = None
        self.owned_clues: set[str] = set()

    def start(self, trigger: PuzzleTrigger, owned_clues: set[str]) -> None:
        self.active_trigger = trigger
        self.owned_clues = set(owned_clues)

    def handle_event(self, event: pygame.event.Event) -> PuzzleResult | None:
        if self.active_trigger is None:
            return None

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                reward = [self.active_trigger.reward_clue_id] if self.active_trigger.reward_clue_id else []
                result = PuzzleResult(
                    puzzle_id=self.active_trigger.puzzle_id,
                    cleared=True,
                    unlocked_clues=reward,
                    note="임시 퍼즐 클리어 처리됨",
                )
                self.active_trigger = None
                return result
            if event.key == pygame.K_ESCAPE:
                result = PuzzleResult(
                    puzzle_id=self.active_trigger.puzzle_id,
                    cleared=False,
                    unlocked_clues=[],
                    note="플레이어가 퍼즐을 취소함",
                )
                self.active_trigger = None
                return result
        return None

    def update(self, dt: float) -> None:
        pass

    def draw(self, screen: pygame.Surface) -> None:
        screen.fill((36, 24, 48))
        title = self.font.render("[임시 퍼즐 모듈 연결 테스트 화면]", True, (255, 225, 130))
        pid = self.active_trigger.puzzle_id if self.active_trigger else "NONE"
        reward = self.active_trigger.reward_clue_id if self.active_trigger else "NONE"
        info1 = self.font.render(f"진입한 퍼즐 ID: {pid} | 완료 시 해금 단서: {reward}", True, (235, 235, 245))
        info2 = self.font.render("퍼즐 완료 시뮬레이션: [Enter / Space] | 중단 후 복귀: [ESC] | 화면 전환: [F11]", True, (180, 235, 195))

        screen.blit(title, (40, 60))
        screen.blit(info1, (40, 110))
        screen.blit(info2, (40, 150))


# ==============================================================================
# [맵/데이터 영역]
# ==============================================================================
@dataclass
class DialogueLine:
    speaker: str
    text: str


@dataclass
class PropData:
    prop_id: str
    rect: pygame.Rect
    lines: list[DialogueLine] = field(default_factory=list)
    prompt: str = "조사하기 [E]"
    clue_id: str | None = None
    puzzle_trigger: PuzzleTrigger | None = None


@dataclass
class DoorData:
    door_id: str
    rect: pygame.Rect
    target_room_id: str
    spawn_x: float
    label: str = "이동 [W / ↑]"
    locked: bool = False
    puzzle_trigger: PuzzleTrigger | None = None
    locked_label: str | None = None


@dataclass
class RoomData:
    room_id: str
    name: str
    bg_color: tuple[int, int, int]
    floor_y: int = DEFAULT_FLOOR_Y
    doors: list[DoorData] = field(default_factory=list)
    props: list[PropData] = field(default_factory=list)
    bg_image: pygame.Surface | None = None


def create_test_rooms() -> dict[str, RoomData]:
    door_w, door_h = 72, 124
    door_y = DEFAULT_FLOOR_Y - door_h

    prop_w, prop_h = 44, 44
    blue_room_clue_prop = PropData(
        prop_id="prop_blue_01",
        rect=pygame.Rect(620, DEFAULT_FLOOR_Y - prop_h, prop_w, prop_h),
        lines=[
            DialogueLine(speaker="prop", text="상호작용 테스트"),
            DialogueLine(speaker="player", text="이건... 중요한 단서가 될 수 있겠군."),
        ],
        prompt="상호작용 [E]",
        clue_id="clue_test_01",
    )
    evidence_puzzle_prop = PropData(
        prop_id="prop_evidence_board",
        rect=pygame.Rect(420, DEFAULT_FLOOR_Y - prop_h, prop_w, prop_h),
        lines=[
            DialogueLine(speaker="player", text="흩어진 단서들을 초지능으로 연결하면 핵심 증거를 도출할 수 있겠어."),
        ],
        prompt="초지능 추론 : 증거 도출 [E]",
        puzzle_trigger=PuzzleTrigger(
            puzzle_id="puzzle_evidence_poison",
            reward_clue_id="clue_cyanide_ledger",
        ),
    )

    return {
        "room_1": RoomData(
            room_id="room_1",
            name="방 1 (어두운 방)",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            doors=[
                DoorData(
                    door_id="door_r1_to_r2",
                    rect=pygame.Rect(980, door_y, door_w, door_h),
                    target_room_id="room_2",
                    spawn_x=200.0,
                    label="파란 방으로 이동 [W / ↑]",
                )
            ],
            props=[],
        ),
        "room_2": RoomData(
            room_id="room_2",
            name="방 2 (파란 방)",
            bg_color=(24, 58, 118),
            floor_y=DEFAULT_FLOOR_Y,
            doors=[
                DoorData(
                    door_id="door_r2_to_r1",
                    rect=pygame.Rect(200, door_y, door_w, door_h),
                    target_room_id="room_1",
                    spawn_x=980.0,
                    label="이전 방으로 이동 [W / ↑]",
                ),
                DoorData(
                    door_id="door_r2_to_secret",
                    rect=pygame.Rect(980, door_y, door_w, door_h),
                    target_room_id="room_secret",
                    spawn_x=200.0,
                    label="비밀의 방으로 이동 [W / ↑]",
                    locked=True,
                    locked_label="잠긴 비밀 문 — 초지능 해제 [W / ↑]",
                    puzzle_trigger=PuzzleTrigger(
                        puzzle_id="puzzle_secret_library",
                        reward_clue_id="clue_secret_room_key",
                        unlocks_door_id="door_r2_to_secret",
                    ),
                ),
            ],
            props=[evidence_puzzle_prop, blue_room_clue_prop],
        ),
        "room_secret": RoomData(
            room_id="room_secret",
            name="방 3 (비밀의 방)",
            bg_color=(46, 26, 56),
            floor_y=DEFAULT_FLOOR_Y,
            doors=[
                DoorData(
                    door_id="door_secret_to_r2",
                    rect=pygame.Rect(200, door_y, door_w, door_h),
                    target_room_id="room_2",
                    spawn_x=940.0,
                    label="파란 방으로 돌아가기 [W / ↑]",
                )
            ],
            props=[],
        ),
    }


# ==============================================================================
# [새 성채 맵 데이터 - 20개 방 배경, 화면 끝 통로 이동, 잠긴 문, 비밀 지하실]
# 기존 create_test_rooms() 및 ExplorationScene 은 그대로 유지됨.
# ==============================================================================
from dataclasses import dataclass, field


@dataclass
class CastleRoomData(RoomData):
    """성채 맵 방 데이터 - 화면 끝 좌우 이동 및 잠긴 출구 지원"""
    exit_left: str | None = None        # 왼쪽 화면 끝으로 이동할 방 ID
    exit_right: str | None = None       # 오른쪽 화면 끝으로 이동할 방 ID
    world_w: int = WIDTH * 3            # 방의 월드 가로 길이
    locked_exits: dict[str, PuzzleTrigger] = field(default_factory=dict)


def _load_room_bg(filename: str) -> pygame.Surface | None:
    """assets/map/rooms/ 에서 배경 이미지 로드"""
    path = BASE_DIR / "assets" / "map" / "rooms" / filename
    if path.exists():
        try:
            return pygame.image.load(str(path)).convert()
        except (pygame.error, OSError):
            return None
    return None


def create_castle_map_rooms() -> dict[str, CastleRoomData]:
    """20개 방 배경으로 구성된 성채 맵 데이터 생성. 시작 방: lobby_a"""
    door_w, door_h = 72, 124
    door_y = DEFAULT_FLOOR_Y - door_h

    puzzle_office_b = PuzzleTrigger(
        puzzle_id="puzzle_office_b_locked",
        required_clues=["clue_test_01"],
        reward_clue_id=None,
        unlocks_door_id="door_office_b",
    )
    puzzle_basement = PuzzleTrigger(
        puzzle_id="puzzle_basement_secret",
        required_clues=["clue_secret_room_key"],
        reward_clue_id=None,
        unlocks_door_id="door_basement",
    )

    def room(room_id: str, name: str, bg_file: str, **kwargs) -> CastleRoomData:
        bg_image = _load_room_bg(bg_file) if bg_file else None
        return CastleRoomData(
            room_id=room_id,
            name=name,
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=bg_image,
            **kwargs,
        )

    rooms: dict[str, CastleRoomData] = {
        # ===== 메인 복도 (화면 끝 좌우 이동) =====
        "hall_w": CastleRoomData(
            room_id="hall_w",
            name="서쪽 홀",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("hall_w.png"),
            exit_right="lobby_a",
            world_w=WIDTH * 3,
            doors=[
                DoorData(
                    door_id="door_hall_w_to_kitchen",
                    rect=pygame.Rect(900, door_y, door_w, door_h),
                    target_room_id="kitchen",
                    spawn_x=200.0,
                    label="주방으로 이동 [W / ↑]",
                ),
            ],
        ),
        "lobby_a": CastleRoomData(
            room_id="lobby_a",
            name="로비 A (시작)",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("lobby_a.png"),
            exit_left="hall_w",
            exit_right="lobby_b",
            world_w=WIDTH * 3,
            doors=[
                DoorData(
                    door_id="door_lobby_a_to_office_a",
                    rect=pygame.Rect(700, door_y, door_w, door_h),
                    target_room_id="office_a",
                    spawn_x=200.0,
                    label="사무실로 이동 [W / ↑]",
                ),
            ],
        ),
        "lobby_b": CastleRoomData(
            room_id="lobby_b",
            name="로비 B",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("lobby_b.png"),
            exit_left="lobby_a",
            exit_right="lobby_c",
            world_w=WIDTH * 3,
            doors=[
                DoorData(
                    door_id="door_lobby_b_to_hall_c",
                    rect=pygame.Rect(600, door_y, door_w, door_h),
                    target_room_id="hall_c",
                    spawn_x=200.0,
                    label="중앙 홀로 이동 [W / ↑]",
                ),
            ],
        ),
        "lobby_c": CastleRoomData(
            room_id="lobby_c",
            name="로비 C",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("lobby_c.png"),
            exit_left="lobby_b",
            exit_right="hall_e1",
            world_w=WIDTH * 3,
        ),
        "hall_e1": CastleRoomData(
            room_id="hall_e1",
            name="동쪽 홀 1",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("hall_e1.png"),
            exit_left="lobby_c",
            exit_right="hall_e2",
            world_w=WIDTH * 3,
            doors=[
                DoorData(
                    door_id="door_hall_e1_to_office_a",
                    rect=pygame.Rect(750, door_y, door_w, door_h),
                    target_room_id="office_a",
                    spawn_x=200.0,
                    label="사무실로 이동 [W / ↑]",
                ),
            ],
        ),
        "hall_e2": CastleRoomData(
            room_id="hall_e2",
            name="동쪽 홀 2",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("hall_e2.png"),
            exit_left="hall_e1",
            exit_right="garden_gate",
            world_w=WIDTH * 3,
        ),
        "garden_gate": CastleRoomData(
            room_id="garden_gate",
            name="정원 문",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("garden_gate.png"),
            exit_left="hall_e2",
            world_w=WIDTH * 3,
        ),

        # ===== 서쪽 분기 (주방, 비밀 지하실) =====
        "kitchen": CastleRoomData(
            room_id="kitchen",
            name="주방",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("kitchen.png"),
            exit_left="basement",
            exit_right="hall_w",
            world_w=WIDTH * 3,
            doors=[
                DoorData(
                    door_id="door_kitchen_to_basement",
                    rect=pygame.Rect(100, door_y, door_w, door_h),
                    target_room_id="basement",
                    spawn_x=200.0,
                    label="비밀 지하실로 이동 [W / ↑]",
                    locked=True,
                    locked_label="비밀 지하실 — 해금된 단서가 필요합니다 [W / ↑]",
                    puzzle_trigger=puzzle_basement,
                ),
            ],
        ),
        "basement": CastleRoomData(
            room_id="basement",
            name="비밀 지하실",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("basement.png"),
            exit_right="kitchen",
            world_w=WIDTH * 3,
        ),

        # ===== 로비 B 분기 (중앙 홀, 객실 C) =====
        "hall_c": CastleRoomData(
            room_id="hall_c",
            name="중앙 홀",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("hall_c.png"),
            world_w=WIDTH * 3,
            doors=[
                DoorData(
                    door_id="door_hall_c_to_lobby_b",
                    rect=pygame.Rect(200, door_y, door_w, door_h),
                    target_room_id="lobby_b",
                    spawn_x=200.0,
                    label="로비 B로 돌아가기 [W / ↑]",
                ),
                DoorData(
                    door_id="door_hall_c_to_guest_c1",
                    rect=pygame.Rect(350, door_y, door_w, door_h),
                    target_room_id="guest_c1",
                    spawn_x=200.0,
                    label="객실 C1로 이동 [W / ↑]",
                ),
                DoorData(
                    door_id="door_hall_c_to_guest_c2",
                    rect=pygame.Rect(500, door_y, door_w, door_h),
                    target_room_id="guest_c2",
                    spawn_x=200.0,
                    label="객실 C2로 이동 [W / ↑]",
                ),
                DoorData(
                    door_id="door_hall_c_to_guest_c3",
                    rect=pygame.Rect(650, door_y, door_w, door_h),
                    target_room_id="guest_c3",
                    spawn_x=200.0,
                    label="객실 C3로 이동 [W / ↑]",
                ),
            ],
        ),
        "guest_c1": CastleRoomData(
            room_id="guest_c1",
            name="객실 C1",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("guest_c1.png"),
            world_w=WIDTH * 2,
        ),
        "guest_c2": CastleRoomData(
            room_id="guest_c2",
            name="객실 C2",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("guest_c2.png"),
            world_w=WIDTH * 2,
        ),
        "guest_c3": CastleRoomData(
            room_id="guest_c3",
            name="객실 C3",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("guest_c3.png"),
            world_w=WIDTH * 2,
        ),

        # ===== 동쪽 분기 (사무실 A/B, 하인 구역, 객실) =====
        "office_a": CastleRoomData(
            room_id="office_a",
            name="사무실 A",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("office_a.png"),
            world_w=WIDTH * 3,
            doors=[
                DoorData(
                    door_id="door_office_a_to_office_b",
                    rect=pygame.Rect(850, door_y, door_w, door_h),
                    target_room_id="office_b",
                    spawn_x=200.0,
                    label="사무실 B로 이동 [W / ↑]",
                    locked=True,
                    locked_label="사무실 B — 잠김 [W / ↑]",
                    puzzle_trigger=puzzle_office_b,
                ),
                DoorData(
                    door_id="door_office_a_to_guest_blue",
                    rect=pygame.Rect(300, door_y, door_w, door_h),
                    target_room_id="guest_room_blue",
                    spawn_x=200.0,
                    label="객실 (파랑)로 이동 [W / ↑]",
                ),
                DoorData(
                    door_id="door_office_a_to_guest_green",
                    rect=pygame.Rect(450, door_y, door_w, door_h),
                    target_room_id="guest_room_green",
                    spawn_x=200.0,
                    label="객실 (초록)로 이동 [W / ↑]",
                ),
                DoorData(
                    door_id="door_office_a_to_guest_red",
                    rect=pygame.Rect(600, door_y, door_w, door_h),
                    target_room_id="guest_room_red",
                    spawn_x=200.0,
                    label="객실 (빨강)로 이동 [W / ↑]",
                ),
            ],
        ),
        "office_b": CastleRoomData(
            room_id="office_b",
            name="사무실 B (잠김)",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("office_b.png"),
            world_w=WIDTH * 2,
        ),
        "office_a_open": CastleRoomData(
            room_id="office_a_open",
            name="사무실 A (해제됨)",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("office_a_open.png"),
            world_w=WIDTH * 3,
        ),
        "servants": CastleRoomData(
            room_id="servants",
            name="하인 구역",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("servants.png"),
            world_w=WIDTH * 2,
        ),

        # ===== 객실 분기 =====
        "guest_room_blue": CastleRoomData(
            room_id="guest_room_blue",
            name="객실 (파랑)",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("guest_room_blue.png"),
            world_w=WIDTH * 2,
        ),
        "guest_room_green": CastleRoomData(
            room_id="guest_room_green",
            name="객실 (초록)",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("guest_room_green.png"),
            world_w=WIDTH * 2,
        ),
        "guest_room_red": CastleRoomData(
            room_id="guest_room_red",
            name="객실 (빨강)",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            bg_image=_load_room_bg("guest_room_red.png"),
            world_w=WIDTH * 2,
        ),
    }

    return rooms
def slice_strip(sheet: pygame.Surface, frame_w: int, frame_h: int, scale: float = 1.0) -> list[pygame.Surface]:
    sheet_w, sheet_h = sheet.get_size()
    cols = max(1, sheet_w // frame_w)
    frames: list[pygame.Surface] = []

    for i in range(cols):
        rect = pygame.Rect(i * frame_w, 0, frame_w, min(frame_h, sheet_h))
        frame = sheet.subsurface(rect).copy()
        if scale != 1.0:
            new_size = (int(frame_w * scale), int(frame_h * scale))
            frame = pygame.transform.scale(frame, new_size)
        frames.append(frame)

    return frames


def build_flipped_frames(frames: list[pygame.Surface]) -> list[pygame.Surface]:
    return [pygame.transform.flip(frame, True, False) for frame in frames]


class CharacterAnimator:
    def __init__(self, idle_right: list[pygame.Surface], walk_right: list[pygame.Surface]):
        self.animations = {
            "idle": {
                "right": idle_right,
                "left": build_flipped_frames(idle_right),
                "frame_duration": 0.14,
            },
            "walk": {
                "right": walk_right,
                "left": build_flipped_frames(walk_right),
                "frame_duration": 0.08,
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
        frames = anim["right"] if self.facing == "right" else anim["left"]
        if len(frames) <= 1:
            self.frame_index = 0
            return

        self.elapsed += dt
        duration = anim["frame_duration"]
        while self.elapsed >= duration:
            self.elapsed -= duration
            self.frame_index = (self.frame_index + 1) % len(frames)

    def get_current_frame(self) -> pygame.Surface:
        frames = self.animations[self.state]["right" if self.facing == "right" else "left"]
        return frames[self.frame_index % len(frames)]


# ==============================================================================
# [UI 및 사운드 영역]
# ==============================================================================
@dataclass
class UITheme:
    prop_bubble_bg: tuple[int, int, int] = (20, 22, 28)
    prop_bubble_border: tuple[int, int, int] = (220, 230, 245)
    player_bubble_bg: tuple[int, int, int] = (28, 24, 38)
    player_bubble_border: tuple[int, int, int] = (255, 220, 120)
    text_color: tuple[int, int, int] = (245, 245, 250)
    hud_text_color: tuple[int, int, int] = (235, 240, 250)


class SoundHooks:
    def on_door_enter(self) -> None:
        pass

    def on_interact_start(self) -> None:
        pass

    def on_dialogue_next(self) -> None:
        pass

    def on_clue_acquired(self, clue_id: str) -> None:
        pass

    def on_puzzle_enter(self, puzzle_id: str) -> None:
        pass


def draw_speech_box(
    screen: pygame.Surface,
    font: pygame.font.Font,
    message: str,
    anchor_rect: pygame.Rect,
    bg_color: tuple[int, int, int],
    border_color: tuple[int, int, int],
    text_color: tuple[int, int, int] = (245, 245, 250),
) -> None:
    pad_x, pad_y = 18, 12
    text_surf = font.render(message, True, text_color)
    box_w = text_surf.get_width() + pad_x * 2
    box_h = text_surf.get_height() + pad_y * 2

    box_x = anchor_rect.centerx - box_w // 2
    box_x = max(16, min(WIDTH - box_w - 16, box_x))
    box_y = anchor_rect.top - box_h - 18

    box_rect = pygame.Rect(box_x, box_y, box_w, box_h)

    tail_tip = (anchor_rect.centerx, anchor_rect.top - 6)
    tail_left = (anchor_rect.centerx - 8, box_rect.bottom - 1)
    tail_right = (anchor_rect.centerx + 8, box_rect.bottom - 1)
    pygame.draw.polygon(screen, bg_color, [tail_left, tail_right, tail_tip])
    pygame.draw.polygon(screen, border_color, [tail_left, tail_right, tail_tip], 2)

    pygame.draw.rect(screen, bg_color, box_rect)
    pygame.draw.rect(screen, border_color, box_rect, 2)

    screen.blit(text_surf, (box_x + pad_x, box_y + pad_y))


def get_character_head_anchor(player_rect: pygame.Rect, sprite: pygame.Surface) -> pygame.Rect:
    bbox = sprite.get_bounding_rect()
    if bbox.width > 0 and bbox.height > 0:
        return pygame.Rect(player_rect.x + bbox.x, player_rect.y + bbox.y, bbox.width, bbox.height)
    return player_rect


# ==============================================================================
# [설정 화면] - 전체화면 / 창화면 전환 전용
# ==============================================================================
class SettingsScreen:
    def __init__(self, font: pygame.font.Font, title_font: pygame.font.Font, settings: GameSettings):
        self.font = font
        self.title_font = title_font
        self.settings = settings
        self.selected_idx: int = 0
        self.option_rects: list[pygame.Rect] = []

    def handle_event(self, event: pygame.event.Event, on_toggle_fullscreen: Callable[[], None]) -> str | None:
        """'resume' 반환 시 설정 화면 닫기"""
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return "resume"
            if event.key in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s):
                self.selected_idx = (self.selected_idx + 1) % 2
            elif event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
                if self.selected_idx == 0:
                    on_toggle_fullscreen()
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.selected_idx == 0:
                    on_toggle_fullscreen()
                else:
                    return "resume"

        elif event.type == pygame.MOUSEMOTION:
            for idx, rect in enumerate(self.option_rects):
                if rect.collidepoint(event.pos):
                    self.selected_idx = idx

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for idx, rect in enumerate(self.option_rects):
                if rect.collidepoint(event.pos):
                    self.selected_idx = idx
                    if idx == 0:
                        on_toggle_fullscreen()
                    else:
                        return "resume"

        return None

    def draw(self, screen: pygame.Surface) -> None:
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((8, 10, 16, 195))
        screen.blit(dim, (0, 0))

        panel = pygame.Rect(340, 195, WIDTH - 680, HEIGHT - 390)
        pygame.draw.rect(screen, (24, 28, 40), panel)
        pygame.draw.rect(screen, (225, 200, 130), panel, 2)

        heading = self.title_font.render("일시정지 · 설정", True, (255, 228, 140))
        screen.blit(heading, (panel.centerx - heading.get_width() // 2, panel.y + 26))

        mode_label = "전체화면" if self.settings.fullscreen else "창화면 (1280x720)"
        rows = [
            ("화면 모드", mode_label),
            ("계속하기", "게임 재개"),
        ]

        self.option_rects = []
        for idx, (left_txt, right_txt) in enumerate(rows):
            row = pygame.Rect(panel.x + 48, panel.y + 108 + idx * 72, panel.width - 96, 52)
            self.option_rects.append(row)
            is_sel = idx == self.selected_idx

            pygame.draw.rect(screen, (48, 60, 92) if is_sel else (32, 37, 52), row)
            pygame.draw.rect(screen, (255, 225, 135) if is_sel else (85, 95, 120), row, 2 if is_sel else 1)

            l_surf = self.font.render(left_txt, True, (255, 246, 215) if is_sel else (225, 230, 240))
            r_surf = self.font.render(right_txt, True, (185, 238, 205) if is_sel else (190, 200, 220))
            screen.blit(l_surf, (row.x + 20, row.centery - l_surf.get_height() // 2))
            screen.blit(r_surf, (row.right - r_surf.get_width() - 20, row.centery - r_surf.get_height() // 2))

        guide = self.font.render("Enter / 클릭: 화면 전환 · 재개  |  ESC: 게임 재개", True, (170, 180, 205))
        screen.blit(guide, (panel.centerx - guide.get_width() // 2, panel.bottom - 34))


# ==============================================================================
# [게임 시작 타이틀 화면] - 게임 시작, 게임 종료만 구성
# ==============================================================================
class TitleMenuScene:
    def __init__(self, font: pygame.font.Font, title_font: pygame.font.Font, animator: CharacterAnimator):
        self.font = font
        self.title_font = title_font
        self.animator = animator

        self.items = [
            ("start", "게임 시작"),
            ("quit", "게임 종료"),
        ]
        self.selected_idx: int = 0
        self.button_rects: list[pygame.Rect] = []

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """반환값: 'start' | 'quit' | None"""
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s):
                self.selected_idx = (self.selected_idx + 1) % len(self.items)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                return self.items[self.selected_idx][0]
            elif event.key == pygame.K_ESCAPE:
                return "quit"

        elif event.type == pygame.MOUSEMOTION:
            for idx, rect in enumerate(self.button_rects):
                if rect.collidepoint(event.pos):
                    self.selected_idx = idx

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for idx, rect in enumerate(self.button_rects):
                if rect.collidepoint(event.pos):
                    self.selected_idx = idx
                    return self.items[idx][0]

        return None

    def update(self, dt: float) -> None:
        self.animator.set_state("idle", "right")
        self.animator.update(dt)

    def draw(self, screen: pygame.Surface) -> None:
        screen.fill((18, 17, 24))

        pygame.draw.line(screen, (110, 95, 62), (240, 215), (WIDTH - 240, 215), 2)
        sub_surf = self.font.render("PYGAME 2D 추리 어드벤처", True, (185, 175, 150))
        title_surf = self.title_font.render("폭설로 고립된 성채의 진실", True, (245, 235, 205))
        screen.blit(sub_surf, (WIDTH // 2 - sub_surf.get_width() // 2, 110))
        screen.blit(title_surf, (WIDTH // 2 - title_surf.get_width() // 2, 150))

        sprite = self.animator.get_current_frame()
        char_x = 270
        char_y = 460 - sprite.get_height()
        pygame.draw.line(screen, (95, 92, 110), (190, 460), (430, 460), 2)
        screen.blit(sprite, (char_x, char_y))

        self.button_rects = []
        btn_w, btn_h = 340, 60
        btn_x = 640
        start_y = 300

        for idx, (_, label) in enumerate(self.items):
            rect = pygame.Rect(btn_x, start_y + idx * 82, btn_w, btn_h)
            self.button_rects.append(rect)
            is_sel = idx == self.selected_idx

            bg = (58, 50, 34) if is_sel else (30, 32, 44)
            border = (245, 210, 115) if is_sel else (115, 120, 145)
            fg = (255, 248, 220) if is_sel else (225, 228, 238)

            pygame.draw.rect(screen, bg, rect)
            pygame.draw.rect(screen, border, rect, 2)

            txt = self.font.render(label, True, fg)
            screen.blit(txt, (rect.centerx - txt.get_width() // 2, rect.centery - txt.get_height() // 2))

        footer = self.font.render("↑/↓ 선택  |  Enter / 클릭 실행  |  F11 전체화면", True, (150, 155, 175))
        screen.blit(footer, (WIDTH // 2 - footer.get_width() // 2, HEIGHT - 48))


# ==============================================================================
# [추리 본편 탐색 씬]
# ==============================================================================
class ExplorationScene:
    def __init__(
        self,
        rooms: dict[str, RoomData],
        animator: CharacterAnimator,
        font: pygame.font.Font,
        title_font: pygame.font.Font,
        theme: UITheme,
        sound: SoundHooks,
        settings: GameSettings,
        start_room_id: str = "room_1",
        start_x: float = 280.0,
    ):
        self.rooms = rooms
        self.animator = animator
        self.font = font
        self.title_font = title_font
        self.theme = theme
        self.sound = sound
        self.settings = settings

        self.current_room_id = start_room_id
        self.draw_w, self.draw_h = self.animator.get_current_frame().get_size()
        self.x = start_x
        self.y = float(self.current_room.floor_y - self.draw_h)

        self.active_prop: PropData | None = None
        self.dialogue_index: int | None = None
        self.collected_clues: set[str] = set()
        self.status_banner: str = ""

        self.clue_catalog: dict[str, ClueData] = dict(DEFAULT_CLUE_CATALOG)
        self.clue_order: list[str] = []
        self.inventory_open: bool = False
        self.selected_clue_idx: int = 0

        self.paused_settings_open: bool = False
        self.settings_screen = SettingsScreen(font, title_font, settings)

    @property
    def current_room(self) -> RoomData:
        return self.rooms[self.current_room_id]

    def _player_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.draw_w, self.draw_h)

    def _find_nearby_door(self, player_rect: pygame.Rect) -> DoorData | None:
        for door in self.current_room.doors:
            if player_rect.colliderect(door.rect):
                return door
        return None

    def _find_nearby_prop(self, player_rect: pygame.Rect) -> PropData | None:
        for prop in self.current_room.props:
            if player_rect.colliderect(prop.rect):
                return prop
        return None

    def _reset_dialogue(self) -> None:
        self.active_prop = None
        self.dialogue_index = None

    def _register_clue(self, clue_id: str, found_at: str = "") -> bool:
        if not clue_id or clue_id in self.collected_clues:
            return False
        self.collected_clues.add(clue_id)
        self.clue_order.append(clue_id)
        if clue_id not in self.clue_catalog:
            self.clue_catalog[clue_id] = ClueData(
                clue_id=clue_id,
                title=clue_id,
                summary="상세 설명이 아직 등록되지 않은 단서입니다.",
                found_at=found_at,
            )
        elif found_at and not self.clue_catalog[clue_id].found_at:
            self.clue_catalog[clue_id].found_at = found_at
        self.sound.on_clue_acquired(clue_id)
        return True

    def _unlock_door(self, door_id: str) -> bool:
        for room in self.rooms.values():
            for door in room.doors:
                if door.door_id == door_id and door.locked:
                    door.locked = False
                    return True
        return False

    def apply_puzzle_result(self, result: PuzzleResult) -> None:
        if result.cleared:
            for clue_id in result.unlocked_clues:
                self._register_clue(clue_id, found_at=f"퍼즐 ({result.puzzle_id})")
            opened_doors = [did for did in getattr(result, "unlocked_doors", []) if self._unlock_door(did)]
            parts: list[str] = []
            if result.unlocked_clues:
                parts.append(f"획득 단서: {result.unlocked_clues}")
            if opened_doors:
                parts.append(f"개방된 문: {opened_doors}")
            detail = " | ".join(parts) if parts else "완료"
            self.status_banner = f"퍼즐 해결({result.puzzle_id})! {detail}"
        else:
            self.status_banner = f"퍼즐 미완료({result.puzzle_id})로 탐색 복귀"

    def handle_event(
        self,
        event: pygame.event.Event,
        on_toggle_fullscreen: Callable[[], None],
    ) -> PuzzleTrigger | None:
        if self.paused_settings_open:
            action = self.settings_screen.handle_event(event, on_toggle_fullscreen)
            if action == "resume":
                self.paused_settings_open = False
            return None

        if event.type != pygame.KEYDOWN:
            return None

        # 단서 인벤토리 토글 (대화 중이 아닐 때)
        if event.key == pygame.K_i and self.dialogue_index is None:
            self.inventory_open = not self.inventory_open
            return None

        # 인벤토리 열려 있을 때 전용 조작
        if self.inventory_open:
            if event.key == pygame.K_ESCAPE:
                self.inventory_open = False
            elif event.key in (pygame.K_UP, pygame.K_w) and self.clue_order:
                self.selected_clue_idx = (self.selected_clue_idx - 1) % len(self.clue_order)
            elif event.key in (pygame.K_DOWN, pygame.K_s) and self.clue_order:
                self.selected_clue_idx = (self.selected_clue_idx + 1) % len(self.clue_order)
            return None

        player_rect = self._player_rect()
        near_door = self._find_nearby_door(player_rect)
        near_prop = self._find_nearby_prop(player_rect)

        if event.key in (pygame.K_UP, pygame.K_w) and near_door is not None and self.dialogue_index is None:
            if near_door.locked:
                if near_door.puzzle_trigger is not None:
                    self.animator.set_state("idle")
                    self.sound.on_puzzle_enter(near_door.puzzle_trigger.puzzle_id)
                    return near_door.puzzle_trigger
                self.status_banner = "잠겨 있는 문입니다."
                return None

            target_room = self.rooms.get(near_door.target_room_id)
            if target_room is not None:
                self.current_room_id = target_room.room_id
                self.x = max(0.0, min(WIDTH - self.draw_w, near_door.spawn_x))
                self.y = float(target_room.floor_y - self.draw_h)
                self.animator.set_state("idle")
                self._reset_dialogue()
                self.sound.on_door_enter()
            return None

        if event.key == pygame.K_e:
            if self.dialogue_index is None and near_prop is not None:
                self.active_prop = near_prop
                self.dialogue_index = 0
                self.sound.on_interact_start()

                if near_prop.clue_id and self._register_clue(near_prop.clue_id, found_at=self.current_room.name):
                    clue_title = self.clue_catalog[near_prop.clue_id].title
                    self.status_banner = f"단서 수집: {clue_title} ({near_prop.clue_id})"
                return None

            if self.dialogue_index is not None and self.active_prop is not None:
                total_lines = len(self.active_prop.lines)
                if self.dialogue_index + 1 < total_lines:
                    self.dialogue_index += 1
                    self.sound.on_dialogue_next()
                    return None

                trigger = self.active_prop.puzzle_trigger
                self._reset_dialogue()
                if trigger is not None:
                    self.sound.on_puzzle_enter(trigger.puzzle_id)
                    return trigger
                return None

        if event.key == pygame.K_ESCAPE:
            if self.dialogue_index is not None:
                self._reset_dialogue()
            else:
                self.animator.set_state("idle")
                self.paused_settings_open = True
                self.settings_screen.selected_idx = 0

        return None

    def update(self, dt: float) -> None:
        if self.paused_settings_open:
            return

        if self.inventory_open:
            self.animator.set_state("idle")
            self.animator.update(dt)
            return

        player_rect = self._player_rect()
        near_prop = self._find_nearby_prop(player_rect)

        if self.dialogue_index is not None and (self.active_prop is None or near_prop is not self.active_prop):
            self._reset_dialogue()

        keys = pygame.key.get_pressed()
        move_x = 0.0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            move_x -= 1.0
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            move_x += 1.0

        if self.dialogue_index is not None:
            move_x = 0.0

        if move_x < 0:
            self.animator.set_state("walk", "left")
        elif move_x > 0:
            self.animator.set_state("walk", "right")
        else:
            self.animator.set_state("idle")

        self.x += move_x * MOVE_SPEED * dt
        self.x = max(0.0, min(WIDTH - self.draw_w, self.x))
        self.y = float(self.current_room.floor_y - self.draw_h)

        self.animator.update(dt)

    def _draw_clue_inventory(self, screen: pygame.Surface) -> None:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 12, 18, 185))
        screen.blit(overlay, (0, 0))

        panel = pygame.Rect(140, 110, WIDTH - 280, HEIGHT - 220)
        pygame.draw.rect(screen, (26, 30, 42), panel)
        pygame.draw.rect(screen, (220, 200, 130), panel, 2)

        header = self.font.render(
            f"수사 단서 목록 ({len(self.clue_order)}개)  |  선택: ↑/↓  |  닫기: I 또는 ESC",
            True,
            (255, 225, 135),
        )
        screen.blit(header, (panel.x + 24, panel.y + 20))

        list_box = pygame.Rect(panel.x + 24, panel.y + 64, 340, panel.height - 92)
        detail_box = pygame.Rect(panel.x + 384, panel.y + 64, panel.width - 408, panel.height - 92)
        pygame.draw.rect(screen, (18, 21, 30), list_box)
        pygame.draw.rect(screen, (95, 105, 130), list_box, 1)
        pygame.draw.rect(screen, (18, 21, 30), detail_box)
        pygame.draw.rect(screen, (95, 105, 130), detail_box, 1)

        if not self.clue_order:
            empty_surf = self.font.render("아직 수집한 단서가 없습니다.", True, (180, 185, 200))
            screen.blit(empty_surf, (list_box.x + 18, list_box.y + 20))
            return

        self.selected_clue_idx = max(0, min(self.selected_clue_idx, len(self.clue_order) - 1))

        for idx, clue_id in enumerate(self.clue_order):
            clue = self.clue_catalog[clue_id]
            row_rect = pygame.Rect(list_box.x + 10, list_box.y + 12 + idx * 42, list_box.width - 20, 36)
            is_selected = idx == self.selected_clue_idx
            if is_selected:
                pygame.draw.rect(screen, (52, 68, 105), row_rect)
                pygame.draw.rect(screen, (255, 225, 135), row_rect, 1)
            label = self.font.render(
                f"{idx + 1}. {clue.title}",
                True,
                (255, 245, 210) if is_selected else (225, 230, 240),
            )
            screen.blit(label, (row_rect.x + 10, row_rect.y + 8))

        selected_clue = self.clue_catalog[self.clue_order[self.selected_clue_idx]]
        title_surf = self.font.render(f"단서명: {selected_clue.title}", True, (255, 230, 140))
        id_surf = self.font.render(f"ID: {selected_clue.clue_id}", True, (155, 165, 190))
        loc_surf = self.font.render(
            f"발견 위치: {selected_clue.found_at or '미기록'}",
            True,
            (175, 225, 205),
        )
        summary_surf = self.font.render(f"내용: {selected_clue.summary}", True, (240, 242, 248))

        screen.blit(title_surf, (detail_box.x + 20, detail_box.y + 20))
        screen.blit(id_surf, (detail_box.x + 20, detail_box.y + 56))
        screen.blit(loc_surf, (detail_box.x + 20, detail_box.y + 92))
        screen.blit(summary_surf, (detail_box.x + 20, detail_box.y + 136))

    def draw(self, screen: pygame.Surface) -> None:
        room = self.current_room
        player_rect = self._player_rect()
        near_door = self._find_nearby_door(player_rect)
        near_prop = self._find_nearby_prop(player_rect)

        if room.bg_image is not None:
            screen.blit(room.bg_image, (0, 0))
        else:
            screen.fill(room.bg_color)
        pygame.draw.line(screen, (150, 155, 175), (0, room.floor_y), (WIDTH, room.floor_y), 3)

        for door in room.doors:
            is_near = near_door is not None and near_door.door_id == door.door_id
            fill_color = (118, 96, 128) if door.locked else (245, 245, 250)
            border_color = (255, 195, 110) if (door.locked and is_near) else ((255, 220, 90) if is_near else (120, 125, 140))
            pygame.draw.rect(screen, fill_color, door.rect)
            pygame.draw.rect(screen, border_color, door.rect, 3)

            if is_near and self.dialogue_index is None and not self.inventory_open and not self.paused_settings_open:
                door_prompt = (door.locked_label or "잠긴 문") if door.locked else door.label
                prompt_surf = self.font.render(door_prompt, True, (255, 220, 140) if door.locked else (255, 240, 140))
                px = door.rect.centerx - prompt_surf.get_width() // 2
                py = door.rect.top - 30
                screen.blit(prompt_surf, (px, py))

        for prop in room.props:
            is_near = near_prop is not None and near_prop.prop_id == prop.prop_id
            pygame.draw.rect(screen, (55, 205, 115), prop.rect)
            pygame.draw.rect(screen, (190, 255, 210) if is_near else (25, 110, 60), prop.rect, 3)

            if is_near and self.dialogue_index is None and not self.inventory_open and not self.paused_settings_open:
                prop_prompt = self.font.render(prop.prompt, True, (195, 255, 215))
                px = prop.rect.centerx - prop_prompt.get_width() // 2
                py = prop.rect.top - 30
                screen.blit(prop_prompt, (px, py))

        current_sprite = self.animator.get_current_frame()
        screen.blit(current_sprite, (int(self.x), int(self.y)))

        if self.dialogue_index is not None and self.active_prop is not None:
            line = self.active_prop.lines[self.dialogue_index]
            if line.speaker == "player":
                head_anchor = get_character_head_anchor(player_rect, current_sprite)
                draw_speech_box(
                    screen,
                    self.font,
                    line.text,
                    head_anchor,
                    bg_color=self.theme.player_bubble_bg,
                    border_color=self.theme.player_bubble_border,
                    text_color=self.theme.text_color,
                )
            else:
                draw_speech_box(
                    screen,
                    self.font,
                    line.text,
                    self.active_prop.rect,
                    bg_color=self.theme.prop_bubble_bg,
                    border_color=self.theme.prop_bubble_border,
                    text_color=self.theme.text_color,
                )

        info_text = self.font.render(
            f"{room.name} | 이동: ←/→(A/D) | 문: W/↑ | 조사: E | 단서: I | 설정: ESC | 창/전체: F11",
            True,
            self.theme.hud_text_color,
        )
        screen.blit(info_text, (20, 20))

        if self.status_banner:
            banner_surf = self.font.render(self.status_banner, True, (175, 235, 255))
            screen.blit(banner_surf, (20, 48))

        if self.inventory_open:
            self._draw_clue_inventory(screen)

        if self.paused_settings_open:
            self.settings_screen.draw(screen)


# ==============================================================================
# [새 성채 탐색 씬 - 화면 끝 통로 이동, 잠긴 문, 비밀 지하실 지원]
# ==============================================================================
class CastleExplorationScene:
    """성채 맵 탐색 씬 - 화면 끝 좌우 통로, 잠긴 문(퍼즐), 비밀 지하실 해금"""

    def __init__(
        self,
        rooms: dict[str, CastleRoomData],
        animator: CharacterAnimator,
        font: pygame.font.Font,
        title_font: pygame.font.Font,
        theme: UITheme,
        sound: SoundHooks,
        settings: GameSettings,
        start_room_id: str = "lobby_a",
        start_x: float = 200.0,
    ):
        self.rooms = rooms
        self.animator = animator
        self.font = font
        self.title_font = title_font
        self.theme = theme
        self.sound = sound
        self.settings = settings

        self.current_room_id = start_room_id
        self.draw_w, self.draw_h = self.animator.get_current_frame().get_size()
        self.x = start_x
        self.y = float(self.current_room.floor_y - self.draw_h)

        self.active_prop: PropData | None = None
        self.dialogue_index: int | None = None
        self.collected_clues: set[str] = set()
        self.status_banner: str = ""
        self.unlocked_rooms: set[str] = set()

        self.clue_catalog: dict[str, ClueData] = dict(DEFAULT_CLUE_CATALOG)
        self.clue_order: list[str] = []
        self.inventory_open: bool = False
        self.selected_clue_idx: int = 0

        self.paused_settings_open: bool = False
        self.settings_screen = SettingsScreen(font, title_font, settings)

    @property
    def current_room(self) -> CastleRoomData:
        return self.rooms[self.current_room_id]

    def _player_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.draw_w, self.draw_h)

    def _find_nearby_door(self, player_rect: pygame.Rect) -> DoorData | None:
        for door in self.current_room.doors:
            if player_rect.colliderect(door.rect):
                return door
        return None

    def _reset_dialogue(self) -> None:
        self.active_prop = None
        self.dialogue_index = None

    def _register_clue(self, clue_id: str, found_at: str = "") -> bool:
        if not clue_id or clue_id in self.collected_clues:
            return False
        self.collected_clues.add(clue_id)
        self.clue_order.append(clue_id)
        if clue_id not in self.clue_catalog:
            self.clue_catalog[clue_id] = ClueData(
                clue_id=clue_id, title=clue_id,
                summary="상세 설명이 아직 등록되지 않은 단서입니다.", found_at=found_at,
            )
        elif found_at and not self.clue_catalog[clue_id].found_at:
            self.clue_catalog[clue_id].found_at = found_at
        self.sound.on_clue_acquired(clue_id)
        return True

    def _unlock_room(self, room_id: str) -> bool:
        if room_id in self.rooms and room_id not in self.unlocked_rooms:
            self.unlocked_rooms.add(room_id)
            return True
        return False

    def apply_puzzle_result(self, result: PuzzleResult) -> None:
        """퍼즐 씬 완료 후 결과 처리 - 단서 획득 및 방 해금"""
        if result.cleared:
            for clue_id in result.unlocked_clues:
                self._register_clue(clue_id, found_at=f"퍼즐 ({result.puzzle_id})")
            # 잠긴 문 해금 (unlocks_door_id가 있는 경우)
            door_id = getattr(result, "unlocks_door_id", None)
            if door_id == "door_office_b":
                self._unlock_room("office_b")
                self.status_banner = "사무실 B가 해금되었습니다!"
            elif door_id == "door_basement":
                self._unlock_room("basement")
                self.status_banner = "비밀 지하실이 해금되었습니다!"
            unlocked_doors = [did for did in getattr(result, "unlocked_doors", [])]
            parts: list[str] = []
            if result.unlocked_clues:
                parts.append(f"획득 단서: {result.unlocked_clues}")
            if unlocked_doors:
                parts.append(f"해금된 문: {unlocked_doors}")
            detail = " | ".join(parts) if parts else "완료"
            self.status_banner = f"퍼즐 해결({result.puzzle_id})! {detail}"
        else:
            self.status_banner = f"퍼즐 미완료({result.puzzle_id})로 탐색 복귀"

    def _try_edge_transition(self, direction: str) -> PuzzleTrigger | None:
        """화면 끝 좌우 통로 이동. 잠긴 경우 퍼즐 트리거 반환, None이면 이동 가능/아무일 없음."""
        room = self.current_room
        target: str | None = None
        trigger: PuzzleTrigger | None = None

        if direction == "left":
            target = room.exit_left
            trigger = room.locked_exits.get("left")
        elif direction == "right":
            target = room.exit_right
            trigger = room.locked_exits.get("right")

        if target is None:
            return None

        if trigger is not None:
            if target in self.unlocked_rooms:
                pass
            elif "clue_secret_room_key" in self.collected_clues and "basement" in target:
                self._unlock_room(target)
            else:
                self.status_banner = f"잠긴 통로: {trigger.title}"
                self.sound.on_puzzle_enter(trigger.puzzle_id)
                return trigger

        target_room = self.rooms.get(target)
        if target_room is not None:
            if direction == "left":
                self.x = float(target_room.world_w - self.draw_w - 40)
            else:
                self.x = 40.0
            self.current_room_id = target
            self.y = float(target_room.floor_y - self.draw_h)
            self.animator.set_state("idle")
            self._reset_dialogue()
            self.sound.on_door_enter()

        return None

    def handle_event(
        self,
        event: pygame.event.Event,
        on_toggle_fullscreen: Callable[[], None],
    ) -> PuzzleTrigger | None:
        if self.paused_settings_open:
            action = self.settings_screen.handle_event(event, on_toggle_fullscreen)
            if action == "resume":
                self.paused_settings_open = False
            return None

        if event.type != pygame.KEYDOWN:
            return None

        if event.key == pygame.K_i and self.dialogue_index is None:
            self.inventory_open = not self.inventory_open
            return None

        if self.inventory_open:
            if event.key == pygame.K_ESCAPE:
                self.inventory_open = False
            elif event.key in (pygame.K_UP, pygame.K_w) and self.clue_order:
                self.selected_clue_idx = (self.selected_clue_idx - 1) % len(self.clue_order)
            elif event.key in (pygame.K_DOWN, pygame.K_s) and self.clue_order:
                self.selected_clue_idx = (self.selected_clue_idx + 1) % len(self.clue_order)
            return None

        player_rect = self._player_rect()
        near_door = self._find_nearby_door(player_rect)

        if event.key in (pygame.K_UP, pygame.K_w) and near_door is not None and self.dialogue_index is None:
            if near_door.locked:
                if near_door.puzzle_trigger is not None:
                    self.animator.set_state("idle")
                    self.sound.on_puzzle_enter(near_door.puzzle_trigger.puzzle_id)
                    self.status_banner = f"잠긴 문: {near_door.locked_label or '해금 필요'}"
                    return near_door.puzzle_trigger
                self.status_banner = "잠겨 있는 문입니다."
                return None

            target_room = self.rooms.get(near_door.target_room_id)
            if target_room is not None:
                if near_door.target_room_id == "basement" and "basement" not in self.unlocked_rooms:
                    if "clue_secret_room_key" in self.collected_clues:
                        self._unlock_room("basement")
                    else:
                        self.status_banner = "비밀 지하실 — 해금된 단서가 필요합니다."
                        return None

                self.current_room_id = near_door.target_room_id
                self.x = max(0.0, min(target_room.world_w - self.draw_w, near_door.spawn_x))
                self.y = float(target_room.floor_y - self.draw_h)
                self.animator.set_state("idle")
                self._reset_dialogue()
                self.sound.on_door_enter()
            return None

        if event.key == pygame.K_e:
            if near_door is not None and near_door.locked:
                self.status_banner = near_door.locked_label or "잠긴 문입니다."
                return None
            return None

        if event.key == pygame.K_ESCAPE:
            if self.dialogue_index is not None:
                self._reset_dialogue()
            else:
                self.animator.set_state("idle")
                self.paused_settings_open = True
                self.settings_screen.selected_idx = 0

        return None

    def update(self, dt: float) -> None:
        if self.paused_settings_open:
            return

        if self.inventory_open:
            self.animator.set_state("idle")
            self.animator.update(dt)
            return

        keys = pygame.key.get_pressed()
        move_x = 0.0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            move_x -= 1.0
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            move_x += 1.0

        if self.dialogue_index is not None:
            move_x = 0.0

        if move_x < 0:
            self.animator.set_state("walk", "left")
        elif move_x > 0:
            self.animator.set_state("walk", "right")
        else:
            self.animator.set_state("idle")

        self.x += move_x * MOVE_SPEED * dt

        room = self.current_room
        if move_x < 0 and self.x <= 0 and room.exit_left:
            self._try_edge_transition("left")
        elif move_x > 0 and self.x + self.draw_w >= room.world_w and room.exit_right:
            self._try_edge_transition("right")

        self.x = max(0.0, min(room.world_w - self.draw_w, self.x))
        self.y = float(room.floor_y - self.draw_h)
        self.animator.update(dt)

    def draw(self, screen: pygame.Surface) -> None:
        room = self.current_room
        player_rect = self._player_rect()
        near_door = self._find_nearby_door(player_rect)

        if room.bg_image is not None:
            screen.blit(room.bg_image, (0, 0))
        else:
            screen.fill(room.bg_color)
        pygame.draw.line(screen, (150, 155, 175), (0, room.floor_y), (WIDTH, room.floor_y), 3)

        for door in room.doors:
            is_near = near_door is not None and near_door.door_id == door.door_id
            fill_color = (118, 96, 128) if door.locked else (245, 245, 250)
            border_color = (255, 195, 110) if (door.locked and is_near) else ((255, 220, 90) if is_near else (120, 125, 140))
            pygame.draw.rect(screen, fill_color, door.rect)
            pygame.draw.rect(screen, border_color, door.rect, 3)

            if is_near and self.dialogue_index is None and not self.inventory_open and not self.paused_settings_open:
                door_prompt = (door.locked_label or "잠긴 문") if door.locked else door.label
                prompt_surf = self.font.render(door_prompt, True, (255, 220, 140) if door.locked else (255, 240, 140))
                px = door.rect.centerx - prompt_surf.get_width() // 2
                py = door.rect.top - 30
                screen.blit(prompt_surf, (px, py))

        if room.exit_left and self.x <= 60:
            hint = self.font.render("← 좌측 통로로 이동", True, (200, 220, 255))
            screen.blit(hint, (20, room.floor_y - 60))
        if room.exit_right and self.x + self.draw_w >= room.world_w - 60:
            hint = self.font.render("우측 통로로 이동 →", True, (200, 220, 255))
            screen.blit(hint, (WIDTH - hint.get_width() - 20, room.floor_y - 60))

        current_sprite = self.animator.get_current_frame()
        screen.blit(current_sprite, (int(self.x), int(self.y)))

        info_text = self.font.render(
            f"{room.name} | 이동: ←/→(A/D) | 통로: 화면 끝 | 문: W/↑ | 단서: I | 설정: ESC | 화면: F11",
            True,
            self.theme.hud_text_color,
        )
        screen.blit(info_text, (20, 20))

        if self.status_banner:
            banner_surf = self.font.render(self.status_banner, True, (175, 235, 255))
            screen.blit(banner_surf, (20, 48))

        if self.inventory_open:
            self._draw_clue_inventory(screen)

        if self.paused_settings_open:
            self.settings_screen.draw(screen)

    def _draw_clue_inventory(self, screen: pygame.Surface) -> None:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 12, 18, 185))
        screen.blit(overlay, (0, 0))
        panel = pygame.Rect(140, 110, WIDTH - 280, HEIGHT - 220)
        pygame.draw.rect(screen, (26, 30, 42), panel)
        pygame.draw.rect(screen, (220, 200, 130), panel, 2)
        header = self.font.render(
            f"수사 단서 목록 ({len(self.clue_order)}개)  |  선택: ↑/↓  |  닫기: I 또는 ESC",
            True,
            (255, 225, 135),
        )
        screen.blit(header, (panel.x + 24, panel.y + 20))
        list_box = pygame.Rect(panel.x + 24, panel.y + 64, 340, panel.height - 92)
        detail_box = pygame.Rect(panel.x + 384, panel.y + 64, panel.width - 408, panel.height - 92)
        pygame.draw.rect(screen, (18, 21, 30), list_box)
        pygame.draw.rect(screen, (95, 105, 130), list_box, 1)
        pygame.draw.rect(screen, (18, 21, 30), detail_box)
        pygame.draw.rect(screen, (95, 105, 130), detail_box, 1)
        if not self.clue_order:
            empty = self.font.render("아직 수집한 단서가 없습니다.", True, (180, 185, 200))
            screen.blit(empty, (list_box.x + 18, list_box.y + 20))
            return
        self.selected_clue_idx = max(0, min(self.selected_clue_idx, len(self.clue_order) - 1))
        for idx, clue_id in enumerate(self.clue_order):
            clue = self.clue_catalog[clue_id]
            row_rect = pygame.Rect(list_box.x + 10, list_box.y + 12 + idx * 42, list_box.width - 20, 36)
            is_selected = idx == self.selected_clue_idx
            if is_selected:
                pygame.draw.rect(screen, (52, 68, 105), row_rect)
                pygame.draw.rect(screen, (255, 225, 135), row_rect, 1)
            label = self.font.render(
                f"{idx + 1}. {clue.title}", True,
                (255, 245, 210) if is_selected else (225, 230, 240),
            )
            screen.blit(label, (row_rect.x + 10, row_rect.y + 8))
        selected_clue = self.clue_catalog[self.clue_order[self.selected_clue_idx]]
        screen.blit(self.font.render(f"단서명: {selected_clue.title}", True, (255, 230, 140)), (detail_box.x + 20, detail_box.y + 20))
        screen.blit(self.font.render(f"ID: {selected_clue.clue_id}", True, (155, 165, 190)), (detail_box.x + 20, detail_box.y + 56))
        screen.blit(self.font.render(f"발견 위치: {selected_clue.found_at or '미기록'}", True, (175, 225, 205)), (detail_box.x + 20, detail_box.y + 92))
        screen.blit(self.font.render(f"내용: {selected_clue.summary}", True, (240, 242, 248)), (detail_box.x + 20, detail_box.y + 136))


# ==============================================================================
# [조원 모듈 조립 지점] - 각 파트가 완성되면 아래 로더/팩토리만 갈아 끼움
# ==============================================================================
@dataclass
class GameAssembly:
    rooms: dict[str, RoomData]
    puzzle_scene: PuzzleSceneProtocol
    theme: UITheme
    sound: SoundHooks


def load_animator(asset_dir: Path = ASSET_DIR) -> CharacterAnimator:
    """[맵/에셋 담당 연결] 캐릭터 스프라이트 시트 로딩"""
    idle_path = asset_dir / "Idle.png"
    walk_path = asset_dir / "Walk.png"
    if not idle_path.exists() or not walk_path.exists():
        raise FileNotFoundError(f"에셋 파일을 찾을 수 없습니다:\n- {idle_path}\n- {walk_path}")

    idle_sheet = pygame.image.load(str(idle_path)).convert_alpha()
    walk_sheet = pygame.image.load(str(walk_path)).convert_alpha()

    walk_frames = slice_strip(walk_sheet, FRAME_W, FRAME_H, SCALE)
    idle_cols = max(1, idle_sheet.get_width() // FRAME_W)
    idle_frame_w = idle_sheet.get_width() // idle_cols if idle_sheet.get_width() % FRAME_W != 0 else FRAME_W
    idle_frames = slice_strip(idle_sheet, idle_frame_w, idle_sheet.get_height(), SCALE)
    return CharacterAnimator(idle_frames, walk_frames)


def assemble_game(font: pygame.font.Font) -> GameAssembly:
    rooms = create_test_rooms()
    puzzle_scene: PuzzleSceneProtocol = DeductionLinkPuzzleScene(font, overlay=True)
    theme = UITheme()
    sound = SoundHooks()

    return GameAssembly(
        rooms=rooms,
        puzzle_scene=puzzle_scene,
        theme=theme,
        sound=sound,
    )


# ==============================================================================
# [메인 진입점] - 타이틀/탐색/퍼즐 씬 전환 및 화면 모드 관리
# ==============================================================================
def main(assembly_builder: Callable[[pygame.font.Font], GameAssembly] = assemble_game) -> None:
    pygame.init()
    settings = GameSettings(fullscreen=START_FULLSCREEN)
    screen = apply_display_mode(settings.fullscreen)
    pygame.display.set_caption("2D Side-View Detective Prototype (1280x720)")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("malgungothic", 20)
    title_font = pygame.font.SysFont("malgungothic", 42, bold=True)

    def toggle_fullscreen() -> None:
        nonlocal screen
        settings.fullscreen = not settings.fullscreen
        screen = apply_display_mode(settings.fullscreen)

    animator = load_animator(ASSET_DIR)
    assembly = assembly_builder(font)

    title_menu = TitleMenuScene(
        font=font,
        title_font=title_font,
        animator=animator,
    )
    prologue = PrologueScene(
        font=font,
        title_font=title_font,
        animator=animator,
        theme=assembly.theme,
        config=PrologueConfig(
            width=WIDTH,
            height=HEIGHT,
            floor_y=DEFAULT_FLOOR_Y,
            frame_w=FRAME_W,
            frame_h=FRAME_H,
            scale=SCALE,
            asset_dir=BASE_DIR / "assets",
        ),
    )

    def create_exploration() -> ExplorationScene:
        animator.set_state("idle", "right")
        return ExplorationScene(
            rooms=assembly.rooms,
            animator=animator,
            font=font,
            title_font=title_font,
            theme=assembly.theme,
            sound=assembly.sound,
            settings=settings,
        )

    def create_castle_exploration() -> CastleExplorationScene:
        """프롤로그 종료 후 연동할 새 성채 맵 탐색 씬 (시작 방: lobby_a)"""
        animator.set_state("idle", "right")
        castle_rooms = create_castle_map_rooms()
        return CastleExplorationScene(
            rooms=castle_rooms,
            animator=animator,
            font=font,
            title_font=title_font,
            theme=assembly.theme,
            sound=assembly.sound,
            settings=settings,
            start_room_id="lobby_a",
            start_x=200.0,
        )

    exploration = create_castle_exploration()
    puzzle_scene = assembly.puzzle_scene
    scene_mode = "title"  # "title" | "prologue" | "exploration" | "puzzle"

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                continue

            if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
                toggle_fullscreen()
                continue

            if scene_mode == "title":
                action = title_menu.handle_event(event)
                if action == "start":
                    prologue.start()
                    scene_mode = "prologue"
                elif action == "quit":
                    running = False

            elif scene_mode == "prologue":
                if prologue.handle_event(event):
                    exploration = create_castle_exploration()
                    scene_mode = "exploration"

            elif scene_mode == "exploration":
                trigger = exploration.handle_event(event, toggle_fullscreen)
                if trigger is not None:
                    puzzle_scene.start(trigger, exploration.collected_clues)
                    scene_mode = "puzzle"

            elif scene_mode == "puzzle":
                result = puzzle_scene.handle_event(event)
                if result is not None:
                    exploration.apply_puzzle_result(result)
                    scene_mode = "exploration"

        if scene_mode == "title":
            title_menu.update(dt)
            title_menu.draw(screen)
        elif scene_mode == "prologue":
            if prologue.update(dt):
                exploration = create_castle_exploration()
                scene_mode = "exploration"
                exploration.draw(screen)
            else:
                prologue.draw(screen)
        elif scene_mode == "exploration":
            exploration.update(dt)
            exploration.draw(screen)
        elif scene_mode == "puzzle":
            if getattr(puzzle_scene, "is_overlay", False):
                exploration.draw(screen)
            puzzle_scene.update(dt)
            puzzle_scene.draw(screen)

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()