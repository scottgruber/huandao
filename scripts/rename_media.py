#!/usr/bin/env python3
"""One-time rename of media/ files to the taiwan-huan-dao-sg-* pattern.

Orders each day's files by actual capture time (EXIF DateTimeOriginal for
jpegs via PIL, com.apple.quicktime.creationdate for movs via ffprobe,
falling back to file mtime), then renames sequentially. The matching copy
inside each day's picks/ subfolder is renamed to the same new name as its
top-level counterpart. Writes media/RENAME_MANIFEST.json (old -> new
relative path) for reference.
"""
import json
import subprocess
from datetime import datetime
from pathlib import Path

from PIL import Image
from PIL.ExifTags import TAGS

ROOT = Path(__file__).resolve().parent.parent
MEDIA_DIR = ROOT / "media"

DATETIME_TAG = next(k for k, v in TAGS.items() if v == "DateTimeOriginal")


def jpeg_capture_time(path):
    try:
        im = Image.open(path)
        exif = im.getexif()
        val = exif.get(DATETIME_TAG)
        if not val:
            # some jpegs store it in the Exif IFD instead of the base IFD
            exif_ifd = exif.get_ifd(0x8769)
            val = exif_ifd.get(DATETIME_TAG)
        if val:
            return datetime.strptime(val, "%Y:%m:%d %H:%M:%S")
    except Exception:
        pass
    return None


def mov_capture_time(path):
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "quiet", "-show_entries", "format_tags", "-of", "json", str(path)],
            capture_output=True, text=True, check=True,
        ).stdout
        tags = json.loads(out).get("format", {}).get("tags", {})
        val = tags.get("com.apple.quicktime.creationdate")
        if val:
            dt = datetime.fromisoformat(val)
            if dt.tzinfo is not None:
                dt = dt.astimezone().replace(tzinfo=None)
            return dt
    except Exception:
        pass
    return None


def capture_time(path):
    ext = path.suffix.lower()
    dt = None
    if ext in (".jpeg", ".jpg"):
        dt = jpeg_capture_time(path)
    elif ext == ".mov":
        dt = mov_capture_time(path)
    if dt is None:
        dt = datetime.fromtimestamp(path.stat().st_mtime)
    return dt


def collect(folder):
    return [p for p in folder.iterdir() if p.is_file() and p.name != ".DS_Store"]


def plan_group(files, prefix):
    dated = sorted(((capture_time(p), p) for p in files), key=lambda t: t[0])
    plan = []
    for i, (dt, p) in enumerate(dated, start=1):
        new_name = f"{prefix}-{i:03d}{p.suffix.lower()}"
        plan.append((p, new_name))
    return plan


def main():
    manifest = []
    renames = []  # (src Path, dst Path) to execute after all names are computed

    for n in range(1, 10):
        day_dir = MEDIA_DIR / f"day-{n}"
        top_files = collect(day_dir)
        prefix = f"taiwan-huan-dao-sg-day-{n}"
        plan = plan_group(top_files, prefix)
        name_map = {old.name: new for old, new in plan}

        for old, new in plan:
            dst = day_dir / new
            renames.append((old, dst))
            manifest.append({"old": str(old.relative_to(ROOT)), "new": str(dst.relative_to(ROOT))})

        picks_dir = day_dir / "picks"
        if picks_dir.is_dir():
            for old in collect(picks_dir):
                new = name_map.get(old.name)
                if new is None:
                    print(f"WARNING: {old} has no top-level match in day-{n}, leaving as-is")
                    continue
                dst = picks_dir / new
                renames.append((old, dst))
                manifest.append({"old": str(old.relative_to(ROOT)), "new": str(dst.relative_to(ROOT))})

    unsorted_dir = MEDIA_DIR / "unsorted"
    top_files = collect(unsorted_dir)
    plan = plan_group(top_files, "taiwan-huan-dao-sg-unsorted")
    for old, new in plan:
        dst = unsorted_dir / new
        renames.append((old, dst))
        manifest.append({"old": str(old.relative_to(ROOT)), "new": str(dst.relative_to(ROOT))})

    # Execute via temp names first to avoid collisions, then final names.
    tmp_suffix = ".renametmp"
    for src, dst in renames:
        src.rename(src.with_name(src.name + tmp_suffix))
    for src, dst in renames:
        src.with_name(src.name + tmp_suffix).rename(dst)

    (MEDIA_DIR / "RENAME_MANIFEST.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    print(f"renamed {len(renames)} files, manifest written to media/RENAME_MANIFEST.json")


if __name__ == "__main__":
    main()
