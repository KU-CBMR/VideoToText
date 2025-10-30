#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import sys
import subprocess
import tempfile
import argparse
from datetime import datetime
from pathlib import Path

from tqdm import tqdm
from openai import OpenAI

client = OpenAI(api_key)




try:
    from docx import Document
    from docx.shared import Pt
except ImportError:
    Document = None 

def run_cmd(cmd):
   
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Failed: {' '.join(cmd)}\n{proc.stderr}")
    return proc.stdout

def extract_mp3(input_video: Path, out_dir: Path) -> Path:
    out_mp3 = out_dir / (input_video.stem + ".mp3")
    cmd = [
        "ffmpeg",
        "-y",           
        "-i", str(input_video),
        "-vn",           
        "-acodec", "libmp3lame",
        "-q:a", "2",     
        str(out_mp3)
    ]
    run_cmd(cmd)
    return out_mp3

def transcribe_with_openai(audio_path: Path, model: str, language: str = None, prompt: str = None) -> str:
   
    # client = OpenAI()


    with open(audio_path, "rb") as f:
        kwargs = {
            "model": model,
            "file": f,
            "response_format": "text", 
        }
        if language:
            kwargs["language"] = language
        if prompt:
            kwargs["prompt"] = prompt

    
        resp = client.audio.transcriptions.create(**kwargs)

        text = resp if isinstance(resp, str) else getattr(resp, "text", "")
        return text.strip()

def save_markdown(text: str, output_path: Path, title: str):
    output_path.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    md = f"# {title}\n\n> time:{ts}\n\n{text}\n"
    output_path.write_text(md, encoding="utf-8")

def save_docx(text: str, output_path: Path, title: str):
    if Document is None:
        raise RuntimeError("please: pip install python-docx")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
   
    p = doc.add_paragraph()
    run = p.add_run(title)
    run.font.size = Pt(18)
   
    p = doc.add_paragraph(f"Time:{datetime.now().strftime('%Y-%m-%d %H:%M')}")
    p.style = doc.styles['Normal']
   
    for para in text.split("\n"):
        doc.add_paragraph(para)
    doc.save(str(output_path))

def main():
    parser = argparse.ArgumentParser(
        description="MP3->OpenAI->MD/Word"
    )
    parser.add_argument("input", help="Input movie.mp4")
    parser.add_argument("--model", default="whisper-1",
                        help="OpenAI model, whisper-1")
    parser.add_argument("--language", default=None,
                        help="en")
    parser.add_argument("--prompt", default=None,
                        help="")
    parser.add_argument("--outdir", default="transcripts", help="output path: transcripts")
    parser.add_argument("--md", action="store_true", help="Output Markdown (.md)")
    parser.add_argument("--docx", action="store_true", help="Output Word (.docx)")

    args = parser.parse_args()

    video = Path(args.input).expanduser().resolve()
    if not video.exists():
        print(f"Can't find:{video}")
        sys.exit(1)

    if not args.md and not args.docx:
        
        args.md = True

    try:
        run_cmd(["ffmpeg", "-version"])
    except Exception:
        print("Can't find ffmpeg, please install (macOS: brew install ffmpeg / Ubuntu: apt-get install ffmpeg)")
        sys.exit(1)

    outdir = Path(args.outdir).expanduser().resolve()
    outdir.mkdir(parents=True, exist_ok=True)

    title = f" - {video.stem}"
 
    with tempfile.TemporaryDirectory() as td:
        tmp_dir = Path(td)
        mp3_path = extract_mp3(video, tmp_dir)
        print(f"   MP3:{mp3_path.name}")

       
        text = transcribe_with_openai(mp3_path, model=args.model, language=args.language, prompt=args.prompt)
        if not text:
            print("Failed")
            sys.exit(2)

    print("3) export")
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    base = outdir / f"{video.stem}_{timestamp}"

    if args.md:
        md_path = base.with_suffix(".md")
        save_markdown(text, md_path, title)
        print(f"   ✅ Done Markdown:{md_path}")

    if args.docx:
        try:
            docx_path = base.with_suffix(".docx")
            save_docx(text, docx_path, title)
            print(f"   ✅ Done Word:{docx_path}")
        except RuntimeError as e:
            print(f"   ⚠️ Word failed:{e}")

    print("Finished!")

if __name__ == "__main__":
    main()
