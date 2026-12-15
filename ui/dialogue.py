from __future__ import annotations

import pygame


WIDTH, HEIGHT = 1280, 720
DEFAULT_CHARS_PER_SEC = 22.0  # 초당 출력 글자 수(숫자를 줄이면 더 천천히 출력)
MIN_SPEECH_TOP_Y = 84         # 상단 HUD와 겹치지 않도록 확보하는 최소 y 좌표


# [AI: Gemini] 시작 - 홍준서: UITheme, TypewriterState, wrap_text, draw_speech_box - 공통 말풍선·타이핑·독백 UI 모듈
class UITheme:
    """게임 UI의 공통 디자인 설정"""

    prop_bubble_bg = (27, 29, 37)
    prop_bubble_border = (190, 180, 155)

    player_bubble_bg = (35, 31, 48)
    player_bubble_border = (225, 190, 110)

    # 독백(속마음) 말풍선용 차분하고 흐릿한 톤
    monologue_bubble_bg = (28, 31, 46)
    monologue_bubble_border = (138, 150, 196)
    monologue_text_color = (206, 214, 234)
    monologue_name_color = (176, 188, 224)
    monologue_alpha = 188

    text_color = (245, 240, 225)
    name_color = (235, 205, 145)

    hud_text_color = (235, 240, 250)


class TypewriterState:
    """대사 타이핑 진행 상태를 통일 관리하는 헬퍼"""

    def __init__(self, chars_per_sec: float = DEFAULT_CHARS_PER_SEC) -> None:
        self.chars_per_sec = chars_per_sec
        self.full_text: str = ""
        self.progress: float = 0.0

    def set_text(self, text: str, reveal_first_char: bool = True) -> None:
        self.full_text = text
        if not text:
            self.progress = 0.0
        else:
            self.progress = 1.0 if reveal_first_char else 0.0

    def reset(self) -> None:
        self.full_text = ""
        self.progress = 0.0

    def update(self, dt: float) -> None:
        if self.is_done:
            return
        dt = min(max(dt, 0.0), 0.05)
        self.progress = min(
            float(len(self.full_text)),
            self.progress + self.chars_per_sec * dt,
        )

    def finish_now(self) -> None:
        """남은 글자를 한 번에 모두 표시한다."""
        self.progress = float(len(self.full_text))

    @property
    def is_done(self) -> bool:
        return int(self.progress) >= len(self.full_text)

    @property
    def visible_text(self) -> str:
        if not self.full_text:
            return ""
        idx = max(1, int(self.progress)) if self.progress > 0.0 else 0
        return self.full_text[: min(len(self.full_text), idx)]


def wrap_text(text: str, font: pygame.font.Font, max_width: int) -> list[str]:
    """한글을 포함한 긴 문장을 글자 단위로 줄바꿈한다."""
    if not text:
        return []

    lines: list[str] = []
    current_line = ""

    for char in text:
        test_line = current_line + char
        if font.size(test_line)[0] <= max_width:
            current_line = test_line
        else:
            if current_line:
                lines.append(current_line)
            current_line = char

    if current_line:
        lines.append(current_line)

    return lines


def draw_speech_box(
    screen: pygame.Surface,
    font: pygame.font.Font,
    message: str,
    anchor_rect: pygame.Rect,
    bg_color: tuple[int, int, int] = UITheme.prop_bubble_bg,
    border_color: tuple[int, int, int] = UITheme.prop_bubble_border,
    text_color: tuple[int, int, int] = UITheme.text_color,
    speaker: str = "",
    max_width: int = 520,
    typewriter: TypewriterState | None = None,
    monologue: bool = False,
) -> None:
    """대상 위쪽에 말풍선을 그리고 공간이 부족하면 아래쪽에 배치한다."""
    display_message = typewriter.visible_text if typewriter is not None else message
    if not display_message:
        return

    if monologue:
        effective_bg = UITheme.monologue_bubble_bg
        effective_border = UITheme.monologue_bubble_border
        effective_text_color = UITheme.monologue_text_color
        effective_name_color = UITheme.monologue_name_color
    else:
        effective_bg = bg_color
        effective_border = border_color
        effective_text_color = text_color
        effective_name_color = UITheme.name_color

    padding_x = 20
    padding_y = 15
    name_height = 26 if speaker else 0

    text_lines = wrap_text(display_message, font, max_width) or [""]
    line_height = font.get_linesize()
    text_height = line_height * len(text_lines)

    box_w = max(
        180,
        max(font.size(line)[0] for line in text_lines) + padding_x * 2,
    )
    box_h = text_height + padding_y * 2 + name_height
    box_w = min(box_w, WIDTH - 32)

    box_x = anchor_rect.centerx - box_w // 2
    box_x = max(16, min(WIDTH - box_w - 16, box_x))

    box_y = anchor_rect.top - box_h - 20
    tail_direction = "up"

    if box_y < MIN_SPEECH_TOP_Y:
        box_y = anchor_rect.bottom + 20
        tail_direction = "down"

    box_y = max(MIN_SPEECH_TOP_Y, min(HEIGHT - box_h - 16, box_y))
    box_rect = pygame.Rect(box_x, box_y, box_w, box_h)

    center_x = max(
        box_x + 18,
        min(box_x + box_w - 18, anchor_rect.centerx),
    )

    if tail_direction == "up":
        tip_y = max(box_rect.bottom + 4, anchor_rect.top - 5)
        points = [
            (center_x - 9, box_rect.bottom - 1),
            (center_x + 9, box_rect.bottom - 1),
            (anchor_rect.centerx, tip_y),
        ]
    else:
        tip_y = min(box_rect.top - 4, anchor_rect.bottom + 5)
        points = [
            (center_x - 9, box_rect.top + 1),
            (center_x + 9, box_rect.top + 1),
            (anchor_rect.centerx, tip_y),
        ]

    if monologue:
        # 은은한 외곽 글로우 + 반투명 흐릿한 독백 말풍선
        glow_rect = box_rect.inflate(14, 14)
        glow_surf = pygame.Surface(glow_rect.size, pygame.SRCALPHA)
        pygame.draw.rect(
            glow_surf,
            (*effective_border, 46),
            glow_surf.get_rect(),
            border_radius=12,
        )
        screen.blit(glow_surf, glow_rect.topleft)

        min_x = min(box_rect.left, *(p[0] for p in points)) - 2
        min_y = min(box_rect.top, *(p[1] for p in points)) - 2
        max_x = max(box_rect.right, *(p[0] for p in points)) + 2
        max_y = max(box_rect.bottom, *(p[1] for p in points)) + 2
        bubble_surf = pygame.Surface((max(1, max_x - min_x), max(1, max_y - min_y)), pygame.SRCALPHA)

        rel_box = box_rect.move(-min_x, -min_y)
        rel_points = [(px - min_x, py - min_y) for px, py in points]

        pygame.draw.rect(bubble_surf, (*effective_bg, UITheme.monologue_alpha), rel_box, border_radius=8)
        pygame.draw.rect(bubble_surf, (*effective_border, 150), rel_box, 2, border_radius=8)
        pygame.draw.polygon(bubble_surf, (*effective_bg, UITheme.monologue_alpha), rel_points)
        pygame.draw.polygon(bubble_surf, (*effective_border, 150), rel_points, 2)
        screen.blit(bubble_surf, (min_x, min_y))
    else:
        pygame.draw.rect(screen, effective_bg, box_rect, border_radius=8)
        pygame.draw.rect(screen, effective_border, box_rect, 2, border_radius=8)
        pygame.draw.polygon(screen, effective_bg, points)
        pygame.draw.polygon(screen, effective_border, points, 2)

    text_y = box_y + padding_y
    if speaker:
        name_surface = font.render(speaker, True, effective_name_color)
        screen.blit(name_surface, (box_x + padding_x, text_y))
        text_y += name_height

    for line in text_lines:
        text_surface = font.render(line, True, effective_text_color)
        screen.blit(text_surface, (box_x + padding_x, text_y))
        text_y += line_height
# [AI] 끝