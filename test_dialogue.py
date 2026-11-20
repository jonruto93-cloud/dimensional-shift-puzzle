
import pygame

from UI.dialogue import UITheme, draw_speech_box

def main():
    pygame.init()

    screen = pygame.display.set_mode((1280, 720))
    pygame.display.set_caption("Dialogue UI Test")

    clock = pygame.time.Clock()
    font = pygame.font.SysFont("malgungothic", 22)

    theme = UITheme()

    # 테스트용 캐릭터 위치
    character_rect = pygame.Rect(550, 430, 100, 120)

    running = True

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        screen.fill((35, 35, 45))

        # 테스트용 캐릭터
        pygame.draw.rect(
            screen,
            (100, 160, 210),
            character_rect
        )

        # NPC 대화창
        draw_speech_box(
            screen=screen,
            font=font,
            message="이 성에서 일어난 사건에는 뭔가 이상한 점이 있어.",
            anchor_rect=character_rect,
            bg_color=theme.prop_bubble_bg,
            border_color=theme.prop_bubble_border,
            text_color=theme.text_color,
            speaker="수상한 하녀"
        )

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    main()
