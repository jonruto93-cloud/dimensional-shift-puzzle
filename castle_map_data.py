from __future__ import annotations

from dataclasses import dataclass, field
import math
from pathlib import Path
import random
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
# [AI: Claude] 시작 - 김병준: 에셋 경로/데이터 필드 (PROP_ASSET_DIR, CLUE_ASSET_DIR)
# 맵에 놓이는 조사 오브젝트 아이콘(픽셀 아트) / 단서함에 뜨는 상세 그림
PROP_ASSET_DIR = BASE_DIR / "assets" / "map" / "props"
CLUE_ASSET_DIR = BASE_DIR / "assets" / "ui" / "clues"
# [AI] 끝

LAYER_SPECS: list[tuple[str, float]] = [
    ("Plan_4.png", 0.05),
    ("Plan_3.png", 0.45),
    ("Plan_1.png", 1.00),
    ("Plan_2.png", 1.00),
]

# 계단/단상 등 특정 구역에서 캐릭터가 올라가지 못하도록 막는 이동 X 범위 (min_x, max_x)
# hall_x 오른쪽 끝(1004.0)까지 걸어가서 hall_e1으로 넘어갈 수 있도록 1020.0까지 허용
ROOM_WALK_BOUNDS: dict[str, tuple[float, float]] = {
    "hall_x": (24.0, 1020.0),
}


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
    # [AI: Claude] 시작 - 김병준: 단서함 상세 칸의 설명 글 아래에 띄울 그림 (assets/ui/clues/ 안의 파일 이름)
    image_file: str = ""
    # [AI] 끝


# ==============================================================================
# [3. 맵 / 문 / 조사 오브젝트 / NPC 데이터 구조]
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
    # [AI: Claude] 시작 - 김병준: 조사 오브젝트 아이콘·외곽선 필드
    # 아이콘이 있으면 초록 상자 대신 이 그림을 바닥(rect 아래쪽 중앙)에 놓는다.
    icon: pygame.Surface | None = None
    icon_outline: pygame.Surface | None = None
    # [AI] 끝
    # 배경 그림에 이미 그려져 있는 물건이면 False. 아무것도 그리지 않고 안내 문구만 뜬다.
    visible: bool = True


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
    # 배경 그림에 그려진 문 위에 트리거를 올려 두므로 기본값은 "상자를 그리지 않음"이다.
    # 트리거 범위를 눈으로 확인하고 싶을 때만 True로 바꾸면 된다.
    # [AI: Claude] 시작 - 김병준: door.visible 조건부 문 상자 그리기용 필드
    visible: bool = False
    # [AI] 끝


@dataclass
class NpcData:
    npc_id: str
    name: str
    x: float
    facing: str = "left"  # "left" | "right"
    character_name: str = "maid_extra"
    prompt: str = "대화하기 [E]"
    lines: list[DialogueLine] = field(default_factory=list)
    animator: CharacterAnimator | None = None
    scale: float = SCALE
    anim_state: str = "idle"
    visible: bool = True


@dataclass
class RoomData:
    room_id: str
    name: str
    bg_color: tuple[int, int, int]
    floor_y: int = DEFAULT_FLOOR_Y
    doors: list[DoorData] = field(default_factory=list)
    props: list[PropData] = field(default_factory=list)
    npcs: list[NpcData] = field(default_factory=list)
    bg_image: pygame.Surface | None = None
    tint: tuple[int, int, int, int] | None = None
    # 눈 파티클을 뿌릴 창문(유리) 영역
    windows: list[pygame.Rect] = field(default_factory=list)
    outdoor: bool = False
    # 계단/단상처럼 x 위치에 따라 바닥 높이가 달라지는 방의 높이 제어점 [(x, y), ...]
    floor_profile: list[tuple[float, float]] = field(default_factory=list)

    def floor_y_at(self, foot_x: float) -> float:
        """캐릭터 발 중앙 X좌표(foot_x)에 해당하는 자연스러운 바닥 Y좌표를 반환한다."""
        if not self.floor_profile:
            return float(self.floor_y)
        pts = self.floor_profile
        if foot_x <= pts[0][0]:
            return float(pts[0][1])
        if foot_x >= pts[-1][0]:
            return float(pts[-1][1])
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            if x0 <= foot_x <= x1:
                span = x1 - x0
                if span <= 1e-6:
                    return float(y1)
                t = (foot_x - x0) / span
                return float(y0 + (y1 - y0) * t)
        return float(self.floor_y)


@dataclass
class CastleRoomData(RoomData):
    exit_left: str | None = None
    exit_right: str | None = None
    world_w: int = WIDTH
    locked_exits: dict[str, PuzzleTrigger] = field(default_factory=dict)


def get_room_floor_y(room: RoomData, player_x: float, sprite_w: float = FRAME_W * SCALE) -> float:
    """플레이어 스프라이트 좌측 x 기준 발 중앙 X를 계산해 현재 바닥 Y를 구한다."""
    return room.floor_y_at(player_x + sprite_w * 0.5)


# ==============================================================================
# [4. 양피지 UI & 배경 이미지 헬퍼]
# ==============================================================================
# [AI: Claude] 시작 - 김병준: 양피지 UI·방 배경·오브젝트 아이콘·단서 이미지 로더 및 블리저드 효과
# [AI: Claude] 시작 - 김병준: UI 에셋 로딩·투명화 필터(remove_white_bg) 및 설산/단서 이미지 프로세서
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


def load_prop_icon(
    filename: str,
    height: int | None = None,
    width: int | None = None,
    prop_dir: Path = PROP_ASSET_DIR,
) -> pygame.Surface | None:
    path = prop_dir / filename
    if not path.exists():
        return None
    try:
        raw = pygame.image.load(str(path)).convert_alpha()
        bbox = raw.get_bounding_rect()
        if bbox.width > 0 and bbox.height > 0:
            raw = raw.subsurface(bbox).copy()
        rw, rh = raw.get_size()
        if rw <= 0 or rh <= 0:
            return None
        if height is not None:
            target = (max(1, round(rw * height / rh)), height)
        elif width is not None:
            target = (width, max(1, round(rh * width / rw)))
        else:
            return raw
        return pygame.transform.scale(raw, target)
    except (pygame.error, OSError):
        return None


def make_icon_outline(
    icon: pygame.Surface | None,
    color: tuple[int, int, int] = (255, 232, 150),
    pad: int = 3,
) -> pygame.Surface | None:
    if icon is None:
        return None
    try:
        mask = pygame.mask.from_surface(icon)
        silhouette = mask.to_surface(setcolor=(*color, 255), unsetcolor=(0, 0, 0, 0))
    except (pygame.error, AttributeError):
        return None
    w, h = icon.get_size()
    out = pygame.Surface((w + pad * 2, h + pad * 2), pygame.SRCALPHA)
    for dx, dy in ((-pad, 0), (pad, 0), (0, -pad), (0, pad),
                   (-pad, -pad), (pad, -pad), (-pad, pad), (pad, pad)):
        out.blit(silhouette, (pad + dx, pad + dy))
    out.set_alpha(150)
    return out


def apply_blizzard_look(bg: pygame.Surface) -> pygame.Surface:
    w, h = bg.get_size()
    if w <= 0 or h <= 0:
        return bg
    try:
        out = bg.copy()
        small = pygame.transform.smoothscale(
            bg, (max(1, w // BLIZZARD_BLUR), max(1, h // BLIZZARD_BLUR))
        )
        blurred = pygame.transform.smoothscale(small, (w, h)).convert_alpha()
        mask = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(h):
            t = y / max(1, h - 1)
            a = int(BLIZZARD_BLUR_TOP + (BLIZZARD_BLUR_BOTTOM - BLIZZARD_BLUR_TOP) * t)
            mask.fill((255, 255, 255, max(0, min(255, a))), (0, y, w, 1))
        blurred.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        out.blit(blurred, (0, 0))

        haze = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(h):
            t = y / max(1, h - 1)
            a = int(BLIZZARD_HAZE_TOP + (BLIZZARD_HAZE_BOTTOM - BLIZZARD_HAZE_TOP) * t)
            haze.fill((*BLIZZARD_HAZE_COLOR, max(0, min(255, a))), (0, y, w, 1))
        out.blit(haze, (0, 0))
        return out
    except pygame.error:
        return bg


def load_clue_image(
    filename: str,
    max_size: tuple[int, int] = (260, 190),
    clue_dir: Path = CLUE_ASSET_DIR,
) -> pygame.Surface | None:
    if not filename:
        return None
    path = clue_dir / filename
    if not path.exists():
        return None
    try:
        raw = pygame.image.load(str(path)).convert_alpha()
        bbox = raw.get_bounding_rect()
        if bbox.width > 0 and bbox.height > 0:
            raw = raw.subsurface(bbox).copy()
        rw, rh = raw.get_size()
        if rw <= 0 or rh <= 0:
            return None
        ratio = min(max_size[0] / rw, max_size[1] / rh)
        return pygame.transform.smoothscale(raw, (max(1, round(rw * ratio)), max(1, round(rh * ratio))))
    except (pygame.error, OSError):
        return None


# ==============================================================================
# [AI] 끝
# [5. 캐릭터 스프라이트 시트 로더 & 애니메이터]
# ==============================================================================
# [AI: Claude] 시작 - 김병준: CharacterAnimator, load_character_animator - NPC/몬스터 스프라이트 시트 및 애니메이터 모듈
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


def load_maid_extra_frames(
    path: Path,
    cols: int = 10,
    scale: float = SCALE,
) -> list[pygame.Surface]:
    """Maid_extra_idle.png 같은 가로 시트를 균등 분할하고, 전 프레임 공통 영역으로 크롭한 뒤
    nearest 방식(transform.scale)으로 확대한다. (도트 보존 + 프레임 간 위치 유지)
    """
    if not path.exists():
        return []
    sheet = pygame.image.load(str(path)).convert_alpha()
    sw, sh = sheet.get_size()
    fw = max(1, sw // max(1, cols))

    cells: list[pygame.Surface] = []
    union: pygame.Rect | None = None
    for i in range(cols):
        x = i * fw
        if x + fw > sw:
            break
        cell = sheet.subsurface(pygame.Rect(x, 0, fw, sh)).copy()
        cells.append(cell)
        bbox = cell.get_bounding_rect()
        if bbox.width > 0 and bbox.height > 0:
            union = bbox.copy() if union is None else union.union(bbox)

    if not cells or union is None:
        return []

    frames: list[pygame.Surface] = []
    for cell in cells:
        crop = cell.subsurface(union).copy()
        new_size = (
            max(1, round(crop.get_width() * scale)),
            max(1, round(crop.get_height() * scale)),
        )
        frames.append(pygame.transform.scale(crop, new_size))
    return frames


def load_male_servant_frames(
    path: Path,
    scale: float = SCALE,
) -> list[pygame.Surface]:
    """male_servant_idle.png 시트를 불러와 프레임 단위로 분할·크롭한다."""
    if not path.exists():
        return []
    sheet = pygame.image.load(str(path)).convert_alpha()
    sw, sh = sheet.get_size()
    if sw <= 0 or sh <= 0:
        return []

    if sw >= sh and sw % sh == 0:
        fw = sh
    elif sw % FRAME_W == 0 and (sw // FRAME_W) >= 2:
        fw = FRAME_W
    else:
        ratio = sw / max(1, sh)
        cols = max(1, round(ratio))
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
        return []

    frames: list[pygame.Surface] = []
    for cell in raw_cells:
        crop = cell.subsurface(union).copy()
        new_size = (
            max(1, round(crop.get_width() * scale)),
            max(1, round(crop.get_height() * scale)),
        )
        frames.append(pygame.transform.scale(crop, new_size))
    return frames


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
# [6. 창문 눈 파티클 효과] - 김병준 (Claude)
# ==============================================================================
# [AI: Claude] 시작 - 김병준: 창문 눈 파티클 효과 (WINDOW_SNOW, WindowSnow, create_window_snow, 블리저드 상수)
# [AI] 끝
WINDOW_SNOW: dict[str, list[tuple[int, int, int, int]]] = {
    "lobby_a": [(512, 128, 678, 452)],
    "lobby_b": [(518, 200, 588, 458), (606, 200, 678, 458)],
    "hall_e1": [(338, 150, 484, 470)],
    "guest_c2": [(350, 158, 478, 420)],
    "guest_room_blue": [(522, 156, 670, 422)],
    "guest_room_green": [(522, 156, 670, 422)],
    "guest_room_red": [(386, 156, 528, 422)],
    "kitchen": [(780, 105, 892, 214)],
    "servants": [(780, 105, 890, 214)],
    "office_b": [(452, 190, 616, 458)],
    "basement": [(852, 262, 906, 318), (1196, 258, 1250, 318)],
    "garden_gate": [(0, 0, 1280, 700)],
}

OUTDOOR_SNOW_ROOMS: set[str] = {"garden_gate"}
GATE_FLOOR_Y = 672

BLIZZARD_DENSITY = 0.00200
BLIZZARD_MAX_FLAKES = 1100
BLIZZARD_WIND = -165.0
BLIZZARD_BLUR = 5
BLIZZARD_BLUR_TOP = 0
BLIZZARD_BLUR_BOTTOM = 0
BLIZZARD_HAZE_TOP = 40
BLIZZARD_HAZE_BOTTOM = 0
BLIZZARD_HAZE_COLOR = (150, 172, 208)


class WindowSnow:
    """창문 유리 안쪽에서만 흩날리는 눈 파티클 레이어."""
    # [AI] 끝

    # [AI: Claude] 시작 - 김병준: WindowSnow 메서드 및 create_window_snow()
    def __init__(
        self,
        rects: list[pygame.Rect],
        seed: int = 0,
        glow: bool = True,
        density: float = 0.00045,
        max_per_window: int = 170,
        wind: float = -14.0,
        blizzard: bool = False,
    ):
        self.rects: list[pygame.Rect] = [pygame.Rect(r) for r in rects]
        self.glow = glow
        self.wind = wind
        self.blizzard = blizzard
        self.elapsed = 0.0
        self._sprites: dict[tuple, pygame.Surface] = {}

        rng = random.Random(seed)
        self._rng = rng
        self.flakes: list[list[list[float]]] = []
        self.layers: list[pygame.Surface] = []

        for rect in self.rects:
            count = max(8, min(max_per_window, int(rect.width * rect.height * density)))
            group: list[list[float]] = []
            for _ in range(count):
                depth = rng.random()
                if blizzard:
                    speed = 150.0 + 340.0 * depth
                    swing = rng.uniform(10.0, 34.0)
                    size = 1 if depth < 0.40 else (2 if depth < 0.72 else (3 if depth < 0.92 else (5 if depth < 0.985 else 9)))
                    alpha = rng.randint(60, 115) if depth < 0.40 else rng.randint(135, 240)
                else:
                    speed = 28.0 + 70.0 * depth
                    swing = rng.uniform(6.0, 20.0)
                    size = 1 if depth < 0.45 else (2 if depth < 0.85 else 3)
                    alpha = rng.randint(120, 225)
                group.append(
                    [
                        rng.uniform(0.0, float(rect.width)),
                        rng.uniform(0.0, float(rect.height)),
                        speed,
                        swing,
                        rng.uniform(0.8, 2.1),
                        rng.uniform(0.0, math.tau),
                        size,
                        alpha,
                    ]
                )
            self.flakes.append(group)
            self.layers.append(None if blizzard else pygame.Surface(rect.size, pygame.SRCALPHA))

    def _sprite(self, size: int, alpha: int) -> pygame.Surface:
        step = max(1, alpha // 26)
        key = (size, step)
        surf = self._sprites.get(key)
        if surf is None:
            col = (240, 248, 255, min(255, step * 26 + 13))
            if size >= 3:
                surf = pygame.Surface((size, size), pygame.SRCALPHA)
                r = size / 2.0
                pygame.draw.circle(surf, (*col[:3], max(30, col[3] // 3)), (r, r), r)
                pygame.draw.circle(surf, col, (r, r), max(1.0, r - 1.0))
            else:
                surf = pygame.Surface((size, size), pygame.SRCALPHA)
                surf.fill(col)
            self._sprites[key] = surf
        return surf

    def update(self, dt: float) -> None:
        self.elapsed += dt
        for rect, group in zip(self.rects, self.flakes):
            for f in group:
                f[1] += f[2] * dt
                f[0] += (math.sin(self.elapsed * f[4] + f[5]) * f[3] + self.wind) * dt
                if f[1] > rect.height:
                    f[1] = -2.0
                    f[0] = self._rng.uniform(0.0, float(rect.width))
                if f[0] < -3.0:
                    f[0] += rect.width + 6.0
                elif f[0] > rect.width + 3.0:
                    f[0] -= rect.width + 6.0

    def draw(self, screen: pygame.Surface, cam_x: int = 0, depth: str = "all") -> None:
        for rect, group, layer in zip(self.rects, self.flakes, self.layers):
            screen_x = rect.x - cam_x
            if screen_x > WIDTH or screen_x + rect.width < 0:
                continue

            if self.blizzard:
                for f in group:
                    size = int(f[6])
                    if depth == "far" and size >= 4:
                        continue
                    if depth == "near" and size < 4:
                        continue
                    screen.blit(
                        self._sprite(size, int(f[7])),
                        (screen_x + int(f[0]), rect.y + int(f[1])),
                    )
                continue

            if depth == "near":
                continue
            layer.fill((0, 0, 0, 0))
            if self.glow:
                layer.fill((198, 220, 255, 20))
            for f in group:
                size = int(f[6])
                pygame.draw.rect(
                    layer,
                    (240, 248, 255, int(f[7])),
                    (int(f[0]), int(f[1]), size, size),
                )
            screen.blit(layer, (screen_x, rect.y))


def create_window_snow(room: RoomData) -> WindowSnow | None:
    if not room.windows:
        return None
    seed = sum(ord(ch) for ch in room.room_id)
    if room.outdoor:
        return WindowSnow(
            room.windows,
            seed=seed,
            glow=False,
            density=BLIZZARD_DENSITY,
            max_per_window=BLIZZARD_MAX_FLAKES,
            wind=BLIZZARD_WIND,
            blizzard=True,
        )
    return WindowSnow(room.windows, seed=seed, glow=True)
# [AI] 끝


# ==============================================================================
# [7. 시나리오 기반 단서 카탈로그]
# ==============================================================================
CASTLE_CLUE_CATALOG: dict[str, ClueData] = {}


# ==============================================================================
# [8. 배경 그림 속 문 위치] - (x0, y0, x1, y1), 1280x720 기준 - 김병준 (Claude)
# ==============================================================================
# [AI: Claude] 시작 - 김병준: 배경 그림 속 문 위치 좌표 (DOOR_RECTS) 및 garden_gate, DoorData rect/spawn_x
DOOR_RECTS: dict[str, tuple[int, int, int, int]] = {
    "door_lobby_a_to_garden": (40, 120, 252, 648),
    "door_lobby_b_storage": (85, 250, 232, 648),
    "door_lobby_c_to_servants": (504, 212, 688, 648),
    "door_hall_w_to_kitchen": (150, 215, 385, 648),
    "door_hall_x_to_hall_y": (885, 420, 1250, 655),
    "door_hall_y_to_hall_x": (0, 420, 306, 655),
    "door_hall_e1_to_office_a": (848, 205, 1060, 648),
    "door_hall_e2_to_guest_c1": (364, 215, 508, 648),
    "door_guest_c1_to_blue": (850, 208, 1058, 648),
    "door_guest_c2_to_green": (850, 208, 1058, 648),
    "door_guest_c3_to_red": (382, 208, 590, 648),
    "door_blue_to_guest_c1": (42, 208, 248, 648),
    "door_green_to_guest_c2": (42, 208, 248, 648),
    "door_red_to_guest_c3": (42, 208, 248, 648),
    "door_kitchen_to_hall_w": (1148, 398, 1280, 648),
    "door_kitchen_to_basement": (18, 452, 228, 648),
    "door_basement_to_kitchen": (112, 428, 335, 648),
    "door_servants_to_lobby_c": (35, 200, 208, 648),
    "door_office_a_to_hall_e1": (28, 180, 296, 648),
    "door_office_a_to_office_b": (360, 160, 626, 648),
    "door_office_b_to_office_a": (0, 240, 150, 648),
    "door_garden_to_lobby_a": (706, 318, 932, 672),
}
# [AI] 끝


def door_rect(door_id: str) -> pygame.Rect:
    x0, y0, x1, y1 = DOOR_RECTS[door_id]
    return pygame.Rect(x0, y0, x1 - x0, y1 - y0)


def spawn_at(center_x: float) -> float:
    """배경 그림의 가로 위치(center_x)에 캐릭터가 서도록 하는 시작 x."""
    draw_w = FRAME_W * SCALE
    return max(0.0, min(float(WIDTH - draw_w), center_x - draw_w / 2.0))


# ==============================================================================
# [9. 중세 성채 맵 데이터 생성 함수]
# ==============================================================================
# [AI: Claude] 시작 - 김병준: create_castle_rooms() - 성 내부 룸 데이터/배경 에셋/문 좌표/조사 오브젝트/NPC 배치 구성
def create_castle_rooms(floor_y: int = DEFAULT_FLOOR_Y) -> dict[str, CastleRoomData]:
    has_display = pygame.display.get_init() and pygame.display.get_surface() is not None

    def bg(filename: str) -> pygame.Surface | None:
        return load_room_background(filename, WIDTH, allow_tile=False) if has_display else None

    maid_frames: list[pygame.Surface] = []
    male_servant_frames: list[pygame.Surface] = []
    noble_female_1_frames: list[pygame.Surface] = []
    noble_female_2_frames: list[pygame.Surface] = []
    noble_male_1_frames: list[pygame.Surface] = []
    noble_male_2_frames: list[pygame.Surface] = []

    if has_display:
        maid_frames = load_maid_extra_frames(
            CHARACTER_DIR / "Maid_extra_idle.png",
            cols=10,
            scale=SCALE,
        )
        male_servant_frames = load_male_servant_frames(
            CHARACTER_DIR / "male_servant_idle.png",
            scale=SCALE,
        )
        noble_female_1_frames = load_maid_extra_frames(
            CHARACTER_DIR / "Noble_female_extra_idle.png",
            cols=10,
            scale=SCALE,
        )
        noble_female_2_frames = load_maid_extra_frames(
            CHARACTER_DIR / "Noble_female_extra_2_idle.png",
            cols=10,
            scale=SCALE,
        )
        noble_male_1_frames = load_maid_extra_frames(
            CHARACTER_DIR / "Noble_male_extra_idle.png",
            cols=10,
            scale=SCALE,
        )
        noble_male_2_frames = load_maid_extra_frames(
            CHARACTER_DIR / "Noble_male_extra_2_idle.png",
            cols=10,
            scale=SCALE,
        )

    def make_maid(
        npc_id: str,
        x: float,
        facing: str = "left",
        lines: list[DialogueLine] | None = None,
        name: str = "하녀",
    ) -> NpcData:
        anim = None
        if has_display and maid_frames:
            anim = CharacterAnimator({"idle": (maid_frames, 0.14)})
            anim.set_state("idle", facing)
        return NpcData(
            npc_id=npc_id,
            name=name,
            x=x,
            facing=facing,
            character_name="maid_extra",
            lines=lines or [],
            animator=anim,
        )

    def make_male_servant(
        npc_id: str,
        x: float,
        facing: str = "left",
        lines: list[DialogueLine] | None = None,
        name: str = "하인",
    ) -> NpcData:
        anim = None
        if has_display and male_servant_frames:
            anim = CharacterAnimator({"idle": (male_servant_frames, 0.14)})
            anim.set_state("idle", facing)
        return NpcData(
            npc_id=npc_id,
            name=name,
            x=x,
            facing=facing,
            character_name="male_servant",
            lines=lines or [],
            animator=anim,
        )

    def make_noble_extra(
        npc_id: str,
        frames: list[pygame.Surface],
        character_name: str,
        x: float,
        facing: str = "left",
        lines: list[DialogueLine] | None = None,
        name: str = "귀족",
    ) -> NpcData:
        anim = None
        if has_display and frames:
            anim = CharacterAnimator({"idle": (frames, 0.14)})
            anim.set_state("idle", facing)
        return NpcData(
            npc_id=npc_id,
            name=name,
            x=x,
            facing=facing,
            character_name=character_name,
            lines=lines or [],
            animator=anim,
        )

    def windows_of(room_id: str) -> list[pygame.Rect]:
        return [
            pygame.Rect(x0, y0, x1 - x0, y1 - y0)
            for x0, y0, x1, y1 in WINDOW_SNOW.get(room_id, [])
        ]

    def room(room_id: str, name: str, **kwargs) -> CastleRoomData:
        outdoor = room_id in OUTDOOR_SNOW_ROOMS
        background = bg(f"{room_id}.png")
        if outdoor and background is not None:
            background = apply_blizzard_look(background)
        return CastleRoomData(
            room_id=room_id,
            name=name,
            bg_color=(28, 26, 32),
            floor_y=kwargs.pop("floor_y", floor_y),
            bg_image=background,
            world_w=WIDTH,
            windows=windows_of(room_id),
            outdoor=outdoor,
            props=[],
            **kwargs,
        )

    return {
        "lobby_a": room(
            "lobby_a",
            "로비 A (성채 입구)",
            exit_right="lobby_b",
            doors=[
                DoorData(
                    door_id="door_lobby_a_to_garden",
                    rect=door_rect("door_lobby_a_to_garden"),
                    target_room_id="garden_gate",
                    spawn_x=spawn_at(819.0),
                    label="성 밖(정원 문)으로 나가기 [W / ↑]",
                ),
            ],
        ),
        "lobby_b": room(
            "lobby_b",
            "로비 B",
            exit_left="lobby_a",
            exit_right="lobby_c",
            npcs=[
                make_male_servant(
                    "servant_lobby_b",
                    x=710.0,
                    facing="right",
                    lines=[
                        DialogueLine("npc", "'현관 빗장을 점검해 두었습니다.'"),
                    ],
                ),
                make_maid(
                    "maid_lobby_b",
                    x=840.0,
                    facing="left",
                    lines=[
                        DialogueLine("npc", "'눈보라가 거세서 손님분들 외출이 모두 막혔습니다.'"),
                    ],
                ),
            ],
            doors=[
                DoorData(
                    door_id="door_lobby_b_storage",
                    rect=door_rect("door_lobby_b_storage"),
                    target_room_id="lobby_b",
                    spawn_x=spawn_at(640.0),
                    label="창고 [W / ↑]",
                    locked=True,
                    locked_label="문이 잠겨 있다.",
                ),
            ],
        ),
        "lobby_c": room(
            "lobby_c",
            "로비 C",
            exit_left="lobby_b",
            exit_right="hall_w",
            doors=[
                DoorData(
                    door_id="door_lobby_c_to_servants",
                    rect=door_rect("door_lobby_c_to_servants"),
                    target_room_id="servants",
                    spawn_x=spawn_at(121.0),
                    label="하인 숙소로 이동 [W / ↑]",
                ),
            ],
        ),
        "hall_w": room(
            "hall_w",
            "대연회장 서쪽 (벽난로)",
            exit_left="lobby_c",
            exit_right="hall_c",
            npcs=[
                make_male_servant(
                    "servant_hall_w",
                    x=440.0,
                    facing="right",
                    lines=[
                        DialogueLine("npc", "'벽난로 장작은 넉넉히 옮겨 두었습니다.'"),
                    ],
                ),
            ],
            doors=[
                DoorData(
                    door_id="door_hall_w_to_kitchen",
                    rect=door_rect("door_hall_w_to_kitchen"),
                    target_room_id="kitchen",
                    spawn_x=spawn_at(1214.0),
                    label="주방으로 이동 [W / ↑]",
                ),
            ],
        ),
        "hall_c": room(
            "hall_c",
            "대연회장 (만찬 홀)",
            exit_left="hall_w",
            exit_right="hall_x",
            npcs=[
                make_noble_extra(
                    "noble_female_extra_1",
                    frames=noble_female_1_frames,
                    character_name="noble_female_extra",
                    x=360.0,
                    facing="right",
                    name="귀족 여성 1",
                    lines=[
                        DialogueLine("npc", "'연회 와인이 돌자마자 분위기가 싸늘해졌어요.'"),
                    ],
                ),
                make_noble_extra(
                    "noble_male_extra_1",
                    frames=noble_male_1_frames,
                    character_name="noble_male_extra",
                    x=445.0,
                    facing="left",
                    name="귀족 남성 1",
                    lines=[
                        DialogueLine("npc", "'마크로프트 자작이 쓰러진 뒤로 모두 입을 다물고 있습니다.'"),
                    ],
                ),
                make_noble_extra(
                    "noble_male_extra_2",
                    frames=noble_male_2_frames,
                    character_name="noble_male_extra_2",
                    x=820.0,
                    facing="right",
                    name="귀족 남성 2",
                    lines=[
                        DialogueLine("npc", "'문밖은 폭설이라 당분간 아무도 성을 나설 수 없겠군.'"),
                    ],
                ),
                make_noble_extra(
                    "noble_female_extra_2",
                    frames=noble_female_2_frames,
                    character_name="noble_female_extra_2",
                    x=905.0,
                    facing="left",
                    name="귀족 여성 2",
                    lines=[
                        DialogueLine("npc", "'방금 전까지도 여기저기서 잔을 부딪치며 웃고 있었는데...'"),
                    ],
                ),
            ],
        ),
        "hall_x": room(
            "hall_x",
            "대연회장 동쪽 (상층 계단)",
            exit_left="hall_c",
            exit_right="hall_e1",
            doors=[
                DoorData(
                    door_id="door_hall_x_to_hall_y",
                    rect=door_rect("door_hall_x_to_hall_y"),
                    target_room_id="hall_y",
                    spawn_x=spawn_at(150.0),
                    label="계단을 올라 연단으로 [W / ↑]",
                ),
            ],
        ),
        "hall_y": room(
            "hall_y",
            "대연회장 상층 (연단)",
            exit_left="hall_x",
            floor_profile=[
                (0.0, 612.0),
                (212.0, 612.0),
                (260.0, float(floor_y)),
                (632.0, float(floor_y)),
                (684.0, 615.0),
                (1088.0, 615.0),
                (1140.0, float(floor_y)),
                (1280.0, float(floor_y)),
            ],
            doors=[
                DoorData(
                    door_id="door_hall_y_to_hall_x",
                    rect=door_rect("door_hall_y_to_hall_x"),
                    target_room_id="hall_x",
                    spawn_x=spawn_at(1035.0),
                    label="계단을 내려가기 [W / ↑]",
                ),
            ],
        ),
        "hall_e1": room(
            "hall_e1",
            "대연회장 동쪽 (집무실 통로)",
            exit_left="hall_x",
            exit_right="hall_e2",
            doors=[
                DoorData(
                    door_id="door_hall_e1_to_office_a",
                    rect=door_rect("door_hall_e1_to_office_a"),
                    target_room_id="office_a",
                    spawn_x=spawn_at(162.0),
                    label="자작의 집무실로 이동 [W / ↑]",
                ),
            ],
        ),
        "hall_e2": room(
            "hall_e2",
            "대연회장 동쪽 끝 (객실 통로)",
            exit_left="hall_e1",
            doors=[
                DoorData(
                    door_id="door_hall_e2_to_guest_c1",
                    rect=door_rect("door_hall_e2_to_guest_c1"),
                    target_room_id="guest_c1",
                    spawn_x=spawn_at(180.0),
                    label="객실 복도로 이동 [W / ↑]",
                ),
            ],
        ),
        "guest_c1": room(
            "guest_c1",
            "객실 복도 1",
            exit_left="hall_e2",
            exit_right="guest_c2",
            npcs=[
                make_maid(
                    "maid_guest_c1",
                    x=560.0,
                    facing="right",
                    lines=[
                        DialogueLine("npc", "'1호 객실은 마크로프트 자작님께서 머무시던 곳입니다.'"),
                    ],
                ),
            ],
            doors=[
                DoorData(
                    door_id="door_guest_c1_to_blue",
                    rect=door_rect("door_guest_c1_to_blue"),
                    target_room_id="guest_room_blue",
                    spawn_x=spawn_at(145.0),
                    label="1호 객실로 이동 [W / ↑]",
                ),
            ],
        ),
        "guest_c2": room(
            "guest_c2",
            "객실 복도 2",
            exit_left="guest_c1",
            exit_right="guest_c3",
            npcs=[
                make_male_servant(
                    "servant_guest_c2",
                    x=640.0,
                    facing="left",
                    lines=[
                        DialogueLine("npc", "'복도 쪽 램프 기름은 방금 갈아 끼웠습니다.'"),
                    ],
                ),
            ],
            doors=[
                DoorData(
                    door_id="door_guest_c2_to_green",
                    rect=door_rect("door_guest_c2_to_green"),
                    target_room_id="guest_room_green",
                    spawn_x=spawn_at(145.0),
                    label="2호 객실로 이동 [W / ↑]",
                ),
            ],
        ),
        "guest_c3": room(
            "guest_c3",
            "객실 복도 3",
            exit_left="guest_c2",
            exit_right="guest_room_red",
            npcs=[
                make_maid(
                    "maid_guest_c3",
                    x=780.0,
                    facing="left",
                    lines=[
                        DialogueLine("npc", "'객실 복도 쪽은 소란이 잦아든 뒤로 계속 조용했습니다.'"),
                    ],
                ),
            ],
            doors=[
                DoorData(
                    door_id="door_guest_c3_to_red",
                    rect=door_rect("door_guest_c3_to_red"),
                    target_room_id="guest_room_red",
                    spawn_x=spawn_at(145.0),
                    label="3호 객실로 이동 [W / ↑]",
                ),
            ],
        ),
        "guest_room_blue": room(
            "guest_room_blue",
            "1호 객실 (청색)",
            doors=[
                DoorData(
                    door_id="door_blue_to_guest_c1",
                    rect=door_rect("door_blue_to_guest_c1"),
                    target_room_id="guest_c1",
                    spawn_x=spawn_at(954.0),
                    label="객실 복도로 돌아가기 [W / ↑]",
                ),
            ],
        ),
        "guest_room_green": room(
            "guest_room_green",
            "2호 객실 (녹색)",
            doors=[
                DoorData(
                    door_id="door_green_to_guest_c2",
                    rect=door_rect("door_green_to_guest_c2"),
                    target_room_id="guest_c2",
                    spawn_x=spawn_at(954.0),
                    label="객실 복도로 돌아가기 [W / ↑]",
                ),
            ],
        ),
        "guest_room_red": room(
            "guest_room_red",
            "3호 객실 (적색)",
            doors=[
                DoorData(
                    door_id="door_red_to_guest_c3",
                    rect=door_rect("door_red_to_guest_c3"),
                    target_room_id="guest_c3",
                    spawn_x=spawn_at(486.0),
                    label="객실 복도로 돌아가기 [W / ↑]",
                ),
            ],
        ),
        "kitchen": room(
            "kitchen",
            "주방",
            npcs=[
                make_maid(
                    "maid_kitchen_clue",
                    x=445.0,
                    facing="right",
                    lines=[
                        DialogueLine("npc", "'연회 중에 깨진 유리잔들을 모아둔 것입니다.'"),
                        DialogueLine("npc", "'잘 기억이 나지 않습니다.. 아, 하녀 한 명이 잔을 깨뜨려 혼났던 것 같습니다.'"),
                    ],
                ),
                make_maid(
                    "maid_kitchen_prep",
                    x=1015.0,
                    facing="left",
                    lines=[
                        DialogueLine("npc", "'연회 음식을 치우느라 주방이 한바탕 정신이 없었습니다.'"),
                    ],
                ),
            ],
            doors=[
                DoorData(
                    door_id="door_kitchen_to_basement",
                    rect=door_rect("door_kitchen_to_basement"),
                    target_room_id="basement",
                    spawn_x=spawn_at(225.0),
                    label="비밀 지하실로 내려가기 [W / ↑]",
                    locked=True,
                    locked_label="비밀 지하실 — 잠겨 있음 [W / ↑]",
                ),
                DoorData(
                    door_id="door_kitchen_to_hall_w",
                    rect=door_rect("door_kitchen_to_hall_w"),
                    target_room_id="hall_w",
                    spawn_x=spawn_at(249.0),
                    label="대연회장으로 돌아가기 [W / ↑]",
                ),
            ],
        ),
        "servants": room(
            "servants",
            "하인 숙소",
            npcs=[],
            doors=[
                DoorData(
                    door_id="door_servants_to_lobby_c",
                    rect=door_rect("door_servants_to_lobby_c"),
                    target_room_id="lobby_c",
                    spawn_x=spawn_at(596.0),
                    label="로비 C로 돌아가기 [W / ↑]",
                ),
            ],
        ),
        "basement": room(
            "basement",
            "비밀 지하실",
            doors=[
                DoorData(
                    door_id="door_basement_to_kitchen",
                    rect=door_rect("door_basement_to_kitchen"),
                    target_room_id="kitchen",
                    spawn_x=spawn_at(123.0),
                    label="주방으로 돌아가기 [W / ↑]",
                ),
            ],
        ),
        "office_a": room(
            "office_a",
            "자작의 집무실",
            doors=[
                DoorData(
                    door_id="door_office_a_to_hall_e1",
                    rect=door_rect("door_office_a_to_hall_e1"),
                    target_room_id="hall_e1",
                    spawn_x=spawn_at(954.0),
                    label="대연회장으로 돌아가기 [W / ↑]",
                ),
                DoorData(
                    door_id="door_office_a_to_office_b",
                    rect=door_rect("door_office_a_to_office_b"),
                    target_room_id="office_b",
                    spawn_x=spawn_at(200.0),
                    label="비밀 서재로 이동 [W / ↑]",
                    locked=True,
                    locked_label="책장 뒤 비밀 서재 — 잠겨 있음 [W / ↑]",
                ),
            ],
        ),
        "office_b": room(
            "office_b",
            "비밀 서재",
            doors=[
                DoorData(
                    door_id="door_office_b_to_office_a",
                    rect=door_rect("door_office_b_to_office_a"),
                    target_room_id="office_a",
                    spawn_x=spawn_at(493.0),
                    label="집무실로 돌아가기 [W / ↑]",
                ),
            ],
        ),
        # [AI: Claude] 시작 - 김병준: garden_gate 방 생성 및 DoorData rect/spawn_x 설정
        "garden_gate": room(
            "garden_gate",
            "성 정문 (폭설로 고립됨)",
            floor_y=GATE_FLOOR_Y,
            doors=[
                DoorData(
                    door_id="door_garden_to_lobby_a",
                    rect=door_rect("door_garden_to_lobby_a"),
                    target_room_id="lobby_a",
                    spawn_x=spawn_at(146.0),
                    label="성채 안으로 들어가기 [W / ↑]",
                ),
            ],
        ),
    }

# [AI] 끝


# [AI: Gemini] 시작 - 홍준서: apply_office_a_opened() - 비밀 서재 해금 시 집무실 배경 교체 연동
def apply_office_a_opened(rooms: dict[str, CastleRoomData]) -> None:
    """비밀 서재 봉인이 풀리면 집무실 배경을 '책장 뒤 통로가 열린' 그림으로 바꾼다."""
    office = rooms.get("office_a")
    if office is None or office.bg_image is None:
        return
    opened = load_room_background("office_a_open.png", WIDTH, allow_tile=False)
    if opened is not None:
        office.bg_image = opened
# [AI] 끝