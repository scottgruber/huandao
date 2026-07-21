#!/usr/bin/env python3
"""Build labeled contact-sheet montages of each day's combined picks
(giant-photos/dayN/picks + media/day-N/picks) for visual curation review.
Not part of the site build; output goes to a scratch directory.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "contact-sheets"

THUMB_W, THUMB_H = 220, 165
COLS = 8
LABEL_H = 22
PAD = 4


def gather(day):
    items = []
    gp = ROOT / "giant-photos" / f"day{day}" / "picks"
    for p in sorted(gp.glob("*.JPG")):
        items.append(("giant", p))
    md = ROOT / "media" / f"day-{day}" / "picks"
    for p in sorted(md.glob("*.jpeg")):
        items.append(("media", p))
    return items


def make_thumb(path):
    im = Image.open(path)
    im = ImageOps.exif_transpose(im)
    im = ImageOps.fit(im, (THUMB_W, THUMB_H), Image.LANCZOS)
    return im


def build_sheet(day, items):
    rows = (len(items) + COLS - 1) // COLS
    cell_w = THUMB_W + PAD * 2
    cell_h = THUMB_H + LABEL_H + PAD * 2
    sheet = Image.new("RGB", (cell_w * COLS, cell_h * rows), "white")
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 13)
    except Exception:
        font = ImageFont.load_default()

    for i, (source, path) in enumerate(items):
        col = i % COLS
        row = i // COLS
        x0 = col * cell_w + PAD
        y0 = row * cell_h + PAD
        thumb = make_thumb(path)
        sheet.paste(thumb, (x0, y0))
        label = f"{i+1}:{source[0]}"
        draw.rectangle([x0, y0 + THUMB_H, x0 + THUMB_W, y0 + THUMB_H + LABEL_H], fill="black")
        draw.text((x0 + 3, y0 + THUMB_H + 3), label, fill="white", font=font)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"day-{day}-contact-sheet.jpg"
    sheet.save(out_path, quality=80, optimize=True)
    print(f"day {day}: {len(items)} picks -> {out_path}")
    # also write an index so the reviewer can map number -> file
    idx_path = OUT_DIR / f"day-{day}-index.txt"
    idx_path.write_text("\n".join(f"{i+1}\t{source}\t{path.relative_to(ROOT)}" for i, (source, path) in enumerate(items)))


def main():
    for day in range(1, 10):
        items = gather(day)
        if items:
            build_sheet(day, items)


if __name__ == "__main__":
    main()
