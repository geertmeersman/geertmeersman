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
DOCKER_NAMESPACE = OWNER
SORT_BY = os.environ.get("README_SORT_BY", "stars_downloads_alfa").lower()

HA_INTEGRATIONS = [
    ("aa_drink", "AA Drink Boost Club"),
    ("cloudlibrary", "Cloud Library integration"),
    ("decathlon", "Home Assistant integration for Decathlon loyalty account - sensors for profile, vouchers and gift cards"),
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

LOVELACE_CARDS = [
    ("garmin-cards", "Lovelace cards for the Garmin Connect integration"),
    ("smappee-ev-card", "Lovelace card for Smappee EV charging stations"),
]

ESPHOME_PROJECTS = [
    ("nexxtender", "BLE client for the Powerdale Nexxtender EV Charger"),
    ("energie-meter", "Water and gas usage sensor using a TCRT5000 Infrared Reflective Sensor"),
    ("esphome_projects", "Various ESPHome projects"),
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

DOCKER_IMAGES: dict[str, str] = {
    "auth-service": "auth-service",
    "ev-charger-server": "ev-charger-server",
    "ha-fleet-monitor": "ha-fleet-monitor",
    "print-color-test": "print-color-test",
    "qr-generator": "qr-generator",
    "tricount-web": "tricount-web",
    "ueberboese-web": "ueberboese-web",
    "github-scripts": "github-scripts",
}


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


def fetch_docker_pulls(docker_repo: str | None) -> int | None:
    if not docker_repo:
        return None
    url = f"https://hub.docker.com/v2/repositories/{DOCKER_NAMESPACE}/{docker_repo}/"
    req = urllib.request.Request(url, headers={"User-Agent": "readme-updater-script"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return int(data.get("pull_count", 0))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    except Exception:
        return None


def badge_escape(text: str) -> str:
    return text.replace("-", "--").replace("_", "__").replace(" ", "%20")


def fmt_relative_date(iso_str: str | None, now_utc: datetime, fallback_days: int = 30) -> str:
    if not iso_str:
        return "—"

    parsed = datetime.fromisoformat(iso_str.replace("Z", "+00:00")).astimezone(UTC)
    delta_days = (now_utc.date() - parsed.date()).days

    if delta_days <= 0:
        return "today"
    if delta_days == 1:
        return "yesterday"
    if delta_days < 7:
        return f"{delta_days}&nbsp;days&nbsp;ago"
    if delta_days < fallback_days:
        weeks = delta_days // 7
        unit = "week" if weeks == 1 else "weeks"
        return f"{weeks}&nbsp;{unit}&nbsp;ago"
    return parsed.strftime("%Y-%m-%d")


def nowrap_link(label: str, url: str) -> str:
    return f'<span style="white-space: nowrap;">[{label}]({url})</span>'


def fetch_repo_stats(repo: str, token: str | None, now_utc: datetime, *, check_icon: bool = False) -> dict:
    repo_data = gh_get(f"/repos/{OWNER}/{repo}", token) or {}
    release_data = gh_get(f"/repos/{OWNER}/{repo}/releases/latest", token) or {}

    downloads = 0
    for asset in release_data.get("assets", []) or []:
        downloads += int(asset.get("download_count", 0))

    tag = release_data.get("tag_name") or "—"
    pushed = repo_data.get("pushed_at") or repo_data.get("updated_at")
    default_branch = repo_data.get("default_branch") or "main"

    icon_url = None
    if check_icon:
        candidate = (
            f"https://raw.githubusercontent.com/{OWNER}/{repo}/{default_branch}"
            f"/custom_components/{repo}/brand/icon.png"
        )
        if url_exists(candidate):
            icon_url = candidate

    return {
        "stars": int(repo_data.get("stargazers_count", 0)),
        "open_issues": int(repo_data.get("open_issues_count", 0)),
        "last_commit_raw": pushed[:10] if pushed else "—",
        "last_commit": fmt_relative_date(pushed, now_utc),
        "release": tag,
        "downloads": downloads,
        "icon_url": icon_url,
    }


def sort_items(
    items: list[tuple[str, str]],
    stats: dict[str, dict],
    *,
    include_downloads: bool = False,
    mode: str = SORT_BY,
) -> list[tuple[str, str]]:
    def key_fn(item: tuple[str, str]) -> tuple:
        repo = item[0]
        stars = -stats[repo]["stars"]
        downloads = -stats[repo]["downloads"]
        name = repo.lower()

        if mode == "alfa":
            return (name,)
        if mode == "downloads" and include_downloads:
            return (downloads, stars, name)
        if mode == "stars_alfa":
            return (stars, name)
        if include_downloads:
            return (stars, downloads, name)
        return (stars, name)

    return sorted(items, key=key_fn)


def render_release_table_rows(
    items: list[tuple[str, str]],
    stats: dict[str, dict],
    *,
    with_icon: bool = False,
) -> list[str]:
    rows: list[str] = []
    for repo, desc in sort_items(items, stats, include_downloads=True):
        s = stats[repo]
        cells = []
        if with_icon:
            icon_cell = (
                f'<img src="{s["icon_url"]}" width="128" height="128" alt="{repo} icon">'
                if s["icon_url"]
                else "—"
            )
            cells.append(icon_cell)

        cells.extend([
            f"[{repo}](https://github.com/{OWNER}/{repo})<br>{desc}",
            str(s["stars"]),
            nowrap_link(s["release"], f"https://github.com/{OWNER}/{repo}/releases/latest"),
            f"[{s['open_issues']}](https://github.com/{OWNER}/{repo}/issues)",
            nowrap_link(s["last_commit"], f"https://github.com/{OWNER}/{repo}/commits"),
            str(s["downloads"]),
        ])
        rows.append("| " + " | ".join(cells) + " |")
    return rows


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
    now_utc = datetime.now(UTC)

    user_data = gh_get(f"/users/{OWNER}", token) or {}
    followers = int(user_data.get("followers", 0))

    ha_repos = {r for r, _ in HA_INTEGRATIONS}
    all_repos = (
        [r for r, _ in HA_INTEGRATIONS]
        + [r for r, _ in LOVELACE_CARDS]
        + [r for r, _ in ESPHOME_PROJECTS]
        + [r for r, _ in ARCHIVED_LIBS]
        + [r for r, _ in TOOLS_PROJECTS]
    )

    stats: dict[str, dict] = {}
    for repo in dict.fromkeys(all_repos):
        stats[repo] = fetch_repo_stats(repo, token, now_utc, check_icon=repo in ha_repos)
        stats[repo]["docker_pulls"] = fetch_docker_pulls(DOCKER_IMAGES.get(repo))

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

    ha_rows = render_release_table_rows(HA_INTEGRATIONS, stats, with_icon=True)
    lovelace_rows = render_release_table_rows(LOVELACE_CARDS, stats, with_icon=False)

    esphome_rows = [
        f"| [{repo}](https://github.com/{OWNER}/{repo})<br>{desc} "
        f"| {stats[repo]['stars']} "
        f"| {nowrap_link(stats[repo]['last_commit'], f'https://github.com/{OWNER}/{repo}/commits')} |"
        for repo, desc in sort_items(ESPHOME_PROJECTS, stats)
    ]

    archived_lines = [
        f"- [{repo}](https://github.com/{OWNER}/{repo}) — {desc} ({stats[repo]['stars']} ⭐, last: {stats[repo]['last_commit_raw']})"
        for repo, desc in sort_items(ARCHIVED_LIBS, stats)
    ]

    tools_rows = []
    for repo, desc in sort_items(TOOLS_PROJECTS, stats):
        s = stats[repo]
        docker_repo = DOCKER_IMAGES.get(repo)
        pulls = s.get("docker_pulls")
        if docker_repo and pulls is not None:
            pulls_cell = (
                f'<span style="white-space: nowrap;">'
                f'[{pulls:,}](https://hub.docker.com/r/{DOCKER_NAMESPACE}/{docker_repo})'
                f'</span>'
            )
        else:
            pulls_cell = "—"

        tools_rows.append(
            f"| [{repo}](https://github.com/{OWNER}/{repo})<br>{desc} "
            f"| {s['stars']} "
            f"| {pulls_cell} "
            f"| {nowrap_link(s['last_commit'], f'https://github.com/{OWNER}/{repo}/commits')} |"
        )

    rendered = template_path.read_text(encoding="utf-8")
    replacements = {
        "{{TOTAL_STARS}}": badge_escape(str(total_stars)),
        "{{FOLLOWERS}}": badge_escape(str(followers)),
        "{{HA_INTEGRATIONS_TABLE}}": "\n".join(ha_rows),
        "{{LOVELACE_TABLE}}": "\n".join(lovelace_rows),
        "{{ESPHOME_TABLE}}": "\n".join(esphome_rows),
        "{{TOOLS_TABLE}}": "\n".join(tools_rows),
        "{{ARCHIVED_LIBS_LIST}}": "\n".join(archived_lines),
        "{{UPDATED_AT}}": now_utc.strftime("%Y-%m-%d %H:%M"),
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
