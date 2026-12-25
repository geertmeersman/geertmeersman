#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

OWNER = "geertmeersman"
API_BASE = "https://api.github.com"

HA_INTEGRATIONS = [
    ("aa_drink", "AA Drink Boost Club"),
    ("cloudlibrary", "Cloud Library integration"),
    ("eeveemobility", "Eevee Mobility"),
    ("miwa", "MIWA BE waste services"),
    ("mbrella", "Mbrella mobility budget"),
    ("mobile_vikings", "Mobile Vikings and JIM Mobile"),
    ("modalizy", "Modalizy mobility budget"),
    ("nexxtmove", "Nexxtmove / Powerdale charging platform"),
    ("omron_connect", "Omron Connect blood pressure monitors"),
    ("robonect", "Robonect robot mower"),
    ("solaredge_web", "SolarEdge monitoring portal"),
    ("xtra", "Xtra (Colruyt Group) loyalty card"),
    ("yoin", "Yoin mobile subscription"),
    ("youfone", "Youfone services"),
]

ESPHOME_PROJECTS = [
    ("nexxtender", "BLE client for the Powerdale Nexxtender EV Charger"),
    ("energie-meter", "Water and gas usage sensor using a TCRT5000 Infrared Reflective Sensor"),
    ("esphome_projects", "Various ESPHome projects"),
]

LOVELACE_CARDS = [
    ("garmin-cards", "Lovelace cards for the Garmin Connect integration"),
    ("smappee-ev-card", "Lovelace card for Smappee EV charging stations"),
]

ARCHIVED_LIBS = [
    ("aiocloudlibrary", "Async Python library for the Cloud Library API"),
    ("aioeeveemobility", "Async Python library for Eevee Mobility"),
    ("aiomobilevikings", "Async Python library for the Mobile Vikings API"),
    ("aiorobonect", "Python library for the Robonect API"),
    ("aioyoufone", "Async Python library for the Youfone API"),
]

TOOLS_PROJECTS = [
    ("auth-service", "Headless Chromium auth service for Home Assistant integrations (Mbrella, ...)"),
    ("ev-charger-server", "Lightweight server for managing and visualizing EV charger data"),
    ("ha-fleet-monitor", "Dashboard to monitor multiple Home Assistant instances"),
    ("print-color-test", "Keep your printer's ink flow with color test pages"),
    ("qr-generator", "Self-hosted QR code generator for URLs, SEPA, WiFi, vCards"),
    ("tricount-web", "Tricount web interface"),
    ("ueberboese-web", "Real-time web controller for Bose SoundTouch systems"),
    ("github-scripts", "GitHub Dependabot Auto-Merge & Scripts"),
]


def gh_get(path: str, token: str | None) -> dict | list | None:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "readme-updater-script",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(f"{API_BASE}{path}", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise


def url_exists(url: str) -> bool:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "readme-updater-script"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return 200 <= resp.status < 300
    except Exception:
        return False


def badge_escape(text: str) -> str:
    return text.replace("-", "--").replace("_", "__").replace(" ", "%20")


def fmt_date(iso_str: str | None) -> str:
    if not iso_str:
        return "—"
    return iso_str[:10]


def fetch_repo_stats(repo: str, token: str | None) -> dict:
    repo_data = gh_get(f"/repos/{OWNER}/{repo}", token) or {}
    release_data = gh_get(f"/repos/{OWNER}/{repo}/releases/latest", token) or {}

    downloads = 0
    for asset in release_data.get("assets", []) or []:
        downloads += int(asset.get("download_count", 0))

    tag = release_data.get("tag_name") or "—"
    pushed = repo_data.get("pushed_at") or repo_data.get("updated_at")
    default_branch = repo_data.get("default_branch") or "main"

    icon_url = (
        f"https://raw.githubusercontent.com/{OWNER}/{repo}/{default_branch}"
        f"/custom_components/{repo}/brand/icon.png"
    )
    has_icon = url_exists(icon_url)

    return {
        "stars": int(repo_data.get("stargazers_count", 0)),
        "open_issues": int(repo_data.get("open_issues_count", 0)),
        "last_commit": fmt_date(pushed),
        "release": tag,
        "downloads": downloads,
        "icon_url": icon_url if has_icon else None,
    }


def normalize_for_diff(text: str) -> str:
    return re.sub(
        r"<sub>Last updated: .*? UTC</sub>",
        "<sub>Last updated: NORMALIZED</sub>",
        text,
    )


def main() -> None:
    token = os.environ.get("GITHUB_TOKEN")
    root = Path(__file__).resolve().parent.parent
    template_path = root / "README.md.tpl"
    output_path = root / "README.md"

    user_data = gh_get(f"/users/{OWNER}", token) or {}
    followers = int(user_data.get("followers", 0))

    all_repos = (
        [r for r, _ in HA_INTEGRATIONS]
        + [r for r, _ in ESPHOME_PROJECTS]
        + [r for r, _ in LOVELACE_CARDS]
        + [r for r, _ in ARCHIVED_LIBS]
        + [r for r, _ in TOOLS_PROJECTS]
    )

    stats: dict[str, dict] = {}
    for repo in dict.fromkeys(all_repos):
        stats[repo] = fetch_repo_stats(repo, token)

    # Total stars over owned public repos (via pagination)
    total_stars = 0
    page = 1
    while True:
        repos_page = gh_get(f"/users/{OWNER}/repos?type=owner&per_page=100&page={page}", token) or []
        if not repos_page:
            break
        for item in repos_page:
            if not item.get("fork"):
                total_stars += int(item.get("stargazers_count", 0))
        if len(repos_page) < 100:
            break
        page += 1

    ha_rows = []
    for repo, desc in HA_INTEGRATIONS:
        s = stats[repo]
        icon_cell = (
            f'<img src="{s["icon_url"]}" width="24" height="24" alt="{repo} icon">'
            if s["icon_url"]
            else "—"
        )
        ha_rows.append(
            f"| {icon_cell} "
            f"| [{repo}](https://github.com/{OWNER}/{repo})<br>{desc} "
            f"| {s['stars']} "
            f"| [{s['release']}](https://github.com/{OWNER}/{repo}/releases/latest) "
            f"| [{s['open_issues']}](https://github.com/{OWNER}/{repo}/issues) "
            f"| [{s['last_commit']}](https://github.com/{OWNER}/{repo}/commits) "
            f"| {s['downloads']} |"
        )

    esphome_rows = [
        f"| [{repo}](https://github.com/{OWNER}/{repo})<br>{desc} "
        f"| {stats[repo]['stars']} "
        f"| [{stats[repo]['last_commit']}](https://github.com/{OWNER}/{repo}/commits) |"
        for repo, desc in ESPHOME_PROJECTS
    ]

    lovelace_rows = [
        f"| [{repo}](https://github.com/{OWNER}/{repo})<br>{desc} "
        f"| {stats[repo]['stars']} "
        f"| [{stats[repo]['last_commit']}](https://github.com/{OWNER}/{repo}/commits) |"
        for repo, desc in LOVELACE_CARDS
    ]

    archived_lines = [
        f"- [{repo}](https://github.com/{OWNER}/{repo}) — {desc} ({stats[repo]['stars']} ⭐, last: {stats[repo]['last_commit']})"
        for repo, desc in ARCHIVED_LIBS
    ]

    tools_rows = [
        f"| [{repo}](https://github.com/{OWNER}/{repo})<br>{desc} "
        f"| {stats[repo]['stars']} "
        f"| [{stats[repo]['last_commit']}](https://github.com/{OWNER}/{repo}/commits) |"
        for repo, desc in TOOLS_PROJECTS
    ]

    now_utc = datetime.now(UTC).strftime("%Y-%m-%d %H:%M")

    rendered = template_path.read_text(encoding="utf-8")
    replacements = {
        "{{TOTAL_STARS}}": badge_escape(str(total_stars)),
        "{{FOLLOWERS}}": badge_escape(str(followers)),
        "{{HA_INTEGRATIONS_TABLE}}": "\n".join(ha_rows),
        "{{ESPHOME_TABLE}}": "\n".join(esphome_rows),
        "{{LOVELACE_TABLE}}": "\n".join(lovelace_rows),
        "{{ARCHIVED_LIBS_LIST}}": "\n".join(archived_lines),
        "{{TOOLS_TABLE}}": "\n".join(tools_rows),
        "{{UPDATED_AT}}": now_utc,
    }
    for key, value in replacements.items():
        rendered = rendered.replace(key, value)

    # Guard against accidental template leftovers
    new_rendered = re.sub(r"\{\{[A-Z0-9_]+\}\}", "—", rendered)

    if output_path.exists():
        old_rendered = output_path.read_text(encoding="utf-8")
        if normalize_for_diff(old_rendered) == normalize_for_diff(new_rendered):
            print("No meaningful changes in README.md; skipping write.")
            return

    output_path.write_text(new_rendered, encoding="utf-8")
    print("Updated README.md with new stats.")


if __name__ == "__main__":
    main()