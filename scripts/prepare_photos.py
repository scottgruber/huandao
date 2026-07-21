#!/usr/bin/env python3
"""Prepare curated personal photos (chalkboard route boards, and later the
giant-photos/media shortlists) into web-sized images under img/.

Run after picking source files from media/day-N/ or giant-photos/day-N/.
Output is committed to the repo like the other generated assets.
"""
from pathlib import Path
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
MEDIA_DIR = ROOT / "media"
OUT_DIR = ROOT / "assets" / "img" / "day-boards"
MAX_WIDTH = 1600

# Each day's hand-written route chalkboard, identified and confirmed by the user.
CHALKBOARDS = {
    1: "day-1/taiwan-huan-dao-sg-day-1-011.jpeg",
    2: "day-2/taiwan-huan-dao-sg-day-2-003.jpeg",
    3: "day-3/taiwan-huan-dao-sg-day-3-002.jpeg",
    4: "day-4/taiwan-huan-dao-sg-day-4-002.jpeg",
    5: "day-5/taiwan-huan-dao-sg-day-5-016.jpeg",
    6: "day-6/taiwan-huan-dao-sg-day-6-004.jpeg",
    7: "day-7/taiwan-huan-dao-sg-day-7-004.jpeg",
    8: "day-8/taiwan-huan-dao-sg-day-8-002.jpeg",
    9: "day-9/taiwan-huan-dao-sg-day-9-011.jpeg",
}


def prepare_board(day, rel_path):
    src = MEDIA_DIR / rel_path
    im = Image.open(src)
    im = ImageOps.exif_transpose(im)
    if im.width > MAX_WIDTH:
        h = int(im.height * MAX_WIDTH / im.width)
        im = im.resize((MAX_WIDTH, h), Image.LANCZOS)
    out = OUT_DIR / f"day-{day}-board.jpg"
    im.convert("RGB").save(out, quality=85, optimize=True)
    print(f"day {day}: {src.name} -> {out.name} ({im.width}x{im.height})")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for day, rel_path in CHALKBOARDS.items():
        prepare_board(day, rel_path)


if __name__ == "__main__":
    main()
