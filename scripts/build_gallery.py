#!/usr/bin/env python3
"""Resize the hand-curated per-day photo picks (data/gallery-picks.json,
indices into the combined giant-photos/day-N/picks + media/day-N/picks
listing, same order as scripts/build_contact_sheets.py's gather()) into
images/day-N/, and write data/day-N-gallery.json for the day template's
photo grid: a responsive srcset (one file per WIDTHS entry) plus alt text.
Grid cells are a uniform CSS aspect-ratio (see css/editorial.css), so
there's no per-photo layout data to compute here.

Re-run after editing data/gallery-picks.json or data/gallery-alt.json.
"""
import json
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUT_ROOT = ROOT / "assets" / "img"

WIDTHS = (480, 960, 1600)
# .day-gallery is `grid-template-columns: repeat(auto-fit, minmax(30rem, 1fr))`
# inside a 72rem max-width container, so it only ever renders 1 or 2 columns —
# match sizes to that, not a fictitious 3-4 column layout. The single-column
# case can render up to ~950px CSS-wide (just under the 2-column breakpoint),
# which needs ~1900px at 2x DPR — hence the 1600w tier, not just 960w.
SIZES = "(min-width: 64em) 47vw, 94vw"


def gather(day):
    items = []
    gp = ROOT / "giant-photos" / f"day{day}" / "picks"
    for p in sorted(gp.glob("*.JPG")):
        items.append(p)
    md = ROOT / "media" / f"day-{day}" / "picks"
    for p in sorted(md.glob("*.jpeg")):
        items.append(p)
    return items


def save_width(im, target_w, out_path):
    if im.width > target_w:
        h = round(im.height * target_w / im.width)
        im_out = im.resize((target_w, h), Image.LANCZOS)
    else:
        im_out = im
    im_out.convert("RGB").save(out_path, quality=82, optimize=True)
    return im_out.width, im_out.height


def main():
    picks = json.loads((DATA_DIR / "gallery-picks.json").read_text())
    alts = json.loads((DATA_DIR / "gallery-alt.json").read_text())

    for day_str, nums in picks.items():
        day = int(day_str)
        alt_map = {n: text for n, text in alts[day_str]}
        source_items = gather(day)
        out_dir = OUT_ROOT / f"day-{day}"
        out_dir.mkdir(parents=True, exist_ok=True)

        entries = []
        for i, n in enumerate(nums, start=1):
            src = source_items[n - 1]
            im = ImageOps.exif_transpose(Image.open(src))

            srcset_parts = []
            for w in WIDTHS:
                name = f"day-{day}-{i:03d}-{w}w.jpg"
                width, height = save_width(im, w, out_dir / name)
                srcset_parts.append(f"assets/img/day-{day}/{name} {w}w")

            largest_name = f"day-{day}-{i:03d}-{WIDTHS[-1]}w.jpg"
            entries.append({
                "src": f"assets/img/day-{day}/{largest_name}",
                "srcset": ", ".join(srcset_parts),
                "sizes": SIZES,
                "width": width,
                "height": height,
                "alt": alt_map[n],
            })

        (DATA_DIR / f"day-{day}-gallery.json").write_text(json.dumps(entries, indent=2, ensure_ascii=False))
        print(f"day {day}: {len(entries)} photos -> assets/img/day-{day}/")


if __name__ == "__main__":
    main()
