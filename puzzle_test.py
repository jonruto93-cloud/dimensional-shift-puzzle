"""
헨리 마크로프트 사건 - [악덕 귀족 소문 장부] 시간선 재구성 & 가설 토글 퍼즐

흐름:
  1단계 [시간선 재구성]
     장부 구절을 날짜 도장에 맞춰 오른쪽 시간선에 드래그해 배치한다.
     (날짜가 번진 구절은 문맥으로 위치를 추리) → [시간순 확정]
     → 확정되면 '눈으로 인한 정비'가 폭설보다 먼저라는 인과 역전이 드러난다.
  2단계 [가설 토글]
     가설 A(악덕 귀족) / 가설 B(위장한 충신)를 번갈아 대입해 같은 장부를 다시 읽는다.
     두 가설에서 판정이 '뒤집히는' 구절 = 결정적 증거.
     시간선의 구절을 왼쪽 증거 슬롯 2개로 드래그해 지목 → [증거 제출]

조작:
  - 구절 드래그: 시간선에 배치 / 배치된 구절을 다시 드래그하면 이동·교체
  - 2단계: A/B 버튼 또는 TAB = 가설 전환, 구절 클릭 = 판독, 구절 드래그 = 증거 지목
  - R: 다시 하기 / ESC: 종료
"""
import sys
import pygame

WIDTH, HEIGHT = 1240, 720
FPS = 60

# 가설을 전환한 직후, 판정이 뒤집힌 구절을 잠깐 반짝여 줄지 여부.
# 난이도를 올리고 싶으면 False 로 바꾸면 플레이어가 직접 비교해야 한다.
FLASH_ON_TOGGLE = True
FLASH_FRAMES = 45

BG = (20, 16, 14)
PANEL = (38, 30, 26)
CARD_BG = (56, 44, 36)
CARD_SEL = (82, 62, 42)
SLOT_BG = (29, 23, 20)
BORDER = (145, 112, 70)
TEXT = (240, 230, 210)
SUB = (178, 160, 132)
GOLD = (232, 192, 102)
GREEN = (132, 204, 132)
RED = (224, 102, 92)
CRACK_COL = (235, 120, 72)
BLUE = (130, 170, 220)
PAPER = (232, 220, 192)
INK = (52, 38, 26)

DOC_INFO = {
    "title": "마크로프트 영지 세수 및 지출 기록철 (재열람)",
}

HYPOTHESES = {
    "A": {
        "name": "가설 A: 악덕 귀족",
        "text": '"헨리 마크로프트는 영지를 착취한 악덕 귀족이다."',
        "color": CRACK_COL,
    },
    "B": {
        "name": "가설 B: 위장한 충신",
        "text": '"헨리 마크로프트는 목적이 있어 일부러 악역을 연기하고 있다."',
        "color": GREEN,
    },
}

VERDICT_LABEL = {"fit": "부합", "clash": "모순", "none": "무관"}
VERDICT_COL = {"fit": GREEN, "clash": RED, "none": SUB}
VERDICT_BG = {"fit": (40, 70, 44), "clash": (92, 38, 34), "none": (60, 52, 44)}

# verdict: 가설별 (판정, 필립 경 대사)
#   fit = 부합 / clash = 모순 / none = 무관
# 두 가설에서 판정이 다른 구절(= 뒤집히는 구절)이 결정적 증거가 된다.
SEGMENTS = [
    {
        "id": "s_tax",
        "text": "남부·외곽 영지에서 동절기 세수 총 £180 징수.",
        "date": "11/13",
        "smudged": False,
        "verdict": {
            "A": ("fit", '필립 경: "£180 징수. 착취설엔 딱 맞는 숫자지. 다만 거뒀다는 사실만으로는 어느 쪽 가설도 흔들리지 않아."'),
            "B": ("fit", '필립 경: "자금을 모으려면 세수부터 거둬야 해. 가면을 쓴 쪽이라도 똑같이 설명되는 기록이야."'),
        },
    },
    {
        "id": "s_road",
        "text": "눈으로 인한 가도 정비 명목으로 £48 12s 지출.",
        "date": "11/10",
        "smudged": False,
        "verdict": {
            "A": ("clash", '필립 경: "눈도 오기 전에 \'눈으로 인한\' 정비비가 먼저 나갔어. 단순한 탐욕으로는 이런 계획적인 자금 이동이 설명이 안 돼."'),
            "B": ("fit", '필립 경: "눈이 오기도 전에 나간 돈이라... 정비는 명분이고 자금을 다른 곳으로 옮긴 거라면 앞뒤가 맞아."'),
        },
    },
    {
        "id": "s_winter",
        "text": "초겨울 한파 예보에 따라 성내 창고 점검 완료.",
        "date": "11/8",
        "smudged": False,
        "verdict": {
            "A": ("none", '필립 경: "한파 대비 창고 점검은 어느 영주나 하는 일이야. 악당이든 충신이든 달라질 게 없군."'),
            "B": ("none", '필립 경: "가설을 바꿔도 읽는 방식이 그대로야. 계절이 바뀌면 으레 하는 일이지."'),
        },
    },
    {
        "id": "s_garrison",
        "text": "성채 방비 및 영지 유지에 £72 8s, 잔여 £59 기록.",
        "date": "11/18",
        "smudged": False,
        "verdict": {
            "A": ("none", '필립 경: "방비와 유지에 £72 8s, 잔여 £59. 어느 장부에나 있는 평범한 내역이야."'),
            "B": ("none", '필립 경: "180에서 48 12s와 72 8s를 빼면 정확히 59. 숫자는 깔끔해. 어느 가설에서든 평범한 내역이지."'),
        },
    },
    {
        "id": "s_rumor",
        "text": "폭설 전야의 가혹한 징수라는 소문이 성 안에 퍼짐.",
        "date": "11/16",
        "smudged": False,
        "verdict": {
            "A": ("fit", '필립 경: "\'가혹한 징수\' 소문은 착취설의 출발점이지. 하지만 소문은 증거가 아니라 출발점일 뿐이야."'),
            "B": ("fit", '필립 경: "악역의 가면이 제대로 먹혔다는 뜻이기도 하지. 소문은 어느 쪽 가설에서든 그대로 읽히는군."'),
        },
    },
    {
        "id": "s_stable",
        "text": "영지민들의 대규모 소요나 영지 붕괴 징후는 없음.",
        "date": "12/상",
        "smudged": True,
        "pickup": '필립 경: "날짜가 번졌어. \'징후는 없음\'이라는 총평이니, 한참 지난 뒤에 쓴 기록일 거야."',
        "verdict": {
            "A": ("clash", '필립 경: "보름이 넘도록 소요도, 붕괴 징후도 없다고? 진짜 수탈이었다면 영지가 이렇게 멀쩡할 수 없어."'),
            "B": ("fit", '필립 경: "영지가 멀쩡하다는 건 걷은 돈이 영지를 망치는 데 쓰이지 않았다는 뜻이지. 가면 뒤에서 균형을 잡았다면 말이 돼."'),
        },
    },
]

# 시간선 정답 (None = 폭설 시작 고정 마커)
TIMELINE = ["s_winter", "s_road", "s_tax", None, "s_rumor", "s_garrison", "s_stable"]
SNOW_IDX = TIMELINE.index(None)

# 가설을 바꾸면 판정이 뒤집히는 구절 = 결정적 증거
FLIPPING = {s["id"] for s in SEGMENTS if s["verdict"]["A"][0] != s["verdict"]["B"][0]}

REWARD = {
    "title": "재해석된 [악덕 귀족 소문 장부]",
    "monologue": (
        '필립 경: "눈이 오기도 전에 눈 때문이라며 나간 돈, 그리고 수탈당했는데도 멀쩡한 영지... '
        '악당이라는 가설은 이 두 줄을 설명하지 못해. 가면이었다면 전부 맞아떨어지지."'
    ),
    "desc": "같은 장부도 가설이 바뀌면 다르게 읽힌다. 가설을 뒤집어도 변하지 않는 구절은 증거가 아니었고, 뒤집히는 두 구절이 헨리의 가면을 드러냈다.",
}


def load_font(size):
    for name in (
        "malgungothic",
        "applesdgothicneo",
        "applegothic",
        "nanumgothic",
        "notosanscjkkr",
        "notosanskr",
    ):
        path = pygame.font.match_font(name)
        if path:
            return pygame.font.Font(path, size)
    return pygame.font.Font(None, size)


def wrap_text(text, font, max_w):
    lines, cur = [], ""
    for ch in text:
        if font.size(cur + ch)[0] > max_w:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


# [AI: Gemini] 시작 - 홍준서: TimelineHypothesisScene - 추리 퍼즐 타임라인/가설 검증 테스트 모듈
class TimelineHypothesisScene:
    def __init__(self, fonts):
        self.f_title, self.f_body, self.f_small, self.f_tiny = fonts
        self.by_id = {s["id"]: s for s in SEGMENTS}

        # 1단계 왼쪽: 장부 원문 카드 (드래그 소스)
        self.ledger_rects = [
            pygame.Rect(68, 166 + i * 64, 540, 56) for i in range(len(SEGMENTS))
        ]

        # 오른쪽: 시간선 슬롯 7개 (폭설 마커 1개 고정 + 빈 슬롯 6개)
        self.slot_rects = [
            pygame.Rect(646, 136 + i * 60, 554, 54) for i in range(len(TIMELINE))
        ]

        # 2단계 왼쪽: 가설 토글 / 증거 슬롯
        self.hyp_btns = {
            "A": pygame.Rect(68, 166, 264, 64),
            "B": pygame.Rect(344, 166, 264, 64),
        }
        self.evi_rects = [pygame.Rect(68, 382, 540, 60), pygame.Rect(68, 450, 540, 60)]
        self.submit_btn = pygame.Rect(448, 528, 160, 36)

        self.confirm_btn = pygame.Rect(944, 562, 134, 34)
        self.reset_btn = pygame.Rect(1090, 562, 110, 34)
        self.reset()

    # ------------------------------------------------------------------ 상태
    def reset(self):
        self.stage = 0  # 0: 시간선 재구성, 1: 가설 토글
        self.slots = [None] * len(TIMELINE)
        self.wrong = set()

        self.drag_id = None
        self.drag_origin = None  # ("ledger", None) / ("slot", idx) / ("tl", idx)
        self.drag_pos = (0, 0)
        self.drag_start = (0, 0)

        self.hyp = "A"
        self.seen = {"A"}
        self.flash = 0
        self.flash_ids = set()
        self.evidence = [None, None]

        self.solved = False
        self.msg = '필립 경: "장부를 읽는 순서부터 틀렸을지도 몰라. 기록을 날짜순으로 세워 놓고 다시 보자."'
        self.msg_color = GOLD

    def update(self):
        if self.flash > 0:
            self.flash -= 1

    def placed_ids(self):
        return {s for s in self.slots if s}

    def verdict(self, sid, hyp=None):
        return self.by_id[sid]["verdict"][hyp or self.hyp][0]

    def set_msg(self, text, color=TEXT):
        self.msg = text
        self.msg_color = color

    # ------------------------------------------------------------- 1단계 로직
    def confirm_timeline(self):
        if any(self.slots[i] is None for i in range(len(TIMELINE)) if i != SNOW_IDX):
            self.set_msg('필립 경: "아직 비어 있는 시간대가 있어. 구절을 전부 배치하고 확정하자."', SUB)
            return
        wrong = {
            i for i in range(len(TIMELINE))
            if i != SNOW_IDX and self.slots[i] != TIMELINE[i]
        }
        if wrong:
            self.wrong = wrong
            self.set_msg(
                f'필립 경: "{len(wrong)}개의 구절이 제 자리가 아니야. 날짜 도장과 폭설(11/14)을 기준으로 다시 맞춰 보자."',
                RED,
            )
            return
        self.stage = 1
        self.wrong = set()
        self.hyp = "A"
        self.seen = {"A"}
        self.set_msg(
            '필립 경: "시간순으로 세우고 보니... 가도 정비가 폭설보다 먼저잖아? 같은 장부를 가설 A, B로 번갈아 읽어 보자."',
            CRACK_COL,
        )

    # ------------------------------------------------------------- 2단계 로직
    def set_hyp(self, h):
        if h == self.hyp:
            return
        prev = self.hyp
        self.hyp = h
        self.seen.add(h)
        self.flash_ids = {
            s["id"] for s in SEGMENTS if self.verdict(s["id"], prev) != self.verdict(s["id"], h)
        }
        self.flash = FLASH_FRAMES if FLASH_ON_TOGGLE else 0
        self.set_msg(
            f'필립 경: "{HYPOTHESES[h]["name"].split(": ")[1]}라는 전제로 장부를 다시 읽어 볼까..."',
            HYPOTHESES[h]["color"],
        )

    def inspect(self, sid):
        v, line = self.by_id[sid]["verdict"][self.hyp]
        self.set_msg(line, VERDICT_COL[v] if v != "none" else SUB)

    def place_evidence(self, sid, k):
        for i in range(len(self.evidence)):
            if self.evidence[i] == sid:
                self.evidence[i] = None
        self.evidence[k] = sid
        self.set_msg('필립 경: "이 구절을 결정적 증거로 지목해 보자."', GOLD)

    def submit_evidence(self):
        if None in self.evidence:
            self.set_msg('필립 경: "증거 슬롯 두 칸을 모두 채워야 제출할 수 있어."', SUB)
            return
        if len(self.seen) < 2:
            self.set_msg('필립 경: "아직 한쪽 가설로만 읽어 봤어. 반대쪽 가설로도 장부를 읽어 보고 판단하자."', SUB)
            return
        chosen = set(self.evidence)
        if chosen == FLIPPING:
            self.solved = True
            self.set_msg(REWARD["monologue"], GREEN)
            return
        good = chosen & FLIPPING
        if good:
            self.set_msg(
                '필립 경: "하나는 제대로 짚었어. 그런데 다른 하나는 가설을 뒤집어도 판정이 그대로야. 증거라면 읽는 방식이 달라져야지."',
                CRACK_COL,
            )
        else:
            self.set_msg(
                '필립 경: "둘 다 가설을 바꿔도 그대로 읽히는 구절이야. A와 B를 오가며 판정이 뒤집히는 구절을 찾아보자."',
                RED,
            )

    # ------------------------------------------------------------------ 입력
    def start_drag(self, sid, origin, pos):
        self.drag_id = sid
        self.drag_origin = origin
        self.drag_pos = pos
        self.drag_start = pos
        if self.stage == 0:
            seg = self.by_id[sid]
            if seg.get("pickup"):
                self.set_msg(seg["pickup"], TEXT)
            else:
                self.set_msg(
                    f'필립 경: "{seg["date"]} 기록이군. 폭설(11/14)보다 앞일까, 뒤일까?"', TEXT
                )

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r:
                self.reset()
                return
            if event.key == pygame.K_TAB and self.stage == 1 and not self.solved:
                self.set_hyp("B" if self.hyp == "A" else "A")
                return

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            if self.reset_btn.collidepoint(pos):
                self.reset()
                return
            if self.solved:
                return
            if self.stage == 0:
                self.down_stage0(pos)
            else:
                self.down_stage1(pos)

        elif event.type == pygame.MOUSEMOTION and self.drag_id:
            self.drag_pos = event.pos

        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.drag_id:
            self.release(event.pos)

    def down_stage0(self, pos):
        if self.confirm_btn.collidepoint(pos):
            self.confirm_timeline()
            return
        # 시간선에 놓인 구절 다시 집기
        for i, rect in enumerate(self.slot_rects):
            if i != SNOW_IDX and self.slots[i] and rect.collidepoint(pos):
                sid = self.slots[i]
                self.slots[i] = None
                self.wrong.clear()
                self.start_drag(sid, ("slot", i), pos)
                return
        # 장부 원문에서 집기
        placed = self.placed_ids()
        for seg, rect in zip(SEGMENTS, self.ledger_rects):
            if seg["id"] not in placed and rect.collidepoint(pos):
                self.start_drag(seg["id"], ("ledger", None), pos)
                return

    def down_stage1(self, pos):
        for h, rect in self.hyp_btns.items():
            if rect.collidepoint(pos):
                self.set_hyp(h)
                return
        if self.submit_btn.collidepoint(pos):
            self.submit_evidence()
            return
        for k, rect in enumerate(self.evi_rects):
            if rect.collidepoint(pos) and self.evidence[k]:
                self.evidence[k] = None
                self.set_msg('필립 경: "지목을 거뒀어. 다시 생각해 보자."', SUB)
                return
        for i, rect in enumerate(self.slot_rects):
            if i != SNOW_IDX and self.slots[i] and rect.collidepoint(pos):
                self.start_drag(self.slots[i], ("tl", i), pos)
                return

    def release(self, pos):
        sid, origin = self.drag_id, self.drag_origin
        self.drag_id = None

        if self.stage == 0:
            target = None
            for i, rect in enumerate(self.slot_rects):
                if i != SNOW_IDX and rect.collidepoint(pos):
                    target = i
                    break
            if target is None:
                if origin[0] == "slot":  # 허공에 놓으면 원래 자리로
                    self.slots[origin[1]] = sid
                return
            occupant = self.slots[target]
            self.slots[target] = sid
            if occupant and origin[0] == "slot":
                self.slots[origin[1]] = occupant  # 자리 교체
            self.wrong.clear()
            if all(self.slots[i] for i in range(len(TIMELINE)) if i != SNOW_IDX):
                self.set_msg('필립 경: "전부 배치했어. 이 순서가 맞는지 [시간순 확정]으로 확인해 보자."', GOLD)
            return

        # 2단계
        moved = abs(pos[0] - self.drag_start[0]) + abs(pos[1] - self.drag_start[1]) > 8
        if not moved:
            self.inspect(sid)
            return
        for k, rect in enumerate(self.evi_rects):
            if rect.collidepoint(pos):
                self.place_evidence(sid, k)
                return

    # ------------------------------------------------------------------ 그리기
    def draw_slot(self, surf, i, rect, hover):
        if i == SNOW_IDX:
            pygame.draw.rect(surf, (36, 46, 64), rect, border_radius=8)
            pygame.draw.rect(surf, BLUE, rect, 2, border_radius=8)
            surf.blit(self.f_small.render("11/14", True, BLUE), (rect.x + 10, rect.centery - 9))
            surf.blit(
                self.f_body.render("폭설 시작 — 성 안팎의 길이 끊김", True, TEXT),
                (rect.x + 72, rect.centery - 11),
            )
            return

        sid = self.slots[i]
        hot = bool(self.drag_id) and self.stage == 0 and rect.collidepoint(hover)

        if sid is None:
            pygame.draw.rect(surf, SLOT_BG, rect, border_radius=8)
            pygame.draw.rect(
                surf, RED if i in self.wrong else (GOLD if hot else (115, 92, 68)),
                rect, 2 if hot else 1, border_radius=8,
            )
            surf.blit(
                self.f_small.render("빈 시간대 — 구절을 여기로 드래그", True, SUB),
                (rect.x + 72, rect.centery - 9),
            )
            return

        seg = self.by_id[sid]
        ghosted = self.drag_id == sid and self.stage == 1
        hovering = rect.collidepoint(hover) and not self.drag_id
        pygame.draw.rect(surf, SLOT_BG if ghosted else (CARD_SEL if (hovering or hot) else CARD_BG),
                         rect, border_radius=8)

        border, width = BORDER, 1
        if i in self.wrong:
            border, width = RED, 2
        elif hot or hovering:
            border, width = GOLD, 2
        if self.stage == 1:
            if sid in self.evidence:
                border, width = GOLD, 2
            if self.flash > 0 and sid in self.flash_ids:
                border = GOLD if (self.flash // 6) % 2 == 0 else CRACK_COL
                width = 3
        pygame.draw.rect(surf, border, rect, width, border_radius=8)
        if ghosted:
            return

        if self.stage == 1 and sid in self.evidence:
            pygame.draw.rect(surf, GOLD, (rect.x + 2, rect.y + 6, 4, rect.h - 12), border_radius=2)

        date_txt = "날짜?" if seg["smudged"] else seg["date"]
        surf.blit(self.f_small.render(date_txt, True, SUB if seg["smudged"] else GOLD), (rect.x + 12, rect.y + 7))
        if self.stage == 1 and sid == "s_road":
            surf.blit(self.f_tiny.render("눈보다 앞!", True, RED), (rect.x + 12, rect.y + 31))

        text_w = rect.w - 72 - (112 if self.stage == 1 else 16)
        y = rect.y + 7
        for line in wrap_text(seg["text"], self.f_small, text_w)[:2]:
            surf.blit(self.f_small.render(line, True, TEXT), (rect.x + 72, y))
            y += 20

        if self.stage == 1:
            v = self.verdict(sid)
            pill = pygame.Rect(rect.right - 100, rect.y + 6, 88, 26)
            pygame.draw.rect(surf, VERDICT_BG[v], pill, border_radius=13)
            pygame.draw.rect(surf, VERDICT_COL[v], pill, 1, border_radius=13)
            lab = self.f_small.render(VERDICT_LABEL[v], True, VERDICT_COL[v])
            surf.blit(lab, lab.get_rect(center=pill.center))
            other = "B" if self.hyp == "A" else "A"
            if other in self.seen:
                ov = self.verdict(sid, other)
                tiny = self.f_tiny.render(f"{other}에선 {VERDICT_LABEL[ov]}", True, SUB)
                surf.blit(tiny, tiny.get_rect(center=(pill.centerx, rect.y + 43)))

    def draw_stage0_left(self, surf, hover):
        pygame.draw.rect(surf, PAPER, (48, 112, 580, 490), border_radius=10)
        pygame.draw.rect(surf, BORDER, (48, 112, 580, 490), 2, border_radius=10)
        surf.blit(
            self.f_body.render("장부 원문 (구절을 오른쪽 시간선으로 드래그)", True, INK),
            (68, 126),
        )
        placed = self.placed_ids()
        for seg, rect in zip(SEGMENTS, self.ledger_rects):
            if seg["id"] in placed:
                pygame.draw.rect(surf, (205, 192, 166), rect, border_radius=6)
                pygame.draw.rect(surf, (175, 156, 122), rect, 1, border_radius=6)
                surf.blit(
                    self.f_small.render("— 시간선에 배치됨 —", True, (140, 120, 90)),
                    (rect.x + 12, rect.centery - 9),
                )
                continue
            hov = rect.collidepoint(hover) and not self.drag_id
            pygame.draw.rect(surf, (212, 190, 148) if hov else (224, 210, 180), rect, border_radius=6)
            pygame.draw.rect(surf, (130, 108, 76) if hov else (165, 142, 108), rect,
                             2 if hov else 1, border_radius=6)
            y = rect.y + 8
            for line in wrap_text(seg["text"], self.f_small, rect.w - 24 - 100)[:2]:
                surf.blit(self.f_small.render(line, True, INK), (rect.x + 12, y))
                y += 20
            if seg["smudged"]:
                st = self.f_small.render("날짜 번짐", True, (150, 100, 70))
            else:
                st = self.f_small.render(f"기록일 {seg['date']}", True, (130, 42, 24))
            surf.blit(st, (rect.right - st.get_width() - 12, rect.centery - 9))

    def draw_stage1_left(self, surf, hover):
        pygame.draw.rect(surf, PAPER, (48, 112, 580, 490), border_radius=10)
        pygame.draw.rect(surf, BORDER, (48, 112, 580, 490), 2, border_radius=10)
        surf.blit(self.f_body.render("가설 대입 — 같은 장부를 두 가지로 읽어 보자", True, INK), (68, 126))

        for h, rect in self.hyp_btns.items():
            active = h == self.hyp
            col = HYPOTHESES[h]["color"]
            if active:
                pygame.draw.rect(surf, CARD_SEL, rect, border_radius=8)
                pygame.draw.rect(surf, col, rect, 3, border_radius=8)
                tcol = TEXT
            else:
                hov = rect.collidepoint(hover)
                pygame.draw.rect(surf, (212, 190, 148) if hov else (224, 210, 180), rect, border_radius=8)
                pygame.draw.rect(surf, (165, 142, 108), rect, 1, border_radius=8)
                tcol = INK
            lab = self.f_body.render(HYPOTHESES[h]["name"], True, tcol)
            surf.blit(lab, lab.get_rect(center=rect.center))

        y = 244
        for line in wrap_text("현재 전제 — " + HYPOTHESES[self.hyp]["text"], self.f_body, 530)[:2]:
            surf.blit(self.f_body.render(line, True, INK), (68, y))
            y += 26

        counts = {"fit": 0, "clash": 0, "none": 0}
        for seg in SEGMENTS:
            counts[self.verdict(seg["id"])] += 1
        tally = f"이 가설로 읽으면  부합 {counts['fit']}  ·  모순 {counts['clash']}  ·  무관 {counts['none']}"
        surf.blit(self.f_small.render(tally, True, (110, 70, 40)), (68, 312))

        surf.blit(
            self.f_body.render("결정적 증거 (시간선의 구절을 아래로 드래그)", True, INK),
            (68, 348),
        )
        for k, rect in enumerate(self.evi_rects):
            sid = self.evidence[k]
            hot = bool(self.drag_id) and rect.collidepoint(hover)
            if sid:
                pygame.draw.rect(surf, (212, 190, 148), rect, border_radius=8)
                pygame.draw.rect(surf, (145, 56, 30), rect, 2, border_radius=8)
                y = rect.y + 8
                for line in wrap_text(self.by_id[sid]["text"], self.f_small, rect.w - 24)[:2]:
                    surf.blit(self.f_small.render(line, True, INK), (rect.x + 12, y))
                    y += 20
                surf.blit(self.f_tiny.render("클릭 시 회수", True, (140, 110, 80)),
                          (rect.right - 82, rect.bottom - 18))
            else:
                pygame.draw.rect(surf, (210, 196, 168), rect, border_radius=8)
                pygame.draw.rect(surf, (145, 56, 30) if hot else (165, 142, 108), rect,
                                 2 if hot else 1, border_radius=8)
                surf.blit(
                    self.f_small.render(f"증거 {k + 1} — 여기로 드래그", True, (120, 100, 72)),
                    (rect.x + 12, rect.centery - 9),
                )

        ready = None not in self.evidence
        pygame.draw.rect(surf, CARD_SEL if ready else (150, 136, 112), self.submit_btn, border_radius=6)
        pygame.draw.rect(surf, GOLD if ready else (120, 104, 80), self.submit_btn, 2, border_radius=6)
        s = self.f_small.render("증거 제출", True, TEXT if ready else (90, 76, 56))
        surf.blit(s, s.get_rect(center=self.submit_btn.center))

    def draw_causal_link(self, surf):
        # 확정된 시간선에서 가도 정비(눈 때문이라던 지출)가 폭설보다 앞서는 인과 역전 표시
        road_i = TIMELINE.index("s_road")
        a = self.slot_rects[road_i].centery
        b = self.slot_rects[SNOW_IDX].centery
        x = 637
        pygame.draw.line(surf, RED, (x, a), (x, b), 3)
        pygame.draw.polygon(surf, RED, [(x - 6, b - 10), (x + 6, b - 10), (x, b)])
        pygame.draw.circle(surf, RED, (x, a), 4)

    def draw(self, surf):
        hover = pygame.mouse.get_pos()
        pygame.draw.rect(surf, BORDER, (32, 24, 1176, 672), 2, border_radius=14)
        surf.blit(self.f_title.render(DOC_INFO["title"], True, TEXT), (52, 38))
        goal = (
            "① 장부 구절을 날짜에 맞춰 시간선에 배치하세요. (날짜가 번진 구절은 문맥으로 추리)"
            if self.stage == 0
            else "② 가설 A/B를 번갈아 대입해, 판정이 뒤집히는 구절 두 개를 결정적 증거로 지목하세요."
        )
        surf.blit(self.f_small.render(goal, True, SUB), (52, 72))

        # 왼쪽 패널
        if self.stage == 0:
            self.draw_stage0_left(surf, hover)
        else:
            self.draw_stage1_left(surf, hover)

        # 오른쪽 시간선
        head = (
            "시간선  (위: 과거  →  아래: 최근)"
            if self.stage == 0
            else "확정된 시간선  (클릭: 판독  /  드래그: 증거로 지목)"
        )
        surf.blit(self.f_small.render(head, True, GOLD), (646, 110))
        for i, rect in enumerate(self.slot_rects):
            self.draw_slot(surf, i, rect, hover)
        if self.stage == 1:
            self.draw_causal_link(surf)

        # 버튼
        if self.stage == 0:
            ready = all(self.slots[i] for i in range(len(TIMELINE)) if i != SNOW_IDX)
            pygame.draw.rect(surf, CARD_SEL if ready else CARD_BG, self.confirm_btn, border_radius=6)
            pygame.draw.rect(surf, GOLD if ready else BORDER, self.confirm_btn, 2, border_radius=6)
            cs = self.f_small.render("시간순 확정", True, TEXT if ready else SUB)
            surf.blit(cs, cs.get_rect(center=self.confirm_btn.center))
        pygame.draw.rect(surf, CARD_BG, self.reset_btn, border_radius=6)
        pygame.draw.rect(surf, BORDER, self.reset_btn, 2, border_radius=6)
        rs = self.f_small.render("다시 하기", True, TEXT)
        surf.blit(rs, rs.get_rect(center=self.reset_btn.center))

        # 하단 필립 경 독백 박스
        msg_box = pygame.Rect(48, 608, 1152, 54)
        pygame.draw.rect(surf, PANEL, msg_box, border_radius=8)
        pygame.draw.rect(surf, self.msg_color, msg_box, 2, border_radius=8)
        for i, line in enumerate(wrap_text(self.msg, self.f_small, msg_box.w - 24)[:2]):
            surf.blit(self.f_small.render(line, True, TEXT), (msg_box.x + 14, msg_box.y + 7 + i * 21))

        foot = (
            "구절 드래그: 시간선에 배치   |   배치된 구절 드래그: 이동·교체   |   R: 다시 하기   |   ESC: 종료"
            if self.stage == 0
            else "A/B 버튼 또는 TAB: 가설 전환   |   구절 클릭: 판독   |   구절 드래그: 증거 지목   |   R: 다시 하기   |   ESC: 종료"
        )
        surf.blit(self.f_small.render(foot, True, SUB), (50, 668))

        # 드래그 중인 조각
        if self.drag_id:
            seg = self.by_id[self.drag_id]
            ghost = pygame.Rect(0, 0, 290, 56)
            ghost.center = self.drag_pos
            pygame.draw.rect(surf, CARD_SEL, ghost, border_radius=6)
            pygame.draw.rect(surf, GOLD, ghost, 2, border_radius=6)
            txt = seg["text"]
            while self.f_small.size(txt)[0] > ghost.w - 20 and len(txt) > 2:
                txt = txt[:-2] + "…"
            gs = self.f_small.render(txt, True, GOLD)
            surf.blit(gs, gs.get_rect(center=ghost.center))

        if self.solved:
            self.draw_solved(surf)

    def draw_solved(self, surf):
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 175))
        surf.blit(shade, (0, 0))
        pop = pygame.Rect(0, 0, 760, 300)
        pop.center = (WIDTH // 2, HEIGHT // 2)
        pygame.draw.rect(surf, PANEL, pop, border_radius=12)
        pygame.draw.rect(surf, GOLD, pop, 3, border_radius=12)

        h_s = self.f_body.render("가설 반전 · 단서 재해석 완료", True, GOLD)
        surf.blit(h_s, h_s.get_rect(center=(pop.centerx, pop.y + 36)))
        t_s = self.f_title.render(REWARD["title"], True, TEXT)
        surf.blit(t_s, t_s.get_rect(center=(pop.centerx, pop.y + 80)))

        y = pop.y + 124
        for line in wrap_text(REWARD["desc"], self.f_body, 680):
            d_s = self.f_body.render(line, True, SUB)
            surf.blit(d_s, d_s.get_rect(center=(pop.centerx, y)))
            y += 30

        sub_s = self.f_small.render("R: 다시 하기   |   ESC: 종료", True, GOLD)
        surf.blit(sub_s, sub_s.get_rect(center=(pop.centerx, pop.bottom - 26)))


def main():
# [AI] 끝
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("헨리 마크로프트 사건 - 시간선 재구성 & 가설 토글 퍼즐")
    clock = pygame.time.Clock()
    fonts = (load_font(25), load_font(19), load_font(16), load_font(13))
    scene = TimelineHypothesisScene(fonts)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                pygame.quit()
                sys.exit()
            scene.handle_event(event)

        scene.update()
        screen.fill(BG)
        scene.draw(screen)
        pygame.display.flip()
        clock.tick(FPS)


if __name__ == "__main__":
    main()
