"""배경음악 재생기.

assets/bgm/ 안의 곡을 장면·방에 맞춰 틀어 준다.
- 같은 곡이 이미 흐르고 있으면 아무것도 하지 않으므로 매 프레임 불러도 된다.
- 사운드 장치가 없거나 파일이 없으면 조용히 넘어간다. 게임은 그대로 돌아간다.
"""
from __future__ import annotations

from pathlib import Path

import pygame

# [AI: Claude] 시작 - 김병준: BGM 트랙 매핑 및 MusicPlayer 재생기 구현
BASE_DIR = Path(__file__).resolve().parent
BGM_DIR = BASE_DIR / "assets" / "bgm"

DEFAULT_VOLUME = 0.55     # 0.0 ~ 1.0
FADE_IN_MS = 1200         # 곡이 바뀔 때 서서히 올라오는 시간


# ------------------------------------------------------------------------------
# 곡 목록 — 파일 이름만 바꾸면 다른 곡으로 교체된다.
# ------------------------------------------------------------------------------
TRACKS: dict[str, str] = {
    "title": "Bell_in_the_Fog_Loop.ogg",          # 타이틀 — 안개 낀 저음
    "snow_prologue": "Dark_Ambient_3.ogg",        # 프롤로그 설산·설원 — 바람 같은 공기감
    "prologue": "Bell_in_the_Fog_Loop.ogg",       # 프롤로그 집무실·성채 도착
    "blizzard": "Dark_Ambient_3.ogg",             # 실외 폭설
    "castle": "Violet_Confession_Loop.ogg",       # 로비·대연회장·객실 복도 (본편 탐색)
    "living": "Merry_Oak_Loop.ogg",               # 주방·하인 숙소·객실 (사람이 지내던 곳)
    "study": "Dark_Ambient_1.ogg",                # 집무실·비밀 서재
    "basement": "Dark_Ambient_2.ogg",             # 비밀 지하실 — 가장 낮고 무겁게
    "puzzle": "anxiety.ogg",                      # 초지능 추론 / 추리 연결
}

# 방마다 어떤 곡을 쓸지. 여기 없는 방은 DEFAULT_ROOM_TRACK 을 쓴다.
ROOM_TRACKS: dict[str, str] = {
    "garden_gate": "blizzard",
    "lobby_a": "castle",
    "lobby_b": "castle",
    "lobby_c": "castle",
    "hall_w": "castle",
    "hall_c": "castle",
    "hall_e1": "castle",
    "hall_e2": "castle",
    "guest_c1": "castle",
    "guest_c2": "castle",
    "guest_c3": "castle",
    "guest_room_blue": "living",
    "guest_room_green": "living",
    "guest_room_red": "living",
    "kitchen": "living",
    "servants": "living",
    "office_a": "study",
    "office_b": "study",
    "basement": "basement",
}
DEFAULT_ROOM_TRACK = "castle"


class MusicPlayer:
    def __init__(
        self,
        volume: float = DEFAULT_VOLUME,
        bgm_dir: Path = BGM_DIR,
        fade_in_ms: int = FADE_IN_MS,
    ) -> None:
        self.bgm_dir = Path(bgm_dir)
        self.fade_in_ms = fade_in_ms
        self._volume = max(0.0, min(1.0, float(volume)))
        self._current: str | None = None
        self._current_file: str | None = None
        self.ready = False

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=1024)
            pygame.mixer.music.set_volume(self._volume)
            self.ready = True
        except pygame.error:
            # 소리 장치가 없는 PC에서도 게임은 그냥 돌아가야 한다.
            self.ready = False

    # --------------------------------------------------------------------------
    @property
    def current_track(self) -> str | None:
        return self._current

    def play(self, track_key: str, restart: bool = False) -> None:
        """장면에 맞는 곡을 튼다. 이미 같은 곡이면 그냥 돌아간다."""
        if not self.ready:
            return
        if track_key == self._current and not restart:
            return

        filename = TRACKS.get(track_key)
        if filename is None:
            return
        if filename == self._current_file and not restart:
            # 장면은 바뀌었지만 같은 곡이면 끊지 않고 그대로 이어서 튼다.
            self._current = track_key
            return

        path = self.bgm_dir / filename
        if not path.exists():
            # 파일이 없으면 다음에 또 찾지 않도록 기록만 해 둔다.
            self._current = track_key
            return

        try:
            pygame.mixer.music.load(str(path))
            pygame.mixer.music.set_volume(self._volume)
            pygame.mixer.music.play(loops=-1, fade_ms=self.fade_in_ms)
            self._current = track_key
            self._current_file = filename
        except pygame.error:
            self.ready = False

    def play_for_room(self, room_id: str | None) -> None:
        if room_id is None:
            return
        self.play(ROOM_TRACKS.get(room_id, DEFAULT_ROOM_TRACK))

    def set_volume(self, volume: float) -> None:
        volume = max(0.0, min(1.0, float(volume)))
        if abs(volume - self._volume) < 0.001:
            return
        self._volume = volume
        if self.ready:
            try:
                pygame.mixer.music.set_volume(volume)
            except pygame.error:
                self.ready = False

    def stop(self) -> None:
        if not self.ready:
            return
        try:
            pygame.mixer.music.stop()
        except pygame.error:
            pass
        self._current = None
        self._current_file = None
# [AI] 끝
