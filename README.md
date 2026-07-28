# 環島 — Cycling Around Taiwan

A nine-day, day-by-day site for a 2023 round-Taiwan bike tour: route maps,
elevation profiles, photo galleries, a personal essay (with a draft Chinese
translation), and a glossary of place names and cycling vocabulary.

It's a static site — Python scripts render Jinja templates + JSON data into
plain HTML in `build/`. No server-side code runs on the deployed site.

## File tree

```
.
├── assets/
│   ├── gpx/            9 day tracks + 1 combined track (46M)
│   ├── img/             day-1/ … day-9/ (photo srcset per day),
│   │                    day-boards/ (chalkboard photos), posters/
│   │                    (video poster frames) — 130M total
│   └── videos/          Day-N.mp4 + Day-N-Yellow.mp4 per day, plus the
│                        two Round-(the-)Island.mp4 overview clips — 406M,
│                        gitignored (see "Videos" below)
├── css/
│   └── main.css         all site styles, one file
├── data/
│   ├── day-N.json           stats, towns, elevation profile, route (built
│   │                        by build_data.py from the GPX tracks)
│   ├── day-N-gallery.json   per-day photo/video captions (built by
│   │                        build_gallery.py from gallery-picks.json)
│   ├── gallery-picks.json   which raw photos are picked, and in what
│   │                        order, per day
│   ├── gallery-alt.json     alt text per picked photo
│   └── overview.json        the whole-route summary (built by build_data.py)
├── js/
│   ├── map.js            Leaflet route map
│   └── units.js          imperial/metric toggle
├── scripts/
│   ├── build_data.py           GPX → data/day-N.json + overview.json;
│   │                           also extracts video poster frames
│   ├── build_gallery.py        curated photo picks → assets/img/day-N/ +
│   │                           data/day-N-gallery.json
│   ├── generate_pages.py       templates/ + data/ → build/*.html
│   ├── prepare_photos.py       chalkboard photos → assets/img/day-boards/
│   ├── rename_media.py         renames raw camera/phone dumps into the
│   │                           day-N-NNN numbering convention
│   ├── build_contact_sheets.py contact-sheet montages for reviewing photo
│   │                           picks (not part of the site build)
│   └── verify_selections.py    helper for checking picks against contact
│                                sheets
├── templates/
│   ├── _nav.html.jinja       shared site nav
│   ├── _units.html.jinja     imperial/metric macro
│   ├── day.html.jinja        one per day page
│   ├── index.html.jinja      overview page
│   ├── story.html.jinja      personal essay (English)
│   ├── story-zh.html.jinja   personal essay (Chinese, draft — not linked
│   │                         from the nav yet)
│   └── glossary.html.jinja   place names + cycling vocabulary
├── build/                 GENERATED — gitignored, see "Building" below
├── favicon.ico / icon.png / icon.svg
└── README.md
```

`build/` isn't committed — it's fully regeneratable and holds the actual
deployable output: the rendered HTML plus symlinks (`css`, `js`, `assets`,
`favicon.ico`, `icon.png`, `icon.svg`) back to the real files above it, so
it's a self-contained folder you can serve from any path.

## Building

Full rebuild, in order:

```bash
python3 scripts/build_data.py      # only if GPX tracks or stats changed
python3 scripts/build_gallery.py   # only if gallery-picks.json or photos changed
python3 scripts/generate_pages.py  # always — renders templates + data → build/
```

In practice, editing a template or `css/main.css` only needs the last step.

## Local preview

```bash
python3 -m http.server 8743 --directory build
```

then open `http://localhost:8743/`. This is also what `.claude/launch.json`'s
`static-server` config runs.

## Videos

`assets/videos/` (406M) is gitignored — several files exceed GitHub's 50MB
warning threshold, and video content doesn't benefit from git history the
way text/code does. It's deployed by copying the files directly rather than
through git.

## Deploying to scottgruber.me/bike-tours/taiwan-huandao/2023

This repo is the source of truth (templates, scripts, data, and the raw
`css`/`js`/`assets`). `scottgruber.me/bike-tours/taiwan-huandao/2023/` is a
plain copy of `build/`'s output, published inside the `scottgruber.me` git
repo, which is deployed by sshing into the server and running `git pull`.
(Previously this lived at `scottgruber.me/huandao/` — moved to match the
`bike-tours/<trip>/<year>` convention `scottgruber.me` also uses for
`bike-tours/pacific-coast/2026`.)

**1. Regenerate the build:**

```bash
cd ~/Sites/huandao
python3 scripts/generate_pages.py
```

**2. Copy `build/`'s output (resolving the symlinks) into the scottgruber.me repo, skipping the big videos folder:**

```bash
mkdir -p ~/Sites/scottgruber.me/bike-tours/taiwan-huandao/2023
rsync -aL --exclude=videos build/ ~/Sites/scottgruber.me/bike-tours/taiwan-huandao/2023/
```

(`-L` follows the symlinks so `css`/`js`/`assets`/icons get copied as real
files; `--exclude=videos` skips `assets/videos/` — the small `day-9-038.mp4`
embedded in the gallery itself, under `assets/img/`, still gets copied.
`assets/videos/` is excluded from `scottgruber.me`'s own `.gitignore` too —
see step 4.)

**3. Commit and push:**

```bash
cd ~/Sites/scottgruber.me
git add bike-tours/taiwan-huandao/2023 .gitignore
git commit -m "Update huandao site"
git push
```

**4. Pull on the server, then copy videos over separately:**

```bash
ssh <your-server>
cd <path-to-scottgruber.me>
git pull
exit

scp -r ~/Sites/huandao/assets/videos <your-server>:<path-to-scottgruber.me>/bike-tours/taiwan-huandao/2023/assets/
```

Steps 2–4 only need repeating when something in `assets/` (photos, GPX,
videos) or the built HTML actually changed.
