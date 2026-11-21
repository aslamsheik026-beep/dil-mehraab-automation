#!/usr/bin/env python3
"""Create a DIL•MEHRAAB Short using the public OmniVoice Hugging Face Space."""
import argparse
import os
import subprocess
import textwrap
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from gradio_client import Client

OUT = Path("output")
OUT.mkdir(exist_ok=True)
W, H = 720, 1280
FPS = 25

SCRIPT = (
    "कभी-कभी दिल इतना भारी हो जाता है कि इंसान मुस्कुराता तो है, "
    "मगर अंदर से टूट रहा होता है। ऐसे वक़्त में, सबसे पहले अपने रब की तरफ़ लौटो। "
    "नमाज़ में खड़े हो जाओ, दिल से दुआ करो, और याद रखो—तुम्हारी खामोशी भी "
    "अल्लाह से छुपी नहीं। हर मुश्किल का जवाब तुरंत नहीं मिलता, "
    "लेकिन उम्मीद का दरवाज़ा बंद मत करो। आज बस एक कदम उठाओ… "
    "अल्लाह की तरफ़ लौट आओ।"
)

SCENES = [
    ("कभी-कभी दिल इतना भारी हो जाता है…", "rain"),
    ("कि मुस्कान के पीछे दर्द छुपा होता है।", "window"),
    ("ऐसे वक़्त में अपने रब की तरफ़ लौटो।", "moon"),
    ("नमाज़ में खड़े हो जाओ… दिल से दुआ करो।", "prayer"),
    ("तुम्हारी खामोशी भी अल्लाह से छुपी नहीं।", "dawn"),
    ("उम्मीद का दरवाज़ा बंद मत करो।", "sunrise"),
    ("आज बस एक कदम… अल्लाह की तरफ़ लौट आओ।", "mosque"),
]

def run(cmd):
    subprocess.run(cmd, check=True)

def get_font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagariUI-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoSansDevanagariUI-Regular.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)

def get_latin_font(size, bold=False):
    path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    return ImageFont.truetype(path, size)

def get_voice():
    print("Connecting to public k2-fsa/OmniVoice Space...")
    client = Client("k2-fsa/OmniVoice", verbose=True)
    # Voice Design: synthetic male, young adult, low pitch.
    result = client.predict(
        SCRIPT,
        "Hindi",
        16,       # fewer diffusion steps for a faster free ZeroGPU test
        2.0,
        True,
        0.98,
        None,
        True,
        True,
        "Male / 男",
        "Young Adult / 青年",
        "Low Pitch / 低音调",
        "Auto",
        "Auto",
        "Auto",
        api_name="/_design_fn",
    )
    print("OmniVoice result:", result)
    audio = result[0] if isinstance(result, (tuple, list)) else result
    if isinstance(audio, dict):
        audio = audio.get("path") or audio.get("name")
    if not audio or not Path(str(audio)).exists():
        raise RuntimeError(f"OmniVoice did not return a local audio file: {audio!r}")
    target = OUT / "omnivoice.wav"
    if Path(str(audio)).resolve() != target.resolve():
        import shutil
        shutil.copyfile(str(audio), target)
    return target

def make_scene(index, caption, motif):
    # Cinematic, original illustrated scenes; no third-party stock footage.
    palettes = [
        ((5, 12, 27), (35, 54, 76)),
        ((7, 15, 30), (48, 65, 83)),
        ((10, 17, 35), (65, 57, 83)),
        ((8, 18, 31), (31, 67, 67)),
        ((13, 22, 39), (78, 69, 75)),
        ((10, 24, 36), (91, 79, 66)),
        ((5, 16, 29), (42, 78, 78)),
    ]
    top, bottom = palettes[index % len(palettes)]
    img = Image.new("RGB", (W, H))
    pix = img.load()
    for y in range(H):
        t = y / (H - 1)
        c = tuple(int(top[k] * (1-t) + bottom[k] * t) for k in range(3))
        for x in range(W):
            pix[x, y] = c

    d = ImageDraw.Draw(img, "RGBA")
    # Soft moon / warm light source
    light_x = [520, 180, 530, 360, 540, 355, 530][index]
    d.ellipse((light_x-115, 180, light_x+115, 410), fill=(237, 203, 143, 20))
    d.ellipse((light_x-62, 235, light_x+62, 359), fill=(245, 220, 173, 180 if motif in ("moon","sunrise") else 65))

    # Motif silhouettes and environmental details
    if motif in ("rain", "window"):
        for x in range(65, 660, 115):
            d.rounded_rectangle((x, 130, x+7, 700), radius=3, fill=(185, 207, 220, 55))
        for i in range(42):
            x = (i * 97 + index * 31) % W
            y = (i * 173 + 80) % 780
            d.line((x, y, x-18, y+60), fill=(185, 210, 230, 55), width=2)
        d.rectangle((45, 110, 675, 730), outline=(207, 218, 225, 90), width=5)
        d.line((360, 110, 360, 730), fill=(207, 218, 225, 75), width=4)
    if motif in ("prayer", "dawn"):
        # prayer mat silhouette
        d.polygon([(145, 650), (575, 650), (630, 1040), (90, 1040)], fill=(20, 56, 58, 190), outline=(221, 190, 130, 180))
        d.line((180, 700, 540, 700), fill=(221, 190, 130, 170), width=4)
        for x in range(205, 540, 45):
            d.line((x, 720, x+12, 985), fill=(221, 190, 130, 70), width=2)
    if motif in ("mosque", "moon", "sunrise"):
        # Mosque skyline
        base = 890
        d.rectangle((0, base, W, H), fill=(3, 10, 21, 230))
        for x, width, height in [(65,120,240),(220,105,320),(390,125,260),(560,100,210)]:
            d.rectangle((x, base-height, x+width, base), fill=(4, 11, 22, 235))
            d.polygon([(x-12,base-height),(x+width//2,base-height-65),(x+width+12,base-height)], fill=(4,11,22,235))
            d.rectangle((x+width//2-4,base-height-115,x+width//2+4,base-height-55), fill=(4,11,22,235))
        d.ellipse((270, 690, 450, 880), fill=(4,11,22,245))
        d.rectangle((270, 785, 450, 890), fill=(4,11,22,245))
        d.ellipse((318, 745, 402, 835), fill=(3,9,19,255))
        d.rectangle((318, 790, 402, 890), fill=(3,9,19,255))

    # Brand and scene label
    d.rounded_rectangle((42, 55, 340, 112), radius=22, fill=(8, 15, 27, 130), outline=(230, 204, 158, 120), width=2)
    d.text((62, 68), "DIL • MEHRAAB", font=get_latin_font(25, True), fill=(245, 222, 183, 255))

    # Caption panel
    d.rounded_rectangle((38, 790, 682, 1080), radius=32, fill=(2, 8, 19, 205), outline=(225, 197, 144, 145), width=2)
    f = get_font(43, True)
    lines = textwrap.wrap(caption, width=21)
    heights = [d.textbbox((0,0), line, font=f)[3] for line in lines]
    total = sum(heights) + max(0, len(lines)-1)*22
    y = 935 - total//2
    for line, hh in zip(lines, heights):
        bb = d.textbbox((0,0), line, font=f)
        tw = bb[2]-bb[0]
        d.text(((W-tw)//2, y), line, font=f, fill=(255, 250, 237, 255), stroke_width=1, stroke_fill=(0,0,0,150))
        y += hh + 22

    d.text((45, 1160), "एक छोटी याद-दिहानी", font=get_font(23), fill=(224, 211, 185, 210))
    path = OUT / f"scene_{index+1:02d}.png"
    img.save(path)
    return path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default="When your heart feels heavy, turn back to Allah")
    args = ap.parse_args()
    (OUT / "script.txt").write_text(SCRIPT, encoding="utf-8")
    (OUT / "topic.txt").write_text(args.topic, encoding="utf-8")

    voice = get_voice()
    duration = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(voice)
    ], text=True).strip())
    if duration <= 0:
        raise RuntimeError("OmniVoice audio duration is invalid.")

    scenes = [make_scene(i, cap, motif) for i, (cap, motif) in enumerate(SCENES)]
    per_scene = duration / len(scenes)
    clips = []
    for i, scene in enumerate(scenes):
        clip = OUT / f"clip_{i+1:02d}.mp4"
        frames = max(1, round(per_scene * FPS))
        # Slow Ken Burns zoom with a gentle horizontal drift.
        run([
            "ffmpeg", "-y", "-loop", "1", "-i", str(scene),
            "-vf", f"scale=800:1422,zoompan=z='min(zoom+0.0007,1.08)':x='iw/2-(iw/zoom/2)+{i*2}':y='ih/2-(ih/zoom/2)':d={frames}:s=720x1280:fps={FPS},format=yuv420p",
            "-frames:v", str(frames), "-an", "-c:v", "libx264", "-preset", "ultrafast",
            "-crf", "21", str(clip)
        ])
        clips.append(clip)

    concat = OUT / "clips.txt"
    concat.write_text("".join(f"file '{p.resolve()}'\n" for p in clips), encoding="utf-8")
    silent = OUT / "visuals.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat), "-c", "copy", str(silent)])

    # Very soft, non-musical low ambience under narration.
    final = OUT / "dil-mehraab-omnivoice-short.mp4"
    run([
        "ffmpeg", "-y", "-i", str(silent), "-i", str(voice),
        "-filter_complex", "[1:a]volume=1.0[voice];[0:v]fps=25,format=yuv420p[v]",
        "-map", "[v]", "-map", "[voice]", "-c:v", "libx264", "-preset", "fast",
        "-crf", "21", "-c:a", "aac", "-b:a", "160k", "-shortest",
        "-movflags", "+faststart", str(final)
    ])
    print(f"Created {final}; duration={duration:.2f}s; scenes={len(scenes)}")

if __name__ == "__main__":
    main()
