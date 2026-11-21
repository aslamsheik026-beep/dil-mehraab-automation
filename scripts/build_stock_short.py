#!/usr/bin/env python3
"""Build an approval-only DIL•MEHRAAB Short from existing OmniVoice audio + Pexels footage."""
import argparse
import json
import os
import subprocess
from pathlib import Path
from urllib.parse import urlencode

import requests

OUT = Path("output")
OUT.mkdir(exist_ok=True)
WIDTH, HEIGHT, FPS = 720, 1280, 25
PEXELS_API = "https://api.pexels.com/videos/search"
SCENES = [
    ("man sitting alone by rainy window cinematic", "A man alone by a rainy window"),
    ("man walking alone at night city cinematic", "A man walking alone at night"),
    ("muslim man praying in mosque salah", "A Muslim man praying in a mosque"),
    ("mosque at dawn sunrise cinematic", "A mosque at dawn"),
]

def run(cmd):
    subprocess.run(cmd, check=True)

def probe_duration(path):
    value = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path)
    ], text=True).strip()
    duration = float(value)
    if duration <= 0:
        raise RuntimeError("Audio duration is invalid.")
    return duration

def find_video(query, api_key, index):
    response = requests.get(
        PEXELS_API,
        headers={"Authorization": api_key},
        params={"query": query, "orientation": "portrait", "size": "medium", "per_page": 15},
        timeout=45,
    )
    response.raise_for_status()
    videos = response.json().get("videos", [])
    if not videos:
        # Retry without the portrait filter; FFmpeg will crop to vertical.
        response = requests.get(
            PEXELS_API,
            headers={"Authorization": api_key},
            params={"query": query, "size": "medium", "per_page": 15},
            timeout=45,
        )
        response.raise_for_status()
        videos = response.json().get("videos", [])
    candidates = []
    for video in videos:
        for file in video.get("video_files", []):
            link = file.get("link")
            width = int(file.get("width") or 0)
            height = int(file.get("height") or 0)
            if not link or width < 480 or height < 480:
                continue
            ratio = width / height
            # Prefer portrait, then resolution near 720x1280.
            score = abs(ratio - (WIDTH / HEIGHT)) + abs(width - WIDTH) / 5000
            candidates.append((score, width, link, video.get("url", "")))
    if not candidates:
        raise RuntimeError(f"No usable stock footage found for scene {index + 1}: {query}")
    candidates.sort(key=lambda item: item[0])
    _, _, link, page_url = candidates[0]
    target = OUT / f"stock_{index + 1:02d}.mp4"
    with requests.get(link, stream=True, timeout=90) as response:
        response.raise_for_status()
        with target.open("wb") as output:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    output.write(chunk)
    if target.stat().st_size < 100_000:
        raise RuntimeError(f"Downloaded clip looks incomplete: {target}")
    return target, page_url

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", required=True, help="Path to the original OmniVoice WAV")
    args = parser.parse_args()

    api_key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not api_key:
        raise SystemExit(
            "Missing GitHub Actions secret PEXELS_API_KEY. Add a free Pexels API key "
            "in repository Settings > Secrets and variables > Actions, then rerun."
        )
    audio = Path(args.audio)
    if not audio.is_file():
        raise SystemExit(f"Original OmniVoice audio not found: {audio}")
    duration = probe_duration(audio)
    segment_duration = duration / len(SCENES)

    concat_list = OUT / "stock-scenes.txt"
    source_lines = [
        "DIL•MEHRAAB stock visual sources (Pexels). Review before publishing.",
        "Original narration: existing OmniVoice WAV from the prior approved test artifact.",
        "No captions, generated narration, background music, or upload are added by this workflow.",
        "",
    ]
    processed = []
    for index, (query, description) in enumerate(SCENES):
        raw, page_url = find_video(query, api_key, index)
        clip = OUT / f"scene_{index + 1:02d}.mp4"
        run([
            "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(raw),
            "-t", f"{segment_duration:.3f}",
            "-vf", f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT},fps={FPS},setsar=1,format=yuv420p",
            "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-movflags", "+faststart", str(clip),
        ])
        processed.append(clip)
        source_lines.append(f"Scene {index + 1}: {description}")
        source_lines.append(f"Search: {query}")
        source_lines.append(f"Source page: {page_url}")
        source_lines.append("")

    with concat_list.open("w", encoding="utf-8") as handle:
        for clip in processed:
            handle.write(f"file '{clip.resolve()}'\n")

    silent = OUT / "silent-visuals.mp4"
    run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
        "-c", "copy", "-movflags", "+faststart", str(silent),
    ])

    final = OUT / "dil-mehraab-stock-visuals-omnivoice.mp4"
    run([
        "ffmpeg", "-y", "-i", str(silent), "-i", str(audio),
        "-map", "0:v:0", "-map", "1:a:0",
        "-vf", f"fps={FPS},format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-c:a", "aac", "-b:a", "160k", "-t", f"{duration:.3f}",
        "-shortest", "-movflags", "+faststart", str(final),
    ])
    (OUT / "visual-sources.txt").write_text("\n".join(source_lines), encoding="utf-8")
    print(f"Created {final} ({duration:.2f}s). Original OmniVoice audio preserved.")
    print("No captions, no music, no YouTube upload.")

if __name__ == "__main__":
    main()
