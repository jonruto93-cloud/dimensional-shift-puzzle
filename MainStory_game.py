from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol
import pygame


# ==============================================================================
# [공통 설정 영역] - 기준 해상도(1280x720) 및 전체화면/물리/애니메이션 상수
# ==============================================================================
WIDTH, HEIGHT = 1280, 720
FPS = 60
START_FULLSCREEN = True  # 시작 시 전체화면 여부 (False로 바꾸면 창모드로 시작)
DEFAULT_FLOOR_Y = int(HEIGHT * 0.72)  # 720 기준 518px
MOVE_SPEED = 260.0  # 초당 픽셀 이동 속도

# 테스트용 스프라이트 시트 규격 (Walk.png: 1280x128, 10프레임 -> 128x128)
# [맵/에셋 담당] 외부 캐릭터 시트 교체 시 프레임 크기와 배율을 여기에 맞춤
FRAME_W = 128
FRAME_H = 128
SCALE = 2.0

ASSET_DIR = Path(__file__).resolve().parent / "assets" / "Gangsters_1"


def apply_display_mode(fullscreen: bool) -> pygame.Surface:
    """전체화면 또는 창모드(1280x720)로 디스플레이를 설정하고 화면 Surface를 반환합니다."""
    if fullscreen:
        return pygame.display.set_mode((WIDTH, HEIGHT), pygame.FULLSCREEN)
    return pygame.display.set_mode((WIDTH, HEIGHT))


# ==============================================================================
# [추리 본편 ↔ 퍼즐 모듈 인터페이스 계약]
# - 추리 본편과 초지능 퍼즐 모듈이 주고받는 데이터 형식
# ==============================================================================
@dataclass
class PuzzleTrigger:
    """오브젝트 조사 완료 후 초지능 퍼즐로 넘어갈지 결정하는 설정 데이터."""
    puzzle_id: str                        # 실행할 퍼즐 시나리오/문제 ID (예: "puzzle_01")
    required_clues: list[str] = field(default_factory=list)  # 퍼즐 진입 전 필요한 선행 단서 ID
    reward_clue_id: str | None = None     # 퍼즐 클리어 시 획득할 핵심 단서 ID


@dataclass
class PuzzleResult:
    """퍼즐 모듈 종료 후 본편(ExplorationScene)으로 반환하는 결과 데이터."""
    puzzle_id: str
    cleared: bool                         # 퍼즐 해결 성공 여부
    unlocked_clues: list[str] = field(default_factory=list)  # 새로 해금된 단서 ID 목록
    note: str = ""                        # 디버그 또는 로그용 메시지


class PuzzleSceneProtocol(Protocol):
    """퍼즐 모듈 씬이 따라야 할 최소 인터페이스."""
    def start(self, trigger: PuzzleTrigger, owned_clues: set[str]) -> None: ...
    def handle_event(self, event: pygame.event.Event) -> PuzzleResult | None: ...
    def update(self, dt: float) -> None: ...
    def draw(self, screen: pygame.Surface) -> None: ...


class DummyPuzzleScene:
    """
    [퍼즐 모듈 임시 스텁(Stub)]
    실제 초지능 퍼즐 모듈이 합쳐지기 전까지 화면 전환과 결과 반환을 테스트하는 임시 씬.
    - Enter / Space: 퍼즐 해결(cleared=True) 및 보상 단서 반환
    - ESC: 퍼즐 중단(cleared=False) 후 본편 복귀
    """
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
# [맵/데이터 영역] - 맵 제작 담당이 방 구조, 문 연결, 오브젝트 및 단서 데이터를 정의
# ==============================================================================
@dataclass
class DialogueLine:
    speaker: str                          # "prop"(오브젝트/NPC) 또는 "player"(주인공)
    text: str                             # 말풍선에 출력할 대사 문자열


@dataclass
class PropData:
    """방 내부의 조사 가능한 오브젝트(단서, 가구, 인물 등) 데이터."""
    prop_id: str                          # 오브젝트 고유 ID
    rect: pygame.Rect                     # 방 좌표계 기준 충돌/근접 판정 영역
    lines: list[DialogueLine] = field(default_factory=list)
    prompt: str = "조사하기 [E]"
    clue_id: str | None = None            # 조사 시 수사 노트에 추가할 단서 ID (선택)
    puzzle_trigger: PuzzleTrigger | None = None  # 대화 종료 후 퍼즐 씬으로 넘길지 여부 (선택)


@dataclass
class DoorData:
    """다른 방으로 이동하기 위한 문/통로 데이터."""
    door_id: str
    rect: pygame.Rect
    target_room_id: str                   # 이동할 다음 방 ID
    spawn_x: float                        # 다음 방에 도착했을 때 플레이어 X좌표
    label: str = "이동 [W / ↑]"


@dataclass
class RoomData:
    """한 개의 횡스크롤 방(구간)을 구성하는 데이터."""
    room_id: str
    name: str
    bg_color: tuple[int, int, int]        # [맵/UI 담당] 배경 이미지 적용 전 임시 배경색
    floor_y: int = DEFAULT_FLOOR_Y        # 해당 방의 바닥 기준선 Y좌표
    doors: list[DoorData] = field(default_factory=list)
    props: list[PropData] = field(default_factory=list)
    bg_image: pygame.Surface | None = None  # [맵 담당] 횡스크롤 배경 이미지 Surface 연결용


def create_test_rooms() -> dict[str, RoomData]:
    """
    [맵 제작 담당 연결 지점]
    기준 해상도(1280x720) 및 DEFAULT_FLOOR_Y 기준 테스트용 방 2개를 생성합니다.
    """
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
                )
            ],
            props=[blue_room_clue_prop],
        ),
    }


# ==============================================================================
# [애니메이션 영역] - 스프라이트 시트 슬라이싱 및 상태별 프레임 재생
# ==============================================================================
def slice_strip(sheet: pygame.Surface, frame_w: int, frame_h: int, scale: float = 1.0) -> list[pygame.Surface]:
    """가로 스트립 스프라이트 시트를 프레임 단위로 잘라 리스트로 반환합니다."""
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
    """우측 기준 프레임 목록을 좌우 반전한 좌측 프레임 목록을 생성합니다."""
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
# [UI 및 사운드 영역] - UI 담당이 스타일/배치/효과음 훅을 연결하는 지점
# ==============================================================================
@dataclass
class UITheme:
    """[UI 담당] 색상, 여백, 테두리 등 시각 스타일을 한곳에서 관리."""
    prop_bubble_bg: tuple[int, int, int] = (20, 22, 28)
    prop_bubble_border: tuple[int, int, int] = (220, 230, 245)
    player_bubble_bg: tuple[int, int, int] = (28, 24, 38)
    player_bubble_border: tuple[int, int, int] = (255, 220, 120)
    text_color: tuple[int, int, int] = (245, 245, 250)
    hud_text_color: tuple[int, int, int] = (235, 240, 250)


class SoundHooks:
    """
    [사운드 담당 연결 지점]
    실제 pygame.mixer 사운드 객체가 준비되면 각 메서드 내부에 play() 호출을 연결합니다.
    """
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
    """대상 Rect 위쪽에 네모난 말풍선 박스를 그립니다."""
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
    """스프라이트 시트 내 실제 캐릭터 픽셀 영역 기준으로 머리 앵커를 계산합니다."""
    bbox = sprite.get_bounding_rect()
    if bbox.width > 0 and bbox.height > 0:
        return pygame.Rect(player_rect.x + bbox.x, player_rect.y + bbox.y, bbox.width, bbox.height)
    return player_rect


# ==============================================================================
# [추리 본편 탐색 씬] - 이동, 방 전환, 상호작용, 단서 수집, 퍼즐 전환 요청 담당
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

        self.active_prop: PropData | None = None
        self.dialogue_index: int | None = None
        self.collected_clues: set[str] = set()
        self.status_banner: str = ""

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

    def apply_puzzle_result(self, result: PuzzleResult) -> None:
        """퍼즐 모듈에서 돌아온 결과를 본편 단서/상태에 반영합니다."""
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
        self.x = max(0.0, min(WIDTH - self.draw_w, self.x))
        self.y = float(self.current_room.floor_y - self.draw_h)

        self.animator.update(dt)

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
            pygame.draw.rect(screen, (245, 245, 250), door.rect)
            pygame.draw.rect(screen, (255, 220, 90) if is_near else (120, 125, 140), door.rect, 3)

            if is_near and self.dialogue_index is None:
                prompt_surf = self.font.render(door.label, True, (255, 240, 140))
                px = door.rect.centerx - prompt_surf.get_width() // 2
                py = door.rect.top - 30
                screen.blit(prompt_surf, (px, py))

        for prop in room.props:
            is_near = near_prop is not None and near_prop.prop_id == prop.prop_id
            pygame.draw.rect(screen, (55, 205, 115), prop.rect)
            pygame.draw.rect(screen, (190, 255, 210) if is_near else (25, 110, 60), prop.rect, 3)

            if is_near and self.dialogue_index is None:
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
            f"{room.name} | 이동: ←/→(A/D) | 문: W/↑ | 조사/다음: E | 창/전체: F11 | 단서: {sorted(self.collected_clues)}",
            True,
            self.theme.hud_text_color,
        )
        screen.blit(info_text, (20, 20))

        if self.status_banner:
            banner_surf = self.font.render(self.status_banner, True, (175, 235, 255))
            screen.blit(banner_surf, (20, 48))


# ==============================================================================
# [메인 진입점] - 화면 모드 관리, 씬 상태 전환, 메인 루프 제어
# ==============================================================================
def main() -> None:
    pygame.init()
    is_fullscreen = START_FULLSCREEN
    screen = apply_display_mode(is_fullscreen)
    pygame.display.set_caption("2D Side-View Detective Prototype (1280x720 Fullscreen)")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("malgungothic", 20)

    idle_path = ASSET_DIR / "Idle.png"
    walk_path = ASSET_DIR / "Walk.png"
    if not idle_path.exists() or not walk_path.exists():
        raise FileNotFoundError(f"에셋 파일을 찾을 수 없습니다:\n- {idle_path}\n- {walk_path}")

    idle_sheet = pygame.image.load(str(idle_path)).convert_alpha()
    walk_sheet = pygame.image.load(str(walk_path)).convert_alpha()

    walk_frames = slice_strip(walk_sheet, FRAME_W, FRAME_H, SCALE)
    idle_cols = max(1, idle_sheet.get_width() // FRAME_W)
    idle_frame_w = idle_sheet.get_width() // idle_cols if idle_sheet.get_width() % FRAME_W != 0 else FRAME_W
    idle_frames = slice_strip(idle_sheet, idle_frame_w, idle_sheet.get_height(), SCALE)

    animator = CharacterAnimator(idle_frames, walk_frames)
    rooms = create_test_rooms()
    theme = UITheme()
    sound = SoundHooks()

    exploration = ExplorationScene(
        rooms=rooms,
        animator=animator,
        font=font,
        theme=theme,
        sound=sound,
    )
    puzzle_scene: PuzzleSceneProtocol = DummyPuzzleScene(font)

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