# dimensional-shift-puzzle

## 1. 다른 컴퓨터에서 프로젝트 불러오기 & 개발 환경 세팅

터미널(PowerShell 또는 명령 프롬프트)에서 아래 명령어를 순서대로 실행하세요:

```bash
# 1) 저장소 복제 및 폴더 이동
git clone https://github.com/jonruto93-cloud/dimensional-shift-puzzle.git
cd dimensional-shift-puzzle

# 2) 작업 브랜치로 전환
git checkout test/my-experiment

# 3) 필수 파이썬 패키지 설치 (pygame-ce)
pip install -r requirements.txt
```

## 2. 실행 방법

VS Code 또는 에디터에서 `MainStory_game.py`를 열고 실행하거나, 터미널에서 아래 명령어를 실행하세요:

```bash
python MainStory_game.py
```

- `castle_map_data.py`는 성채 맵 데이터와 에셋을 제공하는 모듈입니다.
- `build_detective_sprites.py`는 캐릭터 스프라이트 시트를 생성하는 도구입니다.
