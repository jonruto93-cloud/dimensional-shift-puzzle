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
# 맵에 놓이는 조사 오브젝트 아이콘(픽셀 아트) / 단서함에 뜨는 상세 그림
PROP_ASSET_DIR = BASE_DIR / "assets" / "map" / "props"
CLUE_ASSET_DIR = BASE_DIR / "assets" / "ui" / "clues"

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
    # 단서함 상세 칸의 설명 글 아래에 띄울 그림 (assets/ui/clues/ 안의 파일 이름)
    image_file: str = ""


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
    # 아이콘이 있으면 초록 상자 대신 이 그림을 바닥(rect 아래쪽 중앙)에 놓는다.
    icon: pygame.Surface | None = None
    icon_outline: pygame.Surface | None = None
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
    visible: bool = False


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
    # 눈 파티클을 뿌릴 창문(유리) 영역
    windows: list[pygame.Rect] = field(default_factory=list)
    outdoor: bool = False


@dataclass
class CastleRoomData(RoomData):
    exit_left: str | None = None
    exit_right: str | None = None
    world_w: int = WIDTH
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

        # 한 화면짜리 방(allow_tile=False)은 반복 없이 목표 크기에 맞춰 스케일링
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


# ------------------------------------------------------------------------------
# 조사 오브젝트 아이콘 / 단서 상세 그림 로더
# ------------------------------------------------------------------------------
def load_prop_icon(
    filename: str,
    height: int | None = None,
    width: int | None = None,
    prop_dir: Path = PROP_ASSET_DIR,
) -> pygame.Surface | None:
    """맵 바닥에 놓을 픽셀 아트 아이콘을 불러온다.

    투명한 여백은 잘라내고 height / width 중 지정한 쪽에 맞춰 비율을 유지한 채
    확대한다. 픽셀 아트가 뭉개지지 않도록 smoothscale이 아닌 scale(최근접)을 쓴다.
    """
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
    """아이콘 실루엣을 테두리로 만들어 둔다. 플레이어가 가까이 왔을 때만 깔아준다."""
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
    """실외 배경을 눈보라 속처럼 흐리고 희뿌옇게 만든다.

    먼 곳(화면 위)일수록 세게, 발밑(화면 아래)은 약하게 걸어서 주인공 주변은
    또렷하게 남긴다. 방을 만들 때 한 번만 계산한다.
    """
    w, h = bg.get_size()
    if w <= 0 or h <= 0:
        return bg
    try:
        out = bg.copy()

        # 1) 축소 후 확대로 흐리게 만든 판을 세로 그라데이션으로 덮는다.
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

        # 2) 흰 안개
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
    """단서함 상세 칸에 띄울 그림. 비율을 유지한 채 max_size 안에 들어오게 맞춘다."""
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
# [6. 창문 눈 파티클 효과]
# ==============================================================================
# 배경 그림에서 "유리가 보이는 영역"만 좌표로 적어 둔다. (x0, y0, x1, y1)
# 눈송이는 이 범위 안에서만 그려지고 바깥으로 새지 않는다.
WINDOW_SNOW: dict[str, list[tuple[int, int, int, int]]] = {
    "lobby_a": [(512, 128, 678, 452)],
    "lobby_b": [(518, 200, 588, 458), (606, 200, 678, 458)],
    # hall_c(만찬 홀)는 새 그림에 창문이 없어 눈 효과를 빼 두었다.
    "hall_e1": [(338, 150, 484, 470)],
    "guest_c2": [(350, 158, 478, 420)],
    "guest_room_blue": [(522, 156, 670, 422)],
    "guest_room_green": [(522, 156, 670, 422)],
    "guest_room_red": [(386, 156, 528, 422)],
    "kitchen": [(780, 105, 892, 214)],
    "servants": [(780, 105, 890, 214)],
    "office_b": [(452, 190, 616, 458)],
    "basement": [(852, 262, 906, 318), (1196, 258, 1250, 318)],
    # 정원 문은 실외라서 화면 전체에 눈이 내린다.
    "garden_gate": [(0, 0, 1280, 700)],
}

# 유리 반사광을 얹지 않을(= 실외) 방
OUTDOOR_SNOW_ROOMS: set[str] = {"garden_gate"}

# 성 정문 그림은 포석이 조금 낮아서 이 방만 바닥을 따로 잡는다.
GATE_FLOOR_Y = 672

# ------------------------------------------------------------------------------
# 실외 폭설 설정 — 숫자만 바꾸면 눈발과 흐림 정도가 바뀐다.
# ------------------------------------------------------------------------------
BLIZZARD_DENSITY = 0.00200      # 화면 넓이당 눈송이 수
BLIZZARD_MAX_FLAKES = 1100       # 한 화면 최대 눈송이 수 (성능 상한)
BLIZZARD_WIND = -165.0          # 옆바람 세기 (음수 = 왼쪽으로)
BLIZZARD_BLUR = 5               # 배경 흐림 정도 (클수록 더 흐림)
# 성 정문 그림은 그 자체로 완성된 밤 장면이라 흐림은 끄고 옅은 안개만 남겼다.
# (도트 그림을 흐리게 하면 돌 결이 뭉개진다)
BLIZZARD_BLUR_TOP = 0         # 화면 위(먼 곳) 흐림 강도 0~255
BLIZZARD_BLUR_BOTTOM = 0       # 화면 아래(가까운 곳) 흐림 강도
BLIZZARD_HAZE_TOP = 40         # 위쪽 흰 안개 농도 0~255
BLIZZARD_HAZE_BOTTOM = 0       # 아래쪽 흰 안개 농도
BLIZZARD_HAZE_COLOR = (150, 172, 208)


class WindowSnow:
    """창문 유리 안쪽에서만 흩날리는 눈 파티클 레이어."""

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
                    # 폭설: 훨씬 빠르고, 가까운 눈일수록 크고 진하다.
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
                        rng.uniform(0.0, float(rect.width)),                 # 0 x (창문 기준)
                        rng.uniform(0.0, float(rect.height)),                # 1 y
                        speed,                                               # 2 낙하 속도
                        swing,                                               # 3 좌우 흔들림 폭
                        rng.uniform(0.8, 2.1),                               # 4 흔들림 주기
                        rng.uniform(0.0, math.tau),                          # 5 위상
                        size,                                                # 6 크기
                        alpha,                                               # 7 투명도
                    ]
                )
            self.flakes.append(group)
            # 폭설은 화면 전체라서 중간 레이어 없이 화면에 바로 찍는다(더 가볍다).
            self.layers.append(None if blizzard else pygame.Surface(rect.size, pygame.SRCALPHA))

    def _sprite(self, size: int, alpha: int) -> pygame.Surface:
        """눈송이 한 알을 미리 만들어 두고 재사용한다(알파 단계는 묶어서 캐시)."""
        step = max(1, alpha // 26)
        key = (size, step)
        surf = self._sprites.get(key)
        if surf is None:
            col = (240, 248, 255, min(255, step * 26 + 13))
            if size >= 3:
                # 가까운 눈은 둥글고 큼직하게, 가장자리는 옅게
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
        """depth: "far" = 인물 뒤에 깔 작은 눈, "near" = 인물 앞을 지나는 큰 눈, "all" = 전부."""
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
    """방 하나에 대한 눈 파티클 레이어를 만든다. 창문이 없으면 None."""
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


# ==============================================================================
# [7. 시나리오 기반 단서 카탈로그]
# ==============================================================================
CASTLE_CLUE_CATALOG: dict[str, ClueData] = {
    "clue_test_01": ClueData(
        clue_id="clue_test_01",
        title="독이 묻은 은잔",
        summary="로비 바닥에 떨어진 은잔에서 하녀들이 다루는 희귀 약초 독 성분이 검출되었다.",
        found_at="로비 A (성채 입구)",
        image_file="clue_chalice.png",
    ),
    "clue_cyanide_ledger": ClueData(
        clue_id="clue_cyanide_ledger",
        title="조작된 약품 장부",
        summary="주방 약초 보관 기록과 은잔의 독 성분을 연결해 의도적인 바꿔치기 정황을 확보했다.",
        found_at="초지능 추론 (주방)",
        image_file="clue_ledger.png",
    ),
    "clue_broken_pendant": ClueData(
        clue_id="clue_broken_pendant",
        title="하녀의 깨진 펜던트",
        summary="대연회장 만찬 탁자 아래에서 발견된 펜던트. 피해자에게 원한을 품은 정황이 담겨 있다.",
        found_at="대연회장 (만찬 홀)",
        image_file="clue_pendant.png",
    ),
    "clue_secret_room_key": ClueData(
        clue_id="clue_secret_room_key",
        title="비밀 서재 및 지하실 봉인 해제",
        summary="단서들을 연결해 비밀 서재와 비밀 지하실로 이어지는 잠금 장치의 단서를 확보했다.",
        found_at="초지능 추론 (자작의 집무실)",
        image_file="clue_key.png",
    ),
    "clue_true_mastermind": ClueData(
        clue_id="clue_true_mastermind",
        title="진짜 흑막의 밀서",
        summary="비밀 지하실에서 발견한 밀서. 하녀는 배후 세력에게 속아 소모품으로 이용당한 것이었다!",
        found_at="비밀 지하실",
        image_file="clue_letter.png",
    ),
}


# ==============================================================================
# [8. 배경 그림 속 문 위치] - (x0, y0, x1, y1), 1280x720 기준
# ==============================================================================
# 각 값은 배경 그림에서 실제 문(또는 계단·아치)이 그려진 자리다.
# 흰 상자는 그리지 않고, 이 범위에 들어서면 [W / ↑] 안내만 뜬다.
# 위치를 손보고 싶으면 이 표의 숫자만 고치면 된다.
DOOR_RECTS: dict[str, tuple[int, int, int, int]] = {
    "door_lobby_a_to_garden": (40, 120, 252, 648),
    "door_lobby_b_storage": (85, 250, 232, 648),
    "door_lobby_c_to_servants": (504, 212, 688, 648),
    # 새 연회장 서쪽 그림의 아치 문 (돌테까지 포함)
    "door_hall_w_to_kitchen": (150, 215, 385, 648),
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
    # 성 정문 그림의 나무문 (아치 돌테까지 포함)
    "door_garden_to_lobby_a": (706, 318, 932, 672),
}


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
# 방 연결 (←→ 는 화면 끝 좌우 이동, ↕ 는 문)
#
#   garden_gate ↕ lobby_a ←→ lobby_b ←→ lobby_c ←→ hall_w ←→ hall_c ←→ hall_e1 ←→ hall_e2
#                             ↕ 창고         ↕ servants   ↕ kitchen        ↕ office_a    ↕ guest_c1
#                            (잠김)
#   guest_c1 ←→ guest_c2 ←→ guest_c3   (각각 1·2·3호 객실 문)
#   kitchen ↕ basement (잠김)           office_a ↕ office_b (잠김)
# ==============================================================================
def create_castle_rooms(floor_y: int = DEFAULT_FLOOR_Y) -> dict[str, CastleRoomData]:
    prop_w, prop_h = 46, 46
    has_display = pygame.display.get_init() and pygame.display.get_surface() is not None

    def bg(filename: str) -> pygame.Surface | None:
        return load_room_background(filename, WIDTH, allow_tile=False) if has_display else None

    def icon(filename: str, height: int | None = None, width: int | None = None):
        """조사 오브젝트 아이콘 + 근접 시 깔아줄 테두리를 함께 만들어 준다."""
        if not has_display:
            return {}
        surf = load_prop_icon(filename, height=height, width=width)
        if surf is None:
            return {}
        return {"icon": surf, "icon_outline": make_icon_outline(surf)}

    def windows_of(room_id: str) -> list[pygame.Rect]:
        return [
            pygame.Rect(x0, y0, x1 - x0, y1 - y0)
            for x0, y0, x1, y1 in WINDOW_SNOW.get(room_id, [])
        ]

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

    def room(room_id: str, name: str, **kwargs) -> CastleRoomData:
        outdoor = room_id in OUTDOOR_SNOW_ROOMS
        background = bg(f"{room_id}.png")
        if outdoor and background is not None:
            background = apply_blizzard_look(background)
        return CastleRoomData(
            room_id=room_id,
            name=name,
            bg_color=(28, 26, 32),
            floor_y=kwargs.pop("floor_y", floor_y),   # 방마다 바닥 높이를 따로 줄 수 있다
            bg_image=background,
            world_w=WIDTH,
            windows=windows_of(room_id),
            outdoor=outdoor,
            **kwargs,
        )

    return {
        # ----------------------------------------------------------------------
        # 성채 입구 로비 (좌 -> 우)
        # ----------------------------------------------------------------------
        "lobby_a": room(
            "lobby_a",
            "로비 A (성채 입구)",
            exit_right="lobby_b",
            doors=[
                DoorData(
                    door_id="door_lobby_a_to_garden",
                    rect=door_rect("door_lobby_a_to_garden"),
                    target_room_id="garden_gate",
                    spawn_x=spawn_at(819.0),      # 성 정문 바로 앞으로 나온다
                    label="성 밖(정원 문)으로 나가기 [W / ↑]",
                ),
            ],
            props=[
                PropData(
                    prop_id="prop_lobby_cup",
                    label="바닥에 떨어진 은잔",
                    rect=pygame.Rect(900, floor_y - prop_h, prop_w, prop_h),
                    prompt="바닥에 떨어진 은잔 조사 [E]",
                    clue_id="clue_test_01",
                    scroll_style="parchment",
                    interact_anim="inspect",
                    lines=[
                        DialogueLine("prop", "붉은 양탄자 위에 쓰러진 은잔에서 기묘한 푸른빛 액체 흔적이 보인다."),
                        DialogueLine("player", "이 냄새는... 하녀들이 다루는 희귀 약초 독이 섞여 있군. 중요한 첫 단서다."),
                    ],
                    # 16px 그림이라 정확히 5배(75)로 키워야 픽셀이 고르게 떨어진다.
                    **icon("silver_chalice.png", height=75),
                ),
            ],
        ),
        "lobby_b": room(
            "lobby_b",
            "로비 B",
            exit_left="lobby_a",
            exit_right="lobby_c",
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
        # ----------------------------------------------------------------------
        # 대연회장 (서쪽 - 만찬 홀 - 동쪽 - 동쪽 끝)
        # ----------------------------------------------------------------------
        "hall_w": room(
            "hall_w",
            "대연회장 서쪽 (문장 깃발)",
            exit_left="lobby_c",
            exit_right="hall_c",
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
            exit_right="hall_e1",
            props=[
                PropData(
                    prop_id="prop_hall_c_pendant",
                    label="깨진 은빛 펜던트",
                    # 새 그림의 둥근 만찬 탁자(490~790) 바로 왼쪽 바닥
                    rect=pygame.Rect(420, floor_y - prop_h, prop_w, prop_h),
                    prompt="만찬 탁자 아래의 은빛 펜던트 조사 [E]",
                    clue_id="clue_broken_pendant",
                    scroll_style="parchment",
                    interact_anim="inspect",
                    lines=[
                        DialogueLine("prop", "깨진 은빛 펜던트 안쪽에 하녀의 가족 초상화와 원망 섞인 글귀가 남아 있다."),
                        DialogueLine("player", "너무 노골적으로 떨어져 있군... 마치 누군가 일부러 남긴 단서 같아."),
                    ],
                    **icon("pendant.png", height=58),
                ),
            ],
        ),
        "hall_e1": room(
            "hall_e1",
            "대연회장 동쪽 (집무실 통로)",
            exit_left="hall_c",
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
        # ----------------------------------------------------------------------
        # 객실 복도 1~3 과 객실 3개
        # ----------------------------------------------------------------------
        "guest_c1": room(
            "guest_c1",
            "객실 복도 1",
            exit_left="hall_e2",
            exit_right="guest_c2",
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
        # ----------------------------------------------------------------------
        # 주방 · 하인 숙소 · 비밀 지하실
        # ----------------------------------------------------------------------
        "kitchen": room(
            "kitchen",
            "주방",
            doors=[
                DoorData(
                    door_id="door_kitchen_to_basement",
                    rect=door_rect("door_kitchen_to_basement"),
                    target_room_id="basement",
                    spawn_x=spawn_at(225.0),
                    label="비밀 지하실로 내려가기 [W / ↑]",
                    locked=True,
                    locked_label="비밀 지하실 — 초지능 해제 필요 [W / ↑]",
                    puzzle_trigger=puzzle_basement,
                ),
                DoorData(
                    door_id="door_kitchen_to_hall_w",
                    rect=door_rect("door_kitchen_to_hall_w"),
                    target_room_id="hall_w",
                    spawn_x=spawn_at(249.0),
                    label="대연회장으로 돌아가기 [W / ↑]",
                ),
            ],
            props=[
                PropData(
                    prop_id="prop_kitchen_herbs",
                    label="약초 보관대",
                    rect=pygame.Rect(975, floor_y - prop_h, prop_w, prop_h),
                    prompt="초지능 추론 : 약초 보관대 조사 [E]",
                    scroll_style="gold",
                    interact_anim="deduce",
                    lines=[
                        DialogueLine("prop", "약품 보관 장부 일부가 불에 그을린 채 찢어져 있다."),
                        DialogueLine("player", "은잔에서 검출된 독 성분의 출처를 초지능으로 역추적해 보자!"),
                    ],
                    puzzle_trigger=puzzle_kitchen_poison,
                    **icon("herb_book.png", height=74),
                ),
            ],
        ),
        "servants": room(
            "servants",
            "하인 숙소",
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
            props=[
                PropData(
                    prop_id="prop_basement_letter",
                    label="붉은 인장 서신",
                    rect=pygame.Rect(690, floor_y - prop_h, prop_w, prop_h),
                    prompt="밀봉된 붉은 인장 서신 조사 [E]",
                    clue_id="clue_true_mastermind",
                    scroll_style="parchment",
                    interact_anim="inspect",
                    lines=[
                        DialogueLine("prop", "'하녀의 원한을 부추겨 자작을 제거하고 모든 죄를 뒤집어씌워라.'"),
                        DialogueLine("player", "역시 단순한 원한 살인이 아니었어! 배후 세력의 결정적 증거를 손에 넣었다!"),
                    ],
                    # 64px 그림이라 원본 크기 그대로 두면 배경과 결이 맞는다.
                    **icon("sealed_letter.png", height=57),
                ),
            ],
        ),
        # ----------------------------------------------------------------------
        # 자작의 집무실 · 비밀 서재
        # ----------------------------------------------------------------------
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
                    locked_label="책장 뒤 비밀 서재 — 초지능 해제 필요 [W / ↑]",
                    puzzle_trigger=puzzle_office_b,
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
        # ----------------------------------------------------------------------
        # 성 밖 정원 문 (폭설로 고립)
        # ----------------------------------------------------------------------
        "garden_gate": room(
            "garden_gate",
            "성 정문 (폭설로 고립됨)",
            floor_y=GATE_FLOOR_Y,          # 성 정문 그림의 포석 높이
            doors=[
                DoorData(
                    door_id="door_garden_to_lobby_a",
                    rect=door_rect("door_garden_to_lobby_a"),
                    target_room_id="lobby_a",
                    spawn_x=spawn_at(146.0),
                    label="성채 안으로 들어가기 [W / ↑]",
                ),
            ],
            props=[
                PropData(
                    prop_id="prop_frozen_gate",
                    label="성벽 아래 쌓인 눈",
                    # 눈더미는 배경 그림에 이미 그려져 있다. 그 앞에 조사 지점만 둔다.
                    rect=pygame.Rect(180, GATE_FLOOR_Y - prop_h, prop_w, prop_h),
                    prompt="쌓인 눈 살펴보기 [E]",
                    scroll_style="parchment",
                    interact_anim="action",
                    visible=False,
                    lines=[
                        DialogueLine("prop", "성벽 아래로 눈이 무릎 높이까지 쌓였다. 치운 흔적도, 밟고 지나간 자국도 없다."),
                        DialogueLine("player", "벌써 이렇게 눈이 쌓이다니… 이틀 사이에 드나든 사람은 아무도 없었다는 뜻이군."),
                        DialogueLine("player", "진범은 아직 이 성 안에 있다."),
                    ],
                ),
            ],
        ),
    }


def apply_office_a_opened(rooms: dict[str, CastleRoomData]) -> None:
    """비밀 서재 봉인이 풀리면 집무실 배경을 '책장 뒤 통로가 열린' 그림으로 바꾼다."""
    office = rooms.get("office_a")
    if office is None or office.bg_image is None:
        return
    opened = load_room_background("office_a_open.png", WIDTH, allow_tile=False)
    if opened is not None:
        office.bg_image = opened
