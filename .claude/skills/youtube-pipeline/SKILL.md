---
name: youtube-pipeline
description: 유튜브 게임 쇼츠를 수집, 정규화, 점수화, 분석, 기획안(썸네일 포함), 검증, 영상 생성, 성과 기록 8단계로 만든다. "트렌드 보고 쇼츠 기획해줘", "로블록스 쇼츠 하나 만들어줘", "파이프라인 돌려줘", "업로드한 영상 성과 기록해줘" 요청에 사용.
allowed-tools: Read, Write, Edit, Bash(python -m yt_pipeline *), Bash(python -m pytest *), Bash(ffprobe *), Bash(ffmpeg *), Task
---

# YouTube 쇼츠 에이전트 파이프라인

규칙은 `AGENTS.md`. 모든 명령은 저장소 루트에서 `python -m yt_pipeline …`. 결과는 JSON 으로 나온다(`ok:false` 면 error 를 읽고 고친다).
어디까지 했는지 모르면 `python -m yt_pipeline status` 부터.

## 단계와 멈춤 지점

| # | 단계 | 누가 | 명령 / 에이전트 | 산출물 | 멈춤(사람 승인) |
|---|---|---|---|---|---|
| 1 | 트렌드 수집 | 코드 | `data --source api` | 01_raw | API 쿼터 사용 전 (search 1회=100 units) |
| 2 | 정규화 | 코드 | (data 에 포함) | 02_normalized | 별칭 후보 검토 |
| 3 | 점수화 | 코드 | (data 에 포함) | 03_scores | |
| 4 | 분석 | 코드 + trend-analyst | (data 에 포함) → 에이전트 | 04_evidence, 04_analysis | 주제 선택 확인 |
| 4* | 유행 스타일 신호(선택) | 에이전트가 vidIQ로 관찰 → 코드가 저장 | `style --path FILE` | 04_style_signals | 영상당 크레딧 호출 전 몇 건 볼지 승인 |
| 5 | 기획안 | plan-writer | 에이전트 | 05_plan.json/.md | |
| 6 | 검증 | 코드 + plan-validator | `validate` → 에이전트 → `review` | 06_validation | **기획안 승인** |
| 6b | 썸네일 | 코드 + 이미지 생성 API | `thumbnail` | 05_thumbnails/ | API 호출 비용 승인, 썸네일 선택 |
| - | DB 저장 | 코드 | `db export`, `db push` | runs/<id>/db/, Supabase | push 전 |
| 7 | 영상 생성 | script-writer + 코드 + video-producer + qa-reviewer | `video timing/shot-frames/render`, `qa` | 07_video/ | edit.json 승인, 프리뷰 승인, **공개 여부** |
| 8 | 성과 기록 | 코드 + performance-analyst | `perf register/fetch/summary/calibrate` | performance/ | 가중치 적용 |

언제든 지금 뭘 승인해야 하는지 모르겠으면 `python -m yt_pipeline gates`(hitl-gatekeeper 에이전트가 안내) 로 확인한다 — 승인 자체를 대신 하지는 않는다.

## 1~4a. 데이터 (코드)

```bash
python -m yt_pipeline data --source api                    # YouTube Data API (.env 의 YOUTUBE_API_KEY)
python -m yt_pipeline data --source api --keywords "로블록스,99밤"
python -m yt_pipeline data --source file --path data/raw/vidiq_20261119.json   # 다른 도구로 모은 데이터
python -m yt_pipeline data --source sample                 # 연습용 가짜 데이터
```
- 출력의 `run_id` 를 이후 모든 단계에 쓴다.
- **vidIQ MCP 가 연결돼 있으면** (AGENTS.md 규칙 4 — 공식 허용 소스): 수집 범위를 넓히고 싶을 때(타 채널 비교, 다른 게임 확장, 같은 게임 내 더 넓은 키워드 등) `AskUserQuestion` 으로 방향을 먼저 고르게 한다. 고른 방향대로 `vidiq_trending_videos`·`vidiq_outliers`·`vidiq_youtube_search` 를 호출해 결과를 간단형 `{"items":[{video_id,title,channel_id,channel_title,views,likes,comments,duration_sec,published_at,tags,channel_avg_views}]}` 로 `data/raw/` 에 저장한 뒤 `--source file` 로 넣는다(터미널 입력 불필요, 에이전트가 직접 수행). 크레딧이 드는 호출은 먼저 사용자에게 묻는다.
- 정규화 결과의 `alias_candidates` 는 사용자에게 보여 주고, 승인한 것만 `config/alias_dictionary.json` 에 추가한다. 추가했다면 `normalize → score → analyze` 를 다시 실행.

## 4*. 유행 스타일 신호 수집 (선택, vidIQ)

인기 쇼츠의 **컷 템포·자막 스타일·음악 분위기·TTS 톤·썸네일 구성**을 모아서 기획·편집·썸네일에 참고하고 싶을 때 쓴다. YouTube Data API는 조회수 같은 숫자만 주고 이런 스타일 정보는 주지 않으므로, vidIQ 공식 연결 도구로 에이전트가 직접 관찰한다(AGENTS.md 규칙4·9).

1. 먼저 후보 영상을 고른다 — `vidiq_trending_videos(videoFormat:"short", titleQuery:"<주제>")` 또는 `vidiq_outliers(contentType:"short", keyword:"<주제>")` 로 상위 몇 개를 받는다(각 5크레딧).
2. **크레딧 승인**: 몇 건을 자세히 볼지(`config/pipeline.json` → `style_signals.max_videos_per_batch`, 기본 5건) `AskUserQuestion` 으로 먼저 사용자에게 확인한다. 영상 1건당 `vidiq_watch_shortform_content` 10크레딧 — 총 예상 비용을 알려주고 진행 여부를 물은 뒤에만 호출한다(AGENTS.md "사람이 정할 것": 생성 크레딧·API 비용 승인).
3. 승인받은 건수만큼 `vidiq_watch_shortform_content(url)` 호출(`mcpJobId` 를 `vidiq_job_poll` 로 완료까지 기다림) → 장면별 설명에서 컷 길이·장면 수·자막 위치/글씨체·음악 분위기·내레이션 톤을 **패턴으로만** 요약한다(실제 프레임·음성을 가져오지 않는다, 규칙9).
4. 썸네일 스타일은 `vidiq_similar_thumbnails(description 또는 videoId)`·`vidiq_title_thumbnail_wins(summary:"<주제>")` 로 구도·색감·문구 배치 패턴을 모은다(각 5크레딧, 역시 사전 승인).
5. 모은 내용을 `{"style_signals":[{video_ref, evidence_refs, cut_tempo?, caption_style?, music_style?, tts_style?, thumbnail_style?}], "credits_used": N}` 형식으로 `data/raw/style_YYYYMMDD.json` 에 저장하고:
   ```bash
   python -m yt_pipeline style --run <id> --path data/raw/style_YYYYMMDD.json
   ```
   저장되면 `runs/<id>/04_style_signals.json`(원자료) **과** `04_style_brief.json`(코드가 계산한 중앙값·최빈값 요약 — 예: 컷 평균 길이, 가장 흔한 자막 위치)이 같이 생긴다. 각 항목은 `evidence_refs`(예: `vidiq_watch:<video_id>`)를 반드시 달아서, 나중에 plan-writer/script-writer가 "근거 없이 지어낸 스타일"이 아니라 실제로 관찰한 패턴임을 추적할 수 있게 한다.
6. 이 파일들이 있으면 trend-analyst·plan-writer가 읽어 기획·대본·BGM 선택·자막 스타일 제안에 참고한다. 집계 주장("대부분 자막이 하단 중앙")은 `04_style_brief.json`의 값을 그대로 인용하고(`style_brief.<경로>`), 새로 암산하지 않는다. 없어도 파이프라인은 그대로 돌아간다(선택 단계).

## 4b. 분석 → 5. 기획안 → 6. 검증 (에이전트 루프)

1. **trend-analyst** 에이전트에게 run_id 전달 → `04_analysis.json`. `04_style_signals.json` 이 있으면 같이 전달해 템포·자막·음악 패턴도 분석에 반영하게 한다.
   사용자에게 고른 주제·각도 후보를 보여 주고 확인받는다(다른 주제를 원하면 analysis 의 selected_topic_id 만 바꿔 다시).
2. **plan-writer** → `05_plan.json`. 에이전트가 `validate` 의 errors 가 빌 때까지 고친다.
3. **plan-validator** (독립 검토) → `review --file`.
4. `06_validation.json` 의 `next` 를 따른다:
   - `통과` → `05_plan.md` 를 사용자에게 보여 주고 **승인받는다**.
   - `plan-writer 가 오류를 고쳐…` → 2로 (issues 를 그대로 전달). 첫 제출 포함 3회까지.
   - `수정 횟수 초과` → 멈추고 사람에게 판단을 넘긴다.

## 6b. 썸네일 (기획안 에이전트의 이미지 생성 도구)

1. 기획안이 validated 상태인지 `status`로 확인한다.
2. `python -m yt_pipeline thumbnail` 을 실행한다. `config/pipeline.json` 의 `thumbnail.provider` 가 `none` 이면 프롬프트만 저장된다.
3. 이미지를 생성하려면 사용자에게 비용을 묻고 승인받은 뒤 provider 를 `openai` 로 바꿔 실행한다. 직접 찍은 게임 화면이 있으면 `--background 경로` 로 문구만 얹는다.
4. 만들어진 `05_thumbnails/thumb_vN.png` 를 열어 보고, 문구가 잘리거나 로고·실존 인물이 들어가 있으면 다시 만든다. 어떤 썸네일을 쓸지는 사용자가 고른다.

## DB 저장

`python -m yt_pipeline db export` 로 테이블별 JSON 을 만든다. 사용자가 Supabase 에 `db/schema.sql` 을 적용했고 `.env` 에 URL 과 서비스 롤 키를 넣었다고 하면 `db push` 를 실행한다.

## 7. 영상 생성

편집 세부 규칙은 `/video-edit` 스킬. 순서만 요약:
1. **script-writer** → `07_video/script.json` + `video timing` (음성 없으면 길이 추정).
2. 내레이션: 사용자가 직접 녹음하거나, vidIQ 보이스오버로 만든다. **터미널 입력을 사용자에게 요구하지 않는다** — 아래 순서로 에이전트가 끝까지 처리:
   a. `vidiq_voiceover_list_voices(language:"ko")` 로 한국어 보이스 목록을 받아 `AskUserQuestion` 으로 사용자에게 고르게 한다(미리듣기 URL 포함, 과금 전 선택).
   b. script.json 의 각 줄 `say` 를 모아 `vidiq_voiceover_generate(voiceId, scriptLines:[...], output:"url_and_audio")` 호출 — 한 번에 과금(글자수 기준), 호출 전 사용자에게 알린다. 응답의 `lines[].audioUrl`/`startSeconds`/`durationSeconds` 를 기록해 둔다.
   c. **중요**: vidIQ 오디오 URL(`assets.vidiq.com`)은 이 세션의 Bash/device_bash 네트워크 정책상 직접 다운로드가 막혀 있다. 대신 Claude in Chrome(`mcp__claude-in-chrome__*`, 사용자의 실제 브라우저)으로 전체 오디오 URL(`result.audioUrl`, 줄별이 아닌 합본)을 새 탭에 열고 `javascript_tool` 로 `<a download>` 클릭을 실행해 사용자의 실제 Downloads 폴더에 저장한다. 빌트인 브라우저(Claude_Browser)는 네트워크는 열리지만 다운로드가 실제 Downloads 에 안 남을 수 있으니 Chrome 을 쓴다.
   d. `device_stage_files` 로 그 mp3 를 작업공간에 가져와 mp4/wav 로 변환한 뒤, (b)에서 기록한 각 줄의 `startSeconds`/`durationSeconds` 로 ffmpeg `-ss/-t` 잘라 `07_video/voice/<id>.wav` 14개(또는 줄 수만큼)로 만든다. 사람이 직접 자르거나 들을 필요 없음.
   e. `video timing` 다시 실행해 길이를 확인하고, 기획안 목표 길이와 20% 넘게 차이 나면 `AskUserQuestion` 으로 그대로 진행할지 pause 를 줄일지 선택지로 묻는다(코드가 바로 경고를 준다).
   CREDITS.txt 에는 실제 쓴 보이스 이름과 "상업적 이용 조건은 vidIQ 요금제에 따라 다를 수 있어 사람이 확인 필요"를 적는다(저작권 확인은 사람 몫, AGENTS.md 참고).
3. 클립: shot_list 대로 `clips/<shot>.mp4` 를 사용자가 녹화해 넣는다(AI 생성 클립은 크레딧 승인 후).
4. **video-producer**: `video shot-frames` 로 샷별 중간 프레임을 뽑고, 실제 화면을 보고 crop_x·전환을 제안해 `edit.draft.json` 의 `_producer_notes` 에 남긴다(값을 바로 정하지 않는다). `04_style_brief.json` 이 있으면 `_style_brief_note` 도 같이 설명한다.
5. `edit.draft.json`(원안 + video-producer 제안)을 보고 in/out·crop_x·BGM 을 정해 `edit.json` 으로 저장 → `video check` → **edit.json 을 보여 주고 승인**.
6. `video render --plan-only` 로 명령 확인 → `video render` (720p 프리뷰).
7. **qa-reviewer** → 측정 + 화면 검토. FAIL 이면 edit.json 값 하나 고쳐 다시 6.
8. 사용자가 프리뷰를 직접 보고 승인 → `video render --final` → qa-reviewer 다시.
9. `python -m yt_pipeline report` → report.json.

## 8. 성과 기록 (업로드는 사람이 한다)

```bash
python -m yt_pipeline perf register --run <run_id> --video-id <유튜브 영상 ID>
python -m yt_pipeline perf fetch          # 24h·72h·7d 무렵 실행 (scheduled task 로 걸어도 됨)
python -m yt_pipeline perf manual --video-id <ID> --views 1234 --likes 56 --comments 7   # API 없이
```
그다음 **performance-analyst** → 요약과 가중치 보정안. 적용(`perf apply`)은 사용자 승인 후에만.

## 완료 보고
- 측정으로 확인한 것 / 확인하지 못한 것 / 사람이 확인해야 할 것 — 세 부분으로 나눈다.
- 샘플 데이터로 돌렸다면 첫 줄에 적는다.
