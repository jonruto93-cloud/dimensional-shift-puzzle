from __future__ import annotations

import pygame

from super_intellect_puzzle import (
    ClueFragment,
    FPS,
    HEIGHT,
    HypothesisSlotSpec,
    ScanTarget,
    SuperIntellectResult,
    SuperIntellectScene,
    SuperIntellectSpec,
    WIDTH,
)


# ==============================================================================
# [단독 테스트용 샘플 데이터] - 삭제해도 기존 게임에 영향 없음
# ==============================================================================
# [AI: Gemini] 시작 - 홍준서: 초지능 추론 퍼즐 단독 테스트 러너 및 샘플 스펙 구성
SAMPLE_SCAN_EVIDENCE = SuperIntellectSpec(
    puzzle_id="scan_evidence_poison",
    title="초지능 분석 : 서재의 독극물 사건",
    subtitle="1단계에서 흔적을 스캔해 단서를 모은 뒤, 2단계에서 가설 슬롯과 인과(A → B)를 연결하세요.",
    purpose="evidence",
    max_attempts=3,
    reward_clue_id="clue_cyanide_evidence",
    reward_clue_title="청산계 독극물 입증 보고서",
    scan_targets=(
        ScanTarget(
            target_id="t_uv_vial",
            pos=(0.24, 0.34),
            radius=0.09,
            required_filter=1,
            hint_label="미세 시약 잔류물",
            fragment=ClueFragment(
                fragment_id="frag_vial",
                label="청색 시약 파편",
                category="물적 단서",
                detail="책상 밑에서 포착된 청색 유리 파편. 서고의 독극물 병과 성분이 같다.",
            ),
        ),
        ScanTarget(
            target_id="t_echo_glass",
            pos=(0.70, 0.32),
            radius=0.09,
            required_filter=2,
            hint_label="유리 파열 잔향",
            fragment=ClueFragment(
                fragment_id="frag_echo",
                label="자정 유리 파열음",
                category="음향 기록",
                detail="자정 직전 서재 내부에서 약병이 깨진 미세 진동 잔향.",
            ),
        ),
        ScanTarget(
            target_id="t_cipher_ledger",
            pos=(0.48, 0.72),
            radius=0.09,
            required_filter=3,
            hint_label="지워진 잉크 암호",
            fragment=ClueFragment(
                fragment_id="frag_ledger",
                label="서고 반출 말소 기록",
                category="암호 기록",
                detail="범인이 서고에서 청색 시약을 빼낸 날짜가 지워진 장부 흔적.",
            ),
        ),
        ScanTarget(
            target_id="t_decoy_button",
            pos=(0.82, 0.75),
            radius=0.08,
            required_filter=1,
            hint_label="먼지 묻은 단추",
            fragment=ClueFragment(
                fragment_id="frag_button",
                label="오래된 외투 단추",
                category="참고 정보 (함정)",
                detail="수개월 전 떨어진 낡은 단추로, 이번 독극물 사건과는 무관하다.",
                is_decoy=True,
            ),
        ),
    ),
    slots=(
        HypothesisSlotSpec(
            slot_id="slot_cause",
            title="1. 준비 / 원인",
            role_hint="독극물 확보 경로",
            expected_fragment_id="frag_ledger",
        ),
        HypothesisSlotSpec(
            slot_id="slot_action",
            title="2. 실행 / 현장",
            role_hint="범행 순간의 물리 흔적",
            expected_fragment_id="frag_vial",
        ),
        HypothesisSlotSpec(
            slot_id="slot_result",
            title="3. 시간 / 결과",
            role_hint="범행 시각 특정",
            expected_fragment_id="frag_echo",
        ),
    ),
    expected_links=(
        ("slot_cause", "slot_action"),
        ("slot_action", "slot_result"),
    ),
)


SAMPLE_SCAN_SECRET_ROOM = SuperIntellectSpec(
    puzzle_id="scan_secret_study",
    title="초지능 분석 : 비밀 서재 잠금 해제",
    subtitle="숨겨진 문양과 장치 잔향을 찾아 비밀의 방 개방 가설을 완성하세요.",
    purpose="secret_room",
    max_attempts=3,
    reward_clue_id="clue_secret_mechanism",
    reward_clue_title="비밀 서재 장치 구조도",
    unlocks_door_id="door_secret_study",
    unlocks_door_label="비밀 서재 문",
    scan_targets=(
        ScanTarget(
            target_id="s_cipher_wolf",
            pos=(0.22, 0.28),
            radius=0.09,
            required_filter=3,
            hint_label="벽면 늑대 문양",
            fragment=ClueFragment(
                fragment_id="frag_wolf",
                label="늑대 시선 문양",
                category="암호 문양",
                detail="벽난로 위 늑대 조각의 시선이 두 번째 촛대를 정확히 가리킨다.",
            ),
        ),
        ScanTarget(
            target_id="s_uv_wax",
            pos=(0.56, 0.36),
            radius=0.09,
            required_filter=1,
            hint_label="기름칠 마모 흔적",
            fragment=ClueFragment(
                fragment_id="frag_candle",
                label="회전형 2번 촛대",
                category="장치 단서",
                detail="촛대 받침에 반복 회전으로 생긴 금속 마모와 윤활유가 남아 있다.",
            ),
        ),
        ScanTarget(
            target_id="s_echo_stone",
            pos=(0.74, 0.70),
            radius=0.09,
            required_filter=2,
            hint_label="벽체 빈 공간 공명",
            fragment=ClueFragment(
                fragment_id="frag_door_gear",
                label="책장 뒤 톱니 문",
                category="진동 공명",
                detail="촛대를 돌리면 책장 뒤쪽 톱니 걸쇠가 풀리며 비밀 통로가 열린다.",
            ),
        ),
        ScanTarget(
            target_id="s_decoy_draft",
            pos=(0.26, 0.74),
            radius=0.08,
            required_filter=2,
            hint_label="창문 바람 소리",
            fragment=ClueFragment(
                fragment_id="frag_wind",
                label="창틀 틈새 외풍",
                category="참고 정보 (함정)",
                detail="단순한 눈보라 바람 진동으로, 비밀 장치와 무관하다.",
                is_decoy=True,
            ),
        ),
    ),
    slots=(
        HypothesisSlotSpec(
            slot_id="slot_trigger_clue",
            title="1. 지시 표식",
            role_hint="장치를 가리키는 단서",
            expected_fragment_id="frag_wolf",
        ),
        HypothesisSlotSpec(
            slot_id="slot_mechanism",
            title="2. 작동 레버",
            role_hint="물리적 조작 대상",
            expected_fragment_id="frag_candle",
        ),
        HypothesisSlotSpec(
            slot_id="slot_unlock",
            title="3. 개방 결과",
            role_hint="연동되는 비밀 문",
            expected_fragment_id="frag_door_gear",
        ),
    ),
    expected_links=(
        ("slot_trigger_clue", "slot_mechanism"),
        ("slot_mechanism", "slot_unlock"),
    ),
)


def _draw_mock_backdrop(screen: pygame.Surface) -> None:
    """오버레이 모드 미리보기용 가벼운 임시 배경."""
    screen.fill((28, 34, 48))
    floor_y = int(HEIGHT * 0.72)
    pygame.draw.line(screen, (130, 140, 165), (0, floor_y), (WIDTH, floor_y), 3)
    pygame.draw.rect(screen, (215, 220, 235), (960, floor_y - 124, 72, 124))
    pygame.draw.rect(screen, (60, 180, 120), (420, floor_y - 44, 44, 44))


def main() -> None:
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("초지능 스캔 + 가설 인과 추론 단독 테스트")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("malgungothic", 18)

    samples = [SAMPLE_SCAN_EVIDENCE, SAMPLE_SCAN_SECRET_ROOM]
    sample_idx = 0
    overlay_mode = False
    last_result: SuperIntellectResult | None = None

    scene = SuperIntellectScene(samples[sample_idx], font=font, overlay=overlay_mode)

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                continue

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_F1:
                    sample_idx = 0
                    scene.set_spec(samples[sample_idx], overlay=overlay_mode)
                    continue
                if event.key == pygame.K_F2:
                    sample_idx = 1
                    scene.set_spec(samples[sample_idx], overlay=overlay_mode)
                    continue
                if event.key == pygame.K_F3:
                    overlay_mode = not overlay_mode
                    scene.is_overlay = overlay_mode
                    continue

            result = scene.handle_event(event)
            if result is not None:
                last_result = result
                print("[단독 테스트 결과]", result)
                if result.solved:
                    sample_idx = (sample_idx + 1) % len(samples)
                    scene.set_spec(samples[sample_idx], overlay=overlay_mode)
                else:
                    running = False

        scene.update(dt)
        if overlay_mode:
            _draw_mock_backdrop(screen)
        scene.draw(screen)

        status_text = (
            f"[F1: 증거 도출 | F2: 비밀의 방 | F3: 오버레이({'ON' if overlay_mode else 'OFF'})]  "
            f"최근 반환: {last_result.puzzle_id if last_result else '없음'}"
        )
        screen.blit(font.render(status_text, True, (165, 200, 238)), (52, HEIGHT - 24))
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
# [AI] 끝
