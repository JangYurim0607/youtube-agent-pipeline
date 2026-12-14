"""오프라인 테스트 (네트워크·API 키 불필요). 영상 테스트는 ffmpeg 이 있을 때만 돈다.

실행: python -m pytest -q
"""
import copy
import json
import shutil
import subprocess
import uuid

import pytest

from yt_pipeline import analyze, collect, ff, gates, normalize, performance, premiere_export, qa, score, style_signals, validate, video
from yt_pipeline.common import ROOT, RUNS_DIR, load_config, read_json, run_dir, write_json
from yt_pipeline.plan_rules import check_analysis, check_plan, find_predictions, resolve_ref

EX = ROOT / "docs" / "examples"
HAS_FF = shutil.which("ffmpeg") and shutil.which("ffprobe")


@pytest.fixture
def rid():
    r = "pytest-" + uuid.uuid4().hex[:6]
    yield r
    shutil.rmtree(RUNS_DIR / r, ignore_errors=True)


def _data(rid):
    collect.run(rid, "sample")
    normalize.run(rid)
    score.run(rid)
    analyze.run(rid)
    d = run_dir(rid)
    return (read_json(d / "02_normalized.json"), read_json(d / "03_scores.json"), read_json(d / "04_evidence.json"))


def test_iso_duration_and_alias():
    assert normalize.iso_duration_sec("PT1M5S") == 65
    assert normalize.iso_duration_sec("PT2H") == 7200
    a = normalize.AliasStore()
    assert [t["topic_id"] for t in a.find("Steal a Brainrot 시크릿")] == ["steal_a_brainrot"]
    assert [t["topic_id"] for t in a.find("숲속의99밤 생존")] == ["99_nights"]


def test_data_stages(rid):
    norm, scores, ev = _data(rid)
    assert norm["is_sample"] and ev["is_sample"]
    s = [t["score"] for t in scores["topics"]]
    assert s == sorted(s, reverse=True)
    assert scores["disclaimer"] == load_config()["score"]["disclaimer"]
    assert any(c["text"] == "Forsaken" for c in ev["alias_candidates"])
    assert any("샘플" in q for q in ev["data_quality"])
    # 같은 데이터 → 같은 점수 (재현성)
    assert score.score_topics(norm["videos"], normalize.AliasStore(), load_config()["score"]) == scores["topics"]


def test_style_signals_collect_file(tmp_path, rid):
    good = {
        "style_signals": [
            {"video_ref": {"video_id": "abc123", "url": "https://youtu.be/abc123"},
             "evidence_refs": ["vidiq_watch:abc123"],
             "caption_style": {"position": "하단 중앙", "size_desc": "크게"}},
        ],
        "credits_used": 10,
    }
    p = tmp_path / "style.json"
    write_json(p, good)
    out = style_signals.run(rid, str(p))
    assert out["count"] == 1
    saved = read_json(run_dir(rid) / "04_style_signals.json")
    assert saved["style_signals"][0]["video_ref"]["video_id"] == "abc123"
    assert saved["credits_used"] == 10
    brief = read_json(run_dir(rid) / "04_style_brief.json")
    assert brief["caption_style"]["most_common_position"] == "하단 중앙"
    assert out["brief"]["sample_size"] == 1


@pytest.mark.parametrize("bad,msg", [
    ({"style_signals": []}, "비어"),
    ({"style_signals": [{"video_ref": {"video_id": "x"}}]}, "evidence_refs"),
    ({"style_signals": [{"evidence_refs": ["vidiq_watch:x"]}]}, "video_ref"),
    ({"style_signals": [{"video_ref": {"video_id": "x"}, "evidence_refs": ["vidiq_watch:x"]}]},
     "최소 하나"),
])
def test_style_signals_rejects_bad_shape(tmp_path, bad, msg):
    p = tmp_path / "bad.json"
    write_json(p, bad)
    with pytest.raises(style_signals.StyleSignalsError, match=msg):
        style_signals.collect_file(str(p))


def test_resolve_ref_style_prefix():
    assert resolve_ref("style:abc", {}, style_ids={"abc"})
    assert not resolve_ref("style:abc", {}, style_ids={"xyz"})
    assert not resolve_ref("style:abc", {})  # style_ids 없으면 항상 False


def test_style_signals_summarize():
    items = [
        {"video_ref": {"video_id": "a"}, "evidence_refs": ["vidiq_watch:a"],
         "cut_tempo": {"avg_cut_sec": 1.6}, "caption_style": {"position": "하단 중앙", "size_desc": "크게"}},
        {"video_ref": {"video_id": "b"}, "evidence_refs": ["vidiq_watch:b"],
         "cut_tempo": {"avg_cut_sec": 2.0}, "music_style": {"mood_or_genre": "업비트", "has_bgm": True}},
        {"video_ref": {"video_id": "c"}, "evidence_refs": ["vidiq_watch:c"],
         "caption_style": {"position": "하단 중앙"}, "music_style": {"has_bgm": False}},
    ]
    brief = style_signals.summarize(items)
    assert brief["sample_size"] == 3
    assert brief["cut_tempo"]["median_avg_cut_sec"] == 1.8
    assert brief["cut_tempo"]["sample_size"] == 2
    assert set(brief["cut_tempo"]["evidence_refs"]) == {"vidiq_watch:a", "vidiq_watch:b"}
    assert brief["caption_style"]["most_common_position"] == "하단 중앙"
    assert brief["music_style"]["pct_has_bgm"] == 0.5
    assert brief["thumbnail_style"]["sample_size"] == 0
    assert brief["thumbnail_style"]["most_common_composition"] is None


def test_resolve_ref_style_brief_prefix():
    brief = {"cut_tempo": {"median_avg_cut_sec": 1.8}}
    assert resolve_ref("style_brief.cut_tempo.median_avg_cut_sec", {}, style_brief=brief)
    assert not resolve_ref("style_brief.cut_tempo.median_avg_cut_sec", {})  # style_brief 없으면 False
    assert not resolve_ref("style_brief.nope", {}, style_brief=brief)


def test_example_plan_passes_rules(rid):
    norm, scores, ev = _data(rid)
    vids = {v["video_id"] for v in norm["videos"]}
    plan = read_json(EX / "05_plan.example.json")
    r = check_plan(plan, load_config(), scores, ev, vids, is_sample=True)
    assert r["passed"], r["errors"]
    assert any("샘플" in w["problem"] for w in r["warnings"])
    a = check_analysis(read_json(EX / "04_analysis.example.json"), scores, ev, vids)
    assert a["passed"], a["errors"]


@pytest.mark.parametrize("mutate,field", [
    (lambda p: p["hooks"][0].update(line="이 영상은 조회수 100만 나올 것 같아요"), "prediction"),
    (lambda p: p["score_reference"].update(topic_score=0.99), "score_reference"),
    (lambda p: p.update(copyright_checklist=["타인 소재 안 씀"]), "copyright_checklist"),
    (lambda p: p["script_sections"][2].update(start_sec=14), "script_sections"),
    (lambda p: p.update(titles=p["titles"][:2]), "titles"),
    (lambda p: p.update(evidence_refs=["evidence.topics.nope"]), "evidence_refs"),
    (lambda p: p.update(target_duration_sec=120), "target_duration_sec"),
])
def test_plan_rule_errors(rid, mutate, field):
    norm, scores, ev = _data(rid)
    plan = copy.deepcopy(read_json(EX / "05_plan.example.json"))
    mutate(plan)
    r = check_plan(plan, load_config(), scores, ev, {v["video_id"] for v in norm["videos"]})
    assert not r["passed"] and any(e["field"] == field for e in r["errors"]), r["errors"]


def test_prediction_patterns():
    assert find_predictions("조회수 10만 돌파할 것으로 예상됩니다")
    assert find_predictions("무조건 떡상")
    assert not find_predictions("가장 크게 터진 영상은 채널 평균의 5.44배였다")


def test_validation_loop_and_revision_limit(rid):
    _data(rid)
    d = run_dir(rid)
    shutil.copy(EX / "04_analysis.example.json", d / "04_analysis.json")
    plan = read_json(EX / "05_plan.example.json")
    write_json(d / "05_plan.json", plan)
    assert validate.run(rid)["errors"] == []
    write_json(d / "rv.json", {"passed": True, "issues": []})
    validate.merge_review(rid, str(d / "rv.json"))
    assert read_json(d / "06_validation.json")["status"] == "validated"
    # 실패하는 기획안을 (첫 제출 + 수정 MAX_REVISIONS 회) 내면 needs_review
    for i in range(validate.MAX_REVISIONS + 1):
        bad = dict(plan, titles=["a" * 10, "b" * 10, "c 조회수 %d만 나올 것" % (i + 1)])
        write_json(d / "05_plan.json", bad)
        validate.run(rid)
    assert read_json(d / "06_validation.json")["status"] == "needs_review"


@pytest.mark.skipif(not HAS_FF, reason="ffmpeg 없음")
def test_video_render_and_qa(rid, tmp_path):
    _data(rid)
    d = run_dir(rid)
    shutil.copy(EX / "04_analysis.example.json", d / "04_analysis.json")
    shutil.copy(EX / "05_plan.example.json", d / "05_plan.json")
    validate.run(rid)
    write_json(d / "rv.json", {"passed": True, "issues": []})
    validate.merge_review(rid, str(d / "rv.json"))

    vd = video.vdir(rid)
    script = read_json(EX / "script.example.json")[:4]
    for l in script:
        l["shot"] = "pytest_shot"
    write_json(vd / "script.json", script)
    t = video.build_timing(rid)
    assert "추정" in t["summary"]
    (vd / "voice").mkdir()
    for c in read_json(vd / "timing.json")["captions"]:
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=300:d=%.2f" % c["dur"],
                        str(vd / "voice" / ("%s.wav" % c["id"]))], check=True)
    assert "음성 기준" in video.build_timing(rid)["summary"]

    clip = ROOT / "clips" / "pytest_shot.mp4"
    created = not clip.exists()
    if created:
        clip.parent.mkdir(exist_ok=True)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=20",
                        "-c:v", "libx264", "-preset", "ultrafast", str(clip)], check=True)
    try:
        edit = read_json(vd / "edit.draft.json")
        edit.pop("_note")
        write_json(vd / "edit.json", edit)
        assert video.check_edit(rid, edit)["passed"]
        r = video.render(rid, "preview")
        assert r["output"].endswith("preview_v1.mp4"), r
        q = qa.run(rid, r["output"])
        assert q["failed"] == [], q
        # 화면 검토 전에는 최종 렌더가 막힌다
        assert "프리뷰 먼저" in video.render(rid, "final")["summary"]
        write_json(d / "vis.json", {"passed": True, "issues": []})
        qa.merge_visual(rid, r["output"], str(d / "vis.json"))
        f = video.render(rid, "final")
        assert f["output"].endswith("final_v1.mp4")
        assert qa.run(rid, f["output"])["failed"] == []
        # 다시 렌더하면 덮어쓰지 않고 버전이 올라간다
        assert video.render(rid, "preview")["output"].endswith("preview_v2.mp4")
    finally:
        if created:
            clip.unlink()


@pytest.mark.skipif(not HAS_FF, reason="ffmpeg 없음")
def test_edit_speed_field(rid, tmp_path):
    """speed(0.5~2.0, 기본 1.0)로 샷별 배속을 조절해도 길이 계산·렌더가 맞는지 확인한다."""
    _data(rid)
    vd = video.vdir(rid)
    clip = ROOT / "clips" / "pytest_speed_shot.mp4"
    created = not clip.exists()
    if created:
        clip.parent.mkdir(exist_ok=True)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=6",
                        "-f", "lavfi", "-i", "sine=f=300:d=6", "-shortest",
                        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(clip)], check=True)
    try:
        edit = {"plan_id": "pytest-speed", "output": {"size": "1080x1920", "fps": 30},
                "timeline": [{"clip": "clips/pytest_speed_shot.mp4", "in": 0.0, "out": 2.0,
                              "crop_x": 0.5, "transition": "cut", "speed": 1.0},
                             {"clip": "clips/pytest_speed_shot.mp4", "in": 2.0, "out": 4.0,
                              "crop_x": 0.5, "transition": "cut", "speed": 2.0}],
                "captions": None, "voice": None, "clip_audio": 1.0, "bgm": None}
        # 2.0초(배속1.0) + 2.0초/2.0(배속2.0) = 3.0초
        chk = video.check_edit(rid, edit)
        assert chk["passed"], chk["errors"]
        assert chk["expected_duration"] == pytest.approx(3.0, abs=0.01)

        bad = copy.deepcopy(edit)
        bad["timeline"][0]["speed"] = 3.0  # atempo 단일 필터 범위(0.5~2.0) 밖
        assert not video.check_edit(rid, bad)["passed"]

        write_json(vd / "edit.json", edit)
        r = video.render(rid, "preview", force=True)  # 기획안 승인 게이트는 이 테스트의 관심사가 아님(speed 계산만 본다)
        assert r["output"].endswith(".mp4"), r
        dur = ff.probe(str(ROOT / r["output"]))["duration"]
        assert dur == pytest.approx(3.0, abs=0.5)
    finally:
        if created:
            clip.unlink()


def test_gates_pending_h1(rid):
    _data(rid)
    d = run_dir(rid)
    shutil.copy(EX / "04_analysis.example.json", d / "04_analysis.json")
    shutil.copy(EX / "05_plan.example.json", d / "05_plan.json")
    validate.run(rid)
    write_json(d / "rv.json", {"passed": True, "issues": []})
    validate.merge_review(rid, str(d / "rv.json"))

    out = gates.pending(rid)
    assert any(g["gate"].startswith("기획안 승인") for g in out["pending"])

    vd = video.vdir(rid)
    vd.mkdir(exist_ok=True)
    write_json(vd / "script.json", [{"id": "c01", "text": "t", "say": "t", "shot": "s1"}])
    out2 = gates.pending(rid)
    assert not any(g["gate"].startswith("기획안 승인") for g in out2["pending"])


@pytest.mark.skipif(not HAS_FF, reason="ffmpeg 없음")
def test_gates_pending_render_lifecycle(rid):
    _data(rid)
    d = run_dir(rid)
    shutil.copy(EX / "04_analysis.example.json", d / "04_analysis.json")
    shutil.copy(EX / "05_plan.example.json", d / "05_plan.json")
    validate.run(rid)
    write_json(d / "rv.json", {"passed": True, "issues": []})
    validate.merge_review(rid, str(d / "rv.json"))

    vd = video.vdir(rid)
    script = read_json(EX / "script.example.json")[:4]
    for l in script:
        l["shot"] = "pytest_shot_gates"
    write_json(vd / "script.json", script)
    video.build_timing(rid)
    (vd / "voice").mkdir()
    for c in read_json(vd / "timing.json")["captions"]:
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=300:d=%.2f" % c["dur"],
                        str(vd / "voice" / ("%s.wav" % c["id"]))], check=True)
    video.build_timing(rid)

    clip = ROOT / "clips" / "pytest_shot_gates.mp4"
    created = not clip.exists()
    if created:
        clip.parent.mkdir(exist_ok=True)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=20",
                        "-c:v", "libx264", "-preset", "ultrafast", str(clip)], check=True)
    try:
        edit = read_json(vd / "edit.draft.json")
        edit.pop("_note")
        write_json(vd / "edit.json", edit)
        r = video.render(rid, "preview")
        q = qa.run(rid, r["output"])
        assert q["failed"] == []

        out = gates.pending(rid)
        assert any(g["gate"].startswith("화면 검토") for g in out["pending"])

        write_json(d / "vis.json", {"passed": True, "issues": []})
        qa.merge_visual(rid, r["output"], str(d / "vis.json"))
        out2 = gates.pending(rid)
        assert any(g["gate"].startswith("최종 렌더 승인") for g in out2["pending"])
        assert not any(g["gate"].startswith("화면 검토") for g in out2["pending"])

        f = video.render(rid, "final")
        qf = qa.run(rid, f["output"])
        assert qf["failed"] == []
        write_json(d / "vis2.json", {"passed": True, "issues": []})
        qa.merge_visual(rid, f["output"], str(d / "vis2.json"))

        out3 = gates.pending(rid)
        assert any(g["gate"].startswith("업로드") for g in out3["pending"])
        assert not any(g["gate"].startswith("최종 렌더 승인") for g in out3["pending"])
    finally:
        if created:
            clip.unlink()


@pytest.mark.skipif(not HAS_FF, reason="ffmpeg 없음")
def test_shot_frames(rid):
    _data(rid)
    d = run_dir(rid)
    shutil.copy(EX / "04_analysis.example.json", d / "04_analysis.json")
    shutil.copy(EX / "05_plan.example.json", d / "05_plan.json")
    vd = video.vdir(rid)
    script = read_json(EX / "script.example.json")[:4]
    for l in script:
        l["shot"] = "pytest_shot_sf"
    write_json(vd / "script.json", script)
    video.build_timing(rid)

    clip = ROOT / "clips" / "pytest_shot_sf.mp4"
    created = not clip.exists()
    if created:
        clip.parent.mkdir(exist_ok=True)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=20",
                        "-c:v", "libx264", "-preset", "ultrafast", str(clip)], check=True)
    try:
        out = video.shot_frames(rid)
        assert out["frames"]
        for f in out["frames"]:
            assert (ROOT / f["frame"]).exists()

        # edit.json 이 edit.draft.json 보다 나중에(다른 클립으로) 확정된 경우,
        # shot_frames 는 확정본(edit.json)을 따라가야 한다 — draft 는 사람이 edit.json 을
        # 승인한 뒤 클립을 바꿔도(_v2 등) 갱신되지 않을 수 있어서다.
        clip2 = ROOT / "clips" / "pytest_shot_sf_v2.mp4"
        created2 = not clip2.exists()
        if created2:
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=20",
                            "-c:v", "libx264", "-preset", "ultrafast", str(clip2)], check=True)
        try:
            draft = read_json(vd / "edit.draft.json")
            final = read_json(vd / "edit.draft.json")  # start from a copy of the draft
            for t in final["timeline"]:
                t["clip"] = "clips/pytest_shot_sf_v2.mp4"
            write_json(vd / "edit.json", final)
            out2 = video.shot_frames(rid)
            assert out2["frames"]
            for f in out2["frames"]:
                assert f["clip"] == "clips/pytest_shot_sf_v2.mp4"
        finally:
            if created2:
                clip2.unlink()
            (vd / "edit.json").unlink(missing_ok=True)
    finally:
        if created:
            clip.unlink()


def test_edit_draft_style_brief_note(rid):
    _data(rid)
    d = run_dir(rid)
    shutil.copy(EX / "04_analysis.example.json", d / "04_analysis.json")
    shutil.copy(EX / "05_plan.example.json", d / "05_plan.json")
    write_json(d / "04_style_brief.json", {
        "generated_at": "2026-01-01T00:00:00+00:00", "sample_size": 3,
        "cut_tempo": {"median_avg_cut_sec": 1.5, "sample_size": 3, "evidence_refs": ["vidiq_watch:x"]},
    })
    vd = video.vdir(rid)
    script = read_json(EX / "script.example.json")[:4]
    for l in script:
        l["shot"] = "pytest_shot"
    write_json(vd / "script.json", script)
    t = video.build_timing(rid)
    assert "추정" in t["summary"]
    draft = read_json(vd / "edit.draft.json")
    assert "style_brief.cut_tempo.median_avg_cut_sec" in draft["_style_brief_note"]
    assert "사람 몫" in draft["_style_brief_note"]


@pytest.mark.skipif(not HAS_FF, reason="ffmpeg 없음")
def test_export_premiere(rid):
    _data(rid)
    d = run_dir(rid)
    vd = video.vdir(rid)
    clip = ROOT / "clips" / "pytest_premiere_shot.mp4"
    created = not clip.exists()
    if created:
        clip.parent.mkdir(exist_ok=True)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=5",
                        "-c:v", "libx264", "-preset", "ultrafast", str(clip)], check=True)
    voice = vd / "voice.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=300:d=2.5",
                    str(voice)], check=True)
    try:
        edit = {"plan_id": "pytest-plan", "output": {"size": "1080x1920", "fps": 30},
                "timeline": [{"clip": "clips/pytest_premiere_shot.mp4", "in": 0.0, "out": 1.5,
                              "crop_x": 0.3, "transition": "fadein"},
                             {"clip": "clips/pytest_premiere_shot.mp4", "in": 1.5, "out": 2.5,
                              "crop_x": 0.5, "transition": "cut"}],
                "captions": None, "voice": video.rel(voice), "clip_audio": 0.0, "bgm": None}
        write_json(vd / "edit.json", edit)
        out = premiere_export.export(rid)
        zip_path = ROOT / out["zip"]
        assert zip_path.exists()
        bundle = ROOT / out["bundle"]
        xml = (bundle / "project.xml").read_text(encoding="utf-8")
        assert "<xmeml version=\"5\">" in xml
        assert xml.count("pytest_premiere_shot.mp4") >= 2  # 두 clipitem 모두 참조
        assert "Basic Motion" in xml and "Opacity" in xml  # crop_x·fadein 반영
        assert (bundle / "clips" / "pytest_premiere_shot.mp4").exists()
        assert (bundle / "audio" / "voice.wav").exists()
        assert (bundle / "README.txt").exists()
        # 두 번째 내보내기는 버전이 올라간다
        out2 = premiere_export.export(rid)
        assert out2["zip"].endswith("premiere_v2.zip")
    finally:
        if created:
            clip.unlink()


def test_calibrate_proposal(tmp_path, monkeypatch):
    monkeypatch.setattr(performance, "PERF_DIR", tmp_path)
    monkeypatch.setattr(performance, "UPLOADS", tmp_path / "uploads.json")
    monkeypatch.setattr(performance, "LOG", tmp_path / "log.jsonl")
    monkeypatch.setattr(performance, "CONFIG_DIR", tmp_path)
    ups = []
    for i in range(10):
        vid = "V%02d" % i
        comp = {"demand": i / 10, "outlier": 0.5, "freshness": 0.5, "competition": 1 - i / 10}
        ups.append({"video_id": vid, "plan_id": "p%d" % i, "topic_id": "t", "components": comp,
                    "published_at": "2026-11-01T00:00:00Z", "is_sample_data": False})
        performance.manual(vid, views=1000 * (i + 1) ** 2, at="2026-11-04T00:00:00Z")  # 72시간 시점
    write_json(tmp_path / "uploads.json", ups)
    r = performance.calibrate(72)
    prop = r["proposal"]
    assert prop["samples"] == 10
    assert prop["proposed_weights"]["demand"] > prop["current_weights"]["demand"]
    assert prop["proposed_weights"]["competition"] > prop["current_weights"]["competition"]
    assert prop["proposed_weights"]["outlier"] == prop["current_weights"]["outlier"]  # 분산 0 → 유지


def _validated(rid):
    _data(rid)
    d = run_dir(rid)
    shutil.copy(EX / "04_analysis.example.json", d / "04_analysis.json")
    shutil.copy(EX / "05_plan.example.json", d / "05_plan.json")
    validate.run(rid)
    write_json(d / "rv.json", {"passed": True, "issues": []})
    validate.merge_review(rid, str(d / "rv.json"))
    return d


def test_thumbnail_prompt_only_and_gate(rid):
    from yt_pipeline import thumbnail
    _data(rid)
    d = run_dir(rid)
    shutil.copy(EX / "05_plan.example.json", d / "05_plan.json")
    assert "validated" in thumbnail.run(rid)["summary"]  # 검증 전에는 만들지 않음
    _validated(rid)
    r = thumbnail.run(rid)
    assert r["files"] == []
    spec = read_json(d / "05_thumbnails" / "prompt.json")
    assert "No text" in spec["prompt"] and "logos" in spec["prompt"]
    assert spec["ratio"] == "9:16" and spec["overlay_text"]


@pytest.mark.skipif(not HAS_FF, reason="ffmpeg 없음")
def test_thumbnail_overlay_on_background(rid):
    from yt_pipeline import ff, thumbnail
    d = _validated(rid)
    bg = d / "bg.png"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1280x720",
                    "-frames:v", "1", str(bg)], check=True)
    r = thumbnail.run(rid, background=str(bg))
    assert r["files"] and r["files"][0].endswith("thumb_v1.png")
    p = ff.probe(str(ROOT / r["files"][0]))
    assert (p["width"], p["height"]) == (1080, 1920)
    meta = read_json((ROOT / r["files"][0]).with_suffix(".json"))
    assert meta["source"] == "user_image"


def test_db_export_and_push(rid):
    from yt_pipeline import db
    _validated(rid)
    out = db.export(rid)
    assert out["counts"]["videos"] > 0 and out["counts"]["topic_scores"] > 0 and out["counts"]["plans"] == 1
    plan_row = read_json(run_dir(rid) / "db" / "plans.json")[0]
    assert plan_row["status"] == "validated"
    sent = []
    import os
    os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"] = "https://x.supabase.co", "k"
    try:
        db.push(rid, poster=lambda url, key, t, rows: sent.append((t, len(rows))))
    finally:
        del os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    tables = [t for t, _ in sent]
    assert "plans" in tables and "videos" in tables
    assert tables == sorted(tables, key=db.ORDER.index)  # 외래 키 순서대로 저장
