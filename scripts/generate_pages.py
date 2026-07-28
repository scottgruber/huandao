#!/usr/bin/env python3
"""Render templates/*.jinja + data/*.json into static day-N.html / index.html.

Run after build_data.py (or after editing a template). Output goes to
build/ — a self-contained, directly-servable copy (HTML plus symlinks
to css/, js/, assets/, and the favicon/icons) so `python3 -m http.server
--directory build` previews exactly what gets deployed, at any subpath.
build/ itself is gitignored and fully regeneratable from source.
"""
import json
import math
import os
import shutil
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
TEMPLATES_DIR = ROOT / "templates"
BUILD_DIR = ROOT / "build"


def ensure_build_symlinks():
    """(Re)create build/'s symlinks back to the real, hand-edited/generated
    assets at the repo root, so build/ never holds its own stale copies."""
    BUILD_DIR.mkdir(exist_ok=True)
    links = {
        "css": "../css",
        "js": "../js",
        "assets": "../assets",
        "favicon.ico": "../favicon.ico",
        "icon.png": "../icon.png",
        "icon.svg": "../icon.svg",
    }
    for name, target in links.items():
        link = BUILD_DIR / name
        if link.is_symlink() and os.readlink(link) == target:
            continue
        if link.is_symlink() or link.is_file():
            link.unlink()
        elif link.is_dir():
            shutil.rmtree(link)
        os.symlink(target, link)

DAY_NUMERALS = {
    1: "一", 2: "二", 3: "三", 4: "四", 5: "五",
    6: "六", 7: "七", 8: "八", 9: "九",
}

# Cycling and trip vocabulary for the glossary page. Place names aren't
# listed here — those come straight from each day's towns.start.city
# (data/day-N.json), so there's one source of truth for zh/pinyin/en.
VOCABULARY = [
    {"zh": "環島", "pinyin": "huándǎo", "en": "Ride around Taiwan"},
    {"zh": "地瓜", "pinyin": "dìguā", "en": "Sweet potato — Taiwan's shape-based nickname; finishing the Huandao is jokingly called “riding the whole sweet potato”"},
    {"zh": "番薯", "pinyin": "fānshǔ", "en": "Sweet potato — the Taiwanese/Hoklo term for the same nickname, tied to local identity"},
    {"zh": "寶島", "pinyin": "bǎodǎo", "en": "“Treasure Island” — a common affectionate nickname for Taiwan"},
    {"zh": "福爾摩沙", "pinyin": "fú'ěrmóshā", "en": "Formosa — the historical “beautiful island” name for Taiwan"},
    {"zh": "捷安特", "pinyin": "jiéāntè", "en": "Giant, the bicycle company that ran the tour"},
    {"zh": "腳踏車", "pinyin": "jiǎotàchē", "en": "Bicycle"},
    {"zh": "鐵馬", "pinyin": "tiěmǎ", "en": "“Iron horse” — an old, still-common slang term for bicycle"},
    {"zh": "電輔車", "pinyin": "diànfǔchē", "en": "E-bike (electric-assist bicycle)"},
    {"zh": "單車旅行", "pinyin": "dānchē lǚxíng", "en": "Bike touring"},
    {"zh": "自行車道", "pinyin": "zìxíngchē dào", "en": "Bike path"},
    {"zh": "河濱自行車道", "pinyin": "hébīn zìxíngchē dào", "en": "Riverside bike path"},
    {"zh": "補給", "pinyin": "bǔjǐ", "en": "Food and drink stop"},
    {"zh": "補水", "pinyin": "bǔshuǐ", "en": "Refill water"},
    {"zh": "補胎", "pinyin": "bǔtāi", "en": "Repair a flat tire"},
    {"zh": "爆胎", "pinyin": "bàotāi", "en": "Flat tire"},
    {"zh": "打氣", "pinyin": "dǎqì", "en": "Inflate a tire"},
    {"zh": "打卡", "pinyin": "dǎkǎ", "en": "Check in at a scenic spot"},
    {"zh": "上坡", "pinyin": "shàngpō", "en": "Climb"},
    {"zh": "爬坡", "pinyin": "pápō", "en": "Climbing a hill"},
    {"zh": "長坡", "pinyin": "chángpō", "en": "Long climb"},
    {"zh": "陡坡", "pinyin": "dǒupō", "en": "Steep climb"},
    {"zh": "下坡", "pinyin": "xiàpō", "en": "Descent"},
    {"zh": "順風", "pinyin": "shùnfēng", "en": "Tailwind"},
    {"zh": "逆風", "pinyin": "nìfēng", "en": "Headwind"},
    {"zh": "側風", "pinyin": "cèfēng", "en": "Crosswind"},
    {"zh": "配速", "pinyin": "pèisù", "en": "Pace"},
    {"zh": "放慢速度", "pinyin": "fàngmàn sùdù", "en": "Slow down"},
    {"zh": "輕鬆騎", "pinyin": "qīngsōng qí", "en": "Easy ride"},
    {"zh": "巡航速度", "pinyin": "xúnháng sùdù", "en": "Cruising speed"},
    {"zh": "休息一下", "pinyin": "xiūxi yíxià", "en": "Take a break"},
    {"zh": "騎多遠？", "pinyin": "qí duō yuǎn?", "en": "How far are you riding?"},
    {"zh": "還有幾公里？", "pinyin": "hái yǒu jǐ gōnglǐ?", "en": "How many kilometers left?"},
    {"zh": "今天騎到哪裡？", "pinyin": "jīntiān qí dào nǎlǐ?", "en": "Where are you riding today?"},
    {"zh": "今天住哪裡？", "pinyin": "jīntiān zhù nǎlǐ?", "en": "Where are you staying tonight?"},
    {"zh": "民宿", "pinyin": "mínsù", "en": "Guesthouse"},
    {"zh": "青年旅館", "pinyin": "qīngnián lǚguǎn", "en": "Hostel"},
    {"zh": "單車友善", "pinyin": "dānchē yǒushàn", "en": "Bike friendly"},
    {"zh": "單車停放區", "pinyin": "dānchē tíngfàng qū", "en": "Bicycle parking"},
    {"zh": "超商", "pinyin": "chāoshāng", "en": "Convenience store"},
    {"zh": "超商補給", "pinyin": "chāoshāng bǔjǐ", "en": "Convenience store snack stop"},
    {"zh": "車店", "pinyin": "chēdiàn", "en": "Bike shop"},
    {"zh": "車友", "pinyin": "chēyǒu", "en": "Fellow cyclist"},
    {"zh": "車隊", "pinyin": "chēduì", "en": "Cycling group"},
    {"zh": "揪團", "pinyin": "jiūtuán", "en": "Organize a group ride"},
    {"zh": "一起騎", "pinyin": "yìqǐ qí", "en": "Ride together"},
    {"zh": "安全第一", "pinyin": "ānquán dìyī", "en": "Safety first"},
    {"zh": "慢慢騎", "pinyin": "mànmàn qí", "en": "Ride easy"},
    {"zh": "順順騎", "pinyin": "shùnshùn qí", "en": "Ride smoothly"},
    {"zh": "一路平安", "pinyin": "yílù píng'ān", "en": "Have a safe ride"},
    {"zh": "加油！", "pinyin": "jiāyóu!", "en": "Keep going! You've got this!"},
    {"zh": "辛苦了！", "pinyin": "xīnkǔ le!", "en": "Nice work! Thanks for the effort!"},
    {"zh": "廟", "pinyin": "miào", "en": "Temple — Taoist or Confucian, a common rest stop"},
    {"zh": "溫泉", "pinyin": "wēnquán", "en": "Hot spring"},
    {"zh": "好天氣", "pinyin": "hǎo tiānqì", "en": "Great riding weather"},
    {"zh": "下雨", "pinyin": "xià yǔ", "en": "Raining"},
    {"zh": "雨衣", "pinyin": "yǔyī", "en": "Rain jacket"},
    {"zh": "看海", "pinyin": "kàn hǎi", "en": "Enjoy the ocean view"},
    {"zh": "看日出", "pinyin": "kàn rìchū", "en": "Watch the sunrise"},
    {"zh": "看日落", "pinyin": "kàn rìluò", "en": "Watch the sunset"},
]

# Phrases you'll actually hear among touring cyclists in Taiwan — grouped
# separately from single-concept vocabulary above since these are full,
# idiomatic sayings rather than dictionary entries.
CYCLIST_SAYINGS = [
    {"zh": "騎完整顆地瓜", "pinyin": "qí wán zhěng kē dìguā", "en": "Rode the whole sweet potato — finished the full Huandao loop."},
    {"zh": "今天佛系騎", "pinyin": "jīntiān fóxì qí", "en": "Today we're taking it easy."},
    {"zh": "今天咖啡騎", "pinyin": "jīntiān kāfēi qí", "en": "Casual ride with lots of café stops."},
    {"zh": "今天吃貨騎", "pinyin": "jīntiān chīhuò qí", "en": "Ride centered around great food."},
    {"zh": "有坡就有風景", "pinyin": "yǒu pō jiù yǒu fēngjǐng", "en": "Every climb comes with a view."},
    {"zh": "山頂見", "pinyin": "shāndǐng jiàn", "en": "See you at the summit."},
    {"zh": "先補給再說", "pinyin": "xiān bǔjǐ zài shuō", "en": "Food first, everything else later."},
    {"zh": "7-11集合", "pinyin": "qī-shíyī jíhé", "en": "Meet at the 7-Eleven — a classic Taiwan cycling phrase."},
    {"zh": "全家補水", "pinyin": "quánjiā bǔshuǐ", "en": "Refill water at FamilyMart."},
    {"zh": "慢慢騎比較快", "pinyin": "mànmàn qí bǐjiào kuài", "en": "Ride steadily, you'll get there sooner."},
    {"zh": "今天逆風", "pinyin": "jīntiān nìfēng", "en": "Today is all headwind."},
    {"zh": "下坡爽", "pinyin": "xiàpō shuǎng", "en": "Descending feels amazing."},
    {"zh": "不趕時間", "pinyin": "bù gǎn shíjiān", "en": "No rush today."},
    {"zh": "騎得開心最重要", "pinyin": "qí de kāixīn zuì zhòngyào", "en": "Having fun is what matters."},
    {"zh": "今天收工", "pinyin": "jīntiān shōugōng", "en": "We're done riding for today."},
    {"zh": "明天繼續", "pinyin": "míngtiān jìxù", "en": "We'll keep riding tomorrow."},
]

MI_TO_KM = 1.609344


def mi_to_km(mi):
    return round(mi * MI_TO_KM, 1)


def mph_to_kph(mph):
    return round(mph * MI_TO_KM, 1)


MI_TO_M = MI_TO_KM * 1000.0

# How many times steeper than true 1:1 mi/ft scale the chart is allowed to
# draw slopes. Some exaggeration is unavoidable for a road elevation profile
# to be legible at all (real elevation change is tiny relative to miles
# traveled). Set above the typical 6-12x range so a climb reads as a clear
# shape at a glance — this chart's job is quick visual gut-check ("there's a
# climb here") for mental trip prep, not precise gradient-reading.
TARGET_VERTICAL_EXAGGERATION = 20
ELEVATION_CHART_WIDTH = 600
ELEVATION_CHART_PAD = 6
ELEVATION_CHART_MIN_HEIGHT = 40
ELEVATION_CHART_MAX_HEIGHT = 160


def build_elevation_svg(profile, day, shared_min_e, shared_max_e):
    """Render the elevation sparkline against a shared elevation scale
    (shared_min_e..shared_max_e, in meters) common to every day page, rather
    than each day auto-fitting its own min/max to a fixed chart height. That
    auto-fit was the source of wildly inconsistent, misleadingly steep-
    looking profiles: a day with a small elevation range got stretched just
    as tall as the hilliest day. With a shared Y-axis domain, a flat day
    actually looks flat, and only the real outlier climbs stand out.

    The X axis still auto-fits each day's own distance to a fixed chart
    width (a shorter day's chart still spans the full width) — only the
    elevation domain is shared. Holding both the elevation domain AND the
    chart height fixed across every day would let vertical exaggeration
    balloon on the longer days (the more real miles compressed into the
    same width, the steeper a fixed-height chart draws every slope). Instead,
    height is solved for per day so every chart renders at the *same*
    TARGET_VERTICAL_EXAGGERATION: longer days get a shorter, wider-looking
    band; shorter days get a taller one. That keeps relative steepness
    comparable across days without secretly varying how exaggerated each
    one is.
    """
    dists = [p["d_mi"] for p in profile]
    eles = [p["ele_m"] for p in profile]
    min_e, max_e = min(eles), max(eles)
    span_e = max(shared_max_e - shared_min_e, 1.0)
    max_d = max(dists) or 1.0
    max_d_m = max_d * MI_TO_M

    width, pad = ELEVATION_CHART_WIDTH, ELEVATION_CHART_PAD
    x_px_per_m = (width - 2 * pad) / max_d_m
    y_px_per_m = TARGET_VERTICAL_EXAGGERATION * x_px_per_m
    height = 2 * pad + y_px_per_m * span_e
    height = max(ELEVATION_CHART_MIN_HEIGHT, min(ELEVATION_CHART_MAX_HEIGHT, height))
    height = round(height)

    def px(d):
        return pad + (d / max_d) * (width - 2 * pad)

    def py(e):
        return (height - pad) - ((e - shared_min_e) / span_e) * (height - 2 * pad)

    pts = [(px(d), py(e)) for d, e in zip(dists, eles)]
    line = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = line + f" L{pts[-1][0]:.1f},{height - pad} L{pts[0][0]:.1f},{height - pad} Z"

    svg = (
        f'<svg viewBox="0 0 {width} {height}" role="img" '
        f'aria-labelledby="elev-title-{day} elev-desc-{day}">'
        f'<title id="elev-title-{day}">Elevation profile for Day {day}</title>'
        f'<desc id="elev-desc-{day}">Ranges from {min_e:.0f}m to {max_e:.0f}m '
        f'elevation over {max_d:.1f} miles, plotted on a shared '
        f'{shared_min_e:.0f}–{shared_max_e:.0f}m scale used for every day.</desc>'
        f'<path d="{area}" fill="var(--color-theme)" fill-opacity="0.18" stroke="none"/>'
        f'<path d="{line}" fill="none" stroke="var(--color-theme)" stroke-width="2" '
        f'stroke-linejoin="round" stroke-linecap="round"/>'
        f"</svg>"
    )

    # Recompute the *actual* exaggeration from the final (clamped, rounded)
    # height, in case the min/max height clamp ever kicks in — should equal
    # TARGET_VERTICAL_EXAGGERATION exactly under normal circumstances.
    actual_y_px_per_m = (height - 2 * pad) / span_e
    exaggeration = round(actual_y_px_per_m / x_px_per_m)

    return {"svg": svg, "exaggeration": exaggeration, "height": height}


def load_day(n):
    return json.loads((DATA_DIR / f"day-{n}.json").read_text())


def load_gallery(n):
    path = DATA_DIR / f"day-{n}-gallery.json"
    return json.loads(path.read_text()) if path.exists() else []


def main():
    ensure_build_symlinks()

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=False,
        trim_blocks=True,
        lstrip_blocks=True,
    )

    days = [load_day(n) for n in range(1, 10)]
    overview = json.loads((DATA_DIR / "overview.json").read_text())

    # Shared elevation scale for every day's elevation chart — 0 up to the
    # highest point reached on any day (padded a bit, rounded to a clean
    # number), rather than each day auto-fitting to its own min/max. See
    # build_elevation_svg()'s docstring for why.
    trip_max_m = max(d["elevation"]["max_m"] for d in days)
    shared_min_e = 0.0
    shared_max_e = math.ceil(trip_max_m * 1.1 / 50.0) * 50.0

    day_template = env.get_template("day.html.jinja")
    for i, d in enumerate(days):
        n = d["day"]
        stats = dict(d["stats"])
        stats["distance_km"] = mi_to_km(stats["distance_mi"])
        stats["avg_kph"] = mph_to_kph(stats["avg_mph"])
        elev_chart = build_elevation_svg(
            d["elevation"]["profile"], n, shared_min_e, shared_max_e
        )
        ctx = {
            "day": n,
            "day_numerals": DAY_NUMERALS,
            "stats": stats,
            "towns": d["towns"],
            "elevation": d["elevation"],
            "elevation_svg": elev_chart["svg"],
            "elevation_exaggeration": elev_chart["exaggeration"],
            "route_json": json.dumps(d["route"]),
            "towns_json": json.dumps(d["towns"], ensure_ascii=False),
            "prev_day": n - 1 if n > 1 else None,
            "next_day": n + 1 if n < 9 else None,
            "gallery": load_gallery(n),
        }
        html = day_template.render(**ctx)
        (BUILD_DIR / f"day-{n}.html").write_text(html)
        print(f"wrote day-{n}.html")

    overview_days = []
    for d in days:
        overview_days.append(
            {
                "day": d["day"],
                "towns": d["towns"],
                "distance_mi": d["stats"]["distance_mi"],
                "distance_km": mi_to_km(d["stats"]["distance_mi"]),
                "gain_ft": d["elevation"]["gain_ft"],
                "gain_m": round(d["elevation"]["gain_m"]),
                "route": d["route"],
            }
        )
    total_gain_ft = sum(d["elevation"]["gain_ft"] for d in days)
    total_gain_m = round(sum(d["elevation"]["gain_m"] for d in days))

    overview_stats = dict(overview["stats"])
    overview_stats["distance_km"] = mi_to_km(overview_stats["distance_mi"])
    overview_stats["avg_kph"] = mph_to_kph(overview_stats["avg_mph"])

    index_template = env.get_template("index.html.jinja")
    ctx = {
        "day_numerals": DAY_NUMERALS,
        "stats": overview_stats,
        "days": overview_days,
        "days_json": json.dumps(overview_days, ensure_ascii=False),
        "total_gain_ft": total_gain_ft,
        "total_gain_m": total_gain_m,
    }
    html = index_template.render(**ctx)
    (BUILD_DIR / "index.html").write_text(html)
    print("wrote index.html")

    story_template = env.get_template("story.html.jinja")
    html = story_template.render(day_numerals=DAY_NUMERALS)
    (BUILD_DIR / "story.html").write_text(html)
    print("wrote story.html")

    # Draft Chinese translation — not yet linked from the nav or story.html
    # pending review, but still built so it can be checked at its own URL.
    story_zh_template = env.get_template("story-zh.html.jinja")
    html = story_zh_template.render(day_numerals=DAY_NUMERALS)
    (BUILD_DIR / "story-zh.html").write_text(html)
    print("wrote story-zh.html (draft, unlinked)")

    places = []
    seen = set()
    for d in days:
        for city in (d["towns"]["start"]["city"], d["towns"]["end"]["city"]):
            if city["en"] not in seen:
                seen.add(city["en"])
                places.append(city)
    glossary_template = env.get_template("glossary.html.jinja")
    html = glossary_template.render(day_numerals=DAY_NUMERALS, places=places, vocabulary=VOCABULARY, sayings=CYCLIST_SAYINGS)
    (BUILD_DIR / "glossary.html").write_text(html)
    print("wrote glossary.html")


if __name__ == "__main__":
    main()
