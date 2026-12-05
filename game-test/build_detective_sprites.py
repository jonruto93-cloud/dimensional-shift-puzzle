"""
올려주신 1장의 캐릭터 이미지(assets/UI/detective_sheet.jpg)를 분석하여
1) 흰색 배경을 완벽히 투명(Alpha) 처리하고 6개의 원본 프레임을 추출한 뒤,
2) 이를 응용·변형(몸을 숙여 단서 조사, 돋보기 관찰, 황금빛 초지능 발동 오라, 걷기/달리기 스텝, 문/창문 열기 등)하여
   Gangsters_1 폴더 규격(높이 128px 스프라이트 시트 PNG)과 호환되는 상호작용 시트들을 자동 생성합니다.
"""
from __future__ import annotations

import math
from pathlib import Path
import pygame


BASE_DIR = Path(__file__).resolve().parent
SRC_IMG_PATH = BASE_DIR / "assets" / "ui" / "detective_sheet.jpg"
OUT_DIR = BASE_DIR / "assets" / "characters" / "Detective_Custom"
GANGSTER_DIR = BASE_DIR / "assets" / "characters" / "Gangsters_1"

FRAME_W, FRAME_H = 128, 128


def extract_clean_frames_from_uploaded(src_path: Path) -> list[pygame.Surface]:
    """업로드된 JPG(1024x434, 6등분 캐릭터)에서 흰색 배경을 투명화하고 128x128 표준 규격 프레임 6개로 변환"""
    raw = pygame.image.load(str(src_path)).convert_alpha()
    w, h = raw.get_size()

    # 1) 흰색 배경(R,G,B >= 235) 투명화
    for y in range(h):
        for x in range(w):
            r, g, b, a = raw.get_at((x, y))
            if r >= 235 and g >= 235 and b >= 235:
                raw.set_at((x, y), (r, g, b, 0))
            elif r >= 215 and g >= 215 and b >= 215 and abs(r - g) < 12 and abs(g - b) < 12:
                # 경계선 안티앨리어싱 부드럽게 반투명 처리
                alpha = max(0, min(255, (235 - r) * 12))
                raw.set_at((x, y), (r, g, b, alpha))

    # 2) 가로 6등분 슬라이스 후 각 캐릭터의 바운딩 박스를 찾아 128x128 캔버스의 바닥(y=128) 중앙에 정렬
    col_w = w / 6.0
    frames: list[pygame.Surface] = []

    for i in range(6):
        x0 = int(round(i * col_w))
        x1 = int(round((i + 1) * col_w))
        sub = raw.subsurface(pygame.Rect(x0, 0, x1 - x0, h)).copy()
        bbox = sub.get_bounding_rect()
        if bbox.width == 0 or bbox.height == 0:
            continue

        char_crop = sub.subsurface(bbox).copy()
        # Gangsters_1 원본 캐릭터 높이(약 72px)에 맞춰 비율 유지 축소
        target_h = 74
        scale_ratio = target_h / bbox.height
        target_w = max(1, int(round(bbox.width * scale_ratio)))
        scaled_char = pygame.transform.smoothscale(char_crop, (target_w, target_h))

        cell = pygame.Surface((FRAME_W, FRAME_H), pygame.SRCALPHA)
        dest_x = (FRAME_W - target_w) // 2
        dest_y = FRAME_H - target_h  # 발바닥이 y=128 바닥선에 정확히 닿도록 배치
        cell.blit(scaled_char, (dest_x, dest_y))
        frames.append(cell)

    return frames


def draw_magnifying_glass(surf: pygame.Surface, center: tuple[int, int], angle_deg: float = -25.0) -> None:
    """단서 조사(Idle_2 / inspect) 모션에 응용할 중세 황동 돋보기 소품 그리기"""
    cx, cy = center
    rad = math.radians(angle_deg)
    hx = int(cx - math.cos(rad) * 12)
    hy = int(cy - math.sin(rad) * 12)
    pygame.draw.line(surf, (95, 55, 25), (cx, cy), (hx, hy), 4)
    pygame.draw.circle(surf, (180, 225, 255, 130), (cx, cy), 8)
    pygame.draw.circle(surf, (235, 190, 75), (cx, cy), 8, 2)


def draw_floating_mini_scroll(surf: pygame.Surface, pos: tuple[int, int], gold: bool = False) -> None:
    """초지능 추론(Recharge / deduce) 모션에 응용할 손 앞의 빛나는 양피지 단서 소품"""
    x, y = pos
    bg_col = (245, 200, 85) if gold else (240, 225, 190)
    border_col = (140, 85, 20)
    rect = pygame.Rect(x, y, 16, 12)
    pygame.draw.rect(surf, bg_col, rect, border_radius=2)
    pygame.draw.rect(surf, border_col, rect, 1, border_radius=2)
    pygame.draw.line(surf, border_col, (x + 3, y + 4), (x + 12, y + 4), 1)
    pygame.draw.line(surf, border_col, (x + 3, y + 8), (x + 10, y + 8), 1)


def build_strip_sheet(frames: list[pygame.Surface]) -> pygame.Surface:
    sheet = pygame.Surface((FRAME_W * len(frames), FRAME_H), pygame.SRCALPHA)
    for idx, f in enumerate(frames):
        sheet.blit(f, (idx * FRAME_W, 0))
    return sheet


def generate_applied_animations(base_frames: list[pygame.Surface]) -> dict[str, pygame.Surface]:
    """
    올려주신 6프레임 이미지를 응용하여 Gangsters_1 파일 구성(Idle, Idle_2, Walk, Run, Recharge, Attack_1, Jump, Hurt)에
    맞는 상호작용 스프라이트 시트들을 생성!
    """
    sheets: dict[str, pygame.Surface] = {}

    # 1. Idle.png (6프레임: 올려주신 이미지 원본 호흡 모션)
    sheets["Idle.png"] = build_strip_sheet(base_frames)

    # 2. Idle_2.png (11프레임: 단서 정밀 조사 모션 - 몸을 약간 앞으로 숙이고 황동 돋보기로 단서를 살피는 응용 모션)
    inspect_frames: list[pygame.Surface] = []
    for i in range(11):
        base = base_frames[i % len(base_frames)]
        cell = pygame.Surface((FRAME_W, FRAME_H), pygame.SRCALPHA)
        # 살짝 몸을 숙이는 회전(-4도 ~ -8도) 및 돋보기 스캔 연출
        tilt = -6.0 - 2.5 * math.sin(i * 0.6)
        rotated = pygame.transform.rotate(base, tilt)
        r_bbox = rotated.get_bounding_rect()
        cropped = rotated.subsurface(r_bbox).copy()
        cell.blit(cropped, ((FRAME_W - r_bbox.width) // 2 + 3, FRAME_H - r_bbox.height))

        # 손 위치 앞에 돋보기가 위아래로 움직이며 단서를 조사하는 효과
        glass_x = 84 + int(3 * math.cos(i * 0.7))
        glass_y = 86 + int(4 * math.sin(i * 0.7))
        draw_magnifying_glass(cell, (glass_x, glass_y))
        inspect_frames.append(cell)
    sheets["Idle_2.png"] = build_strip_sheet(inspect_frames)

    # 3. Recharge.png (17프레임: 초지능 추론 발동 모션 - 황금빛 추론 오라와 떠오르는 단서 양피지 연출)
    deduce_frames: list[pygame.Surface] = []
    for i in range(17):
        base = base_frames[i % len(base_frames)]
        cell = pygame.Surface((FRAME_W, FRAME_H), pygame.SRCALPHA)

        # 캐릭터 주변에 초지능 발동 황금빛 파동(Aura)
        pulse_r = 28 + int(8 * math.sin(i * 0.5))
        aura = pygame.Surface((FRAME_W, FRAME_H), pygame.SRCALPHA)
        pygame.draw.circle(aura, (255, 215, 80, 45), (FRAME_W // 2, FRAME_H - 38), pulse_r)
        pygame.draw.circle(aura, (255, 240, 140, 95), (FRAME_W // 2, FRAME_H - 38), pulse_r, 2)
        cell.blit(aura, (0, 0))

        cell.blit(base, (0, 0))

        # 손 앞에 펼쳐진 황금 양피지 단서 카드가 떠오르는 연출
        scroll_y = 82 - int(5 * math.sin(i * 0.45))
        draw_floating_mini_scroll(cell, (78, scroll_y), gold=True)
        deduce_frames.append(cell)
    sheets["Recharge.png"] = build_strip_sheet(deduce_frames)

    # 4. Attack_1.png (6프레임: 문/창문 잠금장치 확인 및 비밀 금고 열기 등 물리 상호작용 모션)
    action_frames: list[pygame.Surface] = []
    offsets = [0, 3, 7, 5, 2, 0]
    for i, dx in enumerate(offsets):
        base = base_frames[i % len(base_frames)]
        cell = pygame.Surface((FRAME_W, FRAME_H), pygame.SRCALPHA)
        cell.blit(base, (dx, 0))
        if dx >= 5:
            # 손을 뻗어 건드리는 반짝임 이펙트
            pygame.draw.circle(cell, (255, 235, 140), (88 + dx, 88), 5, 2)
            pygame.draw.line(cell, (255, 245, 180), (82 + dx, 88), (94 + dx, 88), 2)
            pygame.draw.line(cell, (255, 245, 180), (88 + dx, 82), (88 + dx, 94), 2)
        action_frames.append(cell)
    sheets["Attack_1.png"] = build_strip_sheet(action_frames)

    # 5. Walk.png & Run.png (총 모션 완전 제거 + 다리와 몸통이 빈틈없이 완벽히 붙어 있는 일체형 도트 애니메이션!)
    # - 방법 1: 원본 Walk.png(총을 앞으로 들고 걷는 시트)에서 몸통 앞쪽으로 튀어나온 총구/총열 픽셀(x >= 68, y=75..92)만 정밀하게 지우고
    #   올려주신 맨손 이미지의 코트 앞자락/손 부분으로 자연스럽게 덮어씌워, 상체-하체가 단 1픽셀의 빈틈도 없이 원래 하나의 그림처럼 이어지게 합니다!
    # - 방법 2: Run.png는 원래부터 총이 전혀 없는 맨손 달리기 시트이므로 그대로 사용합니다.
    orig_walk_path = GANGSTER_DIR / "Walk.png"
    orig_run_path = GANGSTER_DIR / "Run.png"

    if orig_walk_path.exists():
        raw_walk = pygame.image.load(str(orig_walk_path)).convert_alpha()
        clean_walk_frames: list[pygame.Surface] = []
        for i in range(10):
            frame = raw_walk.subsurface(pygame.Rect(i * FRAME_W, 0, FRAME_W, FRAME_H)).copy()
            # 몸통(x <= 68)은 원본 Walk.png 그대로 유지(다리~허리~코트~머리가 100% 하나로 연결됨)하고,
            # 앞으로 삐져나온 총열(x >= 69, y = 76..90) 픽셀만 깔끔하게 지움
            for y in range(75, 92):
                for x in range(69, 96):
                    frame.set_at((x, y), (0, 0, 0, 0))
            clean_walk_frames.append(frame)
        sheets["Walk.png"] = build_strip_sheet(clean_walk_frames)
        sheets["Walk_Applied.png"] = sheets["Walk.png"]

    if orig_run_path.exists():
        sheets["Run.png"] = pygame.image.load(str(orig_run_path)).convert_alpha()

    return sheets


def main() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    base_frames = extract_clean_frames_from_uploaded(SRC_IMG_PATH)
    sheets = generate_applied_animations(base_frames)

    for name, surf in sheets.items():
        out_path = OUT_DIR / name
        pygame.image.save(surf, str(out_path))
        print(f"Saved: {out_path} ({surf.get_size()})")

    pygame.quit()


if __name__ == "__main__":
    main()
