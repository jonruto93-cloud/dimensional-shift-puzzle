import sys
import pygame

# 1. 파이게임 초기화
pygame.init()

# 2. 게임 화면 크기 설정 (가로 800픽셀, 세로 600픽셀)
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 600
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))

# 3. 창 제목 설정
pygame.display.set_caption("Pygame Test Window")

# 4. 게임 루프 (창이 꺼지지 않고 유지되도록 하는 핵심 반복문)
running = True
while running:
  # 이벤트 처리 (키보드 입력, 마우스 클릭, 창 닫기 등)
  for event in pygame.event.get():
    # 사용자가 창의 'X' 버튼을 눌러서 닫으려고 할 때
    if event.type == pygame.QUIT:
      running = False

  # 화면 배경색 채우기 (RGB 색상: 여기서는 깔끔한 회색빛 배경)
  screen.fill((30, 30, 40))

  # 화면을 새로고침하여 바뀐 내용을 눈에 보이게 렌더링
  pygame.display.flip()

# 5. 게임 종료 처리
pygame.quit()
sys.exit()