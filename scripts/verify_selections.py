#!/usr/bin/env python3
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
SCRATCH = Path(sys.argv[1])
sel = json.loads((SCRATCH / "selections.json").read_text())

THUMB_W, THUMB_H = 220, 165
COLS = 8
LABEL_H = 22
PAD = 4


def make_thumb(path):
    im = Image.open(path)
    im = ImageOps.exif_transpose(im)
    return ImageOps.fit(im, (THUMB_W, THUMB_H), Image.LANCZOS)


def main():
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 13)
    except Exception:
        font = ImageFont.load_default()

    for day, nums in sel.items():
        idx_lines = (SCRATCH / "contact-sheets" / f"day-{day}-index.txt").read_text().splitlines()
        lookup = {}
        for line in idx_lines:
            n, source, relpath = line.split("\t")
            lookup[int(n)] = (source, ROOT / relpath)

        items = [lookup[n] for n in nums]
        rows = (len(items) + COLS - 1) // COLS
        cell_w = THUMB_W + PAD * 2
        cell_h = THUMB_H + LABEL_H + PAD * 2
        sheet = Image.new("RGB", (cell_w * COLS, cell_h * rows), "white")
        draw = ImageDraw.Draw(sheet)

        for i, (source, path) in enumerate(items):
            col = i % COLS
            row = i // COLS
            x0 = col * cell_w + PAD
            y0 = row * cell_h + PAD
            sheet.paste(make_thumb(path), (x0, y0))
            draw.rectangle([x0, y0 + THUMB_H, x0 + THUMB_W, y0 + THUMB_H + LABEL_H], fill="black")
            draw.text((x0 + 3, y0 + THUMB_H + 3), f"{i+1}", fill="white", font=font)

        out_path = SCRATCH / f"day-{day}-selected.jpg"
        sheet.save(out_path, quality=82, optimize=True)
        print(f"day {day}: {len(items)} selected -> {out_path}")


if __name__ == "__main__":
    main()
