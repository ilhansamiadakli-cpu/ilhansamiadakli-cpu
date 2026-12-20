"""Generate Dark & Light SMIL-animated GitHub telemetry SVG cards from GitHub GraphQL API.

Zero external dependencies (Python 3.9+ stdlib only).
Writes:
  - assets/stats-dark.svg
  - assets/stats-light.svg
"""
import datetime
import html
import json
import os
import pathlib
import sys
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
USERNAME = os.environ.get("GITHUB_USERNAME", "ilhansamiadakli-cpu")
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"

THEMES = {
    "dark": {
        "bg1": "#0f172a",
        "bg2": "#0b1120",
        "bg3": "#090d16",
        "card_bg": "#111b2e",
        "border": "#263248",
        "card_border": "#1f2d45",
        "divider": "#1e293b",
        "dot": "#94a3b8",
        "dot_op": "0.08",
        "text": "#f1f5f9",
        "text_sub": "#cbd5e1",
        "muted": "#94a3b8",
        "dim": "#64748b",
        "accent": "#38bdf8",
        "emerald": "#34d399",
        "bar_empty": "#1e293b",
    },
    "light": {
        "bg1": "#ffffff",
        "bg2": "#f8fafc",
        "bg3": "#f1f5f9",
        "card_bg": "#f8fafc",
        "border": "#cbd5e1",
        "card_border": "#dbe4ee",
        "divider": "#e2e8f0",
        "dot": "#0f172a",
        "dot_op": "0.05",
        "text": "#0f172a",
        "text_sub": "#334155",
        "muted": "#475569",
        "dim": "#64748b",
        "accent": "#0284c7",
        "emerald": "#059669",
        "bar_empty": "#e2e8f0",
    },
}

LANG_COLORS = {
    "C": "#64748b",
    "C++": "#f34b7d",
    "Java": "#d97706",
    "TypeScript": "#3178c6",
    "JavaScript": "#eab308",
    "Python": "#3572a5",
    "SQL": "#e38c00",
    "Shell": "#10b981",
    "Makefile": "#427819",
    "HTML": "#e34c26",
    "CSS": "#6366f1",
    "Rust": "#dea584",
    "Assembly": "#6e4c13",
}

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        name
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
  }
}
"""


def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def fetch_graphql(username: str, token: str) -> dict:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "ilhansamiadakli-cpu-telemetry",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("errors"):
        raise RuntimeError(f"GitHub GraphQL errors: {data['errors']}")
    return data["data"]["user"]


def compute_streaks(days: list[dict]) -> tuple[int, int]:
    best = 0
    run = 0
    for d in days:
        if d["contributionCount"] > 0:
            run += 1
            if run > best:
                best = run
        else:
            run = 0

    # Current streak: allow today to be 0 if yesterday had contributions
    current = 0
    idx = len(days) - 1
    if idx >= 0 and days[idx]["contributionCount"] == 0:
        idx -= 1
    while idx >= 0 and days[idx]["contributionCount"] > 0:
        current += 1
        idx -= 1
    return best, current


def parse_user_stats(user: dict) -> dict:
    cal = user["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    best_streak, current_streak = compute_streaks(days)

    weekly_totals = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks[-52:]]
    if len(weekly_totals) < 52:
        weekly_totals = [0] * (52 - len(weekly_totals)) + weekly_totals

    repos = user["repositories"]
    nodes = repos["nodes"]
    total_repos = repos["totalCount"]
    total_stars = sum(n["stargazerCount"] for n in nodes)

    lang_bytes: dict[str, int] = {}
    lang_colors: dict[str, str] = {}
    for repo in nodes:
        for edge in repo["languages"]["edges"]:
            lname = edge["node"]["name"]
            lang_bytes[lname] = lang_bytes.get(lname, 0) + edge["size"]
            if edge["node"].get("color"):
                lang_colors[lname] = edge["node"]["color"]

    total_bytes = sum(lang_bytes.values()) or 1
    sorted_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)
    top_langs = []
    for lname, sz in sorted_langs[:4]:
        pct = round(sz * 100.0 / total_bytes, 1)
        color = LANG_COLORS.get(lname) or lang_colors.get(lname) or "#64748b"
        top_langs.append({"name": lname, "pct": pct, "color": color})

    return {
        "total_contributions": cal["totalContributions"],
        "best_streak": best_streak,
        "current_streak": current_streak,
        "total_repos": total_repos,
        "total_stars": total_stars,
        "weekly_totals": weekly_totals,
        "top_langs": top_langs,
        "source": "GitHub GraphQL API",
    }


def render_stats_svg(stats: dict, t: dict, updated_date: str) -> str:
    w, h = 1200, 296
    acc = t["accent"]
    eme = t["emerald"]

    # 4 metric cards: x=36, 322, 608, 894 (width=270, gap=16)
    metrics = [
        ("TOPLAM KATKI (12 AY)", f'{stats["total_contributions"]:,}'.replace(",", "."), eme, True),
        ("EN UZUN SERİ", f'{stats["best_streak"]} gün', acc, False),
        ("AÇIK REPO", str(stats["total_repos"]), acc, False),
        ("TOPLAM YILDIZ", str(stats["total_stars"]), eme, False),
    ]
    metric_cards = []
    for idx, (label, val, col, pulse) in enumerate(metrics):
        x = 36 + idx * 286
        dot_anim = (
            f'\n      <animate attributeName="opacity" values="1;0.35;1" dur="2.2s" repeatCount="indefinite"/>'
            if pulse
            else ""
        )
        metric_cards.append(
            f'    <rect x="{x}" y="68" width="270" height="74" rx="12" fill="{t["card_bg"]}" stroke="{t["card_border"]}" stroke-width="1.2"/>\n'
            f'    <circle cx="{x + 18}" cy="90" r="4" fill="{col}">{dot_anim}</circle>\n'
            f'    <text x="{x + 30}" y="94" font-family="{MONO}" font-size="11.5" font-weight="600" fill="{t["dim"]}">{esc(label)}</text>\n'
            f'    <text x="{x + 18}" y="128" font-family="{SANS}" font-size="27" font-weight="700" letter-spacing="-0.4" fill="{t["text"]}">{esc(val)}</text>'
        )

    # 52-week contribution bar telemetry (x=52..728, 52 bars * 13px = 676px)
    weekly = stats["weekly_totals"]
    max_w = max(weekly) if any(weekly) else 1
    bars = []
    for i, cnt in enumerate(weekly):
        bx = 52 + i * 13
        if cnt <= 0:
            bh = 4
            fill = t["bar_empty"]
            op = "1"
        else:
            ratio = cnt / max_w
            bh = max(7, round(ratio * 52))
            if ratio > 0.65:
                fill, op = eme, "0.95"
            elif ratio > 0.30:
                fill, op = acc, "0.82"
            else:
                fill, op = acc, "0.45"
        by = 248 - bh
        bars.append(f'      <rect x="{bx}" y="{by}" width="8" height="{bh}" rx="2.5" fill="{fill}" fill-opacity="{op}"/>')

    # Top languages bar + 2x2 legend (x=762..1164)
    langs = stats["top_langs"]
    bar_w = 370.0
    total_pct = sum(l["pct"] for l in langs) or 100.0
    seg_x = 778.0
    lang_segs = []
    for i, lang in enumerate(langs):
        sw = round(bar_w * (lang["pct"] / total_pct), 2) if i < len(langs) - 1 else round(778.0 + bar_w - seg_x, 2)
        if sw > 0:
            lang_segs.append(f'      <rect x="{seg_x:.2f}" y="192" width="{sw:.2f}" height="10" fill="{lang["color"]}"/>')
            seg_x += sw

    lang_legend = []
    for i, lang in enumerate(langs):
        lx = 778 if i % 2 == 0 else 972
        ly = 224 if i < 2 else 247
        lang_legend.append(
            f'    <circle cx="{lx + 5}" cy="{ly - 4}" r="4.5" fill="{lang["color"]}"/>\n'
            f'    <text x="{lx + 16}" y="{ly}" font-family="{SANS}" font-size="13.5" font-weight="600" fill="{t["text_sub"]}">'
            f'{esc(lang["name"])} <tspan font-family="{MONO}" font-size="12" fill="{t["dim"]}">{lang["pct"]:.1f}%</tspan></text>'
        )

    label_aria = (
        f'GitHub Telemetri: {stats["total_contributions"]} katkı, '
        f'{stats["best_streak"]} gün en uzun seri, {stats["total_repos"]} açık repo, {stats["total_stars"]} yıldız'
    )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'role="img" aria-label="{esc(label_aria)}">\n'
        f'  <defs>\n'
        f'    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">\n'
        f'      <stop offset="0%" stop-color="{t["bg1"]}"/>\n'
        f'      <stop offset="55%" stop-color="{t["bg2"]}"/>\n'
        f'      <stop offset="100%" stop-color="{t["bg3"]}"/>\n'
        f'    </linearGradient>\n'
        f'    <pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse">\n'
        f'      <circle cx="2" cy="2" r="1" fill="{t["dot"]}" fill-opacity="{t["dot_op"]}"/>\n'
        f'    </pattern>\n'
        f'    <clipPath id="clip">\n'
        f'      <rect width="{w}" height="{h}" rx="16"/>\n'
        f'    </clipPath>\n'
        f'    <clipPath id="lang-clip">\n'
        f'      <rect x="778" y="192" width="370" height="10" rx="5"/>\n'
        f'    </clipPath>\n'
        f'  </defs>\n'
        f'  <g clip-path="url(#clip)">\n'
        f'    <rect width="{w}" height="{h}" fill="url(#bg)"/>\n'
        f'    <rect width="{w}" height="{h}" fill="url(#grid)"/>\n'
        f'    <text x="36" y="38" font-family="{MONO}" font-size="14" font-weight="700" fill="{acc}">~/github-telemetri</text>\n'
        f'    <text x="1164" y="38" text-anchor="end" font-family="{MONO}" font-size="13" fill="{t["dim"]}">son 12 ay · günlük otomatik güncelleme</text>\n'
        f'    <line x1="36" y1="54" x2="1164" y2="54" stroke="{t["divider"]}" stroke-width="1"/>\n'
        + "\n".join(metric_cards) + "\n"
        f'    <rect x="36" y="158" width="710" height="104" rx="12" fill="{t["card_bg"]}" stroke="{t["card_border"]}" stroke-width="1.2"/>\n'
        f'    <text x="52" y="180" font-family="{MONO}" font-size="11.5" font-weight="600" fill="{t["dim"]}">KATKI YOĞUNLUĞU · SON 52 HAFTA</text>\n'
        f'    <text x="730" y="180" text-anchor="end" font-family="{MONO}" font-size="11.5" fill="{eme}">güncel seri: {stats["current_streak"]} gün</text>\n'
        f'    <g>\n'
        + "\n".join(bars) + "\n"
        f'    </g>\n'
        f'    <line x1="52" y1="192" x2="52" y2="250" stroke="{acc}" stroke-opacity="0.55" stroke-width="1.5">\n'
        f'      <animate attributeName="x1" values="52;728;52" dur="9s" repeatCount="indefinite"/>\n'
        f'      <animate attributeName="x2" values="52;728;52" dur="9s" repeatCount="indefinite"/>\n'
        f'    </line>\n'
        f'    <rect x="762" y="158" width="402" height="104" rx="12" fill="{t["card_bg"]}" stroke="{t["card_border"]}" stroke-width="1.2"/>\n'
        f'    <text x="778" y="180" font-family="{MONO}" font-size="11.5" font-weight="600" fill="{t["dim"]}">DİL DAĞILIMI</text>\n'
        f'    <text x="1148" y="180" text-anchor="end" font-family="{MONO}" font-size="11.5" fill="{t["dim"]}">bayt bazlı</text>\n'
        f'    <rect x="778" y="192" width="370" height="10" rx="5" fill="{t["bar_empty"]}"/>\n'
        f'    <g clip-path="url(#lang-clip)">\n'
        + "\n".join(lang_segs) + "\n"
        f'    </g>\n'
        + "\n".join(lang_legend) + "\n"
        f'    <text x="36" y="282" font-family="{MONO}" font-size="11" fill="{t["dim"]}">kaynak: {esc(stats["source"])}</text>\n'
        f'    <text x="1164" y="282" text-anchor="end" font-family="{MONO}" font-size="11" fill="{t["dim"]}">son güncelleme: {esc(updated_date)} UTC</text>\n'
        f'  </g>\n'
        f'  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16" fill="none" stroke="{t["border"]}" stroke-width="1.5"/>\n'
        f'</svg>\n'
    )


def main() -> int:
    if not TOKEN:
        print("Error: GITHUB_TOKEN environment variable is required.", file=sys.stderr)
        return 1

    user = fetch_graphql(USERNAME, TOKEN)
    stats = parse_user_stats(user)
    updated_date = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")

    OUT.mkdir(parents=True, exist_ok=True)
    for theme_name, theme in THEMES.items():
        svg = render_stats_svg(stats, theme, updated_date)
        (OUT / f"stats-{theme_name}.svg").write_text(svg, encoding="utf-8")

    print(
        f"Updated assets/stats-dark.svg and assets/stats-light.svg "
        f"(contributions={stats['total_contributions']}, best_streak={stats['best_streak']}, "
        f"repos={stats['total_repos']}, stars={stats['total_stars']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
