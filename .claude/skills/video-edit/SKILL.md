---
name: video-edit
description: clips/ 의 클립을 edit.json 대로 이어 붙이고 자막·내레이션·음악을 넣어 쇼츠 mp4 로 렌더하고 검수한다. 편집, 컷, 자막, BGM, 세로 버전, 다시 렌더 요청 시 사용.
allowed-tools: Read, Write, Edit, Bash(python -m yt_pipeline video *), Bash(python -m yt_pipeline qa *), Bash(python -m yt_pipeline status*), Bash(ffprobe *), Bash(ffmpeg *)
---

# 영상 편집

1. `ffprobe` 로 `clips/` 의 모든 클립 규격(해상도·fps·길이·코덱·오디오 유무)을 표로 보고한다.
2. **video-producer**: `python -m yt_pipeline video shot-frames --run <id>` 로 샷별 중간 프레임을 뽑아 직접 보고, crop_x·전환(cut/fadein) 제안을 `edit.draft.json` 의 `_producer_notes` 에 남긴다(값은 제안만, 바로 적용하지 않는다).
3. `edit.json` 을 작성하고 승인을 받는다 (`runs/<id>/07_video/edit.draft.json` 에서 시작 — video-producer 의 `_producer_notes` 제안 포함). `04_style_brief.json` 이 있으면 초안에 `_style_brief_note`(코드가 계산한 유행 평균 컷 길이 대비 이 초안의 평균 컷 길이 비교)가 같이 들어 있다 — 이건 참고 숫자일 뿐이고, 장면을 쪼갤지 합칠지는 컷 리듬 최종 판단이라 사람 몫이다(AGENTS.md "사람이 정할 것"). `_producer_notes`·`_style_brief_note` 둘 다 사람에게 보여주고 반영 여부를 물은 뒤 edit.json 에 반영한다. 에이전트가 임의로 컷을 쪼개 넣거나 크롭 값을 확정하지 않는다.
4. 720p 프리뷰를 먼저 렌더한다: `python -m yt_pipeline video render --run <id>`
5. 검수(qa-reviewer) PASS + 사용자 승인 후 최종 렌더: `--final` → `output/final_vN.mp4`
6. 원본 `clips/` 는 수정하지 않는다. 결과는 버전을 올려 저장한다(코드가 자동으로 _v2, _v3).
7. **(선택) 프리미어 프로에서 직접 세부 편집하고 싶으면**: `edit.json` 이 있는 상태에서 `python -m yt_pipeline video export-premiere --run <id>` 실행 → `output/premiere_vN.zip` 생성. 이 zip 에는 타임라인에 쓰인 클립·오디오·project.xml(FCP7 XML)·안내문(README.txt)이 들어 있다. 사용자에게 `SendUserFile` 로 전달하고, "실제 Premiere 에서 열어 본 적은 없어서(이 환경엔 Premiere 가 없음) 클립이 빨간색으로 뜨면 Link Media 로 압축 푼 폴더를 가리키면 된다"고 알린다. crop_x 는 Basic Motion Scale/Center 로 근사만 되므로 Effect Controls 에서 미세 조정은 사람 몫.

## edit.json (편집의 유일한 기준)

```json
{
  "plan_id": "yt-…",
  "output": {"size": "1080x1920", "fps": 30},
  "timeline": [
    {"clip": "clips/shot_01.mp4", "in": 0.0, "out": 3.5, "crop_x": 0.5, "transition": "cut", "speed": 1.0},
    {"clip": "clips/shot_02.mp4", "in": 0.8, "out": 5.0, "crop_x": 0.3, "transition": "fadein", "speed": 1.3}
  ],
  "captions": "runs/<id>/07_video/subs.ass",
  "voice": "runs/<id>/07_video/voice.wav",
  "clip_audio": 0.0,
  "bgm": {"file": "audio/bgm.mp3", "volume": 0.25, "fade_out": 1.0, "duck": true}
}
```
- `in`/`out`: 초 단위(타임코드), 원본 클립 기준(배속 적용 전). "중간쯤" 같은 말 대신 `shot_03 의 1.2~4.0초` 처럼 정한다.
- `crop_x`: 가로 클립을 세로로 자를 때 가로 위치(0=왼쪽, 0.5=가운데, 1=오른쪽). 인물·캐릭터가 중앙에 오게 샷마다 정한다.
- `transition`: `cut` 또는 `fadein`(0.25초).
- `speed`: 샷별 배속(0.5~2.0, 기본 1.0). FFmpeg `atempo` 가 음정을 유지한 채 소리 속도까지 같이 바꿔 주는 단일 필터 범위라 이 밖은 막아 둔다. 화면에 나온 길이는 `(out−in)/speed`.
- `clip_audio`: 게임 원래 소리 볼륨(0~1). 모든 클립에 오디오가 있어야 적용.
- 타임라인 합계(Σ(out−in)/speed)는 `timing.json` 의 total 과 ±0.5초 안이어야 한다(`video check` 가 확인).
- BGM 은 `CREDITS.txt` 에 파일명·곡명·작곡가·라이선스가 있어야 렌더된다.

## 수정은 값 하나씩

| 요청 예 | 바꿀 곳 |
|---|---|
| "shot_02 시작을 0.5초 늦춰줘" | timeline[1].in (+0.5) 과 out (+0.5, 길이 유지) |
| "shot_02 배속 1.3배로" | timeline[1].speed (1.0 → 1.3) |
| "shot_03 컷 길이 2.5초로 줄여줘" | timeline[2].out−in 이 2.5초가 되게 in/out 조정 (speed 는 그대로) |
| "자막 위치만 60px 위로" | config/pipeline.json `video.subtitle.margin_v` +60 → `video timing` 다시 |
| "이 문장 앞에 쉼 넣어줘" | script.json 해당 줄 `pause` → `video timing` → 타임라인 길이 재조정 |
| "내레이션 단어가 빠졌어" | 그 문장 voice wav 만 다시 만들기 → `video timing` |
| "BGM 줄여줘" | bgm.volume (0.25 → 0.18) |
| "세로로 다시, 인물 중앙" | 샷마다 crop_x 정하고 샷별 프레임을 한 장씩 보여 준 뒤 승인받고 렌더 |

프리미어 프로에서 직접 컷마다 속도를 눈으로 보며 조정하고 싶으면(아래 7번), `edit.json` 의 `speed` 는 XML 에 반영되지 않는다 — 내보낸 README 에 클립별 "몇 %로 맞출지" 숫자가 적혀 있으니 Premiere 의 클립 우클릭 → Speed/Duration 에 그 값을 직접 입력한다.

`timing.json` 은 자동 생성 파일이라 직접 고치지 않는다.

## 검수 (렌더 결과를 Claude 가 직접 확인)

```
프리뷰 렌더 720p → ffprobe 규격 → 프레임 추출 → silencedetect·blackdetect → qa-reviewer PASS/FAIL
```
`python -m yt_pipeline qa --run <id> --file runs/<id>/07_video/output/preview_v1.mp4`
FAIL 이면 edit.json 을 고쳐 `_v2` 로 다시 렌더하고 재검수한다.

## 프롬프트 템플릿

- **컷 편집** (클립을 처음 모았을 때): "clips/ 의 모든 클립을 ffprobe 로 점검해 표로 보여줘. 정지 구간과 깨진 프레임을 찾아 잘라낼 구간을 edit.json 으로 제안해줘. 렌더는 하지 마."
- **자막** (내레이션이 있을 때): "script.json 의 대사를 timing 에 맞춰 자막으로 만들어줘. 한 줄 16자 이내, 최대 2줄. 하단 중앙에 넣고 3초와 10초 지점 프레임을 뽑아 가독성을 확인해줘."
- **세로 버전**: "output/final_v1.mp4 를 1080×1920 으로 다시 만들어줘. 인물이 중앙에 오도록 샷마다 crop_x 를 정하고, 샷별 프레임을 한 장씩 보여준 뒤 승인받고 렌더해줘."
- **배속 조절**: "shot_02 를 1.3배속으로 올려줘" / "컷 리듬 초안은 자동으로 만들되, 최종 배속·컷 길이는 내가 샷별로 하나씩 정할게 — 프리뷰 먼저 보여줘."
