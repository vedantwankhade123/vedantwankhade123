#!/usr/bin/env python3
"""Generate dark + burnt-orange (#FF5A1F) GitHub Stats, Top Languages, and Activity Graph SVGs."""

import json
import os
import subprocess
import urllib.request
from datetime import datetime
from html import escape
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USER", "vedantwankhade123")
OUT_DIR = Path(os.environ.get("OUT_DIR", "assets"))

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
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
  }
}
"""


def fetch_github_data() -> dict:
    token = os.environ.get("GITHUB_TOKEN")
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": USERNAME}}).encode("utf-8")
    if token:
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            data=payload,
            headers={
                "Authorization": f"bearer {token}",
                "Content-Type": "application/json",
                "User-Agent": "github-stats-svg-generator",
            },
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    # Fallback to gh CLI locally
    res = subprocess.run(
        ["gh", "api", "graphql", "-f", f"query={GRAPHQL_QUERY}", "-F", f"login={USERNAME}"],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(res.stdout)


def build_stats_svg(user: dict) -> str:
    repos = user["repositories"]
    total_repos = repos["totalCount"]
    total_stars = sum(n["stargazerCount"] for n in repos["nodes"])
    cc = user["contributionsCollection"]
    commits = cc["totalCommitContributions"] + cc.get("restrictedContributionsCount", 0)
    prs = cc["totalPullRequestContributions"]
    issues = cc["totalIssueContributions"]
    total_contrib = cc["contributionCalendar"]["totalContributions"]

    rows = [
        ("Total Stars Earned", str(total_stars)),
        ("Total Commits (1Y)", f"{commits:,}"),
        ("Total PRs", str(prs)),
        ("Total Issues", str(issues)),
        ("Public & Owned Repos", str(total_repos)),
        ("Total Contributions (1Y)", f"{total_contrib:,}"),
    ]

    row_svg = []
    for idx, (label, val) in enumerate(rows):
        y = 78 + idx * 32
        row_svg.append(
            f'<text x="28" y="{y}" font-family="Segoe UI, Inter, system-ui, sans-serif" font-size="14" fill="#d4d4d4">{escape(label)}</text>'
            f'<text x="452" y="{y}" text-anchor="end" font-family="Segoe UI, Inter, system-ui, sans-serif" font-size="15" font-weight="700" fill="#FF5A1F">{escape(val)}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 270" width="480" height="270">
  <rect width="480" height="270" rx="14" fill="#0d0d0d" stroke="#262626" stroke-width="1.2" />
  <text x="28" y="38" font-family="Segoe UI, Inter, system-ui, sans-serif" font-size="18" font-weight="800" fill="#FF5A1F">Vedant's GitHub Stats</text>
  <line x1="28" y1="52" x2="452" y2="52" stroke="#262626" stroke-width="1" />
  {"".join(row_svg)}
</svg>
"""


def build_langs_svg(user: dict) -> str:
    lang_totals: dict[str, dict] = {}
    excluded = {"HTML", "CSS", "SCSS"}
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            if name in excluded:
                continue
            color = edge["node"]["color"] or "#FF5A1F"
            if name not in lang_totals:
                lang_totals[name] = {"size": 0, "color": color}
            lang_totals[name]["size"] += edge["size"]

    sorted_langs = sorted(lang_totals.items(), key=lambda x: x[1]["size"], reverse=True)[:6]
    total_size = sum(v["size"] for _, v in sorted_langs) or 1

    bar_x = 28.0
    bar_w = 424.0
    bar_rects = []
    legend_items = []

    for idx, (name, info) in enumerate(sorted_langs):
        pct = (info["size"] / total_size) * 100
        seg_w = (info["size"] / total_size) * bar_w
        color = info["color"]
        bar_rects.append(f'<rect x="{bar_x:.2f}" y="68" width="{seg_w:.2f}" height="10" fill="{escape(color)}" />')
        bar_x += seg_w

        col = idx % 2
        row = idx // 2
        lx = 28 + col * 218
        ly = 114 + row * 34
        legend_items.append(
            f'<circle cx="{lx + 6}" cy="{ly - 4}" r="5" fill="{escape(color)}" />'
            f'<text x="{lx + 18}" y="{ly}" font-family="Segoe UI, Inter, system-ui, sans-serif" font-size="13.5" fill="#e5e5e5">{escape(name)} <tspan fill="#a0a0a0">{pct:.1f}%</tspan></text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 270" width="480" height="270">
  <defs>
    <clipPath id="barClip">
      <rect x="28" y="68" width="424" height="10" rx="5" />
    </clipPath>
  </defs>
  <rect width="480" height="270" rx="14" fill="#0d0d0d" stroke="#262626" stroke-width="1.2" />
  <text x="28" y="38" font-family="Segoe UI, Inter, system-ui, sans-serif" font-size="18" font-weight="800" fill="#FF5A1F">Most Used Languages</text>
  <line x1="28" y1="52" x2="452" y2="52" stroke="#262626" stroke-width="1" />
  <g clip-path="url(#barClip)">
    {"".join(bar_rects)}
  </g>
  {"".join(legend_items)}
  <text x="28" y="238" font-family="Segoe UI, Inter, system-ui, sans-serif" font-size="11.5" fill="#737373">Calculated across owned repositories (excluding HTML/CSS)</text>
</svg>
"""


def build_activity_svg(user: dict) -> str:
    days = []
    for week in user["contributionsCollection"]["contributionCalendar"]["weeks"]:
        for day in week["contributionDays"]:
            days.append(day)
    recent = days[-31:]
    max_c = max((d["contributionCount"] for d in recent), default=1) or 1

    left, right = 54, 966
    top, bottom = 68, 224
    w = right - left
    h = bottom - top

    pts = []
    dots = []
    x_labels = []
    n = len(recent)

    for i, d in enumerate(recent):
        x = left + (i / max(n - 1, 1)) * w
        y = bottom - (d["contributionCount"] / max_c) * h
        pts.append((x, y))
        if d["contributionCount"] > 0 or i == n - 1:
            dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="#ffffff" stroke="#FF5A1F" stroke-width="2" />')
        if i % 5 == 0 or i == n - 1:
            dt = datetime.strptime(d["date"], "%Y-%m-%d").strftime("%b %d")
            x_labels.append(
                f'<text x="{x:.1f}" y="246" text-anchor="middle" font-family="Segoe UI, Inter, system-ui, sans-serif" font-size="11" fill="#888888">{dt}</text>'
            )

    line_d = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area_d = f"{line_d} L {pts[-1][0]:.1f},{bottom} L {pts[0][0]:.1f},{bottom} Z"

    grid_lines = []
    for step in range(4):
        gy = top + (step / 3) * h
        val = round(max_c * (1 - step / 3))
        grid_lines.append(
            f'<line x1="{left}" y1="{gy:.1f}" x2="{right}" y2="{gy:.1f}" stroke="#1f1f1f" stroke-width="1" />'
            f'<text x="{left - 10}" y="{gy + 4:.1f}" text-anchor="end" font-family="Segoe UI, Inter, system-ui, sans-serif" font-size="11" fill="#737373">{val}</text>'
        )

    total_30 = sum(d["contributionCount"] for d in recent)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 270" width="1000" height="270">
  <defs>
    <linearGradient id="areaGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#FF5A1F" stop-opacity="0.45" />
      <stop offset="100%" stop-color="#FF5A1F" stop-opacity="0.02" />
    </linearGradient>
  </defs>
  <rect width="1000" height="270" rx="16" fill="#0d0d0d" stroke="#262626" stroke-width="1.2" />
  <text x="30" y="36" font-family="Segoe UI, Inter, system-ui, sans-serif" font-size="18" font-weight="800" fill="#FF5A1F">Commit &amp; Contribution Activity (Last 30 Days)</text>
  <text x="970" y="36" text-anchor="end" font-family="Segoe UI, Inter, system-ui, sans-serif" font-size="13" font-weight="600" fill="#a0a0a0">{total_30} contributions</text>
  {"".join(grid_lines)}
  <path d="{area_d}" fill="url(#areaGrad)" />
  <path d="{line_d}" fill="none" stroke="#FF5A1F" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" />
  {"".join(dots)}
  {"".join(x_labels)}
</svg>
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    data = fetch_github_data()
    user = data["data"]["user"]
    (OUT_DIR / "github-stats.svg").write_text(build_stats_svg(user), encoding="utf-8")
    (OUT_DIR / "top-langs.svg").write_text(build_langs_svg(user), encoding="utf-8")
    (OUT_DIR / "activity-graph.svg").write_text(build_activity_svg(user), encoding="utf-8")
    print("Generated github-stats.svg, top-langs.svg, activity-graph.svg in", OUT_DIR)


if __name__ == "__main__":
    main()
