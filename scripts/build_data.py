#!/usr/bin/env python3
"""Parse per-day GPX tracks into lightweight JSON for the site templates.

Reads gpx/Tour_de_Taiwan_Day_N.gpx (N=1..9), computes a simplified route
polyline (Ramer-Douglas-Peucker) and a resampled/smoothed elevation profile,
merges in the authoritative ride stats and bilingual town names (both
established earlier this session from the Relive video overlays and
reverse-geocoding), and writes data/day-N.json + data/overview.json.

Also extracts a poster frame per day's raw video into img/posters/ via ffmpeg,
for use as <video poster> and overview day-card thumbnails.

Re-run this whenever the GPX files or the STATS/TOWNS tables below change,
then re-run generate_pages.py to refresh the HTML.
"""
import json
import math
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.setrecursionlimit(10000)

ROOT = Path(__file__).resolve().parent.parent
GPX_DIR = ROOT / "assets" / "gpx"
VIDEO_DIR = ROOT / "assets" / "videos"
DATA_DIR = ROOT / "data"
POSTER_DIR = ROOT / "assets" / "img" / "posters"
NS = "{http://www.topografix.com/GPX/1/1}"

RDP_TOLERANCE_M = 4.0
ELEV_RESAMPLE_INTERVAL_M = 100.0
ELEV_SMOOTHING_WINDOW = 5

M_TO_MI = 0.000621371
M_TO_FT = 3.28084

# Authoritative per-day stats, read directly off each Day-N-Yellow.mp4
# Relive overlay card (moving time / avg speed / distance as recorded).
STATS = {
    1: {"time": "4:43:05", "avg_mph": 11.9, "distance_mi": 56.2},
    2: {"time": "5:42:50", "avg_mph": 10.8, "distance_mi": 61.7},
    3: {"time": "5:13:27", "avg_mph": 11.2, "distance_mi": 58.3},
    4: {"time": "6:56:18", "avg_mph": 10.8, "distance_mi": 74.8},
    5: {"time": "4:51:44", "avg_mph": 13.0, "distance_mi": 63.1},
    6: {"time": "6:25:40", "avg_mph": 10.7, "distance_mi": 68.9},
    7: {"time": "5:40:45", "avg_mph": 13.0, "distance_mi": 73.8},
    8: {"time": "3:24:30", "avg_mph": 12.9, "distance_mi": 43.9},
    9: {"time": "4:22:18", "avg_mph": 11.5, "distance_mi": 50.1},
}

OVERVIEW_STATS = {"time": "75:12:39", "avg_mph": 8.2, "distance_mi": 618.1}

# Bilingual start/end town names, reverse-geocoded from each day's first/last
# GPX trackpoint (Nominatim), user-approved as-is. "city" (with pinyin) is
# the bare place name used for the big day-title heading. "full" keeps the
# original combined city+district/county name, still used for the meta
# description tags and the route-map caption.
LOCATIONS = {
    "taipei": {
        "full": {"zh": "台北市信義區", "en": "Taipei (Xinyi District)"},
        "city": {"zh": "台北", "en": "Taipei", "pinyin": "táiběi"},
    },
    "hsinchu": {
        "full": {"zh": "新竹市東區", "en": "Hsinchu City (East District)"},
        "city": {"zh": "新竹", "en": "Hsinchu", "pinyin": "xīnzhú"},
    },
    "taichung": {
        "full": {"zh": "台中市西屯區", "en": "Taichung City (Xitun District)"},
        "city": {"zh": "台中", "en": "Taichung", "pinyin": "táizhōng"},
    },
    "chiayi": {
        "full": {"zh": "嘉義市西區", "en": "Chiayi City (West District)"},
        "city": {"zh": "嘉義", "en": "Chiayi", "pinyin": "jiāyì"},
    },
    "kaohsiung": {
        "full": {"zh": "高雄市鹽埕區", "en": "Kaohsiung City (Yancheng District)"},
        "city": {"zh": "高雄", "en": "Kaohsiung", "pinyin": "gāoxióng"},
    },
    "hengchun": {
        "full": {"zh": "屏東縣恆春鎮", "en": "Hengchun Township, Pingtung County"},
        "city": {"zh": "恆春", "en": "Hengchun", "pinyin": "héngchūn"},
    },
    # Officially Beinan Township, but Zhiben (the hot-springs area) is the
    # name riders actually recognize, so it's the city label used here.
    "zhiben": {
        "full": {"zh": "台東縣卑南鄉", "en": "Beinan Township, Taitung County"},
        "city": {"zh": "知本", "en": "Zhiben", "pinyin": "zhīběn"},
    },
    "ruisui": {
        "full": {"zh": "花蓮縣瑞穗鄉", "en": "Ruisui Township, Hualien County"},
        "city": {"zh": "瑞穗", "en": "Ruisui", "pinyin": "ruìsuì"},
    },
    "hualien": {
        "full": {"zh": "花蓮市", "en": "Hualien City"},
        "city": {"zh": "花蓮", "en": "Hualien", "pinyin": "huālián"},
    },
}

# The loop, in ride order — day N starts where day N-1 ended, so each stop is
# defined once in LOCATIONS and referenced twice here instead of duplicated.
ROUTE_ORDER = [
    "taipei", "hsinchu", "taichung", "chiayi", "kaohsiung",
    "hengchun", "zhiben", "ruisui", "hualien",
]

TOWNS = {
    n: {
        "start": LOCATIONS[ROUTE_ORDER[n - 1]],
        "end": LOCATIONS[ROUTE_ORDER[n % 9]],
    }
    for n in range(1, 10)
}


def haversine_m(a, b):
    lat1, lon1 = a
    lat2, lon2 = b
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(x))


def parse_gpx(path):
    tree = ET.parse(path)
    root = tree.getroot()
    pts = []
    for trkpt in root.iter(NS + "trkpt"):
        lat = float(trkpt.get("lat"))
        lon = float(trkpt.get("lon"))
        ele_el = trkpt.find(NS + "ele")
        ele = float(ele_el.text) if ele_el is not None else 0.0
        pts.append((lat, lon, ele))
    return pts


def to_local_xy(pts):
    """Equirectangular projection to meters, local to this track's mean latitude."""
    lat0 = math.radians(sum(p[0] for p in pts) / len(pts))
    xs, ys = [], []
    for lat, lon, _ in pts:
        x = math.radians(lon) * math.cos(lat0) * 6371000.0
        y = math.radians(lat) * 6371000.0
        xs.append(x)
        ys.append(y)
    return xs, ys


def rdp(points, tolerance):
    """Ramer-Douglas-Peucker simplification. points: list of (x, y). Returns
    indices into the original list to keep."""

    def perp_dist(pt, start, end):
        if start == end:
            return math.hypot(pt[0] - start[0], pt[1] - start[1])
        x0, y0 = pt
        x1, y1 = start
        x2, y2 = end
        num = abs((y2 - y1) * x0 - (x2 - x1) * y0 + x2 * y1 - y2 * x1)
        den = math.hypot(y2 - y1, x2 - x1)
        return num / den

    def simplify(idx_range):
        start_i, end_i = idx_range[0], idx_range[-1]
        if end_i <= start_i + 1:
            return [start_i, end_i]
        start, end = points[start_i], points[end_i]
        max_dist = -1.0
        max_i = start_i
        for i in idx_range[1:-1]:
            d = perp_dist(points[i], start, end)
            if d > max_dist:
                max_dist = d
                max_i = i
        if max_dist > tolerance:
            left = simplify(list(range(start_i, max_i + 1)))
            right = simplify(list(range(max_i, end_i + 1)))
            return left[:-1] + right
        return [start_i, end_i]

    return simplify(list(range(len(points))))


def simplify_route(pts, tolerance_m):
    xs, ys = to_local_xy(pts)
    xy = list(zip(xs, ys))
    keep_idx = rdp(xy, tolerance_m)
    return [[round(pts[i][0], 5), round(pts[i][1], 5)] for i in keep_idx]


MIN_CLIMB_GRADIENT_PCT = 2.5
MIN_CLIMB_GAIN_M = 20.0
MIN_CLIMB_LENGTH_M = 500.0
CLIMB_MERGE_GAP_M = 250.0


def detect_climbs(sample_dists, smoothed):
    """Find sustained-climb segments in a resampled/smoothed elevation
    profile: contiguous stretches at or above MIN_CLIMB_GRADIENT_PCT,
    merging stretches separated by a short flat/rolling gap, then dropping
    anything too short or too shallow to matter. Returns climbs sorted by
    where they start, each with its own average gradient (for the badge
    list) plus start/end distance (for shading the matching band on the
    elevation SVG)."""
    grades = []
    for i in range(len(smoothed) - 1):
        dd = sample_dists[i + 1] - sample_dists[i]
        de = smoothed[i + 1] - smoothed[i]
        grades.append((de / dd * 100.0) if dd > 0 else 0.0)

    raw_runs = []
    i = 0
    while i < len(grades):
        if grades[i] >= MIN_CLIMB_GRADIENT_PCT:
            j = i
            while j < len(grades) and grades[j] >= MIN_CLIMB_GRADIENT_PCT:
                j += 1
            raw_runs.append([i, j])
            i = j
        else:
            i += 1

    merged_runs = []
    for run in raw_runs:
        if merged_runs and (sample_dists[run[0]] - sample_dists[merged_runs[-1][1]]) <= CLIMB_MERGE_GAP_M:
            merged_runs[-1][1] = run[1]
        else:
            merged_runs.append(run)

    climbs = []
    for start_i, end_i in merged_runs:
        length_m = sample_dists[end_i] - sample_dists[start_i]
        gain_m = smoothed[end_i] - smoothed[start_i]
        if length_m < MIN_CLIMB_LENGTH_M or gain_m < MIN_CLIMB_GAIN_M:
            continue
        climbs.append({
            "start_mi": round(sample_dists[start_i] * M_TO_MI, 2),
            "end_mi": round(sample_dists[end_i] * M_TO_MI, 2),
            "length_mi": round(length_m * M_TO_MI, 2),
            "length_km": round(length_m / 1000.0, 2),
            "gain_m": round(gain_m),
            "gain_ft": round(gain_m * M_TO_FT),
            "avg_gradient_pct": round(gain_m / length_m * 100.0, 1),
        })
    return climbs


def elevation_profile(pts, interval_m, smoothing_window):
    cum = [0.0]
    for a, b in zip(pts, pts[1:]):
        cum.append(cum[-1] + haversine_m(a[:2], b[:2]))
    total = cum[-1]

    n_samples = max(2, int(total // interval_m) + 1)
    sample_dists = [i * interval_m for i in range(n_samples)]
    if sample_dists[-1] < total:
        sample_dists.append(total)

    eles = [p[2] for p in pts]
    resampled = []
    j = 0
    for d in sample_dists:
        while j < len(cum) - 2 and cum[j + 1] < d:
            j += 1
        d0, d1 = cum[j], cum[j + 1] if j + 1 < len(cum) else cum[j]
        e0, e1 = eles[j], eles[j + 1] if j + 1 < len(eles) else eles[j]
        if d1 > d0:
            t = (d - d0) / (d1 - d0)
            e = e0 + t * (e1 - e0)
        else:
            e = e0
        resampled.append(e)

    # simple centered moving-average smoothing
    smoothed = []
    half = smoothing_window // 2
    for i in range(len(resampled)):
        lo = max(0, i - half)
        hi = min(len(resampled), i + half + 1)
        window = resampled[lo:hi]
        smoothed.append(sum(window) / len(window))

    gain = loss = 0.0
    for a, b in zip(smoothed, smoothed[1:]):
        d = b - a
        if d > 0:
            gain += d
        else:
            loss += -d

    profile = [
        {"d_mi": round(d * M_TO_MI, 2), "ele_m": round(e, 1)}
        for d, e in zip(sample_dists, smoothed)
    ]
    climbs = detect_climbs(sample_dists, smoothed)
    climb_gain = sum(c["gain_m"] for c in climbs)
    climb_length = sum(c["length_km"] * 1000.0 for c in climbs)
    avg_climb_gradient_pct = round(climb_gain / climb_length * 100.0, 1) if climb_length else None
    return {
        "profile": profile,
        "gain_m": round(gain, 1),
        "loss_m": round(loss, 1),
        "gain_ft": round(gain * M_TO_FT),
        "loss_ft": round(loss * M_TO_FT),
        "min_m": round(min(eles), 1),
        "max_m": round(max(eles), 1),
        "min_ft": round(min(eles) * M_TO_FT),
        "max_ft": round(max(eles) * M_TO_FT),
        "climbs": climbs,
        "avg_climb_gradient_pct": avg_climb_gradient_pct,
    }


def extract_poster(video_path, out_path, timestamp="00:00:05", width=800):
    if out_path.exists():
        return
    out_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-ss", timestamp,
            "-i", str(video_path),
            "-frames:v", "1",
            "-vf", f"scale={width}:-1",
            str(out_path),
        ],
        check=True,
    )


def build_day(n):
    pts = parse_gpx(GPX_DIR / f"Tour_de_Taiwan_Day_{n}.gpx")
    route = simplify_route(pts, RDP_TOLERANCE_M)
    elevation = elevation_profile(pts, ELEV_RESAMPLE_INTERVAL_M, ELEV_SMOOTHING_WINDOW)
    data = {
        "day": n,
        "stats": STATS[n],
        "towns": TOWNS[n],
        "elevation": elevation,
        "route": route,
        "route_point_count_raw": len(pts),
    }
    (DATA_DIR / f"day-{n}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2))
    print(f"day {n}: {len(pts)} raw pts -> {len(route)} route pts, "
          f"gain {elevation['gain_ft']}ft / loss {elevation['loss_ft']}ft")
    return data


def build_overview(day_data):
    days = [{"day": d["day"], "route": d["route"], "towns": d["towns"]} for d in day_data]
    data = {"stats": OVERVIEW_STATS, "days": days}
    (DATA_DIR / "overview.json").write_text(json.dumps(data, ensure_ascii=False, indent=2))
    print("overview.json written")


def build_posters():
    for n in range(1, 10):
        extract_poster(VIDEO_DIR / f"Day-{n}.mp4", POSTER_DIR / f"day-{n}.jpg")
        extract_poster(VIDEO_DIR / f"Day-{n}-Yellow.mp4", POSTER_DIR / f"day-{n}-yellow.jpg", timestamp="00:00:02.5")
    extract_poster(VIDEO_DIR / "Round-the-Island.mp4", POSTER_DIR / "overview.jpg", timestamp="00:00:10")
    print("poster frames extracted")


def main():
    DATA_DIR.mkdir(exist_ok=True)
    day_data = [build_day(n) for n in range(1, 10)]
    build_overview(day_data)
    build_posters()


if __name__ == "__main__":
    main()
