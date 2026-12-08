@AGENTS.md

## 빠른 시작

- 전체 파이프라인: `/youtube-pipeline` 스킬 (8단계, 단계마다 멈춤 지점 있음)
- 편집만: `/video-edit` 스킬
- 진행 상황: `python -m yt_pipeline status`
- 썸네일: `python -m yt_pipeline thumbnail`
- 내레이션 TTS(ElevenLabs, 12/4 피드백): `python -m yt_pipeline voice --voice-id ID` (글자 수만 보여주는 드라이런) → `--yes` 로 실제 생성(과금)
- 유행 스타일 신호(템포·자막·음악·TTS·썸네일, 선택): `python -m yt_pipeline style --path FILE`
- DB 저장: `python -m yt_pipeline db export` / `db push`
- 지금 뭘 승인해야 하는지(HITL): `python -m yt_pipeline gates`
- 편집 전 샷 프레임 미리 보기: `python -m yt_pipeline video shot-frames`
- n8n 워크플로(HITL 3곳 포함): `n8n/pipeline.json` — 가져오는 법은 `n8n/README.md`
- 팀 과제 결과물(게임·홍보 PDF·user test·인트로 스토리보드): README.md 10절
- 테스트: `python -m pytest -q`

## 서브에이전트

기획안의 에이전트 6개(수집, 정규화, 점수화, 분석, 기획안, 성과 기록) 중 숫자를 만드는 단계는 `yt_pipeline/` 코드가 맡고, 아래 서브에이전트는 해석과 글쓰기를 맡는다. 대응표는 `docs/architecture.md` 1절에 있다.

| 에이전트 | 단계 | 읽는 파일 | 쓰는 파일 |
|---|---|---|---|
| trend-analyst | 4 분석 | 03_scores, 04_evidence, 04_style_signals/04_style_brief(있으면) | 04_analysis.json |
| plan-writer | 5 기획안 | 04_analysis, 04_evidence, 04_style_signals/04_style_brief(있으면), 06_validation(수정 시) | 05_plan.json (thumbnail_brief.image_prompt 포함) |
| plan-validator | 6 검증 | 05_plan, 06_validation, 04_evidence | review.json → `review --file` |
| script-writer | 7 대본 | 05_plan | 07_video/script.json |
| video-producer | 7 편집 보조 | edit.draft.json, shot_frames, 04_style_brief(있으면) | edit.draft.json(_producer_notes, 제안만 — 최종은 사람) |
| qa-reviewer | 7 검수 | *.qa.json, 프레임 시트 | visual.json → `qa --visual` |
| hitl-gatekeeper | 전 단계 HITL 안내 | `gates` 명령 결과 | 보고만 (승인·실행은 사람) |
| performance-analyst | 8 성과 | performance/summary.json, weights.proposed.json | 보고만 (가중치 적용은 사람) |
