"""Typecast로 문장을 음성(WAV)으로 만들고 스피커로 재생한다."""

from __future__ import annotations

import os
import sys

import requests

API = "https://api.typecast.ai/v1"


class TTSError(RuntimeError):
    pass


class Typecast:
    def __init__(self, voice_id: str, model: str = "ssfm-v30", emotion: str = "normal", api_key: str | None = None):
        self.voice_id = voice_id
        self.model = model
        self.emotion = emotion
        self.api_key = api_key or os.environ.get("TYPECAST_API_KEY", "")
        if not self.api_key:
            raise TTSError("TYPECAST_API_KEY 환경 변수가 없습니다.")

    def synthesize(self, text: str) -> bytes:
        r = requests.post(
            f"{API}/text-to-speech",
            headers={"X-API-KEY": self.api_key},
            json={
                "voice_id": self.voice_id,
                "text": text,
                "model": self.model,
                "language": "kor",
                "prompt": {"emotion_type": "preset", "emotion_preset": self.emotion},
                "output": {"audio_format": "wav"},
            },
            timeout=30,
        )
        if r.status_code != 200:
            raise TTSError(f"Typecast 오류 {r.status_code}: {r.text[:200]}")
        return r.content


def list_voices(api_key: str | None = None, model: str = "ssfm-v30") -> list[dict]:
    key = api_key or os.environ.get("TYPECAST_API_KEY", "")
    r = requests.get(f"{API}/voices", headers={"X-API-KEY": key}, params={"model": model}, timeout=30)
    if r.status_code != 200:
        raise TTSError(f"Typecast 오류 {r.status_code}: {r.text[:200]}")
    return [v for v in r.json() if v.get("model") == model]


def play(wav: bytes) -> None:
    """재생이 끝날 때까지 기다린다. Windows에서만 소리가 난다."""
    if sys.platform == "win32":
        import winsound

        winsound.PlaySound(wav, winsound.SND_MEMORY)
