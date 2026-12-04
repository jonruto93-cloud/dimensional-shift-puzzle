from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import pygame


# ==============================================================================
# [1. 공통 기준 상수] - 팀 공통 규격 (1280x720, 기본 바닥선 y=518)
# ==============================================================================
WIDTH, HEIGHT = 1280, 720
FPS = 60
START_FULLSCREEN = False  # F11로 전체화면 전환
DEFAULT_FLOOR_Y = 518     # int(HEIGHT * 0.72) 기준
MOVE_SPEED = 260.0
RUN_SPEED = 420.0         # Left Shift 키를 누르면 Run.png 모션과 함께 달리기

FRAME_W = 128
FRAME_H = 128
SCALE = 2.0               # 기본 배율 (2배)
PLAYER_SIZE_MULT = 2.0    # 캐릭터 크기 배수: 기존 크기의 2배 (3배에서 1.5배 축소, 여백을 잘라낸 뒤 적용)
PLAYER_MAX_H = 700        # 화면(720px)을 넘지 않는 안전 상한 (이 값에 걸리면 배율이 줄어드니 크게 키울 땐 올리지 말고 PLAYER_SIZE_MULT 를 확인)
PLAYER_DRAW_W = int(FRAME_W * SCALE)   # 로더가 실제 캐릭터 폭으로 갱신 (문 도착 위치 계산용)

BASE_DIR = Path(__file__).resolve().parent

# 에셋 경로 설정 (올려주신 사진을 응용해 생성한 Detective_Custom & Gangsters_1 연동)
CUSTOM_DETECTIVE_DIR = BASE_DIR / "assets" / "Detective_Custom"
GANGSTER_CHAR_DIR = BASE_DIR / "assets" / "Gangsters_1"
MAP_ASSET_DIR = BASE_DIR / "map_beta" / "castle_game" / "assets" / "Map"
UI_ASSET_DIR = BASE_DIR / "assets" / "UI"

# 패럴랙스 배경 레이어 스펙 (Plan_1~4.png)
LAYER_SPECS: list[tuple[str, float]] = [
    ("Plan_4.png", 0.05),   # 원경 하늘/배경
    ("Plan_3.png", 0.45),   # 성벽 + 고딕 아치 창문 + 배너
    ("Plan_1.png", 1.00),   # 성 내부 기둥/나무 + 돌바닥
    ("Plan_2.png", 1.00),   # 전면 난간 + 장식물
]


# ==============================================================================
# [2. 퍼즐 모듈 및 단서 연동 데이터 구조] (MainStory_game.py 100% 호환)
# ==============================================================================
@dataclass
class PuzzleTrigger:
    """특정 오브젝트 조사 완료 시 초지능 추리 퍼즐 씬을 호출하는 트리거 데이터"""
    puzzle_id: str
    required_clues: list[str] = field(default_factory=list)
    reward_clue_id: str | None = None
    title: str = "초지능 단서 조합"
    question: str = "수집한 단서들을 연결하여 사건의 진실을 추론하십시오."


@dataclass
class PuzzleResult:
    """퍼즐 씬 종료 후 본편 탐색 씬으로 반환되는 결과 데이터"""
    puzzle_id: str
    cleared: bool
    unlocked_clues: list[str] = field(default_factory=list)
    note: str = ""


@dataclass
class ClueData:
    """수사 노트(인벤토리)에 등록되는 단서 상세 정보"""
    clue_id: str
    title: str
    summary: str
    found_at: str = ""


# ==============================================================================
# [3. 맵 / 문 / 조사 오브젝트 데이터 구조]
# ==============================================================================
@dataclass
class DialogueLine:
    """조사 시 출력되는 대사 1줄 (speaker: 'prop' | 'player' | 'npc')"""
    speaker: str
    text: str


@dataclass
class PropData:
    """방 내부의 조사 가능한 오브젝트(단서/퍼즐 배경 사물)"""
    prop_id: str
    rect: pygame.Rect
    lines: list[DialogueLine] = field(default_factory=list)
    prompt: str = "조사하기"
    clue_id: str | None = None
    puzzle_trigger: PuzzleTrigger | None = None
    label: str = ""
    color: tuple[int, int, int] = (55, 205, 115)
    scroll_style: str | None = None  # 'gold' | 'parchment' | None
    interact_anim: str = "inspect"   # 조사 시 재생할 Gangsters_1 캐릭터 모션 ('inspect' | 'deduce' | 'action')


@dataclass
class DoorData:
    """방과 방을 연결하는 문/통로 데이터"""
    door_id: str
    rect: pygame.Rect
    target_room_id: str
    spawn_x: float
    label: str = "이동하기"
    arrive_cx: float | None = None   # 이 문으로 들어온 캐릭터가 서는 중심 x (캐릭터 크기가 바뀌어도 맞도록 런타임 계산)
    locked: bool = False      # True: W를 눌러도 이동하지 않고 locked_message 표시
    locked_message: str = "문이 잠겨 있다."
    visible: bool = True      # False: 배경 그림에 이미 문이 그려져 있으므로 흰 상자를 덮어 그리지 않음


@dataclass
class RoomData:
    """개별 방(Room) 레이아웃 및 배경 데이터"""
    room_id: str
    name: str
    bg_color: tuple[int, int, int]
    floor_y: int = DEFAULT_FLOOR_Y
    doors: list[DoorData] = field(default_factory=list)
    props: list[PropData] = field(default_factory=list)
    bg_image: pygame.Surface | None = None
    tint: tuple[int, int, int, int] | None = None
    # --- 새 맵용 (화면 한 장 = 방 하나, 화면 끝으로 걸어가면 옆 화면으로 이어짐)
    left_exit: str | None = None            # 왼쪽 끝으로 가면 이동할 방 id
    right_exit: str | None = None           # 오른쪽 끝으로 가면 이동할 방 id
    alt_bg_image: pygame.Surface | None = None                       # 해금 후 배경 (예: 비밀 계단이 드러난 집무실)
    hidden_doors: list[DoorData] = field(default_factory=list)       # 해금 전에는 없는 문


# ==============================================================================
# [4. 배경 맵(Plan_1~4.png) & 양피지 두루마리 이미지 & 퍼즐 전용 배경 헬퍼]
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
    """업로드해주신 2종의 중세 양피지/두루마리 이미지 에셋 관리"""
    gold_raw: pygame.Surface | None = None       # 황금 매듭 양피지 (퍼즐 게임 메인 배경 보드)
    parchment_raw: pygame.Surface | None = None  # 장미 양피지 두루마리 (단서 카드 / 대화창 / 수사노트 배경)

    def get_gold(self, size: tuple[int, int]) -> pygame.Surface | None:
        if self.gold_raw is None:
            return None
        return pygame.transform.smoothscale(self.gold_raw, size)

    def get_parchment(self, size: tuple[int, int]) -> pygame.Surface | None:
        if self.parchment_raw is None:
            return None
        return pygame.transform.smoothscale(self.parchment_raw, size)

    def draw_puzzle_board_background(
        self,
        screen: pygame.Surface,
        board_size: tuple[int, int] = (1140, 650),
    ) -> pygame.Rect:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((14, 10, 22, 225))
        screen.blit(overlay, (0, 0))

        bw, bh = board_size
        bx = (WIDTH - bw) // 2
        by = (HEIGHT - bh) // 2

        gold_board = self.get_gold((bw, bh))
        if gold_board is not None:
            screen.blit(gold_board, (bx, by))
        else:
            pygame.draw.rect(screen, (215, 165, 85), (bx, by, bw, bh), border_radius=16)

        inner_rect = pygame.Rect(bx + 135, by + 75, bw - 270, bh - 150)
        return inner_rect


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


def build_castle_room_bg(
    floor_y: int = DEFAULT_FLOOR_Y,
    tint: tuple[int, int, int, int] | None = None,
    scroll_offset: int = 0,
    map_dir: Path = MAP_ASSET_DIR,
) -> pygame.Surface | None:
    if not map_dir.exists():
        return None

    loaded_layers: list[tuple[pygame.Surface, float]] = []
    for filename, factor in LAYER_SPECS:
        p = map_dir / filename
        if p.exists():
            img = pygame.image.load(str(p)).convert_alpha()
            new_w = max(1, round(img.get_width() * HEIGHT / img.get_height()))
            img = pygame.transform.scale(img, (new_w, HEIGHT))
            loaded_layers.append((img, factor))

    if not loaded_layers:
        return None

    orig_ground_y = 690
    y_shift = floor_y - orig_ground_y

    canvas = pygame.Surface((WIDTH, HEIGHT)).convert_alpha()
    canvas.fill((18, 16, 24, 255))

    for img, factor in loaded_layers:
        img_w = img.get_width()
        offset_x = -int(scroll_offset * factor) % img_w - img_w
        y_pos = y_shift if factor >= 0.5 else 0
        x = offset_x
        while x < WIDTH:
            canvas.blit(img, (x, y_pos))
            x += img_w

    if floor_y < HEIGHT:
        under_rect = pygame.Rect(0, floor_y, WIDTH, HEIGHT - floor_y)
        pygame.draw.rect(canvas, (22, 20, 28), under_rect)
        for bx in range(0, WIDTH, 64):
            pygame.draw.rect(canvas, (32, 30, 40), (bx, floor_y + 4, 60, 32), border_radius=3)
            pygame.draw.rect(canvas, (26, 24, 34), (bx - 32, floor_y + 40, 60, 36), border_radius=3)
        pygame.draw.line(canvas, (150, 145, 165), (0, floor_y), (WIDTH, floor_y), 3)

    if tint is not None:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill(tint)
        canvas.blit(overlay, (0, 0))

    return canvas


# ==============================================================================
# [5. Gangsters_1 전체 스프라이트 파일 연동 애니메이터]
# - Idle.png (기본 대기: 올려주신 6프레임 이미지)
# - Idle_2.png (단서 조사 및 생각/관찰 모션: 11프레임)
# - Walk.png (걷기: 10프레임)
# - Run.png (Shift 달리기: 10프레임)
# - Recharge.png (초지능 추론 발동 / 수첩·장비 정리 모션: 17프레임)
# - Attack_1.png (잠긴 창문/금고 등 물리적 조사 모션: 3프레임)
# - Jump.png / Hurt.png 등 모든 Gangsters_1 파일 지원
# ==============================================================================
def slice_strip(sheet: pygame.Surface, frame_w: int, frame_h: int, scale: float = 1.0) -> list[pygame.Surface]:
    sheet_w, sheet_h = sheet.get_size()
    cols = max(1, sheet_w // frame_w)
    frames: list[pygame.Surface] = []
    for i in range(cols):
        rect = pygame.Rect(i * frame_w, 0, frame_w, min(frame_h, sheet_h))
        frame = sheet.subsurface(rect).copy()
        if scale != 1.0:
            frame = pygame.transform.scale(frame, (int(frame_w * scale), int(frame_h * scale)))
        frames.append(frame)
    return frames


def build_flipped_frames(frames: list[pygame.Surface]) -> list[pygame.Surface]:
    return [pygame.transform.flip(frame, True, False) for frame in frames]


class CharacterAnimator:
    """Gangsters_1 폴더의 다양한 스프라이트 시트를 상황별(이동/달리기/단서조사/초지능추론)로 재생"""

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


def load_gangsters_animator(asset_dir: Path = GANGSTER_CHAR_DIR, custom_dir: Path = CUSTOM_DETECTIVE_DIR,
                            size_mult: float | None = None) -> CharacterAnimator:
    """
    올려주신 6프레임 사진(detective_sheet.jpg)을 응용해 생성한 커스텀 수사관 상호작용 시트(Detective_Custom)와
    기존 Gangsters_1 폴더의 이동 시트를 결합하여 총을 쏘거나 재장전하는 대신
    '돋보기 정밀 조사', '황금 오라 초지능 발동', '잠금장치 확인' 등 추리 게임 전용 모션을 재생합니다!
    """

    def load_sheet_frames(folder: Path, filename: str) -> list[pygame.Surface]:
        path = folder / filename
        if not path.exists():
            return []
        sheet = pygame.image.load(str(path)).convert_alpha()
        cols = max(1, sheet.get_width() // FRAME_W)
        fw = sheet.get_width() // cols if sheet.get_width() % FRAME_W != 0 else FRAME_W
        return slice_strip(sheet, fw, sheet.get_height(), 1.0)      # 원본 크기로 먼저 로드(아래에서 한 번에 확대)

    # 1) 올려주신 사진을 응용해 만든 추리 전용 상호작용 시트 우선 로드
    idle_frames = load_sheet_frames(custom_dir, "Idle.png") or load_sheet_frames(asset_dir, "Idle.png")
    inspect_frames = load_sheet_frames(custom_dir, "Idle_2.png") or load_sheet_frames(asset_dir, "Idle_2.png")
    deduce_frames = load_sheet_frames(custom_dir, "Recharge.png") or load_sheet_frames(asset_dir, "Recharge.png")
    action_frames = load_sheet_frames(custom_dir, "Attack_1.png") or load_sheet_frames(asset_dir, "Attack_1.png")

    # 2) 걷기/달리기 시트: 총 모션이 완전히 제거된 Detective_Custom/Walk.png & Run.png 를 최우선 로드!
    walk_frames = (
        load_sheet_frames(custom_dir, "Walk.png")
        or load_sheet_frames(custom_dir, "Walk_Applied.png")
        or load_sheet_frames(asset_dir, "Walk.png")
    )
    run_frames = (
        load_sheet_frames(custom_dir, "Run.png")
        or walk_frames
    )
    hurt_frames = load_sheet_frames(asset_dir, "Hurt.png")

    if not idle_frames:
        dummy = pygame.Surface((FRAME_W, FRAME_H), pygame.SRCALPHA)
        pygame.draw.rect(dummy, (90, 70, 60), (40, 30, 48, 98), border_radius=4)
        idle_frames = [dummy]

    # 모든 동작 프레임의 투명 여백을 같은 영역으로 잘라내고(발 위치·폭 일치) 3배로 확대
    global PLAYER_DRAW_W
    groups = [idle_frames, inspect_frames, deduce_frames, action_frames, walk_frames, run_frames, hurt_frames]
    union: pygame.Rect | None = None
    for grp in groups:
        for fr in grp:
            bb = fr.get_bounding_rect()
            if bb.width > 0 and bb.height > 0:
                union = bb.copy() if union is None else union.union(bb)
    if union is None:
        union = pygame.Rect(0, 0, FRAME_W, FRAME_H)
    k = SCALE * (PLAYER_SIZE_MULT if size_mult is None else size_mult)
    k = min(k, PLAYER_MAX_H / union.height)

    def fit(grp: list[pygame.Surface]) -> list[pygame.Surface]:
        out = []
        for fr in grp:
            crop = pygame.Surface(union.size, pygame.SRCALPHA)
            crop.blit(fr, (0, 0), union)
            out.append(pygame.transform.scale(crop, (max(1, int(union.width * k)), max(1, int(union.height * k)))))
        return out

    idle_frames, inspect_frames, deduce_frames, action_frames, walk_frames, run_frames, hurt_frames = (fit(g) for g in groups)
    PLAYER_DRAW_W = idle_frames[0].get_width()

    anim_table: dict[str, tuple[list[pygame.Surface], float]] = {
        "idle": (idle_frames, 0.14),
        "walk": (walk_frames or idle_frames, 0.08),
        "run": (run_frames or walk_frames or idle_frames, 0.06),
        "inspect": (inspect_frames or idle_frames, 0.10),      # 몸을 숙이고 황동 돋보기로 단서를 조사하는 응용 모션
        "deduce": (deduce_frames or inspect_frames or idle_frames, 0.08),  # 황금빛 초지능 오라와 양피지가 떠오르는 추론 발동 모션
        "action": (action_frames or inspect_frames or idle_frames, 0.10),  # 손을 뻗어 창문/금고 잠금장치를 확인하는 응용 모션
        "hurt": (hurt_frames or idle_frames, 0.12),
    }
    return CharacterAnimator(anim_table)


def get_character_head_anchor(player_rect: pygame.Rect, sprite: pygame.Surface) -> pygame.Rect:
    """MainStory_game.py 와 동일하게 Gangsters_1 스프라이트의 실제 픽셀 영역(모자 위)을 계산"""
    bbox = sprite.get_bounding_rect()
    if bbox.width > 0 and bbox.height > 0:
        return pygame.Rect(player_rect.x + bbox.x, player_rect.y + bbox.y, bbox.width, bbox.height)
    return player_rect


# ==============================================================================
# [6. 시나리오 기반 단서 카탈로그 (깔끔한 한글 명칭)]
# ==============================================================================
CASTLE_CLUE_CATALOG: dict[str, ClueData] = {
    "clue_poison_cup": ClueData(
        clue_id="clue_poison_cup",
        title="독이 묻은 은잔",
        summary="자베르 공작의 시신 옆에 떨어진 은잔. 하녀들이 쓰는 약초 독 성분이 검출되었다.",
        found_at="대연회장 밀실",
    ),
    "clue_locked_window": ClueData(
        clue_id="clue_locked_window",
        title="안에서 잠긴 이중창",
        summary="창밖은 폭설이 몰아치는 절벽이며 안에서 굳게 잠겨 있다. 완벽한 밀실이다.",
        found_at="대연회장 밀실",
    ),
    "clue_broken_pendant": ClueData(
        clue_id="clue_broken_pendant",
        title="하녀의 깨진 펜던트",
        summary="복도 구석에서 발견된 하녀 엘레나의 펜던트. 피해자에게 원한을 품은 정황이 적혀 있다.",
        found_at="성채 중앙 복도",
    ),
    "clue_first_deduction": ClueData(
        clue_id="clue_first_deduction",
        title="하녀의 밀실 복수극이라는 가설",
        summary="표면적인 단서는 모두 하녀 엘레나를 가리킨다. 하지만 범행 흔적이 지나치게 작위적이다.",
        found_at="초지능 추론 (대연회장 밀실)",
    ),
    "clue_secret_ledger": ClueData(
        clue_id="clue_secret_ledger",
        title="자베르 공작의 비밀 장부",
        summary="영민을 수탈한 줄 알았던 세금이 실제로는 고아원과 1왕자 호위 자금으로 쓰인 기록.",
        found_at="자베르 공작의 비밀 서재",
    ),
    "clue_second_prince_letter": ClueData(
        clue_id="clue_second_prince_letter",
        title="2왕자 파벌의 비밀 지령서",
        summary="'하녀의 증오심을 부추겨 자베르를 제거하고 죄를 덮어씌우라'는 배후 귀족의 밀서.",
        found_at="하녀의 숙소",
    ),
    "clue_true_mastermind": ClueData(
        clue_id="clue_true_mastermind",
        title="조작된 복수극과 진짜 흑막의 정체",
        summary="자베르는 선한 충신이었고, 하녀는 배후 귀족에게 속아 이용당한 소모품이었다!",
        found_at="초지능 추론 (공작의 비밀 서재)",
    ),
}


# ==============================================================================
# [7. 중세 성채 4개 핵심 방(Room) 맵 데이터 생성 함수]
# - 각 오브젝트마다 Gangsters_1 캐릭터의 상호작용 모션(inspect / action / deduce)을 맞춤 지정!
# ==============================================================================
def create_legacy_castle_rooms() -> dict[str, RoomData]:
    door_w, door_h = 88, 148
    door_y = DEFAULT_FLOOR_Y - door_h

    has_display = pygame.display.get_init() and pygame.display.get_surface() is not None

    bg_banquet = build_castle_room_bg(DEFAULT_FLOOR_Y, tint=(90, 15, 25, 65), scroll_offset=0) if has_display else None
    bg_corridor = build_castle_room_bg(DEFAULT_FLOOR_Y, tint=(15, 25, 60, 55), scroll_offset=420) if has_display else None
    bg_study = build_castle_room_bg(DEFAULT_FLOOR_Y, tint=(20, 65, 40, 60), scroll_offset=840) if has_display else None
    bg_maid = build_castle_room_bg(DEFAULT_FLOOR_Y, tint=(55, 25, 80, 65), scroll_offset=1260) if has_display else None

    # --------------------------------------------------------------------------
    # [Room 1] 대연회장 밀실 (사건 현장)
    # --------------------------------------------------------------------------
    room_banquet = RoomData(
        room_id="banquet_hall",
        name="대연회장 밀실 (사건 현장)",
        bg_color=(36, 22, 28),
        floor_y=DEFAULT_FLOOR_Y,
        bg_image=bg_banquet,
        doors=[
            DoorData(
                door_id="door_banquet_to_corridor",
                rect=pygame.Rect(1100, door_y, door_w, door_h),
                target_room_id="grand_corridor",
                spawn_x=140.0,
                label="성채 중앙 복도로 이동 (위 방향키)",
            ),
        ],
        props=[
            PropData(
                prop_id="prop_poison_cup",
                label="은잔과 시신",
                rect=pygame.Rect(340, DEFAULT_FLOOR_Y - 64, 72, 64),
                color=(180, 70, 90),
                scroll_style="parchment",
                interact_anim="inspect",  # Idle_2.png (면밀히 관찰하는 모션)
                prompt="시신과 은잔 조사하기",
                clue_id="clue_poison_cup",
                lines=[
                    DialogueLine("prop", "자베르 공작이 차갑게 식어 있다. 바닥에는 포도주가 쏟아진 은잔이 굴러다닌다."),
                    DialogueLine("player", "은잔 테두리에 푸른 침전물이 남아 있어... 하녀들이 다루는 약초 독이군."),
                ],
            ),
            PropData(
                prop_id="prop_locked_window",
                label="밀실 이중창",
                rect=pygame.Rect(620, DEFAULT_FLOOR_Y - 190, 92, 130),
                color=(70, 110, 165),
                scroll_style="parchment",
                interact_anim="action",   # Attack_1.png (잠긴 창문 빗장을 직접 두드려 확인하는 모션)
                prompt="창문 잠금장치 확인하기",
                clue_id="clue_locked_window",
                lines=[
                    DialogueLine("prop", "창문은 안쪽에서 빗장으로 단단히 잠겨 있다. 밖은 폭설이 휘몰아치는 절벽이다."),
                    DialogueLine("player", "직접 흔들어 봐도 꿈쩍도 안 해. 외부 침입은 불가능한 완벽한 밀실이다."),
                ],
            ),
            PropData(
                prop_id="prop_puzzle_altar_01",
                label="초지능 추론: 현장 재구성",
                rect=pygame.Rect(850, DEFAULT_FLOOR_Y - 86, 110, 86),
                color=(230, 180, 60),
                scroll_style="gold",
                interact_anim="deduce",   # Recharge.png (코트 속에서 단서를 정리하며 초지능을 발동하는 모션)
                prompt="초지능 추론 퍼즐 시작하기",
                lines=[
                    DialogueLine("prop", "현장에서 발견한 단서들을 황금 두루마리 위에서 조합해 사건의 윤곽을 추론합니다."),
                    DialogueLine("player", "독이 든 은잔과 밀실 구조... 단서들을 머릿속에서 하나로 연결해 보자!"),
                ],
                puzzle_trigger=PuzzleTrigger(
                    puzzle_id="puzzle_crime_scene_01",
                    required_clues=["clue_poison_cup", "clue_locked_window"],
                    reward_clue_id="clue_first_deduction",
                    title="초지능 추론 : 밀실 독살 사건의 재구성",
                    question="단서 카드를 클릭하여 두 단서의 논리적 연결고리를 완성하십시오.",
                ),
            ),
        ],
    )

    # --------------------------------------------------------------------------
    # [Room 2] 성채 중앙 복도 (허브 공간 - 3개 방 연결)
    # --------------------------------------------------------------------------
    room_corridor = RoomData(
        room_id="grand_corridor",
        name="성채 중앙 복도",
        bg_color=(25, 28, 38),
        floor_y=DEFAULT_FLOOR_Y,
        bg_image=bg_corridor,
        doors=[
            DoorData(
                door_id="door_corridor_to_banquet",
                rect=pygame.Rect(100, door_y, door_w, door_h),
                target_room_id="banquet_hall",
                spawn_x=1040.0,
                label="대연회장 밀실로 이동 (위 방향키)",
            ),
            DoorData(
                door_id="door_corridor_to_study",
                rect=pygame.Rect(600, door_y, door_w, door_h),
                target_room_id="duke_study",
                spawn_x=160.0,
                label="자베르 공작의 서재로 이동 (위 방향키)",
            ),
            DoorData(
                door_id="door_corridor_to_maid",
                rect=pygame.Rect(1100, door_y, door_w, door_h),
                target_room_id="maid_quarters",
                spawn_x=160.0,
                label="하녀의 숙소로 이동 (위 방향키)",
            ),
        ],
        props=[
            PropData(
                prop_id="prop_dropped_pendant",
                label="떨어진 펜던트",
                rect=pygame.Rect(380, DEFAULT_FLOOR_Y - 56, 76, 56),
                color=(90, 195, 130),
                scroll_style="parchment",
                interact_anim="inspect",
                prompt="바닥의 단서 조사하기",
                clue_id="clue_broken_pendant",
                lines=[
                    DialogueLine("prop", "복도 양탄자 모서리에 깨진 은빛 펜던트가 떨어져 있다."),
                    DialogueLine("player", "하녀 엘레나의 가족 사진과 함께 '자베르에게 복수하겠다'는 글귀가 새겨져 있어..."),
                ],
            ),
        ],
    )

    # --------------------------------------------------------------------------
    # [Room 3] 자베르 공작의 비밀 서재 (반전 단서 & 2차 퍼즐 배경)
    # --------------------------------------------------------------------------
    room_study = RoomData(
        room_id="duke_study",
        name="자베르 공작의 비밀 서재",
        bg_color=(28, 38, 34),
        floor_y=DEFAULT_FLOOR_Y,
        bg_image=bg_study,
        doors=[
            DoorData(
                door_id="door_study_to_corridor",
                rect=pygame.Rect(120, door_y, door_w, door_h),
                target_room_id="grand_corridor",
                spawn_x=600.0,
                label="성채 중앙 복도로 돌아가기 (위 방향키)",
            ),
        ],
        props=[
            PropData(
                prop_id="prop_secret_bookshelf",
                label="비밀 금고와 장부",
                rect=pygame.Rect(500, DEFAULT_FLOOR_Y - 90, 100, 90),
                color=(80, 180, 140),
                scroll_style="parchment",
                interact_anim="action",   # 책장 비밀 금고를 여는 모션
                prompt="비밀 양피지 장부 조사하기",
                clue_id="clue_secret_ledger",
                lines=[
                    DialogueLine("prop", "책장 뒤 숨겨진 금고를 열자 자베르 공작이 수년간 기록한 비밀 양피지 장부가 나왔다."),
                    DialogueLine("player", "이럴 수가... 악덕 귀족이라는 소문은 2왕자 측의 감시를 피하기 위한 위장이었어!"),
                    DialogueLine("player", "하녀의 가족을 구하려다 실패한 것도 자베르가 아니라 배후 귀족의 소행이었군."),
                ],
            ),
            PropData(
                prop_id="prop_puzzle_board_02",
                label="초지능 추론: 정보의 재해석",
                rect=pygame.Rect(880, DEFAULT_FLOOR_Y - 90, 114, 90),
                color=(245, 190, 75),
                scroll_style="gold",
                interact_anim="deduce",   # 초지능 추론 준비 모션
                prompt="초지능 진실 추론 퍼즐 시작하기",
                lines=[
                    DialogueLine("prop", "서재의 비밀 장부와 하녀 숙소의 지령서를 결합해 사건의 전제를 완전히 뒤집습니다."),
                    DialogueLine("player", "단순한 하녀의 복수극이 아니야. 모든 단서를 재해석해 진짜 흑막을 밝혀내자!"),
                ],
                puzzle_trigger=PuzzleTrigger(
                    puzzle_id="puzzle_truth_reversal_02",
                    required_clues=["clue_first_deduction", "clue_secret_ledger", "clue_second_prince_letter"],
                    reward_clue_id="clue_true_mastermind",
                    title="초지능 추론 : 정보의 재해석과 진짜 흑막",
                    question="수집한 단서 카드를 순서대로 클릭해 연결하여 감춰진 진실을 도출하십시오.",
                ),
            ),
        ],
    )

    # --------------------------------------------------------------------------
    # [Room 4] 하녀의 숙소 (가스라이팅 증거 발견 장소)
    # --------------------------------------------------------------------------
    room_maid = RoomData(
        room_id="maid_quarters",
        name="하녀의 숙소",
        bg_color=(34, 30, 46),
        floor_y=DEFAULT_FLOOR_Y,
        bg_image=bg_maid,
        doors=[
            DoorData(
                door_id="door_maid_to_corridor",
                rect=pygame.Rect(120, door_y, door_w, door_h),
                target_room_id="grand_corridor",
                spawn_x=1080.0,
                label="성채 중앙 복도로 돌아가기 (위 방향키)",
            ),
        ],
        props=[
            PropData(
                prop_id="prop_maid_desk",
                label="2왕자 파벌의 지령서",
                rect=pygame.Rect(660, DEFAULT_FLOOR_Y - 76, 96, 76),
                color=(150, 120, 210),
                scroll_style="parchment",
                interact_anim="inspect",
                prompt="협탁 위 비밀 지령서 조사하기",
                clue_id="clue_second_prince_letter",
                lines=[
                    DialogueLine("prop", "협탁 위에서 2왕자 파벌의 인장이 찍힌 양피지 지령서가 발견되었다."),
                    DialogueLine("player", "'네 가족을 죽인 원수는 자베르다. 이 약초를 그의 잔에 타라'..."),
                    DialogueLine("player", "하녀는 진범에게 철저히 속아 소모품으로 이용당한 거였어!"),
                ],
            ),
        ],
    )

    return {
        room_banquet.room_id: room_banquet,
        room_corridor.room_id: room_corridor,
        room_study.room_id: room_study,
        room_maid.room_id: room_maid,
    }


# ==============================================================================
# [7-2. 새 성채 맵]  구성도
#   눈 덮인 성 정원 & 정문 → 성 입구 복도(로비) → 대연회장(중앙 허브)
#       ├ 주방 / 하인 공간
#       ├ 귀빈실 복도 ─ 귀빈실 1호(사건 현장) · 2호(페이크 용의자) · 3호(흑막 귀족)
#       └ 영주의 집무실 ─(후반부 해금)→ 집무실 비밀 지하실
#
#   · 화면 한 장 = 방 하나 (1280x720 배경: assets/Map_Rooms/*.png)
#   · 문은 위 방향키(W/↑), 긴 복도는 화면 끝(left_exit / right_exit)으로 걸어가면 옆 화면으로 이어집니다.
#   · NPC/물건(props)은 비워 두었습니다. 나중에 각 방의 props 에 추가하세요.
#   · 배경 그림에 문이 이미 그려져 있어서 DoorData.visible=False (흰 상자 없이 상호작용 영역만 사용)
# ==============================================================================
MAP_ROOM_DIR = BASE_DIR / "assets" / "Map_Rooms"

# 귀빈실 1/2/3호에 쓸 배경 (다른 배경으로 바꾸려면 이 세 줄의 파일명만 서로 바꾸세요)
GUEST_ROOM_BG = {
    "guest_room_1": "guest_room_red.png",     # 1호 사건 현장(피해자 방): 책상 + 책장이 있는 붉은 방
    "guest_room_2": "guest_room_green.png",   # 2호 페이크 용의자 방: 거울 + 둥근 탁자가 있는 초록 방
    "guest_room_3": "guest_room_blue.png",    # 3호 흑막 귀족 방: 옷장 + 큰 창이 있는 푸른 방
}

SECRET_BASEMENT_DOOR_ID = "door_office_to_basement"
_MAP_SRC_W, _MAP_SRC_H = 2576.0, 1438.0       # 문 좌표를 잡을 때 기준으로 본 화면 크기
_MAP_FLOOR_Y = 655                            # 복도/방 바닥(카펫 위) - 캐릭터 발이 닿는 y


def _door_rect(x0: float, y0: float, x1: float, y1: float) -> pygame.Rect:
    """기준 화면(2576x1438) 좌표 → 게임 화면(1280x720) 좌표"""
    sx, sy = WIDTH / _MAP_SRC_W, HEIGHT / _MAP_SRC_H
    return pygame.Rect(round(x0 * sx), round(y0 * sy), round((x1 - x0) * sx), round((y1 - y0) * sy))


def _castle_map_specs() -> list[dict]:
    F = _MAP_FLOOR_Y
    east_door = _door_rect(1725, 440, 2120, 1215)         # 화면 오른쪽에 있는 문(복도 1·2호, 연회장 동쪽)
    guest_exit = _door_rect(110, 440, 500, 1215)          # 귀빈실 왼쪽 문
    return [
        # ---- 성 입구 복도(로비): 3화면
        dict(id="lobby_a", name="성 입구 복도(로비) ① 정문 안쪽", bg="lobby_a.png", floor=F, right="lobby_b", doors=[]),   # 정문(왼쪽 문)은 작동하지 않음
        dict(id="lobby_b", name="성 입구 복도(로비) ② 창가", bg="lobby_b.png", floor=F, left="lobby_a", right="lobby_c",
             doors=[dict(id="door_lobby_b_locked", rect=pygame.Rect(45, 260, 210, F - 260), to="lobby_b", locked=True,
                         label="잠긴 문 [W / ↑]", locked_msg="문이 잠겨 있다.")]),
        dict(id="lobby_c", name="성 입구 복도(로비) ③ 대연회장 앞", bg="lobby_c.png", floor=F, left="lobby_b", right="hall_w",
             doors=[dict(id="door_lobby_c_locked", rect=pygame.Rect(490, 200, 215, F - 200), to="lobby_c", locked=True,
                         label="잠긴 문 [W / ↑]", locked_msg="문이 잠겨 있다.")]),
        # ---- 대연회장(중앙 허브): 4화면
        dict(id="hall_w", name="대연회장 서쪽 (주방 문)", bg="hall_w.png", floor=F, left="lobby_c", right="hall_c",
             doors=[dict(id="door_hall_to_kitchen", rect=_door_rect(350, 665, 610, 1215), to="kitchen", back="door_kitchen_to_hall",
                         label="주방으로 가기 [W / ↑]")]),
        dict(id="hall_c", name="대연회장 (중앙 홀)", bg="hall_c.png", floor=F, left="hall_w", right="hall_e1", doors=[]),
        dict(id="hall_e1", name="대연회장 동쪽 (영주의 집무실 문)", bg="hall_e1.png", floor=F, left="hall_c", right="hall_e2",
             doors=[dict(id="door_hall_to_office", rect=east_door, to="lord_office_a", back="door_office_to_hall",
                         label="영주의 집무실로 들어가기 [W / ↑]")]),
        dict(id="hall_e2", name="대연회장 동쪽 끝 (귀빈실 통로)", bg="hall_e2.png", floor=F, left="hall_e1",
             doors=[dict(id="door_hall_to_guest", rect=_door_rect(640, 470, 1060, 1215), to="guest_c1", spawn=40.0,
                         label="귀빈실 복도로 가기 [W / ↑]")]),
        # ---- 주방 / 하인 공간
        dict(id="kitchen", name="주방", bg="kitchen.png", floor=665,
             doors=[dict(id="door_kitchen_to_hall", rect=_door_rect(2440, 560, 2576, 1290), to="hall_w", back="door_hall_to_kitchen",
                         label="대연회장으로 가기 [W / ↑]"),
                    dict(id="door_kitchen_to_servants", rect=_door_rect(60, 940, 680, 1335), to="servants", back="door_servants_to_kitchen",
                         label="하인 숙소로 내려가기 [W / ↑]")]),
        dict(id="servants", name="하인 숙소", bg="servants.png", floor=665,
             doors=[dict(id="door_servants_to_kitchen", rect=_door_rect(105, 560, 240, 1330), to="kitchen", back="door_kitchen_to_servants",
                         label="주방으로 올라가기 [W / ↑]")]),
        # ---- 귀빈실 복도: 3화면 (문 1 · 2 · 3)
        dict(id="guest_c1", name="귀빈실 복도 ① (1호실 앞)", bg="guest_c1.png", floor=F, left="hall_e2", right="guest_c2",
             doors=[dict(id="door_c1_to_room1", rect=east_door, to="guest_room_1", back="door_room1_to_corridor",
                         label="귀빈실 1호 [W / ↑]")]),
        dict(id="guest_c2", name="귀빈실 복도 ② (2호실 앞)", bg="guest_c2.png", floor=F, left="guest_c1", right="guest_c3",
             doors=[dict(id="door_c2_to_room2", rect=east_door, to="guest_room_2", back="door_room2_to_corridor",
                         label="귀빈실 2호 [W / ↑]")]),
        dict(id="guest_c3", name="귀빈실 복도 ③ (3호실 앞)", bg="guest_c3.png", floor=F, left="guest_c2",
             doors=[dict(id="door_c3_to_room3", rect=_door_rect(785, 440, 1180, 1215), to="guest_room_3", back="door_room3_to_corridor",
                         label="귀빈실 3호 [W / ↑]")]),
        # ---- 귀빈실 1 · 2 · 3호
        dict(id="guest_room_1", name="귀빈실 1호 (사건 현장: 피해자 방)", bg=GUEST_ROOM_BG["guest_room_1"], floor=F,
             doors=[dict(id="door_room1_to_corridor", rect=guest_exit, to="guest_c1", back="door_c1_to_room1", label="복도로 나가기 [W / ↑]")]),
        dict(id="guest_room_2", name="귀빈실 2호 (페이크 용의자 방)", bg=GUEST_ROOM_BG["guest_room_2"], floor=F,
             doors=[dict(id="door_room2_to_corridor", rect=guest_exit, to="guest_c2", back="door_c2_to_room2", label="복도로 나가기 [W / ↑]")]),
        dict(id="guest_room_3", name="귀빈실 3호 (흑막 귀족 방)", bg=GUEST_ROOM_BG["guest_room_3"], floor=F,
             doors=[dict(id="door_room3_to_corridor", rect=guest_exit, to="guest_c3", back="door_c3_to_room3", label="복도로 나가기 [W / ↑]")]),
        # ---- 영주의 집무실: 2화면 (입구 쪽은 해금 전/후 배경이 다름)
        dict(id="lord_office_a", name="영주의 집무실 (입구)", bg="office_a.png", alt_bg="office_a_open.png", floor=F, right="lord_office_b",
             doors=[dict(id="door_office_to_hall", rect=_door_rect(130, 440, 525, 1215), to="hall_e1", back="door_hall_to_office",
                         label="대연회장으로 나가기 [W / ↑]")],
             hidden=[dict(id=SECRET_BASEMENT_DOOR_ID, rect=_door_rect(780, 470, 1130, 1215), to="basement", back="door_basement_up",
                          label="비밀 지하실로 내려가기 [W / ↑]")]),
        dict(id="lord_office_b", name="영주의 집무실 (집무 책상)", bg="office_b.png", floor=F, left="lord_office_a", doors=[]),
        # ---- 집무실 비밀 지하실 (해금 후에만 도달)
        dict(id="basement", name="집무실 비밀 지하실", bg="basement.png", floor=645, color=(24, 28, 38),
             doors=[dict(id="door_basement_up", rect=_door_rect(230, 940, 690, 1300), to="lord_office_a", back=SECRET_BASEMENT_DOOR_ID,
                         label="집무실로 올라가기 [W / ↑]")]),
    ]


def _load_room_bg(filename: str) -> pygame.Surface | None:
    path = MAP_ROOM_DIR / filename
    if not path.exists():
        print(f"[맵] 배경 이미지 없음(단색으로 대체): {path}")
        return None
    img = pygame.image.load(str(path)).convert()
    if img.get_size() != (WIDTH, HEIGHT):
        img = pygame.transform.smoothscale(img, (WIDTH, HEIGHT))
    return img


def create_castle_rooms() -> dict[str, RoomData]:
    """새 성채 맵 (구성도 기준). 딕셔너리의 첫 방(lobby_a)이 게임 시작 방입니다."""
    has_display = pygame.display.get_init() and pygame.display.get_surface() is not None
    draw_w = PLAYER_DRAW_W
    specs = _castle_map_specs()

    door_rects: dict[str, pygame.Rect] = {}               # 문 id → 위치 (도착 지점 계산용)
    for spec in specs:
        for d in spec["doors"] + spec.get("hidden", []):
            door_rects[d["id"]] = d["rect"]

    def make_door(d: dict) -> DoorData:
        back_rect = door_rects.get(d.get("back", ""))
        spawn = float(back_rect.centerx - draw_w // 2) if back_rect is not None else float(d.get("spawn", 120.0))
        spawn = max(0.0, min(float(WIDTH - draw_w), spawn))      # 화면 안으로 보정
        return DoorData(door_id=d["id"], rect=d["rect"], target_room_id=d["to"], spawn_x=spawn,
                        label=d["label"], visible=False,
                        arrive_cx=float(back_rect.centerx) if back_rect is not None else None,
                        locked=d.get("locked", False), locked_message=d.get("locked_msg", "문이 잠겨 있다."))

    rooms: dict[str, RoomData] = {}
    for spec in specs:
        rooms[spec["id"]] = RoomData(
            room_id=spec["id"],
            name=spec["name"],
            bg_color=spec.get("color", (60, 80, 108)),
            floor_y=spec["floor"],
            doors=[make_door(d) for d in spec["doors"]],
            props=[],
            bg_image=_load_room_bg(spec["bg"]) if has_display else None,
            left_exit=spec.get("left"),
            right_exit=spec.get("right"),
            alt_bg_image=_load_room_bg(spec["alt_bg"]) if (has_display and spec.get("alt_bg")) else None,
            hidden_doors=[make_door(d) for d in spec.get("hidden", [])],
        )
    return rooms


def unlock_secret_basement(rooms: dict[str, RoomData]) -> bool:
    """[후반부 퍼즐/열쇠 해금 시 호출] 집무실 책장이 밀려 비밀 계단이 드러나고, 지하실로 가는 문이 생깁니다."""
    office = rooms.get("lord_office_a")
    if office is None or not office.hidden_doors:
        return False
    if office.alt_bg_image is not None:
        office.bg_image = office.alt_bg_image
    office.doors.extend(office.hidden_doors)
    office.hidden_doors = []
    return True


# ==============================================================================
# [8. Gangsters_1 캐릭터 + 맵 + 양피지 말풍선 & 퍼즐 게임 통합 테스트 실행기]
# ==============================================================================
def wrap_text(text: str, font: pygame.font.Font, max_width: int) -> list[str]:
    words = text.split(" ")
    lines: list[str] = []
    current = ""
    for w in words:
        test = f"{current} {w}".strip()
        if font.size(test)[0] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = w
    if current:
        lines.append(current)
    return lines or [text]


class MapTestRunner:
    """Gangsters_1 스프라이트 시트 전체와 상호작용을 완벽히 맞춘 통합 테스트 뷰어"""

    def __init__(self, screen: pygame.Surface, font: pygame.font.Font, small_font: pygame.font.Font, title_font: pygame.font.Font):
        self.screen = screen
        self.font = font
        self.small_font = small_font
        self.title_font = title_font

        self.scroll_ui = load_scroll_ui_assets()
        self.rooms = create_legacy_castle_rooms()
        self.clue_catalog = dict(CASTLE_CLUE_CATALOG)

        # 올려주신 이미지(Gangsters_1) 캐릭터를 기본 캐릭터로 고정 로드
        self.animator = load_gangsters_animator(GANGSTER_CHAR_DIR)

        self.current_room_id = "banquet_hall"
        self.draw_w, self.draw_h = self.animator.get_current_frame().get_size()
        self.player_x = 180.0
        self.player_y = float(self.current_room.floor_y - self.draw_h)

        self.active_prop: PropData | None = None
        self.dialogue_index: int | None = None
        self.collected_clues: list[str] = []
        self.selected_clue_idx: int = 0
        self.status_banner = "방향키: 걷기 | 쉬프트+방향키: 달리기 | 위 방향키: 문 이동 | 조사 및 추론: 상호작용 키 | 단서 기록장 열기"

        self.show_debug_grid = False
        self.inventory_open = False

        self.active_puzzle: PuzzleTrigger | None = None
        self.puzzle_card_rects: list[tuple[str, pygame.Rect]] = []
        self.puzzle_linked_clues: list[str] = []
        self.mouse_pos = (0, 0)

    @property
    def current_room(self) -> RoomData:
        return self.rooms[self.current_room_id]

    def _raw_player_rect(self) -> pygame.Rect:
        """MainStory_game.py 와 동일한 256x256 전체 스프라이트 사각형"""
        return pygame.Rect(int(self.player_x), int(self.player_y), self.draw_w, self.draw_h)

    def player_hitbox(self) -> pygame.Rect:
        """Gangsters_1 캐릭터(256x256)의 넓은 투명 여백을 제외한 실제 몸통 충돌 박스 (문/오브젝트 상호작용 정밀도 향상)"""
        sprite = self.animator.get_current_frame()
        bbox = sprite.get_bounding_rect()
        if bbox.width > 0 and bbox.height > 0:
            return pygame.Rect(int(self.player_x) + bbox.x, int(self.player_y) + bbox.y, bbox.width, bbox.height)
        return self._raw_player_rect()

    def find_nearby_door(self) -> DoorData | None:
        p_rect = self.player_hitbox()
        for door in self.current_room.doors:
            if p_rect.colliderect(door.rect):
                return door
        return None

    def find_nearby_prop(self) -> PropData | None:
        p_rect = self.player_hitbox()
        for prop in self.current_room.props:
            if p_rect.colliderect(prop.rect):
                return prop
        return None

    def switch_room(self, target_room_id: str, spawn_x: float) -> None:
        if target_room_id not in self.rooms:
            return
        self.current_room_id = target_room_id
        target_room = self.current_room
        self.player_x = max(0.0, min(float(WIDTH - self.draw_w), spawn_x))
        self.player_y = float(target_room.floor_y - self.draw_h)
        self.animator.set_state("idle")
        self.active_prop = None
        self.dialogue_index = None
        self.status_banner = f"현재 위치 : {target_room.name}"

    def register_clue(self, clue_id: str) -> None:
        if clue_id and clue_id not in self.collected_clues:
            self.collected_clues.append(clue_id)
            title = self.clue_catalog[clue_id].title if clue_id in self.clue_catalog else "새로운 단서"
            self.status_banner = f"새로운 단서 획득 : [{title}] (단서 기록장에서 확인 가능)"

    def start_puzzle_mode(self, trigger: PuzzleTrigger) -> None:
        self.active_puzzle = trigger
        self.puzzle_linked_clues = []

    def complete_active_puzzle(self) -> None:
        if self.active_puzzle is None:
            return
        if self.active_puzzle.reward_clue_id:
            self.register_clue(self.active_puzzle.reward_clue_id)
            reward_title = self.clue_catalog[self.active_puzzle.reward_clue_id].title
            self.status_banner = f"초지능 추론 성공! 도출된 진실 : [{reward_title}]"
        self.active_puzzle = None
        self.puzzle_linked_clues = []
        self.animator.set_state("idle")

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEMOTION:
            self.mouse_pos = event.pos
            return

        # 1) 퍼즐 화면에서 마우스로 단서 카드 클릭 시 연결
        if self.active_puzzle is not None and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for cid, c_rect in self.puzzle_card_rects:
                if c_rect.collidepoint(event.pos):
                    if cid in self.puzzle_linked_clues:
                        self.puzzle_linked_clues.remove(cid)
                    else:
                        self.puzzle_linked_clues.append(cid)
                    return

        if event.type != pygame.KEYDOWN:
            return

        # 2) 퍼즐 화면 키보드 조작
        if self.active_puzzle is not None:
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.complete_active_puzzle()
            elif event.key == pygame.K_ESCAPE:
                self.status_banner = "초지능 추론을 잠시 보류하고 탐색 화면으로 돌아왔습니다."
                self.active_puzzle = None
                self.puzzle_linked_clues = []
                self.animator.set_state("idle")
            return

        # 3) 일반 탐색 단축키
        if event.key == pygame.K_F2:
            self.show_debug_grid = not self.show_debug_grid
            return

        if event.key == pygame.K_i and self.dialogue_index is None:
            self.inventory_open = not self.inventory_open
            return

        if self.inventory_open:
            if event.key == pygame.K_ESCAPE:
                self.inventory_open = False
            elif event.key in (pygame.K_UP, pygame.K_w) and self.collected_clues:
                self.selected_clue_idx = (self.selected_clue_idx - 1) % len(self.collected_clues)
            elif event.key in (pygame.K_DOWN, pygame.K_s) and self.collected_clues:
                self.selected_clue_idx = (self.selected_clue_idx + 1) % len(self.collected_clues)
            return

        room_hotkeys = {
            pygame.K_1: ("banquet_hall", 200.0),
            pygame.K_2: ("grand_corridor", 200.0),
            pygame.K_3: ("duke_study", 200.0),
            pygame.K_4: ("maid_quarters", 200.0),
        }
        if event.key in room_hotkeys and self.dialogue_index is None:
            r_id, sx = room_hotkeys[event.key]
            self.switch_room(r_id, sx)
            return

        # 4) 문 이동 (W / ↑)
        near_door = self.find_nearby_door()
        if event.key in (pygame.K_w, pygame.K_UP) and near_door is not None and self.dialogue_index is None:
            self.switch_room(near_door.target_room_id, near_door.spawn_x)
            return

        # 5) 오브젝트 조사 (E) - Gangsters_1 캐릭터가 오브젝트 방향을 바라보며 전용 조사 모션 재생!
        near_prop = self.find_nearby_prop()
        if event.key == pygame.K_e:
            if self.dialogue_index is None and near_prop is not None:
                self.active_prop = near_prop
                self.dialogue_index = 0

                # 캐릭터가 조사 대상 오브젝트 쪽을 자연스럽게 바라보도록 방향 정렬 후 조사 애니메이션 재생
                p_center = self.player_hitbox().centerx
                look_dir = "right" if near_prop.rect.centerx >= p_center else "left"
                self.animator.set_state(near_prop.interact_anim, look_dir)

                if near_prop.clue_id:
                    self.register_clue(near_prop.clue_id)
                return

            if self.dialogue_index is not None and self.active_prop is not None:
                if self.dialogue_index + 1 < len(self.active_prop.lines):
                    self.dialogue_index += 1
                    return

                trigger = self.active_prop.puzzle_trigger
                self.active_prop = None
                self.dialogue_index = None
                self.animator.set_state("idle")
                if trigger is not None:
                    self.start_puzzle_mode(trigger)
                return

        if event.key == pygame.K_ESCAPE and self.dialogue_index is not None:
            self.active_prop = None
            self.dialogue_index = None
            self.animator.set_state("idle")

    def update(self, dt: float) -> None:
        if self.active_puzzle is not None or self.inventory_open:
            self.animator.set_state("idle")
            self.animator.update(dt)
            return

        near_prop = self.find_nearby_prop()
        if self.dialogue_index is not None and (self.active_prop is None or near_prop is not self.active_prop):
            self.active_prop = None
            self.dialogue_index = None
            self.animator.set_state("idle")

        # 조사 대사가 진행 중일 때는 캐릭터가 지정된 상호작용 모션(Idle_2 / Recharge / Attack_1)을 계속 유지
        if self.dialogue_index is not None and self.active_prop is not None:
            self.animator.update(dt)
            return

        keys = pygame.key.get_pressed()
        move_x = 0.0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            move_x -= 1.0
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            move_x += 1.0

        is_running = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
        speed = RUN_SPEED if is_running else MOVE_SPEED
        move_anim = "run" if is_running else "walk"

        if move_x < 0:
            self.animator.set_state(move_anim, "left")
        elif move_x > 0:
            self.animator.set_state(move_anim, "right")
        else:
            self.animator.set_state("idle")

        self.player_x += move_x * speed * dt
        self.player_x = max(0.0, min(float(WIDTH - self.draw_w), self.player_x))
        self.player_y = float(self.current_room.floor_y - self.draw_h)
        self.animator.update(dt)

    # --------------------------------------------------------------------------
    # [렌더링 영역] - Gangsters_1 머리 위/오브젝트 위 양피지 말풍선 & 퍼즐 보드
    # --------------------------------------------------------------------------
    def _draw_check_icon(self, center: tuple[int, int], color: tuple[int, int, int]) -> None:
        cx, cy = center
        pygame.draw.circle(self.screen, color, (cx, cy), 11, 2)
        pygame.draw.lines(self.screen, color, False, [(cx - 5, cy), (cx - 1, cy + 4), (cx + 6, cy - 4)], 2)

    def _draw_diamond_icon(self, center: tuple[int, int], color: tuple[int, int, int], radius: int = 7) -> None:
        cx, cy = center
        pts = [(cx, cy - radius), (cx + radius, cy), (cx, cy + radius), (cx - radius, cy)]
        pygame.draw.polygon(self.screen, color, pts)

    def _draw_room_background(self, room: RoomData) -> None:
        if room.bg_image is not None:
            self.screen.blit(room.bg_image, (0, 0))
        else:
            self.screen.fill(room.bg_color)
            pygame.draw.line(self.screen, (175, 170, 190), (0, room.floor_y), (WIDTH, room.floor_y), 3)

    def _draw_prop_with_scroll_icon(self, prop: PropData, is_near: bool) -> None:
        if is_near:
            glow = pygame.Surface((prop.rect.width + 20, prop.rect.height + 20), pygame.SRCALPHA)
            pygame.draw.rect(glow, (255, 230, 120, 90), glow.get_rect(), border_radius=12)
            self.screen.blit(glow, (prop.rect.x - 10, prop.rect.y - 10))

        pedestal_rect = pygame.Rect(prop.rect.x, prop.rect.y + prop.rect.height // 2, prop.rect.width, prop.rect.height // 2)
        pygame.draw.rect(self.screen, (45, 38, 52), pedestal_rect, border_radius=6)
        pygame.draw.rect(self.screen, (160, 145, 120), pedestal_rect, 2, border_radius=6)

        icon_w, icon_h = prop.rect.width, int(prop.rect.height * 0.72)
        scroll_surf = None
        if prop.scroll_style == "gold":
            scroll_surf = self.scroll_ui.get_gold((icon_w, icon_h))
        elif prop.scroll_style == "parchment":
            scroll_surf = self.scroll_ui.get_parchment((icon_w, icon_h))

        if scroll_surf is not None:
            self.screen.blit(scroll_surf, (prop.rect.x, prop.rect.y))
        else:
            pygame.draw.rect(self.screen, prop.color, prop.rect, border_radius=6)

        if is_near:
            pygame.draw.rect(self.screen, (255, 240, 130), prop.rect, 2, border_radius=8)

        title_text = prop.label
        lbl_surf = self.small_font.render(title_text, True, (255, 245, 215) if is_near else (220, 225, 235))
        lbl_bg = pygame.Surface((lbl_surf.get_width() + 12, lbl_surf.get_height() + 4), pygame.SRCALPHA)
        lbl_bg.fill((15, 12, 20, 170))
        lx = prop.rect.centerx - lbl_bg.get_width() // 2
        ly = prop.rect.bottom + 4
        self.screen.blit(lbl_bg, (lx, ly))
        self.screen.blit(lbl_surf, (lx + 6, ly + 2))

        if is_near and self.dialogue_index is None:
            p_surf = self.font.render(prop.prompt, True, (60, 25, 10))
            pad_w, pad_h = p_surf.get_width() + 36, p_surf.get_height() + 18
            px = prop.rect.centerx - pad_w // 2
            py = prop.rect.top - pad_h - 10
            tag_bg = (
                self.scroll_ui.get_gold((pad_w, pad_h))
                if prop.scroll_style == "gold"
                else self.scroll_ui.get_parchment((pad_w, pad_h))
            )
            if tag_bg is not None:
                self.screen.blit(tag_bg, (px, py))
            else:
                pygame.draw.rect(self.screen, (240, 225, 190), (px, py, pad_w, pad_h), border_radius=6)
            self.screen.blit(p_surf, (px + 18, py + 9))

    def _draw_gangster_speech_scroll(
        self,
        prop: PropData,
        line: DialogueLine,
        idx: int,
        total: int,
        current_sprite: pygame.Surface,
    ) -> None:
        """
        MainStory_game.py 의 2단계 말풍선 방식(오브젝트 위 → Gangsters_1 캐릭터 모자 바로 위)과
        업로드해주신 양피지 두루마리 이미지를 결합하여 렌더링!
        """
        raw_rect = self._raw_player_rect()
        if line.speaker == "player":
            anchor_rect = get_character_head_anchor(raw_rect, current_sprite)
            use_gold = True
            speaker_tag = "수사관의 추론"
        else:
            anchor_rect = prop.rect
            use_gold = prop.scroll_style == "gold"
            speaker_tag = f"{prop.label} 조사"

        # 말풍선 텍스트 줄바꿈 계산
        max_text_w = 460
        wrapped = wrap_text(line.text, self.font, max_text_w)
        text_w = max(self.font.size(w)[0] for w in wrapped)
        header_text = f"{speaker_tag} ({idx + 1}/{total})"
        header_w = self.small_font.size(header_text)[0] + 30

        box_w = max(340, min(620, max(text_w, header_w) + 130))
        box_h = max(125, len(wrapped) * 28 + 86)

        box_x = anchor_rect.centerx - box_w // 2
        box_x = max(16, min(WIDTH - box_w - 16, box_x))
        box_y = max(76, anchor_rect.top - box_h - 16)

        scroll_bg = self.scroll_ui.get_gold((box_w, box_h)) if use_gold else self.scroll_ui.get_parchment((box_w, box_h))
        if scroll_bg is not None:
            self.screen.blit(scroll_bg, (box_x, box_y))
        else:
            pygame.draw.rect(self.screen, (235, 215, 175), (box_x, box_y, box_w, box_h), border_radius=10)

        # 말풍선 꼬리(화살표)를 캐릭터 모자 위 또는 오브젝트 위로 연결
        tail_x = max(box_x + 40, min(box_x + box_w - 40, anchor_rect.centerx))
        tail_tip = (anchor_rect.centerx, max(box_y + box_h + 2, anchor_rect.top - 4))
        tail_left = (tail_x - 10, box_y + box_h - 14)
        tail_right = (tail_x + 10, box_y + box_h - 14)
        tail_col = (215, 160, 75) if use_gold else (235, 218, 185)
        border_col = (110, 65, 25)
        pygame.draw.polygon(self.screen, tail_col, [tail_left, tail_right, tail_tip])
        pygame.draw.polygon(self.screen, border_col, [tail_left, tail_right, tail_tip], 2)

        ink_title = (85, 30, 15)
        ink_body = (40, 24, 15)

        self._draw_diamond_icon((box_x + 62, box_y + 34), ink_title, radius=5)
        h_surf = self.small_font.render(header_text, True, ink_title)
        self.screen.blit(h_surf, (box_x + 74, box_y + 24))

        for i, wline in enumerate(wrapped):
            t_surf = self.font.render(wline, True, ink_body)
            self.screen.blit(t_surf, (box_x + 62, box_y + 50 + i * 28))

    def _draw_puzzle_game_screen(self, trigger: PuzzleTrigger) -> None:
        inner = self.scroll_ui.draw_puzzle_board_background(self.screen, board_size=(1140, 650))

        ink_dark = (55, 22, 10)
        ink_sub = (95, 45, 20)
        ink_green = (20, 105, 45)
        ink_red = (155, 30, 25)

        self._draw_diamond_icon((inner.x + 24, inner.y + 32), ink_dark, radius=8)
        title_surf = self.title_font.render(trigger.title, True, ink_dark)
        self.screen.blit(title_surf, (inner.x + 42, inner.y + 16))

        q_surf = self.font.render(trigger.question, True, ink_sub)
        self.screen.blit(q_surf, (inner.x + 42, inner.y + 54))

        pygame.draw.line(self.screen, (160, 110, 50), (inner.x + 20, inner.y + 90), (inner.right - 20, inner.y + 90), 2)

        req_clues = trigger.required_clues
        card_count = max(1, len(req_clues))
        card_w = min(260, (inner.width - 80) // card_count - 20)
        card_h = 175
        total_cards_w = card_count * card_w + (card_count - 1) * 36
        start_x = inner.centerx - total_cards_w // 2
        card_y = inner.y + 125

        self.puzzle_card_rects = []
        card_centers: list[tuple[int, int]] = []

        for i, cid in enumerate(req_clues):
            cx = start_x + i * (card_w + 36)
            crect = pygame.Rect(cx, card_y, card_w, card_h)
            self.puzzle_card_rects.append((cid, crect))
            if cid in self.puzzle_linked_clues:
                card_centers.append(crect.center)

        if len(card_centers) >= 2:
            pygame.draw.lines(self.screen, (185, 35, 30), False, card_centers, 5)

        for i, (cid, crect) in enumerate(self.puzzle_card_rects):
            owned = cid in self.collected_clues
            is_linked = cid in self.puzzle_linked_clues
            is_hover = crect.collidepoint(self.mouse_pos)
            cdata = self.clue_catalog.get(cid)
            c_title = cdata.title if cdata else "수사 단서"
            c_summary = cdata.summary if cdata else ""

            card_bg = self.scroll_ui.get_parchment((crect.width, crect.height))
            if card_bg is not None:
                self.screen.blit(card_bg, (crect.x, crect.y))
            else:
                pygame.draw.rect(self.screen, (245, 232, 200), crect, border_radius=10)

            border_color = (200, 45, 35) if is_linked else ((255, 235, 120) if is_hover else (140, 105, 65))
            pygame.draw.rect(self.screen, border_color, crect, 3 if (is_linked or is_hover) else 1, border_radius=10)

            pygame.draw.circle(self.screen, (185, 35, 30) if is_linked else (120, 95, 70), (crect.centerx, crect.top + 16), 7)
            self._draw_check_icon((crect.x + 28, crect.y + 42), ink_green if owned else ink_red)

            t_surf = self.font.render(c_title, True, ink_dark)
            self.screen.blit(t_surf, (crect.x + 46, crect.y + 28))

            wrapped_desc = wrap_text(c_summary, self.small_font, crect.width - 44)
            for line_idx, dline in enumerate(wrapped_desc[:3]):
                d_surf = self.small_font.render(dline, True, (65, 45, 30))
                self.screen.blit(d_surf, (crect.x + 22, crect.y + 68 + line_idx * 22))

            status_label = "단서 연결됨" if is_linked else ("단서 확보됨 (클릭하여 연결)" if owned else "단서 미확보")
            st_surf = self.small_font.render(status_label, True, ink_green if (owned or is_linked) else ink_red)
            self.screen.blit(st_surf, (crect.centerx - st_surf.get_width() // 2, crect.bottom - 28))

        result_box = pygame.Rect(inner.x + 40, inner.bottom - 140, inner.width - 80, 74)
        pygame.draw.rect(self.screen, (242, 222, 178), result_box, border_radius=10)
        pygame.draw.rect(self.screen, (145, 95, 45), result_box, 2, border_radius=10)

        reward_data = self.clue_catalog.get(trigger.reward_clue_id or "")
        reward_title = reward_data.title if reward_data else "사건의 진실"

        all_linked = len(self.puzzle_linked_clues) >= len(req_clues)
        if all_linked:
            res_text = f"도출된 결론 : {reward_title}"
            res_col = (145, 25, 20)
        else:
            res_text = f"위 단서 카드를 마우스로 클릭해 연결하거나 스페이스바를 눌러 결론을 도출하십시오. ({len(self.puzzle_linked_clues)}/{len(req_clues)} 연결됨)"
            res_col = ink_sub

        res_surf = self.font.render(res_text, True, res_col)
        self.screen.blit(res_surf, (result_box.centerx - res_surf.get_width() // 2, result_box.centery - res_surf.get_height() // 2))

        guide = self.font.render("마우스 클릭 : 단서 카드 연결   |   스페이스바 / 엔터 : 추론 완료   |   이스케이프 : 돌아가기", True, ink_dark)
        self.screen.blit(guide, (inner.centerx - guide.get_width() // 2, inner.bottom - 44))

    def _draw_parchment_inventory(self) -> None:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 10, 16, 205))
        self.screen.blit(overlay, (0, 0))

        pw, ph = 1020, 560
        px, py = (WIDTH - pw) // 2, (HEIGHT - ph) // 2
        parch_bg = self.scroll_ui.get_parchment((pw, ph))
        if parch_bg is not None:
            self.screen.blit(parch_bg, (px, py))
        else:
            pygame.draw.rect(self.screen, (242, 230, 205), (px, py, pw, ph), border_radius=14)

        ink_title = (75, 35, 20)
        ink_body = (45, 30, 20)

        self._draw_diamond_icon((px + 118, py + 94), ink_title, radius=7)
        header = self.title_font.render(
            f"수사관의 양피지 단서 기록장 ({len(self.collected_clues)}개 수집)   |   위/아래 방향키로 선택",
            True,
            ink_title,
        )
        self.screen.blit(header, (px + 134, py + 78))
        pygame.draw.line(self.screen, (165, 135, 105), (px + 105, py + 116), (px + pw - 105, py + 116), 2)

        if not self.collected_clues:
            empty = self.font.render("아직 기록된 단서가 없습니다. 성채의 방들을 돌아다니며 단서를 조사하세요.", True, (110, 85, 65))
            self.screen.blit(empty, (px + 115, py + 160))
            return

        self.selected_clue_idx = max(0, min(self.selected_clue_idx, len(self.collected_clues) - 1))

        for idx, cid in enumerate(self.collected_clues):
            cdata = self.clue_catalog.get(cid)
            title = cdata.title if cdata else "단서"
            is_sel = idx == self.selected_clue_idx
            row_rect = pygame.Rect(px + 105, py + 132 + idx * 44, 360, 38)
            if is_sel:
                pygame.draw.rect(self.screen, (215, 185, 135), row_rect, border_radius=6)
                pygame.draw.rect(self.screen, (115, 65, 30), row_rect, 2, border_radius=6)
            lbl = self.font.render(f"{idx + 1}. {title}", True, ink_title if is_sel else ink_body)
            self.screen.blit(lbl, (row_rect.x + 12, row_rect.y + 6))

        sel_cid = self.collected_clues[self.selected_clue_idx]
        sel_data = self.clue_catalog.get(sel_cid)
        detail_x = px + 495
        detail_y = py + 136
        detail_w = pw - 610

        if sel_data:
            self._draw_diamond_icon((detail_x + 8, detail_y + 16), (95, 30, 15), radius=6)
            t_surf = self.title_font.render(sel_data.title, True, (95, 30, 15))
            loc_surf = self.small_font.render(f"발견 장소 : {sel_data.found_at}", True, (115, 85, 65))
            self.screen.blit(t_surf, (detail_x + 22, detail_y))
            self.screen.blit(loc_surf, (detail_x, detail_y + 38))
            pygame.draw.line(self.screen, (180, 155, 125), (detail_x, detail_y + 66), (detail_x + detail_w, detail_y + 66), 1)

            wrapped_sum = wrap_text(sel_data.summary, self.font, detail_w)
            for i, sline in enumerate(wrapped_sum):
                s_surf = self.font.render(sline, True, ink_body)
                self.screen.blit(s_surf, (detail_x, detail_y + 82 + i * 34))

    def _draw_debug_overlay(self, room: RoomData) -> None:
        for x in range(0, WIDTH, 100):
            pygame.draw.line(self.screen, (90, 95, 115), (x, room.floor_y - 8), (x, room.floor_y + 8), 1)
            lbl = self.small_font.render(f"{x}", True, (170, 175, 195))
            self.screen.blit(lbl, (x + 2, room.floor_y + 10))

        mx, my = self.mouse_pos
        mouse_info = self.small_font.render(
            f"마우스 위치: ({mx}, {my}) | 바닥 높이: {room.floor_y} | 캐릭터 위치: {int(self.player_x)}",
            True,
            (255, 220, 130),
        )
        self.screen.blit(mouse_info, (20, HEIGHT - 28))

    def _draw_medieval_puzzle_door(self, door: DoorData, is_near: bool) -> None:
        """단순 사각형 대신 중세 성채의 석조 아치, 철제 징, 황금 열쇠구멍/퍼즐 문양이 새겨진 고풍스러운 문을 렌더링"""
        r = door.rect
        arch_radius = r.width // 2

        # 1) 외곽 석조 아치 프레임 (Stone Archway)
        outer = r.inflate(22, 14)
        outer.bottom = r.bottom
        pygame.draw.rect(
            self.screen,
            (88, 84, 96) if not is_near else (125, 115, 95),
            outer,
            border_top_left_radius=arch_radius + 11,
            border_top_right_radius=arch_radius + 11,
        )
        pygame.draw.rect(
            self.screen,
            (255, 220, 105) if is_near else (48, 44, 56),
            outer,
            3,
            border_top_left_radius=arch_radius + 11,
            border_top_right_radius=arch_radius + 11,
        )

        # 아치 꼭대기 쐐기돌(Keystone) 장식
        keystone = pygame.Rect(r.centerx - 12, outer.top - 4, 24, 18)
        pygame.draw.rect(self.screen, (115, 110, 125), keystone, border_radius=3)
        pygame.draw.rect(self.screen, (255, 220, 105) if is_near else (55, 50, 65), keystone, 2, border_radius=3)

        # 2) 짙은 참나무 이중 문짝 (Dark Oak Double Door)
        pygame.draw.rect(
            self.screen,
            (54, 34, 22),
            r,
            border_top_left_radius=arch_radius,
            border_top_right_radius=arch_radius,
        )

        # 나무 결 세로 판자선 & 중앙 맞물림선
        for px in range(r.left + 14, r.right - 10, 14):
            pygame.draw.line(self.screen, (38, 22, 14), (px, r.top + 24), (px, r.bottom - 4), 1)
        pygame.draw.line(self.screen, (28, 16, 10), (r.centerx, r.top + 8), (r.centerx, r.bottom), 3)

        # 3) 철제 경첩 밴드 (Iron Straps & Rivets)
        for band_y in (r.top + 52, r.bottom - 38):
            band_rect = pygame.Rect(r.left + 4, band_y, r.width - 8, 10)
            pygame.draw.rect(self.screen, (45, 48, 56), band_rect, border_radius=2)
            pygame.draw.rect(self.screen, (25, 28, 34), band_rect, 1, border_radius=2)
            for rx in (r.left + 12, r.left + 26, r.right - 26, r.right - 12):
                pygame.draw.circle(self.screen, (155, 160, 175), (rx, band_y + 5), 2)

        # 4) 상단 아치 중앙의 추리 퍼즐 문장 (Golden Mystery Crest)
        crest_center = (r.centerx, r.top + 28)
        crest_col = (255, 225, 110) if is_near else (175, 145, 75)
        pygame.draw.circle(self.screen, (32, 22, 18), crest_center, 13)
        pygame.draw.circle(self.screen, crest_col, crest_center, 13, 2)
        self._draw_diamond_icon(crest_center, crest_col, radius=6)

        # 5) 양쪽 황동 고리 손잡이와 열쇠구멍 (Brass Ring Knockers)
        for hx in (r.centerx - 12, r.centerx + 12):
            hy = r.centery + 10
            pygame.draw.circle(self.screen, (40, 28, 18), (hx, hy), 6)
            pygame.draw.circle(self.screen, (235, 195, 85) if is_near else (185, 150, 65), (hx, hy + 3), 5, 2)

        # 문 테두리 마감
        pygame.draw.rect(
            self.screen,
            (255, 225, 100) if is_near else (95, 70, 48),
            r,
            2,
            border_top_left_radius=arch_radius,
            border_top_right_radius=arch_radius,
        )

        # 6) 문 앞에 섰을 때 양피지 스타일 이동 안내표 표시
        if is_near and self.dialogue_index is None and not self.inventory_open:
            prompt_surf = self.font.render(door.label, True, (60, 25, 10))
            pad_w, pad_h = prompt_surf.get_width() + 36, prompt_surf.get_height() + 18
            px = r.centerx - pad_w // 2
            py = outer.top - pad_h - 10
            scroll_tag = self.scroll_ui.get_parchment((pad_w, pad_h))
            if scroll_tag is not None:
                self.screen.blit(scroll_tag, (px, py))
            else:
                pygame.draw.rect(self.screen, (240, 225, 190), (px, py, pad_w, pad_h), border_radius=6)
            self.screen.blit(prompt_surf, (px + 18, py + 9))

    def draw(self) -> None:
        room = self.current_room
        near_door = self.find_nearby_door()
        near_prop = self.find_nearby_prop()

        self._draw_room_background(room)

        for door in room.doors:
            is_near = near_door is not None and near_door.door_id == door.door_id
            self._draw_medieval_puzzle_door(door, is_near)

        for prop in room.props:
            is_near = near_prop is not None and near_prop.prop_id == prop.prop_id
            self._draw_prop_with_scroll_icon(prop, is_near)

        # Gangsters_1 캐릭터 렌더링
        current_sprite = self.animator.get_current_frame()
        self.screen.blit(current_sprite, (int(self.player_x), int(self.player_y)))

        # 대사 진행 중일 때: 오브젝트 위 또는 Gangsters_1 캐릭터 모자 바로 위에 양피지 말풍선 표시
        if self.dialogue_index is not None and self.active_prop is not None:
            line = self.active_prop.lines[self.dialogue_index]
            self._draw_gangster_speech_scroll(
                self.active_prop,
                line,
                self.dialogue_index,
                len(self.active_prop.lines),
                current_sprite,
            )

        hud_bg = pygame.Surface((WIDTH - 24, 68), pygame.SRCALPHA)
        hud_bg.fill((12, 14, 22, 175))
        self.screen.blit(hud_bg, (12, 10))

        self._draw_diamond_icon((28, 30), (245, 215, 125), radius=6)
        hud1 = self.font.render(
            f"장소 : {room.name}   |   수집한 단서 : {len(self.collected_clues)}개   |   방 바로 이동 : 숫자 1~4",
            True,
            (245, 240, 225),
        )
        self.screen.blit(hud1, (42, 16))

        if self.status_banner:
            hud2 = self.small_font.render(self.status_banner, True, (255, 225, 145))
            self.screen.blit(hud2, (24, 46))

        if self.show_debug_grid:
            self._draw_debug_overlay(room)

        if self.active_puzzle is not None:
            self._draw_puzzle_game_screen(self.active_puzzle)

        if self.inventory_open:
            self._draw_parchment_inventory()


def run_map_test() -> None:
    pygame.init()
    fullscreen = START_FULLSCREEN
    screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.FULLSCREEN if fullscreen else 0)
    pygame.display.set_caption("중세 추리 어드벤처 - 성채 탐색 및 초지능 퍼즐")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("malgungothic", 20)
    title_font = pygame.font.SysFont("malgungothic", 23, bold=True)
    small_font = pygame.font.SysFont("malgungothic", 15)

    runner = MapTestRunner(screen, font, small_font, title_font)

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
                fullscreen = not fullscreen
                screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.FULLSCREEN if fullscreen else 0)
                runner.screen = screen
            else:
                runner.handle_event(event)

        runner.update(dt)
        runner.draw()
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    run_map_test()
