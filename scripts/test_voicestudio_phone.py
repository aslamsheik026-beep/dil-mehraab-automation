#!/usr/bin/env python3
"""Generate and validate a short WAV sample through the authenticated VoiceStudio phone API."""
from __future__ import annotations

import io
import json
import os
import re
import sys
import wave
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

DEFAULT_TEXT = (
    "कभी-कभी दिल बहुत भारी हो जाता है। ऐसे वक़्त में अपने रब की तरफ़ लौट आओ। "
    "नमाज़ में खड़े हो जाओ, दिल से दुआ करो, और उम्मीद का दामन मत छोड़ो।"
)
OUT = Path("output")
OUT.mkdir(parents=True, exist_ok=True)


def fail(message: str) -> "NoReturn":
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def get_config() -> tuple[str, str, str]:
    raw_url = os.environ.get("VOICESTUDIO_PHONE_URL", "").strip().rstrip("/")
    token = os.environ.get("VOICESTUDIO_PHONE_TOKEN", "").strip()
    text = os.environ.get("SHORT_TEXT", DEFAULT_TEXT).strip()

    if not raw_url:
        fail("Missing workflow input: phone_api_url.")
    parsed = urlsplit(raw_url)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or not parsed.hostname.endswith(".trycloudflare.com")
        or parsed.username
        or parsed.password
        or parsed.port
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        fail("phone_api_url must be the HTTPS root URL of this Cloudflare Quick Tunnel.")
    if not token or not re.fullmatch(r"[0-9a-fA-F]{48}", token):
        fail("Missing or invalid VOICESTUDIO_PHONE_TOKEN secret (expected the 48-character temporary bearer token).")
    if not text or len(text.encode("utf-16-le")) // 2 > 2000:
        fail("Narration must contain 1–2,000 UTF-16 code units.")
    return raw_url, token, text


def api_request(base: str, token: str, method: str, path: str, body: dict | None = None):
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    payload = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = Request(base + path, data=payload, headers=headers, method=method)
    try:
        with urlopen(request, timeout=240) as response:
            return response.status, response.headers, response.read()
    except HTTPError as exc:
        if exc.code in (401, 403):
            fail(f"VoiceStudio returned HTTP {exc.code}. Check that the API is still running, the token is current, and the tunnel uses --http-host-header 127.0.0.1:PORT.")
        fail(f"VoiceStudio endpoint {path} returned HTTP {exc.code}.")
    except (URLError, TimeoutError, OSError) as exc:
        fail(f"Could not reach the phone API at {path}: {type(exc).__name__}. Keep VoiceStudio and the tunnel running, then retry.")


def main() -> None:
    base, token, text = get_config()

    status, _, health_raw = api_request(base, token, "GET", "/health")
    health = json.loads(health_raw.decode("utf-8"))
    if status != 200 or health.get("status") != "ok" or health.get("service") != "voicestudio-phone":
        fail("The URL did not return the expected VoiceStudio phone API health response.")

    status, _, model_raw = api_request(base, token, "GET", "/v1/models")
    models = json.loads(model_raw.decode("utf-8")).get("data", [])
    speech_models = [item for item in models if item.get("capability") == "speech"]
    if status != 200 or not speech_models:
        fail("No speech model is enabled in VoiceStudio Phone speech API.")
    model_id = speech_models[0].get("id")
    if not model_id:
        fail("VoiceStudio did not return a speech model ID.")

    print(f"Connected to VoiceStudio phone API. Enabled speech model: {model_id}")
    print("Requesting a short Hindi WAV sample...")
    status, headers, audio = api_request(
        base,
        token,
        "POST",
        "/v1/audio/speech",
        {
            "input": text,
            "model": model_id,
            "voice": "default",
            "response_format": "wav",
            "speed": 1.0,
        },
    )
    content_type = headers.get("Content-Type", "").lower()
    if status != 200 or not content_type.startswith("audio/") or len(audio) < 44:
        fail("VoiceStudio did not return a valid audio response.")

    try:
        with wave.open(io.BytesIO(audio), "rb") as wav:
            channels = wav.getnchannels()
            sample_rate = wav.getframerate()
            frames = wav.getnframes()
            sample_width = wav.getsampwidth()
            duration = frames / sample_rate if sample_rate else 0
            if not channels or not sample_rate or not frames or duration <= 0:
                raise ValueError("empty WAV stream")
    except (wave.Error, ValueError) as exc:
        fail(f"Returned file is not a readable PCM WAV: {type(exc).__name__}.")

    wav_path = OUT / "voicestudio-kitten-test.wav"
    text_path = OUT / "voicestudio-kitten-test.txt"
    meta_path = OUT / "voicestudio-kitten-test.json"
    wav_path.write_bytes(audio)
    text_path.write_text(text + "\n", encoding="utf-8")
    metadata = {
        "model_id": model_id,
        "content_type": content_type,
        "duration_seconds": round(duration, 2),
        "sample_rate_hz": sample_rate,
        "channels": channels,
        "sample_width_bytes": sample_width,
        "file_size_bytes": len(audio),
        "voice": "default",
        "response_format": "wav",
    }
    meta_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"SUCCESS: WAV created ({duration:.2f}s, {sample_rate} Hz, {len(audio)} bytes).")
    print("The artifact is ready for listening review. No video or YouTube upload was performed.")


if __name__ == "__main__":
    main()
