#!/usr/bin/env python3
"""Builds the profile README cards from live GitHub data.

Writes assets/*.svg and README.md (from README.template.md).
Standard library only. Token: $GITHUB_TOKEN, or `gh auth token` locally.

    python3 scripts/build.py
"""
from __future__ import annotations

import json
import math
import os
import random
import subprocess
import urllib.request
from datetime import datetime, timezone
from html import escape
from pathlib import Path

USER = "valalfuzzi"
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
MAX_PROJECTS = 6

SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
FALLBACK_COLOR = "#8b8cff"

# Links shown as pills under "Transmission".
LINKS = [
    ("github", "GitHub", "@valalfuzzi", "https://github.com/valalfuzzi"),
    ("web", "Website", "valeriaalfuzzi.com", "https://www.valeriaalfuzzi.com"),
    ("heart", "Nerd Heart", "nerdheart.net", "https://www.nerdheart.net"),
    ("mail", "Substack", "Val at Nerd Heart", "https://valatnerdheart.substack.com"),
    ("in", "LinkedIn", "valeriaalfuzzi", "https://www.linkedin.com/in/valeriaalfuzzi/"),
]

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(first: 100, privacy: PUBLIC, isFork: false,
                 ownerAffiliations: OWNER, orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes {
        name description stargazerCount pushedAt url
        repositoryTopics(first: 3) { nodes { topic { name } } }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""


# ---------------------------------------------------------------- data

def token() -> str:
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if tok:
        return tok
    return subprocess.run(["gh", "auth", "token"], capture_output=True,
                          text=True, check=True).stdout.strip()


def fetch() -> dict:
    body = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=body,
        headers={"Authorization": f"bearer {token()}",
                 "User-Agent": "profile-readme-builder"})
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    if "errors" in payload:
        raise SystemExit(f"GitHub API error: {payload['errors']}")
    return payload["data"]["user"]


def longest_streak(days: list[dict]) -> int:
    best = run = 0
    for d in sorted(days, key=lambda d: d["date"]):
        run = run + 1 if d["contributionCount"] > 0 else 0
        best = max(best, run)
    return best


def summarize(user: dict) -> dict:
    repos = [r for r in user["repositories"]["nodes"] if r["name"] != USER]
    langs: dict[str, dict] = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            slot = langs.setdefault(n, {"name": n, "size": 0,
                                        "color": e["node"]["color"] or FALLBACK_COLOR})
            slot["size"] += e["size"]
    total = sum(l["size"] for l in langs.values()) or 1
    stack = sorted(langs.values(), key=lambda l: -l["size"])
    for l in stack:
        l["pct"] = l["size"] / total
    stack = [l for l in stack if l["pct"] >= 0.01][:6]

    cal = user["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    projects = sorted(repos, key=lambda r: (r["stargazerCount"], r["pushedAt"]),
                      reverse=True)[:MAX_PROJECTS]
    return {
        "repos": repos,
        "projects": projects,
        "stack": stack,
        "stars": sum(r["stargazerCount"] for r in repos),
        "contributions": cal["totalContributions"],
        "streak": longest_streak(days),
        "followers": user["followers"]["totalCount"],
    }


# ---------------------------------------------------------------- helpers

def x(s) -> str:
    return escape(str(s), quote=True)


def plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def ago(iso: str) -> str:
    then = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    days = (datetime.now(timezone.utc) - then).days
    if days < 1:
        return "today"
    if days < 30:
        return f"{days}d ago"
    if days < 365:
        return f"{days // 30}mo ago"
    return f"{days // 365}y ago"


def wrap(text: str, width: int, lines: int) -> list[str]:
    words, out, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) <= width:
            cur = f"{cur} {w}".strip()
        else:
            out.append(cur)
            cur = w
    if cur:
        out.append(cur)
    if len(out) > lines:
        out = out[:lines]
        out[-1] = out[-1][: width - 1].rstrip() + "…"
    return out


BASE_STYLE = f"""
  .t {{ font-family: {SANS}; }}
  .m {{ font-family: {MONO}; }}
  .tw {{ animation: tw 4s ease-in-out infinite; }}
  .blink {{ animation: blink 1.1s steps(1) infinite; }}
  @keyframes tw {{ 0%,100% {{ opacity: .15 }} 50% {{ opacity: .9 }} }}
  @keyframes blink {{ 50% {{ opacity: 0 }} }}
  @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} }}
"""


def panel_defs(uid: str, w: int, h: int) -> str:
    """Night-sky panel with soft purple/teal nebula glows, like the reference."""
    return f"""
  <defs>
    <linearGradient id="{uid}bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0d1230"/><stop offset="1" stop-color="#070a18"/>
    </linearGradient>
    <radialGradient id="{uid}g1" cx=".18" cy=".05" r=".45">
      <stop offset="0" stop-color="#6d5dfc" stop-opacity=".35"/><stop offset="1" stop-color="#6d5dfc" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{uid}g2" cx=".78" cy=".12" r=".4">
      <stop offset="0" stop-color="#b14fd8" stop-opacity=".28"/><stop offset="1" stop-color="#b14fd8" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{uid}g3" cx=".62" cy="1" r=".45">
      <stop offset="0" stop-color="#1fb6a6" stop-opacity=".30"/><stop offset="1" stop-color="#1fb6a6" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{uid}g4" cx="1" cy=".9" r=".3">
      <stop offset="0" stop-color="#e0566b" stop-opacity=".22"/><stop offset="1" stop-color="#e0566b" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="{uid}clip"><rect width="{w}" height="{h}" rx="16"/></clipPath>
  </defs>
  <g clip-path="url(#{uid}clip)">
    <rect width="{w}" height="{h}" fill="url(#{uid}bg)"/>
    <rect width="{w}" height="{h}" fill="url(#{uid}g1)"/>
    <rect width="{w}" height="{h}" fill="url(#{uid}g2)"/>
    <rect width="{w}" height="{h}" fill="url(#{uid}g3)"/>
    <rect width="{w}" height="{h}" fill="url(#{uid}g4)"/>
  </g>
  <rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="16" fill="none" stroke="#7c83ff" stroke-opacity=".45"/>"""


def star_field(rng: random.Random, w: int, h: int, n: int) -> str:
    out = []
    for i in range(n):
        cx, cy = rng.uniform(4, w - 4), rng.uniform(4, h - 4)
        r = rng.choice([0.5, 0.6, 0.7, 0.9, 1.1])
        cls = ' class="tw"' if i % 3 == 0 else ""
        delay = f' style="animation-delay:{rng.uniform(0, 4):.2f}s"' if cls else ""
        out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="#fff" '
                   f'opacity="{rng.uniform(.2, .7):.2f}"{cls}{delay}/>')
    return "\n  ".join(out)


def svg(w: int, h: int, body: str, title: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" role="img" aria-label="{x(title)}">\n'
            f'  <title>{x(title)}</title>\n  <style>{BASE_STYLE}</style>\n{body}\n</svg>\n')


def footer(w: int, h: int) -> str:
    return (f'<text x="{w - 18}" y="{h - 10}" text-anchor="end" class="m" font-size="9" '
            f'fill="#8088b8" opacity=".7">updated daily</text>')


# ---------------------------------------------------------------- cards

def galaxy(s: dict) -> str:
    w, h = 840, 320
    rng = random.Random(USER)
    cx, cy, tilt, squash = 590, 165, math.radians(-16), 0.38
    stack = s["stack"] or [{"name": "Code", "pct": 1.0, "color": FALLBACK_COLOR}]
    arms = stack if len(stack) > 1 else stack * 2

    def project(px: float, py: float) -> tuple[float, float]:
        py *= squash
        return (cx + px * math.cos(tilt) - py * math.sin(tilt),
                cy + px * math.sin(tilt) + py * math.cos(tilt))

    def spiral(arm: int, theta: float) -> tuple[float, float, float]:
        r = 14 * math.exp(0.24 * theta)
        a = theta + 2 * math.pi * arm / len(arms)
        return r * math.cos(a), r * math.sin(a), r

    dots = []
    for i, lang in enumerate(arms):
        n = max(30, round(420 * lang["pct"]))
        for _ in range(n):
            t = 0.8 + (3.6 * math.pi - 0.8) * math.sqrt(rng.random())
            px, py, r = spiral(i, t)
            px += rng.gauss(0, 2 + r * 0.055)
            py += rng.gauss(0, 2 + r * 0.055)
            X, Y = project(px, py)
            cls = ' class="tw"' if rng.random() < .25 else ""
            delay = f' style="animation-delay:{rng.uniform(0, 4):.2f}s"' if cls else ""
            dots.append(f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="{rng.uniform(.6, 1.9):.1f}" '
                        f'fill="{lang["color"]}" opacity="{rng.uniform(.35, .95):.2f}"{cls}{delay}/>')

    # Repositories: bright stars spread evenly around the galaxy, haloed in the
    # color of their main language. Labels stay inside the card and never overlap.
    labels, boxes = [], []
    shown = s["repos"][:8]
    for k, repo in enumerate(shown):
        edges = repo["languages"]["edges"]
        tint = (edges[0]["node"]["color"] if edges else None) or FALLBACK_COLOR
        a = -math.pi / 2 + 0.35 + 2 * math.pi * k / len(shown)
        X, Y = project((150 + 45 * (k % 2)) * math.cos(a), (150 + 45 * (k % 2)) * math.sin(a))
        size = 2.6 + 1.6 * math.log2(1 + repo["stargazerCount"])
        text_w = (len(repo["name"]) + len(str(repo["stargazerCount"])) + 3) * 6.8
        gap = size + 6
        base = min(max(Y + 3.5, 24), h - 24)

        def spot(side: str, ly: float) -> tuple:
            x1 = X + gap if side == "start" else X - gap - text_w
            return side, x1, ly

        def clash(x1: float, ly: float) -> float:
            if x1 < 12 or x1 + text_w > w - 12 or ly < 20 or ly > h - 20:
                return 1e9
            return sum(max(0.0, min(x1 + text_w, b2) - max(x1, b1)) * max(0.0, 16 - abs(ly - by))
                       for b1, b2, by in boxes)

        # Try the natural side first, then the other side, then nudge up and down
        # in small steps; keep the first free spot (or the least crowded one).
        first = "start" if X + gap + text_w < w - 12 else "end"
        other = "end" if first == "start" else "start"
        tries = [spot(sd, base + d) for d in (0, 16, -16, 32, -32, 48, -48) for sd in (first, other)]
        anchor, x1, ly = min(tries, key=lambda t: (clash(t[1], t[2]) > 0, clash(t[1], t[2]), abs(t[2] - base)))
        boxes.append((x1, x1 + text_w, ly))
        tx = x1 if anchor == "start" else x1 + text_w
        labels.append(
            f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="{size + 5:.1f}" fill="{tint}" opacity=".35"/>'
            f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="{size:.1f}" fill="#fff"/>'
            f'<text x="{tx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" class="t" '
            f'font-size="11" font-weight="700" fill="#f4f5ff">{x(repo["name"])} '
            f'<tspan fill="#a5b4fc">★ {repo["stargazerCount"]}</tspan></text>')

    legend = []
    for i, l in enumerate(s["stack"][:5]):
        y = 208 + i * 19
        legend.append(
            f'<circle cx="36" cy="{y - 4}" r="4.5" fill="{l["color"]}"/>'
            f'<text x="48" y="{y}" class="t" font-size="12" font-weight="700" fill="#eef0ff">{x(l["name"])}</text>'
            f'<text x="196" y="{y}" text-anchor="end" class="m" font-size="11" fill="#c9cdf5">{l["pct"] * 100:.0f}%</text>')

    body = f"""{panel_defs("ga", w, h)}
  {star_field(rng, w, h, 110)}
  <defs>
    <radialGradient id="core">
      <stop offset="0" stop-color="#ffffff" stop-opacity=".95"/>
      <stop offset=".25" stop-color="#c7d2fe" stop-opacity=".55"/>
      <stop offset="1" stop-color="#6d5dfc" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <g transform="rotate(-16 {cx} {cy})">
    <ellipse cx="{cx}" cy="{cy}" rx="62" ry="26" fill="url(#core)">
      <animate attributeName="opacity" values=".75;1;.75" dur="5s" repeatCount="indefinite"/>
    </ellipse>
  </g>
  {"".join(dots)}
  <circle cx="{cx}" cy="{cy}" r="3.2" fill="#fff"/>
  {"".join(labels)}
  <text x="32" y="46" class="m" font-size="10" font-weight="700" letter-spacing="2.5" fill="#8b8cff">REPO GALAXY</text>
  <text x="32" y="80" class="t" font-size="26" font-weight="800" fill="#ffffff">@{USER}</text>
  <text x="32" y="104" class="t" font-size="12" font-weight="700" fill="#a5b4fc">{plural(s["stars"], "star")} · {plural(len(s["repos"]), "repository").replace("repositorys", "repositories")}</text>
  <text x="32" y="124" class="t" font-size="11" fill="#c9cdf5">Each bright star is a repository, sized by its stars.</text>
  <text x="32" y="184" class="m" font-size="9" font-weight="700" letter-spacing="2.5" fill="#8b8cff">ARMS</text>
  {"".join(legend)}
  {footer(w, h)}"""
    return svg(w, h, body, f"Repo galaxy for @{USER}")


def donut(cx: float, cy: float, langs: list[dict]) -> str:
    r, circ = 22, 2 * math.pi * 22
    out = [f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#2a2f55" stroke-width="7"/>']
    start = 0.0
    for l in langs:
        length = circ * l["pct"]
        out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{l["color"]}" '
                   f'stroke-width="7" stroke-dasharray="{length:.2f} {circ:.2f}" '
                   f'stroke-dashoffset="{-start:.2f}" transform="rotate(-90 {cx} {cy})"/>')
        start += length
    top = langs[0]["pct"] * 100 if langs else 0
    out.append(f'<text x="{cx}" y="{cy + 4}" text-anchor="middle" class="m" font-size="11" '
               f'font-weight="700" fill="#fff">{top:.0f}%</text>')
    return "".join(out)


def projects(s: dict) -> str:
    items = s["projects"]
    w, pad, gap, ch = 840, 24, 16, 140
    cols = 1 if len(items) <= 1 else 2
    cw = (w - 2 * pad - gap * (cols - 1)) / cols
    rows = max(1, math.ceil(len(items) / cols))
    h = 74 + rows * (ch + gap) + 14
    rng = random.Random(USER + "p")

    cards = []
    for i, repo in enumerate(items):
        x0 = pad + (i % cols) * (cw + gap)
        y0 = 74 + (i // cols) * (ch + gap)
        edges = repo["languages"]["edges"]
        total = sum(e["size"] for e in edges) or 1
        langs = [{"pct": e["size"] / total, "color": e["node"]["color"] or FALLBACK_COLOR}
                 for e in edges]
        text_w = int((cw - (130 if langs else 40)) / 6.9)
        desc = wrap(repo["description"] or "No description yet.", text_w, 2)
        desc_svg = "".join(
            f'<text x="{x0 + 16}" y="{y0 + 76 + j * 15}" class="m" font-size="11" fill="#c9cdf5">{x(line)}</text>'
            for j, line in enumerate(desc))
        pills, px = [], x0 + 16
        for t in repo["repositoryTopics"]["nodes"][:3]:
            name = t["topic"]["name"]
            pw = len(name) * 6 + 18
            pills.append(f'<rect x="{px}" y="{y0 + 98}" width="{pw}" height="17" rx="8.5" fill="#1a1f45" stroke="#5b63c9" stroke-opacity=".7"/>'
                         f'<text x="{px + pw / 2}" y="{y0 + 110}" text-anchor="middle" class="m" font-size="9" fill="#b9befa">{x(name)}</text>')
            px += pw + 6
        ring = donut(x0 + cw - 50, y0 + 78, langs) if langs else ""
        cards.append(f"""
  <a href="{x(repo["url"])}">
  <rect x="{x0}" y="{y0}" width="{cw}" height="{ch}" rx="10" fill="#0b0f26" fill-opacity=".72" stroke="#8b8cff" stroke-opacity=".55"/>
  <line x1="{x0}" y1="{y0 + 24}" x2="{x0 + cw}" y2="{y0 + 24}" stroke="#8b8cff" stroke-opacity=".3"/>
  <text x="{x0 + 14}" y="{y0 + 16}" class="m" font-size="9.5" fill="#b9befa">• {x(repo["name"])}</text>
  <circle cx="{x0 + cw - 14}" cy="{y0 + 12}" r="3" fill="#8088b8"/>
  <text x="{x0 + 16}" y="{y0 + 52}" class="m" font-size="15" font-weight="700" fill="#fff">{x(repo["name"])} <tspan class="blink" fill="#a5b4fc">_</tspan></text>
  {desc_svg}
  {"".join(pills)}
  {ring}
  <text x="{x0 + 16}" y="{y0 + ch - 10}" class="m" font-size="10" fill="#a5b4fc">★ {repo["stargazerCount"]}   <tspan fill="#8088b8">updated {ago(repo["pushedAt"])}</tspan></text>
  </a>""")

    body = f"""{panel_defs("pr", w, h)}
  {star_field(rng, w, h, 40)}
  <text x="{pad}" y="38" class="m" font-size="11" letter-spacing="2" fill="#a5b4fc">PROJECTS.LIST</text>
  <text x="{pad + 140}" y="38" class="m" font-size="10" fill="#c9cdf5">./projects.sh --all</text>
  <text x="{w - pad}" y="38" text-anchor="end" class="m" font-size="10" fill="#c9cdf5">{plural(len(items), "project")}</text>
  <line x1="{pad}" y1="50" x2="{w - pad}" y2="50" stroke="#8b8cff" stroke-opacity=".45"/>
  {"".join(cards)}
  {footer(w, h)}"""
    return svg(w, h, body, "Projects")


def stack(s: dict) -> str:
    langs = s["stack"]
    w = 840
    h = 112 + 30 * len(langs) + 30
    rng = random.Random(USER + "s")
    rows = []
    for i, l in enumerate(langs):
        y = 108 + i * 30
        bar = 380 * max(l["pct"], 0.02)
        rows.append(
            f'<circle cx="56" cy="{y - 4}" r="4.5" fill="{l["color"]}"/>'
            f'<text x="70" y="{y}" class="t" font-size="13" font-weight="700" fill="#eef0ff">{x(l["name"])}</text>'
            f'<text x="330" y="{y}" text-anchor="end" class="m" font-size="12" font-weight="700" fill="{l["color"]}">{l["pct"] * 100:.0f}%</text>'
            f'<rect x="372" y="{y - 9}" width="380" height="7" rx="3.5" fill="#262b4f"/>'
            f'<rect x="372" y="{y - 9}" width="{bar:.1f}" height="7" rx="3.5" fill="{l["color"]}">'
            f'<animate attributeName="width" from="0" to="{bar:.1f}" dur="1.4s" begin="{0.15 * i:.2f}s" '
            f'calcMode="spline" keySplines=".2 .8 .2 1" keyTimes="0;1" fill="freeze"/></rect>')
    inner_h = h - 44
    body = f"""{panel_defs("st", w, h)}
  {star_field(rng, w, h, 40)}
  <rect x="24" y="22" width="{w - 48}" height="{inner_h}" rx="12" fill="#0b0f26" fill-opacity=".6" stroke="#8b8cff" stroke-opacity=".5"/>
  <text x="44" y="60" class="t" font-size="22" font-weight="800" fill="#fff">Language Stack</text>
  <text x="46" y="80" class="m" font-size="11" font-weight="700" fill="#a5b4fc">Repository-weighted technologies</text>
  <text x="{w - 60}" y="58" text-anchor="end" class="m" font-size="12" font-weight="700" fill="#a5b4fc">&gt; stack.scan</text>
  <text x="{w - 50}" y="58" class="m blink" font-size="12" font-weight="700" fill="#a5b4fc">_</text>
  {"".join(rows)}
  {footer(w, h)}"""
    return svg(w, h, body, "Language stack")


ICONS = {
    # GitHub mark, scaled to a 14px box.
    "github": '<path transform="translate(-7 -7) scale(.875)" fill="#fff" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"/>',
    "web": '<circle r="6" fill="none" stroke="#fff" stroke-width="1.4"/><ellipse rx="2.6" ry="6" fill="none" stroke="#fff" stroke-width="1.2"/><line x1="-6" x2="6" stroke="#fff" stroke-width="1.2"/>',
    "heart": '<path fill="#ff8fb8" d="M0 5.5C-4.5 2.6-6.3.4-6.3-2c0-1.8 1.4-3.3 3.2-3.3 1.3 0 2.4.7 3.1 1.8.7-1.1 1.8-1.8 3.1-1.8 1.8 0 3.2 1.5 3.2 3.3 0 2.4-1.8 4.6-6.3 7.5z"/>',
    "mail": '<rect x="-6.5" y="-4.5" width="13" height="9" rx="1.5" fill="none" stroke="#fff" stroke-width="1.3"/><path d="M-6 -3.5 0 1 6 -3.5" fill="none" stroke="#fff" stroke-width="1.3"/>',
    "in": '<text y="4" text-anchor="middle" font-family="Arial,sans-serif" font-size="11" font-weight="700" fill="#fff">in</text>',
}


def pill(key: str, label: str, value: str) -> str:
    w = 46 + max(len(value), len(label)) * 7.2 + 14
    h = 46
    uid = f"pl{key}"
    body = f"""
  <defs>
    <linearGradient id="{uid}s" x1="0" x2="1">
      <stop offset="0" stop-color="#c7d2fe"/><stop offset=".5" stop-color="#8b8cff"/><stop offset="1" stop-color="#e9d5ff"/>
    </linearGradient>
    <linearGradient id="{uid}b" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#151a3d"/><stop offset="1" stop-color="#0a0d22"/>
    </linearGradient>
  </defs>
  <rect x="1.5" y="1.5" width="{w - 3:.1f}" height="{h - 3}" rx="{(h - 3) / 2}" fill="url(#{uid}b)" stroke="url(#{uid}s)" stroke-width="2"/>
  <circle cx="24" cy="23" r="12" fill="#2a2f55"/>
  <g transform="translate(24 23)">{ICONS[key]}</g>
  <text x="44" y="19" class="t" font-size="9" font-weight="700" fill="#a5b4fc">{x(label)}</text>
  <text x="44" y="33" class="t" font-size="12" font-weight="700" fill="#fff">{x(value)}</text>"""
    return svg(round(w), h, body, f"{label}: {value}")


# ---------------------------------------------------------------- readme

def stats_line(s: dict) -> str:
    # HTML tags: the template puts this inside a <p>, where Markdown isn't parsed.
    repos = len(s["repos"])
    return (f"<b>{repos}</b> public {'repository' if repos == 1 else 'repositories'}, "
            f"<b>{s['stars']}</b> {'star' if s['stars'] == 1 else 'stars'}, "
            f"<b>{s['contributions']}</b> contributions in the last year, "
            f"a longest streak of <b>{s['streak']}</b> {'day' if s['streak'] == 1 else 'days'} "
            f"and <b>{s['followers']}</b> {'follower' if s['followers'] == 1 else 'followers'}.")


def links_html() -> str:
    tags = [f'<a href="{url}"><img src="assets/link-{key}.svg" alt="{x(label)}: {x(value)}" height="46"></a>'
            for key, label, value, url in LINKS]
    return "\n  ".join(tags)


def main() -> None:
    s = summarize(fetch())
    ASSETS.mkdir(exist_ok=True)
    (ASSETS / "galaxy.svg").write_text(galaxy(s))
    (ASSETS / "projects.svg").write_text(projects(s))
    (ASSETS / "stack.svg").write_text(stack(s))
    for key, label, value, _ in LINKS:
        (ASSETS / f"link-{key}.svg").write_text(pill(key, label, value))
    tpl = (ROOT / "README.template.md").read_text()
    readme = tpl.replace("{{STATS}}", stats_line(s)).replace("{{LINKS}}", links_html())
    (ROOT / "README.md").write_text(readme)
    print(stats_line(s))


if __name__ == "__main__":
    main()
