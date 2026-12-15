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
import subprocess
import urllib.request
from datetime import datetime, timezone
from html import escape
from pathlib import Path

import galaxy

USER = "valalfuzzi"
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
MAX_PROJECTS = 6

SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
FALLBACK_COLOR = "#B9B2A4"
INK, PAPER, SOFT, NIGHT, OFF = "#14110F", "#F4F1EA", "#BDB7CB", galaxy.NIGHT, "#38334C"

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
    stack = [l for l in stack if l["pct"] >= 0.01][:5]
    # brand colors instead of GitHub's: each language keeps the same one everywhere
    brand = {l["name"]: galaxy.ARMS[i] for i, l in enumerate(stack)}
    for l in stack:
        l["color"] = brand[l["name"]]
    for r in repos:
        for e in r["languages"]["edges"]:
            e["node"]["color"] = brand.get(e["node"]["name"], FALLBACK_COLOR)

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
  {galaxy.font("V", "vt323.woff")}
  .t {{ font-family: {SANS}; }}
  .m {{ font-family: V, {MONO}; font-variant-ligatures: none; }}
  .blink {{ animation: blink 1.1s steps(1) infinite; }}
  @keyframes blink {{ 50% {{ opacity: 0 }} }}
  @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} }}
"""


def panel(x0: float, y0: float, w: float, h: float, fill: str = NIGHT, shadow: int = 5) -> str:
    """A flat card: ink border and a hard shadow, no gradients."""
    return (f'<rect x="{x0 + shadow}" y="{y0 + shadow}" width="{w}" height="{h}" fill="{galaxy.SHADOW}"/>'
            f'<rect x="{x0 + 1}" y="{y0 + 1}" width="{w - 2}" height="{h - 2}" fill="{fill}" stroke="{INK}" stroke-width="2"/>')


def svg(w: int, h: int, body: str, title: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" role="img" aria-label="{x(title)}">\n'
            f'  <title>{x(title)}</title>\n  <style>{BASE_STYLE}</style>\n{body}\n</svg>\n')


# ---------------------------------------------------------------- cards

def donut(cx: float, cy: float, langs: list[dict]) -> str:
    r, circ = 22, 2 * math.pi * 22
    out = [f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#38334C" stroke-width="7"/>']
    start = 0.0
    for l in langs:
        length = circ * l["pct"]
        out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{l["color"]}" '
                   f'stroke-width="7" stroke-dasharray="{length:.2f} {circ:.2f}" '
                   f'stroke-dashoffset="{-start:.2f}" transform="rotate(-90 {cx} {cy})"/>')
        start += length
    top = langs[0]["pct"] * 100 if langs else 0
    out.append(f'<text x="{cx}" y="{cy + 5}" text-anchor="middle" class="m" font-size="16" '
               f'fill="{PAPER}">{top:.0f}%</text>')
    return "".join(out)


def projects(s: dict) -> str:
    items = s["projects"]
    w, gap, ch = 840, 22, 138
    cols = 1 if len(items) <= 1 else 2
    cw = (w - 6 - gap * (cols - 1)) / cols
    rows = max(1, math.ceil(len(items) / cols))
    h = rows * (ch + gap) - gap + 6

    cards = []
    for i, repo in enumerate(items):
        x0, y0 = (i % cols) * (cw + gap), (i // cols) * (ch + gap)
        edges = repo["languages"]["edges"]
        total = sum(e["size"] for e in edges) or 1
        langs = [{"pct": e["size"] / total, "color": e["node"]["color"] or FALLBACK_COLOR} for e in edges]
        text_w = int((cw - (112 if langs else 36)) / 6.9)
        desc = wrap((repo["description"] or "No description yet.").split(" · ")[0], text_w, 3)
        desc_svg = "".join(f'<text x="{x0 + 18}" y="{y0 + 54 + j * 17}" class="m" font-size="17" fill="{PAPER}">{x(line)}</text>'
                           for j, line in enumerate(desc))
        ring = donut(x0 + cw - 46, y0 + 72, langs) if langs else ""
        stars = f'★ {repo["stargazerCount"]}   ' if repo["stargazerCount"] else ""
        cards.append(f"""
  {panel(x0, y0, cw, ch)}
  <rect x="{x0 + 2}" y="{y0 + 2}" width="{cw - 4}" height="28" fill="{galaxy.BAR_COLOR}"/>
  <rect x="{x0 + 1}" y="{y0 + 30}" width="{cw - 2}" height="2" fill="{INK}"/>
  <text x="{x0 + 18}" y="{y0 + 22}" class="m" font-size="20" fill="{PAPER}">{x(repo["name"])}</text>
  {desc_svg}
  {ring}
  <text x="{x0 + 18}" y="{y0 + ch - 13}" class="m" font-size="16" fill="{SOFT}">{stars}updated {ago(repo["pushedAt"])}</text>""")
    return svg(w, h, "".join(cards), "My public projects")


def stack(s: dict) -> str:
    """Languages as rows of dots: 40 dots are 100%."""
    langs = s["stack"]
    w, h = 840, 28 + 32 * len(langs) + 14
    rows = []
    for i, l in enumerate(langs):
        y = 42 + i * 32
        on = max(1, round(l["pct"] * 40))
        dots = "".join(f'<rect x="{262 + k * 13}" y="{y - 11}" width="11" height="13" '
                       f'fill="{l["color"] if k < on else "#38334C"}"/>' for k in range(40))
        rows.append(f'<text x="26" y="{y}" class="m" font-size="21" fill="{PAPER}">{x(l["name"])}</text>'
                    f'<text x="240" y="{y}" text-anchor="end" class="m" font-size="20" fill="{PAPER}">{l["pct"] * 100:.0f}%</text>{dots}')
    return svg(w, h, panel(0, 0, w - 6, h - 6) + "".join(rows), "Languages across my repositories")


ICONS = {
    # GitHub mark, scaled to a 14px box.
    "github": '<path transform="translate(-7 -7) scale(.875)" fill="#F4F1EA" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"/>',
    "web": '<circle r="6" fill="none" stroke="#F4F1EA" stroke-width="1.4"/><ellipse rx="2.6" ry="6" fill="none" stroke="#F4F1EA" stroke-width="1.2"/><line x1="-6" x2="6" stroke="#F4F1EA" stroke-width="1.2"/>',
    "heart": '<path fill="#D79DB0" d="M0 5.5C-4.5 2.6-6.3.4-6.3-2c0-1.8 1.4-3.3 3.2-3.3 1.3 0 2.4.7 3.1 1.8.7-1.1 1.8-1.8 3.1-1.8 1.8 0 3.2 1.5 3.2 3.3 0 2.4-1.8 4.6-6.3 7.5z"/>',
    "mail": '<rect x="-6.5" y="-4.5" width="13" height="9" rx="1.5" fill="none" stroke="#F4F1EA" stroke-width="1.3"/><path d="M-6 -3.5 0 1 6 -3.5" fill="none" stroke="#F4F1EA" stroke-width="1.3"/>',
    "in": '<text y="4" text-anchor="middle" font-family="Arial,sans-serif" font-size="11" font-weight="700" fill="#F4F1EA">in</text>',
}


def pill(key: str, label: str, value: str) -> str:
    w, h = 46 + max(len(value), len(label)) * 7.2 + 14, 46
    body = f"""{panel(0, 0, w - 4, h - 4, galaxy.BAR_COLOR, 4)}
  <g transform="translate(22 21)">{ICONS[key]}</g>
  <text x="40" y="18" class="m" font-size="15" fill="{SOFT}">{x(label)}</text>
  <text x="40" y="32" class="t" font-size="12" font-weight="700" fill="{PAPER}">{x(value)}</text>"""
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
    (ASSETS / "galaxy.svg").write_text(galaxy.galaxy(s, USER))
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
