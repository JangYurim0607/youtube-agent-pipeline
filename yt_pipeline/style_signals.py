"""4단계 보조 · 유행 스타일 신호 수집 (선택 단계).

인기 쇼츠의 템포·자막·음악·TTS·썸네일 스타일 패턴을 모은다. YouTube Data API는 조회수·좋아요
같은 숫자만 주고 편집 스타일(컷 길이, 자막 위치, 음악 분위기, 내레이션 톤, 썸네일 구성)은 주지
않으므로, 이 신호는 vidIQ의 공식 연결 도구로 에이전트가 직접 관찰해서 모은 뒤 file 경로로
들여온다(AGENTS.md 규칙4 — vidIQ는 공식 허용 소스, 규칙9 — 레퍼런스에서는 형식만 가져온다:
실제 화면·음성·음악을 복사하지 않고 "패턴 설명"만 남긴다).

쓰는 도구와 비용(참고용. 실제 호출은 매번 사람 승인 후):
  vidiq_watch_shortform_content   영상 1개 장면별 설명 → 컷 템포·자막·음악·TTS 패턴 추출 (10 크레딧)
  vidiq_similar_thumbnails        비슷한 썸네일 탐색 → 구도·색감 패턴 (5 크레딧)
  vidiq_title_thumbnail_wins      제목/썸네일 교체로 조회수가 오른 사례 → 무엇이 통했는지 (5 크레딧)

호출(크레딧 과금)은 AGENTS.md "사람이 정할 것"(생성 크레딧·API 비용 승인)에 따라 사람 승인 후에만
한다. 이 모듈은 그렇게 모은 결과 JSON을 검증하고 저장만 한다 — 크레딧을 직접 쓰지 않는다.

허용 형식: {"style_signals": [...], "credits_used": <int, 선택>}
각 항목(최소 요건):
  video_ref: {video_id, url?, channel_title?, views?}   — 어떤 영상을 참고했는지
  evidence_refs: ["vidiq_watch:<video_id>", ...]        — 최소 1개, 어떤 호출로 봤는지
  cut_tempo / caption_style / music_style / tts_style / thumbnail_style 중 최소 하나
    cut_tempo:       {avg_cut_sec, scene_count, notes}
    caption_style:    {position, size_desc, font_desc, color, line_count_typical}
    music_style:      {mood_or_genre, has_bgm, tempo_desc}
    tts_style:        {voice_gender_desc, tone_desc, pace_desc}
    thumbnail_style:  {composition_desc, text_overlay_pattern, color_palette, source}
"""
from pathlib import Path
from typing import Dict

from .common import now_iso, read_json, trace, write_stage

REQUIRED_ITEM_KEYS = ("video_ref", "evidence_refs")
STYLE_FIELDS = ("cut_tempo", "caption_style", "music_style", "tts_style", "thumbnail_style")


class StyleSignalsError(RuntimeError):
    pass


def _check_item(i: int, item: Dict) -> None:
    if not isinstance(item, dict):
        raise StyleSignalsError("style_signals[%d] 는 객체여야 합니다" % i)
    for k in REQUIRED_ITEM_KEYS:
        if k not in item:
            raise StyleSignalsError("style_signals[%d] 에 %s 가 없습니다" % (i, k))
    if not isinstance(item.get("evidence_refs"), list) or not item["evidence_refs"]:
        raise StyleSignalsError("style_signals[%d].evidence_refs 는 최소 1개 필요(어떤 vidIQ 호출로 봤는지)" % i)
    vr = item["video_ref"]
    if not isinstance(vr, dict) or not vr.get("video_id"):
        raise StyleSignalsError("style_signals[%d].video_ref.video_id 가 필요합니다" % i)
    if not any(f in item for f in STYLE_FIELDS):
        raise StyleSignalsError(
            "style_signals[%d] 에 %s 중 최소 하나는 있어야 합니다" % (i, ", ".join(STYLE_FIELDS)))


def collect_file(path: str) -> Dict:
    data = read_json(Path(path))
    items = data.get("style_signals") if isinstance(data, dict) else data
    if not isinstance(items, list) or not items:
        raise StyleSignalsError("style_signals 배열이 비어 있거나 없습니다")
    for i, item in enumerate(items):
        _check_item(i, item)
    return {"collected_at": now_iso(), "source": "file:" + Path(path).name, "style_signals": items,
            "credits_used": data.get("credits_used") if isinstance(data, dict) else None}


def run(run_id: str, path: str) -> Dict:
    if not path:
        raise StyleSignalsError("--path 로 vidIQ 등에서 모은 style_signals JSON 경로를 주세요")
    data = collect_file(path)
    write_stage(run_id, "style", data)
    msg = "유행 스타일 신호 %d건 저장(04_style_signals.json)" % len(data["style_signals"])
    trace(run_id, "style_signals", msg, credits_used=data.get("credits_used"))
    return {"run_id": run_id, "summary": msg, "count": len(data["style_signals"])}
