"""Render the graphics-first README.md.

The README holds only SVG dashboard cards, a short row of repository links,
and the empty About Me heading at the very bottom.
"""

from __future__ import annotations

import html
from typing import Any


def _picture(alt: str, dark: str, light: str) -> str:
    return (
        '<p align="center">\n'
        "  <picture>\n"
        f'    <source media="(prefers-color-scheme: dark)" srcset="{dark}">\n'
        f'    <source media="(prefers-color-scheme: light)" srcset="{light}">\n'
        f'    <img src="{light}" width="100%" alt="{html.escape(alt, quote=True)}">\n'
        "  </picture>\n"
        "</p>"
    )


def _linked_picture(href: str, alt: str, dark: str, light: str) -> str:
    return (
        '<p align="center">\n'
        f'  <a href="{html.escape(href, quote=True)}">\n'
        "    <picture>\n"
        f'      <source media="(prefers-color-scheme: dark)" srcset="{dark}">\n'
        f'      <source media="(prefers-color-scheme: light)" srcset="{light}">\n'
        f'      <img src="{light}" width="100%" alt="{html.escape(alt, quote=True)}">\n'
        "    </picture>\n"
        "  </a>\n"
        "</p>"
    )


CARDS: list[tuple[str, str]] = [
    ("stats", "GitHub statistics: repositories, commits, stars, followers, contributions, lines of code"),
    ("contributions", "Contribution calendar: daily contribution heatmap for the last 12 months"),
    ("languages", "Programming languages ranked by bytes across public repositories"),
    ("activity", "Contribution activity by month and the latest public commits"),
    ("repositories", "Repository statistics: totals and repositories by language"),
    ("featured", "Featured repositories with language, stars, last push date, and stack"),
    ("metrics", "Coding metrics: active days, streaks, best day, counted files"),
]


def build_readme(config: dict[str, Any], stats: dict[str, Any]) -> str:
    username = str(config["username"])
    display = str(config.get("display_name") or username)
    brand = str(config.get("brand") or display)
    profile_url = str(config.get("profile_url") or f"https://github.com/{username}")

    out: list[str] = [
        _linked_picture(
            profile_url,
            f"{display} — {brand} — GitHub profile",
            "assets/header.svg",
            "assets/header_light.svg",
        ),
        "",
    ]

    for index, (key, alt) in enumerate(CARDS):
        out.append(_picture(alt, f"assets/dark_{key}.svg", f"assets/light_{key}.svg"))
        out.append("")
        # Repository links sit directly under the featured cards so they stay clickable.
        if key == "featured":
            projects = list(config.get("featured_projects") or []) + list(config.get("additional_repositories") or [])
            links = []
            for project in projects:
                name = str(project.get("name") or project.get("repo") or "").strip()
                url = str(project.get("url") or "").strip()
                if name and url:
                    links.append(f'<a href="{html.escape(url, quote=True)}">{html.escape(name)}</a>')
            if links:
                out.append('<p align="center">' + " · ".join(links) + "</p>")
                out.append("")

    out.append("### About Me | Обо мне")
    out.append("")
    about_me = str(config.get("about_me") or "").strip()
    if about_me:
        out.append(about_me)
        out.append("")

    return "\n".join(out)
