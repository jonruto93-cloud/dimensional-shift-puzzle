from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Protocol
import pygame


# ==============================================================================
# [공통 설정 영역] - 기준 해상도(1280x720) 및 전체화면/물리/애니메이션 상수
# ==============================================================================
WIDTH, HEIGHT = 1280, 720
FPS = 60
START_FULLSCREEN = False   # 개발 중엔 창 모드 (F11로 전체화면 전환)
DEFAULT_FLOOR_Y = 690          # 캐릭터 발이 닿는 지면 (돌바닥 위). 발 위치가 어색하면 이 값만 조절
MOVE_SPEED = 260.0
CAMERA_LERP = 8.0              # 카메라 추적 부드러움 (클수록 빠르게 따라감)

FRAME_W = 128
FRAME_H = 128
SCALE = 4.0                    # 캐릭터 확대 배율 (정수 권장: 도트가 깨지지 않음)
RUN_FRAME_COUNT = 8            # run1.png ~ run8.png
IDLE_FRAME_NUMBER = 8          # 멈춰 있을 때 보여줄 프레임 번호 (run8 = 서 있는 포즈). 바꾸고 싶으면 1~8
WALK_FRAME_DURATION = 0.07     # 걷기 프레임 간격(초) - 작을수록 빠르게 걷는 모션

BASE_DIR = Path(__file__).resolve().parent
CHAR_DIR = BASE_DIR / "assets" / "characters"   # <- run1.png ~ run8.png 를 여기에 넣으세요
MAP_ASSET_DIR = BASE_DIR / "assets" / "map"   # <- Plan_1~4.png 를 여기에 넣으세요

# 패럴랙스 레이어 구성 (뒤 → 앞 순서)
# factor: 0 = 화면에 고정, 1 = 월드와 같은 속도(지면), 작을수록 멀리 있는 것처럼 느리게 움직임
LAYER_SPECS: list[tuple[str, float]] = [
    ("Plan_4.png", 0.05),   # 하늘 그라데이션
    ("Plan_3.png", 0.50),   # 성벽 + 고딕 창문 + 배너
    ("Plan_1.png", 1.00),   # 화분 나무 + 돌바닥 (지면과 같은 속도)
    ("Plan_2.png", 1.00),   # 난간 + 꽃화분 (지면)
]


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


@dataclass
class PuzzleResult:
    puzzle_id: str
    cleared: bool
    unlocked_clues: list[str] = field(default_factory=list)
    note: str = ""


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
        title = self.font.render("[초지능 퍼즐 모듈 연결 테스트 화면]", True, (255, 225, 130))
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
    rect: pygame.Rect                 # 월드 좌표
    lines: list[DialogueLine] = field(default_factory=list)
    prompt: str = "조사하기 [E]"
    clue_id: str | None = None
    puzzle_trigger: PuzzleTrigger | None = None


@dataclass
class DoorData:
    door_id: str
    rect: pygame.Rect                 # 월드 좌표
    target_room_id: str
    spawn_x: float
    label: str = "이동 [W / ↑]"


@dataclass
class ParallaxLayer:
    image: pygame.Surface
    factor: float                     # 카메라 대비 이동 비율
    tile: bool = True                 # 가로 반복 여부


@dataclass
class RoomData:
    room_id: str
    name: str
    bg_color: tuple[int, int, int]
    floor_y: int = DEFAULT_FLOOR_Y
    world_w: int = WIDTH * 3          # 방의 가로 길이(px). 화면 폭의 3배 = 횡스크롤
    doors: list[DoorData] = field(default_factory=list)
    props: list[PropData] = field(default_factory=list)
    layers: list[ParallaxLayer] = field(default_factory=list)
    tint: tuple[int, int, int, int] | None = None   # 방 분위기용 색 오버레이(RGBA)
    bg_image: pygame.Surface | None = None          # 단일 배경 사용 시(레이어 없을 때 폴백)


def load_parallax_layers(map_dir: Path = MAP_ASSET_DIR) -> list[ParallaxLayer]:
    """Plan_*.png 를 화면 높이(720)에 맞춰 확대해 패럴랙스 레이어로 만든다.
    576x324 원본 → 1280x720 (약 2.22배, 픽셀 유지를 위해 scale 사용)"""
    layers: list[ParallaxLayer] = []
    for filename, factor in LAYER_SPECS:
        path = map_dir / filename
        if not path.exists():
            print(f"[경고] 배경 에셋 없음: {path}")
            continue
        img = pygame.image.load(str(path)).convert_alpha()
        new_w = max(1, round(img.get_width() * HEIGHT / img.get_height()))
        img = pygame.transform.scale(img, (new_w, HEIGHT))
        layers.append(ParallaxLayer(image=img, factor=factor))
    return layers


def create_test_rooms() -> dict[str, RoomData]:
    door_w, door_h = 110, 240
    door_y = DEFAULT_FLOOR_Y - door_h

    layers = load_parallax_layers()

    prop_w, prop_h = 44, 44
    blue_room_clue_prop = PropData(
        prop_id="prop_blue_01",
        rect=pygame.Rect(1500, DEFAULT_FLOOR_Y - prop_h, prop_w, prop_h),
        lines=[
            DialogueLine(speaker="prop", text="상호작용 테스트"),
            DialogueLine(speaker="player", text="이건... 중요한 단서가 될 수 있겠군."),
        ],
        prompt="상호작용 [E]",
        clue_id="clue_test_01",
    )
    garden_prop = PropData(
        prop_id="prop_garden_01",
        rect=pygame.Rect(1900, DEFAULT_FLOOR_Y - prop_h, prop_w, prop_h),
        lines=[
            DialogueLine(speaker="prop", text="꽃화분 아래에 무언가 떨어져 있다."),
            DialogueLine(speaker="player", text="누군가 급히 지나간 흔적이군."),
        ],
        prompt="조사하기 [E]",
        clue_id="clue_garden_01",
    )

    room_1_w = WIDTH * 3
    room_2_w = WIDTH * 2

    return {
        "room_1": RoomData(
            room_id="room_1",
            name="방 1 (성 안뜰)",
            bg_color=(28, 26, 32),
            floor_y=DEFAULT_FLOOR_Y,
            world_w=room_1_w,
            layers=layers,
            doors=[
                DoorData(
                    door_id="door_r1_to_r2",
                    rect=pygame.Rect(room_1_w - 400, door_y, door_w, door_h),
                    target_room_id="room_2",
                    spawn_x=200.0,
                    label="안쪽 정원으로 이동 [W / ↑]",
                )
            ],
            props=[garden_prop],
        ),
        "room_2": RoomData(
            room_id="room_2",
            name="방 2 (파란 정원)",
            bg_color=(24, 58, 118),
            floor_y=DEFAULT_FLOOR_Y,
            world_w=room_2_w,
            layers=layers,
            tint=(24, 58, 118, 70),
            doors=[
                DoorData(
                    door_id="door_r2_to_r1",
                    rect=pygame.Rect(200, door_y, door_w, door_h),
                    target_room_id="room_1",
                    spawn_x=float(room_1_w - 400),
                    label="이전 방으로 이동 [W / ↑]",
                )
            ],
            props=[blue_room_clue_prop],
        ),
    }


# ==============================================================================
# [애니메이션 영역]
# ==============================================================================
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
                "frame_duration": WALK_FRAME_DURATION,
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
    """anchor_rect 는 반드시 '화면 좌표' (카메라 오프셋 적용 후)"""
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
# [추리 본편 탐색 씬]
# ==============================================================================
class ExplorationScene:
    def __init__(
        self,
        rooms: dict[str, RoomData],
        animator: CharacterAnimator,
        font: pygame.font.Font,
        theme: UITheme,
        sound: SoundHooks,
        start_room_id: str = "room_1",
        start_x: float = 280.0,
    ):
        self.rooms = rooms
        self.animator = animator
        self.font = font
        self.theme = theme
        self.sound = sound

        self.current_room_id = start_room_id
        self.draw_w, self.draw_h = self.animator.get_current_frame().get_size()
        self.x = start_x
        self.y = float(self.current_room.floor_y - self.draw_h)
        self.cam_x = 0.0
        self._snap_camera()

        self.active_prop: PropData | None = None
        self.dialogue_index: int | None = None
        self.collected_clues: set[str] = set()
        self.status_banner: str = ""

    @property
    def current_room(self) -> RoomData:
        return self.rooms[self.current_room_id]

    # ---------------- 카메라 ----------------
    def _camera_target(self) -> float:
        target = self.x + self.draw_w / 2 - WIDTH / 2
        max_cam = max(0, self.current_room.world_w - WIDTH)
        return max(0.0, min(float(max_cam), target))

    def _snap_camera(self) -> None:
        self.cam_x = self._camera_target()

    def _update_camera(self, dt: float) -> None:
        target = self._camera_target()
        t = min(1.0, CAMERA_LERP * dt)
        self.cam_x += (target - self.cam_x) * t

    def _to_screen(self, rect: pygame.Rect) -> pygame.Rect:
        return rect.move(-int(self.cam_x), 0)

    # ---------------- 충돌/탐색 ----------------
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

    def apply_puzzle_result(self, result: PuzzleResult) -> None:
        if result.cleared:
            for clue_id in result.unlocked_clues:
                self.collected_clues.add(clue_id)
                self.sound.on_clue_acquired(clue_id)
            self.status_banner = f"퍼즐 해결({result.puzzle_id})! 획득 단서: {result.unlocked_clues}"
        else:
            self.status_banner = f"퍼즐 미완료({result.puzzle_id})로 탐색 복귀"

    def handle_event(self, event: pygame.event.Event) -> PuzzleTrigger | None:
        if event.type != pygame.KEYDOWN:
            return None

        player_rect = self._player_rect()
        near_door = self._find_nearby_door(player_rect)
        near_prop = self._find_nearby_prop(player_rect)

        if event.key in (pygame.K_UP, pygame.K_w) and near_door is not None and self.dialogue_index is None:
            target_room = self.rooms.get(near_door.target_room_id)
            if target_room is not None:
                self.current_room_id = target_room.room_id
                self.x = max(0.0, min(target_room.world_w - self.draw_w, near_door.spawn_x))
                self.y = float(target_room.floor_y - self.draw_h)
                self._snap_camera()
                self.animator.set_state("idle")
                self._reset_dialogue()
                self.sound.on_door_enter()
            return None

        if event.key == pygame.K_e:
            if self.dialogue_index is None and near_prop is not None:
                self.active_prop = near_prop
                self.dialogue_index = 0
                self.sound.on_interact_start()

                if near_prop.clue_id and near_prop.clue_id not in self.collected_clues:
                    self.collected_clues.add(near_prop.clue_id)
                    self.sound.on_clue_acquired(near_prop.clue_id)
                    self.status_banner = f"단서 수집: {near_prop.clue_id}"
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

        if event.key == pygame.K_ESCAPE and self.dialogue_index is not None:
            self._reset_dialogue()

        return None

    def update(self, dt: float) -> None:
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
        self.x = max(0.0, min(self.current_room.world_w - self.draw_w, self.x))
        self.y = float(self.current_room.floor_y - self.draw_h)

        self._update_camera(dt)
        self.animator.update(dt)

    # ---------------- 그리기 ----------------
    def _draw_background(self, screen: pygame.Surface, room: RoomData) -> None:
        screen.fill(room.bg_color)

        if not room.layers:
            if room.bg_image is not None:
                screen.blit(room.bg_image, (-int(self.cam_x), 0))
            return

        for layer in room.layers:
            img_w = layer.image.get_width()
            offset = -int(self.cam_x * layer.factor)
            if layer.tile:
                x = offset % img_w - img_w   # [-img_w, 0) 에서 시작해 화면을 채울 때까지 반복
                while x < WIDTH:
                    screen.blit(layer.image, (x, 0))
                    x += img_w
            else:
                screen.blit(layer.image, (offset, 0))

        if room.tint is not None:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill(room.tint)
            screen.blit(overlay, (0, 0))

    def draw(self, screen: pygame.Surface) -> None:
        room = self.current_room
        player_rect = self._player_rect()
        near_door = self._find_nearby_door(player_rect)
        near_prop = self._find_nearby_prop(player_rect)

        self._draw_background(screen, room)

        for door in room.doors:
            is_near = near_door is not None and near_door.door_id == door.door_id
            door_rect = self._to_screen(door.rect)
            pygame.draw.rect(screen, (245, 245, 250), door_rect)
            pygame.draw.rect(screen, (255, 220, 90) if is_near else (120, 125, 140), door_rect, 3)

            if is_near and self.dialogue_index is None:
                prompt_surf = self.font.render(door.label, True, (255, 240, 140))
                px = door_rect.centerx - prompt_surf.get_width() // 2
                py = door_rect.top - 30
                screen.blit(prompt_surf, (px, py))

        for prop in room.props:
            is_near = near_prop is not None and near_prop.prop_id == prop.prop_id
            prop_rect = self._to_screen(prop.rect)
            pygame.draw.rect(screen, (55, 205, 115), prop_rect)
            pygame.draw.rect(screen, (190, 255, 210) if is_near else (25, 110, 60), prop_rect, 3)

            if is_near and self.dialogue_index is None:
                prop_prompt = self.font.render(prop.prompt, True, (195, 255, 215))
                px = prop_rect.centerx - prop_prompt.get_width() // 2
                py = prop_rect.top - 30
                screen.blit(prop_prompt, (px, py))

        current_sprite = self.animator.get_current_frame()
        screen.blit(current_sprite, (int(self.x) - int(self.cam_x), int(self.y)))

        if self.dialogue_index is not None and self.active_prop is not None:
            line = self.active_prop.lines[self.dialogue_index]
            if line.speaker == "player":
                head_anchor = self._to_screen(get_character_head_anchor(player_rect, current_sprite))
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
                    self._to_screen(self.active_prop.rect),
                    bg_color=self.theme.prop_bubble_bg,
                    border_color=self.theme.prop_bubble_border,
                    text_color=self.theme.text_color,
                )

        # HUD (화면 고정)
        info_text = self.font.render(
            f"{room.name} | 이동: ←/→(A/D) | 문: W/↑ | 조사/다음: E | 창/전체: F11 | 단서: {sorted(self.collected_clues)}",
            True,
            self.theme.hud_text_color,
        )
        hud_bg = pygame.Surface((info_text.get_width() + 20, info_text.get_height() + 8), pygame.SRCALPHA)
        hud_bg.fill((0, 0, 0, 120))
        screen.blit(hud_bg, (10, 16))
        screen.blit(info_text, (20, 20))

        if self.status_banner:
            banner_surf = self.font.render(self.status_banner, True, (175, 235, 255))
            banner_bg = pygame.Surface((banner_surf.get_width() + 20, banner_surf.get_height() + 8), pygame.SRCALPHA)
            banner_bg.fill((0, 0, 0, 120))
            screen.blit(banner_bg, (10, 44))
            screen.blit(banner_surf, (20, 48))


# ==============================================================================
# [조원 모듈 조립 지점] - 각 파트가 완성되면 아래 로더/팩토리만 갈아 끼움
# ==============================================================================
@dataclass
class GameAssembly:
    rooms: dict[str, RoomData]
    puzzle_scene: PuzzleSceneProtocol
    theme: UITheme
    sound: SoundHooks


def load_run_frames(char_dir: Path = CHAR_DIR) -> list[pygame.Surface]:
    """run1~8.png(128x128, 투명 배경)를 읽어 공통 영역으로 잘라낸 뒤 SCALE배 확대.
    - 모든 프레임을 '같은 영역'으로 자르므로 프레임 간 위치가 어긋나지 않음
    - 잘라낸 아래쪽 끝 = 발바닥이라 바닥선(floor_y)에 정확히 닿음
    - 이미지는 오른쪽을 보는 기준 (왼쪽은 자동으로 좌우반전)"""
    raw: list[pygame.Surface] = []
    for i in range(1, RUN_FRAME_COUNT + 1):
        path = char_dir / f"run{i}.png"
        if not path.exists():
            raise FileNotFoundError(f"캐릭터 프레임을 찾을 수 없습니다: {path}")
        raw.append(pygame.image.load(str(path)).convert_alpha())

    union: pygame.Rect | None = None
    for img in raw:
        bbox = img.get_bounding_rect()
        if bbox.width > 0 and bbox.height > 0:
            union = bbox.copy() if union is None else union.union(bbox)
    if union is None:
        union = pygame.Rect(0, 0, FRAME_W, FRAME_H)

    size = (int(union.width * SCALE), int(union.height * SCALE))
    frames: list[pygame.Surface] = []
    for img in raw:
        cropped = img.subsurface(union).copy()
        frames.append(pygame.transform.scale(cropped, size))
    return frames


def load_animator(char_dir: Path = CHAR_DIR) -> CharacterAnimator:
    """[맵/에셋 담당 연결] 캐릭터 로딩 - 걷기 8프레임 (없으면 임시 캐릭터)"""
    try:
        walk_frames = load_run_frames(char_dir)
    except FileNotFoundError as e:
        print(f"[경고] {e}\n→ 임시 캐릭터를 사용합니다.")
        return make_placeholder_animator()

    idle_index = max(0, min(len(walk_frames) - 1, IDLE_FRAME_NUMBER - 1))
    idle_frames = [walk_frames[idle_index]]
    return CharacterAnimator(idle_frames, walk_frames)


def make_placeholder_animator() -> CharacterAnimator:
    """스프라이트가 없을 때 쓰는 임시 캐릭터 (오른쪽을 보는 기준)"""
    w, h = 200, 220

    def make_frame(bob: int) -> pygame.Surface:
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        body = pygame.Rect(0, 0, 70, 120)
        body.midbottom = (w // 2, h - bob)
        pygame.draw.rect(surf, (70, 90, 150), body, border_radius=8)
        head = (w // 2, body.top - 28)
        pygame.draw.circle(surf, (230, 200, 170), head, 28)
        pygame.draw.circle(surf, (20, 20, 30), (head[0] + 12, head[1] - 4), 4)
        return surf

    walk = [make_frame(0), make_frame(8), make_frame(0), make_frame(8)]
    return CharacterAnimator([make_frame(0)], walk)


def assemble_game(font: pygame.font.Font) -> GameAssembly:
    """
    [통합 연결 슬롯]
    조원 모듈이 준비되면 여기서 하나씩 교체합니다.
    - rooms: 맵 담당 방 데이터 로더로 교체
    - puzzle_scene: 퍼즐 담당 씬 클래스로 교체
    - theme / sound: UI/사운드 담당 테마·훅 객체로 교체
    """
    rooms = create_test_rooms()                  # <- [맵 담당] 실제 방/오브젝트 데이터로 교체
    puzzle_scene: PuzzleSceneProtocol = DummyPuzzleScene(font)  # <- [퍼즐 담당] 실제 퍼즐 씬으로 교체
    theme = UITheme()                            # <- [UI 담당] 커스텀 UITheme로 교체
    sound = SoundHooks()                         # <- [사운드 담당] 실제 사운드 재생 SoundHooks로 교체

    return GameAssembly(
        rooms=rooms,
        puzzle_scene=puzzle_scene,
        theme=theme,
        sound=sound,
    )


# ==============================================================================
# [메인 진입점] - 화면 모드 관리, 씬 상태 전환, 메인 루프 제어
# ==============================================================================
def main(assembly_builder: Callable[[pygame.font.Font], GameAssembly] = assemble_game) -> None:
    pygame.init()
    is_fullscreen = START_FULLSCREEN
    screen = apply_display_mode(is_fullscreen)
    pygame.display.set_caption("2D Side-View Detective Prototype (1280x720 Fullscreen)")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("malgungothic", 20)

    animator = load_animator(CHAR_DIR)
    assembly = assembly_builder(font)

    exploration = ExplorationScene(
        rooms=assembly.rooms,
        animator=animator,
        font=font,
        theme=assembly.theme,
        sound=assembly.sound,
    )
    puzzle_scene = assembly.puzzle_scene
    scene_mode = "exploration"

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                continue

            if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
                is_fullscreen = not is_fullscreen
                screen = apply_display_mode(is_fullscreen)
                continue

            if scene_mode == "exploration":
                trigger = exploration.handle_event(event)
                if trigger is not None:
                    puzzle_scene.start(trigger, exploration.collected_clues)
                    scene_mode = "puzzle"
            elif scene_mode == "puzzle":
                result = puzzle_scene.handle_event(event)
                if result is not None:
                    exploration.apply_puzzle_result(result)
                    scene_mode = "exploration"

        if scene_mode == "exploration":
            exploration.update(dt)
            exploration.draw(screen)
        elif scene_mode == "puzzle":
            puzzle_scene.update(dt)
            puzzle_scene.draw(screen)

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
