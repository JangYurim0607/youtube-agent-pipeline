"""Human-in-the-loop 게이트 모음 — 지금 사람 승인을 기다리는 지점을 전부 나열한다.

코드가 각 run의 파일 상태만 읽어서 "무엇이 대기 중인지" 사실만 나열한다. 무엇을 승인할지,
언제 넘어갈지는 정하지 않는다 — 그건 사람 몫이다(AGENTS.md "사람이 정할 것").
hitl-gatekeeper 에이전트는 이 결과를 그대로 사람에게 전달만 한다.
"""
from pathlib import Path
from typing import Dict, List

from .common import CONFIG_DIR, read_json, run_dir


def pending(run_id: str) -> Dict:
    d = run_dir(run_id)
    items: List[Dict] = []

    def add(gate: str, why: str, next_step: str) -> None:
        items.append({"gate": gate, "why": why, "next_step": next_step})

    # H1 — 검증된 기획안 승인
    st = d / "05_plan.status.json"
    plan_status = read_json(st)["status"] if st.exists() else None
    vd = d / "07_video"
    script_exists = (vd / "script.json").exists()
    thumbs_exist = (d / "05_thumbnails").exists() and any((d / "05_thumbnails").glob("*.png"))
    if plan_status == "validated" and not script_exists and not thumbs_exist:
        add("기획안 승인(H1)", "06_validation.json status=validated, 아직 대본·썸네일 시작 전",
            "05_plan.json·05_plan.md 확인 후 진행 승인(또는 수정 지시)")

    # 프리뷰/최종 렌더 각각의 화면 검토·다음 렌더 승인 (버전이 여럿이면 가장 최신 것만 본다 —
    # 옛 버전은 다음 버전이 나오는 순간 사람 입장에서는 이미 지나간 지점이다)
    out_dir = vd / "output"
    if out_dir.exists():
        for kind, pattern in (("프리뷰", "preview_v*.mp4"), ("최종", "final_v*.mp4")):
            versions = sorted(out_dir.glob(pattern))
            if not versions:
                continue
            latest = versions[-1].name
            qa_path = out_dir / (versions[-1].stem + ".qa.json")
            if not qa_path.exists():
                continue
            qa = read_json(qa_path)
            if qa.get("verdict") != "PASS":
                continue  # 실패는 qa-reviewer/에이전트가 edit.json 을 고치는 영역 — 사람 승인 게이트 아님
            if qa.get("visual_review") is None:
                add("화면 검토(%s, H2)" % latest, "%s 측정 PASS, 아직 qa-reviewer 화면 검토 전" % kind,
                    "qa-reviewer 실행 → qa --visual 로 합치기")
            elif qa["visual_review"].get("passed") and kind == "프리뷰":
                # final 은 preview 와 버전 번호가 따로 올라가므로(최종을 한 번만 해도 final_v1),
                # 번호 비교가 아니라 edit_hash 로 "이 프리뷰가 통과시킨 edit.json 그대로 최종이
                # 이미 나왔는지"를 본다.
                preview_hash = qa.get("edit_hash")
                final_done = False
                for fqa_path in out_dir.glob("final_v*.qa.json"):
                    fqa = read_json(fqa_path)
                    if fqa.get("edit_hash") == preview_hash and fqa.get("verdict") == "PASS":
                        final_done = True
                        break
                if not final_done:
                    add("최종 렌더 승인(%s, H3)" % latest, "프리뷰 측정·화면 검토 모두 통과",
                        "video render --final 실행 승인")

    # H4 — 업로드는 항상 사람 몫 (최종 PASS + 화면 검토 통과 영상이 있으면 상시 안내)
    finals_passed = []
    if out_dir.exists():
        for qa_path in sorted(out_dir.glob("final_*.qa.json")):
            qa = read_json(qa_path)
            if qa.get("verdict") == "PASS" and (qa.get("visual_review") or {}).get("passed"):
                finals_passed.append(qa_path.name.replace(".qa.json", ".mp4"))
    if finals_passed:
        add("업로드(H4)", "최종본 %s PASS — 업로드·공개 여부와 시점은 전적으로 사람 몫" % ", ".join(finals_passed),
            "업로드 후 perf register --video-id <YouTube ID> --run %s" % run_id)

    # H5 — 가중치 보정안 적용 (run 단위가 아니라 전역이지만 같이 안내)
    wp = CONFIG_DIR / "weights.proposed.json"
    if wp.exists():
        add("가중치 적용(H5, 전역)", "config/weights.proposed.json 보정안이 아직 승인 대기",
            "proposal 내용 확인 후 perf apply (자동 적용 안 됨)")

    return {"run_id": run_id, "pending": items,
            "summary": ("대기 중인 승인 %d건" % len(items)) if items else "지금 대기 중인 승인 없음"}
