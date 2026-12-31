"""Draws assets/contributions.svg: an animated, black and white contributions graph with stats.

In GitHub Actions it reads live data with the built-in token.
Locally: python3 .github/scripts/contributions.py saved-response.json
"""
import datetime as dt
import json
import os
import pathlib
import sys
import urllib.request

OUT = pathlib.Path(__file__).resolve().parents[2] / "assets" / "contributions.svg"
QUERY = """query($login: String!) { user(login: $login) { contributionsCollection { contributionCalendar {
  totalContributions weeks { contributionDays { date weekday contributionLevel } } } } } }"""
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]

# look
W, PAD, RADIUS = 960, 24, 28
STAT_X = [24, 293, 525, 755]  # spaced to the width of each stat
TOP, BOTTOM = 60, 17  # grid position: stats and months sit above it
EMPTY, SHADES = "#1f1f1f", ["#5a5a5a", "#8c8c8c", "#c4c4c4", "#ffffff"]
FONT = "'SF Pro Display', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', 'Segoe UI', Helvetica, Arial, sans-serif"

# motion: a wave crosses the year in SWEEP seconds, then rests until LOOP
LOOP, SWEEP, ROW_LAG = 7, 2.6, 0.035


def load():
    if len(sys.argv) > 1:
        body = json.loads(pathlib.Path(sys.argv[1]).read_text())
    else:
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            data=json.dumps({"query": QUERY, "variables": {"login": os.environ["GITHUB_REPOSITORY_OWNER"]}}).encode(),
            headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=30) as res:
            body = json.load(res)
    if body.get("errors"):
        sys.exit(f"GitHub API error: {body['errors']}")
    return body["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def streaks(active):
    longest = run = 0
    for on in active:
        run = run + 1 if on else 0
        longest = max(longest, run)
    # a day that has only just started doesn't break the current streak
    tail = active if active[-1] else active[:-1]
    current = 0
    for on in reversed(tail):
        if not on:
            break
        current += 1
    return current, longest


def month_labels(weeks):
    marks, last = [], None
    for col, week in enumerate(weeks):
        month = dt.date.fromisoformat(week["contributionDays"][0]["date"]).strftime("%b").lower()
        if month != last:
            marks.append((col, month))
            last = month
    # drop a label that would collide with the next one or run off the edge
    ends = [col for col, _ in marks[1:]] + [len(weeks)]
    return [m for m, nxt in zip(marks, ends) if nxt - m[0] >= 3]


def render(cal):
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    active = [d["contributionLevel"] != "NONE" for d in days]
    current, longest = streaks(active)
    stats = [
        (f"{cal['totalContributions']:,}", "contributions", "📈"),
        (f"{sum(active):,}", "active days", "📅"),
        (f"{current:,}", "current streak", "🔥"),
        (f"{longest:,}", "longest streak", "🏆"),
    ]

    pitch = (W - 2 * PAD) / len(weeks)
    cell = pitch * 0.8
    pitch = (W - 2 * PAD - cell) / (len(weeks) - 1)
    top = TOP
    height = round(top + 6 * pitch + cell + BOTTOM)

    out = []
    for x, (value, label, emoji) in zip(STAT_X, stats):
        out.append(f'<text class="n" x="{x:g}" y="36">{value}<tspan class="l" dx="8">{emoji}<tspan dx="6">{label}</tspan></tspan></text>')
    for col, month in month_labels(weeks):
        out.append(f'<text class="m" x="{PAD + col * pitch:.1f}" y="{top - 7}">{month}</text>')

    empty, lit = [], []
    for col, week in enumerate(weeks):
        x = PAD + col * pitch
        at = SWEEP * col / (len(weeks) - 1)
        rects = ""
        for d in week["contributionDays"]:
            y, level = top + d["weekday"] * pitch, LEVELS.index(d["contributionLevel"])
            box = f'x="{x:.2f}" y="{y:.2f}" width="{cell:.2f}" height="{cell:.2f}" rx="3"'
            rects += f"<rect {box}/>"
            if level:
                lit.append(f'<rect class="c c{level}" {box} style="animation-delay:{at + d["weekday"] * ROW_LAG:.2f}s"/>')
        empty.append(f'<g class="e" style="animation-delay:{at:.2f}s">{rects}</g>')

    pops = "".join(
        f".c{i}{{fill:{s};animation-name:p{i}}}"
        f"@keyframes p{i}{{0%{{transform:scale(1);fill:{s}}}2%{{transform:scale(.3);fill:{s}}}"
        f"6%{{transform:scale(1.4);fill:#fff}}12%{{transform:scale(1);fill:#fff}}"
        f"22%,100%{{transform:scale(1);fill:{s}}}}}"
        for i, s in enumerate(SHADES, 1)
    )
    label = ", ".join(f"{v} {l}" for v, l, _ in stats)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" viewBox="0 0 {W} {height}" role="img" aria-label="GitHub activity in the last year: {label}">
<style>
text{{font-family:{FONT}}}
.n{{fill:#fff;font-size:24px;font-weight:600;letter-spacing:-.3px}}
.l{{fill:#a0a0a0;font-size:15px;font-weight:400;letter-spacing:0}}
.m{{fill:#8a8a8a;font-size:11px}}
.e{{fill:{EMPTY};animation:e {LOOP}s ease-out infinite}}
.c{{transform-box:fill-box;transform-origin:center;animation-duration:{LOOP}s;animation-timing-function:ease-out;animation-iteration-count:infinite}}
{pops}
@keyframes e{{0%{{fill:{EMPTY}}}4%{{fill:#444}}16%,100%{{fill:{EMPTY}}}}}
@media (prefers-reduced-motion:reduce){{.c,.e{{animation:none}}}}
</style>
<rect width="{W}" height="{height}" rx="{RADIUS}" fill="#000"/>
{"".join(out)}
{"".join(empty)}
{"".join(lit)}
</svg>
"""


if __name__ == "__main__":
    svg = render(load())
    OUT.write_text(svg, encoding="utf-8")
    print(f"wrote {OUT} ({len(svg):,} bytes)")
