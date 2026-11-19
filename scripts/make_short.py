#!/usr/bin/env python3
"""Create a no-API DIL•MEHRAAB Hindi Shorts test video."""
import argparse, os, subprocess, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H = 720, 1280
OUT = Path("output")
OUT.mkdir(exist_ok=True)
SCRIPT = ("कभी ऐसा लगा है कि दिल पर बोझ है, और किसी से कुछ कह भी नहीं पाते? "
"ऐसे वक़्त में, अपने रब की तरफ़ लौट आइए। अल्लाह को याद कीजिए, उससे दुआ कीजिए, "
"और नमाज़ में अपना दिल खोल दीजिए। मुश्किल हमेशा नहीं रहती। "
"अल्लाह की रहमत से मायूस मत होइए। जब दिल भारी हो, तो अल्लाह की तरफ़ लौट आइए।")
CAPTIONS = ["कभी ऐसा लगा है कि दिल पर बोझ है?", "अपने रब की तरफ़ लौट आइए।",
"अल्लाह को याद कीजिए, उससे दुआ कीजिए।", "अल्लाह की रहमत से मायूस मत होइए।"]
PALETTES = [((8,16,35),(31,54,84)),((12,23,42),(34,76,82)),((17,22,43),(63,52,87)),((9,20,37),(34,64,74))]

def font(size, bold=False):
    p = "/usr/share/fonts/truetype/noto/NotoSansDevanagari-" + ("Bold" if bold else "Regular") + ".ttf"
    if not os.path.exists(p): p = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    return ImageFont.truetype(p, size)

def make_slide(i, caption):
    top, bottom = PALETTES[i]
    im = Image.new("RGB",(W,H)); px=im.load()
    for y in range(H):
        t=y/(H-1); c=tuple(int(top[k]*(1-t)+bottom[k]*t) for k in range(3))
        for x in range(W): px[x,y]=c
    d=ImageDraw.Draw(im,"RGBA")
    d.ellipse((430,170,690,430),fill=(206,183,130,22))
    d.ellipse((485,135,720,380),fill=(*top,255))
    d.ellipse((65,250,655,840),outline=(218,199,153,45),width=3)
    d.ellipse((110,295,610,795),outline=(218,199,153,24),width=2)
    base=1000; d.rectangle((0,base,W,H),fill=(5,12,26,150))
    for x,w,h in [(35,100,180),(160,120,250),(315,90,160),(440,125,220),(600,90,145)]:
        d.rectangle((x,base-h,x+w,base),fill=(4,11,23,180))
        d.polygon([(x-8,base-h),(x+w//2,base-h-55),(x+w+8,base-h)],fill=(4,11,23,180))
    d.rounded_rectangle((48,60,300,118),radius=24,fill=(224,193,130,35),outline=(224,193,130,90),width=2)
    d.text((68,72),"DIL • MEHRAAB",font=font(25,True),fill=(246,224,181,255))
    d.rounded_rectangle((48,720,672,955),radius=30,fill=(3,9,22,190),outline=(224,193,130,100),width=2)
    lines=textwrap.wrap(caption,width=24); f=font(43,True)
    heights=[d.textbbox((0,0),s,font=f)[3] for s in lines]; y=837-(sum(heights)+(len(lines)-1)*20)//2
    for s,lh in zip(lines,heights):
        tw=d.textbbox((0,0),s,font=f)[2]
        d.text(((W-tw)//2,y),s,font=f,fill=(255,250,235,255),stroke_width=1,stroke_fill=(0,0,0,100)); y+=lh+20
    d.text((48,1150),"एक छोटी याद-दिहानी",font=font(22),fill=(222,211,187,220))
    p=OUT/f"scene_{i+1}.png"; im.save(p); return p

def run(cmd): subprocess.run(cmd,check=True)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--topic",default="When your heart feels heavy, turn back to Allah"); topic=ap.parse_args().topic
    (OUT/"script.txt").write_text(SCRIPT,encoding="utf-8"); (OUT/"topic.txt").write_text(topic,encoding="utf-8")
    # Natural Hindi neural voice via Edge TTS (no API key; requires internet access).
    run(["python","-m","edge_tts","--voice","hi-IN-MadhurNeural","--rate","+0%","--text",SCRIPT,"--write-media",str(OUT/"voice.mp3")])
    slides=[make_slide(i,c) for i,c in enumerate(CAPTIONS)]
    concat=OUT/"slides.txt"
    with concat.open("w",encoding="utf-8") as f:
        for p in slides: f.write(f"file '{p.resolve()}'\nduration 7\n")
        f.write(f"file '{slides[-1].resolve()}'\n")
    run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(concat),"-i",str(OUT/"voice.mp3"),
    "-vf","scale=720:1280,fps=25,format=yuv420p","-c:v","libx264","-preset","ultrafast","-crf","25",
    "-c:a","aac","-b:a","128k","-shortest","-movflags","+faststart",str(OUT/"dil-mehraab-test-short.mp4")])
    print("Created:",OUT/"dil-mehraab-test-short.mp4")

if __name__=="__main__": main()
