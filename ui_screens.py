from __future__ import annotations

import functools
import math
from pathlib import Path
import random
from typing import Any, Callable, Sequence
import pygame

from ui.dialogue import DEFAULT_CHARS_PER_SEC, TypewriterState, UITheme


WIDTH, HEIGHT = 1280, 720
BASE_DIR = Path(__file__).resolve().parent


def load_ui_image(candidates: Sequence[Path], size: tuple[int, int] | None = None) -> pygame.Surface | None:
    for path in candidates:
        if path.exists():
            img = pygame.image.load(str(path)).convert_alpha()
            if size is not None:
                img = pygame.transform.scale(img, size)
            return img
    return None


def get_ui_font(size: int, bold: bool = False) -> pygame.font.Font:
    """assets/fonts/ 폴더 내 한글 폰트 우선 로드, 없으면 맑은 고딕 사용"""
    font_dir = BASE_DIR / "assets" / "fonts"
    if font_dir.exists():
        for ext in ("*.ttf", "*.otf"):
            for p in sorted(font_dir.glob(ext)):
                f = pygame.font.Font(str(p), size)
                if bold:
                    f.set_bold(True)
                return f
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


_CLUE_PICTURE_CACHE: dict[tuple[str, int, int], pygame.Surface | None] = {}


def load_clue_picture(filename: str, max_size: tuple[int, int]) -> pygame.Surface | None:
    """단서함 상세 칸에 띄울 그림. assets/ui/clues/ 에서 찾아 비율을 지킨 채 맞춘다."""
    if not filename:
        return None
    key = (filename, max_size[0], max_size[1])
    if key in _CLUE_PICTURE_CACHE:
        return _CLUE_PICTURE_CACHE[key]

    raw = None
    for folder in ("ui", "UI"):
        path = BASE_DIR / "assets" / folder / "clues" / filename
        if path.exists():
            try:
                raw = pygame.image.load(str(path)).convert_alpha()
            except pygame.error:
                raw = None
            break

    result: pygame.Surface | None = None
    if raw is not None:
        bbox = raw.get_bounding_rect()
        if bbox.width > 0 and bbox.height > 0:
            raw = raw.subsurface(bbox).copy()
        rw, rh = raw.get_size()
        if rw > 0 and rh > 0:
            ratio = min(max_size[0] / rw, max_size[1] / rh)
            if ratio >= 1.8:
                n = max(1, int(ratio + 0.2))
                result = pygame.transform.scale(raw, (rw * n, rh * n))
            else:
                result = pygame.transform.smoothscale(
                    raw, (max(1, round(rw * ratio)), max(1, round(rh * ratio)))
                )

    _CLUE_PICTURE_CACHE[key] = result
    return result


def load_parchment_bg(size: tuple[int, int]) -> pygame.Surface | None:
    return load_ui_image(
        [
            BASE_DIR / "assets" / "UI" / "esc_menu.png",
            BASE_DIR / "assets" / "UI" / "ui_esc_menu.png",
            BASE_DIR / "assets" / "UI" / "scroll_parchment.png",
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

        title_text = "Re:trace -하얀 성의 가면극-"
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
    def __init__(
        self,
        font: pygame.font.Font,
        title_font: pygame.font.Font,
        settings: Any,
        allow_clues: bool = True,
    ) -> None:
        self.font = get_ui_font(20)
        self.title_font = get_ui_font(34, bold=True)
        self.small_font = get_ui_font(16)
        self.settings = settings
        self.allow_clues = allow_clues

        panel_w, panel_h = int(WIDTH * 0.80), int(HEIGHT * 0.80)
        self.panel_rect = pygame.Rect((WIDTH - panel_w) // 2, (HEIGHT - panel_h) // 2, panel_w, panel_h)
        self.panel_bg = load_parchment_bg((panel_w, panel_h))

        self.selected_idx: int = 0
        self.option_rects: list[pygame.Rect] = []

    def _nudge_volume(self, step: float) -> None:
        """음악 음량을 0~100% 사이에서 10%씩 올리고 내린다."""
        current = float(getattr(self.settings, "music_volume", 0.55))
        self.settings.music_volume = max(0.0, min(1.0, round(current + step, 2)))

    def handle_event(self, event: pygame.event.Event, on_toggle_fullscreen: Callable[[], None]) -> str | None:
        row_count = 5
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return "resume"
            if event.key in (pygame.K_UP, pygame.K_w):
                self.selected_idx = (self.selected_idx - 1) % row_count
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.selected_idx = (self.selected_idx + 1) % row_count
            elif event.key in (pygame.K_LEFT, pygame.K_a) and self.selected_idx == 3:
                self._nudge_volume(-0.1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d) and self.selected_idx == 3:
                self._nudge_volume(0.1)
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
            return "open_clues" if self.allow_clues else None
        if idx == 2:
            on_toggle_fullscreen()
            return None
        if idx == 3:
            current = float(getattr(self.settings, "music_volume", 0.55))
            self.settings.music_volume = 0.0 if current > 0.0 else 0.55
            return None
        if idx == 4:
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
        vol = float(getattr(self.settings, "music_volume", 0.55))
        vol_label = "꺼짐" if vol <= 0.0 else f"◀ {int(round(vol * 100))}% ▶"
        clue_right = "Tab / I" if self.allow_clues else "프롤로그 중 비활성"
        rows = [
            ("계속하기", "ESC"),
            ("단서 수첩 열기", clue_right),
            ("화면 모드 전환", mode_label),
            ("음악 음량", vol_label),
            ("게임 종료", "종료"),
        ]

        row_w = min(540, self.panel_rect.width - 220)
        start_x = self.panel_rect.centerx - row_w // 2
        start_y = self.panel_rect.top + 148

        self.option_rects = []
        for idx, (left_txt, right_txt) in enumerate(rows):
            row = pygame.Rect(start_x, start_y + idx * 72, row_w, 56)
            self.option_rects.append(row)
            is_sel = idx == self.selected_idx
            disabled = idx == 1 and not self.allow_clues

            if disabled:
                bg = (202, 184, 152)
                border = (146, 122, 92)
                l_col = (128, 102, 74)
                r_col = (138, 112, 82)
            else:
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
# 3. Tab 단서창 (양피지 수사 수첩)
# ==============================================================================
class ClueInventoryOverlay:
    def __init__(self, font: pygame.font.Font, title_font: pygame.font.Font) -> None:
        self.font = get_ui_font(19)
        self.title_font = get_ui_font(28, bold=True)
        self.small_font = get_ui_font(18)
        self.button_font = get_ui_font(20, bold=True)
        self.hint_font = get_ui_font(17, bold=True)

        pw, ph = int(WIDTH * 0.84), int(HEIGHT * 0.82)
        self.panel_rect = pygame.Rect((WIDTH - pw) // 2, (HEIGHT - ph) // 2, pw, ph)
        self.panel_bg = load_parchment_bg((pw, ph))

        self.selected_idx: int = 0
        self.scroll_offset: int = 0
        self.max_visible: int = 7
        self.item_rects: list[tuple[int, pygame.Rect]] = []
        self.close_rect = pygame.Rect(self.panel_rect.right - 165, self.panel_rect.top + 56, 85, 36)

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
        c_txt = self.button_font.render("닫기", True, (255, 244, 215))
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
                clue = clue_catalog.get(cid) if isinstance(clue_catalog, dict) else None
                raw_title = getattr(clue, "title", "") if clue is not None else ""
                display_title = raw_title if (raw_title and raw_title != cid) else cid

                row = pygame.Rect(list_box.x + 10, list_box.y + 10 + i * 52, list_box.width - 20, 44)
                self.item_rects.append((real_idx, row))
                is_sel = real_idx == self.selected_idx

                bg = (112, 76, 42) if is_sel else (234, 218, 188)
                fg = (255, 245, 218) if is_sel else ink_body
                pygame.draw.rect(screen, bg, row, border_radius=6)
                pygame.draw.rect(screen, (138, 104, 68), row, 1, border_radius=6)

                lbl = self.font.render(f"{real_idx + 1}. {display_title}", True, fg)
                screen.blit(lbl, (row.x + 12, row.centery - lbl.get_height() // 2))

            sel_id = clue_order[self.selected_idx]
            sel_clue = clue_catalog.get(sel_id) if isinstance(clue_catalog, dict) else None
            raw_sel_title = getattr(sel_clue, "title", "") if sel_clue is not None else ""
            sel_title = raw_sel_title if (raw_sel_title and raw_sel_title != sel_id) else sel_id
            sel_loc = (getattr(sel_clue, "found_at", "") if sel_clue is not None else "") or "미기록"
            sel_summary = (
                (getattr(sel_clue, "summary", "") if sel_clue is not None else "")
                or "상세 설명이 아직 등록되지 않은 단서입니다."
            )

            t_surf = self.title_font.render(sel_title, True, ink_title)
            loc_surf = self.small_font.render(f"발견 위치: {sel_loc}", True, (118, 82, 48))
            screen.blit(t_surf, (detail_box.x + 24, detail_box.y + 22))
            screen.blit(loc_surf, (detail_box.x + 24, detail_box.y + 66))

            sep_y = detail_box.y + 98
            pygame.draw.line(screen, (175, 146, 106), (detail_box.x + 20, sep_y), (detail_box.right - 20, sep_y), 2)

            wrapped = wrap_korean_text(sel_summary, self.font, detail_box.width - 48)
            for i, line in enumerate(wrapped):
                s_surf = self.font.render(line, True, ink_body)
                screen.blit(s_surf, (detail_box.x + 24, sep_y + 18 + i * 32))

            area_top = sep_y + 18 + len(wrapped) * 32 + 16
            area_h = detail_box.bottom - 24 - area_top
            if area_h >= 90:
                pic = load_clue_picture(
                    getattr(sel_clue, "image_file", "") if sel_clue is not None else "",
                    (min(detail_box.width - 60, 360), min(area_h - 24, 210)),
                )
                if pic is not None:
                    pic_rect = pic.get_rect(center=(detail_box.centerx, area_top + area_h // 2))
                    frame = pic_rect.inflate(22, 22)
                    pygame.draw.rect(screen, (233, 219, 190), frame, border_radius=8)
                    pygame.draw.rect(screen, (175, 146, 106), frame, 2, border_radius=8)
                    screen.blit(pic, pic_rect)

        guide = self.hint_font.render("↑/↓ 또는 클릭: 단서 선택  |  Tab / I / ESC: 닫기", True, (92, 64, 38))
        screen.blit(guide, (self.panel_rect.left + 84, self.panel_rect.bottom - 48))


# ==============================================================================
# 4. MainStory_game.py 1줄 연동용 패치 함수
# ==============================================================================
def apply_ui(ns: dict[str, Any]) -> None:
    """MainStory_game.py의 globals()를 받아 타이틀·ESC 일시정지·Tab 단서창 및 프롤로그 일시정지를 연결"""
    ns["TitleMenuScene"] = TitleMenuScene
    ns["SettingsScreen"] = SettingsScreen
    ns["TypewriterState"] = TypewriterState
    ns["UITheme"] = UITheme
    ns["DEFAULT_CHARS_PER_SEC"] = DEFAULT_CHARS_PER_SEC

    exploration_cls = ns.get("CastleExplorationScene")
    if exploration_cls is not None:
        orig_handle_event = exploration_cls.handle_event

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

        exploration_cls.handle_event = patched_handle_event
        exploration_cls._draw_clue_inventory = patched_draw_clue_inventory

    # 프롤로그 씬(HenryDeathScene / PrologueScene / SnowPrologueScene):
    # Tab / ESC 건너뛰기 차단 + ESC 입력 시 일시정지 후 SettingsScreen 표시
    prologue_state = {
        "paused": False,
        "menu": None,
        "settings_obj": None,
        "active_scene": None,
    }

    def _toggle_fs() -> None:
        surf = pygame.display.get_surface()
        is_full = bool(surf.get_flags() & pygame.FULLSCREEN) if surf is not None else False
        new_full = not is_full
        if prologue_state["settings_obj"] is not None:
            prologue_state["settings_obj"].fullscreen = new_full
        if new_full:
            pygame.display.set_mode((WIDTH, HEIGHT), pygame.FULLSCREEN)
        else:
            pygame.display.set_mode((WIDTH, HEIGHT))

    def _get_prologue_menu() -> SettingsScreen:
        menu = prologue_state["menu"]
        if menu is None:
            surf = pygame.display.get_surface()
            is_full = bool(surf.get_flags() & pygame.FULLSCREEN) if surf is not None else False
            st = type("ProloguePauseSettings", (), {"fullscreen": is_full, "music_volume": 0.55})()
            prologue_state["settings_obj"] = st
            menu = SettingsScreen(get_ui_font(20), get_ui_font(34, bold=True), st, allow_clues=False)
            prologue_state["menu"] = menu
        return menu

    for cls_name in ("HenryDeathScene", "PrologueScene", "SnowPrologueScene"):
        scene_cls = ns.get(cls_name)
        if scene_cls is None or getattr(scene_cls, "_prologue_pause_patched", False):
            continue

        orig_start = getattr(scene_cls, "start", None)
        if callable(orig_start):
            @functools.wraps(orig_start)
            def wrapped_start(self, *args, _orig=orig_start, **kwargs):
                prologue_state["paused"] = False
                prologue_state["active_scene"] = self
                return _orig(self, *args, **kwargs)

            scene_cls.start = wrapped_start

        orig_he = scene_cls.handle_event

        @functools.wraps(orig_he)
        def wrapped_handle_event(self, event: pygame.event.Event, _orig=orig_he, _name=cls_name):
            prologue_state["active_scene"] = self
            menu = _get_prologue_menu()

            if prologue_state["paused"]:
                action = menu.handle_event(event, _toggle_fs)
                if action == "resume":
                    prologue_state["paused"] = False
                elif action == "quit":
                    pygame.event.post(pygame.event.Event(pygame.QUIT))
                return False if _name != "SnowPrologueScene" else None

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_TAB:
                    return False if _name != "SnowPrologueScene" else None
                if event.key == pygame.K_ESCAPE:
                    surf = pygame.display.get_surface()
                    if prologue_state["settings_obj"] is not None and surf is not None:
                        prologue_state["settings_obj"].fullscreen = bool(surf.get_flags() & pygame.FULLSCREEN)
                    menu.selected_idx = 0
                    prologue_state["paused"] = True
                    return False if _name != "SnowPrologueScene" else None

            return _orig(self, event)

        orig_up = scene_cls.update

        @functools.wraps(orig_up)
        def wrapped_update(self, dt: float, _orig=orig_up, _name=cls_name):
            prologue_state["active_scene"] = self
            if prologue_state["paused"]:
                return False if _name != "SnowPrologueScene" else None
            return _orig(self, dt)

        orig_dr = scene_cls.draw

        @functools.wraps(orig_dr)
        def wrapped_draw(self, screen: pygame.Surface, _orig=orig_dr):
            _orig(self, screen)
            if prologue_state["paused"] and prologue_state["active_scene"] is self:
                _get_prologue_menu().draw(screen)

        scene_cls.handle_event = wrapped_handle_event
        scene_cls.update = wrapped_update
        scene_cls.draw = wrapped_draw
        scene_cls._prologue_pause_patched = True