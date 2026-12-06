#!/usr/bin/env python3
"""Generate the animated SVG cards used by the profile README.

Reads live data from the GitHub GraphQL API and writes assets/*.svg.
Token: GH_TOKEN or GITHUB_TOKEN env var; locally falls back to `gh auth token`.
Pillow is optional (only used to turn the avatar into ASCII art).
"""
import base64
import hashlib
import html
import json
import math
import os
import random
import re
import subprocess
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

# ── Editable profile content ────────────────────────────────────────────────
LOGIN = os.environ.get("PROFILE_LOGIN", "Alexisvop")
ROLE = None                      # None → uses your GitHub bio
STATUS = "Building | Learning | Shipping"
FEATURED = []                    # repo names; empty → your pinned repos
MAX_LANGS = 5                    # rows in the Language Stack card
JOB_TITLE = "Systems & database engineer"   # "Role" line of the neofetch card
LS_COUNT = 6                     # repos in `ls ~/projects` (most recently pushed)
# ────────────────────────────────────────────────────────────────────────────

OUT = Path(__file__).resolve().parent.parent / "assets"
NOW = datetime.now(timezone.utc)

G1, G2, G3 = "#22c55e", "#4ade80", "#86efac"
DIM, BORDER, PANEL = "#2f6b45", "#1f9d4c", "#07110b"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
SANS = "'Segoe UI',Ubuntu,'Helvetica Neue',Helvetica,Arial,sans-serif"
CW = 0.6  # monospace glyph width / font size

QUERY = """
query($login: String!) {
  user(login: $login) {
    name login bio location createdAt avatarUrl(size: 200)
    followers { totalCount }
    following { totalCount }
    pinnedItems(first: 6, types: REPOSITORY) { nodes { ... on Repository { ...R } } }
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
      totalCount nodes { ...R }
    }
    contributionsCollection {
      totalCommitContributions totalPullRequestContributions totalPullRequestReviewContributions
      contributionCalendar {
      totalContributions
      weeks { contributionDays { contributionCount contributionLevel date } }
    } }
  }
}
fragment R on Repository {
  name description url stargazerCount forkCount pushedAt
  repositoryTopics(first: 6) { nodes { topic { name } } }
  primaryLanguage { name color }
  languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
    totalSize edges { size node { name color } }
  }
}
"""


# ── helpers ─────────────────────────────────────────────────────────────────
def token():
    for var in ("GH_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(var):
            return os.environ[var]
    return subprocess.run(["gh", "auth", "token"], capture_output=True,
                          text=True, check=True).stdout.strip()


def fetch_user():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": f"bearer {token()}", "User-Agent": "profile-cards"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors"):
        raise SystemExit(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]


def fetch_bytes(url):
    req = urllib.request.Request(url, headers={"User-Agent": "profile-cards"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read(), r.headers.get_content_type()


def esc(s):
    return html.escape(str(s), quote=True)


def trunc(s, n):
    s = (s or "").strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def wrap(s, width, lines):
    words, out = (s or "").split(), []
    while words and len(out) < lines - 1:
        cur = words.pop(0)
        while words and len(cur) + 1 + len(words[0]) <= width:
            cur += " " + words.pop(0)
        out.append(cur)
    if words:
        out.append(trunc(" ".join(words), width))
    return out


def rnd(key):
    """Deterministic pseudo-random in [0,1) so regenerated files only change with data."""
    return int(hashlib.md5(key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def readable(color):
    """Lighten colours that are too dark to read on the near-black background."""
    color = (color or "#8b949e").lstrip("#")
    r, g, b = (int(color[i:i + 2], 16) for i in (0, 2, 4))
    lum = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255
    if lum < 0.35:
        k = 0.45
        r, g, b = (int(c + (255 - c) * k) for c in (r, g, b))
    return f"#{r:02x}{g:02x}{b:02x}"


def ago(iso):
    days = (NOW - datetime.fromisoformat(iso.replace("Z", "+00:00"))).days
    if days < 1:
        return "today"
    if days < 30:
        return f"{days}d ago"
    if days < 365:
        return f"{days // 30}mo ago"
    return f"{days // 365}y ago"


def mono_text(x, y, s, size, fill, extra="", fit=True):
    """Monospace text forced to its nominal width so animations line up in any font."""
    length = f' textLength="{len(s) * size * CW:.1f}" lengthAdjust="spacing"' if fit and s else ""
    return (f'<text x="{x}" y="{y}" font-family="{MONO}" font-size="{size}" fill="{fill}"'
            f' xml:space="preserve"{length} {extra}>{esc(s)}</text>')


BASE_CSS = """
@keyframes driftA{50%{transform:translate(70px,25px)}}
@keyframes driftB{50%{transform:translate(-80px,-15px)}}
@keyframes driftC{50%{transform:translate(-35px,-35px)}}
@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}
@keyframes pulse{0%,100%{opacity:.35}50%{opacity:1}}
@keyframes fi{from{opacity:0}to{opacity:1}}
@keyframes fu{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
.ga{animation:driftA 14s ease-in-out infinite}
.gb{animation:driftB 18s ease-in-out infinite}
.gc{animation:driftC 16s ease-in-out infinite}
.blink{animation:blink 1.05s step-end infinite}
.pulse{animation:pulse 2.4s ease-in-out infinite}
.fi{animation:fi .6s ease-out both}
.fu{animation:fu .6s cubic-bezier(.2,.8,.2,1) both}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""


def card(w, h, body, label, css="", defs=""):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}">
<title>{esc(label)}</title>
<style>{BASE_CSS}{css}</style>
<defs>
<radialGradient id="gA"><stop offset="0" stop-color="#16a34a" stop-opacity=".75"/><stop offset="1" stop-color="#16a34a" stop-opacity="0"/></radialGradient>
<radialGradient id="gB"><stop offset="0" stop-color="#a3a312" stop-opacity=".45"/><stop offset="1" stop-color="#a3a312" stop-opacity="0"/></radialGradient>
<radialGradient id="gC"><stop offset="0" stop-color="#4c1d95" stop-opacity=".7"/><stop offset="1" stop-color="#4c1d95" stop-opacity="0"/></radialGradient>
<clipPath id="frame"><rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="18"/></clipPath>
{defs}
</defs>
<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="18" fill="#050906"/>
<g clip-path="url(#frame)">
<ellipse class="ga" cx="{w * .22:.0f}" cy="0" rx="300" ry="150" fill="url(#gA)"/>
<ellipse class="gb" cx="{w * .58:.0f}" cy="{h}" rx="280" ry="120" fill="url(#gB)"/>
<ellipse class="gc" cx="{w}" cy="{h * .8:.0f}" rx="220" ry="180" fill="url(#gC)"/>
{body}
</g>
<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="18" fill="none" stroke="{BORDER}" stroke-opacity=".85"/>
</svg>
"""


def panel(x, y, w, h, rx=14):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{PANEL}" '
            f'fill-opacity=".55" stroke="{BORDER}" stroke-opacity=".55"/>')


# ── data shaping ────────────────────────────────────────────────────────────
def language_stack(repos):
    """Repository-weighted: each repo contributes its language shares, summing to 1."""
    totals, colors = {}, {}
    for r in repos:
        size = r["languages"]["totalSize"]
        for e in r["languages"]["edges"] if size else []:
            n = e["node"]["name"]
            totals[n] = totals.get(n, 0) + e["size"] / size
            colors[n] = e["node"]["color"]
    grand = sum(totals.values()) or 1
    ranked = sorted(totals.items(), key=lambda kv: -kv[1])
    return [(n, v / grand * 100, colors[n] or "#8b949e") for n, v in ranked]


def ascii_avatar(img_bytes, cols=52, rows=24):
    try:
        from io import BytesIO
        from PIL import Image, ImageOps
    except ImportError:
        return None
    ramp = " .:-=+*#%@"
    img = Image.open(BytesIO(img_bytes)).convert("L")
    img = ImageOps.autocontrast(img.resize((cols, rows)), cutoff=2)
    px = img.load()
    def glyph(v):  # drop the darkest third so the background reads as empty space
        return " " if v < 85 else ramp[min(len(ramp) - 1, 1 + (v - 85) * (len(ramp) - 1) // 171)]
    return ["".join(glyph(px[x, y]) for x in range(cols)) for y in range(rows)]


# ── cards ───────────────────────────────────────────────────────────────────
def header_card(u, langs, avatar_uri):
    w, h = 900, 250
    login, bio = u["login"].lower(), ROLE or u["bio"] or ""
    body = [panel(24, 22, w - 48, h - 44, 16)]
    cx, cy, r = 112, 100, 46

    body.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{G1}" stroke-width="2">'
                f'<animate attributeName="r" values="{r};{r + 16}" dur="2.6s" repeatCount="indefinite"/>'
                f'<animate attributeName="stroke-opacity" values=".7;0" dur="2.6s" repeatCount="indefinite"/></circle>')
    if avatar_uri:
        body.append(f'<image href="{avatar_uri}" x="{cx - r}" y="{cy - r}" width="{2 * r}" height="{2 * r}" '
                    f'clip-path="url(#av)" preserveAspectRatio="xMidYMid slice"/>')
    body.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{G1}" stroke-width="3"/>')

    body.append(f'<g class="fu" style="animation-delay:.1s">'
                + mono_text(180, 80, f"@{login}", 12, G2, 'font-weight="700" letter-spacing="3"', fit=False)
                + '</g>')
    body.append(f'<path d="M300 66 Q 420 52 520 82" fill="none" stroke="{G1}" stroke-opacity=".55" '
                f'stroke-width="1.5" stroke-dasharray="260" stroke-dashoffset="260">'
                f'<animate attributeName="stroke-dashoffset" values="260;0" dur="1.6s" begin=".3s" fill="freeze"/></path>')
    body.append(f'<text class="fu" style="animation-delay:.2s" x="178" y="132" font-family="{SANS}" '
                f'font-size="46" font-weight="800" letter-spacing="-1" fill="url(#shine)">{esc(u["name"] or u["login"])}</text>')

    # typing bio
    size, bio = 15, trunc(bio, 62)
    cw, start, n = size * CW, 180, len(bio)
    steps = ";".join(f"{i * cw:.1f}" for i in range(n + 1))
    xs = ";".join(f"{start + i * cw + 2:.1f}" for i in range(n + 1))
    dur = max(1.0, n * 0.055)
    body.append(f'<clipPath id="type"><rect x="{start}" y="146" width="0" height="24">'
                f'<animate attributeName="width" values="{steps}" calcMode="discrete" dur="{dur:.2f}s" begin=".8s" fill="freeze"/>'
                f'</rect></clipPath>')
    body.append(f'<g clip-path="url(#type)">{mono_text(start, 164, bio, size, G3)}</g>')
    body.append(f'<rect class="blink" x="{start + 2}" y="150" width="8" height="17" fill="{G2}">'
                f'<animate attributeName="x" values="{xs}" calcMode="discrete" dur="{dur:.2f}s" begin=".8s" fill="freeze"/></rect>')

    # language chips
    x = 56
    for i, (name, _, _) in enumerate(langs[:4]):
        cwid = max(96, int(len(name) * 7.4 + 40))
        body.append(f'<g class="fu" style="animation-delay:{1.0 + i * .15:.2f}s">'
                    f'<rect x="{x}" y="180" width="{cwid}" height="26" rx="13" fill="{G1}" fill-opacity=".06" '
                    f'stroke="{G1}" stroke-opacity=".6"/>'
                    f'<text x="{x + 14}" y="197" font-family="{SANS}" font-size="12" font-weight="700" fill="{G2}">{esc(name)}</text></g>')
        x += cwid + 14

    body.append(f'<circle class="pulse" cx="{w - 70}" cy="78" r="4" fill="{G1}"/>')
    defs = (f'<clipPath id="av"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath>'
            f'<linearGradient id="shine" x1="0" x2="1"><stop offset="0" stop-color="{G1}"/>'
            f'<stop offset=".45" stop-color="{G1}"/><stop offset=".5" stop-color="#bbf7d0"/>'
            f'<stop offset=".55" stop-color="{G1}"/><stop offset="1" stop-color="{G1}"/>'
            f'<animateTransform attributeName="gradientTransform" type="translate" values="-1 0;1 0" '
            f'dur="4s" repeatCount="indefinite"/></linearGradient>')
    return card(w, h, "\n".join(body), f"{u['name']} (@{u['login']}) — {bio}", defs=defs)


def terminal_card(u, info, art):
    w, h = 900, 470
    login = u["login"].lower()
    body = [f'<rect x="0" y="0" width="{w}" height="38" fill="#0b1510" fill-opacity=".85"/>',
            f'<line x1="0" y1="38" x2="{w}" y2="38" stroke="{BORDER}" stroke-opacity=".6"/>']
    for i, c in enumerate(("#ff5f56", "#ffbd2e", "#27c93f")):
        body.append(f'<circle cx="{24 + i * 18}" cy="19" r="5" fill="{c}"/>')
    body.append(mono_text(w / 2, 23, f"{login}@github ~ $ ./profile-scan --live", 11, G2,
                          'text-anchor="middle"', fit=False))
    body.append(f'<circle class="blink" cx="{w - 62}" cy="19" r="3.5" fill="{G1}"/>'
                + mono_text(w - 52, 23, "LIVE", 10, G2, 'font-weight="700"', fit=False))

    # VISUAL.MAP
    body.append(panel(24, 56, 330, 390, 10))
    body.append(mono_text(40, 76, "VISUAL.MAP", 9, G2, 'font-weight="700" letter-spacing="2"', fit=False))
    if art:
        size, lh = 9.5, 13
        width = len(art[0]) * size * CW
        x0, y0 = 24 + (330 - width) / 2, 98 + (340 - len(art) * lh) / 2
        for i, row in enumerate(art):
            if row.strip():
                body.append(f'<g class="fi" style="animation-delay:{.2 + i * .05:.2f}s">'
                            + mono_text(f"{x0:.1f}", f"{y0 + i * lh:.1f}", row, size, G2, 'fill-opacity=".85"')
                            + '</g>')
    else:
        body.append(mono_text(189, 250, "[ no signal ]", 12, DIM, 'text-anchor="middle"', fit=False))

    # SYSTEM.INFO
    body.append(panel(370, 56, 506, 390, 10))
    body.append(mono_text(386, 76, "SYSTEM.INFO", 9, G2, 'font-weight="700" letter-spacing="2"', fit=False))
    for i, (k, v) in enumerate(info):
        y = 106 + i * 28.5
        body.append(f'<g class="fu" style="animation-delay:{.3 + i * .09:.2f}s">'
                    + mono_text(388, y, k, 12, G2, 'font-weight="700"', fit=False)
                    + mono_text(500, y, "·" * 16, 10, DIM)
                    + mono_text(612, y, trunc(str(v), 34), 12, G3, fit=False)
                    + '</g>')

    # CRT lines + scan beam
    body.append(f'<rect x="0" y="38" width="{w}" height="{h - 38}" fill="url(#crt)"/>')
    body.append(f'<rect class="scan" x="0" y="-70" width="{w}" height="70" fill="url(#beam)"/>')
    css = f"@keyframes scan{{from{{transform:translateY(40px)}}to{{transform:translateY({h + 70}px)}}}}" \
          ".scan{animation:scan 5.5s linear infinite}"
    defs = (f'<linearGradient id="beam" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{G1}" stop-opacity="0"/>'
            f'<stop offset=".5" stop-color="{G1}" stop-opacity=".28"/><stop offset="1" stop-color="{G1}" stop-opacity="0"/></linearGradient>'
            f'<pattern id="crt" width="4" height="4" patternUnits="userSpaceOnUse">'
            f'<rect width="4" height="1" fill="{G1}" fill-opacity=".05"/></pattern>')
    return card(w, h, "\n".join(body), f"System info for @{u['login']}", css=css, defs=defs)


def donut(cx, cy, repo, uid, delay):
    r, sw = 22, 7
    c = 2 * math.pi * r
    size = repo["languages"]["totalSize"]
    parts = [(e["size"] / size, e["node"]["color"] or "#8b949e") for e in repo["languages"]["edges"]] if size else []
    if len(parts) > 4:
        parts = parts[:4] + [(sum(p for p, _ in parts[4:]), "#6e7681")]
    out = [f'<mask id="m{uid}"><circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#fff" stroke-width="{sw + 4}" '
           f'stroke-dasharray="{c:.2f}" stroke-dashoffset="{c:.2f}" transform="rotate(-90 {cx} {cy})">'
           f'<animate attributeName="stroke-dashoffset" values="{c:.2f};0" dur="1.3s" begin="{delay:.2f}s" '
           f'fill="freeze" calcMode="spline" keySplines=".2 .8 .2 1" keyTimes="0;1"/></circle></mask>',
           f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#1d2a22" stroke-width="{sw}"/>',
           f'<g mask="url(#m{uid})" transform="rotate(-90 {cx} {cy})">']
    off = 0
    for frac, color in parts:
        seg = frac * c
        out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="{sw}" '
                   f'stroke-dasharray="{seg:.2f} {c - seg:.2f}" stroke-dashoffset="{-off:.2f}"/>')
        off += seg
    out.append("</g>")
    pct = f"{round(parts[0][0] * 100)}%" if parts else "—"
    out.append(f'<text x="{cx}" y="{cy + 3.5}" text-anchor="middle" font-family="{MONO}" font-size="10" '
               f'font-weight="700" fill="#e6edf3">{pct}</text>')
    return "".join(out)


def projects_card(repos):
    w = 900
    cw, ch, gap, top = (w - 48 - 18) / 2, 136, 16, 72
    rows = math.ceil(len(repos) / 2)
    h = top + rows * ch + (rows - 1) * gap + 30
    body = [mono_text(44, 40, "PROJECTS.LIST", 11, G2, 'font-weight="700" letter-spacing="2"', fit=False),
            mono_text(176, 40, "./projects.sh --all", 10, G3, 'fill-opacity=".6"', fit=False),
            mono_text(w - 44, 40, f"{len(repos)} projects", 10, G2, 'text-anchor="end"', fit=False),
            f'<line x1="44" y1="52" x2="{w - 44}" y2="52" stroke="{G1}" stroke-opacity=".5"/>']
    for i, r in enumerate(repos):
        x0, y0 = 24 + (i % 2) * (cw + 18), top + (i // 2) * (ch + gap)
        d = .2 + i * .15
        g = [f'<g class="fu" style="animation-delay:{d:.2f}s">',
             f'<rect x="{x0}" y="{y0}" width="{cw}" height="{ch}" rx="10" fill="{PANEL}" fill-opacity=".6" '
             f'stroke="{BORDER}" stroke-opacity=".6"/>',
             f'<line x1="{x0}" y1="{y0 + 24}" x2="{x0 + cw}" y2="{y0 + 24}" stroke="{BORDER}" stroke-opacity=".5"/>',
             mono_text(x0 + 12, y0 + 16, f"• {trunc(r['name'], 40)}", 9.5, G3, fit=False),
             f'<circle class="pulse" style="animation-delay:{rnd(r["name"]) * 2:.2f}s" cx="{x0 + cw - 14}" cy="{y0 + 12}" r="3" fill="{G1}"/>']
        title = trunc(r["name"], 27)
        g.append(mono_text(x0 + 14, y0 + 48, title, 15, G2, 'font-weight="700"'))
        g.append(f'<rect class="blink" x="{x0 + 18 + len(title) * 9:.1f}" y="{y0 + 45}" width="9" height="2.5" fill="{G2}"/>')
        for j, line in enumerate(wrap(r["description"] or "No description yet.", 46, 2)):
            g.append(mono_text(x0 + 14, y0 + 66 + j * 14, line, 10, G3, 'fill-opacity=".85"', fit=False))
        topics = [t["topic"]["name"] for t in r["repositoryTopics"]["nodes"]][:3] \
            or ([r["primaryLanguage"]["name"]] if r["primaryLanguage"] else [])
        tx = x0 + 14
        for t in topics:
            tw = len(t) * 5.6 + 18
            if tx + tw > x0 + cw - 90:
                break
            g.append(f'<rect x="{tx:.1f}" y="{y0 + 92}" width="{tw:.1f}" height="16" rx="8" fill="{G1}" '
                     f'fill-opacity=".07" stroke="{G1}" stroke-opacity=".55"/>')
            g.append(mono_text(f"{tx + 9:.1f}", y0 + 103.5, t, 8.5, G2, fit=False))
            tx += tw + 6
        g.append(f'<text x="{x0 + 14}" y="{y0 + 126}" font-family="{MONO}" font-size="9.5">'
                 f'<tspan fill="#f472b6">★</tspan><tspan fill="{G3}" font-weight="700"> {r["stargazerCount"]}</tspan>'
                 f'<tspan fill="{DIM}" dx="8">updated {ago(r["pushedAt"])}</tspan></text>')
        g.append("</g>")
        g.append(donut(round(x0 + cw - 50), y0 + 78, r, i, d + .3))
        body.append("".join(g))
    return card(w, h, "\n".join(body), "Featured projects")


def languages_card(langs):
    w, rows = 900, langs[:MAX_LANGS]
    top = 124
    h = top + len(rows) * 30 + 14
    body = [panel(24, 20, w - 48, h - 40, 16),
            f'<text class="fu" x="52" y="62" font-family="{SANS}" font-size="27" font-weight="800" '
            f'letter-spacing="-.5" fill="{G1}">Language Stack</text>',
            f'<text class="fu" style="animation-delay:.1s" x="54" y="86" font-family="{SANS}" font-size="12.5" '
            f'font-weight="700" letter-spacing=".5" fill="{G3}">Repository-weighted technologies</text>',
            mono_text(w - 96, 60, "> stack.scan", 12, G2, 'text-anchor="end" font-weight="700"', fit=False),
            f'<rect class="blink" x="{w - 92}" y="50" width="7" height="13" fill="{G2}"/>']
    bx, bw = 300, w - 300 - 60
    for i, (name, pct, color) in enumerate(rows):
        y, d = top + i * 30, .3 + i * .12
        fill = readable(color)
        body.append(f'<g class="fu" style="animation-delay:{d:.2f}s">'
                    f'<circle cx="60" cy="{y - 4}" r="4.5" fill="{fill}"/>'
                    f'<text x="76" y="{y}" font-family="{SANS}" font-size="13" font-weight="700" fill="{G2}">{esc(name)}</text>'
                    f'<text x="{bx - 22}" y="{y}" text-anchor="end" font-family="{SANS}" font-size="13" '
                    f'font-weight="700" fill="{fill}">{pct:.0f}%</text>'
                    f'<rect x="{bx}" y="{y - 8}" width="{bw}" height="7" rx="3.5" fill="#1c2620"/></g>')
        final = max(4, bw * pct / 100)
        body.append(f'<rect x="{bx}" y="{y - 8}" width="0" height="7" rx="3.5" fill="{fill}">'
                    f'<animate attributeName="width" values="0;{final:.1f}" dur="1.2s" begin="{d + .2:.2f}s" '
                    f'fill="freeze" calcMode="spline" keySplines=".2 .8 .2 1" keyTimes="0;1"/></rect>')
    return card(w, h, "\n".join(body), "Language stack: " + ", ".join(f"{n} {p:.0f}%" for n, p, _ in rows))


def contributions_card(cal):
    w, h = 900, 262
    levels = {"NONE": "#121b15", "FIRST_QUARTILE": "#0e5a27", "SECOND_QUARTILE": "#15803d",
              "THIRD_QUARTILE": "#22c55e", "FOURTH_QUARTILE": "#4ade80"}
    weeks = cal["weeks"]
    step, cell = 14, 11
    x0, y0 = (w - len(weeks) * step) / 2, 130
    body = [panel(24, 20, w - 48, h - 40, 16),
            f'<text class="fu" x="52" y="62" font-family="{SANS}" font-size="27" font-weight="800" '
            f'letter-spacing="-.5" fill="{G1}">Contribution Activity</text>',
            f'<text class="fu" style="animation-delay:.1s" x="54" y="86" font-family="{SANS}" font-size="12.5" '
            f'font-weight="700" fill="{G3}">{cal["totalContributions"]} contributions in the last year</text>']
    lx = w - 250
    body.append(f'<text x="{lx}" y="90" font-family="{SANS}" font-size="10" fill="{G3}">Less</text>')
    for i, c in enumerate(levels.values()):
        body.append(f'<rect x="{lx + 30 + i * 14}" y="81" width="10" height="10" rx="2" fill="{c}"/>')
    body.append(f'<text x="{lx + 104}" y="90" font-family="{SANS}" font-size="10" fill="{G3}">More</text>')

    last_month, last_x = None, -99
    for wi, week in enumerate(weeks):
        x = x0 + wi * step
        month = week["contributionDays"][0]["date"][5:7]
        if month != last_month and x - last_x > 28:
            name = datetime.strptime(month, "%m").strftime("%b")
            body.append(f'<text x="{x:.1f}" y="{y0 - 8}" font-family="{SANS}" font-size="9.5" fill="{DIM}">{name}</text>')
            last_x = x
        last_month = month
        for day in week["contributionDays"]:
            wd = datetime.fromisoformat(day["date"]).isoweekday() % 7
            lvl = day["contributionLevel"]
            cls = "fi pulse" if lvl in ("THIRD_QUARTILE", "FOURTH_QUARTILE") else "fi"
            body.append(f'<rect class="{cls}" style="animation-delay:{wi * .02:.2f}s" x="{x:.1f}" '
                        f'y="{y0 + wd * step}" width="{cell}" height="{cell}" rx="2" fill="{levels[lvl]}">'
                        f'<title>{day["contributionCount"]} on {day["date"]}</title></rect>')
    css = ".fi.pulse{animation:fi .6s ease-out both,pulse 3s ease-in-out 2s infinite}"
    return card(w, h, "\n".join(body), f"{cal['totalContributions']} contributions in the last year", css=css)


# ── neofetch theme (assets/neofetch/) ───────────────────────────────────────
N_BG, N_BAR, N_LINE = "#0d1117", "#161b22", "#30363d"
N_BLUE, N_GREEN, N_TEXT, N_MUTED = "#58a6ff", "#3fb950", "#e6edf3", "#8b949e"
LANG_ABBR = {"Python": "Py", "JavaScript": "JS", "TypeScript": "TS", "Shell": "$_", "HTML": "</>",
             "CSS": "#", "C++": "C++", "C": "C", "TeX": "TeX", "Java": "J", "Go": "Go", "Rust": "Rs"}


def streaks(days):
    counts = [d["contributionCount"] for d in days]
    best = run = 0
    for c in counts:
        run = run + 1 if c else 0
        best = max(best, run)
    cur, i = 0, len(counts) - 1
    if i >= 0 and counts[i] == 0:  # today without activity yet doesn't break the streak
        i -= 1
    while i >= 0 and counts[i]:
        cur, i = cur + 1, i - 1
    return cur, best


def uptime(created):
    c = datetime.fromisoformat(created.replace("Z", "+00:00"))
    months = (NOW.year - c.year) * 12 + NOW.month - c.month - (NOW.day < c.day)
    y, m = divmod(months, 12)
    parts = [f"{y} year{'s' * (y != 1)}"] * bool(y) + [f"{m} month{'s' * (m != 1)}"] * bool(m)
    return ", ".join(parts or ["new"]) + " on GitHub"


def plural(n, word):
    return f"{n} {word}{'s' * (n != 1)}"


def lang_icon(x, y, name, color, s=16):
    color = color or "#8b949e"
    c = color.lstrip("#")
    lum = (0.2126 * int(c[:2], 16) + 0.7152 * int(c[2:4], 16) + 0.0722 * int(c[4:], 16)) / 255
    label = LANG_ABBR.get(name, name[:2])
    fs = 7 if len(label) > 2 else 8
    return (f'<rect x="{x}" y="{y}" width="{s}" height="{s}" rx="3.5" fill="{color}"/>'
            f'<text x="{x + s / 2}" y="{y + s / 2 + fs * .36:.1f}" text-anchor="middle" font-family="{MONO}" '
            f'font-size="{fs}" font-weight="800" fill="{"#0d1117" if lum > .55 else "#ffffff"}">{esc(label)}</text>')


def window(w, h, body, label, css="", titlebar=True, border=N_LINE, bg=N_BG):
    bar = (f'<path d="M1 13 a12 12 0 0 1 12 -12 H{w - 13} a12 12 0 0 1 12 12 V30 H1 Z" fill="{N_BAR}"/>'
           f'<circle cx="20" cy="15.5" r="5" fill="#ff5f56"/><circle cx="37" cy="15.5" r="5" fill="#ffbd2e"/>'
           f'<circle cx="54" cy="15.5" r="5" fill="#27c93f"/>') if titlebar else ""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}">
<title>{esc(label)}</title>
<style>{BASE_CSS}{css}</style>
<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="12" fill="{bg}"/>
{bar}
{body}
<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="12" fill="none" stroke="{border}"/>
</svg>
"""


def typed_command(x, y, prompt, cmd, size=13, begin=.3, uid="c"):
    """Prompt + command typed char by char, then a blinking block cursor. Returns (svg, end_time)."""
    cw = size * CW
    out, cx = [], x
    for text, color, bold in prompt:
        out.append(mono_text(f"{cx:.1f}", y, text, size, color, 'font-weight="700"' if bold else ""))
        cx += len(text) * cw
    n = len(cmd)
    dur = max(.4, n * .07)
    steps = ";".join(f"{i * cw:.1f}" for i in range(n + 1))
    xs = ";".join(f"{cx + i * cw + 2:.1f}" for i in range(n + 1))
    out.append(f'<clipPath id="{uid}"><rect x="{cx:.1f}" y="{y - size}" width="0" height="{size * 1.5}">'
               f'<animate attributeName="width" values="{steps}" calcMode="discrete" dur="{dur:.2f}s" '
               f'begin="{begin}s" fill="freeze"/></rect></clipPath>')
    out.append(f'<g clip-path="url(#{uid})">{mono_text(f"{cx:.1f}", y, cmd, size, N_TEXT, 'font-weight="700"')}</g>')
    out.append(f'<rect class="blink" x="{cx + 2:.1f}" y="{y - size + 1.5}" width="{cw:.1f}" height="{size + 2}" fill="{N_GREEN}">'
               f'<animate attributeName="x" values="{xs}" calcMode="discrete" dur="{dur:.2f}s" begin="{begin}s" fill="freeze"/></rect>')
    return "".join(out), begin + dur


def neofetch_card(u, langs, art, stats):
    w, size, lh = 900, 12, 16.5
    cw = size * CW
    login = u["login"].lower()
    host = [(login, N_BLUE, True), ("@github", N_BLUE, True), (":~$ ", N_MUTED, False)]
    cmd_svg, t0 = typed_command(28, 40, host, "neofetch", size=13, uid="cmd")
    body = [cmd_svg]

    # info column as fixed-width lines of (text, colour, bold) segments
    W, ix = 68, 340

    def kv(key, val, width=W):
        val = str(val)
        dots = max(3, width - len(key) - len(val) - 5)
        return [(". ", N_MUTED, False), (key + ": ", N_BLUE, False), ("." * dots, "#6e7681", False),
                (" " + val, N_TEXT, False)]

    def section(title):
        return [("- ", N_MUTED, False), (title + " ", N_BLUE, True), ("─" * (W - len(title) - 3), N_LINE, False)]

    def pair(a, b):
        half = (W - 3) // 2
        return kv(*a, width=half) + [(" | ", N_MUTED, False)] + kv(*b, width=W - half - 3)[1:]

    lines = [[(login, N_BLUE, True), ("@github ", N_BLUE, True), ("─" * (W - len(login) - 8), N_LINE, False)],
             kv("Name", u["name"] or u["login"]),
             kv("Role", trunc(JOB_TITLE, 40)),
             kv("Location", u["location"] or "—"),
             kv("Uptime", uptime(u["createdAt"])),
             kv("Languages", trunc(", ".join(n for n, _, _ in langs[:4]), 44)),
             [], section("About")]
    lines += [[("  " + l, N_TEXT, False)] for l in wrap(ROLE or u["bio"] or "", W - 2, 2)]
    lines += [[], section("Contact"), kv("GitHub", f"github.com/{login}"),
              [], section("GitHub Stats"),
              pair(("Repos", stats["repos"]), ("Stars", stats["stars"])),
              pair(("Followers", stats["followers"]), ("Following", stats["following"])),
              pair(("Contributions", stats["contrib"]), ("Active days", stats["active"])),
              pair(("Streak", f"{stats['streak']}d"), ("Best streak", f"{stats['best']}d"))]
    y0 = 80
    for i, segs in enumerate(lines):
        if not segs:
            continue
        y, cx, g = y0 + i * lh, ix, []
        for text, color, bold in segs:
            g.append(mono_text(f"{cx:.1f}", f"{y:.1f}", text, size, color, 'font-weight="700"' if bold else ""))
            cx += len(text) * cw
        body.append(f'<g class="fi" style="animation-delay:{t0 + .25 + i * .045:.2f}s">{"".join(g)}</g>')
    info_bottom = y0 + len(lines) * lh

    # ASCII avatar
    if art:
        asize, alh = 9, 12.4
        ax, ay = 28 + (300 - len(art[0]) * asize * CW) / 2, 82
        for i, row in enumerate(art):
            if row.strip():
                body.append(f'<g class="fi" style="animation-delay:{t0 + .1 + i * .035:.2f}s">'
                            + mono_text(f"{ax:.1f}", f"{ay + i * alh:.1f}", row, asize, N_GREEN, 'fill-opacity=".9"')
                            + '</g>')
        info_bottom = max(info_bottom, ay + len(art) * alh)

    # closing prompt
    py = info_bottom + 26
    end = t0 + .25 + len(lines) * .045 + .2
    cx = 28
    g = []
    for text, color, bold in host:
        g.append(mono_text(f"{cx:.1f}", f"{py:.1f}", text, 13, color, 'font-weight="700"' if bold else ""))
        cx += len(text) * 13 * CW
    g.append(f'<rect class="blink" x="{cx + 2:.1f}" y="{py - 11.5:.1f}" width="7.8" height="15" fill="{N_BLUE}"/>')
    body.append(f'<g class="fi" style="animation-delay:{end:.2f}s">{"".join(g)}</g>')
    h = int(py + 26)
    return window(w, h, "\n".join(body), f"neofetch — {u['name']} (@{u['login']})",
                  titlebar=False, border="#388bfd")


def ls_card(repos):
    w, top, step = 900, 104, 37
    h = top + len(repos) * step + 14
    cmd, t0 = typed_command(40, 66, [("$ ", N_GREEN, True)], "ls ~/projects", uid="ls")
    body = [cmd]
    for i, r in enumerate(repos):
        y, d = top + i * step, t0 + .2 + i * .1
        lang = r["primaryLanguage"] or {"name": "?", "color": "#8b949e"}
        star = f'★ {r["stargazerCount"]}'
        body.append(f'<g class="fu" style="animation-delay:{d:.2f}s">'
                    + mono_text(40, y + 4, "drwx", 11, N_GREEN, fit=False)
                    + lang_icon(90, y - 8, lang["name"], lang["color"])
                    + mono_text(114, y + 4.5, trunc(r["name"], 19) + "/", 13, N_BLUE, 'font-weight="700"', fit=False)
                    + f'<text x="300" y="{y + 4}" font-family="{SANS}" font-size="11.5" fill="{N_MUTED}">'
                    f'{esc(trunc(r["description"], 62))}</text>'
                    + mono_text(w - 40, y + 4, star, 11, N_GREEN, 'text-anchor="end" font-weight="700"', fit=False)
                    + (f'<line x1="40" y1="{y + 19}" x2="{w - 40}" y2="{y + 19}" stroke="#21262d"/>'
                       if i < len(repos) - 1 else "")
                    + '</g>')
    return window(w, h, "\n".join(body), "ls ~/projects: " + ", ".join(r["name"] for r in repos))


def cat_languages_card(langs):
    w, rows, top, step = 900, langs[:MAX_LANGS], 106, 29
    h = top + len(rows) * step + 10
    cmd, t0 = typed_command(40, 66, [("$ ", N_GREEN, True)], "cat languages.txt", uid="cat")
    body = [cmd]
    bx, bw = 220, 560
    peak = rows[0][1] if rows else 1
    for i, (name, pct, color) in enumerate(rows):
        y, d = top + i * step, t0 + .2 + i * .1
        body.append(f'<g class="fu" style="animation-delay:{d:.2f}s">'
                    + lang_icon(40, y - 12, name, color, 17)
                    + f'<text x="66" y="{y + 1}" font-family="{SANS}" font-size="13" font-weight="700" fill="{N_TEXT}">{esc(name)}</text>'
                    + f'<rect x="{bx}" y="{y - 9}" width="{bw}" height="11" rx="5.5" fill="{N_LINE}"/>'
                    + mono_text(w - 40, y + 1, f"{pct:.0f}%", 11.5, N_MUTED, 'text-anchor="end" font-weight="700"', fit=False)
                    + '</g>')
        body.append(f'<rect x="{bx}" y="{y - 9}" width="0" height="11" rx="5.5" fill="{color}">'
                    f'<animate attributeName="width" values="0;{bw * pct / peak:.1f}" dur="1.1s" begin="{d + .15:.2f}s" '
                    f'fill="freeze" calcMode="spline" keySplines=".2 .8 .2 1" keyTimes="0;1"/></rect>')
    return window(w, h, "\n".join(body), "Languages: " + ", ".join(f"{n} {p:.0f}%" for n, p, _ in rows))


def streak_panel(cal, facts, x0, y0, t0, weeks_shown=26, empty="#161b22", palette=None,
                 label_color=N_MUTED):
    """Last `weeks_shown` weeks of contributions plus three big facts to the right."""
    levels = palette or {"NONE": empty, "FIRST_QUARTILE": "#0e4429", "SECOND_QUARTILE": "#006d32",
                         "THIRD_QUARTILE": "#26a641", "FOURTH_QUARTILE": "#39d353"}
    step, cell, out = 14.5, 11.5, []
    for wi, week in enumerate(cal["weeks"][-weeks_shown:]):
        for day in week["contributionDays"]:
            wd = datetime.fromisoformat(day["date"]).isoweekday() % 7
            out.append(f'<rect class="fi" style="animation-delay:{t0 + wi * .03:.2f}s" x="{x0 + wi * step:.1f}" '
                       f'y="{y0 + wd * step:.1f}" width="{cell}" height="{cell}" rx="2.5" fill="{levels[day["contributionLevel"]]}">'
                       f'<title>{day["contributionCount"]} on {day["date"]}</title></rect>')
    sx = x0 + weeks_shown * step + 60
    for i, (k, v) in enumerate(facts):
        y = y0 + 6 + i * 50
        out.append(f'<g class="fu" style="animation-delay:{t0 + .3 + i * .15:.2f}s">'
                   + mono_text(sx, y, k, 9.5, label_color, 'letter-spacing="1.5"', fit=False)
                   + f'<text x="{sx}" y="{y + 24}" font-family="{SANS}" font-size="21" font-weight="700" fill="{N_TEXT}">{esc(v)}</text>'
                   + '</g>')
    return "".join(out)


def gitlog_card(cal, stats, weeks_shown=26):
    w, h = 900, 262
    cmd, t0 = typed_command(40, 66, [("$ ", N_GREEN, True)], f"git log --since={weeks_shown}.weeks", uid="log")
    facts = [("STREAK", plural(stats["streak"], "day")), ("LONGEST", plural(stats["best"], "day")),
             ("CONTRIBUTIONS · 1Y", stats["contrib"])]
    body = cmd + streak_panel(cal, facts, 40, 98, t0, weeks_shown)
    return window(w, h, body, f"Streak {stats['streak']}d, longest {stats['best']}d, "
                              f"{stats['contrib']} contributions in the last year")


# ── RPG theme (assets/rpg/) ─────────────────────────────────────────────────
GOLD = "#e3b341"
CLASSES = {"Python": "Wizard", "JavaScript": "Rogue", "TypeScript": "Paladin", "C": "Warrior",
           "C++": "Knight", "Shell": "Ranger", "HTML": "Bard", "CSS": "Illusionist", "Java": "Cleric",
           "Go": "Monk", "Rust": "Berserker", "TeX": "Scribe"}
FONT5X7 = {  # 5x7 bitmap glyphs, one 5-bit row per entry
    "A": "01110 10001 10001 11111 10001 10001 10001", "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01110 10001 10000 10000 10000 10001 01110", "D": "11110 10001 10001 10001 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111", "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01110 10001 10000 10111 10001 10001 01111", "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "01110 00100 00100 00100 00100 00100 01110", "J": "00111 00010 00010 00010 00010 10010 01100",
    "K": "10001 10010 10100 11000 10100 10010 10001", "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001", "N": "10001 10001 11001 10101 10011 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110", "P": "11110 10001 10001 11110 10000 10000 10000",
    "Q": "01110 10001 10001 10001 10101 10010 01101", "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110", "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110", "V": "10001 10001 10001 10001 10001 01010 00100",
    "W": "10001 10001 10001 10101 10101 10101 01010", "X": "10001 10001 01010 00100 01010 10001 10001",
    "Y": "10001 10001 01010 00100 00100 00100 00100", "Z": "11111 00001 00010 00100 01000 10000 11111",
    "0": "01110 10001 10011 10101 11001 10001 01110", "1": "00100 01100 00100 00100 00100 00100 01110",
    "2": "01110 10001 00001 00010 00100 01000 11111", "3": "11111 00010 00100 00010 00001 10001 01110",
    "4": "00010 00110 01010 10010 11111 00010 00010", "5": "11111 10000 11110 00001 00001 10001 01110",
    "6": "00110 01000 10000 11110 10001 10001 01110", "7": "11111 00001 00010 00100 01000 01000 01000",
    "8": "01110 10001 10001 01110 10001 10001 01110", "9": "01110 10001 10001 01111 00001 00010 01100",
    ">": "01000 00100 00010 00001 00010 00100 01000", "/": "00001 00010 00010 00100 01000 01000 10000",
    "-": "00000 00000 00000 11111 00000 00000 00000", ".": "00000 00000 00000 00000 00000 01100 01100",
    "+": "00000 00100 00100 11111 00100 00100 00000", " ": "00000 00000 00000 00000 00000 00000 00000",
    "%": "11001 11010 00010 00100 01000 01011 10011",
}


def pixel_width(text, px):
    return max(0, len(text) * 6 * px - px)


def pixel_text(x, y, text, px, color, extra=""):
    """Draw text with the 5x7 bitmap font as one path; (x, y) is the top-left corner."""
    d = []
    text = text.replace("…", "..")  # the bitmap font has no ellipsis glyph
    for ci, ch in enumerate(text.upper()):
        rows = FONT5X7.get(ch, FONT5X7[" "]).split()
        for ry, row in enumerate(rows):
            cx = 0
            while cx < 5:
                if row[cx] == "1":
                    run = len(row[cx:]) - len(row[cx:].lstrip("1"))
                    d.append(f"M{x + (ci * 6 + cx) * px:g} {y + ry * px:g}h{run * px:g}v{px:g}h{-run * px:g}z")
                    cx += run
                else:
                    cx += 1
    return f'<path d="{"".join(d)}" fill="{color}" {extra}/>'


def stat(value, k, log=True):
    v = math.log2(1 + value) if log else value
    return max(1, min(20, 1 + round(k * v)))


def level_of(xp):
    """Each level needs 25 XP more than the last: 25, 50, 75, ..."""
    lvl, need = 1, 25
    while xp >= need:
        xp, lvl, need = xp - need, lvl + 1, need + 25
    return lvl, xp, need


def pixel_avatar(img_bytes, x, y, cells=28, size=8, t0=.1, tint=None):
    """Pixelated avatar; `tint` (list of colours, dark→light) maps brightness to a monochrome palette."""
    try:
        from io import BytesIO
        from PIL import Image
    except ImportError:
        return ""
    img = Image.open(BytesIO(img_bytes)).convert("RGB").resize((cells, cells), Image.LANCZOS)
    img = img.quantize(colors=16).convert("RGB")  # retro palette
    px, out = img.load(), []
    for j in range(cells):
        for i in range(cells):
            r, g, b = px[i, j]
            if tint:
                r, g, b = (int(tint[min(len(tint) - 1, int((r * .3 + g * .59 + b * .11) / 256 * len(tint)))][k:k + 2], 16)
                           for k in (1, 3, 5))
            out.append(f'<rect class="fi" style="animation-delay:{t0 + rnd(f"{i},{j}") * 1.1:.2f}s" '
                       f'x="{x + i * size}" y="{y + j * size}" width="{size}" height="{size}" fill="#{r:02x}{g:02x}{b:02x}"/>')
    return f'<g shape-rendering="crispEdges">{"".join(out)}</g>'


def rpg_frame(w, h, body, label):
    return window(w, h, body, label, titlebar=False, bg="#161b22")


def character_card(u, langs, avatar_raw, stats, cc):
    w, h = 900, 400
    top_lang = langs[0][0] if langs else "Code"
    cls = CLASSES.get(top_lang, "Adventurer")
    years = (NOW - datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00"))).days / 365.25
    attrs = [("STR", stat(cc["totalCommitContributions"], 1.5), plural(cc["totalCommitContributions"], "commit")),
             ("DEX", stat(cc["totalPullRequestContributions"], 2), plural(cc["totalPullRequestContributions"], "pull request")),
             ("INT", stat(cc["totalPullRequestReviewContributions"], 2), plural(cc["totalPullRequestReviewContributions"], "review")),
             ("WIS", stat(years, 3, log=False), f"{plural(int(years), 'year')} on GitHub"),
             ("CHA", stat(stats["followers"], 1.3), plural(stats["followers"], "follower")),
             ("CON", stat(stats["best"], 2.5), f"{plural(stats['best'], 'day')} best streak")]
    lvl, xp, need = level_of(stats["contrib"])

    body = [f'<rect x="28" y="28" width="236" height="236" rx="4" fill="#0d1117" stroke="{N_GREEN}" stroke-width="2.5"/>']
    if avatar_raw:
        body.append(pixel_avatar(avatar_raw, 34, 34))
    name = (u["name"] or u["login"]).upper()
    body.append(f'<g class="fu" style="animation-delay:.9s">' + pixel_text(30, 284, name, 3, N_TEXT)
                + mono_text(30, 326, f"LEVEL {lvl} {top_lang.upper()} {cls.upper()}", 11, N_GREEN,
                            'letter-spacing="1"', fit=False)
                + mono_text(30, 346, f"class from top language · {top_lang}", 10, N_MUTED, fit=False) + '</g>')

    ax, segs, sw, gap = 310, 20, 15, 4
    bx = ax + 108
    body.append(pixel_text(ax, 30, "ATTRIBUTES", 2, N_TEXT, 'fill-opacity=".85"'))
    for i, (key, val, caption) in enumerate(attrs):
        y = 62 + i * 44
        row = [f'<g class="fu" style="animation-delay:{.2 + i * .1:.2f}s">',
               pixel_text(ax, y, key, 3, N_TEXT),
               f'<text x="{ax + 70}" y="{y + 18}" font-family="{SANS}" font-size="18" font-weight="700" fill="{N_TEXT}">{val}</text>']
        for j in range(segs):
            row.append(f'<rect x="{bx + j * (sw + gap)}" y="{y + 2}" width="{sw}" height="{sw}" rx="2" fill="{N_LINE}"/>')
        row.append(mono_text(bx, y + 31, caption, 9.5, N_MUTED, fit=False) + '</g>')
        for j in range(val):
            row.append(f'<rect class="fi" style="animation-delay:{.5 + i * .12 + j * .035:.2f}s" x="{bx + j * (sw + gap)}" '
                       f'y="{y + 2}" width="{sw}" height="{sw}" rx="2" fill="{N_GREEN}"/>')
        body.append("".join(row))

    xy, bw = 334, w - 40 - ax
    body.append(pixel_text(ax, xy, f"XP  LV {lvl} > {lvl + 1}", 2, N_TEXT, 'fill-opacity=".85"'))
    body.append(mono_text(w - 40, xy + 12, f"{xp} / {need} xp this level", 10, N_MUTED, 'text-anchor="end"', fit=False))
    body.append(f'<rect x="{ax}" y="{xy + 22}" width="{bw}" height="14" rx="2" fill="{N_LINE}"/>')
    body.append(f'<rect x="{ax}" y="{xy + 22}" width="0" height="14" rx="2" fill="{GOLD}">'
                f'<animate attributeName="width" values="0;{bw * xp / need:.1f}" dur="1.4s" begin="1.3s" fill="freeze" '
                f'calcMode="spline" keySplines=".2 .8 .2 1" keyTimes="0;1"/></rect>')
    label = f"{name}: level {lvl} {top_lang} {cls}. " + ", ".join(f"{k} {v}" for k, v, _ in attrs)
    return rpg_frame(w, h, "\n".join(body), label)


def pixel_heading(text, px=3, color=N_GREEN):
    w, h = pixel_width(text, px) + 4, 7 * px + 4
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="{esc(text)}"><title>{esc(text)}</title>{pixel_text(2, 2, text, px, color)}</svg>\n')


def inventory_card(langs):
    w, cols, tw, th, gap = INV_W, 3, INV_TILE, 52, INV_GAP
    items = langs[:MAX_LANGS]
    rows = math.ceil(len(items) / cols)
    h = rows * th + (rows - 1) * INV_ROW_GAP + 4
    body = []
    for i, (name, pct, color) in enumerate(items):
        x, y = (i % cols) * (tw + gap), 2 + (i // cols) * (th + INV_ROW_GAP)
        body.append(f'<g class="fu" style="animation-delay:{.1 + i * .1:.2f}s">'
                    f'<rect x="{x + 1}" y="{y}" width="{tw - 2}" height="{th}" rx="6" fill="#161b22" stroke="{N_LINE}"/>'
                    + lang_icon(x + 11, y + 11, name, color, 30)
                    + f'<text x="{x + 52}" y="{y + 23}" font-family="{SANS}" font-size="13" font-weight="700" fill="{N_TEXT}">{esc(name)}</text>'
                    + mono_text(x + 52, y + 40, f"{pct:.0f}% of my code", 10, N_MUTED, fit=False) + '</g>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Inventory">
<title>Inventory: {esc(", ".join(f"{n} {p:.0f}%" for n, p, _ in items))}</title>
<style>{BASE_CSS}</style>
{"".join(body)}
</svg>
"""


def adventure_card(cal, stats):
    facts = [("DAYS QUESTING", plural(stats["streak"], "day")), ("LONGEST QUEST", plural(stats["best"], "day")),
             ("XP THIS YEAR", stats["contrib"])]
    body = pixel_text(40, 36, "ADVENTURE LOG", 2, N_GREEN) + streak_panel(cal, facts, 40, 82, .2, empty="#262c36")
    return rpg_frame(900, 246, body, f"Adventure log: {stats['contrib']} XP this year")


INV_W, INV_TILE, INV_GAP, INV_ROW_GAP = 900, 284, 22, 14   # shared by inventory and quest tiles


def quest_tile(repo, col, cols=3):
    """One clickable quest tile; columns 0..cols-2 carry the gap on their right so
    tiles laid side by side line up with the inventory grid."""
    tw, th = INV_TILE, 66
    w, h = tw + (INV_GAP if col < cols - 1 else 0), th + INV_ROW_GAP
    lang = repo["primaryLanguage"] or {"name": "?", "color": "#8b949e"}
    meta = f"{lang['name']} · ★ {repo['stargazerCount']} · {ago(repo['pushedAt'])}"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(repo['name'])}">
<title>{esc(repo['name'])}: {esc(repo['description'] or '')}</title>
<style>{BASE_CSS}</style>
<g class="fu" style="animation-delay:{.1 + col * .1:.2f}s">
<rect x="1" y="1" width="{tw - 2}" height="{th - 2}" rx="6" fill="#161b22" stroke="{N_LINE}"/>
{lang_icon(12, 18, lang['name'], lang['color'], 30)}
<text x="52" y="22" font-family="{SANS}" font-size="13" font-weight="700" fill="{N_TEXT}">{esc(trunc(repo['name'], 27))}</text>
<text x="52" y="38" font-family="{SANS}" font-size="10.5" fill="{N_MUTED}">{esc(trunc(repo['description'], 38))}</text>
{mono_text(52, 54, meta, 9.5, N_GREEN, 'fill-opacity=".85"', fit=False)}
</g>
</svg>
"""


def quest_log(repos, cols=3):
    """HTML grid of linked quest tiles, with widths matching the inventory card."""
    rows = []
    for start in range(0, len(repos), cols):
        cells = []
        for col, (i, r) in enumerate(enumerate(repos[start:start + cols], start + 1)):
            pct = (INV_TILE + (INV_GAP if col < cols - 1 else 0)) / INV_W * 100
            cells.append(f'<a href="{r["url"]}"><img src="assets/rpg/quest-{i}.svg" width="{pct:.2f}%" alt="{esc(r["name"])}"/></a>')
        rows.append("".join(cells))
    return "<p>" + "<br/>".join(rows) + "</p>" if rows else "No open quests. Resting at the inn."


# ── space theme (assets/space/) ─────────────────────────────────────────────
S_GOLD, S_TEXT, S_MUTED, S_DIM = "#f5c86b", "#eef2ff", "#aeb8d8", "#6b76a0"
S_PALETTE = {"NONE": "#1a2144", "FIRST_QUARTILE": "#2c3a8f", "SECOND_QUARTILE": "#4a5ad0",
             "THIRD_QUARTILE": "#93a5ff", "FOURTH_QUARTILE": "#ffd27a"}
SPACE_CSS = """
@keyframes twinkle{0%,100%{opacity:.25}50%{opacity:1}}
.tw{animation:twinkle 3.2s ease-in-out infinite}
@keyframes glow{0%,100%{opacity:.75;transform:scale(1)}50%{opacity:1;transform:scale(1.08)}}
.sunglow{animation:glow 4s ease-in-out infinite;transform-box:fill-box;transform-origin:center}
"""


def stars(w, h, seed, n):
    out = []
    for i in range(n):
        x, y = rnd(f"{seed}x{i}") * w, rnd(f"{seed}y{i}") * h
        r = .5 + rnd(f"{seed}r{i}") ** 3 * 1.3
        cls = f' class="tw" style="animation-delay:{rnd(f"{seed}d{i}") * 3:.2f}s"' if i % 3 == 0 else ""
        out.append(f'<circle{cls} cx="{x:.1f}" cy="{y:.1f}" r="{r:.2f}" fill="#fff" fill-opacity=".8"/>')
    return "".join(out)


def space_svg(w, h, body, label, seed, n_stars=None, defs="", rx=14, canvas=None):
    """Starry card of w×h; `canvas` makes the SVG larger, leaving transparent spacing."""
    cw, ch = canvas or (w, h)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{cw}" height="{ch}" viewBox="0 0 {cw} {ch}" role="img" aria-label="{esc(label)}">
<title>{esc(label)}</title>
<style>{BASE_CSS}{SPACE_CSS}</style>
<defs>
<linearGradient id="sky" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#060a1c"/><stop offset="1" stop-color="#0d1433"/></linearGradient>
<clipPath id="card"><rect width="{w}" height="{h}" rx="{rx}"/></clipPath>
{defs}
</defs>
<g clip-path="url(#card)">
<rect width="{w}" height="{h}" fill="url(#sky)"/>
{stars(w, h, seed, n_stars or int(w * h / 3500))}
{body}
</g>
</svg>
"""


def planet(r, name, color):
    color = color or "#8b949e"
    label = LANG_ABBR.get(name, name[:2])
    fs = r * (.62 if len(label) > 2 else .8)
    c = color.lstrip("#")
    lum = (0.2126 * int(c[:2], 16) + 0.7152 * int(c[2:4], 16) + 0.0722 * int(c[4:], 16)) / 255
    return (f'<circle r="{r:.1f}" fill="{color}"/><circle r="{r:.1f}" fill="url(#shade)"/>'
            f'<text y="{fs * .36:.1f}" text-anchor="middle" font-family="{MONO}" font-size="{fs:.1f}" font-weight="800" '
            f'fill="{"#0d1117" if lum > .55 else "#fff"}">{esc(label)}</text>')


def solar_card(u, langs, repos, recent, avatar_uri):
    w, h, cx, cy = 900, 480, 450, 246
    login = u["login"].upper()
    body = [mono_text(30, 34, f"SOLAR SYSTEM · @{login}", 10, S_MUTED, 'letter-spacing="2.5"', fit=False),
            mono_text(w - 30, h - 20, "planets = languages · moons = repos · comets = recent pushes", 10,
                      S_MUTED, 'text-anchor="end"', fit=False)]
    planets = langs[:5]
    orbits = [(118 + i * 50, (118 + i * 50) * .45) for i in range(len(planets))]
    for rx, ry in orbits:
        body.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry:.1f}" fill="none" stroke="#7d8cc4" '
                    f'stroke-opacity=".35" stroke-dasharray="2 4"/>')

    # sun
    body.append(f'<circle class="sunglow" cx="{cx}" cy="{cy}" r="78" fill="url(#sun)"/>')
    if avatar_uri:
        body.append(f'<image href="{avatar_uri}" x="{cx - 30}" y="{cy - 30}" width="60" height="60" '
                    f'clip-path="url(#sunclip)" preserveAspectRatio="xMidYMid slice"/>')
    body.append(f'<circle cx="{cx}" cy="{cy}" r="30" fill="none" stroke="{S_GOLD}" stroke-width="3"/>')

    # planets with moons, orbiting (outer orbits are slower)
    for i, ((name, pct, color), (rx, ry)) in enumerate(zip(planets, orbits)):
        period = 40 * (rx / 118) ** 1.5
        phase = rnd(name) * period
        path = f"M{cx - rx} {cy} a{rx} {ry:.1f} 0 1 0 {2 * rx} 0 a{rx} {ry:.1f} 0 1 0 {-2 * rx} 0"
        r = 9 + pct * .32
        moons = [x for x in repos if x["primaryLanguage"] and x["primaryLanguage"]["name"] == name][:4]
        g = [f'<g><animateMotion dur="{period:.1f}s" begin="-{phase:.1f}s" repeatCount="indefinite" path="{path}"/>']
        for m, repo in enumerate(moons):
            mr, mp = r + 7 + m * 4, 4 + m * 2.5
            g.append(f'<g><animateTransform attributeName="transform" type="rotate" from="{m * 90} 0 0" '
                     f'to="{m * 90 + 360} 0 0" dur="{mp:.1f}s" repeatCount="indefinite"/>'
                     f'<circle cx="{mr:.1f}" cy="0" r="1.8" fill="#dfe6ff"><title>{esc(repo["name"])}</title></circle></g>')
        g.append(planet(r, name, color))
        g.append(mono_text(0, r + 14, f"{name} {pct:.0f}%", 9.5, S_TEXT, 'text-anchor="middle"', fit=False))
        g.append("</g>")
        body.append("".join(g))

    # comets: most recently pushed repos streak across the sky
    for k, repo in enumerate(recent[:2]):
        x1, y1 = (-80, 90 + k * 230) if k == 0 else (w + 80, 60)
        x2, y2 = (w + 120, 210 + k * 120) if k == 0 else (-120, 300)
        dx, dy = x2 - x1, y2 - y1
        n = math.hypot(dx, dy)
        tx, ty = -dx / n * 80, -dy / n * 80
        dur, delay = 15 + k * 4, 2 + k * 6
        label = mono_text(8 if dx > 0 else -8, -8, trunc(repo["name"], 24), 9.5, S_TEXT,
                          f'text-anchor="{"start" if dx > 0 else "end"}"', fit=False)
        body.append(f'<g visibility="hidden"><set attributeName="visibility" to="visible" begin="{delay}s"/>'
                    f'<animateMotion path="M{x1} {y1} L{x2} {y2}" dur="{dur}s" '
                    f'begin="{delay}s" repeatCount="indefinite" keyPoints="0;1;1" keyTimes="0;.4;1" calcMode="linear"/>'
                    f'<linearGradient id="tail{k}" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{tx:.1f}" y2="{ty:.1f}">'
                    f'<stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
                    f'<line x1="0" y1="0" x2="{tx:.1f}" y2="{ty:.1f}" stroke="url(#tail{k})" stroke-width="2"/>'
                    f'<circle r="3" fill="#fff"/>{label}</g>')
    defs = (f'<radialGradient id="sun"><stop offset="0" stop-color="{S_GOLD}" stop-opacity=".55"/>'
            f'<stop offset=".45" stop-color="{S_GOLD}" stop-opacity=".18"/><stop offset="1" stop-color="{S_GOLD}" stop-opacity="0"/></radialGradient>'
            f'<radialGradient id="shade" cx=".35" cy=".3" r=".8"><stop offset="0" stop-color="#fff" stop-opacity=".25"/>'
            f'<stop offset="1" stop-color="#000" stop-opacity=".35"/></radialGradient>'
            f'<clipPath id="sunclip"><circle cx="{cx}" cy="{cy}" r="30"/></clipPath>')
    return space_svg(w, h, "\n".join(body), f"Solar system of @{u['login']}: "
                     + ", ".join(f"{n} {p:.0f}%" for n, p, _ in planets), "solar", defs=defs)


def sun_card(u, stats, recent, avatar_uri):
    w, h = 900, 200
    bio = (ROLE or u["bio"] or "").strip().rstrip(".")
    if recent:
        bio = f"{bio}. Working on {recent[0]['name']} right now." if bio else f"Working on {recent[0]['name']} right now."
    meta = " · ".join(x for x in [u["location"], plural(stats["followers"], "follower"),
                                  plural(stats["repos"], "repository").replace("repositorys", "repositories"),
                                  f"★ {stats['stars']} stars"] if x)
    body = [f'<g class="fu">' + mono_text(36, 46, "THE SUN", 10, S_GOLD, 'font-weight="700" letter-spacing="3"', fit=False),
            f'<text x="36" y="86" font-family="{SANS}" font-size="28" font-weight="700" letter-spacing="-.5" '
            f'fill="{S_TEXT}">{esc(u["name"] or u["login"])}</text></g>']
    for i, line in enumerate(wrap(bio, 58, 2)):
        body.append(f'<text class="fu" style="animation-delay:{.15 + i * .1:.2f}s" x="36" y="{116 + i * 21}" '
                    f'font-family="{SANS}" font-size="15" fill="{S_MUTED}">{esc(line)}</text>')
    body.append(f'<g class="fu" style="animation-delay:.4s">'
                + mono_text(36, 172, meta, 10.5, S_DIM, fit=False) + '</g>')
    ax, ay, r = w - 108, h / 2, 50
    body.append(f'<circle class="sunglow" cx="{ax}" cy="{ay}" r="{r + 26}" fill="url(#sun)"/>')
    if avatar_uri:
        body.append(f'<image href="{avatar_uri}" x="{ax - r}" y="{ay - r}" width="{2 * r}" height="{2 * r}" '
                    f'clip-path="url(#sunclip)" preserveAspectRatio="xMidYMid slice"/>')
    body.append(f'<circle cx="{ax}" cy="{ay}" r="{r}" fill="none" stroke="{S_GOLD}" stroke-width="3"/>')
    defs = (f'<radialGradient id="sun"><stop offset=".55" stop-color="{S_GOLD}" stop-opacity=".35"/>'
            f'<stop offset="1" stop-color="{S_GOLD}" stop-opacity="0"/></radialGradient>'
            f'<clipPath id="sunclip"><circle cx="{ax}" cy="{ay}" r="{r}"/></clipPath>')
    return space_svg(w, h, "\n".join(body), f"The sun: {u['name']}. {bio}", "sun", defs=defs)


MOON_W, MOON_H, MOON_GAP = 440, 160, 20


def moon_tile(repo, i, col):
    w, h = MOON_W + (MOON_GAP if col == 0 else 0), MOON_H + 16
    lang = repo["primaryLanguage"] or {"name": "?", "color": "#8b949e"}
    color = lang["color"] or "#8b949e"
    body = [f'<g class="fu" style="animation-delay:{.1 + col * .12:.2f}s">',
            mono_text(26, 34, f"MOON {i:02d}", 10, S_GOLD, 'font-weight="700" letter-spacing="2.5"', fit=False),
            f'<g transform="translate({MOON_W - 50} 36)"><circle class="tw" r="9" fill="{color}"/>'
            f'<ellipse rx="15" ry="4" fill="none" stroke="#c8d0f0" stroke-opacity=".8" stroke-width="1.2"/></g>',
            mono_text(26, 66, trunc(repo["name"], 34), 14, S_TEXT, 'font-weight="700"', fit=False)]
    for j, line in enumerate(wrap(repo["description"] or "", 52, 2)):
        body.append(f'<text x="26" y="{92 + j * 17}" font-family="{SANS}" font-size="12" fill="{S_MUTED}">{esc(line)}</text>')
    counts = f"★ {repo['stargazerCount']}   ⑂ {repo['forkCount']}"
    lx = 26 + len(counts) * 10.5 * CW + 14
    body.append(mono_text(26, 140, counts, 10.5, S_MUTED, fit=False))
    body.append(lang_icon(round(lx, 1), 129, lang["name"], color, 14))
    body.append(mono_text(f"{lx + 20:.1f}", 140, lang["name"], 10.5, S_MUTED, fit=False))
    body.append("</g>")
    # the tile itself is a card; the transparent strip on the right/bottom is grid spacing
    return space_svg(MOON_W, MOON_H, "\n".join(body), f"Moon {i:02d}: {repo['name']}", f"moon{i}",
                     n_stars=14, canvas=(w, h))


def moon_grid(repos):
    rows = []
    for start in range(0, len(repos), 2):
        cells = []
        for col, (i, r) in enumerate(enumerate(repos[start:start + 2], start + 1)):
            pct = (MOON_W + (MOON_GAP if col == 0 else 0)) / (2 * MOON_W + MOON_GAP) * 100
            cells.append(f'<a href="{r["url"]}"><img src="assets/space/moon-{i}.svg" width="{pct:.2f}%" alt="{esc(r["name"])}"/></a>')
        rows.append("".join(cells))
    return "<p>" + "<br/>".join(rows) + "</p>"


def planets_card(langs):
    w, rows, top, step = 900, langs[:MAX_LANGS], 96, 30
    h = top + len(rows) * step + 18
    body = [mono_text(36, 48, "PLANETS", 10, S_GOLD, 'font-weight="700" letter-spacing="3"', fit=False)]
    bx, bw = 220, 560
    peak = rows[0][1] if rows else 1
    for i, (name, pct, color) in enumerate(rows):
        y, d = top + i * step, .2 + i * .1
        body.append(f'<g class="fu" style="animation-delay:{d:.2f}s">'
                    + lang_icon(36, y - 12, name, color, 17)
                    + f'<text x="62" y="{y + 1}" font-family="{SANS}" font-size="13" font-weight="700" fill="{S_TEXT}">{esc(name)}</text>'
                    + f'<rect x="{bx}" y="{y - 9}" width="{bw}" height="11" rx="5.5" fill="#1d2550"/>'
                    + mono_text(w - 36, y + 1, f"{pct:.0f}%", 11.5, S_MUTED, 'text-anchor="end" font-weight="700"', fit=False)
                    + '</g>')
        body.append(f'<rect x="{bx}" y="{y - 9}" width="0" height="11" rx="5.5" fill="{color}">'
                    f'<animate attributeName="width" values="0;{bw * pct / peak:.1f}" dur="1.1s" begin="{d + .15:.2f}s" '
                    f'fill="freeze" calcMode="spline" keySplines=".2 .8 .2 1" keyTimes="0;1"/></rect>')
    return space_svg(w, h, "\n".join(body), "Planets: " + ", ".join(f"{n} {p:.0f}%" for n, p, _ in rows), "planets")


def orbit_card(cal, stats):
    facts = [("DAYS IN ORBIT", plural(stats["streak"], "day")), ("LONGEST ORBIT", plural(stats["best"], "day")),
             ("REVOLUTIONS THIS YEAR", stats["contrib"])]
    body = (mono_text(36, 48, "ORBIT LOG · 26 WEEKS", 10, S_GOLD, 'font-weight="700" letter-spacing="3"', fit=False)
            + streak_panel(cal, facts, 36, 82, .2, palette=S_PALETTE, label_color=S_MUTED)
            .replace(f'fill="{N_TEXT}"', f'fill="{S_TEXT}"'))
    return space_svg(900, 246, body, f"Orbit log: {stats['contrib']} contributions this year", "orbit")


# ── retro TV theme (assets/tv/) ─────────────────────────────────────────────
TV_HI, TV_MID, TV_LO = "#8ff0a4", "#5fd17a", "#3f8a55"
TV_TINT = ["#06120a", "#0f2a17", "#1d4a2a", "#2f7a45", "#4fbf6b", "#8ff0a4"]
TV_PALETTE = {"NONE": "#12271a", "FIRST_QUARTILE": "#1f4a2c", "SECOND_QUARTILE": "#2f7a45",
              "THIRD_QUARTILE": "#4fbf6b", "FOURTH_QUARTILE": "#8ff0a4"}
TV_CSS = """
@keyframes roll{from{transform:translateY(-60px)}to{transform:translateY(560px)}}
.roll{animation:roll 7s linear infinite}
"""
TV_DEFS = f"""
<linearGradient id="wood" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8d5c35"/><stop offset="1" stop-color="#6a3f22"/></linearGradient>
<radialGradient id="phosphor" cx=".5" cy=".45" r=".75"><stop offset="0" stop-color="#0f2216"/><stop offset="1" stop-color="#040906"/></radialGradient>
<radialGradient id="vignette" cx=".5" cy=".5" r=".72"><stop offset=".6" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".6"/></radialGradient>
<linearGradient id="rollbar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{TV_HI}" stop-opacity="0"/><stop offset=".5" stop-color="{TV_HI}" stop-opacity=".07"/><stop offset="1" stop-color="{TV_HI}" stop-opacity="0"/></linearGradient>
<pattern id="scan" width="3" height="3" patternUnits="userSpaceOnUse"><rect width="3" height="1" fill="#000" fill-opacity=".35"/></pattern>
<filter id="glow" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="1.3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
"""


def tv_svg(w, h, body, label, css="", defs=""):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}">
<title>{esc(label)}</title>
<style>{BASE_CSS}{TV_CSS}{css}</style>
<defs>{TV_DEFS}{defs}</defs>
{body}
</svg>
"""


def crt(x, y, w, h, rx, content, uid):
    """A phosphor screen: content clipped to it, with glow, scanlines, rolling bar and vignette."""
    return (f'<clipPath id="{uid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/></clipPath>'
            f'<g clip-path="url(#{uid})"><rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#phosphor)"/>'
            f'<g filter="url(#glow)">{content}</g>'
            f'<rect class="roll" x="{x}" y="{y}" width="{w}" height="50" fill="url(#rollbar)"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#scan)"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#vignette)"/></g>')


def wood_panel(w, h, content, uid, pad=14):
    """Wooden cabinet frame around a CRT-style panel (used by the cards under the TV)."""
    return (f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="20" fill="url(#wood)" stroke="#3f2412" stroke-width="2"/>'
            f'<rect x="7" y="7" width="{w - 14}" height="{h - 14}" rx="15" fill="none" stroke="#b27f52" stroke-opacity=".45"/>'
            + crt(pad, pad, w - 2 * pad, h - 2 * pad, 10, content, uid)
            + f'<rect x="{pad}" y="{pad}" width="{w - 2 * pad}" height="{h - 2 * pad}" rx="10" fill="none" stroke="#000" stroke-opacity=".6" stroke-width="2"/>')


def tv_card(u, langs, featured, cal, stats, cc):
    w, h = 900, 470
    sx, sy, sw, sh = 104, 78, 500, 316          # screen
    n, slot = 4, 5                               # channels, seconds per channel
    period = n * slot

    def ch_head(title, num):
        return pixel_text(sx + 34, sy + 32, title, 3, TV_LO) + pixel_text(sx + sw - 34 - pixel_width(f"CH {num:02d}", 3), sy + 32, f"CH {num:02d}", 3, TV_LO)

    # CH 01 — stats
    c1 = [ch_head("STATS", 1)]
    for i, (k, v) in enumerate([("CONTRIB", stats["contrib"]), ("COMMITS", cc["totalCommitContributions"]),
                                ("PULL REQ", cc["totalPullRequestContributions"]), ("FOLLOWERS", stats["followers"])]):
        y = sy + 82 + i * 54
        c1.append(pixel_text(sx + 34, y + 6, k, 3, TV_LO) + pixel_text(sx + 244, y, str(v), 5, TV_HI))
    # CH 02 — languages
    c2 = [ch_head("LANGUAGES", 2)]
    peak = langs[0][1] if langs else 1
    for i, (name, pct, _) in enumerate(langs[:5]):
        y = sy + 80 + i * 44
        c2.append(lang_icon(sx + 34, y, name, TV_MID, 21)
                  + pixel_text(sx + 66, y, trunc(name.upper(), 10), 3, TV_HI)
                  + f'<rect x="{sx + 260}" y="{y + 2}" width="{150 * pct / peak:.1f}" height="17" fill="{TV_MID}" fill-opacity=".85"/>'
                  + f'<rect x="{sx + 260}" y="{y + 2}" width="{150 * pct / peak:.1f}" height="17" fill="url(#scan)"/>'
                  + pixel_text(sx + 268 + 150 * pct / peak, y, f"{pct:.0f}%", 3, TV_HI))
    # CH 03 — pinned repos
    c3 = [ch_head("PINNED", 3)]
    for i, r in enumerate(featured[:4]):
        y = sy + 82 + i * 54
        lang = (r["primaryLanguage"] or {"name": "?"})["name"]
        c3.append(pixel_text(sx + 34, y, "> " + trunc(r["name"].upper(), 19), 3, TV_HI)
                  + mono_text(sx + 64, y + 36, f"{lang} · ★ {r['stargazerCount']} · {ago(r['pushedAt'])}", 12, TV_MID, fit=False))
    # CH 04 — activity
    c4 = [ch_head("ACTIVITY", 4)]
    weeks = cal["weeks"][-26:]
    gx = sx + (sw - 26 * 15.5) / 2
    for wi, week in enumerate(weeks):
        for day in week["contributionDays"]:
            wd = datetime.fromisoformat(day["date"]).isoweekday() % 7
            c4.append(f'<rect x="{gx + wi * 15.5:.1f}" y="{sy + 82 + wd * 21}" width="13" height="18" fill="{TV_PALETTE[day["contributionLevel"]]}"/>')
    total26 = sum(d["contributionCount"] for wk in weeks for d in wk["contributionDays"])
    c4.append(mono_text(sx + 36, sy + sh - 34, f"last 26 weeks · {total26} contributions", 13, TV_MID, fit=False))

    chans = []
    for i, c in enumerate((c1, c2, c3, c4)):
        delay = -((period - i * slot) % period)
        chans.append(f'<g class="chan" style="animation-delay:{delay}s">{"".join(c)}</g>')
    noise = (f'<g clip-path="url(#screen)"><g class="static"><g class="jitter">'
             f'<rect x="{sx - 40}" y="{sy - 40}" width="{sw + 80}" height="{sh + 80}" filter="url(#noise)"/></g></g></g>')
    live = (f'<circle class="blink" cx="{sx + sw - 74}" cy="{sy + sh - 30}" r="4.5" fill="#e5534b"/>'
            + mono_text(sx + sw - 64, sy + sh - 26, "LIVE", 11, TV_LO, 'font-weight="700"', fit=False))
    screen = crt(sx, sy, sw, sh, 34, "".join(chans) + live, "screen") + noise

    knob = lambda cx, cy, cls: (f'<circle cx="{cx}" cy="{cy}" r="27" fill="#1d1d1d" stroke="#0b0b0b" stroke-width="2"/>'
                                f'<circle cx="{cx}" cy="{cy}" r="21" fill="#3a3a3a"/>'
                                f'<g class="{cls}"><rect x="{cx - 2.5}" y="{cy - 19}" width="5" height="15" rx="1.5" fill="#f0e6d8"/></g>')
    body = [f'<rect x="44" y="20" width="812" height="430" rx="38" fill="url(#wood)" stroke="#3f2412" stroke-width="2.5"/>',
            f'<rect x="54" y="30" width="792" height="410" rx="31" fill="none" stroke="#b27f52" stroke-opacity=".45" stroke-width="1.5"/>',
            f'<rect x="{sx - 22}" y="{sy - 20}" width="{sw + 44}" height="{sh + 40}" rx="46" fill="#161616" stroke="#000" stroke-width="2"/>',
            screen,
            knob(735, 128, "chknob"), mono_text(735, 172, "CH", 9, "#f0e6d8", 'text-anchor="middle"', fit=False),
            knob(735, 218, ""), mono_text(735, 262, "VOL", 9, "#f0e6d8", 'text-anchor="middle"', fit=False),
            *[f'<rect x="690" y="{306 + k * 11}" width="90" height="4" rx="2" fill="#4a2c16" fill-opacity=".8"/>' for k in range(7)],
            mono_text(780, 412, f"@{u['login'].upper()}", 10, "#f0e6d8", 'text-anchor="end" letter-spacing="1"', fit=False)]
    q = 100 / n
    css = (f"@keyframes chan{{0%,{q - .01:.2f}%{{opacity:1}}{q:.2f}%,100%{{opacity:0}}}}"
           f".chan{{animation:chan {period}s step-end infinite}}"
           f"@keyframes knob{{0%{{transform:rotate(0)}}{q:.0f}%{{transform:rotate(90deg)}}{2 * q:.0f}%{{transform:rotate(180deg)}}"
           f"{3 * q:.0f}%{{transform:rotate(270deg)}}100%{{transform:rotate(360deg)}}}}"
           f".chknob{{transform-origin:735px 128px;animation:knob {period}s step-end infinite}}"
           f"@keyframes static{{0%,3%{{opacity:.85}}4%,95%{{opacity:0}}96%,100%{{opacity:.85}}}}"
           f".static{{opacity:0;animation:static {slot}s linear infinite}}"
           f"@keyframes jitter{{0%{{transform:translate(0,0)}}25%{{transform:translate(-23px,11px)}}"
           f"50%{{transform:translate(17px,-29px)}}75%{{transform:translate(-9px,-15px)}}100%{{transform:translate(0,0)}}}}"
           f".jitter{{animation:jitter .24s steps(1) infinite}}")
    defs = ('<filter id="noise" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" '
            'baseFrequency=".9" numOctaves="1" seed="3"/><feColorMatrix type="saturate" values="0"/></filter>')
    return tv_svg(w, h, "\n".join(body), f"Retro TV cycling through stats, languages, pinned repos and activity of @{u['login']}",
                  css=css, defs=defs)


def now_showing_card(u, stats, recent, avatar_raw):
    w, h = 900, 200
    bio = (ROLE or u["bio"] or "").strip().rstrip(".")
    if recent:
        bio = f"{bio}. Working on {recent[0]['name']} right now." if bio else f"Working on {recent[0]['name']} right now."
    meta = " · ".join(x for x in [u["location"], plural(stats["followers"], "follower"),
                                  f"{stats['repos']} repositories", f"★ {stats['stars']} stars"] if x)
    c = [pixel_text(42, 38, "NOW SHOWING", 2, TV_HI),
         f'<text class="fu" x="42" y="88" font-family="{SANS}" font-size="26" font-weight="700" fill="{TV_HI}">{esc(u["name"] or u["login"])}</text>']
    for i, line in enumerate(wrap(bio, 60, 2)):
        c.append(f'<text class="fu" style="animation-delay:{.1 + i * .1:.2f}s" x="42" y="{118 + i * 20}" '
                 f'font-family="{SANS}" font-size="14.5" fill="{TV_MID}">{esc(line)}</text>')
    c.append(f'<g class="fu" style="animation-delay:.3s">{mono_text(42, 168, meta, 10.5, TV_LO, fit=False)}</g>')
    c.append(f'<rect x="{w - 140}" y="38" width="100" height="100" fill="#06120a" stroke="{TV_HI}" stroke-width="2.5"/>')
    if avatar_raw:
        c.append(pixel_avatar(avatar_raw, w - 136, 42, cells=23, size=4, tint=TV_TINT))
    return tv_svg(w, h, wood_panel(w, h, "".join(c), "now"), f"Now showing: {u['name']}. {bio}")


def tv_header(title, w):
    return (pixel_text(30, 30, title, 2.5, TV_HI)
            + f'<rect x="14" y="62" width="{w - 28}" height="4" fill="#1d3a26"/>')


def guide_card(repos):
    w, step = 900, 37
    h = 82 + len(repos) * step + 18
    c = [tv_header("TV GUIDE", w)]
    for i, r in enumerate(repos):
        y, d = 98 + i * step, .15 + i * .08
        lang = r["primaryLanguage"] or {"name": "?"}
        c.append(f'<g class="fu" style="animation-delay:{d:.2f}s">'
                 + mono_text(32, y + 4, f"CH {i + 1:02d}", 10.5, TV_LO, fit=False)
                 + lang_icon(84, y - 8, lang["name"], TV_MID, 16)
                 + mono_text(108, y + 4.5, trunc(r["name"], 22), 12.5, TV_HI, 'font-weight="700"', fit=False)
                 + f'<text x="310" y="{y + 4}" font-family="{SANS}" font-size="11" fill="{TV_MID}">{esc(trunc(r["description"], 66))}</text>'
                 + mono_text(w - 32, y + 4, f"★ {r['stargazerCount']}", 11, TV_HI, 'text-anchor="end" font-weight="700"', fit=False)
                 + (f'<line x1="26" y1="{y + 19}" x2="{w - 26}" y2="{y + 19}" stroke="#1d3a26"/>' if i < len(repos) - 1 else "")
                 + '</g>')
    return tv_svg(w, h, wood_panel(w, h, "".join(c), "guide"), "TV guide: " + ", ".join(r["name"] for r in repos))


def channels_card(langs):
    w, rows, step, segs = 900, langs[:MAX_LANGS], 29, 16
    h = 82 + len(rows) * step + 26
    peak = rows[0][1] if rows else 1
    c = [tv_header("CHANNELS", w)]
    for i, (name, pct, _) in enumerate(rows):
        y = 98 + i * step
        filled = max(1, round(segs * pct / peak))
        c.append(f'<g class="fu" style="animation-delay:{.1 + i * .08:.2f}s">'
                 + lang_icon(32, y - 9, name, TV_MID, 16)
                 + mono_text(58, y + 3.5, name, 12, TV_HI, 'font-weight="700"', fit=False)
                 + "".join(f'<rect x="{220 + j * 19}" y="{y - 8}" width="15" height="15" fill="#15301e"/>' for j in range(segs))
                 + mono_text(w - 32, y + 3.5, f"{pct:.0f}%", 11, TV_MID, 'text-anchor="end" font-weight="700"', fit=False)
                 + '</g>')
        c.extend(f'<rect class="fi" style="animation-delay:{.3 + i * .1 + j * .03:.2f}s" x="{220 + j * 19}" y="{y - 8}" '
                 f'width="15" height="15" fill="{TV_HI}"/>' for j in range(filled))
    return tv_svg(w, h, wood_panel(w, h, "".join(c), "chan"), "Channels: " + ", ".join(f"{n} {p:.0f}%" for n, p, _ in rows))


def ratings_card(cal, stats):
    w, h = 900, 252
    facts = [("ON AIR", plural(stats["streak"], "day")), ("LONGEST RUN", plural(stats["best"], "day")),
             ("BROADCASTS THIS YEAR", stats["contrib"])]
    c = tv_header("RATINGS  26 WEEKS", w) + streak_panel(cal, facts, 34, 88, .2, palette=TV_PALETTE,
                                                          label_color=TV_LO).replace(f'fill="{N_TEXT}"', f'fill="{TV_HI}"')
    return tv_svg(w, h, wood_panel(w, h, c, "rate"), f"Ratings: {stats['contrib']} broadcasts this year")


# ── main ────────────────────────────────────────────────────────────────────
def main():
    u = fetch_user()
    repos = [r for r in u["repositories"]["nodes"] if r["name"].lower() != u["login"].lower()]
    by_name = {r["name"]: r for r in repos}
    featured = [by_name[n] for n in FEATURED if n in by_name] or u["pinnedItems"]["nodes"] or repos[:4]
    langs = language_stack(repos)
    cal = u["contributionsCollection"]["contributionCalendar"]
    days = [d for wk in cal["weeks"] for d in wk["contributionDays"]]

    avatar_uri, art, raw = None, None, None
    try:
        raw, mime = fetch_bytes(u["avatarUrl"])
        avatar_uri = f"data:{mime};base64,{base64.b64encode(raw).decode()}"
        art = ascii_avatar(raw)
    except Exception as e:  # avatar is decoration; never fail the build over it
        print(f"warning: avatar unavailable: {e}")

    login = u["login"].lower()
    info = [("Subject", u["name"] or u["login"]),
            ("Handle", f"@{login}"),
            ("Role", ROLE or u["bio"] or "—"),
            ("Location", u["location"] or "—"),
            ("Status", STATUS),
            ("Languages", ", ".join(n for n, _, _ in langs[:4])),
            ("Repositories", u["repositories"]["totalCount"]),
            ("Contributions", cal["totalContributions"]),
            ("Stars", sum(r["stargazerCount"] for r in repos)),
            ("Followers", u["followers"]["totalCount"]),
            ("Active Days", sum(1 for d in days if d["contributionCount"] > 0)),
            ("Contact", f"github.com/{login}")]

    OUT.mkdir(exist_ok=True)
    files = {"header.svg": header_card(u, langs, avatar_uri),
             "terminal.svg": terminal_card(u, info, art),
             "projects.svg": projects_card(featured),
             "languages.svg": languages_card(langs),
             "contributions.svg": contributions_card(cal)}

    streak, best = streaks(days)
    stats = {"repos": u["repositories"]["totalCount"], "stars": sum(r["stargazerCount"] for r in repos),
             "followers": u["followers"]["totalCount"], "following": u["following"]["totalCount"],
             "contrib": cal["totalContributions"], "streak": streak, "best": best,
             "active": sum(1 for d in days if d["contributionCount"] > 0)}
    recent = sorted((r for r in repos if r["description"]), key=lambda r: r["pushedAt"], reverse=True)[:LS_COUNT]
    (OUT / "neofetch").mkdir(exist_ok=True)
    files |= {"neofetch/neofetch.svg": neofetch_card(u, langs, art, stats),
              "neofetch/projects.svg": ls_card(recent),
              "neofetch/languages.svg": cat_languages_card(langs),
              "neofetch/gitlog.svg": gitlog_card(cal, stats)}
    cc = u["contributionsCollection"]
    (OUT / "rpg").mkdir(exist_ok=True)
    files |= {"rpg/character.svg": character_card(u, langs, raw, stats, cc),
              "rpg/quest-log.svg": pixel_heading("QUEST LOG"),
              "rpg/inventory-title.svg": pixel_heading("INVENTORY"),
              "rpg/inventory.svg": inventory_card(langs),
              "rpg/adventure.svg": adventure_card(cal, stats)}
    (OUT / "tv").mkdir(exist_ok=True)
    files |= {"tv/tv.svg": tv_card(u, langs, featured, cal, stats, cc),
              "tv/now.svg": now_showing_card(u, stats, recent, raw),
              "tv/guide.svg": guide_card(recent),
              "tv/channels.svg": channels_card(langs),
              "tv/ratings.svg": ratings_card(cal, stats)}
    (OUT / "space").mkdir(exist_ok=True)
    files |= {"space/solar.svg": solar_card(u, langs, repos, recent, avatar_uri),
              "space/sun.svg": sun_card(u, stats, recent, avatar_uri),
              "space/planets.svg": planets_card(langs),
              "space/orbit.svg": orbit_card(cal, stats)}
    for f in [*(OUT / "rpg").glob("quest-*.svg"), *(OUT / "space").glob("moon-*.svg")]:
        f.unlink()  # drop tiles of repos that are no longer featured
    files |= {f"rpg/quest-{i}.svg": quest_tile(r, (i - 1) % 3) for i, r in enumerate(featured, 1)}
    files |= {f"space/moon-{i}.svg": moon_tile(r, i, (i - 1) % 2) for i, r in enumerate(featured, 1)}
    for name, svg in files.items():
        (OUT / name).write_text(svg, encoding="utf-8")
        print(f"wrote assets/{name} ({len(svg) / 1024:.0f} KiB)")

    write_readme(u, featured, recent, quest_log(featured))


# ── README rotation ─────────────────────────────────────────────────────────
README = OUT.parent / "README.md"
TEMPLATES = Path(__file__).resolve().parent / "readme"


def links(repos):
    return " ·\n".join(f"[{r['name']}]({r['url']})" for r in repos)


def write_readme(u, featured, recent, quests):
    """Rewrite README.md from a theme template.

    THEME env var picks one explicitly; KEEP_THEME keeps the published one; otherwise a
    random theme different from the one currently published.
    """
    themes = sorted(t.stem for t in TEMPLATES.glob("*.md"))
    current = re.search(r"<!-- theme: (\S+)", README.read_text()) if README.exists() else None
    current = current and current.group(1)
    if os.environ.get("THEME"):
        theme = os.environ["THEME"]
    elif os.environ.get("KEEP_THEME") and current in themes:
        theme = current
    else:
        theme = random.choice([t for t in themes if t != current] or themes)
    if theme not in themes:
        raise SystemExit(f"unknown THEME {theme!r}; available: {', '.join(themes)}")
    text = (TEMPLATES / f"{theme}.md").read_text(encoding="utf-8")
    for key, val in {"name": u["name"] or u["login"], "login": u["login"].lower(), "owner": u["login"],
                     "featured_links": links(featured), "recent_links": links(recent),
                     "quest_log": quests, "moon_grid": moon_grid(featured)}.items():
        text = text.replace("{" + key + "}", val)
    README.write_text(f"<!-- theme: {theme} · generated by scripts/generate.py, edit scripts/readme/{theme}.md -->\n"
                      + text, encoding="utf-8")
    print(f"wrote README.md (theme: {theme})")


if __name__ == "__main__":
    main()
