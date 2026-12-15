from __future__ import annotations

from dataclasses import dataclass, field
import math
from pathlib import Path
import sys
import pygame

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from castle_map_data import (
    CASTLE_CLUE_CATALOG,
    CHARACTER_DIR,
    DEFAULT_FLOOR_Y,
    HEIGHT,
    MOVE_SPEED,
    ROOM_WALK_BOUNDS,
    RUN_SPEED,
    SCALE,
    WIDTH,
    CastleRoomData,
    CharacterAnimator,
    ClueData,
    WindowSnow,
    create_castle_rooms,
    create_window_snow,
    get_room_floor_y,
    load_character_animator,
    load_maid_extra_frames,
)
from ui.dialogue import DEFAULT_CHARS_PER_SEC, TypewriterState, UITheme, draw_speech_box


ROOM_SERVANTS = "servants"
ROOM_GUEST_2 = "guest_room_green"
ROOM_GUEST_3 = "guest_room_red"
ROOM_OFFICE = "office_a"

CLUE_CLARA_TESTIMONY = "clara_testimony"
CLUE_RARE_POISON = "rare_delayed_poison"
CLUE_SEAL_LETTER = "double_seal_letter"
CLUE_LOCKED_BAG = "locked_bag_secret_box"

MIDGAME_PREREQ_CLUE_IDS: tuple[str, ...] = (
    CLUE_CLARA_TESTIMONY,
    CLUE_RARE_POISON,
    CLUE_SEAL_LETTER,
)


# ---------------------------------------------------------------------------
# 초반/중반 전 단서 한글 메타데이터(제목 · 발견 위치 · 상세 설명)
# ---------------------------------------------------------------------------
ALL_KNOWN_CLUE_DETAILS: dict[str, dict[str, str]] = {
    "debt_notice": {
        "title": "빛바랜 빚 독촉장",
        "room_id": "servants",
        "room_label": "하인 숙소",
        "detail": (
            "헨리 마크로프트 자작에게 15실링을 갚으라고 독촉하는 문서다. "
            "빛이 바랠 정도로 수없이 꺼내 본 흔적이 남아 있다."
        ),
    },
    "broken_wineglass": {
        "title": "부서진 와인잔",
        "room_id": "kitchen",
        "room_label": "주방",
        "detail": (
            "주방 한쪽에 모여 있던 깨진 와인잔 조각들. "
            "연회 중 하녀 한 명이 잔을 깨뜨려 혼났다고 한다."
        ),
    },
    "poison_vial": {
        "title": "독약이 묻은 약병",
        "room_id": "guest_room_blue",
        "room_label": "1호 객실 (청색)",
        "detail": (
            "1호 객실에서 발견된 작은 약병. 독이 들어있던 것 같다."
        ),
    },
    "tyrant_ledger": {
        "title": "악덕 귀족 소문 장부",
        "room_id": "office_a",
        "room_label": "자작의 집무실",
        "detail": (
            "자작의 집무실에서 확보한 장부. 헨리 마크로프트의 수탈과 만행이 기록되어있다."
        ),
    },
    CLUE_CLARA_TESTIMONY: {
        "title": "클라라의 입수 경로 증언",
        "room_id": ROOM_SERVANTS,
        "room_label": "하인 숙소",
        "detail": (
            "클라라의 증언. 연회 하루 전 얼굴을 모르는 상인에게 희귀 지연성 독약을 "
            "말도 안 되는 헐값에 넘겨받았고, 남은 독약은 귀빈실 2호에 있으며 "
            "영주가 최근 귀빈실에 자주 들렀다고 한다."
        ),
    },
    CLUE_RARE_POISON: {
        "title": "희귀 지연성 독약",
        "room_id": ROOM_GUEST_2,
        "room_label": "귀빈실 2호",
        "detail": (
            "귀빈실 2호에서 발견된 남은 독약."
        ),
    },
    CLUE_SEAL_LETTER: {
        "title": "이중 인장 편지 조각",
        "room_id": ROOM_GUEST_3,
        "room_label": "귀빈실 3호",
        "detail": (
            "귀빈실 3호에서 발견된 타다 만 편지 잔해. 본문은 대부분 소실되었으나 "
            "모란트 머서 영주와 모티어 바스커 후작의 이중 인장이 찍혀 있다 "
        ),
    },
    CLUE_LOCKED_BAG: {
        "title": "잠긴 가방 / 밀서함",
        "room_id": ROOM_OFFICE,
        "room_label": "영주의 집무실",
        "detail": (
            "영주의 집무실 밀서함과 잠긴 가방에서 확인한 기록. 옷장 속 작은 놋쇠 열쇠로 "
            "잠긴 가방을 열어 확보했으며, 헨리 마크로프트가 추적하던 비밀과 음모의 흔적이 담겨 있다."
        ),
    },
}


# [AI: Gemini] 시작 - 홍준서: EARLY_CLUE_DEFINITIONS, 동적 퍼즐 로더, LockedBagDeductionPuzzle, LetterboxRoomOverlay - 중반 밀서함/잠긴 가방 퍼즐 모듈 및 모달 UI
def _load_early_clue_definitions() -> dict[str, dict[str, str]]:
    merged: dict[str, dict[str, str]] = {k: dict(v) for k, v in ALL_KNOWN_CLUE_DETAILS.items()}
    try:
        from early_investigation import create_early_and_ledger_clues

        early_map = create_early_and_ledger_clues()
        for cid, entry in early_map.items():
            existing = merged.get(cid, {})
            title = getattr(entry, "title", "") or existing.get("title", cid)
            room_id = getattr(entry, "room_id", "") or existing.get("room_id", "history")
            detail = existing.get("detail") or getattr(entry, "detail", "")
            merged[cid] = {
                "title": title,
                "room_id": room_id,
                "room_label": existing.get("room_label", ""),
                "detail": detail,
            }
    except Exception:
        pass
    return merged


EARLY_CLUE_DEFINITIONS: dict[str, dict[str, str]] = _load_early_clue_definitions()


def _load_guest_room_puzzle_module():
    candidates = [
        PROJECT_ROOT / "guest_room_puzzle.py",
        PROJECT_ROOT / "puzzles" / "guest_room_puzzle.py",
        PROJECT_ROOT / "scenes" / "guest_room_puzzle.py",
        PROJECT_ROOT.parent / "guest_room_puzzle.py",
    ]
    for path in candidates:
        if path.exists():
            import importlib.util

            spec = importlib.util.spec_from_file_location("guest_room_puzzle_ext", str(path))
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                return mod
    return None


_EXT_PUZZLE = _load_guest_room_puzzle_module()

if _EXT_PUZZLE is not None and hasattr(_EXT_PUZZLE, "GUEST_ROOM") and hasattr(_EXT_PUZZLE, "GuestRoomScene"):
    GUEST_ROOM_DATA = _EXT_PUZZLE.GUEST_ROOM
    GuestRoomPuzzleSceneImpl = _EXT_PUZZLE.GuestRoomScene
    _ext_wrap = getattr(_EXT_PUZZLE, "wrap", None)
else:
    GUEST_ROOM_DATA = {
        "code": "office_letterbox_bag",
        "bg_file": "office.png",
        "title": "영주의 집무실",
        "goal": "밀서함 속 수상한 밀서를 찾아 가방 열쇠를 숨긴 곳을 추리하세요.",
        "objects": [
            {"id": "letterbox", "name": "밀서함", "rect": (312, 374, 32, 29), "candidate": False,
             "desc": "영주의 집무실 책상 위 밀서함. 잠겨 있지 않다."},
            {"id": "clock", "name": "탁상시계", "rect": (348, 379, 26, 27), "candidate": False,
             "desc": "3시 15분에 멈춘 탁상시계. 12시 눈금이 벽난로가 있는 벽을 향하도록 놓여 있다."},
            {"id": "bag", "name": "잠긴 가방", "rect": (346, 441, 50, 41), "candidate": False,
             "desc": "단단한 자물쇠가 걸린 가죽 가방. 작은 열쇠 구멍이 하나 있다."},
            {"id": "fireplace", "name": "벽난로", "rect": (368, 343, 96, 108), "candidate": True,
             "desc": "재가 수북한 벽난로. 누군가 최근에 재를 뒤적인 흔적이 있다."},
            {"id": "bookshelf", "name": "책장", "rect": (128, 275, 96, 155), "candidate": True,
             "desc": "영지 법전과 지도가 꽂힌 책장. 책 몇 권이 삐뚤게 꽂혀 있다."},
            {"id": "bed", "name": "휴식용 침상", "rect": (78, 424, 194, 95), "candidate": True,
             "desc": "집무실 한쪽의 휴식용 침상. 머리맡 베개가 반듯하게 정리되어 있다."},
            {"id": "mirror", "name": "전신 거울", "rect": (462, 327, 52, 130), "candidate": True,
             "desc": "집무실 내부가 비치는 전신 거울. 책상 쪽이 훤히 보인다."},
            {"id": "wardrobe", "name": "옷장", "rect": (534, 310, 35, 153), "candidate": True,
             "desc": "동쪽 벽에 붙은 커다란 옷장. 외투와 망토가 몇 벌 걸려 있다."},
            {"id": "plant", "name": "창가 화분", "rect": (512, 383, 28, 72), "candidate": True,
             "desc": "동쪽 창가의 화분. 흙이 촉촉하다. 오늘 아침에도 물을 준 듯하다."},
            {"id": "desk", "name": "집무 책상", "rect": (220, 395, 160, 75), "candidate": True,
             "desc": "영주의 집무 책상. 위에 밀서함과 탁상시계가 있다."},
        ],
        "letters": [
            {"title": "겨울 연회 초대 명단", "suspicious": False,
             "text": "11월 28일. 모란트 머서 영주께. 다가오는 겨울 연회에 초대된 귀족 명단과 "
                     "1호 객실 배정 내역을 올립니다. 헨리 마크로프트 자작 역시 명단에 포함되어 있습니다. — 집사 올림"},
            {"title": "연회 재개 및 소문 보고", "suspicious": False,
             "text": "귀빈실에서 마크로프트 자작의 시신이 발견된 뒤 성내가 잠시 어수선했으나, "
                     "자작의 악덕 소문과 영주의 평정 유지 방침에 따라 연회는 다시 이어지고 있습니다. — 집사 올림"},
            {"title": "수상한 짧은 쪽지", "suspicious": True,
             "text": "계획이 탄로나기 전에 움직일 것. — H   "
                     "(수신인도 날짜도 적혀 있지 않다. 독살 의심과 하인·집사 수사가 오가는 와중에 "
                     "종이 가장자리 여백에 깨알 같은 추리 글씨가 빼곡하다.)"},
            {"title": "폭설 고립 및 수사 보고", "suspicious": False,
             "text": "사건 당일부터 쏟아진 폭설로 영지 밖으로 나간 마차는 없습니다. "
                     "외상 없는 독살 정황과 깨진 와인잔, 빚 독촉장 때문에 하인 클라라가 의심받고 있습니다. — 경비 보고"},
        ],
        "riddle": [
            "그 자의 계획이 실행되기 전에 막아야 한다.",
            "그 자가 이 방을 뒤지기 전에 가방의 열쇠를 숨겨 두었다.",
            "① 불 곁은 위험하다. 그 자는 재부터 뒤진다.",
            "② 책 사이는 이미 그 자의 손이 닿았다.",
            "③ 잠자리 머리맡은 누구나 가장 먼저 찾는 곳이다.",
            "④ 거울은 내 손을 비추어 그 자에게 보여 줄 것이다.",
            "⑤ 하녀가 매일 아침 물을 준다. 흙 속은 안전하지 않다.",
            "⑥ 멈춘 시계의 짧은 바늘이 가리키는 벽을 보라.",
        ],
        "answer": "wardrobe",
        "key_item": "작은 놋쇠 열쇠",
        "found_msg": "옷장 안 외투 주머니에서 [작은 놋쇠 열쇠]를 찾았다! 소지품에서 열쇠를 골라 가방을 클릭하세요.",
        "reward": {
            "name": "숨겨진 방의 열쇠",
            "desc": "잠긴 가방 속 오래된 철제 열쇠. 헨리가 그 자의 계획을 막으려고 숨겨 둔 비밀로 이어진다.",
            "extra": "추가 단서 [잠긴 가방/밀서함]: 헨리가 어떤 인물의 계획을 막기 위해 움직였다는 흔적",
        },
    }
    GuestRoomPuzzleSceneImpl = None
    _ext_wrap = None


@dataclass
class InvestigationLine:
    speaker_id: str
    speaker_name: str
    text: str
    is_monologue: bool = False


@dataclass
class InvestigationSpot:
    spot_id: str
    room_id: str
    label: str
    x: float
    y_offset: float = 0.0
    clue_id: str | None = None
    clue_title: str = ""
    clue_detail: str = ""
    room_label: str = ""
    required_clue_ids: tuple[str, ...] = ()
    hide_until_unlocked: bool = False
    is_puzzle_spot: bool = False
    actor_id: str | None = None
    lines: list[InvestigationLine] = field(default_factory=list)
    exit_lines: list[InvestigationLine] = field(default_factory=list)


@dataclass
class MidgamePuzzleChoice:
    choice_id: str
    label: str
    description: str
    is_correct: bool


class LockedBagDeductionPuzzle:
    def __init__(self) -> None:
        self.is_open: bool = False
        self.solved: bool = False
        self.selected_idx: int = 0
        self.feedback: str = ""
        self.feedback_is_error: bool = False
        self.title: str = "밀서함 잠금 추론 — 정황의 모순 연결"
        self.question: str = "수집한 단서들을 조합해 사건의 배후와 진실을 추론하십시오."

        self.choices: list[MidgamePuzzleChoice] = [
            MidgamePuzzleChoice(
                choice_id="mid_logic_1",
                label="① 클라라의 단독 계획 — 하녀가 암시장에서 독을 구해 영주와 후작을 협박하려 했다",
                description="일개 하녀가 구할 수 없는 희귀 지연성 독을 헐값에 넘겨받았다는 증언 및 이중 인장 편지와 모순된다.",
                is_correct=False,
            ),
            MidgamePuzzleChoice(
                choice_id="mid_logic_2",
                label="② 배후의 함정과 은폐 — 누군가 독약을 미끼로 하녀를 이용했고, 고위 귀족들이 비밀리에 결탁해 있다",
                description="헐값에 팔린 희귀 독약(이용당한 하녀) + 귀빈실 2호의 잔여 독약 + 이중 인장 편지가 하나로 이어진다.",
                is_correct=True,
            ),
            MidgamePuzzleChoice(
                choice_id="mid_logic_3",
                label="③ 단순 약물 사고 — 귀빈실 2호의 약재가 잘못 섞여 연회장의 와인으로 흘러 들어갔다",
                description="클라라에게 의도적으로 독을 넘긴 인물과 귀빈실·이중 인장 편지의 정황을 설명하지 못한다.",
                is_correct=False,
            ),
        ]

    def open(self) -> None:
        self.is_open = True
        self.selected_idx = 0
        self.feedback = "밀서함에서 확인한 단서와 수집한 단서들을 대조해 가장 타당한 추론을 선택하십시오."
        self.feedback_is_error = False

    def close(self) -> None:
        self.is_open = False

    def move_selection(self, delta: int) -> None:
        if not self.choices:
            return
        self.selected_idx = (self.selected_idx + delta) % len(self.choices)

    def submit(self) -> bool:
        choice = self.choices[self.selected_idx]
        if choice.is_correct:
            self.solved = True
            self.is_open = False
            self.feedback = "추론 확정! 밀서함의 비밀 기록이 확인되었습니다."
            self.feedback_is_error = False
            return True

        self.feedback = "단서와 맞지 않습니다. 수집한 단서들을 다시 대조하십시오."
        self.feedback_is_error = True
        return False


class LetterboxRoomOverlay:
    PUZZLE_W, PUZZLE_H = 1240, 720

    def __init__(self, font: pygame.font.Font, small_font: pygame.font.Font) -> None:
        self.is_open: bool = False
        self.completed: bool = False
        self.offset_x: int = max(0, (WIDTH - self.PUZZLE_W) // 2)
        self.offset_y: int = max(0, (HEIGHT - self.PUZZLE_H) // 2)

        f_large = pygame.font.SysFont("malgungothic", 28, bold=True)
        fonts = (font, small_font, f_large)
        if GuestRoomPuzzleSceneImpl is not None:
            self.scene = GuestRoomPuzzleSceneImpl(
                GUEST_ROOM_DATA,
                fonts,
                standalone=False,
                mouse_offset=(self.offset_x, self.offset_y),
            )
        else:
            self.scene = None

    def open(self) -> None:
        self.is_open = True
        self.completed = False
        if self.scene is not None:
            self.scene.reset()
            if hasattr(self.scene, "open_letterbox_directly"):
                self.scene.open_letterbox_directly()

    def close(self) -> None:
        self.is_open = False

    def handle_event(self, event: pygame.event.Event) -> str:
        if not self.is_open:
            return "none"

        if self.scene is None:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.close()
                return "closed"
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_e, pygame.K_SPACE, pygame.K_RETURN):
                self.completed = True
                self.close()
                return "finished"
            return "none"

        self.scene.mouse_offset = (self.offset_x, self.offset_y)

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.close()
                return "closed"
            self.scene.handle_key(event.key)
            if getattr(self.scene, "done", False):
                self.completed = True
                self.close()
                return "finished"

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            local_pos = (event.pos[0] - self.offset_x, event.pos[1] - self.offset_y)
            close_btn = getattr(self.scene, "close_overlay_btn", None)
            if close_btn is not None and close_btn.hit(local_pos):
                self.close()
                return "closed"
            self.scene.handle_click(local_pos)
            if getattr(self.scene, "done", False):
                self.completed = True
                self.close()
                return "finished"

        return "none"

    def draw(self, screen: pygame.Surface) -> None:
        if not self.is_open:
            return

        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 185))
        screen.blit(shade, (0, 0))

        if self.scene is None:
            return

        self.scene.mouse_offset = (self.offset_x, self.offset_y)
        canvas = pygame.Surface((self.PUZZLE_W, self.PUZZLE_H))
        canvas.fill((20, 16, 14))
        t = pygame.time.get_ticks() / 1000.0
        self.scene.draw(canvas, t)
        screen.blit(canvas, (self.offset_x, self.offset_y))


def build_opening_monologue() -> list[InvestigationLine]:
# [AI] 끝
    return [
        InvestigationLine(
            "philip",
            "필립",
            "클라라에게 얘기를 들어봐야겠어.",
            is_monologue=True,
        ),
    ]


def build_guard_blocked_lines() -> list[InvestigationLine]:
    return [
        InvestigationLine("servant", "남자 하인", "영주님께선 현재 부재중이십니다."),
    ]


def build_guard_convinced_lines() -> list[InvestigationLine]:
    return [
        InvestigationLine("servant", "남자 하인", "영주님께선 현재 부재중이십니다."),
        InvestigationLine("philip", "필립", "음? 그대 못 들었는가? 영주님이 수사에 대해 하실 얘기가 있다고 집무실로 가 있으라 하셨다네."),
        InvestigationLine("servant", "남자 하인", "그래도 영주님의 허락 없이는..."),
        InvestigationLine("philip", "필립", "그대 너무 꽉 막혀있군, 그러다가 영주님께서 그대에게 뭐라고 하면 어떻게 하나."),
        InvestigationLine("philip", "필립", "그대가 걱정되서 하는 말이네, 그대처럼 정직하고 우직한 사람이 잘 되야하지 않겠는가."),
        InvestigationLine("servant", "남자 하인", "...들어가십시오."),
        InvestigationLine("philip", "필립", "고맙네, 청년."),
    ]


def build_default_spots() -> list[InvestigationSpot]:
    c_test = ALL_KNOWN_CLUE_DETAILS[CLUE_CLARA_TESTIMONY]
    c_pois = ALL_KNOWN_CLUE_DETAILS[CLUE_RARE_POISON]
    c_seal = ALL_KNOWN_CLUE_DETAILS[CLUE_SEAL_LETTER]
    c_bag = ALL_KNOWN_CLUE_DETAILS[CLUE_LOCKED_BAG]

    return [
        InvestigationSpot(
            spot_id="spot_clara_testimony",
            room_id=ROOM_SERVANTS,
            label="클라라 (증언 듣기)",
            x=980.0,
            y_offset=0.0,
            clue_id=CLUE_CLARA_TESTIMONY,
            clue_title=c_test["title"],
            clue_detail=c_test["detail"],
            room_label=c_test["room_label"],
            actor_id="clara",
            lines=[
                InvestigationLine("philip", "필립", "클라라, 이번 사건에 대해서 증언이 필요할 것 같은데 알고 있는 것을 말해줄 수 있는가?"),
                InvestigationLine("clara", "클라라", "저는 할 말이 없습니다, 필립경."),
                InvestigationLine("philip", "필립", "클라라, 나는 딱히 착한 사람이 아니야. 그저 진실을 알고 싶을 뿐이지."),
                InvestigationLine("philip", "필립", "너가 스스로를 구하고자 하지 않는다면 나도 도움을 줄 수 없어."),
                InvestigationLine("clara", "클라라", "할 말은 없습니다.."),
                InvestigationLine("philip", "필립", "하.. 클라라, 마크로프트 자작에게 빚을 졌더군, 무슨 빚이었나?"),
                InvestigationLine("clara", "클라라", "그게 중요한가요?"),
                InvestigationLine("philip", "필립", "중요하지 않으면 말 하지 않을 이유도 없지 않은가?"),
                InvestigationLine("clara", "클라라", "....마크로프트 자작은 영지민에게 돈을 뺏는 게 일상이었죠, 무리한 세금을 내지 못하면 자작에게 직접 돈을 빌려야 해요."),
                InvestigationLine("clara", "클라라", "그 뒤로는... 말 안 해도 아시겠죠."),
                InvestigationLine("philip", "필립", "나는 마크로프트 자작이라는 귀족이 있는 지도 몰랐다만, 여기서 와서 보고 들은 얘기들로는 천하의 쓰레기더군."),
                InvestigationLine("clara", "클라라", "그 놈만한 쓰레기가 있을 리 없죠."),
                InvestigationLine("philip", "필립", "클라라, 정말 너의 의지로 죽였나?"),
                InvestigationLine("clara", "클라라", "네, 그 놈은 저뿐만 아니라 몸이 아프신 부모님께도 수탈을 일삼았어요."),
                InvestigationLine("clara", "클라라", "제가 버는 돈의 대부분을 가져가면서도 부모님으로 협박을 해왔죠."),
                InvestigationLine("philip", "필립", "참 나쁜 놈이군, 근데 그러면 그렇게 가난한 하녀가 어떻게 그 비싸다는 희귀한 지연성 독을 구할 수 있었지?"),
                InvestigationLine("clara", "클라라", "...."),
                InvestigationLine("philip", "필립", "침묵인가.."),
                InvestigationLine("philip", "필립", "난 사실 거의 확신하고 있다네, 클라라."),
                InvestigationLine("philip", "필립", "당신이 어떤 누군가에게 그 복수심과 원한을 이용 당하고 있다고 말이네."),
                InvestigationLine("clara", "클라라", "하, 그게 뭐가 대수죠? 복수를 이룰 수만 있다면 전 죽어도 좋았어요."),
                InvestigationLine("philip", "필립", "그렇게 해서 뭘 얻을 수 있지?"),
                InvestigationLine("clara", "클라라", "당연히 복수를 이뤘다는 쾌감이죠."),
                InvestigationLine("philip", "필립", "버는 돈 대부분을 바쳐가면서까지 부모님을 지켜왔단 그대가?"),
                InvestigationLine("clara", "클라라", "...!"),
                InvestigationLine("philip", "필립", "그대가 이렇게 죽으면 남겨진 부모님이 어떻게 될 지는 그대가 잘 알 지 않은가."),
                InvestigationLine("philip", "필립", "그런데 이런 선택이라.. 그 누군가가 부모님을 책임져주겠다고 하던가?"),
                InvestigationLine("clara", "클라라", "...."),
                InvestigationLine("philip", "필립", "근데, 클라라 잘 생각해보게. 과연 사람을 죽이는 놈들이 이미 세상에 없어져버린 그대의 말을 지켜줄 것 같은가?"),
                InvestigationLine("philip", "필립", "그대를 비웃고 조롱하지나 않으면 다행이라고 생각하지 않나?"),
                InvestigationLine("clara", "클라라", "그럼!!!! 그럼 제가 뭘 어떻게 했어야 했는데요!!!!"),
                InvestigationLine("clara", "클라라", "부모님은 날이 갈수록 상태가 안 좋아지시고, 약 살 돈은 점점 더 부족해지는데!!!!"),
                InvestigationLine("clara", "클라라", "뭐라도 믿는 거 말고 제가 할 수 있는 게 뭐가 있었는데요!!!!"),
                InvestigationLine("philip", "필립", "하하하.."),
                InvestigationLine("philip", "필립", "맞는 말이네, 클라라."),
                InvestigationLine("clara", "클라라", "하, 그런 주제에... (말이 끊긴다)"),
                InvestigationLine("philip", "필립", "믿는 것밖에 할 수 있는 게 없다면 그런 수상한 놈들 말고 이 유능한 해결사를 믿어보지 않겠는가?"),
                InvestigationLine("clara", "클라라", "...네?"),
                InvestigationLine("philip", "필립", "내가 모든 사건의 진실을 밝혀주지, 날 믿게."),
                InvestigationLine("philip", "필립", "내가 모든 걸 해결해주지."),
                InvestigationLine("clara", "클라라", "이걸 어떻게 해결하겠다는 건데요, 이미 범인이라 낙인이 찍혔는데."),
                InvestigationLine("philip", "필립", "하하, 그걸 해결하는 게 유능한 해결사 전문 아니겠가."),
                InvestigationLine("clara", "클라라", "....."),
                InvestigationLine("clara", "클라라", "귀빈실 2호로 가보세요, 그곳에 남은 독약이 있어요."),
                InvestigationLine("philip", "필립", "클라라.."),
                InvestigationLine("clara", "클라라", "독약은 얼굴을 모르는 상인에게 샀어요, 아주 헐값에..."),
                InvestigationLine("philip", "필립", "그 상인은 언제 만났지?"),
                InvestigationLine("clara", "클라라", "영주님이 파티를 개최하시기 하루 전에 저에게 필요하지 않냐면서 독약과 계획을 주고 사라졌어요."),
                InvestigationLine("philip", "필립", "그것 참 타이밍이 딱 좋았군."),
                InvestigationLine("philip", "필립", "혹시 영주가 최근 어디에 자주 들렀는지 알고 있소?"),
                InvestigationLine("clara", "클라라", "파티 때문인지 귀빈실에 자주 가시는 걸 봤어요."),
                InvestigationLine("clara", "클라라", "파티가 시작하기 전에 오신 귀빈들도 계셨거든요."),
                InvestigationLine("philip", "필립", "그대의 증언은 내가 유용하게 써주지."),
            ],
            exit_lines=[
                InvestigationLine(
                    "philip",
                    "필립",
                    "귀빈실2호인가..",
                    is_monologue=True,
                ),
            ],
        ),
        InvestigationSpot(
            spot_id="spot_rare_delayed_poison",
            room_id=ROOM_GUEST_2,
            label="남은 독약 (귀빈실 2호)",
            x=540.0,
            y_offset=0.0,
            clue_id=CLUE_RARE_POISON,
            clue_title=c_pois["title"],
            clue_detail=c_pois["detail"],
            room_label=c_pois["room_label"],
            required_clue_ids=(CLUE_CLARA_TESTIMONY,),
            hide_until_unlocked=True,
            lines=[
                InvestigationLine("philip", "필립", "이거군."),
                InvestigationLine("philip", "필립", "최근 귀빈실을 자주 들렸다했지...", is_monologue=True),
            ],
        ),
        InvestigationSpot(
            spot_id="spot_double_seal_letter",
            room_id=ROOM_GUEST_3,
            label="불탄 편지 조각",
            x=610.0,
            y_offset=0.0,
            clue_id=CLUE_SEAL_LETTER,
            clue_title=c_seal["title"],
            clue_detail=c_seal["detail"],
            room_label=c_seal["room_label"],
            lines=[
                InvestigationLine("philip", "필립", "바닥에 타다 만 편지 조각이 떨어져 있군...", is_monologue=True),
                InvestigationLine("philip", "필립", "내용은 대부분 재가 되었지만, 봉랍에 찍힌 두 개의 문장... 이중 인장이야.", is_monologue=True),
                InvestigationLine("philip", "필립", "누군가 은밀히 서신을 주고받고 있었어. 단순한 손님과 주최자의 관계가 아니야.", is_monologue=True),
            ],
        ),
        InvestigationSpot(
            spot_id="spot_locked_bag_office",
            room_id=ROOM_OFFICE,
            label="잠긴 가방 / 밀서함",
            x=760.0,
            y_offset=0.0,
            clue_id=CLUE_LOCKED_BAG,
            clue_title=c_bag["title"],
            clue_detail=c_bag["detail"],
            room_label=c_bag["room_label"],
            required_clue_ids=MIDGAME_PREREQ_CLUE_IDS,
            hide_until_unlocked=False,
            is_puzzle_spot=True,
            lines=[
                InvestigationLine("philip", "필립", "열렸군.", is_monologue=True),
                InvestigationLine("philip", "필립", "이건... 헨리 마크로프트의 밀서인가..? 어째서 머서 자작의 집무실에 이게...", is_monologue=True),
                InvestigationLine("philip", "필립", "...! 이건 머서 자작과 바스커 후작의 뒤를 캐고 다니던 건가..", is_monologue=True),
                InvestigationLine("philip", "필립", "자세한 내용은 없군, 하지만 이걸로 수상한 놈들이 정해졌다.", is_monologue=True),
                InvestigationLine("philip", "필립", "머서 자작과 바스커 후작... 어떤 관계인 지 자세하게 알아봐야겠어.", is_monologue=True),
            ],
        ),
    ]


def _wrap_korean_text(text: str, font: pygame.font.Font, max_w: int) -> list[str]:
    if _ext_wrap is not None:
        return _ext_wrap(text, font, max_w)
    lines: list[str] = []
    for paragraph in text.split("\n"):
        cur = ""
        for ch in paragraph:
            if font.size(cur + ch)[0] > max_w:
                if cur:
                    lines.append(cur)
                cur = ch
            else:
                cur += ch
        if cur or paragraph == "":
            lines.append(cur)
    return lines


# [AI: Gemini] 시작 - 홍준서: MidgameInvestigationController - 중반 수사 씬 연동 어댑터, 씬 전환/페이드 컨트롤러 및 UI 모달 연동
class MidgameInvestigationController:
    """
    2차 자유 수사 컨트롤러.
    초반/이전 수사에서 얻은 모든 단서의 한글 제목, 발견 위치, 상세 설명을 그대로 이어받아
    수사 수첩([I / Tab])에서 여태까지 얻은 모든 단서를 계속 확인할 수 있다.
    """

    def __init__(
        self,
        font: pygame.font.Font,
        animator: CharacterAnimator | None = None,
        rooms: dict[str, CastleRoomData] | None = None,
        char_dir: Path = CHARACTER_DIR,
        theme: UITheme | None = None,
        spots: list[InvestigationSpot] | None = None,
        small_font: pygame.font.Font | None = None,
        start_room_id: str = "hall_y",
        start_x: float = 545.0,
        play_opening_monologue: bool = True,
        initial_clue_ids: list[str] | set[str] | tuple[str, ...] | None = None,
        initial_notebook_entries: list[InvestigationSpot] | None = None,
    ) -> None:
        self.font = font
        self.small_font = small_font or font
        self.char_dir = char_dir
        self.theme = theme or UITheme()

        self.philip_animator = animator or load_character_animator(
            character_name="philip",
            char_dir=self.char_dir,
            scale=SCALE,
        )
        self.rooms = rooms if rooms is not None else create_castle_rooms(floor_y=DEFAULT_FLOOR_Y)
        self.spots: list[InvestigationSpot] = list(spots) if spots is not None else build_default_spots()

        self.draw_w, self.draw_h = self.philip_animator.get_current_frame().get_size()
        self.current_room_id = start_room_id if start_room_id in self.rooms else next(iter(self.rooms.keys()))
        self.player_x: float = start_x
        self.player_facing: str = "right"
        self.move_speed: float = MOVE_SPEED
        self.camera_x: float = 0.0
        self._snow_layers: dict[str, WindowSnow | None] = {}

        self._room_extra_animators: dict[str, list[tuple[CharacterAnimator, float, float]]] = {}
        self._load_room_extras()

        self.actor_sprites: dict[str, pygame.Surface] = {}
        self._servant_world_pos: tuple[str, float, float] | None = None
        self._servant_screen_rect: pygame.Rect | None = None
        self._load_actor_sprites()
        self._setup_office_servant_position()

        # 여태까지 얻은 모든 단서를 누적 보관하는 리스트/수첩
        self.found_clues: list[str] = []
        self.notebook_entries: list[InvestigationSpot] = []
        self.notebook_open: bool = False
        self.notebook_selected_idx: int = 0

        self._seed_initial_clues(
            initial_clue_ids=initial_clue_ids,
            initial_notebook_entries=initial_notebook_entries,
        )

        self.letterbox_overlay = LetterboxRoomOverlay(self.font, self.small_font)
        self.puzzle = LockedBagDeductionPuzzle()

        self._pending_clue_spot: InvestigationSpot | None = None
        self._clara_exit_phase: str | None = None
        self._face_clara_timer: float = 0.0
        self._fade_alpha: float = 0.0
        self._fade_target_room: tuple[str, float] | None = None
        self._pending_exit_lines: list[InvestigationLine] = []
        self._exit_trigger_room_id: str | None = None

        self._pending_office_entry: tuple[str, float] | None = None
        self.guard_convinced: bool = False

        self.banner_text: str = "목표: 하인 숙소 끝으로 가서 클라라의 이야기를 들어보세요. ([I] 수사 수첩)"
        self.banner_timer: float = 5.0

        self._active_lines: list[InvestigationLine] = []
        self._active_speaker_anchor: pygame.Rect | None = None
        self._line_index: int = 0
        self.typewriter = TypewriterState(chars_per_sec=DEFAULT_CHARS_PER_SEC)
        self.completed: bool = False
        self.demo_end_shown: bool = False
        self.demo_end_selected: int = 0
        self._demo_end_rects: list[pygame.Rect] = []
        self._demo_end_title_font = pygame.font.SysFont("malgungothic", 36, bold=True)

        self._hud_surface = pygame.Surface((WIDTH, 48), pygame.SRCALPHA)
        self._hud_surface.fill((12, 14, 22, 175))

        self._update_camera(snap=True)
        if play_opening_monologue:
            self.start_dialogue(build_opening_monologue())

    @classmethod
    def from_early_flow(
        cls,
        early_flow,
        font: pygame.font.Font,
        small_font: pygame.font.Font | None = None,
        animator: CharacterAnimator | None = None,
        rooms: dict[str, CastleRoomData] | None = None,
        start_room_id: str = "hall_y",
        start_x: float = 545.0,
        play_opening_monologue: bool = True,
    ) -> MidgameInvestigationController:
        """초반 수사(EarlyClueFlowController)에서 수집한 모든 단서를 그대로 이어받아 2차 수사를 생성한다."""
        collected_ids: list[str] = []
        converted_entries: list[InvestigationSpot] = []

        if early_flow is not None:
            nb = getattr(early_flow, "notebook", None)
            nb_entries = getattr(nb, "entries", []) if nb is not None else []
            for item in nb_entries:
                cid = getattr(item, "clue_id", None)
                if not cid:
                    continue
                collected_ids.append(cid)
                known = EARLY_CLUE_DEFINITIONS.get(cid, {})
                title = getattr(item, "title", "") or known.get("title", cid)
                room_id = getattr(item, "room_id", "") or known.get("room_id", "history")
                detail = known.get("detail") or getattr(item, "detail", "")
                converted_entries.append(
                    InvestigationSpot(
                        spot_id=f"early_{cid}",
                        room_id=room_id,
                        label=title,
                        x=float(getattr(item, "x", 0.0)),
                        clue_id=cid,
                        clue_title=title,
                        clue_detail=detail,
                        room_label=known.get("room_label", ""),
                    )
                )

            clues_dict = getattr(early_flow, "clues", {})
            if isinstance(clues_dict, dict):
                for cid, item in clues_dict.items():
                    if getattr(item, "collected", False) and cid not in collected_ids:
                        collected_ids.append(cid)
                        known = EARLY_CLUE_DEFINITIONS.get(cid, {})
                        title = getattr(item, "title", "") or known.get("title", cid)
                        room_id = getattr(item, "room_id", "") or known.get("room_id", "history")
                        detail = known.get("detail") or getattr(item, "detail", "")
                        converted_entries.append(
                            InvestigationSpot(
                                spot_id=f"early_{cid}",
                                room_id=room_id,
                                label=title,
                                x=float(getattr(item, "x", 0.0)),
                                clue_id=cid,
                                clue_title=title,
                                clue_detail=detail,
                                room_label=known.get("room_label", ""),
                            )
                        )

        return cls(
            font=font,
            small_font=small_font,
            animator=animator,
            rooms=rooms,
            start_room_id=start_room_id,
            start_x=start_x,
            play_opening_monologue=play_opening_monologue,
            initial_clue_ids=collected_ids,
            initial_notebook_entries=converted_entries,
        )

    def _make_spot_from_catalog(self, clue_id: str, clue_data: ClueData | None = None) -> InvestigationSpot:
        matched_spot = next((s for s in self.spots if s.clue_id == clue_id), None)
        known_def = EARLY_CLUE_DEFINITIONS.get(clue_id)

        if matched_spot is not None:
            resolved_detail = (
                known_def.get("detail")
                if known_def and known_def.get("detail")
                else matched_spot.clue_detail
            )
            return InvestigationSpot(
                spot_id=matched_spot.spot_id,
                room_id=matched_spot.room_id,
                label=matched_spot.clue_title or (known_def.get("title") if known_def else matched_spot.label),
                x=matched_spot.x,
                y_offset=matched_spot.y_offset,
                clue_id=matched_spot.clue_id,
                clue_title=matched_spot.clue_title or (known_def.get("title") if known_def else matched_spot.label),
                clue_detail=resolved_detail or "",
                room_label=matched_spot.room_label or (known_def.get("room_label") if known_def else ""),
            )

        if known_def is not None and known_def.get("detail"):
            return InvestigationSpot(
                spot_id=f"known_{clue_id}",
                room_id=known_def.get("room_id", "history"),
                label=known_def.get("title", clue_id),
                x=0.0,
                clue_id=clue_id,
                clue_title=known_def.get("title", clue_id),
                clue_detail=known_def.get("detail", ""),
                room_label=known_def.get("room_label", ""),
            )

        if clue_data is not None:
            detail_text = clue_data.summary or "조사를 통해 확보한 단서입니다."
            return InvestigationSpot(
                spot_id=f"history_{clue_id}",
                room_id="history",
                label=clue_data.title or clue_id,
                x=0.0,
                clue_id=clue_id,
                clue_title=clue_data.title or clue_id,
                clue_detail=detail_text,
                room_label=clue_data.found_at,
            )

        fallback_title = known_def["title"] if known_def and known_def.get("title") else clue_id
        return InvestigationSpot(
            spot_id=f"history_{clue_id}",
            room_id="history",
            label=fallback_title,
            x=0.0,
            clue_id=clue_id,
            clue_title=fallback_title,
            clue_detail="수사를 통해 확보한 단서입니다.",
        )

    def _append_clue_to_history(self, clue_id: str, entry: InvestigationSpot | None = None) -> None:
        if not clue_id:
            return
        if clue_id not in self.found_clues:
            self.found_clues.append(clue_id)

        resolved = entry or self._make_spot_from_catalog(clue_id, CASTLE_CLUE_CATALOG.get(clue_id))
        known_def = EARLY_CLUE_DEFINITIONS.get(clue_id, {})
        if not resolved.clue_title:
            resolved.clue_title = known_def.get("title") or resolved.label or clue_id
        if known_def.get("detail"):
            resolved.clue_detail = known_def["detail"]
        elif not resolved.clue_detail:
            resolved.clue_detail = "수사를 통해 확보한 단서입니다."
        if not resolved.room_label and known_def.get("room_label"):
            resolved.room_label = known_def["room_label"]

        existing_idx = next((i for i, e in enumerate(self.notebook_entries) if e.clue_id == clue_id), None)
        if existing_idx is None:
            self.notebook_entries.append(resolved)
            self.notebook_selected_idx = len(self.notebook_entries) - 1
        else:
            existing = self.notebook_entries[existing_idx]
            if resolved.clue_detail:
                existing.clue_detail = resolved.clue_detail
            if resolved.clue_title:
                existing.clue_title = resolved.clue_title
                existing.label = resolved.clue_title
            if resolved.room_label:
                existing.room_label = resolved.room_label
            if resolved.room_id and resolved.room_id != "history":
                existing.room_id = resolved.room_id

    def _seed_initial_clues(
        self,
        initial_clue_ids: list[str] | set[str] | tuple[str, ...] | None = None,
        initial_notebook_entries: list[InvestigationSpot] | None = None,
    ) -> None:
        if initial_notebook_entries:
            for item in initial_notebook_entries:
                cid = item.clue_id or item.spot_id
                self._append_clue_to_history(cid, item)

        if initial_clue_ids:
            for cid in initial_clue_ids:
                self._append_clue_to_history(cid)

        if self.notebook_entries:
            self.notebook_selected_idx = len(self.notebook_entries) - 1

    def sync_external_clues(
        self,
        clue_ids: list[str] | set[str] | tuple[str, ...],
        catalog: dict[str, ClueData] | None = None,
    ) -> None:
        """외부 씬(1차 수사/초반 탐색 등)에서 모은 단서 목록을 현재 수첩에 누적 동기화한다."""
        active_catalog = catalog if catalog is not None else CASTLE_CLUE_CATALOG
        for cid in clue_ids:
            self._append_clue_to_history(cid, self._make_spot_from_catalog(cid, active_catalog.get(cid)))

    def get_all_collected_clues(self) -> list[str]:
        """여태까지 수집한 전체 단서 ID 목록을 순서대로 반환한다."""
        return list(self.found_clues)

    def _load_room_extras(self) -> None:
        for rid, room in self.rooms.items():
            loaded: list[tuple[CharacterAnimator, float, float]] = []
            for attr_name in ("extras", "npcs", "characters"):
                items = getattr(room, attr_name, None)
                if not items:
                    continue
                for entry in items:
                    if isinstance(entry, dict):
                        char_name = entry.get("character") or entry.get("name") or entry.get("sprite")
                        x_pos = float(entry.get("x", 300.0))
                        y_off = float(entry.get("y_offset", 0.0))
                        facing = entry.get("facing", "left")
                    else:
                        char_name = (
                            getattr(entry, "character", None)
                            or getattr(entry, "character_name", None)
                            or getattr(entry, "name", None)
                        )
                        x_pos = float(getattr(entry, "x", 300.0))
                        y_off = float(getattr(entry, "y_offset", 0.0))
                        facing = getattr(entry, "facing", "left")

                    if char_name and char_name not in ("clara", "servant", "butler") and (self.char_dir / f"{char_name}_idle.png").exists():
                        anim = load_character_animator(character_name=char_name, char_dir=self.char_dir, scale=SCALE)
                        anim.set_state("idle", facing)
                        loaded.append((anim, x_pos, y_off))
            self._room_extra_animators[rid] = loaded

    def _load_actor_sprites(self) -> None:
        if (self.char_dir / "clara_idle.png").exists():
            clara_anim = load_character_animator(character_name="clara", char_dir=self.char_dir, scale=SCALE)
            clara_anim.set_state("idle", "left")
            self.actor_sprites["clara"] = clara_anim.get_current_frame()
        else:
            maid_frames = load_maid_extra_frames(self.char_dir / "Maid_extra_idle.png", cols=10, scale=SCALE)
            if maid_frames:
                self.actor_sprites["clara"] = pygame.transform.flip(maid_frames[0], True, False)

        for candidate in ("servant", "butler", "male_servant", "guard", "man_servant"):
            if (self.char_dir / f"{candidate}_idle.png").exists():
                anim = load_character_animator(character_name=candidate, char_dir=self.char_dir, scale=SCALE)
                anim.set_state("idle", "left")
                self.actor_sprites["servant"] = anim.get_current_frame()
                break

        if "servant" not in self.actor_sprites:
            w = max(32, int(self.draw_w * 0.85))
            h = max(48, int(self.draw_h * 0.92))
            fallback = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(fallback, (46, 52, 68), (w // 4, h // 3, w // 2, h // 2), border_radius=4)
            pygame.draw.circle(fallback, (212, 180, 150), (w // 2, h // 4), w // 5)
            pygame.draw.rect(fallback, (30, 34, 46), (w // 4, h // 10, w // 2, h // 10), border_radius=2)
            self.actor_sprites["servant"] = fallback

    def _setup_office_servant_position(self) -> None:
        for rid, room in self.rooms.items():
            for door in room.doors:
                if door.target_room_id == ROOM_OFFICE:
                    sx = float(door.rect.centerx) + 64.0
                    sx = min(float(room.world_w - 60.0), max(60.0, sx))
                    self._servant_world_pos = (rid, sx, 0.0)
                    return

    @property
    def current_room(self) -> CastleRoomData:
        return self.rooms[self.current_room_id]

    @property
    def is_talking(self) -> bool:
        return 0 <= self._line_index < len(self._active_lines)

    @property
    def is_leaving_clara_room(self) -> bool:
        return self._clara_exit_phase is not None

    @property
    def current_line(self) -> InvestigationLine | None:
        if self.is_talking:
            return self._active_lines[self._line_index]
        return None

    def set_banner(self, text: str, duration: float = 3.5) -> None:
        self.banner_text = text
        self.banner_timer = duration

    def has_clue(self, clue_id: str) -> bool:
        return clue_id in self.found_clues

    def prereq_progress(self) -> tuple[int, int]:
        done = sum(1 for cid in MIDGAME_PREREQ_CLUE_IDS if cid in self.found_clues)
        return done, len(MIDGAME_PREREQ_CLUE_IDS)

    def has_all_prereqs(self) -> bool:
        done, total = self.prereq_progress()
        return total > 0 and done == total

    def _is_spot_unlocked(self, spot: InvestigationSpot) -> bool:
        return all(req in self.found_clues for req in spot.required_clue_ids)

    def _is_spot_collected(self, spot: InvestigationSpot) -> bool:
        return bool(spot.clue_id and spot.clue_id in self.found_clues)

    def _visible_room_spots(self) -> list[InvestigationSpot]:
        result: list[InvestigationSpot] = []
        for spot in self.spots:
            if spot.room_id != self.current_room_id:
                continue
            if self._is_spot_collected(spot) and spot.actor_id is None:
                continue
            if spot.hide_until_unlocked and not self._is_spot_unlocked(spot):
                continue
            result.append(spot)
        return result

    def _nearest_spot(self, interact_range: float = 95.0) -> InvestigationSpot | None:
        best: InvestigationSpot | None = None
        best_dist = interact_range
        for spot in self._visible_room_spots():
            dist = abs(spot.x - self.player_x)
            if dist <= best_dist:
                best_dist = dist
                best = spot
        return best

    def _window_snow(self) -> WindowSnow | None:
        rid = self.current_room_id
        if rid not in self._snow_layers:
            self._snow_layers[rid] = create_window_snow(self.current_room)
        return self._snow_layers[rid]

    def _clamp_room_x(self, room: CastleRoomData, x_val: float) -> float:
        default_upper = float(room.world_w - 40.0)
        min_x, max_x = ROOM_WALK_BOUNDS.get(room.room_id, (40.0, default_upper))

        effective_max_x = max_x
        if room.room_id in ("hall_e1", "hall_e", "banquet_east") or "계단" in room.name:
            effective_max_x = max(max_x, default_upper)

        upper = min(default_upper, effective_max_x)
        lower = max(40.0, min(min_x, upper))
        return max(lower, min(upper, x_val))

    def _find_nearby_door(self):
        room = self.current_room
        floor_y = get_room_floor_y(room, self.player_x, self.draw_w)
        p_rect = pygame.Rect(
            int(self.player_x - self.draw_w * 0.5),
            int(floor_y - self.draw_h),
            self.draw_w,
            self.draw_h,
        )
        for door in room.doors:
            if p_rect.colliderect(door.rect.inflate(64, 36)):
                return door
        return None

    def _enter_room(self, target_room_id: str, spawn_x: float) -> None:
        if target_room_id not in self.rooms:
            return
        prev_room_id = self.current_room_id
        self.current_room_id = target_room_id
        self.player_x = self._clamp_room_x(self.rooms[target_room_id], spawn_x)
        self._update_camera(snap=True)

        if (
            self._pending_exit_lines
            and self._exit_trigger_room_id is not None
            and target_room_id != self._exit_trigger_room_id
            and prev_room_id == self._exit_trigger_room_id
        ):
            lines_to_play = self._pending_exit_lines
            self._pending_exit_lines = []
            self._exit_trigger_room_id = None
            self.start_dialogue(lines_to_play)

    def _begin_fade_to_room(self, target_room_id: str, spawn_x: float) -> None:
        if target_room_id not in self.rooms:
            return
        self._fade_target_room = (target_room_id, spawn_x)
        self._clara_exit_phase = "fade_out"

    def _try_enter_door(self, door) -> None:
        if door.locked:
            self.set_banner(door.locked_label or "문이 잠겨 있다.", 2.5)
            return

        target_id = door.target_room_id
        target_spawn_x = float(door.spawn_x) + self.draw_w * 0.5

        if target_id == ROOM_OFFICE:
            if not self.has_all_prereqs():
                done, total = self.prereq_progress()
                self.start_dialogue(build_guard_blocked_lines(), actor_anchor=self._servant_screen_rect)
                self.set_banner(f"집무실 진입 불가 — 단서 3개를 먼저 모아야 합니다. ({done}/{total})", 3.5)
                return

            if not self.guard_convinced:
                self._pending_office_entry = (target_id, target_spawn_x)
                self.start_dialogue(build_guard_convinced_lines(), actor_anchor=self._servant_screen_rect)
                self.set_banner("남자 하인을 설득해 집무실로 들어갑니다...", 3.5)
                return

        self._enter_room(target_id, target_spawn_x)

    def start_dialogue(
        self,
        lines: list[InvestigationLine],
        actor_anchor: pygame.Rect | None = None,
        pending_clue_spot: InvestigationSpot | None = None,
    ) -> None:
        if not lines:
            return
        self._active_lines = list(lines)
        self._active_speaker_anchor = actor_anchor
        self._pending_clue_spot = pending_clue_spot
        self._line_index = 0
        self.typewriter.set_text(self._active_lines[0].text, reveal_first_char=True)

    def _finish_active_dialogue(self) -> None:
        finished_spot = self._pending_clue_spot
        self._pending_clue_spot = None
        self._active_lines = []
        self._active_speaker_anchor = None
        self._line_index = 0
        self.typewriter.reset()

        if finished_spot is not None:
            self._record_spot_clue(finished_spot)
            if finished_spot.spot_id == "spot_clara_testimony":
                self._clara_exit_phase = "walk_out_1"
                self.player_facing = "left"
                self.set_banner("필립이 뒤를 돌아 방을 나서려 합니다...", 3.0)
                return

        if self._clara_exit_phase == "clara_late_line":
            self._clara_exit_phase = "face_clara"
            self._face_clara_timer = 0.85
            self.player_facing = "right"
            return

        if self._pending_office_entry is not None:
            target_id, spawn_x = self._pending_office_entry
            self._pending_office_entry = None
            self.guard_convinced = True
            self._enter_room(target_id, spawn_x)
            self.set_banner("집무실 안의 [잠긴 가방 / 밀서함]을 조사하세요.", 3.5)
            return

        if self.has_clue(CLUE_LOCKED_BAG):
            self.demo_end_shown = True
            self.demo_end_selected = 0

    def _advance_dialogue(self) -> None:
        if not self.is_talking:
            return
        if not self.typewriter.is_done:
            self.typewriter.finish_now()
            return
        if self._line_index + 1 < len(self._active_lines):
            self._line_index += 1
            self.typewriter.set_text(self._active_lines[self._line_index].text, reveal_first_char=True)
        else:
            self._finish_active_dialogue()

    def _record_spot_clue(self, spot: InvestigationSpot) -> None:
        if spot.clue_id:
            is_new = spot.clue_id not in self.found_clues
            self._append_clue_to_history(spot.clue_id, spot)
            if is_new:
                if spot.clue_id == CLUE_CLARA_TESTIMONY:
                    if spot.exit_lines:
                        self._pending_exit_lines = list(spot.exit_lines)
                        self._exit_trigger_room_id = spot.room_id
                elif spot.clue_id in MIDGAME_PREREQ_CLUE_IDS and self.has_all_prereqs():
                    self.set_banner(
                        f"[{spot.clue_title}] 획득! 누적 단서 {len(self.found_clues)}개 — 집무실로 향해 보세요!",
                        4.5,
                    )
                elif spot.clue_id == CLUE_LOCKED_BAG:
                    self.set_banner(
                        f"[{spot.clue_title}] 획득! 누적 단서 {len(self.found_clues)}개 — 밀서함의 진실이 밝혀집니다.",
                        4.5,
                    )
                else:
                    self.set_banner(
                        f"[{spot.clue_title}] 획득! 수사 수첩([I])에 저장되었습니다. (총 {len(self.found_clues)}개)",
                        3.5,
                    )

    def _spot_actor_screen_rect(self, spot: InvestigationSpot) -> pygame.Rect | None:
        if not spot.actor_id:
            return None
        sprite = self.actor_sprites.get(spot.actor_id)
        if sprite is None:
            return None
        floor_y = get_room_floor_y(self.current_room, spot.x, sprite.get_width()) + spot.y_offset
        sx = int(spot.x - self.camera_x - sprite.get_width() * 0.5)
        sy = int(floor_y - sprite.get_height())
        return pygame.Rect(sx, sy, sprite.get_width(), sprite.get_height())

    def _interact(self) -> None:
        if self.is_leaving_clara_room or self.is_talking:
            if self.is_talking:
                self._advance_dialogue()
            return

        spot = self._nearest_spot()
        if spot is None:
            return

        if spot.actor_id == "clara":
            self.player_facing = "right" if spot.x >= self.player_x else "left"

        if self._is_spot_collected(spot):
            if spot.lines:
                self.start_dialogue(spot.lines, actor_anchor=self._spot_actor_screen_rect(spot))
            return

        if not self._is_spot_unlocked(spot):
            done, total = self.prereq_progress()
            self.start_dialogue([
                InvestigationLine(
                    "philip",
                    "필립",
                    f"단단히 잠겨 있군... 열쇠나 단서가 부족해. 먼저 정황 단서 3개를 모두 찾아야겠어. ({done}/{total})",
                    is_monologue=True,
                ),
            ])
            self.set_banner(f"[{spot.clue_title or spot.label}] 잠김 — 선행 단서 3개 필요 ({done}/{total})", 3.5)
            return

        if spot.is_puzzle_spot:
            if not self.letterbox_overlay.completed:
                self.notebook_open = False
                self.puzzle.close()
                self._pending_clue_spot = spot
                self.letterbox_overlay.open()
                self.set_banner("영주의 집무실 밀서함을 열어 단서를 찾고 잠긴 가방을 여세요.", 3.5)
                return
            if not self.puzzle.solved:
                self.notebook_open = False
                self._pending_clue_spot = spot
                self.puzzle.open()
                self.set_banner("수집한 단서들과 밀서함 단서를 조합해 추론을 확정하세요.", 3.5)
                return

        if spot.lines:
            self.start_dialogue(
                spot.lines,
                actor_anchor=self._spot_actor_screen_rect(spot),
                pending_clue_spot=spot,
            )
        else:
            self._record_spot_clue(spot)

    def _handle_puzzle_key(self, key: int) -> None:
        if key in (pygame.K_UP, pygame.K_w):
            self.puzzle.move_selection(-1)
        elif key in (pygame.K_DOWN, pygame.K_s):
            self.puzzle.move_selection(1)
        elif key in (pygame.K_1, pygame.K_KP1):
            self.puzzle.selected_idx = 0
        elif key in (pygame.K_2, pygame.K_KP2):
            self.puzzle.selected_idx = min(1, len(self.puzzle.choices) - 1)
        elif key in (pygame.K_3, pygame.K_KP3):
            self.puzzle.selected_idx = min(2, len(self.puzzle.choices) - 1)
        elif key in (pygame.K_q, pygame.K_BACKSPACE, pygame.K_ESCAPE):
            self.puzzle.close()
            self.set_banner("추론 선택을 잠시 닫았습니다.", 2.5)
        elif key in (pygame.K_e, pygame.K_SPACE, pygame.K_RETURN):
            if self.puzzle.submit():
                bag_spot = self._pending_clue_spot or next((s for s in self.spots if s.clue_id == CLUE_LOCKED_BAG), None)
                self._pending_clue_spot = None
                if bag_spot is not None:
                    self._record_spot_clue(bag_spot)
                    if bag_spot.lines:
                        self.start_dialogue(bag_spot.lines)
                    else:
                        self.demo_end_shown = True
                        self.demo_end_selected = 0
                else:
                    self.demo_end_shown = True
                    self.demo_end_selected = 0

    def _update_camera(self, snap: bool = False) -> None:
        world_w = self.current_room.world_w
        max_cam = max(0.0, float(world_w - WIDTH))
        target = max(0.0, min(max_cam, self.player_x - WIDTH * 0.5))
        if snap:
            self.camera_x = target
        else:
            self.camera_x += (target - self.camera_x) * 0.16

    def _trigger_demo_end_choice(self, idx: int) -> None:
        if idx == 0:
            self.completed = True
            pygame.event.post(pygame.event.Event(pygame.USEREVENT, {"action": "demo_return_title"}))
        else:
            self.completed = True
            pygame.event.post(pygame.event.Event(pygame.QUIT))

    def handle_event(self, event: pygame.event.Event) -> None:
        if self.demo_end_shown:
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s, pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
                    self.demo_end_selected = (self.demo_end_selected + 1) % 2
                elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_e):
                    self._trigger_demo_end_choice(self.demo_end_selected)
            elif event.type == pygame.MOUSEMOTION:
                for idx, rect in enumerate(self._demo_end_rects):
                    if rect.collidepoint(event.pos):
                        self.demo_end_selected = idx
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for idx, rect in enumerate(self._demo_end_rects):
                    if rect.collidepoint(event.pos):
                        self.demo_end_selected = idx
                        self._trigger_demo_end_choice(idx)
                        break
            return

        if self.completed:
            return

        if self.letterbox_overlay.is_open:
            status = self.letterbox_overlay.handle_event(event)
            if status == "closed":
                self.set_banner("밀서함 조사를 닫았습니다.", 2.5)
            elif status == "finished":
                self.puzzle.open()
                self.set_banner("잠긴 가방을 열었습니다! 수집한 단서를 조합해 추론을 선택하세요.", 3.5)
            return

        if event.type != pygame.KEYDOWN:
            return

        if self.puzzle.is_open:
            self._handle_puzzle_key(event.key)
            return

        if self.is_leaving_clara_room or self.is_talking:
            if self.is_talking and event.key in (pygame.K_e, pygame.K_SPACE, pygame.K_RETURN):
                self._advance_dialogue()
            return

        if event.key in (pygame.K_i, pygame.K_TAB):
            self.notebook_open = not self.notebook_open
            return

        if self.notebook_open:
            if event.key in (pygame.K_UP, pygame.K_w) and self.notebook_entries:
                self.notebook_selected_idx = (self.notebook_selected_idx - 1) % len(self.notebook_entries)
            elif event.key in (pygame.K_DOWN, pygame.K_s) and self.notebook_entries:
                self.notebook_selected_idx = (self.notebook_selected_idx + 1) % len(self.notebook_entries)
            elif event.key in (pygame.K_ESCAPE, pygame.K_q):
                self.notebook_open = False
            return

        if event.key in (pygame.K_e, pygame.K_SPACE, pygame.K_RETURN):
            self._interact()
        elif event.key in (pygame.K_w, pygame.K_UP):
            door = self._find_nearby_door()
            if door is not None:
                self._try_enter_door(door)

    def _update_clara_exit_sequence(self, dt: float) -> tuple[bool, bool]:
        if self._clara_exit_phase is None:
            return False, False

        if self._clara_exit_phase == "fade_out":
            self._fade_alpha = min(255.0, self._fade_alpha + 480.0 * dt)
            if self._fade_alpha >= 255.0:
                target_id, spawn_x = self._fade_target_room or ("hall_y", 545.0)
                self._fade_target_room = None
                self._enter_room(target_id, spawn_x)
                self._clara_exit_phase = "fade_in"
            return False, False

        if self._clara_exit_phase == "fade_in":
            self._fade_alpha = max(0.0, self._fade_alpha - 480.0 * dt)
            if self._fade_alpha <= 0.0:
                self._clara_exit_phase = None
            return False, False

        if self.is_talking:
            return False, False

        clara_spot = next((s for s in self.spots if s.spot_id == "spot_clara_testimony"), None)
        clara_anchor = self._spot_actor_screen_rect(clara_spot) if clara_spot is not None else None

        if self._clara_exit_phase == "walk_out_1":
            self.player_facing = "left"
            self.player_x -= self.move_speed * 0.85 * dt
            if self.player_x <= 820.0:
                self.player_x = 820.0
                self._clara_exit_phase = "clara_late_line"
                self.start_dialogue(
                    [InvestigationLine("clara", "클라라", "믿을게요..")],
                    actor_anchor=clara_anchor,
                )
                return False, False
            return True, False

        if self._clara_exit_phase == "face_clara":
            self.player_facing = "right"
            self._face_clara_timer -= dt
            if self._face_clara_timer <= 0.0:
                self._clara_exit_phase = "walk_out_2"
                self.player_facing = "left"
            return False, False

        if self._clara_exit_phase == "walk_out_2":
            self.player_facing = "left"
            self.player_x -= self.move_speed * dt
            door = self._find_nearby_door()
            if door is not None and not door.locked:
                self._begin_fade_to_room(door.target_room_id, float(door.spawn_x) + self.draw_w * 0.5)
                return False, False
            if self.player_x <= 120.0:
                room = self.current_room
                if room.exit_left in self.rooms:
                    prev_room = self.rooms[room.exit_left]
                    entry_door = next((d for d in prev_room.doors if d.target_room_id == room.room_id), None)
                    spawn_center = (
                        (float(entry_door.spawn_x) + self.draw_w * 0.5)
                        if entry_door
                        else float(prev_room.world_w - 80.0)
                    )
                    self._begin_fade_to_room(room.exit_left, spawn_center)
                else:
                    self._clara_exit_phase = None
                return False, False
            return True, False

        return False, False

    def update(self, dt: float) -> bool:
        if self.completed:
            return True
        if self.demo_end_shown:
            return False

        dt = min(dt, 0.05)
        if self.banner_timer > 0.0:
            self.banner_timer = max(0.0, self.banner_timer - dt)

        if self.letterbox_overlay.is_open and self.letterbox_overlay.scene is not None:
            if hasattr(self.letterbox_overlay.scene, "update"):
                self.letterbox_overlay.scene.update(dt)
            return False

        for anim, _, _ in self._room_extra_animators.get(self.current_room_id, []):
            anim.update(dt)

        snow = self._window_snow()
        if snow is not None:
            snow.update(dt)

        moving = False
        running_fast = False

        if self.is_leaving_clara_room:
            moving, running_fast = self._update_clara_exit_sequence(dt)
        elif not self.is_talking and not self.puzzle.is_open and not self.notebook_open:
            keys = pygame.key.get_pressed()
            dx = 0.0
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:
                dx -= 1.0
                self.player_facing = "left"
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                dx += 1.0
                self.player_facing = "right"
            running_fast = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
            speed = RUN_SPEED if running_fast else self.move_speed

            if dx != 0.0:
                moving = True
                room = self.current_room
                self.player_x += dx * speed * dt

                if self.player_x >= room.world_w - 36.0 and room.exit_right in self.rooms:
                    next_room = self.rooms[room.exit_right]
                    entry_door = next((d for d in next_room.doors if d.target_room_id == room.room_id), None)
                    spawn_center = (float(entry_door.spawn_x) + self.draw_w * 0.5) if entry_door else 80.0
                    self._enter_room(room.exit_right, spawn_center)
                elif self.player_x <= 36.0 and room.exit_left in self.rooms:
                    prev_room = self.rooms[room.exit_left]
                    entry_door = next((d for d in prev_room.doors if d.target_room_id == room.room_id), None)
                    spawn_center = (
                        (float(entry_door.spawn_x) + self.draw_w * 0.5)
                        if entry_door
                        else float(prev_room.world_w - 80.0)
                    )
                    self._enter_room(room.exit_left, spawn_center)
                else:
                    self.player_x = self._clamp_room_x(room, self.player_x)

        if self.puzzle.is_open:
            self.philip_animator.set_state("deduce", self.player_facing)
        elif moving:
            self.philip_animator.set_state("run" if running_fast else "walk", self.player_facing)
        else:
            self.philip_animator.set_state("idle", self.player_facing)
        self.philip_animator.update(dt)

        if self.is_talking:
            self.typewriter.update(dt)

        self._update_camera(snap=False)
        return self.completed

    def _draw_puzzle_modal(self, screen: pygame.Surface) -> None:
        if not self.puzzle.is_open:
            return

        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((6, 8, 14, 185))
        screen.blit(shade, (0, 0))

        panel = pygame.Rect(110, 68, WIDTH - 220, HEIGHT - 136)
        pygame.draw.rect(screen, (24, 24, 32), panel, border_radius=12)
        pygame.draw.rect(screen, (225, 190, 105), panel, width=2, border_radius=12)

        screen.blit(self.font.render(f"◆ {self.puzzle.title}", True, (255, 228, 140)), (panel.x + 26, panel.y + 18))
        screen.blit(self.small_font.render(self.puzzle.question, True, (215, 222, 235)), (panel.x + 26, panel.y + 50))

        card_top = panel.y + 82
        card_gap = 14
        card_w = (panel.w - 52 - card_gap * 2) // 3
        card_h = 112
        role_tags = ["[단서 1 · 입수 경로]", "[단서 2 · 독성 흔적]", "[단서 3 · 배후 접점]"]

        for idx, cid in enumerate(MIDGAME_PREREQ_CLUE_IDS):
            spot = next((s for s in self.spots if s.clue_id == cid), None)
            cx = panel.x + 26 + idx * (card_w + card_gap)
            c_rect = pygame.Rect(cx, card_top, card_w, card_h)
            pygame.draw.rect(screen, (36, 38, 50), c_rect, border_radius=8)
            pygame.draw.rect(screen, (130, 165, 210), c_rect, width=1, border_radius=8)

            screen.blit(self.small_font.render(role_tags[idx], True, (150, 205, 250)), (c_rect.x + 12, c_rect.y + 8))
            title = spot.clue_title if spot else cid
            detail = spot.clue_detail if spot else ""
            screen.blit(self.small_font.render(title, True, (255, 238, 175)), (c_rect.x + 12, c_rect.y + 30))

            for line_i, d_line in enumerate(_wrap_korean_text(detail, self.small_font, card_w - 24)[:2]):
                screen.blit(self.small_font.render(d_line, True, (215, 218, 226)), (c_rect.x + 12, c_rect.y + 54 + line_i * 21))

        choice_top = card_top + card_h + 18
        choice_h = 84
        choice_gap = 10
        for idx, ch in enumerate(self.puzzle.choices):
            r = pygame.Rect(panel.x + 26, choice_top + idx * (choice_h + choice_gap), panel.w - 52, choice_h)
            selected = idx == self.puzzle.selected_idx
            pygame.draw.rect(screen, (58, 52, 42) if selected else (34, 34, 44), r, border_radius=8)
            pygame.draw.rect(screen, (245, 205, 110) if selected else (88, 92, 110), r, width=2 if selected else 1, border_radius=8)

            screen.blit(
                self.small_font.render(ch.label, True, (255, 242, 185) if selected else (232, 234, 242)),
                (r.x + 14, r.y + 10),
            )
            for d_i, d_txt in enumerate(_wrap_korean_text(ch.description, self.small_font, r.w - 28)[:2]):
                screen.blit(self.small_font.render(d_txt, True, (195, 202, 215)), (r.x + 18, r.y + 36 + d_i * 20))

        fb_col = (255, 145, 135) if self.puzzle.feedback_is_error else (165, 225, 185)
        screen.blit(self.small_font.render(self.puzzle.feedback, True, fb_col), (panel.x + 26, panel.bottom - 58))
        guide = self.small_font.render("↑/↓ (또는 1~3) 추론 선택   |   [E / Space / Enter] 단서 조합 실행   |   [Q] 닫기", True, (205, 212, 225))
        screen.blit(guide, (panel.x + 26, panel.bottom - 30))

    def _draw_notebook_modal(self, screen: pygame.Surface) -> None:
        if not self.notebook_open:
            return

        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 165))
        screen.blit(shade, (0, 0))

        panel = pygame.Rect(160, 110, WIDTH - 320, HEIGHT - 220)
        pygame.draw.rect(screen, (28, 24, 22), panel, border_radius=10)
        pygame.draw.rect(screen, (215, 180, 95), panel, width=2, border_radius=10)

        done, total = self.prereq_progress()
        bag_done = self.has_clue(CLUE_LOCKED_BAG)
        bag_state = "해결 완료" if bag_done else ("퍼즐 해금됨" if self.has_all_prereqs() else "잠김")
        header = self.font.render(
            f"수사 수첩 [I / Tab]   |   보유 단서 {len(self.found_clues)}개   |   정황 {done}/{total}   |   밀서함: {bag_state}",
            True,
            (250, 225, 140),
        )
        screen.blit(header, (panel.x + 24, panel.y + 18))

        list_box = pygame.Rect(panel.x + 24, panel.y + 62, 290, panel.h - 110)
        detail_box = pygame.Rect(panel.x + 330, panel.y + 62, panel.w - 354, panel.h - 110)
        pygame.draw.rect(screen, (38, 33, 30), list_box, border_radius=6)
        pygame.draw.rect(screen, (95, 82, 68), list_box, width=1, border_radius=6)
        pygame.draw.rect(screen, (38, 33, 30), detail_box, border_radius=6)
        pygame.draw.rect(screen, (95, 82, 68), detail_box, width=1, border_radius=6)

        if not self.notebook_entries:
            screen.blit(self.small_font.render("아직 수집한 단서가 없습니다.", True, (185, 185, 195)), (list_box.x + 16, list_box.y + 18))
        else:
            max_visible = max(1, (list_box.h - 16) // 42)
            total_entries = len(self.notebook_entries)
            start_idx = max(0, min(self.notebook_selected_idx - max_visible // 2, total_entries - max_visible))
            visible_entries = self.notebook_entries[start_idx : start_idx + max_visible]

            for offset, entry in enumerate(visible_entries):
                idx = start_idx + offset
                row = pygame.Rect(list_box.x + 10, list_box.y + 10 + offset * 42, list_box.w - 20, 36)
                selected = idx == self.notebook_selected_idx
                if selected:
                    pygame.draw.rect(screen, (72, 58, 42), row, border_radius=5)
                    pygame.draw.rect(screen, (235, 195, 95), row, width=1, border_radius=5)
                known = EARLY_CLUE_DEFINITIONS.get(entry.clue_id or "", {})
                title_txt = entry.clue_title or known.get("title") or entry.label or entry.clue_id or ""
                screen.blit(
                    self.small_font.render(f"• {title_txt}", True, (255, 240, 185) if selected else (230, 230, 238)),
                    (row.x + 10, row.y + 9),
                )

            cur = self.notebook_entries[max(0, min(len(self.notebook_entries) - 1, self.notebook_selected_idx))]
            known_cur = EARLY_CLUE_DEFINITIONS.get(cur.clue_id or "", {})
            cur_title = cur.clue_title or known_cur.get("title") or cur.label or cur.clue_id or ""
            room_title = (
                cur.room_label
                or known_cur.get("room_label")
                or (
                    "이전 조사"
                    if cur.room_id == "history"
                    else (self.rooms[cur.room_id].name if cur.room_id in self.rooms else cur.room_id)
                )
            )
            cur_detail = known_cur.get("detail") or cur.clue_detail or "상세 단서 기록입니다."

            screen.blit(self.font.render(cur_title, True, (255, 232, 145)), (detail_box.x + 20, detail_box.y + 18))
            screen.blit(self.small_font.render(f"발견 위치: {room_title}", True, (180, 190, 210)), (detail_box.x + 20, detail_box.y + 54))

            y_cursor = 94
            for line in _wrap_korean_text(cur_detail, self.small_font, detail_box.w - 40):
                screen.blit(self.small_font.render(line, True, (238, 238, 244)), (detail_box.x + 20, detail_box.y + y_cursor))
                y_cursor += 25

        screen.blit(self.small_font.render("↑/↓ 단서 선택   I / Tab 수첩 닫기", True, (195, 200, 215)), (panel.x + 24, panel.bottom - 30))

    def _draw_demo_end_modal(self, screen: pygame.Surface) -> None:
        if not self.demo_end_shown:
            return

        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((6, 8, 14, 215))
        screen.blit(shade, (0, 0))

        box = pygame.Rect(WIDTH // 2 - 350, HEIGHT // 2 - 175, 700, 350)
        pygame.draw.rect(screen, (24, 26, 36), box, border_radius=12)
        pygame.draw.rect(screen, (225, 195, 112), box, width=2, border_radius=12)

        main_msg = self._demo_end_title_font.render("데모 버전 플레이가 끝났습니다", True, (252, 238, 196))
        sub_msg = self.font.render("플레이 해주셔서 감사합니다", True, (218, 226, 242))
        screen.blit(main_msg, main_msg.get_rect(center=(box.centerx, box.y + 82)))
        screen.blit(sub_msg, sub_msg.get_rect(center=(box.centerx, box.y + 142)))

        btn_labels = ["타이틀로 돌아가기", "게임 종료"]
        self._demo_end_rects = []
        btn_w, btn_h = 240, 48
        gap = 28
        total_w = btn_w * 2 + gap
        start_x = box.centerx - total_w // 2
        btn_y = box.y + 225

        for idx, label in enumerate(btn_labels):
            rect = pygame.Rect(start_x + idx * (btn_w + gap), btn_y, btn_w, btn_h)
            self._demo_end_rects.append(rect)
            is_sel = idx == self.demo_end_selected
            pygame.draw.rect(screen, (62, 52, 34) if is_sel else (34, 38, 52), rect, border_radius=8)
            pygame.draw.rect(screen, (248, 210, 114) if is_sel else (110, 120, 145), rect, width=2 if is_sel else 1, border_radius=8)
            txt = self.font.render(label, True, (255, 246, 216) if is_sel else (220, 226, 238))
            screen.blit(txt, txt.get_rect(center=rect.center))

# [AI] 끝
    def draw(self, screen: pygame.Surface) -> None:
        room = self.current_room
        cam_x = int(self.camera_x)
        t_sec = pygame.time.get_ticks() / 1000.0
        pulse = 0.5 + 0.5 * math.sin(t_sec * 4.0)

        if room.bg_image is not None:
            screen.blit(room.bg_image, (-cam_x, 0))
        else:
            screen.fill(room.bg_color)
            pygame.draw.line(screen, (150, 155, 175), (0, room.floor_y), (WIDTH, room.floor_y), 3)

        snow = self._window_snow()
        if snow is not None:
            snow.draw(screen, cam_x, "far")

        for anim, ex_x, ex_y_off in self._room_extra_animators.get(self.current_room_id, []):
            ex_frame = anim.get_current_frame()
            ex_floor = get_room_floor_y(room, ex_x - ex_frame.get_width() * 0.5, ex_frame.get_width()) + ex_y_off
            screen.blit(ex_frame, (int(ex_x - cam_x - ex_frame.get_width() * 0.5), int(ex_floor - ex_frame.get_height())))

        self._servant_screen_rect = None
        if self._servant_world_pos is not None and self._servant_world_pos[0] == self.current_room_id:
            _, sv_x, sv_y_off = self._servant_world_pos
            sv_sprite = self.actor_sprites.get("servant")
            if sv_sprite is not None:
                sv_floor = get_room_floor_y(room, sv_x - sv_sprite.get_width() * 0.5, sv_sprite.get_width()) + sv_y_off
                sv_px = int(sv_x - cam_x - sv_sprite.get_width() * 0.5)
                sv_py = int(sv_floor - sv_sprite.get_height())
                screen.blit(sv_sprite, (sv_px, sv_py))
                self._servant_screen_rect = pygame.Rect(sv_px, sv_py, sv_sprite.get_width(), sv_sprite.get_height())

        ui_blocked = (
            self.is_talking
            or self.is_leaving_clara_room
            or self.puzzle.is_open
            or self.notebook_open
            or self.letterbox_overlay.is_open
            or self.demo_end_shown
        )
        nearest = self._nearest_spot() if not ui_blocked else None

        for spot in self._visible_room_spots():
            if spot.actor_id and spot.actor_id in self.actor_sprites:
                actor_surf = self.actor_sprites[spot.actor_id]
                a_floor_y = get_room_floor_y(room, spot.x - actor_surf.get_width() * 0.5, actor_surf.get_width()) + spot.y_offset
                ax = int(spot.x - cam_x - actor_surf.get_width() * 0.5)
                ay = int(a_floor_y - actor_surf.get_height())
                screen.blit(actor_surf, (ax, ay))

            sx = int(spot.x - cam_x)
            sy = int(get_room_floor_y(room, spot.x - 20, 40) + spot.y_offset - 28)
            is_near = nearest is not None and nearest.spot_id == spot.spot_id
            unlocked = self._is_spot_unlocked(spot)

            if not unlocked:
                glow_rgb = (165, 165, 180)
            elif spot.is_puzzle_spot:
                glow_rgb = (130, 210, 255)
            else:
                glow_rgb = (255, 222, 115)

            glow_r = int(18 + pulse * 8)
            glow_surf = pygame.Surface((glow_r * 2 + 8, glow_r * 2 + 8), pygame.SRCALPHA)
            gc = glow_surf.get_width() // 2
            pygame.draw.circle(glow_surf, (*glow_rgb, int(55 + pulse * 65)), (gc, gc), glow_r)
            screen.blit(glow_surf, (sx - gc, sy - gc))

            pygame.draw.circle(screen, (20, 22, 32), (sx, sy), 9)
            pygame.draw.circle(screen, (255, 240, 170) if is_near else glow_rgb, (sx, sy), 9, 2)

            if is_near and not ui_blocked:
                if not unlocked:
                    done, total = self.prereq_progress()
                    prompt = f"[E] {spot.label} (단서 {done}/{total} 필요)"
                elif spot.is_puzzle_spot:
                    prompt = f"[E] {spot.label} — 밀서함 퍼즐"
                else:
                    prompt = f"[E] {spot.label}"
                tag = self.small_font.render(prompt, True, (255, 235, 175))
                screen.blit(tag, (sx - tag.get_width() // 2, sy - 30))

        near_door = self._find_nearby_door()
        if near_door is not None and nearest is None and not ui_blocked:
            raw_label = near_door.locked_label if (near_door.locked and near_door.locked_label) else near_door.label
            if self.has_all_prereqs() and "잠겨 있음" in raw_label:
                d_txt = raw_label.replace("— 잠겨 있음", "").strip()
            else:
                d_txt = raw_label
            d_surf = self.small_font.render(d_txt, True, (230, 238, 255))
            screen.blit(
                d_surf,
                (
                    int(self.player_x - cam_x - d_surf.get_width() // 2),
                    int(get_room_floor_y(room, self.player_x - self.draw_w * 0.5, self.draw_w) - self.draw_h - 26),
                ),
            )

        sprite = self.philip_animator.get_current_frame()
        floor_y = get_room_floor_y(room, self.player_x - sprite.get_width() * 0.5, sprite.get_width())
        px = int(self.player_x - cam_x - sprite.get_width() * 0.5)
        py = int(floor_y - sprite.get_height())
        screen.blit(sprite, (px, py))
        player_anchor = pygame.Rect(px, py, sprite.get_width(), sprite.get_height())

        if snow is not None:
            snow.draw(screen, cam_x, "near")

        line = self.current_line
        if line is not None:
            is_philip = line.speaker_id == "philip"
            if is_philip:
                anchor = player_anchor
            elif line.speaker_id == "servant" and self._servant_screen_rect is not None:
                anchor = self._servant_screen_rect
            else:
                anchor = self._active_speaker_anchor or player_anchor

            draw_speech_box(
                screen=screen,
                font=self.font,
                message=line.text,
                anchor_rect=anchor,
                bg_color=self.theme.player_bubble_bg if is_philip else self.theme.prop_bubble_bg,
                border_color=self.theme.player_bubble_border if is_philip else (215, 185, 105),
                text_color=self.theme.text_color,
                speaker=line.speaker_name,
                typewriter=self.typewriter,
                monologue=line.is_monologue,
            )

        screen.blit(self._hud_surface, (0, 0))
        done, total = self.prereq_progress()
        bag_status = "해결 완료" if self.has_clue(CLUE_LOCKED_BAG) else ("퍼즐 해금" if self.has_all_prereqs() else "잠김")
        info = self.font.render(
            f"{room.name}  |  누적 단서 {len(self.found_clues)}개  |  정황 {done}/{total}  |  밀서함: {bag_status}",
            True,
            (235, 240, 250),
        )
        screen.blit(info, (20, 12))

        if self.banner_timer > 0.0:
            b_surf = self.small_font.render(self.banner_text, True, (255, 236, 155))
            b_rect = pygame.Rect(0, 56, b_surf.get_width() + 24, 30)
            b_rect.centerx = WIDTH // 2
            b_bg = pygame.Surface((b_rect.w, b_rect.h), pygame.SRCALPHA)
            b_bg.fill((18, 20, 30, 215))
            screen.blit(b_bg, b_rect.topleft)
            pygame.draw.rect(screen, (220, 185, 90), b_rect, width=1, border_radius=5)
            screen.blit(b_surf, b_surf.get_rect(center=b_rect.center))

        hint = self.small_font.render("A/D 또는 ←/→ 이동   W/↑ 문 이동   E 조사/대화   I/Tab 단서창   ESC 메뉴", True, (220, 228, 240))
        screen.blit(hint, (WIDTH // 2 - hint.get_width() // 2, HEIGHT - 34))

        if self._fade_alpha > 0.0:
            fade_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            fade_surf.fill((0, 0, 0, int(min(255.0, self._fade_alpha))))
            screen.blit(fade_surf, (0, 0))

        self.letterbox_overlay.draw(screen)
        self._draw_puzzle_modal(screen)
        self._draw_notebook_modal(screen)
        self._draw_demo_end_modal(screen)


if __name__ == "__main__":
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("2차 자유 수사 단독 테스트 (누적 단서창 + guest_room_puzzle.py 연동)")
    clock = pygame.time.Clock()

    font = pygame.font.SysFont("malgungothic", 20)
    small_font = pygame.font.SysFont("malgungothic", 16)

    early_clues = ["debt_notice", "broken_wineglass", "poison_vial", "tyrant_ledger"]
    controller = MidgameInvestigationController(
        font=font,
        small_font=small_font,
        initial_clue_ids=early_clues,
    )
    running = True
    while running:
        dt = clock.tick(60) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.USEREVENT and getattr(event, "action", "") == "demo_return_title":
                controller.demo_end_shown = False
                controller.completed = False
                controller.current_room_id = "hall_y"
                controller.player_x = 545.0
                controller._update_camera(snap=True)
            elif (
                event.type == pygame.KEYDOWN
                and event.key == pygame.K_ESCAPE
                and not controller.letterbox_overlay.is_open
                and not controller.puzzle.is_open
                and not controller.notebook_open
                and not controller.demo_end_shown
            ):
                running = False
            else:
                controller.handle_event(event)

        if controller.update(dt):
            print("2차 자유 수사 완료 -> 누적 단서:", controller.get_all_collected_clues())
            running = False

        controller.draw(screen)
        pygame.display.flip()

    pygame.quit()