from __future__ import annotations

import functools
import math
from pathlib import Path
import random
import sys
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


# [AI: Claude] 시작 - 김병준: get_ui_font() - 굵은 글씨(bold) 옵션 적용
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
# [AI] 끝


# [AI: Claude] 시작 - 최지훈: wrap_korean_text - 한글/영문 자동 줄바꿈 계산 함수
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
# [AI] 끝


def draw_parchment_panel(surface: pygame.Surface, rect: pygame.Rect) -> None:
    """양피지 이미지가 없을 때 사용하는 기본 양피지 패널"""
    pygame.draw.rect(surface, (236, 222, 192), rect, border_radius=12)
    pygame.draw.rect(surface, (108, 76, 44), rect, width=5, border_radius=12)
    inner = rect.inflate(-18, -18)
    pygame.draw.rect(surface, (175, 144, 98), inner, width=2, border_radius=8)


_CLUE_PICTURE_CACHE: dict[tuple[str, int, int], pygame.Surface | None] = {}


# [AI: Claude] 시작 - 김병준/최지훈: load_clue_picture() - 단서 이미지 여백 크롭 및 비율 유지 스케일링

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
# [AI] 끝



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

    # [AI: Claude] 시작 - 최지훈: TitleMenuScene._build_title_background() - 타이틀 배경 레이어 합성 및 좌측 알파 그라데이션 생성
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
    # [AI] 끝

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

    # [AI: Claude] 시작 - 최지훈: TitleMenuScene.update() - 타이틀 화면 눈보라 파티클 업데이트
    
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
    # [AI] 끝


    # [AI: Claude] 시작 - 최지훈: draw() - 타이틀/일시정지 화면 UI 렌더링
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
    # [AI] 끝
    # [AI] 끝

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

    # [AI: Claude] 시작 - 최지훈: SettingsScreen.handle_event() - 일시정지 화면 키보드/마우스 입력 이벤트 처리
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
    # [AI] 끝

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



    # [AI: Claude] 시작 - 최지훈: draw() - 타이틀/일시정지 화면 UI 렌더링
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
    # [AI] 끝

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

    # [AI: Claude] 시작 - 최지훈: ClueInventoryOverlay.handle_event() - 수사 수첩 오버레이 입력 및 휠 스크롤 처리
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
    # [AI] 끝

    def _ensure_visible(self) -> None:
        if self.selected_idx < self.scroll_offset:
            self.scroll_offset = self.selected_idx
        elif self.selected_idx >= self.scroll_offset + self.max_visible:
            self.scroll_offset = self.selected_idx - self.max_visible + 1

    # [AI: Claude] 시작 - 최지훈: ClueInventoryOverlay.draw() - 수사 수첩 목록·상세 패널 렌더링
    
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
                raw_title = ((getattr(clue, "title", "") or getattr(clue, "name", "")) if clue is not None else "")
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
            raw_sel_title = ((getattr(sel_clue, "title", "") or getattr(sel_clue, "name", "")) if sel_clue is not None else "")
            sel_title = raw_sel_title if (raw_sel_title and raw_sel_title != sel_id) else sel_id
            sel_loc = (getattr(sel_clue, "found_at", "") if sel_clue is not None else "") or "미기록"
            sel_summary = (
                (getattr(sel_clue, "summary", "") or getattr(sel_clue, "detail", "") if sel_clue is not None else "")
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
            # [AI] 끝
            # [AI: Claude] 시작 - 김병준: 단서 수첩 상세 그림 렌더링
            if area_h >= 90:
                clue_img_map = {
                    "debt_notice": "clue_letter.png",
                    "broken_wineglass": "clue_chalice.png",
                    "poison_vial": "clue_poison.png",
                    "tyrant_ledger": "clue_ledger.png",
                    "locked_satchel": "clue_key.png",
                    "clue_secret_room_key": "clue_key.png",
                    "rare_delayed_poison": "clue_poison.png",
                    "double_seal_letter": "clue_letter.png",
                    "blizzard_access_log": "clue_ledger.png",
                }
                raw_img = getattr(sel_clue, "image_file", "") if sel_clue is not None else ""
                img_name = clue_img_map.get(sel_id) or raw_img or f"{sel_id}.png"
                pic = load_clue_picture(
                    img_name,
                    (min(detail_box.width - 60, 360), min(area_h - 24, 210)),
                )
                if pic is not None:
                    pic_rect = pic.get_rect(center=(detail_box.centerx, area_top + area_h // 2))
                    frame = pic_rect.inflate(22, 22)
                    pygame.draw.rect(screen, (233, 219, 190), frame, border_radius=8)
                    pygame.draw.rect(screen, (175, 146, 106), frame, 2, border_radius=8)
                    screen.blit(pic, pic_rect)

            # [AI] 끝

        # [AI: Claude] 시작 - 최지훈: ClueInventoryOverlay.draw() - 하단 안내 문구 렌더링
        guide = self.hint_font.render("↑/↓ 또는 클릭: 단서 선택  |  Tab / I / ESC: 닫기", True, (92, 64, 38))
        screen.blit(guide, (self.panel_rect.left + 84, self.panel_rect.bottom - 48))
    # [AI] 끝
    # [AI] 끝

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

    # [AI: Claude] 시작 - 최지훈: apply_ui() - 탐험 씬(CastleExplorationScene)의 일시정지 및 단서창 연동 패치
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

            merged_catalog = dict(self.clue_catalog)
            early_clues = getattr(getattr(self, "early_flow", None), "clues", None)
            if isinstance(early_clues, dict):
                rooms_map = getattr(self, "rooms", {}) if isinstance(getattr(self, "rooms", {}), dict) else {}
                for cid, entry in early_clues.items():
                    rid = getattr(entry, "room_id", "")
                    room_name = rooms_map[rid].name if rid in rooms_map else rid
                    entry_title = getattr(entry, "title", "") or cid
                    entry_detail = getattr(entry, "detail", "") or "상세 설명이 아직 등록되지 않은 단서입니다."
                    if cid not in merged_catalog:
                        merged_catalog[cid] = type(
                            "EarlyClueCatalogProxy",
                            (),
                            {
                                "clue_id": cid,
                                "title": entry_title,
                                "summary": entry_detail,
                                "detail": entry_detail,
                                "found_at": room_name,
                                "image_file": "",
                            },
                        )()
                    else:
                        existing = merged_catalog[cid]
                        if not getattr(existing, "title", "") or getattr(existing, "title", "") == cid:
                            existing.title = entry_title
                        if not getattr(existing, "summary", "") or "등록되지 않은" in getattr(existing, "summary", ""):
                            existing.summary = entry_detail
                        if not getattr(existing, "detail", ""):
                            existing.detail = entry_detail
                        if not getattr(existing, "found_at", "") or getattr(existing, "found_at", "") == "미기록":
                            existing.found_at = room_name

            overlay.draw(screen, self.clue_order, merged_catalog)

        exploration_cls.handle_event = patched_handle_event
        exploration_cls._draw_clue_inventory = patched_draw_clue_inventory
    # [AI] 끝

    midgame_cls = ns.get("MidgameInvestigationController")
    if midgame_cls is not None and not getattr(midgame_cls, "_clue_ui_patched", False):
        orig_mid_he = midgame_cls.handle_event
        orig_mid_draw = midgame_cls.draw

        FALLBACK_CLUE_META: dict[str, dict[str, str]] = {
            "debt_notice": {
                "title": "빛바랜 빚 독촉장",
                "found_at": "하인 숙소",
                "summary": "헨리 마크로프트 자작에게 15실링을 갚으라고 독촉하는 문서다. 빛이 바랠 정도로 수없이 꺼내 본 흔적이 남아 있다.",
                "image_file": "clue_letter.png",
            },
            "poison_vial": {
                "title": "독약이 묻은 약병",
                "found_at": "연회장 / 복도",
                "summary": "달콤한 향 뒤에 매캐한 잔향이 남는 작은 유리 약병이다. 소량만으로도 치명적인 지효성 독의 흔적이 남아 있다.",
                "image_file": "clue_poison.png",
            },
            "broken_wineglass": {
                "title": "부서진 와인잔",
                "found_at": "연회장",
                "summary": "바닥에 흩어진 크리스탈 와인잔 조각이다. 잔 바닥에 붉은 포도주와 함께 미세한 결정 가루가 눌어붙어 있다.",
                "image_file": "clue_chalice.png",
            },
            "tyrant_ledger": {
                "title": "악덕 귀족 소문 장부",
                "found_at": "성채 복도",
                "summary": "머서 영주의 가혹한 세금 징수와 주변 귀족들의 원한, 거래 내역이 꼼꼼히 적힌 비밀 장부다.",
                "image_file": "clue_ledger.png",
            },
            "locked_satchel": {
                "title": "잠긴 밀서함",
                "found_at": "객실 (녹색)",
                "summary": "정교한 자물쇠로 잠긴 가죽 밀서함이다. 내부에 중요한 서신이나 열쇠가 들어 있는 듯하다.",
                "image_file": "clue_key.png",
            },
            "clue_secret_room_key": {
                "title": "비밀 서재 열쇠",
                "found_at": "영주 집무실",
                "summary": "집무실 책장 뒤편의 숨겨진 문을 열 수 있는 낡은 황동 열쇠다.",
                "image_file": "clue_key.png",
            },
            "rare_delayed_poison": {
                "title": "희귀 지효성 독약 기록",
                "found_at": "객실 (녹색)",
                "summary": "음독 후 일정 시간이 지난 뒤에 발작을 일으키는 희귀 독극물의 제조법과 입수 경로가 적혀 있다.",
                "image_file": "clue_poison.png",
            },
            "double_seal_letter": {
                "title": "이중 봉인 밀서",
                "found_at": "객실 (녹색)",
                "summary": "겉과 속에 서로 다른 인장이 찍힌 밀서다. 성 내부의 내통자와 외부 세력이 은밀히 연락을 주고받은 증거다.",
                "image_file": "clue_letter.png",
            },
            "blizzard_access_log": {
                "title": "폭설 당일 출입 일지",
                "found_at": "영주 집무실",
                "summary": "눈보라로 성문이 봉쇄된 밤, 특정 인물들이 통로를 오간 시각이 기록된 출입 일지다.",
                "image_file": "clue_ledger.png",
            },
        }

        ROOM_NAME_MAP: dict[str, str] = {
            "lobby_a": "성채 로비",
            "hall_e1": "동쪽 복도",
            "hall_x": "중앙 홀",
            "banquet": "연회장",
            "servant_room": "하인 숙소",
            "office_a": "영주 집무실",
            "office_b": "비밀 서재",
            "guest_green": "객실 (녹색)",
            "guest_red": "객실 (적색)",
            "guest_blue": "객실 (청색)",
        }

        def _extract_id(obj: Any) -> str:
            if isinstance(obj, str):
                return obj.strip()
            if isinstance(obj, dict):
                for k in ("clue_id", "id", "entry_id", "evidence_id", "code", "key"):
                    v = obj.get(k)
                    if isinstance(v, str) and v.strip():
                        return v.strip()
                return ""
            for k in ("clue_id", "id", "entry_id", "evidence_id", "code", "key"):
                v = getattr(obj, k, None)
                if isinstance(v, str) and v.strip():
                    return v.strip()
            return ""

        def _extract_fields(cid: str, raw: Any) -> dict[str, str]:
            out = {"title": "", "summary": "", "found_at": "", "image_file": ""}
            if raw is None or isinstance(raw, (str, int, float, bool)):
                return out

            def get_val(keys: tuple[str, ...]) -> str:
                for k in keys:
                    v = raw.get(k) if isinstance(raw, dict) else getattr(raw, k, None)
                    if isinstance(v, str) and v.strip():
                        return v.strip()
                return ""

            t = get_val(("title", "name", "label", "heading", "headline", "clue_title", "display_name"))
            if t and t != cid:
                out["title"] = t
            out["summary"] = get_val(
                ("summary", "detail", "description", "desc", "text", "note", "memo", "body", "content", "clue_text")
            )
            loc = get_val(
                ("found_at", "location", "room_name", "room_title", "place", "where", "source", "origin", "room_id", "room")
            )
            if loc:
                out["found_at"] = ROOM_NAME_MAP.get(loc, loc)
            out["image_file"] = get_val(("image_file", "image", "icon_file", "img"))
            return out

        # [AI: Claude] 시작 - 최지훈: apply_ui() - 중반 수사 컨트롤러 단서 수집 필터링 및 수첩 UI 오버레이 패치
        def _collect_midgame_clues(ctrl) -> tuple[list[str], dict[str, Any]]:
            catalog: dict[str, Any] = {}
            order: list[str] = []

            # 런타임에 컨트롤러의 방/NPC/문/오브젝트 ID를 동적으로 수집해 단서 목록에서 제외
            excluded_ids: set[str] = set(ROOM_NAME_MAP.keys()) | {
                "lobby_a", "lobby_b", "lobby_c",
                "hall_e1", "hall_e2", "hall_w1", "hall_w2", "hall_x",
                "banquet", "servant_room", "servants", "servant",
                "office_a", "office_b",
                "guest_green", "guest_red", "guest_blue",
                "basement", "kitchen", "cellar", "garden", "garden_gate", "gate",
                "clara", "henry", "mercer", "victor", "elena", "marcus", "arthur",
                "butler", "maid", "guard", "doctor", "guest",
            }
            for attr in ("rooms", "npcs", "doors", "props", "exits", "portals"):
                col = getattr(ctrl, attr, None)
                if isinstance(col, dict):
                    for k in col.keys():
                        if isinstance(k, str):
                            excluded_ids.add(k.strip())
                elif isinstance(col, (list, tuple, set)):
                    for item in col:
                        if isinstance(item, str):
                            excluded_ids.add(item.strip())
                        else:
                            for id_k in ("room_id", "npc_id", "door_id", "prop_id", "id", "name"):
                                v = item.get(id_k) if isinstance(item, dict) else getattr(item, id_k, None)
                                if isinstance(v, str) and v.strip():
                                    excluded_ids.add(v.strip())

            def is_valid_clue_id(cid: str) -> bool:
                if not cid:
                    return False
                low = cid.lower()
                if cid in excluded_ids or low in excluded_ids:
                    return False
                if low.startswith((
                    "lobby_", "hall_", "guest_", "office_", "room_",
                    "door_", "npc_", "gate_", "garden_", "stair_", "spawn_", "bgm_", "sfx_"
                )):
                    return False
                return True

            def ensure_entry(cid: str) -> Any:
                if cid not in catalog:
                    fb = FALLBACK_CLUE_META.get(cid, {})
                    catalog[cid] = type(
                        "NormalizedClueView",
                        (),
                        {
                            "clue_id": cid,
                            "title": fb.get("title", cid),
                            "summary": fb.get("summary", ""),
                            "detail": fb.get("summary", ""),
                            "found_at": fb.get("found_at", ""),
                            "image_file": fb.get("image_file", ""),
                        },
                    )()
                return catalog[cid]

            def register_meta(cid: str, raw: Any) -> None:
                if not is_valid_clue_id(cid):
                    return
                entry = ensure_entry(cid)
                fields = _extract_fields(cid, raw)
                if fields["title"] and (not entry.title or entry.title == cid):
                    entry.title = fields["title"]
                if fields["summary"] and (not entry.summary or "등록되지 않은" in entry.summary):
                    entry.summary = fields["summary"]
                    entry.detail = fields["summary"]
                if fields["found_at"] and (not entry.found_at or entry.found_at == "미기록"):
                    entry.found_at = fields["found_at"]
                if fields["image_file"] and not entry.image_file:
                    entry.image_file = fields["image_file"]

            def add_cid(cid: str, raw: Any = None) -> None:
                if not is_valid_clue_id(cid):
                    return
                register_meta(cid, raw)
                if cid not in order:
                    order.append(cid)

            # 0) 로드된 모듈 및 객체에서 단서 정의 메타데이터 수집
            for mod_name in ("castle_map_data", "early_clues_flow", "midgame_investigation"):
                mod = sys.modules.get(mod_name)
                if mod is None:
                    continue
                for attr_name, val in vars(mod).items():
                    if isinstance(val, dict) and ("CLUE" in attr_name.upper() or "EVIDENCE" in attr_name.upper()):
                        for k, v in val.items():
                            if isinstance(k, str):
                                register_meta(k, v)

            early_flow = getattr(ctrl, "early_flow", None)
            for root in (ctrl, early_flow, getattr(ctrl, "notebook", None), getattr(early_flow, "notebook", None)):
                if root is None:
                    continue
                try:
                    root_vars = vars(root)
                except TypeError:
                    root_vars = {}
                for attr_name, val in root_vars.items():
                    low = attr_name.lower()
                    if any(w in low for w in ("room", "npc", "door", "prop", "font", "rect", "snow", "anim")):
                        continue
                    if isinstance(val, dict):
                        for k, v in val.items():
                            if isinstance(k, str):
                                register_meta(k, v)
                    elif isinstance(val, (list, tuple)):
                        for item in val:
                            cid = _extract_id(item)
                            if cid:
                                register_meta(cid, item)

            # 1) 초반 수사 수첩(early_flow.notebook)에서 수집된 단서 추출
            def extract_notebook(nb: Any) -> None:
                if nb is None:
                    return
                if isinstance(nb, dict):
                    for k, entry in nb.items():
                        cid = k.strip() if isinstance(k, str) else _extract_id(entry)
                        if isinstance(entry, bool):
                            if entry:
                                add_cid(cid)
                        else:
                            add_cid(cid, entry)
                    return
                if isinstance(nb, (list, tuple, set)):
                    for item in nb:
                        add_cid(_extract_id(item), item)
                    return

                for seq_attr in ("clue_order", "order", "collected", "owned", "unlocked", "items", "clues"):
                    seq = getattr(nb, seq_attr, None)
                    if isinstance(seq, (list, tuple, set)):
                        for item in seq:
                            add_cid(_extract_id(item), item)
                for col_attr in ("entries", "items", "clues", "records", "catalog", "data"):
                    col = getattr(nb, col_attr, None)
                    if isinstance(col, dict):
                        for k, entry in col.items():
                            cid = k.strip() if isinstance(k, str) else _extract_id(entry)
                            if isinstance(entry, bool):
                                if entry:
                                    add_cid(cid)
                            else:
                                add_cid(cid, entry)
                    elif isinstance(col, (list, tuple)):
                        for entry in col:
                            add_cid(_extract_id(entry), entry)

            if early_flow is not None:
                extract_notebook(getattr(early_flow, "notebook", None))
                for attr in ("collected_clues", "owned_clues", "clue_order", "clues"):
                    col = getattr(early_flow, attr, None)
                    if isinstance(col, (list, tuple, set)):
                        for item in col:
                            add_cid(_extract_id(item), item)
                    elif isinstance(col, dict):
                        for k, v in col.items():
                            if isinstance(k, str) and (not isinstance(v, bool) or v):
                                add_cid(k.strip(), v)

            # 2) 중반 컨트롤러의 수첩 및 단서/증거/밀서함/열쇠 관련 속성 추출
            extract_notebook(getattr(ctrl, "notebook", None))

            status_flags = (
                "collected", "acquired", "found", "obtained", "unlocked",
                "is_collected", "owned", "discovered", "investigated", "inspected",
            )
            try:
                ctrl_vars = vars(ctrl)
            except TypeError:
                ctrl_vars = {}

            for attr_name, val in ctrl_vars.items():
                low = attr_name.lower()
                if not any(w in low for w in ("clue", "evidence", "notebook", "inventory", "satchel", "secret")):
                    continue
                if any(w in low for w in ("room", "door", "npc", "dialog", "dialogue", "rect", "pos", "spawn", "open", "overlay")):
                    continue

                if isinstance(val, (list, tuple, set)):
                    for item in val:
                        cid = _extract_id(item)
                        if not is_valid_clue_id(cid):
                            continue
                        if isinstance(item, str):
                            add_cid(cid)
                        elif isinstance(item, dict):
                            has_flag = any(f in item for f in status_flags)
                            if not has_flag or any(bool(item.get(f, False)) for f in status_flags):
                                add_cid(cid, item)
                        else:
                            has_flag = any(hasattr(item, f) for f in status_flags)
                            if not has_flag or any(bool(getattr(item, f, False)) for f in status_flags):
                                add_cid(cid, item)
                                add_cid(cid, item)
                elif isinstance(val, dict):
                    for k, item in val.items():
                        cid = k.strip() if isinstance(k, str) else _extract_id(item)
                        if not is_valid_clue_id(cid):
                            continue
                        if isinstance(item, bool):
                            if item:
                                add_cid(cid)
                        elif isinstance(item, dict):
                            has_flag = any(f in item for f in status_flags)
                            if not has_flag or any(bool(item.get(f, False)) for f in status_flags):
                                add_cid(cid, item)
                                add_cid(cid, item)
                        elif item is not None:
                            has_flag = any(hasattr(item, f) for f in status_flags)
                            if not has_flag or any(bool(getattr(item, f, False)) for f in status_flags):
                                add_cid(cid, item)
                                add_cid(cid, item)

            # 3) 최종 한국어 제목/위치/설명 보정
            for cid in order:
                entry = ensure_entry(cid)
                fb = FALLBACK_CLUE_META.get(cid, {})
                if (not entry.title or entry.title == cid) and fb.get("title"):
                    entry.title = fb["title"]
                if (not entry.summary or "등록되지 않은" in entry.summary) and fb.get("summary"):
                    entry.summary = fb["summary"]
                    entry.detail = fb["summary"]
                if (not entry.found_at or entry.found_at == "미기록") and fb.get("found_at"):
                    entry.found_at = fb["found_at"]
                if not entry.image_file and fb.get("image_file"):
                    entry.image_file = fb["image_file"]

            return order, catalog

        def _get_midgame_overlay(ctrl) -> ClueInventoryOverlay:
            overlay = getattr(ctrl, "_clue_overlay", None)
            if overlay is None:
                f = getattr(ctrl, "font", get_ui_font(19))
                tf = getattr(ctrl, "title_font", get_ui_font(28, bold=True))
                overlay = ClueInventoryOverlay(f, tf)
                ctrl._clue_overlay = overlay
            return overlay

        @functools.wraps(orig_mid_he)
        def patched_mid_handle_event(self, event: pygame.event.Event):
            if getattr(self, "notebook_open", False):
                order, _ = _collect_midgame_clues(self)
                overlay = _get_midgame_overlay(self)
                if overlay.handle_event(event, order):
                    self.notebook_open = False
                return None

            letter_open = getattr(getattr(self, "letterbox_overlay", None), "is_open", False)
            puzzle_open = getattr(getattr(self, "puzzle", None), "is_open", False)
            if (
                event.type == pygame.KEYDOWN
                and event.key in (pygame.K_TAB, pygame.K_i)
                and not letter_open
                and not puzzle_open
            ):
                self.notebook_open = True
                return None

            return orig_mid_he(self, event)

        @functools.wraps(orig_mid_draw)
        def patched_mid_draw(self, screen: pygame.Surface) -> None:
            was_open = getattr(self, "notebook_open", False)
            self.notebook_open = False
            orig_mid_draw(self, screen)
            self.notebook_open = was_open
            if was_open:
                order, catalog = _collect_midgame_clues(self)
                _get_midgame_overlay(self).draw(screen, order, catalog)

        midgame_cls.handle_event = patched_mid_handle_event
        midgame_cls.draw = patched_mid_draw
        midgame_cls._clue_ui_patched = True
        # [AI] 끝

    # [AI: Claude] 시작 - 최지훈: apply_ui() - 프롤로그 씬(HenryDeathScene / PrologueScene / SnowPrologueScene) ESC 일시정지 메뉴 오버레이 연동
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
    # [AI] 끝