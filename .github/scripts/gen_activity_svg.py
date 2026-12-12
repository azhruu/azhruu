#!/usr/bin/env python3
"""Regenerate activity.svg (at-a-glance stats + contributions-by-month chart)
from GitHub's public contribution data. Runs daily via
.github/workflows/update-streak.yml (stdlib only)."""
import calendar
import math
import random
import re
import sys
import urllib.request
from collections import defaultdict
from datetime import date, timedelta

USER = "azhruu"
OUT = sys.argv[1] if len(sys.argv) > 1 else "activity.svg"

req = urllib.request.Request(
    f"https://github.com/users/{USER}/contributions",
    headers={"User-Agent": "Mozilla/5.0"},
)
html = urllib.request.urlopen(req, timeout=40).read().decode("utf-8", "replace")

tds = dict(re.findall(r'data-date="(\d{4}-\d{2}-\d{2})" id="(contribution-day-component-[\d-]+)"', html))
tips = dict(re.findall(r'for="(contribution-day-component-[\d-]+)"[^>]*>([^<]+)</tool-tip>', html))

days = {}
for dstr, cid in tds.items():
    m = re.match(r"(\d+) contribution", tips.get(cid, ""))
    days[date.fromisoformat(dstr)] = int(m.group(1)) if m else 0
if not days:
    sys.exit("no contribution days parsed")

start, end = min(days), max(days)
total = sum(days.values())
active = sum(1 for v in days.values() if v > 0)

longest = run = 0
d = start
while d <= end:
    run = run + 1 if days.get(d, 0) > 0 else 0
    longest = max(longest, run)
    d += timedelta(days=1)

cur = 0
d = end
if days.get(d, 0) == 0:
    d -= timedelta(days=1)
while d >= start and days.get(d, 0) > 0:
    cur += 1
    d -= timedelta(days=1)

# Rolling last 12 months, ending with the current month.
monthly = defaultdict(int)
for dt, v in days.items():
    monthly[(dt.year, dt.month)] += v
months = []
y, mo = end.year, end.month
for _ in range(12):
    months.append((y, mo))
    mo -= 1
    if mo == 0:
        y, mo = y - 1, 12
months.reverse()
values = [monthly.get(k, 0) for k in months]
labels = [calendar.month_abbr[k[1]] for k in months]

# Nice y-axis ceiling/step.
maxv = max(max(values), 1)
steps = [5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000]
step = next(s for s in steps if s >= maxv / 5)
intervals = math.ceil(maxv / step)
if step * intervals - maxv < step * 0.25:
    intervals += 1
ceiling = step * intervals

# --- Layout -------------------------------------------------------------
W = 880
CARD1_Y, CARD1_H = 0, 150
CARD2_Y, CARD2_H = 166, 345
H = CARD2_Y + CARD2_H
FONT = "Segoe UI, Ubuntu, sans-serif"
BG, BORDER = "#0d1117", "#30363d"
HEADING, LABEL, GRID = "#f0f6fc", "#8b949e", "#21262d"

stats = [
    (f"{total:,}", "contributions, past year", "#c4b5fd"),
    (f"{active:,}", "active days", "#58a6ff"),
    (f"{longest:,}", "longest streak (days)", "#a371f7"),
    (f"{cur:,}", "current streak (days)", "#39c5cf"),
]

# Deterministic stars so the file only changes when the numbers do.
rng = random.Random(42)
stars = []
for cy, ch in ((CARD1_Y, CARD1_H), (CARD2_Y, CARD2_H)):
    for _ in range(55):
        x = rng.uniform(6, W - 6)
        y = cy + rng.uniform(6, ch - 6)
        r = rng.uniform(0.6, 1.4)
        o = rng.uniform(0.15, 0.6)
        stars.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="#ffffff" opacity="{o:.2f}"/>')

parts = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
    f'<clipPath id="cards"><rect x="0" y="{CARD1_Y}" width="{W}" height="{CARD1_H}" rx="12"/>'
    f'<rect x="0" y="{CARD2_Y}" width="{W}" height="{CARD2_H}" rx="12"/></clipPath>',
    f'<rect x="0.5" y="{CARD1_Y + 0.5}" width="{W - 1}" height="{CARD1_H - 1}" rx="12" fill="{BG}" stroke="{BORDER}"/>',
    f'<rect x="0.5" y="{CARD2_Y + 0.5}" width="{W - 1}" height="{CARD2_H - 1}" rx="12" fill="{BG}" stroke="{BORDER}"/>',
    '<g clip-path="url(#cards)">' + "".join(stars) + "</g>",
    f'<text x="28" y="{CARD1_Y + 42}" font-family="{FONT}" font-size="20" font-weight="700" fill="{HEADING}">At a glance</text>',
]
for i, (num, lab, colour) in enumerate(stats):
    cx = 110 + i * 220
    parts.append(
        f'<text x="{cx}" y="{CARD1_Y + 102}" text-anchor="middle" font-family="{FONT}" '
        f'font-size="36" font-weight="700" fill="{colour}">{num}</text>'
    )
    parts.append(
        f'<text x="{cx}" y="{CARD1_Y + 128}" text-anchor="middle" font-family="{FONT}" '
        f'font-size="13.5" fill="{LABEL}">{lab}</text>'
    )

parts.append(
    f'<text x="28" y="{CARD2_Y + 42}" font-family="{FONT}" font-size="20" font-weight="700" '
    f'fill="{HEADING}">Contributions by month</text>'
)

PLOT_L, PLOT_R = 64, 848
PLOT_T, PLOT_B = CARD2_Y + 74, CARD2_Y + CARD2_H - 44
plot_h = PLOT_B - PLOT_T
for i in range(intervals + 1):
    v = i * step
    y = PLOT_B - (v / ceiling) * plot_h
    parts.append(f'<line x1="{PLOT_L}" y1="{y:.1f}" x2="{PLOT_R}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>')
    parts.append(
        f'<text x="{PLOT_L - 10}" y="{y + 4:.1f}" text-anchor="end" font-family="{FONT}" '
        f'font-size="12" fill="{LABEL}">{v:,}</text>'
    )

X0, X1 = 84, 828
points = []
for i, v in enumerate(values):
    x = X0 + i * (X1 - X0) / 11
    y = PLOT_B - (v / ceiling) * plot_h
    points.append((x, y))
    parts.append(
        f'<text x="{x:.1f}" y="{PLOT_B + 24}" text-anchor="middle" font-family="{FONT}" '
        f'font-size="12.5" fill="{LABEL}">{labels[i]}</text>'
    )
pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
parts.append(
    f'<polyline points="{pts}" fill="none" stroke="#a78bfa" stroke-width="2.5" '
    f'stroke-linejoin="round" stroke-linecap="round"/>'
)
for x, y in points:
    parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="#a78bfa"/>')

parts.append("</svg>")
svg = "\n".join(parts) + "\n"

with open(OUT, "w") as f:
    f.write(svg)
print(f"total={total} active={active} longest={longest} current={cur} "
      f"months={list(zip(labels, values))} ceiling={ceiling} -> {OUT}")
