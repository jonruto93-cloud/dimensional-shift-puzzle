"""
헨리 마크로프트 사건 - 방 조사 퍼즐

퍼즐 1. 영주의 집무실 : 방을 조사해 서랍 자물쇠 번호를 추리 -> [악덕 귀족 소문 장부]
퍼즐 2. 귀빈실 1호   : 밀서함에서 수상한 밀서를 찾아 그 속의 추리 퍼즐을 풀고,
                       방에서 가방 열쇠를 찾아 잠긴 가방을 열기 -> [숨겨진 방의 열쇠]

조작: 마우스 클릭 / 1, 2: 퍼즐 전환 / R: 다시 하기 / ESC: 종료
실행: python -m pip install pygame  ->  python "귀빈실1호"
"""
import math
import os
import sys

import pygame

# ---------------------------------------------------------------------------
# 화면/색상 설정
# ---------------------------------------------------------------------------
WIDTH, HEIGHT = 1240, 720
FPS = 60
MAX_SEARCH = 3  # 귀빈실 수색 기회

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

BG = (20, 16, 14)
PANEL = (38, 30, 26)
FLOOR = (52, 41, 33)
WALL = (150, 115, 70)
FURNITURE = (84, 64, 48)
TEXT = (240, 230, 210)
SUB = (175, 158, 130)
GOLD = (230, 190, 100)
GREEN = (130, 200, 130)
RED = (220, 100, 90)
CHIP = (58, 46, 38)
PAPER = (232, 220, 192)
INK = (55, 40, 28)


# ---------------------------------------------------------------------------
# 퍼즐 1 데이터 : 영주의 집무실
#   rect 는 office.png 배경 속 실제 가구 위치에 맞춘 화면 절대 좌표
# ---------------------------------------------------------------------------
OFFICE = {
    "code": "office_rumor_ledger",
    "bg_file": "office.png",
    "title": "영주의 집무실",
    "goal": "잠긴 서랍을 열어 숨겨진 기록을 찾으세요.",
    "objects": [
        {"id": "drawer", "name": "잠긴 서랍", "rect": (320, 418, 46, 33),
         "desc": "숫자 네 자리 자물쇠가 달린 책상 서랍. 클릭하면 번호를 맞춰 볼 수 있다."},
        {"id": "trash", "name": "휴지통", "rect": (286, 467, 44, 39),
         "desc": "구겨진 쪽지가 하나 들어 있다.",
         "note": "구겨진 쪽지: \"서랍 번호는 세금 걷는 날. 달 두 자리와 날 두 자리를 "
                 "잊지 않게 거꾸로 적어 둔다. — H\""},
        {"id": "desk", "name": "집무 책상", "rect": (208, 391, 172, 75), "label": "top",
         "desc": "서류가 가지런히 정리된 집무 책상. 오른쪽 아래에 잠긴 서랍이 있다."},
        {"id": "calendar", "name": "벽 달력", "rect": (140, 302, 52, 72),
         "desc": "올해 달력. 몇몇 날짜에 기호가 그려져 있다.",
         "note": "벽 달력: 3월 2일 ◆ / 9월 14일 ▲ / 10월 21일 ◆ / 12월 3일 ●"},
        {"id": "papers", "name": "서류 더미", "rect": (96, 437, 139, 41),
         "desc": "집사가 정리해 둔 일정표가 맨 위에 있다.",
         "note": "집사의 일정표: \"◆ 사냥 대회  ● 겨울 연회  ▲ 영민들이 금화를 바치러 오는 날\""},
        {"id": "fireplace", "name": "벽난로", "rect": (366, 343, 108, 114),
         "desc": "불이 꺼진 벽난로. 재 속에는 아무것도 없다."},
        {"id": "bookshelf", "name": "책장", "rect": (474, 273, 92, 192),
         "desc": "영지 법전과 지도가 꽂혀 있다. 특별한 것은 없다."},
    ],
    "answer_code": "4190",   # 징수일 ▲ 9월 14일 -> 0914 -> 거꾸로 4190
    "reward": {
        "name": "악덕 귀족 소문 장부",
        "desc": "헨리 마크로프트가 영민을 수탈하던 폭군처럼 묘사된 초기 기록.",
        "extra": None,
    },
}


# ---------------------------------------------------------------------------
# 퍼즐 2 데이터 : 귀빈실 1호
#   rect 는 guest_room.png 배경 속 실제 가구 위치에 맞춘 화면 절대 좌표
# ---------------------------------------------------------------------------
GUEST_ROOM = {
    "code": "guest_room_bag",
    "bg_file": "guest_room.png",
    "title": "귀빈실 1호",
    "goal": "밀서 속 수상한 페이지를 찾아 가방 열쇠를 숨긴 곳을 추리하세요.",
    "objects": [
        {"id": "letterbox", "name": "밀서함", "rect": (312, 374, 32, 29), "candidate": False,
         "desc": "헨리의 이니셜이 새겨진 밀서함. 잠겨 있지 않다."},
        {"id": "clock", "name": "탁상시계", "rect": (348, 379, 26, 27), "candidate": False,
         "desc": "3시 15분에 멈춘 탁상시계. 12시 눈금이 벽난로가 있는 벽을 향하도록 놓여 있다."},
        {"id": "bag", "name": "잠긴 가방", "rect": (346, 441, 50, 41), "candidate": False,
         "desc": "단단한 자물쇠가 걸린 가죽 가방. 작은 열쇠 구멍이 하나 있다."},
        {"id": "fireplace", "name": "벽난로", "rect": (368, 343, 96, 108), "candidate": True,
         "desc": "재가 수북한 벽난로. 누군가 최근에 재를 뒤적인 흔적이 있다."},
        {"id": "bookshelf", "name": "책장", "rect": (128, 275, 96, 155), "candidate": True,
         "desc": "책 몇 권이 거꾸로 꽂혀 있다. 누군가 이미 뒤진 듯하다."},
        {"id": "bed", "name": "침대", "rect": (78, 424, 194, 95), "candidate": True,
         "desc": "손님용 침대. 머리맡 베개가 반듯하게 정리되어 있다."},
        {"id": "mirror", "name": "전신 거울", "rect": (462, 327, 52, 130), "candidate": True,
         "desc": "방 전체가 비치는 전신 거울. 책상 쪽이 훤히 보인다."},
        {"id": "wardrobe", "name": "옷장", "rect": (534, 310, 35, 153), "candidate": True,
         "desc": "동쪽 벽에 붙은 커다란 옷장. 손님 외투가 몇 벌 걸려 있다."},
        {"id": "plant", "name": "창가 화분", "rect": (512, 383, 28, 72), "candidate": True,
         "desc": "동쪽 창가의 화분. 흙이 촉촉하다. 오늘 아침에도 물을 준 듯하다."},
        {"id": "desk", "name": "책상", "rect": (220, 395, 160, 75), "candidate": True,
         "desc": "방 한가운데 놓인 손님용 책상. 위에 밀서함과 탁상시계가 있다."},
    ],
    "letters": [
        {"title": "연회 준비 보고", "suspicious": False,
         "text": "12월 1일. 헨리 경께. 대연회장 좌석 배치와 포도주 수량을 보고드립니다. "
                 "귀빈은 모두 열두 분이며, 귀빈실 1호는 따로 비워 두었습니다. — 집사 올림"},
        {"title": "세금 장부 정정 건", "suspicious": False,
         "text": "11월 20일. 헨리 경께. 남쪽 마을 세금 장부의 오기를 바로잡았습니다. "
                 "영민들 사이에 도는 소문은 근거가 없으니 개의치 마십시오. — 회계관 올림"},
        {"title": "짧은 쪽지", "suspicious": True,
         "text": "손님방은 늘 따뜻하게 유지할 것. — H   "
                 "(날짜도 받는 사람도 없다. 종이 가장자리에 깨알 같은 글씨가 빼곡하다.)"},
        {"title": "귀빈 초대장 사본", "suspicious": False,
         "text": "11월 28일. 마크로프트 가의 겨울 연회에 귀하를 정중히 초대합니다. "
                 "귀빈실은 동관 1호로 준비해 두겠습니다. — 헨리 마크로프트"},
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
    "answer": "wardrobe",   # ①~⑤로 책상·옷장만 남고, ⑥ 3시 방향 = 동쪽 벽 -> 옷장
    "key_item": "작은 놋쇠 열쇠",
    "found_msg": "옷장 안 외투 주머니에서 [작은 놋쇠 열쇠]를 찾았다! 소지품에서 열쇠를 골라 가방을 클릭하세요.",
    "reward": {
        "name": "숨겨진 방의 열쇠",
        "desc": "잠긴 가방 속 오래된 철제 열쇠. 헨리가 그 자의 계획을 막으려고 숨겨 둔 방으로 이어진다.",
        "extra": "추가 단서 [잠긴 가방/밀서함]: 헨리가 어떤 인물의 계획을 막기 위해 움직였다는 흔적",
    },
}


# ---------------------------------------------------------------------------
# 배경 / UI 이미지 로더
# ---------------------------------------------------------------------------
_UI_CACHE = {}


def load_asset_image(subfolders, filename, size):
    key = (subfolders, filename, size)
    if key in _UI_CACHE:
        return _UI_CACHE[key]
    img = None
    candidates = [
        os.path.join(BASE_DIR, *subfolders, filename),
        os.path.join(BASE_DIR, "game-test", *subfolders, filename),
        os.path.join(*subfolders, filename),
        os.path.join(BASE_DIR, filename),
    ]
    for path in candidates:
        if os.path.exists(path):
            loaded = pygame.image.load(path).convert_alpha()
            img = pygame.transform.smoothscale(loaded, size)
            break
    _UI_CACHE[key] = img
    return img


def get_wall_bg():
    key = ("wall_bg", (WIDTH, HEIGHT))
    if key in _UI_CACHE:
        return _UI_CACHE[key]
    img = load_asset_image(("assets", "ui"), "wall_bg.png", (WIDTH, HEIGHT))
    if img:
        _UI_CACHE[key] = img
        return img
    surf = pygame.Surface((WIDTH, HEIGHT))
    surf.fill(BG)
    _UI_CACHE[key] = surf
    return surf


def draw_ornate_panel(surf, rect, bg_file="panel_bg.png"):
    img = load_asset_image(("assets", "ui"), bg_file, rect.size)
    if img:
        surf.blit(img, rect.topleft)
        return
    pygame.draw.rect(surf, PANEL, rect, border_radius=10)
    pygame.draw.rect(surf, WALL, rect, 1, border_radius=10)


def draw_parchment_box(surf, rect, bg_file="info_bg.png"):
    img = load_asset_image(("assets", "ui"), bg_file, rect.size)
    if img:
        surf.blit(img, rect.topleft)
        return
    pygame.draw.rect(surf, CHIP, rect, border_radius=6)
    pygame.draw.rect(surf, (110, 90, 70), rect, 1, border_radius=6)


def draw_open_notebook(surf, rect, bg_file="notebook_bg.png"):
    img = load_asset_image(("assets", "ui"), bg_file, rect.size)
    if img:
        surf.blit(img, rect.topleft)
        return
    pygame.draw.rect(surf, (72, 46, 30), rect, border_radius=6)
    pygame.draw.rect(surf, (145, 112, 68), rect, 2, border_radius=6)


# ---------------------------------------------------------------------------
# 공통 UI
# ---------------------------------------------------------------------------
def load_font(size):
    for name in ("malgungothic", "applesdgothicneo", "applegothic", "nanumgothic",
                 "notosanscjkkr", "notosanskr"):
        path = pygame.font.match_font(name)
        if path:
            return pygame.font.Font(path, size)
    return pygame.font.Font(None, size)


def wrap(text, font, width):
    lines, cur = [], ""
    for ch in text:
        if font.size(cur + ch)[0] > width:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


class Button:
    def __init__(self, rect, text, color=WALL):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.color = color

    def draw(self, surf, font, active=False):
        pygame.draw.rect(surf, CHIP, self.rect, border_radius=6)
        pygame.draw.rect(surf, GOLD if active else self.color, self.rect,
                         2 if active else 1, border_radius=6)
        label = font.render(self.text, True, TEXT)
        surf.blit(label, label.get_rect(center=self.rect.center))

    def hit(self, pos):
        return self.rect.collidepoint(pos)


def chip_layout(names, font, x, y, max_w, gap=8, h=28):
    """이름 목록을 가로로 배치하고 줄바꿈. [(name, Rect)] 반환"""
    out, cx, cy = [], x, y
    for n in names:
        w = font.size(n)[0] + 22
        if cx + w > x + max_w:
            cx, cy = x, cy + h + 6
        out.append((n, pygame.Rect(cx, cy, w, h)))
        cx += w + gap
    return out


def draw_reward_popup(surf, fonts, reward, location):
    f, fs, fb = fonts
    shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 175))
    surf.blit(shade, (0, 0))
    box = pygame.Rect(0, 0, 680, 300)
    box.center = (WIDTH // 2, HEIGHT // 2 - 20)
    draw_ornate_panel(surf, box)
    head = f.render("단서 획득", True, GOLD)
    surf.blit(head, head.get_rect(center=(box.centerx, box.y + 42)))
    title = fb.render(f"[{reward['name']}]", True, TEXT)
    surf.blit(title, title.get_rect(center=(box.centerx, box.y + 88)))
    y = box.y + 134
    for line in wrap(reward["desc"], f, 580):
        s = f.render(line, True, SUB)
        surf.blit(s, s.get_rect(center=(box.centerx, y)))
        y += 28
    if reward.get("extra"):
        for line in wrap(reward["extra"], fs, 580):
            s = fs.render(line, True, GOLD)
            surf.blit(s, s.get_rect(center=(box.centerx, y + 8)))
            y += 24
    hint = fs.render(f"획득 장소: {location}   |   R: 다시 하기   1/2: 퍼즐 전환", True, SUB)
    surf.blit(hint, hint.get_rect(center=(box.centerx, box.bottom - 30)))


# ---------------------------------------------------------------------------
# 방 조사 장면 (공통 부모 클래스)
#   왼쪽: 방 배경 + 가구 클릭 + 소지품 / 오른쪽: 조사 내용 패널 / 아래: 메시지
# ---------------------------------------------------------------------------
class RoomScene:
    def __init__(self, data, fonts):
        self.data = data
        self.f, self.fs, self.fb = fonts
        self.objects = [dict(o, rect=pygame.Rect(o["rect"])) for o in data["objects"]]
        self.by_id = {o["id"]: o for o in self.objects}
        self.left = pygame.Rect(50, 128, 545, 498)
        self.room = pygame.Rect(75, 182, 495, 360)
        self.right = pygame.Rect(613, 128, 573, 498)
        self.retry_btn = Button((942, 653, 120, 36), "다시 하기 [R]")
        self.reset()

    # ----- 자식 클래스가 채우는 부분 -----
    def reset(self):
        self.done = False
        self.inventory = []
        self.selected_item = None
        self.info = None
        self.say(self.data["goal"], GOLD)

    def phase_tag(self):
        return ("조사 중", GOLD)

    def status_text(self):
        return ""

    def click_panel(self, pos):
        return False

    def on_object(self, obj):
        self.info = obj
        self.say(obj["desc"])

    def draw_panel(self, surf, t):
        pass

    def object_edge(self, obj, t):
        return None

    # ----- 공통 -----
    def say(self, text, color=TEXT):
        self.msg, self.msg_color = text, color

    def object_at(self, pos):
        for o in self.objects:  # 리스트 앞쪽(작은 물건)부터 검사
            if o["rect"].collidepoint(pos):
                return o
        return None

    def inventory_chips(self):
        return chip_layout(self.inventory, self.fs, 214, 564, 300)

    def handle_key(self, key):
        if key == pygame.K_r:
            self.reset()

    def handle_click(self, pos):
        if self.retry_btn.hit(pos):
            self.reset()
            return
        if self.done:
            return
        if self.click_panel(pos):
            return
        for name, r in self.inventory_chips():
            if r.collidepoint(pos):
                self.selected_item = None if self.selected_item == name else name
                return
        obj = self.object_at(pos)
        if obj:
            self.on_object(obj)

    def draw(self, surf, t):
        f, fs = self.f, self.fs
        surf.blit(get_wall_bg(), (0, 0))

        frame = pygame.Rect(30, 48, 1178, 652)
        frame_bg = pygame.Surface(frame.size, pygame.SRCALPHA)
        frame_bg.fill((14, 11, 9, 175))
        surf.blit(frame_bg, frame.topleft)
        pygame.draw.rect(surf, WALL, frame, 2, border_radius=14)

        label, color = self.phase_tag()
        tag_s = fs.render(label, True, BG)
        tag_r = pygame.Rect(48, 62, tag_s.get_width() + 18, 26)
        pygame.draw.rect(surf, color, tag_r, border_radius=5)
        surf.blit(tag_s, tag_s.get_rect(center=tag_r.center))
        surf.blit(f.render(f"헨리 마크로프트 사건  ·  {self.data['title']}", True, TEXT),
                  (tag_r.right + 14, 63))
        st = fs.render(self.status_text(), True, GOLD)
        surf.blit(st, (1186 - st.get_width(), 66))
        surf.blit(fs.render("목표: " + self.data["goal"], True, SUB), (50, 98))

        self.draw_room(surf, t)
        draw_ornate_panel(surf, self.right)
        self.draw_panel(surf, t)

        bar = pygame.Rect(48, 653, 880, 36)
        pygame.draw.rect(surf, PANEL, bar, border_radius=6)
        pygame.draw.rect(surf, self.msg_color, bar, 2, border_radius=6)
        msg = self.msg
        while fs.size(msg)[0] > bar.w - 24:
            msg = msg[:-2] + "…"
        surf.blit(fs.render(msg, True, TEXT), (bar.x + 12, bar.y + 8))
        self.retry_btn.draw(surf, fs)
        surf.blit(fs.render("[1: 영주의 집무실 | 2: 귀빈실 1호]   R: 다시 하기   ESC: 종료",
                            True, SUB), (40, 700))

        if self.done:
            draw_reward_popup(surf, (self.f, self.fs, self.fb), self.data["reward"],
                              self.data["title"])
            self.retry_btn.draw(surf, fs)

    def draw_room(self, surf, t):
        fs = self.fs
        draw_ornate_panel(surf, self.left)
        title_s = fs.render(f"{self.data['title']} - 가구를 클릭해 조사", True, GOLD)
        surf.blit(title_s, title_s.get_rect(center=(self.left.centerx, 169)))

        room_bg = None
        if self.data.get("bg_file"):
            room_bg = load_asset_image(("assets", "rooms"), self.data["bg_file"], self.room.size)

        if room_bg:
            surf.blit(room_bg, self.room.topleft)
        else:
            pygame.draw.rect(surf, FLOOR, self.room)
        pygame.draw.rect(surf, WALL, self.room, 3)

        hover = self.object_at(pygame.mouse.get_pos())
        for o in sorted(self.objects, key=lambda o: -o["rect"].w * o["rect"].h):
            r = o["rect"]
            edge = self.object_edge(o, t)
            if room_bg:
                if o is hover or edge:
                    pygame.draw.rect(surf, edge or GOLD, r, 2, border_radius=4)
                if o is hover:
                    label = fs.render(o["name"], True, TEXT)
                    tip = label.get_rect(midbottom=(r.centerx, max(self.room.top + 26, r.top - 5)))
                    tip.clamp_ip(self.room.inflate(-14, -10))
                    box = tip.inflate(12, 6)
                    pygame.draw.rect(surf, (24, 18, 15), box, border_radius=4)
                    pygame.draw.rect(surf, GOLD, box, 1, border_radius=4)
                    surf.blit(label, tip)
                continue

            pygame.draw.rect(surf, o.get("fill", FURNITURE), r, border_radius=4)
            pygame.draw.rect(surf, edge or (GOLD if o is hover else (130, 105, 80)),
                             r, 2, border_radius=4)
            if o["id"] == "clock":
                draw_clock(surf, r.center)
                continue
            label = fs.render(o["name"], True, TEXT)
            if o.get("label") == "top":
                surf.blit(label, label.get_rect(midtop=(r.centerx, r.y + 4)))
            elif o["rect"].w * o["rect"].h > 9000:
                surf.blit(label, label.get_rect(midbottom=(r.centerx, r.bottom - 3)))
            elif label.get_width() + 6 <= r.w:
                surf.blit(label, label.get_rect(center=r.center))
            elif r.centerx < self.room.centerx:
                surf.blit(label, label.get_rect(midleft=(r.right + 6, r.centery)))
            else:
                surf.blit(label, label.get_rect(midright=(r.x - 6, r.centery)))

        pygame.draw.line(surf, (95, 75, 52), (132, 552), (512, 552))
        surf.blit(fs.render("소지품:", True, GOLD), (146, 566))
        if not self.inventory:
            surf.blit(fs.render("(없음)", True, SUB), (214, 566))
        for name, r in self.inventory_chips():
            active = name == self.selected_item
            pygame.draw.rect(surf, CHIP, r, border_radius=6)
            pygame.draw.rect(surf, GOLD if active else (110, 90, 70), r, 2 if active else 1,
                             border_radius=6)
            s = fs.render(name, True, TEXT)
            surf.blit(s, s.get_rect(center=r.center))

    def draw_info(self, surf, y, h=102, max_lines=3):
        """조사한 물건 이름 + 내용을 작은 상자에 출력"""
        box = pygame.Rect(640, y, 519, h)
        draw_parchment_box(surf, box)
        if not self.info:
            surf.blit(self.fs.render("물건을 클릭하면 조사 내용이 나옵니다.", True, SUB),
                      (box.x + 20, box.y + 16))
            return
        surf.blit(self.fs.render(self.info["name"], True, GOLD), (box.x + 20, box.y + 12))
        text = self.info.get("note") or self.info["desc"]
        for i, line in enumerate(wrap(text, self.fs, box.w - 40)[:max_lines]):
            surf.blit(self.fs.render(line, True, TEXT), (box.x + 20, box.y + 36 + i * 20))


def draw_clock(surf, center):
    cx, cy = center
    pygame.draw.circle(surf, (235, 225, 195), center, 12)
    pygame.draw.circle(surf, (90, 70, 50), center, 12, 1)
    hour = math.radians((3 + 15 / 60) * 30 - 90)
    pygame.draw.line(surf, INK, center, (cx + 6 * math.cos(hour), cy + 6 * math.sin(hour)), 2)
    pygame.draw.line(surf, INK, center, (cx + 10, cy - 1), 1)


# ---------------------------------------------------------------------------
# 퍼즐 1 : 영주의 집무실 (방 조사 -> 수첩 정리 -> 서랍 자물쇠 번호 추리)
# ---------------------------------------------------------------------------
class OfficeScene(RoomScene):
    def __init__(self, data, fonts):
        self.wheel_up = [Button((690 + i * 90, 194, 60, 30), "▲") for i in range(4)]
        self.wheel_down = [Button((690 + i * 90, 294, 60, 30), "▼") for i in range(4)]
        self.open_btn = Button((690, 338, 150, 34), "서랍 열기", GREEN)
        self.close_btn = Button((860, 338, 170, 34), "자물쇠에서 물러나기")
        super().__init__(data, fonts)

    def reset(self):
        super().reset()
        self.notes = []          # 수첩에 기록된 물건 id
        self.digits = [0, 0, 0, 0]
        self.lock_view = False
        self.tries = 0

    def phase_tag(self):
        return ("해결", GREEN) if self.done else ("1단계: 집무실 조사", GOLD)

    def status_text(self):
        return f"수첩 {len(self.notes)}개 | 자물쇠 시도 {self.tries}회"

    def on_object(self, obj):
        self.info = obj
        if obj["id"] == "drawer":
            self.lock_view = True
            self.say("자물쇠 번호를 ▲▼로 맞추고 [서랍 열기]를 누르세요.", GOLD)
            return
        self.lock_view = False
        if obj.get("note") and obj["id"] not in self.notes:
            self.notes.append(obj["id"])
            self.say(f"[{obj['name']}] 조사 - 수첩에 기록했습니다.", GREEN)
        else:
            self.say(obj["desc"])

    def note_chips(self):
        names = [self.by_id[i]["name"] for i in self.notes]
        if self.lock_view:
            layout = chip_layout(names, self.fs, 650, 536, 499)
        else:
            layout = chip_layout(names, self.fs, 672, 370, 206)
        return [(self.notes[k], r) for k, (_, r) in enumerate(layout)]

    def click_panel(self, pos):
        for oid, r in self.note_chips():
            if r.collidepoint(pos):
                self.info = self.by_id[oid]
                return True
        if not self.lock_view:
            return False
        for i in range(4):
            if self.wheel_up[i].hit(pos):
                self.digits[i] = (self.digits[i] + 1) % 10
                return True
            if self.wheel_down[i].hit(pos):
                self.digits[i] = (self.digits[i] - 1) % 10
                return True
        if self.open_btn.hit(pos):
            self.try_open()
            return True
        if self.close_btn.hit(pos):
            self.lock_view = False
            return True
        return False

    def try_open(self):
        self.tries += 1
        code = "".join(map(str, self.digits))
        if code == self.data["answer_code"]:
            self.done = True
            self.inventory.append(self.data["reward"]["name"])
            self.say(f"딸깍! 서랍이 열렸다. [{self.data['reward']['name']}]를 발견했습니다.", GREEN)
        else:
            self.say(f"{code} - 자물쇠가 꿈쩍도 하지 않는다. 수첩을 다시 살펴보세요.", RED)

    def draw_panel(self, surf, t):
        f, fs = self.f, self.fs
        if self.lock_view:
            surf.blit(f.render("서랍 자물쇠", True, GOLD), (714, 158))
            surf.blit(fs.render("숫자 네 자리를 맞추세요.", True, SUB), (846, 162))
            for i in range(4):
                self.wheel_up[i].draw(surf, fs)
                self.wheel_down[i].draw(surf, fs)
                box = pygame.Rect(690 + i * 90, 232, 60, 54)
                pygame.draw.rect(surf, PAPER, box, border_radius=6)
                d = self.fb.render(str(self.digits[i]), True, INK)
                surf.blit(d, d.get_rect(center=box.center))
            self.open_btn.draw(surf, fs)
            self.close_btn.draw(surf, fs)
            info_y, note_y = 380, 504
        else:
            info_y, note_y = 158, 302

        surf.blit(f.render("조사 내용", True, GOLD), (650 if self.lock_view else 714, info_y))
        self.draw_info(surf, info_y + 28, h=88 if self.lock_view else 104)

        surf.blit(f.render("수첩", True, GOLD), (650, note_y))
        surf.blit(fs.render("(이름을 누르면 내용을 다시 봅니다)", True, SUB), (702, note_y + 3))

        if self.lock_view:
            if not self.notes:
                surf.blit(fs.render("아직 기록이 없습니다.", True, SUB), (650, note_y + 32))
            for oid, r in self.note_chips():
                active = self.info is self.by_id[oid]
                pygame.draw.rect(surf, CHIP, r, border_radius=6)
                pygame.draw.rect(surf, GOLD if active else (110, 90, 70), r,
                                 2 if active else 1, border_radius=6)
                s = fs.render(self.by_id[oid]["name"], True, TEXT)
                surf.blit(s, s.get_rect(center=r.center))
        else:
            book_rect = pygame.Rect(640, 336, 519, 256)
            draw_open_notebook(surf, book_rect)

            if not self.notes:
                surf.blit(fs.render("아직 기록이 없습니다.", True, (115, 92, 68)), (674, 370))
            else:
                for oid, r in self.note_chips():
                    active = self.info is self.by_id[oid]
                    pygame.draw.rect(surf, (195, 172, 134) if active else (208, 188, 152),
                                     r, border_radius=5)
                    pygame.draw.rect(surf, (120, 78, 42) if active else (155, 130, 95),
                                     r, 2 if active else 1, border_radius=5)
                    s = fs.render(self.by_id[oid]["name"], True, INK)
                    surf.blit(s, s.get_rect(center=r.center))

                if self.info and self.info.get("note"):
                    surf.blit(f.render(self.info["name"], True, (105, 58, 28)), (918, 364))
                    for i, line in enumerate(wrap(self.info["note"], fs, 210)[:7]):
                        surf.blit(fs.render(line, True, INK), (918, 398 + i * 24))


# ---------------------------------------------------------------------------
# 퍼즐 2 : 귀빈실 1호
#   explore(밀서함 열기) -> read(수상한 밀서 지목) -> search(추리 후 수색)
#   -> unlock(열쇠로 가방 열기) -> clear / fail
# ---------------------------------------------------------------------------
class GuestRoomScene(RoomScene):
    TAGS = {
        "explore": ("1단계: 방 조사", GOLD),
        "read": ("2단계: 밀서 읽기", GOLD),
        "search": ("3단계: 추리·수색", GOLD),
        "unlock": ("4단계: 가방 열기", GOLD),
        "clear": ("해결", GREEN),
        "fail": ("실패", RED),
    }

    def __init__(self, data, fonts):
        self.page_btns = [Button((640 + i * 131, 188, 124, 30), f"밀서 {i + 1}")
                          for i in range(len(data["letters"]))]
        self.accuse_btn = Button((692, 566, 200, 30), "이 밀서가 수상하다", GREEN)
        super().__init__(data, fonts)

    def reset(self):
        super().reset()
        self.phase = "explore"
        self.page = 0
        self.searches = 0
        self.searched = set()
        self.crossed = set()     # 추리 메모 X 표시

    def phase_tag(self):
        return self.TAGS[self.phase]

    def status_text(self):
        return f"수색 {self.searches}/{MAX_SEARCH}"

    def candidate_chips(self):
        names = [o["name"] for o in self.objects if o["candidate"]]
        return chip_layout(names, self.fs, 650, 524, 499)

    def object_edge(self, obj, t):
        if obj["id"] == "bag" and self.phase == "unlock":
            return GREEN if int(t * 3) % 2 else GOLD
        if obj["id"] in self.searched:
            return RED
        return None

    def click_panel(self, pos):
        if self.phase == "read":
            for i, btn in enumerate(self.page_btns):
                if btn.hit(pos):
                    self.page = i
                    return True
            if self.accuse_btn.hit(pos):
                self.accuse()
                return True
        if self.phase in ("search", "unlock", "fail"):
            for name, r in self.candidate_chips():
                if r.collidepoint(pos):
                    self.crossed ^= {name}
                    return True
        return False

    def accuse(self):
        letter = self.data["letters"][self.page]
        if letter["suspicious"]:
            self.phase = "search"
            self.say("가장자리의 깨알 같은 글씨는 헨리가 남긴 추리 퍼즐이다! 열쇠를 숨긴 곳을 클릭해 수색하세요.", GOLD)
        else:
            self.say(f"[{letter['title']}] 날짜와 받는 사람이 분명한 평범한 서신이다.", RED)

    def on_object(self, obj):
        self.info = obj
        oid = obj["id"]

        if oid == "letterbox":
            if self.phase == "explore":
                self.phase = "read"
                self.say("밀서함을 열었다. 밀서를 넘겨 보며 수상한 한 장을 찾으세요.", GOLD)
            else:
                self.say(obj["desc"])
            return

        if oid == "bag":
            if self.phase != "unlock":
                self.say("자물쇠가 단단히 걸려 있다. 열쇠가 필요하다.", RED)
            elif self.selected_item != self.data["key_item"]:
                self.say("소지품에서 열쇠를 먼저 고른 뒤 가방을 클릭하세요.", GOLD)
            else:
                self.phase = "clear"
                self.done = True
                self.inventory.remove(self.data["key_item"])
                self.inventory.append(self.data["reward"]["name"])
                self.selected_item = None
                self.say(f"가방이 열렸다! [{self.data['reward']['name']}]를 손에 넣었습니다.", GREEN)
            return

        if self.phase != "search" or not obj["candidate"]:
            self.say(obj["desc"])
            return

        if oid in self.searched:
            self.say(f"{obj['name']} 쪽은 이미 뒤져 보았다.")
            return

        self.searches += 1
        self.searched.add(oid)
        if oid == self.data["answer"]:
            self.phase = "unlock"
            self.inventory.append(self.data["key_item"])
            self.say(self.data["found_msg"], GREEN)
        elif self.searches >= MAX_SEARCH:
            self.phase = "fail"
            self.say(f"{obj['name']} 쪽에도 없다. 수색 기회를 모두 썼습니다. [다시 하기]로 처음부터.", RED)
        else:
            self.say(f"{obj['name']} 쪽을 뒤졌지만 아무것도 없다. 남은 수색 기회: "
                     f"{MAX_SEARCH - self.searches}회", RED)

    def draw_panel(self, surf, t):
        f, fs = self.f, self.fs
        if self.phase == "explore":
            surf.blit(f.render("조사 내용", True, GOLD), (714, 158))
            self.draw_info(surf, 186, h=104)
            surf.blit(f.render("수첩", True, GOLD), (650, 302))
            book_rect = pygame.Rect(640, 336, 519, 256)
            draw_open_notebook(surf, book_rect)
            surf.blit(fs.render("밀서함을 먼저 조사하세요.", True, (115, 92, 68)), (674, 370))
            return

        if self.phase == "read":
            surf.blit(f.render("밀서함 속 밀서", True, GOLD), (714, 158))
            for i, btn in enumerate(self.page_btns):
                btn.draw(surf, fs, active=(i == self.page))
            letter = self.data["letters"][self.page]
            page = pygame.Rect(640, 224, 519, 332)
            pygame.draw.rect(surf, PAPER, page, border_radius=6)
            pygame.draw.rect(surf, (135, 105, 68), page, 2, border_radius=6)
            surf.blit(f.render(letter["title"], True, INK), (page.x + 18, page.y + 16))
            for i, line in enumerate(wrap(letter["text"], fs, page.w - 36)):
                surf.blit(fs.render(line, True, INK), (page.x + 18, page.y + 56 + i * 24))
            self.accuse_btn.draw(surf, fs)
            surf.blit(fs.render("수상한 밀서를 골라 지목하세요.", True, SUB), (904, 572))
            return

        # search / unlock / clear / fail : 밀서 가장자리 퍼즐 + 추리 메모
        surf.blit(f.render("수상한 밀서 - 가장자리의 작은 글씨", True, GOLD), (714, 158))
        page = pygame.Rect(640, 186, 519, 226)
        pygame.draw.rect(surf, PAPER, page, border_radius=6)
        pygame.draw.rect(surf, (135, 105, 68), page, 2, border_radius=6)
        y = page.y + 10
        for line in self.data["riddle"]:
            for part in wrap(line, fs, page.w - 28):
                surf.blit(fs.render(part, True, INK), (page.x + 14, y))
                y += 23
        self.draw_info(surf, 418, h=72, max_lines=2)
        surf.blit(fs.render("추리 메모 (클릭해서 X 표시만 함, 수색은 방에서):", True, GOLD), (650, 498))
        for name, r in self.candidate_chips():
            crossed = name in self.crossed
            pygame.draw.rect(surf, CHIP, r, border_radius=6)
            pygame.draw.rect(surf, RED if crossed else (110, 90, 70), r, 1, border_radius=6)
            s = fs.render(name, True, SUB if crossed else TEXT)
            surf.blit(s, s.get_rect(center=r.center))
            if crossed:
                pygame.draw.line(surf, RED, (r.x + 6, r.y + 6), (r.right - 6, r.bottom - 6), 2)
                pygame.draw.line(surf, RED, (r.x + 6, r.bottom - 6), (r.right - 6, r.y + 6), 2)


# ---------------------------------------------------------------------------
# 실행
# ---------------------------------------------------------------------------
def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("헨리 마크로프트 사건 - 방 조사 퍼즐")
    clock = pygame.time.Clock()
    fonts = (load_font(20), load_font(17), load_font(28))
    scenes = [OfficeScene(OFFICE, fonts), GuestRoomScene(GUEST_ROOM, fonts)]
    current = 1  # 귀빈실 1호 기본 표시 (1/2 키로 전환)

    while True:
        t = pygame.time.get_ticks() / 1000
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    sys.exit()
                if event.key in (pygame.K_1, pygame.K_2):
                    current = event.key - pygame.K_1
                else:
                    scenes[current].handle_key(event.key)
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                scenes[current].handle_click(event.pos)

        screen.fill(BG)
        scenes[current].draw(screen, t)
        pygame.display.flip()
        clock.tick(FPS)


if __name__ == "__main__":
    main()
