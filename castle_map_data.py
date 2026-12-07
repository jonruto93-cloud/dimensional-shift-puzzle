from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import pygame


# ==============================================================================
# [1. 공통 기준 상수] - 기준 해상도(1280x720) 및 바닥선 규격
# ==============================================================================
WIDTH, HEIGHT = 1280, 720
FPS = 60
START_FULLSCREEN = False
DEFAULT_FLOOR_Y = 645
MOVE_SPEED = 280.0
RUN_SPEED = 420.0

FRAME_W = 128
FRAME_H = 128
SCALE = 2.0

_HERE = Path(__file__).resolve().parent
BASE_DIR = _HERE.parent if _HERE.name == "game-test" else _HERE

CHARACTER_DIR = BASE_DIR / "assets" / "characters"
CUSTOM_DETECTIVE_DIR = CHARACTER_DIR / "Detective_Custom"
GANGSTER_CHAR_DIR = CHARACTER_DIR / "Gangsters_1"
MAP_ASSET_DIR = BASE_DIR / "assets" / "map" / "rooms"
UI_ASSET_DIR = BASE_DIR / "assets" / "ui"

LAYER_SPECS: list[tuple[str, float]] = [
    ("Plan_4.png", 0.05),
    ("Plan_3.png", 0.45),
    ("Plan_1.png", 1.00),
    ("Plan_2.png", 1.00),
]


# ==============================================================================
# [2. 퍼즐 모듈 및 단서 연동 데이터 구조]
# ==============================================================================
@dataclass
class PuzzleTrigger:
    puzzle_id: str
    required_clues: list[str] = field(default_factory=list)
    reward_clue_id: str | None = None
    unlocks_door_id: str | None = None
    title: str = "초지능 단서 조합"
    question: str = "수집한 단서들을 연결하여 사건의 진실을 추론하십시오."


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


# ==============================================================================
# [3. 맵 / 문 / 조사 오브젝트 데이터 구조]
# ==============================================================================
@dataclass
class DialogueLine:
    speaker: str  # "prop" | "player" | "npc"
    text: str


@dataclass
class PropData:
    prop_id: str
    rect: pygame.Rect
    lines: list[DialogueLine] = field(default_factory=list)
    prompt: str = "조사하기 [E]"
    clue_id: str | None = None
    puzzle_trigger: PuzzleTrigger | None = None
    label: str = ""
    color: tuple[int, int, int] = (55, 205, 115)
    scroll_style: str | None = None
    interact_anim: str = "inspect"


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
    tint: tuple[int, int, int, int] | None = None


@dataclass
class CastleRoomData(RoomData):
    exit_left: str | None = None
    exit_right: str | None = None
    world_w: int = WIDTH * 2
    locked_exits: dict[str, PuzzleTrigger] = field(default_factory=dict)


# ==============================================================================
# [4. 양피지 UI & 배경 이미지 헬퍼]
# ==============================================================================
def remove_white_bg(surf: pygame.Surface, threshold: int = 242) -> pygame.Surface:
    surf = surf.convert_alpha()
    w, h = surf.get_size()
    for y in range(h):
        for x in range(w):
            r, g, b, a = surf.get_at((x, y))
            if a > 0 and r >= threshold and g >= threshold and b >= threshold:
                surf.set_at((x, y), (r, g, b, 0))
    bbox = surf.get_bounding_rect()
    if bbox.width > 0 and bbox.height > 0:
        return surf.subsurface(bbox).copy()
    return surf


@dataclass
class ScrollUIAssets:
    gold_raw: pygame.Surface | None = None
    parchment_raw: pygame.Surface | None = None

    def get_gold(self, size: tuple[int, int]) -> pygame.Surface | None:
        if self.gold_raw is None:
            return None
        return pygame.transform.smoothscale(self.gold_raw, size)

    def get_parchment(self, size: tuple[int, int]) -> pygame.Surface | None:
        if self.parchment_raw is None:
            return None
        return pygame.transform.smoothscale(self.parchment_raw, size)


def load_scroll_ui_assets(ui_dir: Path = UI_ASSET_DIR) -> ScrollUIAssets:
    assets = ScrollUIAssets()
    gold_path = ui_dir / "scroll_gold.png"
    parch_path = ui_dir / "scroll_parchment.png"

    if gold_path.exists():
        raw1 = pygame.image.load(str(gold_path)).convert_alpha()
        bbox1 = raw1.get_bounding_rect()
        assets.gold_raw = raw1.subsurface(bbox1).copy() if bbox1.width > 0 else raw1

    if parch_path.exists():
        raw2 = pygame.image.load(str(parch_path)).convert_alpha()
        assets.parchment_raw = remove_white_bg(raw2, threshold=245)

    return assets


def load_room_background(
    filename: str,
    target_world_w: int,
    map_dir: Path = MAP_ASSET_DIR,
    allow_tile: bool = True,
) -> pygame.Surface | None:
    path = map_dir / filename
    if not path.exists():
        return None
    try:
        raw = pygame.image.load(str(path)).convert()
        rw, rh = raw.get_size()
        if rh <= 0:
            return None

        # 객실/단독 방(allow_tile=False)은 뒤집기 없이 목표 맵 크기에 맞춰 스케일링
        if not allow_tile:
            return pygame.transform.smoothscale(raw, (max(WIDTH, target_world_w), HEIGHT))

        scaled_w = max(WIDTH, round(rw * (HEIGHT / rh)))
        scaled = pygame.transform.smoothscale(raw, (scaled_w, HEIGHT))

        if target_world_w <= scaled_w:
            return scaled.subsurface((0, 0, min(scaled_w, target_world_w), HEIGHT)).copy()

        canvas = pygame.Surface((target_world_w, HEIGHT)).convert()
        x = 0
        while x < target_world_w:
            draw_w = min(scaled_w, target_world_w - x)
            canvas.blit(scaled.subsurface((0, 0, draw_w, HEIGHT)), (x, 0))
            x += scaled_w
        return canvas
    except (pygame.error, OSError):
        return None


# ==============================================================================
# [5. 캐릭터 스프라이트 시트 로더 & 애니메이터]
# ==============================================================================
def slice_strip(
    sheet: pygame.Surface,
    frame_w: int,
    frame_h: int,
    scale: float = 1.0,
) -> list[pygame.Surface]:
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
    def __init__(self, anim_table: dict[str, tuple[list[pygame.Surface], float]]):
        self.animations: dict[str, dict[str, object]] = {}
        for state_name, (right_frames, duration) in anim_table.items():
            self.animations[state_name] = {
                "right": right_frames,
                "left": build_flipped_frames(right_frames),
                "frame_duration": duration,
            }

        self.state = "idle"
        self.facing = "right"
        self.frame_index = 0
        self.elapsed = 0.0

    def set_state(self, new_state: str, new_facing: str | None = None) -> None:
        if new_facing and new_facing != self.facing:
            self.facing = new_facing
        if new_state not in self.animations:
            new_state = "idle"
        if new_state != self.state:
            self.state = new_state
            self.frame_index = 0
            self.elapsed = 0.0

    def update(self, dt: float) -> None:
        anim = self.animations[self.state]
        frames: list[pygame.Surface] = anim["right"] if self.facing == "right" else anim["left"]  # type: ignore[assignment]
        if len(frames) <= 1:
            self.frame_index = 0
            return
        self.elapsed += dt
        duration: float = anim["frame_duration"]  # type: ignore[assignment]
        while self.elapsed >= duration:
            self.elapsed -= duration
            self.frame_index = (self.frame_index + 1) % len(frames)

    def get_current_frame(self) -> pygame.Surface:
        anim = self.animations[self.state]
        frames: list[pygame.Surface] = anim["right"] if self.facing == "right" else anim["left"]  # type: ignore[assignment]
        return frames[self.frame_index % len(frames)]


def load_character_animator(
    character_name: str = "philip",
    char_dir: Path = CHARACTER_DIR,
    scale: float = SCALE,
) -> CharacterAnimator:
    def load_strip(filename: str) -> list[pygame.Surface]:
        path = char_dir / filename
        if not path.exists():
            return []
        sheet = pygame.image.load(str(path)).convert_alpha()
        sw, sh = sheet.get_size()
        if sh > 0 and sw >= sh and sw % sh == 0:
            fw = sh
        elif sw % FRAME_W == 0:
            fw = FRAME_W
        else:
            cols = max(1, round(sw / max(1, sh)))
            fw = max(1, sw // cols)
        return slice_strip(sheet, fw, sh, scale)

    idle_frames = load_strip(f"{character_name}_idle.png")
    walk_frames = load_strip(f"{character_name}_walk.png")

    if not idle_frames:
        dummy = pygame.Surface((int(FRAME_W * scale), int(FRAME_H * scale)), pygame.SRCALPHA)
        pygame.draw.rect(dummy, (90, 70, 60), (80, 60, 96, 196), border_radius=8)
        idle_frames = [dummy]

    anim_table: dict[str, tuple[list[pygame.Surface], float]] = {
        "idle": (idle_frames, 0.14),
        "walk": (walk_frames or idle_frames, 0.08),
        "run": (walk_frames or idle_frames, 0.06),
        "inspect": (idle_frames, 0.10),
        "deduce": (idle_frames, 0.08),
        "action": (idle_frames, 0.10),
        "hurt": (idle_frames, 0.12),
    }
    return CharacterAnimator(anim_table)


def load_gangsters_animator(
    asset_dir: Path = GANGSTER_CHAR_DIR,
    custom_dir: Path = CUSTOM_DETECTIVE_DIR,
) -> CharacterAnimator:
    def load_sheet_frames(folder: Path, filename: str) -> list[pygame.Surface]:
        path = folder / filename
        if not path.exists():
            return []
        sheet = pygame.image.load(str(path)).convert_alpha()
        cols = max(1, sheet.get_width() // FRAME_W)
        fw = sheet.get_width() // cols if sheet.get_width() % FRAME_W != 0 else FRAME_W
        return slice_strip(sheet, fw, sheet.get_height(), SCALE)

    idle_frames = load_sheet_frames(custom_dir, "Idle.png") or load_sheet_frames(asset_dir, "Idle.png")
    inspect_frames = load_sheet_frames(custom_dir, "Idle_2.png") or load_sheet_frames(asset_dir, "Idle_2.png")
    deduce_frames = load_sheet_frames(custom_dir, "Recharge.png") or load_sheet_frames(asset_dir, "Recharge.png")
    action_frames = load_sheet_frames(custom_dir, "Attack_1.png") or load_sheet_frames(asset_dir, "Attack_1.png")
    walk_frames = (
        load_sheet_frames(custom_dir, "Walk.png")
        or load_sheet_frames(custom_dir, "Walk_Applied.png")
        or load_sheet_frames(asset_dir, "Walk.png")
    )
    run_frames = load_sheet_frames(custom_dir, "Run.png") or walk_frames
    hurt_frames = load_sheet_frames(asset_dir, "Hurt.png")

    if not idle_frames:
        dummy = pygame.Surface((int(FRAME_W * SCALE), int(FRAME_H * SCALE)), pygame.SRCALPHA)
        pygame.draw.rect(dummy, (90, 70, 60), (80, 60, 96, 196), border_radius=8)
        idle_frames = [dummy]

    anim_table: dict[str, tuple[list[pygame.Surface], float]] = {
        "idle": (idle_frames, 0.14),
        "walk": (walk_frames or idle_frames, 0.08),
        "run": (run_frames or walk_frames or idle_frames, 0.06),
        "inspect": (inspect_frames or idle_frames, 0.10),
        "deduce": (deduce_frames or inspect_frames or idle_frames, 0.08),
        "action": (action_frames or inspect_frames or idle_frames, 0.10),
        "hurt": (hurt_frames or idle_frames, 0.12),
    }
    return CharacterAnimator(anim_table)


# ==============================================================================
# [6. 시나리오 기반 단서 카탈로그]
# ==============================================================================
CASTLE_CLUE_CATALOG: dict[str, ClueData] = {
    "clue_test_01": ClueData(
        clue_id="clue_test_01",
        title="독이 묻은 은잔",
        summary="로비 바닥에 떨어진 은잔에서 하녀들이 다루는 희귀 약초 독 성분이 검출되었다.",
        found_at="로비 A (성채 입구)",
    ),
    "clue_cyanide_ledger": ClueData(
        clue_id="clue_cyanide_ledger",
        title="조작된 약품 장부",
        summary="주방 약초 보관 기록과 은잔의 독 성분을 연결해 의도적인 바꿔치기 정황을 확보했다.",
        found_at="초지능 추론 (주방)",
    ),
    "clue_broken_pendant": ClueData(
        clue_id="clue_broken_pendant",
        title="하녀의 깨진 펜던트",
        summary="중앙 홀 카펫 위에서 발견된 펜던트. 피해자에게 원한을 품은 정황이 담겨 있다.",
        found_at="중앙 홀",
    ),
    "clue_secret_room_key": ClueData(
        clue_id="clue_secret_room_key",
        title="비밀 서재 및 지하실 봉인 해제",
        summary="단서들을 연결해 사무실 B와 비밀 지하실로 이어지는 잠금 장치의 단서를 확보했다.",
        found_at="초지능 추론 (사무실 A)",
    ),
    "clue_true_mastermind": ClueData(
        clue_id="clue_true_mastermind",
        title="진짜 흑막의 밀서",
        summary="비밀 지하실에서 발견한 밀서. 하녀는 배후 세력에게 속아 소모품으로 이용당한 것이었다!",
        found_at="비밀 지하실",
    ),
}


# ==============================================================================
# [7. 중세 성채 맵 데이터 생성 함수]
# ==============================================================================
def create_castle_rooms(floor_y: int = DEFAULT_FLOOR_Y) -> dict[str, CastleRoomData]:
    door_w, door_h = 76, 132
    door_y = floor_y - door_h
    prop_w, prop_h = 46, 46
    has_display = pygame.display.get_init() and pygame.display.get_surface() is not None

    def bg(filename: str, world_w: int, allow_tile: bool = True) -> pygame.Surface | None:
        return load_room_background(filename, world_w, allow_tile=allow_tile) if has_display else None

    puzzle_office_b = PuzzleTrigger(
        puzzle_id="puzzle_office_b_locked",
        required_clues=["clue_test_01", "clue_broken_pendant"],
        reward_clue_id="clue_secret_room_key",
        unlocks_door_id="door_office_a_to_office_b",
        title="초지능 추론 : 비밀 서재 봉인 해제",
    )
    puzzle_basement = PuzzleTrigger(
        puzzle_id="puzzle_basement_secret",
        required_clues=["clue_secret_room_key"],
        reward_clue_id=None,
        unlocks_door_id="door_kitchen_to_basement",
        title="초지능 추론 : 비밀 지하실 해독",
    )
    puzzle_kitchen_poison = PuzzleTrigger(
        puzzle_id="puzzle_evidence_poison",
        required_clues=["clue_test_01"],
        reward_clue_id="clue_cyanide_ledger",
        title="초지능 추론 : 독극물 출처 규명",
    )

    return {
        "hall_w": CastleRoomData(
            room_id="hall_w",
            name="서쪽 홀",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("hall_w.png", WIDTH * 2, allow_tile=True),
            exit_right="lobby_a",
            world_w=WIDTH * 2,
            doors=[
                DoorData(
                    door_id="door_hall_w_to_kitchen",
                    rect=pygame.Rect(820, door_y, door_w, door_h),
                    target_room_id="kitchen",
                    spawn_x=1720.0,
                    label="주방으로 이동 [W / ↑]",
                ),
            ],
        ),
        "lobby_a": CastleRoomData(
            room_id="lobby_a",
            name="로비 A (성채 입구)",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("lobby_a.png", WIDTH * 2, allow_tile=True),
            exit_left="hall_w",
            exit_right="lobby_b",
            world_w=WIDTH * 2,
            doors=[
                DoorData(
                    door_id="door_lobby_a_to_office_a",
                    rect=pygame.Rect(1180, door_y, door_w, door_h),
                    target_room_id="office_a",
                    spawn_x=220.0,
                    label="사무실 A로 이동 [W / ↑]",
                ),
            ],
            props=[
                PropData(
                    prop_id="prop_lobby_cup",
                    label="바닥에 떨어진 은잔",
                    rect=pygame.Rect(540, floor_y - prop_h, prop_w, prop_h),
                    prompt="바닥에 떨어진 은잔 조사 [E]",
                    clue_id="clue_test_01",
                    scroll_style="parchment",
                    interact_anim="inspect",
                    lines=[
                        DialogueLine("prop", "붉은 양탄자 위에 쓰러진 은잔에서 기묘한 푸른빛 액체 흔적이 보인다."),
                        DialogueLine("player", "이 냄새는... 하녀들이 다루는 희귀 약초 독이 섞여 있군. 중요한 첫 단서다."),
                    ],
                ),
            ],
        ),
        "lobby_b": CastleRoomData(
            room_id="lobby_b",
            name="로비 B",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("lobby_b.png", WIDTH * 2, allow_tile=True),
            exit_left="lobby_a",
            exit_right="lobby_c",
            world_w=WIDTH * 2,
            doors=[
                DoorData(
                    door_id="door_lobby_b_to_hall_c",
                    rect=pygame.Rect(960, door_y, door_w, door_h),
                    target_room_id="hall_c",
                    spawn_x=240.0,
                    label="중앙 홀로 이동 [W / ↑]",
                ),
            ],
        ),
        "lobby_c": CastleRoomData(
            room_id="lobby_c",
            name="로비 C",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("lobby_c.png", WIDTH * 2, allow_tile=True),
            exit_left="lobby_b",
            exit_right="hall_e1",
            world_w=WIDTH * 2,
        ),
        "hall_e1": CastleRoomData(
            room_id="hall_e1",
            name="동쪽 홀 1",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("hall_e1.png", WIDTH * 2, allow_tile=True),
            exit_left="lobby_c",
            exit_right="hall_e2",
            world_w=WIDTH * 2,
            doors=[
                DoorData(
                    door_id="door_hall_e1_to_office_a",
                    rect=pygame.Rect(880, door_y, door_w, door_h),
                    target_room_id="office_a",
                    spawn_x=220.0,
                    label="사무실 A로 이동 [W / ↑]",
                ),
                DoorData(
                    door_id="door_hall_e1_to_servants",
                    rect=pygame.Rect(1520, door_y, door_w, door_h),
                    target_room_id="servants",
                    spawn_x=220.0,
                    label="하인 구역으로 이동 [W / ↑]",
                ),
            ],
        ),
        "hall_e2": CastleRoomData(
            room_id="hall_e2",
            name="동쪽 홀 2",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("hall_e2.png", WIDTH * 2, allow_tile=True),
            exit_left="hall_e1",
            exit_right="garden_gate",
            world_w=WIDTH * 2,
        ),
        "garden_gate": CastleRoomData(
            room_id="garden_gate",
            name="정원 문 (폭설로 고립됨)",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("garden_gate.png", WIDTH * 2, allow_tile=True),
            exit_left="hall_e2",
            world_w=WIDTH * 2,
            props=[
                PropData(
                    prop_id="prop_frozen_gate",
                    label="폭설에 잠긴 정원 문",
                    rect=pygame.Rect(1560, floor_y - prop_h, prop_w, prop_h),
                    prompt="눈보라가 몰아치는 정원 문 확인 [E]",
                    scroll_style="parchment",
                    interact_anim="action",
                    lines=[
                        DialogueLine("prop", "거대한 철문 너머로 앞이 보이지 않을 정도의 폭설이 휘몰아치고 있다."),
                        DialogueLine("player", "성으로 향하는 다리마저 눈에 파묻혔어. 진범은 아직 이 성 안에 있다."),
                    ],
                ),
            ],
        ),
        "kitchen": CastleRoomData(
            room_id="kitchen",
            name="주방",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("kitchen.png", WIDTH * 2, allow_tile=True),
            world_w=WIDTH * 2,
            doors=[
                DoorData(
                    door_id="door_kitchen_to_basement",
                    rect=pygame.Rect(260, door_y, door_w, door_h),
                    target_room_id="basement",
                    spawn_x=900.0,
                    label="비밀 지하실로 이동 [W / ↑]",
                    locked=True,
                    locked_label="비밀 지하실 — 초지능 해제 필요 [W / ↑]",
                    puzzle_trigger=puzzle_basement,
                ),
                DoorData(
                    door_id="door_kitchen_to_hall_w",
                    rect=pygame.Rect(1980, door_y, door_w, door_h),
                    target_room_id="hall_w",
                    spawn_x=820.0,
                    label="서쪽 홀로 돌아가기 [W / ↑]",
                ),
            ],
            props=[
                PropData(
                    prop_id="prop_kitchen_herbs",
                    label="약초 보관대",
                    rect=pygame.Rect(1080, floor_y - prop_h, prop_w, prop_h),
                    prompt="초지능 추론 : 약초 보관대 조사 [E]",
                    scroll_style="gold",
                    interact_anim="deduce",
                    lines=[
                        DialogueLine("prop", "약품 보관 장부 일부가 불에 그을린 채 찢어져 있다."),
                        DialogueLine("player", "은잔에서 검출된 독 성분의 출처를 초지능으로 역추적해 보자!"),
                    ],
                    puzzle_trigger=puzzle_kitchen_poison,
                ),
            ],
        ),
        "basement": CastleRoomData(
            room_id="basement",
            name="비밀 지하실",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("basement.png", WIDTH, allow_tile=False),
            world_w=WIDTH,
            doors=[
                DoorData(
                    door_id="door_basement_to_kitchen",
                    rect=pygame.Rect(980, door_y, door_w, door_h),
                    target_room_id="kitchen",
                    spawn_x=300.0,
                    label="주방으로 돌아가기 [W / ↑]",
                ),
            ],
            props=[
                PropData(
                    prop_id="prop_basement_letter",
                    label="붉은 인장 서신",
                    rect=pygame.Rect(580, floor_y - prop_h, prop_w, prop_h),
                    prompt="밀봉된 붉은 인장 서신 조사 [E]",
                    clue_id="clue_true_mastermind",
                    scroll_style="parchment",
                    interact_anim="inspect",
                    lines=[
                        DialogueLine("prop", "'하녀의 원한을 부추겨 자작을 제거하고 모든 죄를 뒤집어씌워라.'"),
                        DialogueLine("player", "역시 단순한 원한 살인이 아니었어! 배후 세력의 결정적 증거를 손에 넣었다!"),
                    ],
                ),
            ],
        ),
        "hall_c": CastleRoomData(
            room_id="hall_c",
            name="중앙 홀",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("hall_c.png", WIDTH * 2, allow_tile=True),
            world_w=WIDTH * 2,
            doors=[
                DoorData(
                    door_id="door_hall_c_to_lobby_b",
                    rect=pygame.Rect(220, door_y, door_w, door_h),
                    target_room_id="lobby_b",
                    spawn_x=960.0,
                    label="로비 B로 돌아가기 [W / ↑]",
                ),
                DoorData(
                    door_id="door_hall_c_to_guest_c1",
                    rect=pygame.Rect(680, door_y, door_w, door_h),
                    target_room_id="guest_c1",
                    spawn_x=220.0,
                    label="객실 C1로 이동 [W / ↑]",
                ),
                DoorData(
                    door_id="door_hall_c_to_guest_c2",
                    rect=pygame.Rect(1160, door_y, door_w, door_h),
                    target_room_id="guest_c2",
                    spawn_x=220.0,
                    label="객실 C2로 이동 [W / ↑]",
                ),
                DoorData(
                    door_id="door_hall_c_to_guest_c3",
                    rect=pygame.Rect(1640, door_y, door_w, door_h),
                    target_room_id="guest_c3",
                    spawn_x=220.0,
                    label="객실 C3로 이동 [W / ↑]",
                ),
            ],
            props=[
                PropData(
                    prop_id="prop_hall_c_pendant",
                    label="깨진 은빛 펜던트",
                    rect=pygame.Rect(920, floor_y - prop_h, prop_w, prop_h),
                    prompt="카펫 모서리의 은빛 펜던트 조사 [E]",
                    clue_id="clue_broken_pendant",
                    scroll_style="parchment",
                    interact_anim="inspect",
                    lines=[
                        DialogueLine("prop", "깨진 은빛 펜던트 안쪽에 하녀의 가족 초상화와 원망 섞인 글귀가 남아 있다."),
                        DialogueLine("player", "너무 노골적으로 떨어져 있군... 마치 누군가 일부러 남긴 단서 같아."),
                    ],
                ),
            ],
        ),
        "guest_c1": CastleRoomData(
            room_id="guest_c1",
            name="객실 C1",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("guest_c1.png", WIDTH, allow_tile=False),
            world_w=WIDTH,
            doors=[
                DoorData(
                    door_id="door_c1_to_hall_c",
                    rect=pygame.Rect(220, door_y, door_w, door_h),
                    target_room_id="hall_c",
                    spawn_x=680.0,
                    label="중앙 홀로 돌아가기 [W / ↑]",
                ),
            ],
        ),
        "guest_c2": CastleRoomData(
            room_id="guest_c2",
            name="객실 C2",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("guest_c2.png", WIDTH, allow_tile=False),
            world_w=WIDTH,
            doors=[
                DoorData(
                    door_id="door_c2_to_hall_c",
                    rect=pygame.Rect(220, door_y, door_w, door_h),
                    target_room_id="hall_c",
                    spawn_x=1160.0,
                    label="중앙 홀로 돌아가기 [W / ↑]",
                ),
            ],
        ),
        "guest_c3": CastleRoomData(
            room_id="guest_c3",
            name="객실 C3",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("guest_c3.png", WIDTH, allow_tile=False),
            world_w=WIDTH,
            doors=[
                DoorData(
                    door_id="door_c3_to_hall_c",
                    rect=pygame.Rect(220, door_y, door_w, door_h),
                    target_room_id="hall_c",
                    spawn_x=1640.0,
                    label="중앙 홀로 돌아가기 [W / ↑]",
                ),
            ],
        ),
        "office_a": CastleRoomData(
            room_id="office_a",
            name="사무실 A",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("office_a.png", WIDTH * 2, allow_tile=True),
            world_w=WIDTH * 2,
            doors=[
                DoorData(
                    door_id="door_office_a_to_lobby_a",
                    rect=pygame.Rect(220, door_y, door_w, door_h),
                    target_room_id="lobby_a",
                    spawn_x=1180.0,
                    label="로비 A로 돌아가기 [W / ↑]",
                ),
                DoorData(
                    door_id="door_office_a_to_guest_blue",
                    rect=pygame.Rect(580, door_y, door_w, door_h),
                    target_room_id="guest_room_blue",
                    spawn_x=220.0,
                    label="객실 (파랑)로 이동 [W / ↑]",
                ),
                DoorData(
                    door_id="door_office_a_to_guest_green",
                    rect=pygame.Rect(960, door_y, door_w, door_h),
                    target_room_id="guest_room_green",
                    spawn_x=220.0,
                    label="객실 (초록)로 이동 [W / ↑]",
                ),
                DoorData(
                    door_id="door_office_a_to_guest_red",
                    rect=pygame.Rect(1340, door_y, door_w, door_h),
                    target_room_id="guest_room_red",
                    spawn_x=220.0,
                    label="객실 (빨강)로 이동 [W / ↑]",
                ),
                DoorData(
                    door_id="door_office_a_to_office_b",
                    rect=pygame.Rect(1780, door_y, door_w, door_h),
                    target_room_id="office_b",
                    spawn_x=220.0,
                    label="사무실 B로 이동 [W / ↑]",
                    locked=True,
                    locked_label="사무실 B — 초지능 해제 필요 [W / ↑]",
                    puzzle_trigger=puzzle_office_b,
                ),
            ],
        ),
        "office_b": CastleRoomData(
            room_id="office_b",
            name="사무실 B (비밀 서재)",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("office_b.png", WIDTH, allow_tile=False),
            world_w=WIDTH,
            doors=[
                DoorData(
                    door_id="door_office_b_to_office_a",
                    rect=pygame.Rect(220, door_y, door_w, door_h),
                    target_room_id="office_a",
                    spawn_x=1780.0,
                    label="사무실 A로 돌아가기 [W / ↑]",
                ),
            ],
        ),
        "office_a_open": CastleRoomData(
            room_id="office_a_open",
            name="사무실 A (해제됨)",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("office_a_open.png", WIDTH * 2, allow_tile=True),
            world_w=WIDTH * 2,
        ),
        "servants": CastleRoomData(
            room_id="servants",
            name="하인 구역",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("servants.png", WIDTH * 2, allow_tile=True),
            world_w=WIDTH * 2,
            doors=[
                DoorData(
                    door_id="door_servants_to_hall_e1",
                    rect=pygame.Rect(220, door_y, door_w, door_h),
                    target_room_id="hall_e1",
                    spawn_x=1520.0,
                    label="동쪽 홀 1로 돌아가기 [W / ↑]",
                ),
            ],
        ),
        "guest_room_blue": CastleRoomData(
            room_id="guest_room_blue",
            name="객실 (파랑)",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("guest_room_blue.png", WIDTH, allow_tile=False),
            world_w=WIDTH,
            doors=[
                DoorData(
                    door_id="door_blue_to_office_a",
                    rect=pygame.Rect(220, door_y, door_w, door_h),
                    target_room_id="office_a",
                    spawn_x=580.0,
                    label="사무실 A로 돌아가기 [W / ↑]",
                ),
            ],
        ),
        "guest_room_green": CastleRoomData(
            room_id="guest_room_green",
            name="객실 (초록)",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("guest_room_green.png", WIDTH, allow_tile=False),
            world_w=WIDTH,
            doors=[
                DoorData(
                    door_id="door_green_to_office_a",
                    rect=pygame.Rect(220, door_y, door_w, door_h),
                    target_room_id="office_a",
                    spawn_x=960.0,
                    label="사무실 A로 돌아가기 [W / ↑]",
                ),
            ],
        ),
        "guest_room_red": CastleRoomData(
            room_id="guest_room_red",
            name="객실 (빨강)",
            bg_color=(28, 26, 32),
            floor_y=floor_y,
            bg_image=bg("guest_room_red.png", WIDTH, allow_tile=False),
            world_w=WIDTH,
            doors=[
                DoorData(
                    door_id="door_red_to_office_a",
                    rect=pygame.Rect(220, door_y, door_w, door_h),
                    target_room_id="office_a",
                    spawn_x=1340.0,
                    label="사무실 A로 돌아가기 [W / ↑]",
                ),
            ],
        ),
    }