from __future__ import annotations

import math
from pathlib import Path
import random
from typing import Any, Callable, Sequence
import pygame


WIDTH, HEIGHT = 1280, 720
BASE_DIR = Path(__file__).resolve().parent


# 단서 ID별 아이템 파일명 매핑 (예: "clue_poison_cup": "item_1")
# 여기에 등록된 단서는 맵 바닥과 수사 수첩 모두에서 같은 아이템 이미지로 표시됩니다.
CLUE_ITEM_MAP: dict[str, str] = {
    "clue_poison_cup": "item_1",
}


def load_ui_image(candidates: Sequence[Path], size: tuple[int, int] | None = None) -> pygame.Surface | None:
    for path in candidates:
        if path.exists():
            img = pygame.image.load(str(path)).convert_alpha()
            if size is not None:
                img = pygame.transform.scale(img, size)
            return img
    return None


def _strip_white_background(surf: pygame.Surface, threshold: int = 240) -> pygame.Surface:
    """흰색 단색 배경을 자동으로 투명 처리 (이미 투명 PNG면 그대로 유지)"""
    surf = surf.convert_alpha()
    w, h = surf.get_size()
    # 네 모서리가 흰색일 때만 배경 제거 적용
    corners = [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]
    if all(surf.get_at(c)[3] > 200 and min(surf.get_at(c)[:3]) >= threshold for c in corners):
        for y in range(h):
            for x in range(w):
                r, g, b, a = surf.get_at((x, y))
                if a > 0 and r >= threshold and g >= threshold and b >= threshold:
                    surf.set_at((x, y), (r, g, b, 0))
        bbox = surf.get_bounding_rect()
        if bbox.width > 0 and bbox.height > 0:
            return surf.subsurface(bbox).copy()
    return surf


def load_item_icon(clue_id: str, order_index: int, box_size: int = 84) -> pygame.Surface | None:
    """assets/item/ 폴더에서 CLUE_ITEM_MAP 또는 item_{번호} 이미지 로드 (비율 유지 + 흰배경 자동투명)"""
    item_dir = BASE_DIR / "assets" / "item"
    if not item_dir.exists():
        return None

    stem = CLUE_ITEM_MAP.get(clue_id, f"item_{order_index + 1}")
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        path = item_dir / f"{stem}{ext}"
        if path.exists():
            raw = pygame.image.load(str(path)).convert_alpha()
            raw = _strip_white_background(raw)
            rw, rh = raw.get_size()
            if rw <= 0 or rh <= 0:
                return None
            ratio = min(box_size / rw, box_size / rh)
            new_size = (max(1, int(rw * ratio)), max(1, int(rh * ratio)))
            return pygame.transform.scale(raw, new_size)
    return None


def get_ui_font(size: int, bold: bool = False) -> pygame.font.Font:
    """assets/fonts/ 폴더 내 한글 폰트 우선 로드, 없으면 맑은 고딕 사용"""
    font_dir = BASE_DIR / "assets" / "fonts"
    if font_dir.exists():
        for ext in ("*.ttf", "*.otf"):
            for p in sorted(font_dir.glob(ext)):
                return pygame.font.Font(str(p), size)
    return pygame.font.SysFont("malgungothic", size, bold=bold)


def wrap_korean_text(text: str, font: pygame.font.Font, max_width: int) -> list[str]:
    """한글/영문 모두 박스 너비에 맞게 자동 줄바꿈"""
    lines: list[str] = []
    for paragraph in text.split("\n"):
        current = ""
        for ch in paragraph:
            test = current + ch
            if font.size(test)[0] <= max_width:
                current = test
            else:
                if current:
                    lines.append(current)
                current = ch.lstrip()
        if current or not paragraph:
            lines.append(current)
    return lines or [""]


def draw_parchment_panel(surface: pygame.Surface, rect: pygame.Rect) -> None:
    """양피지 이미지가 없을 때 사용하는 기본 양피지 패널"""
    pygame.draw.rect(surface, (236, 222, 192), rect, border_radius=12)
    pygame.draw.rect(surface, (108, 76, 44), rect, width=5, border_radius=12)
    inner = rect.inflate(-18, -18)
    pygame.draw.rect(surface, (175, 144, 98), inner, width=2, border_radius=8)


def load_parchment_bg(size: tuple[int, int]) -> pygame.Surface | None:
    return load_ui_image(
        [
            BASE_DIR / "assets" / "UI" / "esc_menu.png",
            BASE_DIR / "assets" / "UI" / "ui_esc_menu.png",
            BASE_DIR / "assets" / "UI" / "scroll_parchment.png",
            BASE_DIR / "assets" / "ui" / "esc_menu.png",
            BASE_DIR / "assets" / "ui" / "ui_esc_menu.png",
            BASE_DIR / "assets" / "ui" / "scroll_parchment.png",
        ],
        size,
    )


# ==============================================================================
# 1. 타이틀 화면 (인디 추리 게임 스타일)
# ==============================================================================
class TitleMenuScene:
    def __init__(self, font: pygame.font.Font, title_font: pygame.font.Font, animator) -> None:
        self.animator = animator
        self.title_font = get_ui_font(48, bold=True)
        self.sub_font = get_ui_font(18)
        self.menu_font = get_ui_font(26, bold=True)
        self.small_font = get_ui_font(15)

        self.bg_surface = self._build_title_background()
        self.left_vignette = self._build_left_gradient()

        self.items = [
            ("start", "게임 시작"),
            ("quit", "게임 종료"),
        ]
        self.selected_idx: int = 0
        self.button_rects: list[pygame.Rect] = []
        self.snowflakes = [
            [random.uniform(0, WIDTH), random.uniform(0, HEIGHT), random.random(), random.uniform(0, 6.28)]
            for _ in range(140)
        ]

    def _build_title_background(self) -> pygame.Surface:
        custom_bg = load_ui_image(
            [
                BASE_DIR / "assets" / "UI" / "title_bg.png",
                BASE_DIR / "assets" / "UI" / "title_bg.jpg",
                BASE_DIR / "assets" / "ui" / "title_bg.png",
                BASE_DIR / "assets" / "Prologue" / "title_bg.png",
            ],
            (WIDTH, HEIGHT),
        )
        if custom_bg is not None:
            return custom_bg

        canvas = pygame.Surface((WIDTH, HEIGHT)).convert()
        canvas.fill((22, 28, 42))

        prologue_dir = BASE_DIR / "assets" / "Prologue"
        layer_files = [
            "a_sky.png",
            "a_mountain.png",
            "a_hill_pines.png",
            "a_ground_flat.png",
            "a_trees_far.png",
            "a_pine_single.png",
            "a_pines_pair.png",
            "a_ground_front.png",
            "a_tree_bare.png",
        ]
        for fname in layer_files:
            p = prologue_dir / fname
            if p.exists():
                layer = pygame.image.load(str(p)).convert_alpha()
                layer = pygame.transform.scale(layer, (WIDTH, HEIGHT))
                canvas.blit(layer, (0, 0))
        return canvas

    def _build_left_gradient(self) -> pygame.Surface:
        grad = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        for x in range(WIDTH):
            ratio = min(1.0, x / (WIDTH * 0.72))
            alpha = int(195 * (1.0 - ratio) ** 1.35 + 35)
            pygame.draw.line(grad, (8, 12, 20, alpha), (x, 0), (x, HEIGHT))
        return grad

    def handle_event(self, event: pygame.event.Event) -> str | None:
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s):
                self.selected_idx = (self.selected_idx + 1) % len(self.items)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                return self.items[self.selected_idx][0]
            elif event.key == pygame.K_ESCAPE:
                return "quit"

        elif event.type == pygame.MOUSEMOTION:
            for idx, rect in enumerate(self.button_rects):
                if rect.collidepoint(event.pos):
                    self.selected_idx = idx

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for idx, rect in enumerate(self.button_rects):
                if rect.collidepoint(event.pos):
                    self.selected_idx = idx
                    return self.items[idx][0]

        return None

    def update(self, dt: float) -> None:
        for f in self.snowflakes:
            depth = f[2]
            f[1] += (36.0 + 110.0 * depth) * dt
            f[3] += dt * (1.0 + depth)
            f[0] += (24.0 * (0.4 + depth) + math.sin(f[3]) * 12.0) * dt
            if f[1] > HEIGHT + 4:
                f[1] = -4.0
                f[0] = random.uniform(0, WIDTH)
            if f[0] > WIDTH + 4:
                f[0] = -4.0

    def draw(self, screen: pygame.Surface) -> None:
        screen.blit(self.bg_surface, (0, 0))

        for x, y, depth, _ in self.snowflakes:
            size = 1 if depth < 0.4 else (2 if depth < 0.8 else 3)
            color = (188, 202, 224) if depth < 0.45 else (242, 246, 255)
            pygame.draw.rect(screen, color, (int(x), int(y), size, size))

        screen.blit(self.left_vignette, (0, 0))

        left_x = 96
        sub_surf = self.sub_font.render("제1막  도착과 위화감", True, (188, 174, 146))
        screen.blit(sub_surf, (left_x, 168))

        title_text = "폭설로 고립된 성채의 진실"
        title_shadow = self.title_font.render(title_text, True, (8, 10, 16))
        title_surf = self.title_font.render(title_text, True, (245, 236, 212))
        screen.blit(title_shadow, (left_x + 2, 208))
        screen.blit(title_surf, (left_x, 206))

        pygame.draw.line(screen, (165, 138, 92), (left_x, 278), (left_x + 320, 278), 1)

        self.button_rects = []
        menu_y = 360
        row_h = 56

        for idx, (_, label) in enumerate(self.items):
            is_sel = idx == self.selected_idx
            hit_rect = pygame.Rect(left_x - 8, menu_y + idx * row_h, 260, 44)
            self.button_rects.append(hit_rect)

            text_color = (250, 238, 204) if is_sel else (150, 158, 174)
            txt_x = left_x + (26 if is_sel else 12)

            if is_sel:
                cy = hit_rect.centery
                dx = left_x + 8
                pygame.draw.polygon(
                    screen,
                    (230, 192, 112),
                    [(dx, cy - 5), (dx + 6, cy), (dx, cy + 5), (dx - 6, cy)],
                )

            lbl_shadow = self.menu_font.render(label, True, (8, 10, 16))
            lbl_surf = self.menu_font.render(label, True, text_color)
            ty = hit_rect.centery - lbl_surf.get_height() // 2
            screen.blit(lbl_shadow, (txt_x + 2, ty + 2))
            screen.blit(lbl_surf, (txt_x, ty))

            if is_sel:
                underline_y = ty + lbl_surf.get_height() + 4
                pygame.draw.line(
                    screen,
                    (210, 174, 102),
                    (txt_x, underline_y),
                    (txt_x + lbl_surf.get_width(), underline_y),
                    2,
                )

        footer = self.small_font.render("↑/↓ 선택   Enter / 클릭 실행   F11 전체화면", True, (148, 156, 174))
        screen.blit(footer, (left_x, HEIGHT - 46))


# ==============================================================================
# 2. ESC 일시정지 화면 (화면 80% 양피지 패널)
# ==============================================================================
class SettingsScreen:
    def __init__(self, font: pygame.font.Font, title_font: pygame.font.Font, settings: Any) -> None:
        self.font = get_ui_font(20)
        self.title_font = get_ui_font(34, bold=True)
        self.small_font = get_ui_font(16)
        self.settings = settings

        panel_w, panel_h = int(WIDTH * 0.80), int(HEIGHT * 0.80)
        self.panel_rect = pygame.Rect((WIDTH - panel_w) // 2, (HEIGHT - panel_h) // 2, panel_w, panel_h)
        self.panel_bg = load_parchment_bg((panel_w, panel_h))

        self.selected_idx: int = 0
        self.option_rects: list[pygame.Rect] = []

    def handle_event(self, event: pygame.event.Event, on_toggle_fullscreen: Callable[[], None]) -> str | None:
        row_count = 4
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return "resume"
            if event.key in (pygame.K_UP, pygame.K_w):
                self.selected_idx = (self.selected_idx - 1) % row_count
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.selected_idx = (self.selected_idx + 1) % row_count
            elif event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d) and self.selected_idx == 2:
                on_toggle_fullscreen()
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                return self._activate(self.selected_idx, on_toggle_fullscreen)

        elif event.type == pygame.MOUSEMOTION:
            for idx, rect in enumerate(self.option_rects):
                if rect.collidepoint(event.pos):
                    self.selected_idx = idx

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for idx, rect in enumerate(self.option_rects):
                if rect.collidepoint(event.pos):
                    self.selected_idx = idx
                    return self._activate(idx, on_toggle_fullscreen)

        return None

    def _activate(self, idx: int, on_toggle_fullscreen: Callable[[], None]) -> str | None:
        if idx == 0:
            return "resume"
        if idx == 1:
            return "open_clues"
        if idx == 2:
            on_toggle_fullscreen()
            return None
        if idx == 3:
            return "quit"
        return None

    def draw(self, screen: pygame.Surface) -> None:
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((8, 10, 16, 175))
        screen.blit(dim, (0, 0))

        if self.panel_bg is not None:
            screen.blit(self.panel_bg, self.panel_rect.topleft)
        else:
            draw_parchment_panel(screen, self.panel_rect)

        heading = self.title_font.render("일시 정지", True, (62, 34, 18))
        screen.blit(heading, (self.panel_rect.centerx - heading.get_width() // 2, self.panel_rect.top + 68))

        mode_label = "전체화면" if self.settings.fullscreen else "창화면 (1280x720)"
        rows = [
            ("계속하기", "ESC"),
            ("단서 수첩 열기", "Tab / I"),
            ("화면 모드 전환", mode_label),
            ("게임 종료", "종료"),
        ]

        row_w = min(540, self.panel_rect.width - 220)
        start_x = self.panel_rect.centerx - row_w // 2
        start_y = self.panel_rect.top + 162

        self.option_rects = []
        for idx, (left_txt, right_txt) in enumerate(rows):
            row = pygame.Rect(start_x, start_y + idx * 72, row_w, 56)
            self.option_rects.append(row)
            is_sel = idx == self.selected_idx

            bg = (112, 76, 42) if is_sel else (218, 198, 162)
            border = (240, 195, 95) if is_sel else (138, 106, 68)
            l_col = (255, 246, 222) if is_sel else (54, 34, 18)
            r_col = (255, 226, 145) if is_sel else (105, 74, 42)

            pygame.draw.rect(screen, bg, row, border_radius=8)
            pygame.draw.rect(screen, border, row, 2 if is_sel else 1, border_radius=8)

            l_surf = self.font.render(left_txt, True, l_col)
            r_surf = self.small_font.render(right_txt, True, r_col)
            screen.blit(l_surf, (row.x + 20, row.centery - l_surf.get_height() // 2))
            screen.blit(r_surf, (row.right - r_surf.get_width() - 20, row.centery - r_surf.get_height() // 2))

        guide = self.small_font.render("↑/↓ 선택  |  Enter / 클릭 실행  |  ESC 게임 재개", True, (92, 64, 38))
        screen.blit(guide, (self.panel_rect.centerx - guide.get_width() // 2, self.panel_rect.bottom - 52))


# ==============================================================================
# 3. Tab / I 단서창 (우측 상단 아이템 아이콘 박스 포함)
# ==============================================================================
class ClueInventoryOverlay:
    def __init__(self, font: pygame.font.Font, title_font: pygame.font.Font) -> None:
        self.font = get_ui_font(19)
        self.title_font = get_ui_font(28, bold=True)
        self.small_font = get_ui_font(16)

        pw, ph = int(WIDTH * 0.84), int(HEIGHT * 0.82)
        self.panel_rect = pygame.Rect((WIDTH - pw) // 2, (HEIGHT - ph) // 2, pw, ph)
        self.panel_bg = load_parchment_bg((pw, ph))

        self.selected_idx: int = 0
        self.scroll_offset: int = 0
        self.max_visible: int = 7
        self.item_rects: list[tuple[int, pygame.Rect]] = []
        self.close_rect = pygame.Rect(self.panel_rect.right - 165, self.panel_rect.top + 56, 85, 36)
        self._icon_cache: dict[tuple[str, int], pygame.Surface | None] = {}

    def _get_cached_icon(self, clue_id: str, order_index: int) -> pygame.Surface | None:
        key = (clue_id, order_index)
        if key not in self._icon_cache:
            self._icon_cache[key] = load_item_icon(clue_id, order_index, box_size=80)
        return self._icon_cache[key]

    def handle_event(self, event: pygame.event.Event, clue_order: Sequence[str]) -> bool:
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_TAB, pygame.K_i):
                return True
            if clue_order:
                if event.key in (pygame.K_UP, pygame.K_w):
                    self.selected_idx = (self.selected_idx - 1) % len(clue_order)
                    self._ensure_visible()
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    self.selected_idx = (self.selected_idx + 1) % len(clue_order)
                    self._ensure_visible()

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.close_rect.collidepoint(event.pos):
                return True
            for idx, rect in self.item_rects:
                if rect.collidepoint(event.pos):
                    self.selected_idx = idx
                    break

        elif event.type == pygame.MOUSEWHEEL and clue_order:
            max_off = max(0, len(clue_order) - self.max_visible)
            self.scroll_offset = max(0, min(max_off, self.scroll_offset - event.y))

        return False

    def _ensure_visible(self) -> None:
        if self.selected_idx < self.scroll_offset:
            self.scroll_offset = self.selected_idx
        elif self.selected_idx >= self.scroll_offset + self.max_visible:
            self.scroll_offset = self.selected_idx - self.max_visible + 1

    def draw(self, screen: pygame.Surface, clue_order: Sequence[str], clue_catalog: dict) -> None:
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((10, 12, 18, 185))
        screen.blit(dim, (0, 0))

        if self.panel_bg is not None:
            screen.blit(self.panel_bg, self.panel_rect.topleft)
        else:
            draw_parchment_panel(screen, self.panel_rect)

        ink_title = (66, 32, 16)
        ink_body = (48, 30, 18)

        header = self.title_font.render(f"수사 수첩 ({len(clue_order)}개)", True, ink_title)
        screen.blit(header, (self.panel_rect.left + 84, self.panel_rect.top + 52))

        pygame.draw.rect(screen, (112, 76, 42), self.close_rect, border_radius=6)
        pygame.draw.rect(screen, (235, 195, 115), self.close_rect, 1, border_radius=6)
        c_txt = self.small_font.render("닫기", True, (255, 244, 215))
        screen.blit(c_txt, c_txt.get_rect(center=self.close_rect.center))

        content_top = self.panel_rect.top + 114
        content_h = self.panel_rect.height - 176
        list_box = pygame.Rect(self.panel_rect.left + 80, content_top, 340, content_h)
        detail_box = pygame.Rect(list_box.right + 24, content_top, self.panel_rect.right - list_box.right - 104, content_h)

        pygame.draw.rect(screen, (218, 198, 162), list_box, border_radius=8)
        pygame.draw.rect(screen, (132, 98, 62), list_box, 2, border_radius=8)
        pygame.draw.rect(screen, (246, 236, 214), detail_box, border_radius=8)
        pygame.draw.rect(screen, (132, 98, 62), detail_box, 2, border_radius=8)

        self.item_rects = []
        if not clue_order:
            empty = self.font.render("수집한 단서가 없습니다.", True, (115, 88, 62))
            screen.blit(empty, empty.get_rect(center=list_box.center))
        else:
            self.selected_idx = max(0, min(self.selected_idx, len(clue_order) - 1))
            visible = clue_order[self.scroll_offset : self.scroll_offset + self.max_visible]

            for i, cid in enumerate(visible):
                real_idx = self.scroll_offset + i
                clue = clue_catalog[cid]
                row = pygame.Rect(list_box.x + 10, list_box.y + 10 + i * 52, list_box.width - 20, 44)
                self.item_rects.append((real_idx, row))
                is_sel = real_idx == self.selected_idx

                bg = (112, 76, 42) if is_sel else (234, 218, 188)
                fg = (255, 245, 218) if is_sel else ink_body
                pygame.draw.rect(screen, bg, row, border_radius=6)
                pygame.draw.rect(screen, (138, 104, 68), row, 1, border_radius=6)

                lbl = self.font.render(f"{real_idx + 1}. {clue.title}", True, fg)
                screen.blit(lbl, (row.x + 12, row.centery - lbl.get_height() // 2))

            sel_cid = clue_order[self.selected_idx]
            sel_clue = clue_catalog[sel_cid]

            icon_box = pygame.Rect(detail_box.right - 114, detail_box.y + 14, 92, 92)
            pygame.draw.rect(screen, (230, 215, 186), icon_box, border_radius=8)
            pygame.draw.rect(screen, (132, 98, 62), icon_box, 2, border_radius=8)

            item_icon = self._get_cached_icon(sel_cid, self.selected_idx)
            if item_icon is not None:
                screen.blit(item_icon, item_icon.get_rect(center=icon_box.center))

            t_surf = self.title_font.render(sel_clue.title, True, ink_title)
            loc_surf = self.small_font.render(f"발견 위치: {sel_clue.found_at or '미기록'}", True, (118, 82, 48))
            screen.blit(t_surf, (detail_box.x + 24, detail_box.y + 22))
            screen.blit(loc_surf, (detail_box.x + 24, detail_box.y + 68))

            sep_y = icon_box.bottom + 14
            pygame.draw.line(screen, (175, 146, 106), (detail_box.x + 20, sep_y), (detail_box.right - 20, sep_y), 2)

            wrapped = wrap_korean_text(sel_clue.summary, self.font, detail_box.width - 48)
            for i, line in enumerate(wrapped):
                s_surf = self.font.render(line, True, ink_body)
                screen.blit(s_surf, (detail_box.x + 24, sep_y + 18 + i * 32))

        guide = self.small_font.render("↑/↓ 또는 클릭: 단서 선택  |  Tab / I / ESC: 닫기", True, (92, 64, 38))
        screen.blit(guide, (self.panel_rect.left + 84, self.panel_rect.bottom - 48))


# ==============================================================================
# 4. MainStory_game.py 1줄 연동용 패치 함수 (맵 위 단서 아이콘 교체 포함)
# ==============================================================================
def apply_ui(ns: dict[str, Any]) -> None:
    """MainStory_game.py의 globals()를 받아 타이틀·ESC·Tab 단서창·맵 단서 아이콘을 자동 연결"""
    ns["TitleMenuScene"] = TitleMenuScene
    ns["SettingsScreen"] = SettingsScreen

    exploration_cls = ns.get("CastleExplorationScene")
    if exploration_cls is None:
        return

    orig_handle_event = exploration_cls.handle_event
    orig_draw = exploration_cls.draw
    map_icon_cache: dict[tuple[str, int, int, int], pygame.Surface | None] = {}

    def get_map_prop_icon(prop, idx_in_room: int) -> pygame.Surface | None:
        clue_id = getattr(prop, "clue_id", None) or ""
        if not clue_id and clue_id not in CLUE_ITEM_MAP:
            return None
        key = (clue_id, idx_in_room, prop.rect.width, prop.rect.height)
        if key not in map_icon_cache:
            size = max(prop.rect.width, prop.rect.height)
            map_icon_cache[key] = load_item_icon(clue_id, idx_in_room, box_size=size)
        return map_icon_cache[key]

    def patched_handle_event(self, event: pygame.event.Event, on_toggle_fullscreen: Callable[[], None]):
        if self.paused_settings_open:
            action = self.settings_screen.handle_event(event, on_toggle_fullscreen)
            if action == "resume":
                self.paused_settings_open = False
            elif action == "open_clues":
                self.paused_settings_open = False
                self.inventory_open = True
            elif action == "quit":
                pygame.event.post(pygame.event.Event(pygame.QUIT))
            return None

        if self.inventory_open:
            overlay = getattr(self, "_clue_overlay", None)
            if overlay is None:
                overlay = ClueInventoryOverlay(self.font, self.title_font)
                self._clue_overlay = overlay
            overlay.selected_idx = self.selected_clue_idx
            if overlay.handle_event(event, self.clue_order):
                self.inventory_open = False
            self.selected_clue_idx = overlay.selected_idx
            return None

        if event.type == pygame.KEYDOWN and event.key in (pygame.K_TAB, pygame.K_i) and self.dialogue_index is None:
            self.inventory_open = True
            return None

        return orig_handle_event(self, event, on_toggle_fullscreen)

    def patched_draw_clue_inventory(self, screen: pygame.Surface) -> None:
        overlay = getattr(self, "_clue_overlay", None)
        if overlay is None:
            overlay = ClueInventoryOverlay(self.font, self.title_font)
            self._clue_overlay = overlay
        overlay.selected_idx = self.selected_clue_idx
        overlay.draw(screen, self.clue_order, self.clue_catalog)

    def patched_draw(self, screen: pygame.Surface) -> None:
        orig_draw(self, screen)

        # 인벤토리·일시정지 창이 닫혀 있을 때, 맵 위 초록 네모 단서를 아이템 이미지로 교체
        if self.inventory_open or self.paused_settings_open:
            return

        room = self.current_room
        cam_x = int(self.camera_x)
        replaced_any = False

        for idx, prop in enumerate(room.props):
            icon = get_map_prop_icon(prop, idx)
            if icon is None:
                continue

            screen_prop = prop.rect.move(-cam_x, 0)
            if screen_prop.right < -50 or screen_prop.left > WIDTH + 50:
                continue

            # 기존 초록 사각형을 배경으로 덮어 지우고 아이템 아이콘 그리기
            bg_erase = screen_prop.inflate(8, 8)
            if room.bg_image is not None:
                src_rect = bg_erase.move(cam_x, 0).clip(room.bg_image.get_rect())
                if src_rect.width > 0 and src_rect.height > 0:
                    screen.blit(room.bg_image, (src_rect.x - cam_x, src_rect.y), area=src_rect)
            else:
                pygame.draw.rect(screen, room.bg_color, bg_erase)

            screen.blit(icon, icon.get_rect(center=screen_prop.center))
            replaced_any = True

        # 캐릭터가 바닥 아이템 위를 지나갈 때 가려지지 않도록 캐릭터만 다시 위에 그리기
        if replaced_any:
            sprite = self.animator.get_current_frame()
            screen.blit(sprite, (int(self.x) - cam_x, int(self.y)))

    exploration_cls.handle_event = patched_handle_event
    exploration_cls._draw_clue_inventory = patched_draw_clue_inventory
    exploration_cls.draw = patched_draw