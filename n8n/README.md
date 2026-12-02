# n8n 파이프라인 (Human-in-the-Loop)

`pipeline.json`은 지금 Claude Code가 지휘하던 유튜브 쇼츠 파이프라인의 승인 흐름을
n8n 워크플로로 옮긴 버전이다. 숫자 계산은 그대로 `yt_pipeline/`(코드)이 맡고,
n8n은 **단계 순서를 강제하고 사람 승인 3곳에서 멈췄다 재개하는 역할**만 한다.
`docs/architecture.md`의 "4-8. Human-in-the-Loop", "4-9. 영상 생성 에이전트"
패널(Figma 상세 구조도)을 실제로 동작하는 워크플로로 만든 것이다.

## 1. 가져오기

1. n8n 실행 (`npx n8n` 또는 n8n Cloud)
2. 좌측 메뉴 → Workflows → Import from File → 이 폴더의 `pipeline.json`
3. 각 `Execute Command` 노드의 `command`에 있는 `/path/to/youtube-agent-pipeline`을
   n8n을 실행하는 서버 기준 이 저장소의 실제 경로로 바꾼다
   (워크플로 실행 시 입력으로 `workdir`를 넘기면 자동으로 치환되도록 코드에
   `{{$json.workdir || '/path/to/...'}}` 식으로 넣어 뒀다)

## 2. 전제 조건

- n8n을 돌리는 서버(또는 로컬 머신)에 **Python 3 + 이 저장소 의존성**이 설치돼 있어야
  `Execute Command` 노드가 `python -m yt_pipeline ...`을 실행할 수 있다
- **Claude Code CLI**가 설치·로그인돼 있어야 `claude -p "..."` 노드(trend-analyst,
  plan-writer, script-writer 호출)가 동작한다. 이 CLI는 이 저장소의
  `.claude/agents/*.md` 서브에이전트 설정을 그대로 읽는다
- `.env`의 API 키는 n8n 서버의 환경변수로 넣는다. n8n 워크플로 안에 키를
  직접 적지 않는다 (AGENTS.md 11번 규칙)

## 3. Human-in-the-Loop 3곳 — 동작 원리

n8n의 `Wait` 노드를 `resume: webhook`으로 설정하면, 워크플로가 멈추고
`$execution.resumeUrl`이라는 1회용 URL이 생긴다. 이 URL을 사람에게 보내고,
사람이 그 URL을 호출해야 워크플로가 다시 움직인다.

이 파이프라인은 같은 URL에 쿼리스트링만 다르게 붙여서 승인/거부를 구분한다:

- 승인: `{{resumeUrl}}?decision=approve`
- 거부: `{{resumeUrl}}?decision=reject`

3개 게이트:

| 게이트 | 위치 | 거부하면 |
|---|---|---|
| HITL-1 기획안 승인 | `validate` 통과 직후 | plan-writer로 되돌아가 재작성 |
| HITL-2 렌더 승인 | 프리뷰 렌더 전 (`video render --plan-only` 확인 후) | edit.json 수정 후 다시 미리보기 |
| HITL-3 업로드 승인 | 최종 렌더 + QA PASS 확인 후 | 업로드 보류 (에이전트는 업로드하지 않음 — AGENTS.md) |

**지금 `HITL-* 메일·슬랙 발송` 노드는 NoOp(빈 동작)이다.** 실제 알림을 보내려면
이 자리에 `Send Email` 또는 Slack 노드를 연결하고, 앞 `Set` 노드가 만든
`approve_url` / `reject_url` 값을 메일 본문에 넣으면 된다. SMTP·Slack 자격증명은
팀마다 다르므로 비워 뒀다.

## 4. 검증하지 못한 것 (실제 n8n에 올려서 확인할 것)

이 JSON은 n8n을 직접 띄워서 실행해 본 게 아니라, n8n 공식 문서의 Wait 노드
스펙(`resume: webhook`, `$execution.resumeUrl`, `webhookSuffix`)대로 구성만
한 것이다. 가져온 뒤 꼭 확인할 것:

1. `Set` 노드(승인 URL 계산)와 `Wait` 노드의 실행 순서 — `$execution.resumeUrl`이
   `Set` 노드 시점에 올바르게 채워지는지 한 번 테스트 실행으로 확인
2. `Execute Command` 노드가 실제로 쉘에서 `python -m yt_pipeline ...`, `claude -p ...`를
   문제없이 실행하는지 (PATH, 가상환경 활성화 등 환경에 맞게 `command`를 조정해야 할 수 있음)
3. IF 노드의 조건식(`$json.stdout`에 `"validated"`/`"PASS"` 포함 여부)은
   `yt_pipeline` CLI가 JSON 한 덩어리를 stdout에 찍는다는 전제로 짠 것이라,
   실제 출력 형식과 맞는지 확인

## 5. 이 워크플로가 대신하지 않는 것

- **업로드·게시**: HITL-3을 승인해도 n8n은 YouTube에 아무것도 올리지 않는다.
  "사람이 직접 업로드" 노드는 빈 동작이고, 실제 업로드는 사람이 한다 (AGENTS.md 규칙)
- **창작적 판단**: 컷 리듬·타이밍·색·음악은 여전히 사람이 정한다. `video-director`
  단계(Figma 4-9 패널)를 자동 승인하는 로직은 넣지 않았다
- **가중치 자동 적용**: `perf calibrate`가 제안한 가중치를 `perf apply`로 반영하는
  것은 여전히 사람이 한다
