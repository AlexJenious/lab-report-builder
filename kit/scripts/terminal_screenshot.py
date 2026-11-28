"""Render REAL terminal output as a terminal-looking PNG for the report.

Run a command and capture it:
  python terminal_screenshot.py --cmd "npm test" --cwd <project> --out shots/tests.png
Render output you already have (e.g. saved from a previous run):
  python terminal_screenshot.py --text-file output.txt --prompt "npm test" --out shots/tests.png

Never type or invent the output: it must come from a real run.
"""
import argparse
import os
import re
import subprocess
import sys
import textwrap

from PIL import Image, ImageDraw, ImageFont

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07")
FONT_CANDIDATES = [
    "C:/Windows/Fonts/consola.ttf",
    "C:/Windows/Fonts/cour.ttf",
    "/System/Library/Fonts/Menlo.ttc",
    "/System/Library/Fonts/Monaco.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
]
THEMES = {
    "dark": {"bg": (30, 31, 34), "fg": (204, 204, 204), "prompt": (106, 190, 255), "title": (55, 56, 60)},
    "light": {"bg": (250, 250, 250), "fg": (40, 40, 40), "prompt": (0, 102, 204), "title": (225, 225, 225)},
}


def load_font(size, custom=None):
    if custom:
        return ImageFont.truetype(custom, size)
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def run_command(cmd, cwd, timeout):
    proc = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, timeout=timeout)
    out = proc.stdout + (b"\n" + proc.stderr if proc.stderr else b"")
    for enc in ("utf-8", "cp866", "cp1251", "latin-1"):
        try:
            return out.decode(enc), proc.returncode
        except UnicodeDecodeError:
            continue
    return out.decode("utf-8", "replace"), proc.returncode


def render(lines, prompt_line, out, theme, font_size, cols, title, font_path=None):
    colors = THEMES[theme]
    font = load_font(font_size, font_path)
    wrapped = []
    if prompt_line:
        wrapped.append(("prompt", prompt_line))
    for line in lines:
        line = line.expandtabs(4)
        for part in textwrap.wrap(line, cols, replace_whitespace=False, drop_whitespace=False) or [""]:
            wrapped.append(("out", part))
    bbox = font.getbbox("M")
    char_w = max(bbox[2] - bbox[0], 1)
    line_h = int(font_size * 1.45)
    pad = 16
    bar = 28 if title is not None else 0
    width = pad * 2 + char_w * min(cols, max((len(t) for _, t in wrapped), default=10))
    width = max(width, 420)
    height = bar + pad * 2 + line_h * len(wrapped)
    img = Image.new("RGB", (width, height), colors["bg"])
    draw = ImageDraw.Draw(img)
    if bar:
        draw.rectangle([0, 0, width, bar], fill=colors["title"])
        for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
            draw.ellipse([12 + i * 20, 9, 24 + i * 20, 21], fill=c)
        if title:
            draw.text((80, 6), title, font=load_font(13), fill=colors["fg"])
    y = bar + pad
    for kind, text in wrapped:
        draw.text((pad, y), text, font=font, fill=colors["prompt"] if kind == "prompt" else colors["fg"])
        y += line_h
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    img.save(out)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--cmd", help="command to run; its real output is rendered")
    src.add_argument("--text-file", help="file with real captured output")
    ap.add_argument("--cwd", default=".")
    ap.add_argument("--prompt", help="command line shown at the top (defaults to --cmd)")
    ap.add_argument("--shell-prompt", default=None, help='prompt prefix, e.g. "PS C:\\project>" or "$"')
    ap.add_argument("--out", required=True)
    ap.add_argument("--theme", choices=sorted(THEMES), default="dark")
    ap.add_argument("--font-size", type=int, default=16)
    ap.add_argument("--cols", type=int, default=110)
    ap.add_argument("--max-lines", type=int, default=60, help="keep the last N lines (long logs)")
    ap.add_argument("--title", default=None, help="window title bar text; omit for no title bar")
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--font", help="path to a monospace .ttf/.ttc that has the glyphs of the output's language (CJK, Arabic, ...)")
    args = ap.parse_args()

    if args.cmd:
        text, code = run_command(args.cmd, args.cwd, args.timeout)
        print(f"command exit code: {code}")
    else:
        with open(args.text_file, encoding="utf-8", errors="replace") as f:
            text = f.read()
    text = ANSI_RE.sub("", text).replace("\r\n", "\n")
    text = "\n".join(line.split("\r")[-1] for line in text.split("\n"))
    lines = text.rstrip("\n").split("\n")
    if len(lines) > args.max_lines:
        lines = ["..."] + lines[-args.max_lines:]
    shown = args.prompt or args.cmd
    if shown:
        prefix = args.shell_prompt if args.shell_prompt is not None else ("PS " + os.path.abspath(args.cwd) + ">" if os.name == "nt" else "$")
        shown = f"{prefix} {shown}".strip()
    render(lines, shown, args.out, args.theme, args.font_size, args.cols, args.title, args.font)
    print(f"saved: {args.out} ({len(lines)} lines)")


if __name__ == "__main__":
    main()
