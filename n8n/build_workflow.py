"""n8n/pipeline.json 생성기.

Human-in-the-Loop(HITL) 3개 승인 지점을 포함한 유튜브 쇼츠 에이전트 파이프라인을
n8n 워크플로(JSON)로 만든다. Claude Code가 하던 오케스트레이션의 일부를
n8n이 대신하도록 옮긴 버전이다.

실행: python3 build_workflow.py  →  pipeline.json 생성
n8n에 가져오기: n8n 좌측 메뉴 Workflows → Import from File → pipeline.json

주의: $execution.resumeUrl 식은 n8n 버전에 따라 동작이 조금씩 다를 수 있다.
이 워크플로를 가져온 뒤, 사람 승인 메일/슬랙 노드가 실제로 올바른 URL을
받는지 한 번 테스트 실행으로 확인할 것 (README.md 3절 참고).
"""
import json
import uuid


def nid():
    return str(uuid.uuid4())


WORKDIR = "={{$json.workdir || '/path/to/youtube-agent-pipeline'}}"
nodes = []
connections = {}
POS = {"x": 0, "y": 0}


def add_node(name, type_, params=None, pos=None, extra=None):
    n = {
        "id": nid(),
        "name": name,
        "type": type_,
        "typeVersion": 1,
        "position": pos or [POS["x"], POS["y"]],
        "parameters": params or {},
    }
    if extra:
        n.update(extra)
    nodes.append(n)
    POS["x"] += 260
    if POS["x"] > 2600:
        POS["x"] = 0
        POS["y"] += 260
    return name


def link(src, dst, src_out=0, dst_in=0):
    connections.setdefault(src, {"main": []})
    main = connections[src]["main"]
    while len(main) <= src_out:
        main.append([])
    main[src_out].append({"node": dst, "type": "main", "index": dst_in})


def exec_cmd(name, command, pos=None):
    return add_node(
        name, "n8n-nodes-base.executeCommand",
        {"command": command},
        pos=pos,
    )


def wait_approval(name, suffix, pos=None):
    """resume: webhook 방식 Wait 노드. 동일 URL에 ?decision=approve|reject 로 재개된다."""
    return add_node(
        name, "n8n-nodes-base.wait",
        {
            "resume": "webhook",
            "options": {"webhookSuffix": suffix},
        },
        pos=pos,
        extra={"webhookId": str(uuid.uuid4())},
    )


def notify_set(name, title, body_expr, pos=None):
    return add_node(
        name, "n8n-nodes-base.set",
        {
            "assignments": {
                "assignments": [
                    {"id": nid(), "name": "title", "value": title, "type": "string"},
                    {"id": nid(), "name": "body", "value": body_expr, "type": "string"},
                    {"id": nid(), "name": "approve_url",
                     "value": "={{$execution.resumeUrl}}?decision=approve", "type": "string"},
                    {"id": nid(), "name": "reject_url",
                     "value": "={{$execution.resumeUrl}}?decision=reject", "type": "string"},
                ]
            }
        },
        pos=pos,
    )


def notify_send(name, pos=None):
    # SMTP/Slack 자격증명은 사용자 환경마다 다르므로 NoOp + sticky 안내로 둔다.
    # 실제로는 이 자리에 n8n-nodes-base.emailSend 또는 Slack 노드를 연결하면 된다.
    return add_node(
        name, "n8n-nodes-base.noOp",
        {},
        pos=pos,
    )


def if_decision(name, pos=None):
    return add_node(
        name, "n8n-nodes-base.if",
        {
            "conditions": {
                "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict"},
                "conditions": [
                    {
                        "id": nid(),
                        "leftValue": "={{$json.query && $json.query.decision}}",
                        "rightValue": "approve",
                        "operator": {"type": "string", "operation": "equals"},
                    }
                ],
                "combinator": "and",
            }
        },
        pos=pos,
        extra={"typeVersion": 2},
    )


# ---------------------------------------------------------------------------
# 0. 시작
start = add_node("파이프라인 시작", "n8n-nodes-base.manualTrigger", pos=[0, 0])

# 1~4a. 코드 단계 (결정적 계산, LLM 없음)
collect = exec_cmd("1 수집 (collect)", f"cd {WORKDIR} && python -m yt_pipeline collect --source api")
link(start, collect)

prep = exec_cmd(
    "2~4a 정규화·점수화·근거 (normalize/score/analyze)",
    f"cd {WORKDIR} && python -m yt_pipeline normalize && python -m yt_pipeline score "
    "&& python -m yt_pipeline analyze",
)
link(collect, prep)

# 4b~5. Claude 에이전트 단계 (trend-analyst, plan-writer)
# claude -p 는 Claude Code CLI 비대화형 실행. 이 머신에 Claude Code가 설치·로그인
# 되어 있고, 이 저장소의 .claude/agents/ 서브에이전트를 그대로 쓴다는 전제.
trend = exec_cmd(
    "4b 분석 (trend-analyst · Claude)",
    f"cd {WORKDIR} && claude -p \"trend-analyst 서브에이전트로 04_analysis.json을 작성해\"",
)
link(prep, trend)

plan_writer = exec_cmd(
    "5 기획안 (plan-writer · Claude)",
    f"cd {WORKDIR} && claude -p \"plan-writer 서브에이전트로 05_plan.json을 작성해\"",
)
link(trend, plan_writer)

# 6. 검증 (코드 가드레일)
validate = exec_cmd("6 검증 (validate)", f"cd {WORKDIR} && python -m yt_pipeline validate")
link(plan_writer, validate)

validate_ok = if_decision("검증 통과?", pos=[POS["x"], POS["y"]])
# validate_ok 는 if_decision을 재사용하지 않고 별도 조건(상태 문자열)이 필요하므로 아래에서 교체
nodes[-1]["parameters"] = {
    "conditions": {
        "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict"},
        "conditions": [
            {
                "id": nid(),
                "leftValue": "={{$json.stdout}}",
                "rightValue": "validated",
                "operator": {"type": "string", "operation": "contains"},
            }
        ],
        "combinator": "and",
    }
}
link(validate, validate_ok)

# ---------------------------------------------------------------------------
# HITL 게이트 1: 기획안 승인
hitl1_set = notify_set(
    "HITL-1 안내문 작성",
    "기획안 승인 요청",
    "=검증을 통과한 05_plan.json이 있습니다. 어떤 기획안으로 영상을 만들지 사람이 골라야 합니다.",
)
link(validate_ok, hitl1_set, src_out=0)  # true(승인 가능 상태) → 승인 요청 발송
hitl1_notify = notify_send("HITL-1 메일·슬랙 발송")
link(hitl1_set, hitl1_notify)
hitl1_wait = wait_approval("HITL-1: 기획안 승인 대기", "plan-approval")
link(hitl1_notify, hitl1_wait)
hitl1_if = if_decision("HITL-1 승인?")
link(hitl1_wait, hitl1_if)
# 거부 시 plan-writer로 되돌아가 재작성 (사람 피드백은 .claude/agents/plan-writer.md 절차대로 06_validation.json에 적어 전달)
link(hitl1_if, plan_writer, src_out=1)
# 검증 실패(validate_ok=false)도 plan-writer로 되돌아가 재작성
link(validate_ok, plan_writer, src_out=1)

# ---------------------------------------------------------------------------
# 7. 영상 생성 (script-writer → timing/thumbnail → video check)
script_writer = exec_cmd(
    "7-1 대본 (script-writer · Claude)",
    f"cd {WORKDIR} && claude -p \"script-writer 서브에이전트로 07_video/script.json을 작성해\"",
)
link(hitl1_if, script_writer, src_out=0)  # 승인됨

video_prep = exec_cmd(
    "7-2 타이밍·썸네일·검사 (timing/thumbnail/check)",
    f"cd {WORKDIR} && python -m yt_pipeline video timing && python -m yt_pipeline thumbnail "
    "&& python -m yt_pipeline video check",
)
link(script_writer, video_prep)

render_plan = exec_cmd(
    "7-3 렌더 명령 미리보기 (--plan-only)",
    f"cd {WORKDIR} && python -m yt_pipeline video render --plan-only",
)
link(video_prep, render_plan)

# HITL 게이트 2: 렌더 승인
hitl2_set = notify_set(
    "HITL-2 안내문 작성",
    "렌더 승인 요청 (프리뷰 → 최종)",
    "=컷 리듬·타이밍·색·음악의 최종 판단은 사람 몫입니다. ffmpeg 명령을 확인하고 승인해 주세요.",
)
link(render_plan, hitl2_set)
hitl2_notify = notify_send("HITL-2 메일·슬랙 발송")
link(hitl2_set, hitl2_notify)
hitl2_wait = wait_approval("HITL-2: 렌더 승인 대기", "render-approval")
link(hitl2_notify, hitl2_wait)
hitl2_if = if_decision("HITL-2 승인?")
link(hitl2_wait, hitl2_if)
link(hitl2_if, render_plan, src_out=1)  # 거부 시 edit.json 수정 후 다시 미리보기로

preview_render = exec_cmd(
    "7-4 프리뷰 렌더 (720p)",
    f"cd {WORKDIR} && python -m yt_pipeline video render",
)
link(hitl2_if, preview_render, src_out=0)

qa_check = exec_cmd(
    "7-5 검수 (qa)",
    f"cd {WORKDIR} && python -m yt_pipeline qa --file $(ls -t {WORKDIR}/runs/*/07_video/output/*.qa.json | head -1)",
)
link(preview_render, qa_check)

qa_ok = if_decision("QA PASS?")
nodes[-1]["parameters"] = {
    "conditions": {
        "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict"},
        "conditions": [
            {
                "id": nid(),
                "leftValue": "={{$json.stdout}}",
                "rightValue": "PASS",
                "operator": {"type": "string", "operation": "contains"},
            }
        ],
        "combinator": "and",
    }
}
link(qa_check, qa_ok)
link(qa_ok, hitl2_set, src_out=1)  # QA FAIL → 렌더 승인 단계로 되돌아가 edit.json 수정 후 재시도

final_render = exec_cmd(
    "7-6 최종 렌더 (--final)",
    f"cd {WORKDIR} && python -m yt_pipeline video render --final",
)
link(qa_ok, final_render, src_out=0)

# ---------------------------------------------------------------------------
# HITL 게이트 3: 업로드 승인 (에이전트는 업로드하지 않음 — AGENTS.md)
hitl3_set = notify_set(
    "HITL-3 안내문 작성",
    "업로드 승인 요청",
    "=최종 mp4의 qa.json verdict=PASS, visual_review.passed=true 를 확인했습니다. "
    "공개·게시 여부는 사람이 정합니다. 이 워크플로는 업로드를 대신 실행하지 않습니다.",
)
link(final_render, hitl3_set)
hitl3_notify = notify_send("HITL-3 메일·슬랙 발송")
link(hitl3_set, hitl3_notify)
hitl3_wait = wait_approval("HITL-3: 업로드 승인 대기", "upload-approval")
link(hitl3_notify, hitl3_wait)
hitl3_if = if_decision("HITL-3 승인?")
link(hitl3_wait, hitl3_if)

upload_note = add_node(
    "사람이 직접 업로드",
    "n8n-nodes-base.noOp",
    {},
)
link(hitl3_if, upload_note, src_out=0)

perf_register = exec_cmd(
    "8 성과 기록 등록 (perf register)",
    f"cd {WORKDIR} && python -m yt_pipeline perf register --video-id {{{{$json.video_id}}}} "
    "--published-at {{{{$now}}}}",
)
link(upload_note, perf_register)

reject_note = add_node("업로드 보류", "n8n-nodes-base.noOp", {})
link(hitl3_if, reject_note, src_out=1)

workflow = {
    "name": "유튜브 쇼츠 에이전트 파이프라인 (Human-in-the-Loop 3단계)",
    "nodes": nodes,
    "connections": connections,
    "active": False,
    "settings": {"executionOrder": "v1"},
    "versionId": str(uuid.uuid4()),
    "meta": {"instanceId": "youtube-agent-pipeline"},
}

with open("pipeline.json", "w", encoding="utf-8") as f:
    json.dump(workflow, f, ensure_ascii=False, indent=2)

# 검증: 다시 읽어서 파싱되는지, 모든 connection 대상 노드가 존재하는지 확인
with open("pipeline.json", encoding="utf-8") as f:
    check = json.load(f)
names = {n["name"] for n in check["nodes"]}
missing = []
for src, c in check["connections"].items():
    if src not in names:
        missing.append(("src", src))
    for branch in c.get("main", []):
        for edge in branch:
            if edge["node"] not in names:
                missing.append(("dst", edge["node"]))
print("nodes:", len(check["nodes"]))
print("connections (sources):", len(check["connections"]))
print("missing refs:", missing)
