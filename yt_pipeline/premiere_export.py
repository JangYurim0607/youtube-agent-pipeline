"""7단계 보조 · 프리미어 프로 프로젝트(XML) 내보내기 (선택).

edit.json 의 타임라인을 FCP7/Premiere 호환 XML(xmeml v5)로 바꿔서, FFmpeg 자동 렌더 대신
실제 Adobe Premiere Pro 에서 컷·크롭·트랜지션을 세부 조정할 수 있게 한다. 음악 볼륨 조절,
오디오 더킹, 자막 스타일 같은 디테일은 FFmpeg 체인(build_command)에만 있고 여기엔 없다 —
Premiere 를 쓰는 이유 자체가 "거기서 디테일을 사람이 손으로 만지는 것"이라서다(AGENTS.md
"사람이 정할 것": 컷 리듬·타이밍의 최종 판단, 음악 선택과 색 느낌).

만드는 것 (runs/<id>/07_video/output/premiere_vN/ 폴더 하나로 묶어서 압축):
  project.xml      시퀀스 1개. 비디오 트랙 1(클립 in/out + crop_x를 Basic Motion 스케일/센터로
                   근사 + fadein을 Opacity 키프레임으로), 오디오 트랙 1(내레이션), 트랙 2(BGM, 있으면)
  clips/<파일명>    타임라인에 쓰인 클립만 복사(원본 clips/ 는 그대로, 규칙 8)
  audio/voice.wav, audio/<BGM 파일명>
  subs.srt         자막(Premiere 에서 File > Import 로 캡션 트랙에 따로 불러온다 — XML 에 캡션을
                   직접 넣지 않는다. 여러 버전의 Premiere 가 FCP7 XML 캡션을 다르게 해석해서
                   깨질 위험이 있는 반면, SRT 임포트는 안정적이다)

주의(사람이 직접 확인할 것): 이 XML 을 실제 Premiere Pro 에서 열어 본 적은 없다(이 작업 환경엔
Premiere 가 없음). 클립이 빨간색(오프라인)으로 뜨면 Project 패널에서 우클릭 → Link Media 로
압축 푼 폴더를 가리키면 된다. crop_x 를 흉내 낸 Basic Motion 의 Scale/Center 값도 근사치이므로
열어서 눈으로 보고 Effect Controls 에서 미세 조정하는 걸 전제로 한다.
"""
import shutil
import zipfile
from pathlib import Path
from typing import Dict, List, Tuple
from xml.sax.saxutils import escape

from . import ff
from .common import ROOT, read_json, trace
from .video import rel, vdir

FADE_SEC = 0.25  # build_command 의 fade=t=in:st=0:d=0.25 와 맞춘 값


class PremiereExportError(RuntimeError):
    pass


def _fr(sec: float, fps: int) -> int:
    return max(0, round(float(sec) * fps))


def _rate_xml(fps: int) -> str:
    return "<rate><timebase>%d</timebase><ntsc>FALSE</ntsc></rate>" % fps


def _motion_filter(src_w: int, src_h: int, out_w: int, out_h: int, crop_x: float) -> str:
    """build_command 의 scale(increase)+crop 체인을 Basic Motion Scale/Center 로 근사."""
    if not src_w or not src_h:
        return ""
    scale = max(out_w / src_w, out_h / src_h)
    scaled_w, scaled_h = src_w * scale, src_h * scale
    crop_x_px = (scaled_w - out_w) * float(crop_x)
    crop_y_px = (scaled_h - out_h) / 2
    shift_x = round(crop_x_px + out_w / 2 - scaled_w / 2, 2)
    shift_y = round(crop_y_px + out_h / 2 - scaled_h / 2, 2)
    return (
        "<filter><effect>"
        "<name>Basic Motion</name><effectid>basic</effectid><effectcategory>motion</effectcategory>"
        "<effecttype>motion</effecttype><mediatype>video</mediatype>"
        "<parameter><parameterid>scale</parameterid><name>Scale</name><value>%.2f</value></parameter>"
        "<parameter><parameterid>center</parameterid><name>Center</name>"
        "<value><horiz>%.2f</horiz><vert>%.2f</vert></value></parameter>"
        "</effect></filter>" % (scale * 100, shift_x, shift_y)
    )


def _fadein_filter(fps: int) -> str:
    frames = _fr(FADE_SEC, fps)
    return (
        "<filter><effect>"
        "<name>Opacity</name><effectid>opacity</effectid><effectcategory>Keying</effectcategory>"
        "<effecttype>keyframe</effecttype><mediatype>video</mediatype>"
        "<parameter><parameterid>opacity</parameterid><name>Opacity</name>"
        "<keyframe><when>0</when><value>0</value></keyframe>"
        "<keyframe><when>%d</when><value>100</value></keyframe>"
        "</parameter></effect></filter>" % frames
    )


def _video_clipitem(i: int, seg: Dict, start_f: int, fps: int, out_w: int, out_h: int) -> Tuple[str, str]:
    clip_path = ROOT / seg["clip"]
    if not clip_path.exists():
        raise PremiereExportError("클립이 없습니다: %s" % seg["clip"])
    name = clip_path.name
    info = ff.probe(str(clip_path))
    in_f, out_f = _fr(seg["in"], fps), _fr(seg["out"], fps)
    dur_f = max(out_f, _fr(info["duration"], fps))
    end_f = start_f + (out_f - in_f)
    filters = _motion_filter(info["width"], info["height"], out_w, out_h, float(seg.get("crop_x", 0.5)))
    if seg.get("transition") == "fadein":
        filters += _fadein_filter(fps)
    xml = (
        "<clipitem id=\"clipitem-v%d\"><name>%s</name><duration>%d</duration>%s"
        "<start>%d</start><end>%d</end><in>%d</in><out>%d</out>"
        "<file id=\"file-v%d\"><name>%s</name><pathurl>clips/%s</pathurl>%s"
        "<media><video><samplecharacteristics><width>%d</width><height>%d</height></samplecharacteristics>"
        "</video></media></file>%s</clipitem>"
        % (i, escape(name), dur_f, _rate_xml(fps), start_f, end_f, in_f, out_f,
           i, escape(name), name, _rate_xml(fps), info["width"] or out_w, info["height"] or out_h, filters)
    )
    return xml, name


def _audio_clipitem(tag: str, filename: str, dur_f: int, fps: int) -> str:
    return (
        "<clipitem id=\"clipitem-%s\"><name>%s</name><duration>%d</duration>%s"
        "<start>0</start><end>%d</end><in>0</in><out>%d</out>"
        "<file id=\"file-%s\"><name>%s</name><pathurl>audio/%s</pathurl>%s</file></clipitem>"
        % (tag, escape(filename), dur_f, _rate_xml(fps), dur_f, dur_f, tag, escape(filename), filename, _rate_xml(fps))
    )


def build_fcpxml(edit: Dict, fps: int, out_w: int, out_h: int) -> Tuple[str, List[Path], List[Path], List[str]]:
    """XML 문자열, 번들에 복사해야 할 (클립 파일들, 오디오 파일들) 경로 목록, speed 안내 문구 목록을 돌려준다."""
    tl = edit.get("timeline") or []
    if not tl:
        raise PremiereExportError("edit.json 의 timeline 이 비어 있습니다")

    clip_files: List[Path] = []
    v_items, t, speed_notes = [], 0, []
    for i, seg in enumerate(tl):
        xml, name = _video_clipitem(i, seg, t, fps, out_w, out_h)
        v_items.append(xml)
        clip_files.append(ROOT / seg["clip"])
        t += _fr(seg["out"], fps) - _fr(seg["in"], fps)
        sp = float(seg.get("speed", 1.0) or 1.0)
        if sp != 1.0:
            # FCP7 XML 의 timeRemap/speed 키프레임은 Premiere 버전마다 다르게 깨질 위험이 커서(이
            # 환경엔 Premiere 가 없어 확인 불가) 여기선 원본 속도로 내보내고, 사람이 Premiere 의
            # Clip Speed/Duration(우클릭)에서 아래 %를 직접 입력하도록 README 에 적어 둔다.
            speed_notes.append("%s: %d%% (edit.json speed=%.2f)" % (name, round(sp * 100), sp))
    total_f = t

    audio_files: List[Path] = []
    a_tracks = []
    if edit.get("voice"):
        p = ROOT / edit["voice"]
        if not p.exists():
            raise PremiereExportError("내레이션 파일이 없습니다: %s" % edit["voice"])
        audio_files.append(p)
        a_tracks.append("<track>%s</track>" % _audio_clipitem("a-voice", p.name, total_f, fps))
    bgm = edit.get("bgm")
    if bgm and bgm.get("file"):
        p = ROOT / bgm["file"]
        if not p.exists():
            raise PremiereExportError("BGM 파일이 없습니다: %s" % bgm["file"])
        audio_files.append(p)
        a_tracks.append("<track>%s</track>" % _audio_clipitem("a-bgm", p.name, total_f, fps))

    xml = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<!DOCTYPE xmeml>\n<xmeml version=\"5\">"
        "<sequence><name>%s</name><duration>%d</duration>%s"
        "<media><video><format><samplecharacteristics><width>%d</width><height>%d</height>%s"
        "</samplecharacteristics></format><track>%s</track></video>"
        "<audio>%s</audio></media></sequence></xmeml>"
        % (escape(edit.get("plan_id") or "yt_shorts"), total_f, _rate_xml(fps), out_w, out_h, _rate_xml(fps),
           "".join(v_items), "".join(a_tracks))
    )
    return xml, clip_files, audio_files, speed_notes


def export(run_id: str) -> Dict:
    d = vdir(run_id)
    edit_path = d / "edit.json"
    if not edit_path.exists():
        raise PremiereExportError("edit.json 이 없습니다. video check 로 먼저 검사하세요.")
    edit = read_json(edit_path)
    out_w, out_h = (int(x) for x in edit["output"]["size"].split("x"))
    fps = edit["output"]["fps"]

    xml, clip_files, audio_files, speed_notes = build_fcpxml(edit, fps, out_w, out_h)

    out_dir = d / "output"
    out_dir.mkdir(exist_ok=True)
    ns = [int(p.name.split("_v")[1]) for p in out_dir.glob("premiere_v*") if p.is_dir()
          and p.name.split("_v")[1].isdigit()]
    v = max(ns, default=0) + 1
    bundle = out_dir / ("premiere_v%d" % v)
    (bundle / "clips").mkdir(parents=True)
    (bundle / "audio").mkdir(parents=True)

    seen = set()
    for p in clip_files:
        if p.name not in seen:
            shutil.copy2(p, bundle / "clips" / p.name)
            seen.add(p.name)
    for p in audio_files:
        shutil.copy2(p, bundle / "audio" / p.name)
    srt = d / "subs.srt"
    if srt.exists():
        shutil.copy2(srt, bundle / "subs.srt")
    (bundle / "project.xml").write_text(xml, encoding="utf-8")
    readme = (
        "1. 이 폴더(premiere_v%d) 전체를 한 군데로 옮기고 project.xml 을 프리미어 프로에서 연다.\n"
        "2. 클립이 빨간색(오프라인)으로 뜨면 Project 패널에서 우클릭 → Link Media 로 이 폴더의 clips/audio 를 가리킨다.\n"
        "3. 세로 크롭 위치는 근사치로 넣어 뒀다(Effect Controls 의 Motion > Scale/Position). 눈으로 보고 미세 조정.\n"
        "4. 자막은 XML 에 안 넣었다 — subs.srt 를 Premiere 에서 File > Import 로 불러와 캡션 트랙으로 추가.\n"
        "5. BGM 볼륨·더킹은 FFmpeg 체인에만 있던 자동 처리라 여기선 빠졌다 — 직접 믹싱.\n"
        % v
    )
    if speed_notes:
        readme += (
            "6. speed(배속)는 XML 에 안 넣었다 — 클립 우클릭 > Speed/Duration 에서 아래 %%를 직접 입력:\n   "
            + "\n   ".join(speed_notes) + "\n"
        )
    (bundle / "README.txt").write_text(readme, encoding="utf-8")

    zip_path = out_dir / ("premiere_v%d.zip" % v)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(bundle.rglob("*")):
            if f.is_file():
                zf.write(f, f.relative_to(bundle.parent))

    msg = "프리미어 프로젝트 내보내기: %s (클립 %d개, 오디오 %d개)" % (rel(zip_path), len(seen), len(audio_files))
    trace(run_id, "video.export_premiere", msg)
    return {"run_id": run_id, "summary": msg, "bundle": rel(bundle), "zip": rel(zip_path),
            "note": "Premiere 로 직접 열어서 확인한 적은 없음 — 열어 보고 문제 있으면 바로 알려줄 것"}
