"""The galaxy card: a retro Mac window where each star is a public repository.

Fonts: VT323 and Instrument Serif (SIL Open Font License, texts in fonts/).
"""
from __future__ import annotations

import base64
import math
import random
from html import escape
from pathlib import Path

FONTS = Path(__file__).resolve().parent.parent / "fonts"
W, H, BAR = 840, 410, 28
INK, PAPER, BAR_COLOR = "#14110F", "#F4F1EA", "#4B4370"
NIGHT, SOFT, SHADOW = "#1D1A2B", "#BDB7CB", "#37314F"
# the brand pastels, turned down so they are easy on the eyes at night
ARMS = ["#7FA68A", "#DCC583", "#D79DB0", "#93B4CC", "#B3A0DB"]
# where the twelve repositories updated last go; the name is always on the right
STARS = [(612, 64), (410, 90), (626, 112), (384, 136), (612, 160), (172, 176),
         (262, 210), (616, 208), (170, 248), (594, 256), (330, 290), (548, 314)]


def font(name: str, file: str) -> str:
    data = base64.b64encode((FONTS / file).read_bytes()).decode()
    return f"@font-face{{font-family:{name};src:url(data:font/woff;base64,{data})}}"


def rect(x: float, y: float, w: float, h: float, fill: str, extra: str = "") -> str:
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{fill}"{extra}/>'


def snap(v: float) -> int:
    return round(v / 3) * 3


def spiral(langs: list[dict], rng: random.Random, cx: int, cy: int) -> str:
    """Three arms of square dots; each language gets its share of them."""
    tilt, squash = math.radians(-13), .44
    # at least a few dots of every color, so small languages can be seen
    shares = [max(l["pct"], .08) for l in langs]
    out = []
    for arm in range(3):
        for _ in range(380):
            th = .8 + (3.5 * math.pi - .8) * math.sqrt(rng.random())
            r, a = 19.5 * math.exp(.245 * th), th + 2 * math.pi * arm / 3
            px = r * math.cos(a) + rng.gauss(0, 2 + r * .05)
            py = (r * math.sin(a) + rng.gauss(0, 2 + r * .05)) * squash
            x = cx + px * math.cos(tilt) - py * math.sin(tilt)
            y = cy + px * math.sin(tilt) + py * math.cos(tilt)
            color = rng.choices(ARMS[:len(langs)], shares)[0]
            size, far = rng.choice((3, 3, 4, 5)), rng.uniform(.55, 1)
            tw = f' class="tw" style="animation-delay:{rng.uniform(0, 5):.1f}s"' if rng.random() < .2 else f' opacity="{far:.2f}"'
            if 14 < x < W - 18 and BAR + 8 < y < H - 48 and not (x < 352 and y < 128):
                out.append(rect(snap(x), snap(y), size, size, color, tw))
    out += [rect(snap(cx) - w / 2, snap(cy) - h / 2, w, h, c) for w, h, c in
            ((33, 9, ARMS[1]), (21, 15, ARMS[1]), (9, 21, ARMS[1]), (15, 9, "#FFFFFF"), (9, 15, "#FFFFFF"))]
    return "".join(out)


def galaxy(s: dict, user: str) -> str:
    rng = random.Random(user)
    langs = (s["stack"] or [{"name": "Code", "pct": 1.0}])[:5]
    back = "".join(rect(snap(rng.uniform(8, W - 14)), snap(rng.uniform(BAR + 8, H - 14)), 2, 2, PAPER,
                        f' opacity="{rng.uniform(.15, .5):.2f}"') for _ in range(110))

    labels = []
    for repo, (x, y) in zip(s["repos"], STARS):
        stars = f' \u2605{repo["stargazerCount"]}' if repo["stargazerCount"] else ""
        fit = int((W - 18 - x - 14) / 7.2) - len(stars)
        text = (repo["name"] if len(repo["name"]) <= fit else repo["name"][:fit - 2] + "..") + stars
        tw = len(text) * 7.2
        labels.append(rect(x + 11, y - 8, tw + 6, 18, NIGHT, ' opacity=".85"')
                      + f'<text x="{x + 14}" y="{y + 6}" class="v" font-size="18" textLength="{tw:.0f}" fill="{PAPER}">{escape(text)}</text>'
                      + rect(x - 8, y - 1, 18, 4, "#FFFFFF") + rect(x - 1, y - 8, 4, 18, "#FFFFFF") + rect(x - 3, y - 3, 8, 8, "#FFFFFF"))

    legend, lx = [], 30
    for l, color in zip(langs, ARMS):
        word = f'{l["name"]} {l["pct"] * 100:.0f}%'
        legend.append(rect(lx, H - 31, 10, 10, color)
                      + f'<text x="{lx + 16}" y="{H - 21}" class="v" font-size="18" fill="{PAPER}">{escape(word)}</text>')
        lx += 16 + len(word) * 7.4 + 20

    sub = f'{len(s["repos"])} repos' + (f' \u00b7 {s["stars"]} stars' if s["stars"] else "")
    title = f"A galaxy where each bright star is one of @{user}'s public repositories"
    chrome = (rect(0, 0, W - 5, BAR, BAR_COLOR) + rect(0, BAR - 2, W - 5, 2, INK)
              + "".join(rect(12 + i * 18, 8, 11, 11, c, f' stroke="{INK}" stroke-width="2"') for i, c in enumerate((ARMS[2], ARMS[1], ARMS[0])))
              + f'<text x="{(W - 5) / 2}" y="19" text-anchor="middle" class="v" font-size="18" fill="{PAPER}">@{escape(user)}</text>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H + 5}" viewBox="0 0 {W} {H + 5}" role="img" aria-label="{escape(title)}">
<title>{escape(title)}</title>
<style>{font("V", "vt323.woff")}{font("S", "serif-italic.woff")}
.v{{font-family:V,ui-monospace,Menlo,monospace;font-variant-ligatures:none}}.s{{font-family:S,Georgia,serif}}
.tw{{animation:tw 5s steps(4) infinite}}@keyframes tw{{50%{{opacity:.25}}}}@media (prefers-reduced-motion:reduce){{.tw{{animation:none}}}}</style>
{rect(5, 5, W - 5, H, SHADOW)}<g shape-rendering="crispEdges">{rect(0, 0, W - 5, H, NIGHT)}{back}{spiral(langs, rng, 500, 208)}</g>{"".join(labels)}
<text x="28" y="{BAR + 56}" class="s" font-size="50" letter-spacing="-.5" fill="{PAPER}">My repo galaxy</text>
<text x="30" y="{BAR + 82}" class="v" font-size="20" fill="{SOFT}">{sub}</text>
{"".join(legend)}{chrome}
<rect x="1" y="1" width="{W - 7}" height="{H - 2}" fill="none" stroke="{INK}" stroke-width="2"/></svg>
"""
