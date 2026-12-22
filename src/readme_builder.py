"""Render README.md (English) and README.ru.md (Russian).

Both files use the same statistics dictionary and the same SVG assets, so the
two language versions never drift apart.
"""

from __future__ import annotations

import html
from typing import Any

LANG_SWITCH = {
    "en": "**English** | [Русский](README.ru.md)",
    "ru": "[English](README.md) | **Русский**",
}

SOCIAL_LABELS = {
    "Website": {"en": "Website", "ru": "Сайт"},
}


def _picture(alt: str, dark: str, light: str, *, width: str = "100%") -> str:
    return (
        '<p align="center">\n'
        "  <picture>\n"
        f'    <source media="(prefers-color-scheme: dark)" srcset="{dark}">\n'
        f'    <source media="(prefers-color-scheme: light)" srcset="{light}">\n'
        f'    <img src="{light}" width="{width}" alt="{html.escape(alt, quote=True)}">\n'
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


def _bullets(items: list[dict[str, str]]) -> str:
    return "\n".join(f"- **{item.get('title', '').strip()}** — {item.get('text', '').strip()}" for item in items)


def _stack_line(stack: list[str], url: str, repo: str) -> str:
    items = " ".join(f"`{item}`" for item in stack if item)
    return f"{items} · [{repo}]({url})" if items else f"[{repo}]({url})"


def _main_language(repo_name: str, fallback: str | None, repositories: list[dict[str, Any]]) -> str:
    for repo in repositories:
        if repo.get("name") == repo_name and repo.get("language"):
            return str(repo["language"])
    return fallback or "—"


def _social_lines(config: dict[str, Any], locale: str) -> list[str]:
    lines: list[str] = []
    for social in config.get("socials") or []:
        url = str(social.get("url") or "").strip()
        if not url:
            continue
        platform = str(social.get("platform") or "Link")
        name = SOCIAL_LABELS.get(platform, {}).get(locale, platform)
        label = str(social.get("label") or url).strip()
        lines.append(f"- **{name}** — [{label}]({url})")
    return lines


def _all_repositories_link(config: dict[str, Any]) -> str:
    url = f"https://github.com/{config['username']}?tab=repositories"
    return f"[github.com/{config['username']}?tab=repositories]({url})"


# ------------------------------------------------------------------- English


def build_english(config: dict[str, Any], stats: dict[str, Any]) -> str:
    username = config["username"]
    display = config.get("display_name", username)
    brand = config.get("brand", display)
    brand_fa = config.get("brand_fa", "")
    about = config["about"]["en"]
    tech = config["technologies"]
    repositories = stats.get("repositories") or []
    profile_url = config.get("profile_url") or f"https://github.com/{username}"

    out: list[str] = [LANG_SWITCH["en"], ""]
    out.append(_linked_picture(profile_url, f"{display} — {brand} — GitHub profile", "assets/header.svg", "assets/header_light.svg"))
    out.append("")
    tagline_brand = f"<strong>{brand}</strong>"
    if brand_fa:
        tagline_brand += f' — <span dir="rtl" lang="fa">{brand_fa}</span>'
    out.append('<p align="center">')
    out.append(f"  {tagline_brand}<br>")
    out.append(f"  <sub>{config['bio']['en']}</sub>")
    out.append("</p>")
    out.append("")
    out.append("---")
    out.append("")

    # 01 About
    out += [
        "## 01 — About",
        "",
        about["text"],
        "",
        _bullets(about["interests"]),
        "",
        f"**{about['focus_title']}**",
        "",
        _bullets(about["focus"]),
        "",
    ]

    # 02 Technologies
    out += ["## 02 — Technologies", "", f"*{tech['note']['en']}*", ""]
    for group in tech["groups"]:
        items = " · ".join(f"`{item}`" for item in group["items"])
        out += [f"**{group['en']}**", "", items, ""]

    # 03 Statistics
    out += [
        "## 03 — GitHub Statistics",
        "",
        _picture(
            f"GitHub statistics for {username}: public repositories, commits, stars, followers, contributions for the last year, and lines of code",
            "assets/dark_stats.svg",
            "assets/light_stats.svg",
        ),
        "",
        '<sub>Collected from the GitHub REST and GraphQL APIs by <a href="src/main.py"><code>src/main.py</code></a>.</sub>',
        "",
    ]

    # 04 Activity
    out += [
        "## 04 — Activity",
        "",
        _picture(
            f"GitHub activity for {username}: contribution calendar for the last 12 months and the latest public commits",
            "assets/dark_activity.svg",
            "assets/light_activity.svg",
        ),
        "",
        "<sub>Contribution calendar for the last 12 months and the latest public commits, read directly from GitHub.</sub>",
        "",
    ]

    # 05 Languages
    out += [
        "## 05 — Languages",
        "",
        _picture(
            f"Programming languages used by {username}, ranked by bytes across public repositories",
            "assets/dark_languages.svg",
            "assets/light_languages.svg",
        ),
        "",
        "<sub>Byte share across public repositories, measured with the GitHub Languages API.</sub>",
        "",
    ]

    # 06 Projects
    out += ["## 06 — Projects", "", "Selected repositories, described from their actual README and source.", ""]
    for index, project in enumerate(config.get("featured_projects") or [], start=1):
        out += [
            f"### {index:02d} · [{project['name']}]({project['url']})",
            "",
            project["description"]["en"],
            "",
            _stack_line(project.get("stack") or [], project["url"], project["repo"]),
            "",
        ]

    additional = config.get("additional_repositories") or []
    if additional:
        out += [
            "### Other public repositories",
            "",
            "| Repository | Main language | What it is |",
            "| --- | --- | --- |",
        ]
        for repo in additional:
            language = _main_language(repo["name"], repo.get("language"), repositories)
            description = str(repo["description"]["en"]).replace("|", "\\|")
            out.append(f"| [{repo['name']}]({repo['url']}) | `{language}` | {description} |")
        out += ["", f"All repositories: {_all_repositories_link(config)}", ""]

    # 07 Contact
    out += ["## 07 — Contact", ""]
    out += _social_lines(config, "en")
    out += [
        "",
        "---",
        "",
        '<sub>Statistics, SVG cards and this README are generated from <a href="config.json"><code>config.json</code></a> and public GitHub data by <a href="src/main.py"><code>src/main.py</code></a>.</sub>',
        "",
    ]
    return "\n".join(out)


# ------------------------------------------------------------------- Russian


def build_russian(config: dict[str, Any], stats: dict[str, Any]) -> str:
    username = config["username"]
    display = config.get("display_name", username)
    brand = config.get("brand", display)
    brand_fa = config.get("brand_fa", "")
    tagline = config.get("tagline_ru", "")
    about = config["about"]["ru"]
    tech = config["technologies"]
    repositories = stats.get("repositories") or []
    profile_url = config.get("profile_url") or f"https://github.com/{username}"

    out: list[str] = [LANG_SWITCH["ru"], ""]
    out.append(_linked_picture(profile_url, f"{display} — профиль GitHub: {brand}", "assets/header_ru.svg", "assets/header_ru_light.svg"))
    out.append("")
    out.append('<p align="center">')
    out.append(f"  <strong>{tagline}</strong><br>")
    brand_line = brand + (f' — <span dir="rtl" lang="fa">{brand_fa}</span>' if brand_fa else "")
    out.append(f"  <sub>{brand_line} · @{username}</sub>")
    out.append("</p>")
    out.append("")
    out.append("---")
    out.append("")

    # 01 About
    out += [
        "## 01 — Обо мне",
        "",
        config["bio"]["ru"],
        "",
        about["text"],
        "",
        _bullets(about["interests"]),
        "",
        f"**{about['focus_title']}**",
        "",
        _bullets(about["focus"]),
        "",
    ]

    # 02 Technologies
    out += ["## 02 — Технологии", "", f"*{tech['note']['ru']}*", ""]
    for group in tech["groups"]:
        items = " · ".join(f"`{item}`" for item in group["items"])
        out += [f"**{group['ru']}**", "", items, ""]

    # 03 Featured projects
    out += ["## 03 — Избранные проекты", "", "Избранные репозитории с описанием по реальному README и исходному коду.", ""]
    for index, project in enumerate(config.get("featured_projects") or [], start=1):
        out += [
            f"### {index:02d} · [{project['name']}]({project['url']})",
            "",
            project["description"]["ru"],
            "",
            _stack_line(project.get("stack") or [], project["url"], project["repo"]),
            "",
        ]

    additional = config.get("additional_repositories") or []
    if additional:
        out += [
            "### Другие публичные репозитории",
            "",
            "| Репозиторий | Основной язык | Описание |",
            "| --- | --- | --- |",
        ]
        for repo in additional:
            language = _main_language(repo["name"], repo.get("language"), repositories)
            description = str(repo["description"]["ru"]).replace("|", "\\|")
            out.append(f"| [{repo['name']}]({repo['url']}) | `{language}` | {description} |")
        out += ["", f"Все репозитории: {_all_repositories_link(config)}", ""]

    # 04 Statistics
    out += [
        "## 04 — Статистика GitHub",
        "",
        _picture(
            f"Статистика GitHub для {username}: публичные репозитории, коммиты, звёзды, подписчики, контрибуции за год и строки кода",
            "assets/dark_stats_ru.svg",
            "assets/light_stats_ru.svg",
        ),
        "",
        '<sub>Данные получены из GitHub REST и GraphQL API с помощью <a href="src/main.py"><code>src/main.py</code></a>.</sub>',
        "",
    ]

    # 05 Activity
    out += [
        "## 05 — Активность",
        "",
        _picture(
            f"Активность {username} на GitHub: календарь контрибуций за последние 12 месяцев и последние публичные коммиты",
            "assets/dark_activity_ru.svg",
            "assets/light_activity_ru.svg",
        ),
        "",
        "<sub>Календарь активности за последние 12 месяцев и последние публичные коммиты — напрямую из GitHub.</sub>",
        "",
    ]

    # 06 Languages
    out += [
        "## 06 — Языки программирования",
        "",
        _picture(
            f"Языки программирования {username} по объёму кода в публичных репозиториях",
            "assets/dark_languages_ru.svg",
            "assets/light_languages_ru.svg",
        ),
        "",
        "<sub>Доля языков по объёму кода в публичных репозиториях (GitHub Languages API).</sub>",
        "",
    ]

    # 07 Contact
    out += ["## 07 — Контакты", ""]
    out += _social_lines(config, "ru")
    out += [
        "",
        "---",
        "",
        '<sub>Статистика, SVG-карточки и этот README собираются из <a href="config.json"><code>config.json</code></a> и публичных данных GitHub с помощью <a href="src/main.py"><code>src/main.py</code></a>.</sub>',
        "",
    ]
    return "\n".join(out)


def build_readmes(config: dict[str, Any], stats: dict[str, Any]) -> dict[str, str]:
    """Return ``{"README.md": ..., "README.ru.md": ...}``."""
    return {
        "README.md": build_english(config, stats),
        "README.ru.md": build_russian(config, stats),
    }
