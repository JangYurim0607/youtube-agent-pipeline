"""7단계 보조 · 내레이션 TTS (ElevenLabs).

12/4 지도교수 피드백: "일레븐(ElevenLabs) 같은 걸 쓰면 유행하는 TTS를 다양하게 쓸 수 있다."
script.json 의 각 줄(say)을 voice/<id>.wav 로 생성한다. 생성된 파일은 기존
`video timing` 이 그대로 읽어서 timing.json·voice.wav 를 만든다 — 이 모듈은
voice/<id>.wav 를 채우는 역할만 한다.

과금되는 외부 API 호출이므로(AGENTS.md "사람이 정할 것": 생성 크레딧·API 비용 승인),
기본은 글자 수만 세어 보여주는 드라이런이고 --yes 를 줘야 실제로 호출한다.
"""
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

from . import ff
from .common import load_config, load_env, read_json, trace
from .video import vdir

ELEVENLABS_TTS_URL = "https://api.elevenlabs.io/v1/text-to-speech/%s"


def _voice_cfg() -> Dict:
    cfg = load_config().get("voice", {})
    return cfg.get("elevenlabs", {})


def _synthesize_mp3(text: str, voice_id: str, model_id: str, api_key: str) -> bytes:
    body = json.dumps({"text": text, "model_id": model_id}).encode("utf-8")
    req = urllib.request.Request(
        ELEVENLABS_TTS_URL % voice_id,
        data=body,
        method="POST",
        headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:500]
        raise RuntimeError("ElevenLabs API 오류 %d: %s" % (e.code, detail)) from e


def generate(run_id: str, voice_id: Optional[str] = None, model_id: Optional[str] = None,
             yes: bool = False, force: bool = False) -> Dict:
    d = vdir(run_id)
    lines: List[Dict] = read_json(d / "script.json")
    cfg = _voice_cfg()
    voice_id = voice_id or cfg.get("voice_id")
    model_id = model_id or cfg.get("model_id", "eleven_multilingual_v2")

    if not voice_id:
        raise ValueError(
            "voice_id 가 없습니다. config/pipeline.json 의 voice.elevenlabs.voice_id 를 채우거나 "
            "--voice-id 로 넘기세요. 보이스는 elevenlabs.io/app/voice-library 에서 고를 수 있습니다."
        )

    out_dir = d / "voice"
    out_dir.mkdir(exist_ok=True)

    targets = []
    for l in lines:
        wav = out_dir / ("%s.wav" % l["id"])
        if wav.exists() and not force:
            continue
        targets.append((l, wav))

    total_chars = sum(len(l.get("say", "")) for l, _ in targets)

    if not yes:
        return {
            "run_id": run_id, "dry_run": True, "voice_id": voice_id, "model_id": model_id,
            "lines_to_generate": len(targets), "total_chars": total_chars,
            "next": "요금은 플랜마다 다릅니다(elevenlabs.io/pricing 확인). "
                    "진행하려면 --yes 를 붙여 다시 실행하세요 (사람 승인 필요 — AGENTS.md).",
        }

    load_env()
    api_key = os.environ.get("ELEVENLABS_API_KEY")
    if not api_key:
        raise ValueError(".env 에 ELEVENLABS_API_KEY 가 없습니다. .env.example 참고.")

    ff.require()
    made = []
    for l, wav in targets:
        mp3_bytes = _synthesize_mp3(l["say"], voice_id, model_id, api_key)
        tmp_mp3 = wav.with_suffix(".tmp.mp3")
        tmp_mp3.write_bytes(mp3_bytes)
        ff.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp_mp3),
                "-ar", "44100", "-ac", "1", str(wav)])
        tmp_mp3.unlink()
        made.append(l["id"])

    msg = "ElevenLabs로 %d줄 생성 (voice_id=%s, 총 %d자)" % (len(made), voice_id, total_chars)
    trace(run_id, "tts.elevenlabs", msg)
    return {"run_id": run_id, "dry_run": False, "generated": made, "voice_id": voice_id,
            "model_id": model_id, "total_chars": total_chars,
            "next": "python -m yt_pipeline video timing --run %s" % run_id}
