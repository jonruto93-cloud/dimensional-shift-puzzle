"""
헨리 마크로프트 사건 - 방 조사 퍼즐

영주의 집무실 : 네 사람의 진술과 방 안 증거를 대조해 거짓말한 사람을 지목 -> [악덕 귀족 소문 장부]

조작: 마우스 클릭 / R: 다시 하기 / ESC: 종료
실행: python -m pip install pygame  ->  python "영주의 집무실"
"""
import os
import sys

import pygame

# ---------------------------------------------------------------------------
# 화면/색상 설정
# ---------------------------------------------------------------------------
WIDTH, HEIGHT = 1240, 720
FPS = 60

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
# 퍼즐 데이터 : 영주의 집무실 (진술 vs 증거 대조 -> 거짓말한 사람 지목)
#   rect 는 office_statement.png 배경 속 실제 가구 위치에 맞춘 화면 절대 좌표
# ---------------------------------------------------------------------------
OFFICE = {
    "code": "office_testimony",
    "bg_file": "office_statement.png",
    "title": "영주의 집무실",
    "goal": "어젯밤 집무실에서 장부를 숨긴 사람을 진술과 증거로 찾아내세요.",
    "objects": [
        {"id": "statements", "name": "진술서 묶음", "rect": (244, 337, 46, 48),
         "desc": "어젯밤 집무실 근처에 있던 네 사람의 진술서.",
         "notes": [
             ("집사 진술", "\"밤 10시에 집무실 문을 잠갔습니다. 열쇠는 저와 하녀만 갖고 있습니다.\""),
             ("하녀 진술", "\"밤 11시에 열쇠로 들어가 촛불을 새로 갈고 바로 나와 문을 잠갔어요.\""),
             ("경비병1 진술", "\"밤새 서고 앞에서 보초를 섰습니다. 집무실에는 한 번도 들어가지 않았습니다.\""),
             ("경비병2 진술", "\"자정 순찰 때 집무실 창으로 불빛을 봤습니다. 문은 잠겨 있었고요.\""),
         ]},
        {"id": "candle", "name": "촛대", "rect": (348, 327, 26, 41), "label": "below",
         "desc": "책상 위 촛대.",
         "notes": [("촛대", "밤 11시에 새로 간 초가 끝까지 다 탔다. 이 초는 다 타는 데 두 시간쯤 걸린다.")]},
        {"id": "ink", "name": "잉크병", "rect": (394, 339, 26, 27), "label": "below",
         "desc": "뚜껑이 열린 잉크병.",
         "notes": [("잉크병", "펜 끝의 푸른 잉크가 아직 덜 말랐다. 경비 일지를 쓰는 잉크로, 경비병1만 이 잉크를 쓴다.")]},
        {"id": "chair", "name": "의자", "rect": (307, 403, 42, 66),
         "desc": "책상 앞 의자.",
         "notes": [("의자", "등받이에 하녀 앞치마의 흰 실오라기가 걸려 있다. 초를 갈 때 스친 듯하다.")]},
        {"id": "desk", "name": "집무 책상", "rect": (222, 333, 212, 91), "label": "top",
         "desc": "영주의 집무 책상. 위에 진술서 묶음, 촛대, 잉크병이 놓여 있다."},
        {"id": "window", "name": "창문", "rect": (464, 215, 48, 62),
         "desc": "바깥 정원으로 난 창문.",
         "notes": [("창문", "안쪽 걸쇠가 풀려 있고, 창틀에 푸른 잉크 얼룩이 묻어 있다.")]},
        {"id": "keyhook", "name": "열쇠 걸이", "rect": (268, 228, 68, 43), "label": "below",
         "desc": "벽에 달린 열쇠 걸이.",
         "notes": [("열쇠 걸이", "하녀가 쓰는 집무실 열쇠가 제자리에 걸려 있다.")]},
        {"id": "fireplace", "name": "벽난로", "rect": (345, 213, 105, 110),
         "desc": "불이 꺼진 벽난로. 재 속에는 아무것도 없다."},
        {"id": "bookshelf", "name": "책장", "rect": (150, 225, 110, 95),
         "desc": "영지 법전과 지도가 빽빽하게 꽂혀 있다."},
    ],
    "suspects": ["집사", "하녀", "경비병1", "경비병2"],
    # 풀이: 촛대(11시~1시 불 켜짐) = 경비병2 진술 사실, 의자 실오라기·열쇠 걸이 = 하녀 진술 사실,
    #       잉크병(덜 마른 푸른 잉크) + 창문(풀린 걸쇠, 잉크 얼룩) = 경비병1가 창으로 들어왔다 -> 경비병1 거짓말
    "culprit": "경비병1",
    "wrong_reason": {
        "집사": "집사의 진술과 어긋나는 증거는 없다. 다시 생각해 보자.",
        "하녀": "의자의 실오라기와 열쇠 걸이는 하녀의 진술과 맞아떨어진다.",
        "경비병2": "끝까지 탄 초를 보면 자정에 불빛이 보였다는 말은 사실이다.",
    },
    "confess": "경비병1의 자백: \"장부는 책장의 영지 법전 뒤에 있습니다.\" 책장을 조사하세요.",
    "hide_spot": "bookshelf",
    "max_accuse": 2,
    "reward": {
        "name": "악덕 귀족 소문 장부",
        "desc": "헨리 마크로프트가 영민을 수탈하던 폭군처럼 묘사된 초기 기록.",
        "extra": None,
    },
}


# ---------------------------------------------------------------------------
# 배경 / UI 이미지 로더
# ---------------------------------------------------------------------------
# [AI: Gemini] 시작 - 전호경: _UI_CACHE, load_asset_image, get_wall_bg, draw_ornate_panel, draw_parchment_box, Button, chip_layout - UI 에셋 캐싱·로딩 및 양피지/수첩 스킨 렌더링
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
# [AI] 끝


# [AI: Gemini] 시작 - 전호경: draw_ornate_panel, draw_parchment_box - 양피지/장식 패널 렌더링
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
# [AI] 끝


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
    hint = fs.render(f"획득 장소: {location}   |   R: 다시 하기   ESC: 닫기", True, SUB)
    surf.blit(hint, hint.get_rect(center=(box.centerx, box.bottom - 30)))


# ---------------------------------------------------------------------------
# [AI] 끝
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
        surf.blit(fs.render("R: 다시 하기   ESC: 닫기", True, SUB), (40, 700))

        if self.done:
            draw_reward_popup(surf, (self.f, self.fs, self.fb), self.data["reward"],
                              self.data["title"])
            self.retry_btn.draw(surf, fs)

# [AI: Gemini] 시작 - 전호경: RoomScene.draw_room(), draw_info() - 배경 기준 가구 rect 좌표 정렬, 외곽/방 배경·호버 툴팁·테두리 여백 보정
    def draw_room(self, surf, t):
        fs = self.fs
        draw_ornate_panel(surf, self.left)
        title_s = fs.render(f"{self.data['title']} - 물건을 클릭해 조사", True, GOLD)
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
            label = fs.render(o["name"], True, TEXT)
            if o.get("label") == "top":
                surf.blit(label, label.get_rect(midtop=(r.centerx, r.y + 4)))
            elif o.get("label") == "below":
                surf.blit(label, label.get_rect(midtop=(r.centerx, r.bottom + 2)))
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
    # [AI] 끝

    def draw_info(self, surf, y, h=112, max_lines=4):
        """조사한 물건 이름 + 내용을 오른쪽 패널의 상자에 출력"""
        box = pygame.Rect(640, y, 519, h)
        draw_parchment_box(surf, box)
        if not self.info:
            for i, line in enumerate(wrap("물건을 클릭하면 조사 내용이 나옵니다.", self.fs, box.w - 40)):
                surf.blit(self.fs.render(line, True, SUB), (box.x + 20, box.y + 16 + i * 20))
            return
        surf.blit(self.fs.render(self.info["name"], True, GOLD), (box.x + 20, box.y + 12))
        text = self.info.get("note") or self.info["desc"]
        for i, line in enumerate(wrap(text, self.fs, box.w - 40)[:max_lines]):
            surf.blit(self.fs.render(line, True, TEXT), (box.x + 20, box.y + 36 + i * 20))


# ---------------------------------------------------------------------------
# 퍼즐 장면 : 영주의 집무실
#   investigate(조사, 수첩 기록) -> 진술서를 읽으면 용의자 지목 가능
#   -> 맞히면 retrieve(자백한 장소 조사) -> clear / 틀린 지목 소진 시 fail
# [AI] 끝
# ---------------------------------------------------------------------------
class OfficeScene(RoomScene):
    def __init__(self, data, fonts):
        self.accuse_btns = [Button((640 + i * 131, 480, 124, 34), name)
                            for i, name in enumerate(data["suspects"])]
        super().__init__(data, fonts)

    def reset(self):
        super().reset()
        self.phase = "investigate"
        self.notes = []          # 수첩: [{"name":..., "desc":...}]
        self.accused = set()
        self.accuse_left = self.data["max_accuse"]

    def phase_tag(self):
        return {"investigate": ("1단계: 진술과 증거 대조", GOLD),
                "retrieve": ("2단계: 장부 회수", GOLD),
                "clear": ("해결", GREEN), "fail": ("실패", RED)}[self.phase]

    def status_text(self):
        return f"수첩 {len(self.notes)}개 | 남은 지목 {self.accuse_left}회"

    def can_accuse(self):
        return self.phase == "investigate" and any(n["name"].endswith("진술") for n in self.notes)

    # [AI: Gemini] 시작 - 전호경: OfficeScene.object_edge() - 2단계 책장 강조(깜빡임) 및 오른쪽 패널 제목/힌트 좌표 보정
    def object_edge(self, obj, t):
        if self.phase == "retrieve" and obj["id"] == self.data["hide_spot"]:
            return GREEN if int(t * 3) % 2 else GOLD
        return None
    # [AI] 끝

    def on_object(self, obj):
        if self.phase == "fail":
            self.say("지목 기회를 모두 썼습니다. [다시 하기]로 처음부터 하세요.", RED)
            return
        if self.phase == "retrieve" and obj["id"] == self.data["hide_spot"]:
            self.phase = "clear"
            self.done = True
            self.inventory.append(self.data["reward"]["name"])
            self.say(f"영지 법전 뒤에서 [{self.data['reward']['name']}]를 찾았다!", GREEN)
            return

        new = [{"name": n, "desc": t} for n, t in obj.get("notes", [])
               if all(e["name"] != n for e in self.notes)]
        self.notes.extend(new)
        if new:
            self.info = new[0]
            if obj["id"] == "statements":
                self.say("진술서 네 장을 수첩에 기록했습니다. 증거와 어긋나는 진술을 찾아보세요.", GREEN)
            else:
                self.say(f"[{obj['name']}] 조사 - 수첩에 기록했습니다.", GREEN)
        else:
            self.info = obj
            self.say(obj["desc"])

    def note_chips(self):
        names = [n["name"] for n in self.notes]
        return [(self.notes[k], r) for k, (_, r)
                in enumerate(chip_layout(names, self.fs, 640, 330, 519))]

    def click_panel(self, pos):
        for note, r in self.note_chips():
            if r.collidepoint(pos):
                self.info = note
                return True
        for btn in self.accuse_btns:
            if btn.hit(pos):
                self.accuse(btn.text)
                return True
        return False

    def accuse(self, name):
        if not self.can_accuse():
            if self.phase == "investigate":
                self.say("먼저 책상 위 진술서 묶음을 읽어야 합니다.", RED)
            return
        if name in self.accused:
            self.say(f"[{name}] 이미 지목해 본 사람입니다.")
            return
        if name == self.data["culprit"]:
            self.phase = "retrieve"
            self.say(self.data["confess"], GOLD)
            return
        self.accused.add(name)
        self.accuse_left -= 1
        if self.accuse_left <= 0:
            self.phase = "fail"
            self.say(f"{name}도 아니었다. 지목 기회를 모두 썼습니다. [다시 하기]로 처음부터.", RED)
        else:
            self.say(f"{self.data['wrong_reason'][name]} (남은 지목 {self.accuse_left}회)", RED)

    def draw_panel(self, surf, t):
        f, fs = self.f, self.fs
        surf.blit(f.render("조사 내용", True, GOLD), (714, 158))
        self.draw_info(surf, 186, h=104, max_lines=3)

        surf.blit(f.render("수첩", True, GOLD), (650, 302))
        surf.blit(fs.render("(이름을 누르면 내용을 다시 봅니다)", True, SUB), (702, 305))
        if not self.notes:
            surf.blit(fs.render("아직 기록이 없습니다.", True, SUB), (650, 336))
        for note, r in self.note_chips():
            active = self.info is note
            pygame.draw.rect(surf, CHIP, r, border_radius=6)
            pygame.draw.rect(surf, GOLD if active else (110, 90, 70), r, 2 if active else 1,
                             border_radius=6)
            s = fs.render(note["name"], True, TEXT)
            surf.blit(s, s.get_rect(center=r.center))

        surf.blit(f.render("거짓말한 사람 지목", True, GOLD), (650, 446))
        for btn in self.accuse_btns:
            if btn.text in self.accused:
                pygame.draw.rect(surf, (60, 40, 40), btn.rect, border_radius=6)
                s = fs.render(btn.text, True, SUB)
                surf.blit(s, s.get_rect(center=btn.rect.center))
                pygame.draw.line(surf, RED, btn.rect.midleft, btn.rect.midright, 2)
            else:
                btn.draw(surf, fs, active=(self.phase != "investigate" and
                                           btn.text == self.data["culprit"]))
        if self.phase == "investigate":
            hint = ("진술서를 먼저 읽으세요." if not self.can_accuse()
                    else "증거와 어긋나는 진술을 한 사람을 누르세요.")
        elif self.phase == "retrieve":
            hint = "자백한 장소를 방에서 클릭하세요."
        else:
            hint = ""
        surf.blit(fs.render(hint, True, SUB), (692, 526))


# ---------------------------------------------------------------------------
# 실행
# ---------------------------------------------------------------------------
def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("헨리 마크로프트 사건 - 방 조사 퍼즐")
    clock = pygame.time.Clock()
    fonts = (load_font(20), load_font(17), load_font(28))
    scene = OfficeScene(OFFICE, fonts)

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
                scene.handle_key(event.key)
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                scene.handle_click(event.pos)

        screen.fill(BG)
        scene.draw(screen, t)
        pygame.display.flip()
        clock.tick(FPS)


if __name__ == "__main__":
    main()
