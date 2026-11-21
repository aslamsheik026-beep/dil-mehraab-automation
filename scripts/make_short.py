#!/usr/bin/env python3
"""Build a DIL•MEHRAAB Hindi Short using Pocket TTS Hindi in GitHub's cloud runner."""
import argparse
import math
import os
import re
import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 720, 1280
OUT = Path("output")
OUT.mkdir(exist_ok=True)

DEFAULT_SCRIPT = (
    "कभी ऐसा लगा है कि दिल पर बोझ है, और किसी से कुछ कह भी नहीं पाते? "
    "ऐसे वक़्त में, अपने रब की तरफ़ लौट आइए। अल्लाह को याद कीजिए, उससे दुआ कीजिए, "
    "और नमाज़ में अपना दिल खोल दीजिए। मुश्किल हमेशा नहीं रहती। "
    "अल्लाह की रहमत से मायूस मत होइए। जब दिल भारी हो, तो अल्लाह की तरफ़ लौट आइए।"
)

# Public synthetic male-labelled Hindi sample from the model publisher's demo samples.
# It is used as a voice-conditioning reference, not represented as a real person's recording.
POCKET_TTS_VOICE = (
    "hf://saryps-labs/pocket-tts-hindi/samples/voice_06_m.wav"
)

PALETTES = [
    ((8, 16, 35), (31, 54, 84)),
    ((12, 23, 42), (34, 76, 82)),
    ((17, 22, 43), (63, 52, 87)),
    ((9, 20, 37), (34, 64, 74)),
    ((22, 18, 38), (74, 55, 81)),
    ((8, 27, 38), (31, 78, 78)),
]

def font(size, bold=False):
    name = "Bold" if bold else "Regular"
    path = f"/usr/share/fonts/truetype/noto/NotoSansDevanagari-{name}.ttf"
    if not os.path.exists(path):
        path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    return ImageFont.truetype(path, size)

def make_captions(script, max_scenes=6):
    """Split the supplied narration into readable on-screen caption cards."""
    sentences = [s.strip() for s in re.split(r"(?<=[।.!?])\s+", script.strip()) if s.strip()]
    chunks = []
    for sentence in sentences:
        words = sentence.split()
        if not words:
            continue
        for start in range(0, len(words), 7):
            chunks.append(" ".join(words[start:start + 7]))
    if not chunks:
        chunks = [script.strip()]
    if len(chunks) <= max_scenes:
        return chunks
    merged = []
    group_size = math.ceil(len(chunks) / max_scenes)
    for start in range(0, len(chunks), group_size):
        merged.append(" ".join(chunks[start:start + group_size]))
    return merged[:max_scenes]

def make_slide(i, caption, topic):
    top, bottom = PALETTES[i % len(PALETTES)]
    im = Image.new("RGB", (W, H))
    px = im.load()
    for y in range(H):
        t = y / (H - 1)
        c = tuple(int(top[k] * (1 - t) + bottom[k] * t) for k in range(3))
        for x in range(W):
            px[x, y] = c

    d = ImageDraw.Draw(im, "RGBA")
    d.ellipse((430, 170, 690, 430), fill=(206, 183, 130, 22))
    d.ellipse((485, 135, 720, 380), fill=(*top, 255))
    d.ellipse((65, 250, 655, 840), outline=(218, 199, 153, 45), width=3)
    d.ellipse((110, 295, 610, 795), outline=(218, 199, 153, 24), width=2)

    base = 1000
    d.rectangle((0, base, W, H), fill=(5, 12, 26, 150))
    for x, width, height in [(35, 100, 180), (160, 120, 250), (315, 90, 160), (440, 125, 220), (600, 90, 145)]:
        d.rectangle((x, base - height, x + width, base), fill=(4, 11, 23, 180))
        d.polygon([(x - 8, base - height), (x + width // 2, base - height - 55), (x + width + 8, base - height)], fill=(4, 11, 23, 180))

    d.rounded_rectangle((48, 60, 360, 118), radius=24, fill=(224, 193, 130, 35), outline=(224, 193, 130, 90), width=2)
    d.text((68, 72), "DIL • MEHRAAB", font=font(25, True), fill=(246, 224, 181, 255))

    d.rounded_rectangle((48, 710, 672, 965), radius=30, fill=(3, 9, 22, 190), outline=(224, 193, 130, 100), width=2)
    lines = textwrap.wrap(caption, width=23)
    f = font(39, True)
    heights = [d.textbbox((0, 0), line, font=f)[3] for line in lines]
    y = 837 - (sum(heights) + (len(heights) - 1) * 20) // 2
    for line, line_height in zip(lines, heights):
        box = d.textbbox((0, 0), line, font=f)
        text_width = box[2] - box[0]
        d.text(((W - text_width) // 2, y), line, font=f, fill=(255, 250, 235, 255), stroke_width=1, stroke_fill=(0, 0, 0, 100))
        y += line_height + 20

    d.text((48, 1150), "एक छोटी याद-दिहानी", font=font(22), fill=(222, 211, 187, 220))
    path = OUT / f"scene_{i + 1}.png"
    im.save(path)
    return path

def run(command):
    subprocess.run(command, check=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--topic", default="DIL•MEHRAAB Short")
    parser.add_argument("--script", default=DEFAULT_SCRIPT)
    args = parser.parse_args()

    topic = args.topic.strip() or "DIL•MEHRAAB Short"
    script = args.script.strip() or DEFAULT_SCRIPT
    if len(script) > 2500:
        raise SystemExit("Script is too long. Please keep it under 2,500 characters.")

    (OUT / "script.txt").write_text(script, encoding="utf-8")
    (OUT / "topic.txt").write_text(topic, encoding="utf-8")

    voice_path = OUT / "voice.wav"
    run([
        "pocket-tts", "generate",
        "--language", "hindi",
        "--voice", POCKET_TTS_VOICE,
        "--text", script,
        "--output-path", str(voice_path),
        "--device", "cpu",
    ])

    captions = make_captions(script)
    slides = [make_slide(i, caption, topic) for i, caption in enumerate(captions)]

    duration_text = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(voice_path)
    ], text=True).strip()
    voice_duration = float(duration_text)
    per_slide = voice_duration / len(slides)

    concat_path = OUT / "slides.txt"
    with concat_path.open("w", encoding="utf-8") as file:
        for path in slides:
            file.write(f"file '{path.resolve()}'\nduration {per_slide:.3f}\n")
        file.write(f"file '{slides[-1].resolve()}'\n")

    video_path = OUT / "dil-mehraab-short.mp4"
    run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_path),
        "-i", str(voice_path),
        "-vf", "scale=720:1280,fps=25,format=yuv420p",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "25",
        "-c:a", "aac", "-b:a", "128k", "-shortest",
        "-movflags", "+faststart", str(video_path)
    ])
    print(f"Created: {video_path}")
    print(f"Topic: {topic}")
    print(f"Voiceover duration: {voice_duration:.1f} seconds")
    print(f"Caption cards: {len(slides)}")

if __name__ == "__main__":
    main()
