
import pygame


WIDTH, HEIGHT = 1280, 720


class UITheme:
    """게임 UI의 공통 디자인 설정"""

    prop_bubble_bg = (27, 29, 37)
    prop_bubble_border = (190, 180, 155)

    player_bubble_bg = (35, 31, 48)
    player_bubble_border = (225, 190, 110)

    text_color = (245, 240, 225)
    name_color = (235, 205, 145)

    hud_text_color = (235, 240, 250)


def wrap_text(text, font, max_width):
    """한글을 포함한 긴 문장을 글자 단위로 줄바꿈한다."""

    lines = []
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
    screen,
    font,
    message,
    anchor_rect,
    bg_color,
    border_color,
    text_color=(245, 245, 250),
    speaker="",
    max_width=520,
):
    """대상 위쪽에 말풍선을 그리고 공간이 부족하면 아래쪽에 배치한다."""

    padding_x = 20
    padding_y = 15
    name_height = 26 if speaker else 0

    text_lines = wrap_text(message, font, max_width)

    line_height = font.get_linesize()
    text_height = line_height * len(text_lines)

    box_w = max(
        180,
        max(font.size(line)[0] for line in text_lines) + padding_x * 2
    )

    box_h = text_height + padding_y * 2 + name_height

    box_w = min(box_w, WIDTH - 32)

    box_x = anchor_rect.centerx - box_w // 2
    box_x = max(16, min(WIDTH - box_w - 16, box_x))

    box_y = anchor_rect.top - box_h - 20

    tail_direction = "up"

    if box_y < 16:
        box_y = anchor_rect.bottom + 20
        tail_direction = "down"

    box_y = max(16, min(HEIGHT - box_h - 16, box_y))

    box_rect = pygame.Rect(box_x, box_y, box_w, box_h)

    # 말풍선 배경과 테두리
    pygame.draw.rect(
        screen, bg_color, box_rect, border_radius=8
    )
    pygame.draw.rect(
        screen, border_color, box_rect, 2, border_radius=8
    )

    # 말풍선 꼬리
    center_x = max(
        box_x + 18,
        min(box_x + box_w - 18, anchor_rect.centerx)
    )

    if tail_direction == "up":
        points = [
            (center_x - 9, box_rect.bottom - 1),
            (center_x + 9, box_rect.bottom - 1),
            (anchor_rect.centerx, anchor_rect.top - 5),
        ]
    else:
        points = [
            (center_x - 9, box_rect.top + 1),
            (center_x + 9, box_rect.top + 1),
            (anchor_rect.centerx, anchor_rect.bottom + 5),
        ]

    pygame.draw.polygon(screen, bg_color, points)
    pygame.draw.polygon(screen, border_color, points, 2)

    # 이름표
    text_y = box_y + padding_y

    if speaker:
        name_surface = font.render(
            speaker, True, (235, 205, 145)
        )
        screen.blit(name_surface, (box_x + padding_x, text_y))
        text_y += name_height

    # 대사 출력
    for line in text_lines:
        text_surface = font.render(line, True, text_color)
        screen.blit(text_surface, (box_x + padding_x, text_y))
        text_y += line_height
