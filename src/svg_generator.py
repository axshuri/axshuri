"""Generate monochrome SVG cards for the profile README.

Every card is plain, static SVG: no scripts, no external fonts, no animations.
Two palettes (dark and light) and two locales (English and Russian) are
generated from the same statistics dictionary.
"""

from __future__ import annotations

import hashlib
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from typing import Any
from xml.sax.saxutils import escape

FONT_MONO = "'JetBrains Mono','IBM Plex Mono','DejaVu Sans Mono','Liberation Mono',Consolas,Menlo,monospace"
CARD_WIDTH = 1000

DEFAULT_PALETTE: dict[str, dict[str, str]] = {
    "dark": {
        "background": "#0b0b0b",
        "panel": "#101010",
        "border": "#262626",
        "grid": "#1b1b1b",
        "text": "#f1f1ee",
        "muted": "#8d8d87",
        "faint": "#5a5a56",
        "level0": "#1a1a1a",
        "level1": "#3a3a37",
        "level2": "#6d6d67",
        "level3": "#a6a69e",
        "level4": "#f1f1ee",
    },
    "light": {
        "background": "#f3f3f0",
        "panel": "#fbfbf9",
        "border": "#d5d5cf",
        "grid": "#e6e6e1",
        "text": "#121212",
        "muted": "#5c5c57",
        "faint": "#96968f",
        "level0": "#e6e6e1",
        "level1": "#c3c3bd",
        "level2": "#97978f",
        "level3": "#5c5c57",
        "level4": "#121212",
    },
}

TEXT: dict[str, dict[str, Any]] = {
    "en": {
        "header_meta_left": "PROFILE / GITHUB",
        "header_suffix": " / INDEPENDENT SOFTWARE · PERSIAN-FIRST · SELF-HOSTED",
        "header_since": "EST. {year}",
        "stats_title": "GITHUB STATISTICS",
        "data_through": "DATA THROUGH {date}",
        "m_repos": "PUBLIC REPOSITORIES",
        "m_commits": "TOTAL COMMITS",
        "m_stars": "STARS RECEIVED",
        "m_followers": "FOLLOWERS",
        "m_contribs": "CONTRIBUTIONS · 1Y",
        "m_loc": "LINES OF CODE",
        "stats_footer": "{updated} REPOSITORIES UPDATED IN {window} DAYS · LOC = NON-EMPTY LINES IN SOURCE FILES",
        "languages_title": "LANGUAGES",
        "languages_right": "BY BYTES IN PUBLIC REPOS",
        "repos_short": "{n} REPOS",
        "languages_footer": "{bytes} BYTES TOTAL · {count} LANGUAGES · GITHUB LANGUAGES API",
        "no_languages": "LANGUAGE DATA UNAVAILABLE",
        "activity_title": "ACTIVITY",
        "activity_right": "LAST 12 MONTHS",
        "c_contribs": "CONTRIBUTIONS",
        "c_active": "ACTIVE DAYS",
        "c_longest": "LONGEST STREAK",
        "c_current": "CURRENT STREAK",
        "calendar_unavailable": "CONTRIBUTION CALENDAR UNAVAILABLE",
        "latest_title": "LATEST PUBLIC COMMITS",
        "latest_right": "{n} REPOSITORIES",
        "no_commits": "NO PUBLIC COMMIT ACTIVITY FOUND",
        "months": ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"],
        "days": ["MON", "WED", "FRI"],
    },
    "ru": {
        "header_meta_left": "ПРОФИЛЬ / GITHUB",
        "header_suffix": " / KASIF CODING",
        "header_since": "С {year}",
        "stats_title": "СТАТИСТИКА GITHUB",
        "data_through": "ДАННЫЕ НА {date}",
        "m_repos": "ПУБЛИЧНЫХ РЕПОЗИТОРИЕВ",
        "m_commits": "ВСЕГО КОММИТОВ",
        "m_stars": "ПОЛУЧЕНО ЗВЁЗД",
        "m_followers": "ПОДПИСЧИКОВ",
        "m_contribs": "КОНТРИБУЦИИ · 1 ГОД",
        "m_loc": "СТРОК КОДА",
        "stats_footer": "{updated} РЕПОЗИТОРИЕВ ОБНОВЛЕНО ЗА {window} ДНЕЙ · LOC — НЕПУСТЫЕ СТРОКИ В ИСХОДНИКАХ",
        "languages_title": "ЯЗЫКИ ПРОГРАММИРОВАНИЯ",
        "languages_right": "ПО ОБЪЁМУ КОДА В ПУБЛИЧНЫХ РЕПО",
        "repos_short": "{n} РЕП.",
        "languages_footer": "{bytes} БАЙТ ВСЕГО · ЯЗЫКОВ: {count} · GITHUB LANGUAGES API",
        "no_languages": "ДАННЫЕ О ЯЗЫКАХ НЕДОСТУПНЫ",
        "activity_title": "АКТИВНОСТЬ",
        "activity_right": "ПОСЛЕДНИЕ 12 МЕСЯЦЕВ",
        "c_contribs": "КОНТРИБУЦИИ",
        "c_active": "АКТИВНЫХ ДНЕЙ",
        "c_longest": "ДЛИННЕЙШАЯ СЕРИЯ",
        "c_current": "ТЕКУЩАЯ СЕРИЯ",
        "calendar_unavailable": "КАЛЕНДАРЬ АКТИВНОСТИ НЕДОСТУПЕН",
        "latest_title": "ПОСЛЕДНИЕ ПУБЛИЧНЫЕ КОММИТЫ",
        "latest_right": "РЕПОЗИТОРИЕВ: {n}",
        "no_commits": "ПУБЛИЧНЫЕ КОММИТЫ НЕ НАЙДЕНЫ",
        "months": ["ЯНВ", "ФЕВ", "МАР", "АПР", "МАЙ", "ИЮН", "ИЮЛ", "АВГ", "СЕН", "ОКТ", "НОЯ", "ДЕК"],
        "days": ["ПН", "СР", "ПТ"],
    },
}


# --------------------------------------------------------------------- helpers


def _attr(value: str) -> str:
    return escape(str(value), {'"': "&quot;"})


def _clip(text: str, max_chars: int) -> str:
    text = " ".join(str(text).split())
    if len(text) <= max_chars:
        return text
    return text[: max(0, max_chars - 1)].rstrip() + "…"


def _mono_w(text: str, size: float, spacing: float = 0.0) -> float:
    if not text:
        return 0.0
    return len(text) * size * 0.62 + max(0, len(text) - 1) * spacing


def _fmt(value: Any, locale: str) -> str:
    if value is None:
        return "—"
    try:
        number = int(value)
    except (TypeError, ValueError):
        return "—"
    text = f"{number:,}"
    return text.replace(",", "\u00a0") if locale == "ru" else text


def _fmt_percent(value: Any, locale: str) -> str:
    if value is None:
        return "—"
    try:
        text = f"{float(value):.1f}"
    except (TypeError, ValueError):
        return "—"
    return (text.replace(".", ",") if locale == "ru" else text) + "%"


def _t(
    x: float,
    y: float,
    text: Any,
    *,
    size: float = 12,
    fill: str = "#000000",
    weight: int = 400,
    anchor: str = "start",
    spacing: float | None = None,
    opacity: float | None = None,
    extra: str = "",
) -> str:
    attrs = [f'x="{x}"', f'y="{y}"', f'font-size="{size}"', f'fill="{fill}"']
    if weight and weight != 400:
        attrs.append(f'font-weight="{weight}"')
    if anchor != "start":
        attrs.append(f'text-anchor="{anchor}"')
    if spacing is not None:
        attrs.append(f'letter-spacing="{spacing}"')
    if opacity is not None:
        attrs.append(f'opacity="{opacity}"')
    if extra:
        attrs.append(extra)
    return f'  <text {" ".join(attrs)}>{escape(str(text))}</text>'


def _rule(x1: float, x2: float, y: float, palette: dict[str, str], color_key: str = "border") -> str:
    return f'  <line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{palette[color_key]}" stroke-width="1"/>'


def _wrap(width: int, height: int, title: str, desc: str, body: list[str]) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{_attr(title)}" '
        f'font-family="{FONT_MONO}">\n'
        f"  <title>{escape(title)}</title>\n"
        f"  <desc>{escape(desc)}</desc>\n"
        + "\n".join(body)
        + "\n</svg>\n"
    )


def _card_frame(p: dict[str, str], width: int, height: int) -> list[str]:
    return [
        f'  <rect x="0" y="0" width="{width}" height="{height}" fill="{p["background"]}"/>',
        f'  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" fill="none" stroke="{p["border"]}" stroke-width="1"/>',
    ]


def _card_header(p: dict[str, str], title: str, right: str, rule_y: int = 56) -> list[str]:
    return [
        _t(36, 40, title, size=15, fill=p["text"], weight=700, spacing=3),
        _t(964, 40, right, size=10, fill=p["muted"], spacing=1.5, anchor="end"),
        _rule(36, 964, rule_y, p),
    ]


def _barcode(x0: float, y0: float, width: float, height: float, seed: str, p: dict[str, str]) -> list[str]:
    """Deterministic brutalist barcode strip built from the username."""
    digest = hashlib.sha256(seed.encode("utf-8")).digest()
    rects: list[str] = []
    x = x0
    index = 0
    while x < x0 + width and index < 120:
        byte = digest[index % len(digest)] ^ digest[(index * 7 + 3) % len(digest)]
        bar_w = 2 + (byte % 3) * 2
        bar_h = height if byte % 3 else height - 16
        if x + bar_w > x0 + width:
            break
        opacity = "0.9" if index % 2 == 0 else "0.4"
        rects.append(
            f'  <rect x="{x}" y="{y0 + (height - bar_h)}" width="{bar_w}" height="{bar_h}" '
            f'fill="{p["text"]}" opacity="{opacity}"/>'
        )
        x += bar_w + 3 + (byte % 2)
        index += 1
    return rects


# ------------------------------------------------------------------ cards


def build_header(p: dict[str, str], locale: str, config: dict[str, Any], profile: dict[str, Any]) -> str:
    """Wide monochrome header with name, full name, tagline, and handle."""
    width, height = CARD_WIDTH, 240
    t = TEXT[locale]
    display = str(config.get("display_name") or profile.get("login") or "").upper()
    full_name = str(config.get("full_name") or "").upper()
    username = str(config.get("username") or profile.get("login") or "")
    handle = f"@{username}"
    site = f"github.com/{username}".upper()
    joined_year = profile.get("joined_year")

    body: list[str] = [
        f'  <rect x="0" y="0" width="{width}" height="{height}" fill="{p["background"]}"/>',
        f'  <rect x="0" y="0" width="8" height="{height}" fill="{p["text"]}"/>',
        f'  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" fill="none" stroke="{p["border"]}" stroke-width="1"/>',
        _t(36, 34, t["header_meta_left"], size=10, fill=p["faint"], weight=600, spacing=2.5),
        _t(964, 34, site, size=10, fill=p["muted"], spacing=2, anchor="end"),
        _rule(36, 964, 50, p),
        # Ghost outline behind the name for a subtle stencil offset.
        _t(42, 135, display, size=86, fill="none", weight=800, spacing=6, extra=f'stroke="{p["border"]}" stroke-width="1.5"'),
        _t(36, 129, display, size=86, fill=p["text"], weight=800, spacing=6),
        _t(40, 158, full_name, size=15, fill=p["muted"], weight=600, spacing=3),
        _rule(36, 964, 174, p),
    ]

    # Barcode strip on the right side of the name.
    body += _barcode(640, 76, 324, 58, username, p)

    if locale == "ru":
        tagline = str(config.get("tagline_ru") or "")
        prefix, suffix = tagline, t["header_suffix"]
    else:
        tagline = str(config.get("brand") or "").upper()
        prefix, suffix = tagline, t["header_suffix"]

    prefix_size, prefix_spacing = 14, 1.5
    body.append(_t(40, 204, prefix, size=prefix_size, fill=p["text"], weight=700, spacing=prefix_spacing))
    suffix_x = 40 + _mono_w(prefix, prefix_size, prefix_spacing) + 10
    if suffix_x < 700:
        body.append(_t(round(suffix_x, 1), 204, suffix, size=11, fill=p["muted"], spacing=1.2))

    since_text = t["header_since"].format(year=joined_year) if joined_year else ""
    body.append(_t(40, 228, since_text, size=10, fill=p["faint"], spacing=2))
    body.append(_t(964, 228, handle, size=11, fill=p["muted"], spacing=1.5, anchor="end"))

    title = f"{config.get('display_name', username)} — {config.get('brand', '')} — GitHub profile header"
    if locale == "ru":
        title = f"{config.get('display_name', username)} — профиль GitHub"
    desc = "Monochrome header with the display name, full name, tagline, and GitHub handle."
    return _wrap(width, height, title, desc, body)


def build_stats_card(p: dict[str, str], locale: str, stats: dict[str, Any]) -> str:
    """Six metric tiles: repositories, commits, stars, followers, contributions, LOC."""
    t = TEXT[locale]
    metrics = stats.get("metrics") or {}
    data_through = metrics.get("latest_activity") or "—"
    width = CARD_WIDTH
    footer_y = 302
    height = 326

    tiles = [
        (t["m_repos"], _fmt(metrics.get("public_repositories"), locale)),
        (t["m_commits"], _fmt(metrics.get("commits"), locale)),
        (t["m_stars"], _fmt(metrics.get("stars"), locale)),
        (t["m_followers"], _fmt(metrics.get("followers"), locale)),
        (t["m_contribs"], _fmt(metrics.get("contributions"), locale)),
        (t["m_loc"], _fmt(metrics.get("lines_of_code"), locale)),
    ]

    body = _card_frame(p, width, height)
    body += _card_header(p, t["stats_title"], t["data_through"].format(date=data_through))

    tile_w, tile_h, gap_x, gap_y = 300, 84, 14, 14
    x0, y0 = 36, 76
    for index, (label, value) in enumerate(tiles):
        col, row = index % 3, index // 3
        x = x0 + col * (tile_w + gap_x)
        y = y0 + row * (tile_h + gap_y)
        body.append(
            f'  <rect x="{x}" y="{y}" width="{tile_w}" height="{tile_h}" fill="{p["panel"]}" '
            f'stroke="{p["border"]}" stroke-width="1"/>'
        )
        body.append(_t(x + 14, y + 22, f"{index + 1:02d}", size=10, fill=p["faint"], spacing=1))
        body.append(_t(x + 36, y + 22, label, size=10, fill=p["muted"], spacing=1.2))
        value_size = 30 if len(value) <= 9 else 23
        body.append(_t(x + 14, y + 64, value, size=value_size, fill=p["text"], weight=800))

    updated = metrics.get("repos_updated_recently")
    footer = t["stats_footer"].format(
        updated="—" if updated is None else _fmt(updated, locale),
        window=metrics.get("activity_window_days", 30),
    )
    body.append(_t(36, footer_y, footer, size=10, fill=p["faint"], spacing=1.0))

    title = "GitHub statistics" if locale == "en" else "Статистика GitHub"
    desc = (
        "Public repositories, commits authored by the user, stars, followers, "
        "contributions in the last year, and lines of code in source files."
    )
    return _wrap(width, height, title, desc, body)


def build_languages_card(p: dict[str, str], locale: str, stats: dict[str, Any]) -> str:
    """Ranked language bars measured by bytes in public repositories."""
    t = TEXT[locale]
    data = stats.get("languages") or {}
    entries = data.get("languages") or []
    total_bytes = data.get("total_bytes") or 0
    width = CARD_WIDTH
    row_h = 38
    top = 78
    rows = max(1, len(entries))
    footer_y = top + rows * row_h + 14
    height = footer_y + 26

    body = _card_frame(p, width, height)
    body += _card_header(p, t["languages_title"], t["languages_right"])

    track_x, track_w, track_h = 216, 700, 8
    for index, entry in enumerate(entries):
        y = top + index * row_h
        name = _clip(entry.get("name", ""), 22)
        percent = _fmt_percent(entry.get("percent"), locale)
        repos_text = t["repos_short"].format(n=entry.get("repos", 0))
        body.append(_t(36, y + 15, name, size=13, fill=p["text"], weight=700))
        body.append(
            f'  <text x="964" y="{y + 15}" font-size="11" text-anchor="end" fill="{p["muted"]}">'
            f'<tspan fill="{p["text"]}" font-weight="700">{escape(percent)}</tspan>'
            f'<tspan> · {escape(repos_text)}</tspan></text>'
        )
        body.append(
            f'  <rect x="{track_x}" y="{y + 24}" width="{track_w}" height="{track_h}" fill="{p["grid"]}"/>'
        )
        try:
            share = max(0.0, min(100.0, float(entry.get("percent") or 0)))
        except (TypeError, ValueError):
            share = 0.0
        bar_width = max(3, round(track_w * share / 100.0))
        opacity = max(0.4, 1.0 - index * 0.08)
        body.append(
            f'  <rect x="{track_x}" y="{y + 24}" width="{bar_width}" height="{track_h}" '
            f'fill="{p["text"]}" opacity="{opacity:.2f}"/>'
        )

    if not entries:
        body.append(_t(36, top + 20, t["no_languages"], size=12, fill=p["muted"]))

    footer = t["languages_footer"].format(
        bytes=_fmt(total_bytes, locale),
        count=data.get("total_languages", 0),
    )
    body.append(_t(36, footer_y, footer, size=10, fill=p["faint"], spacing=1.0))

    title = "Programming languages" if locale == "en" else "Языки программирования"
    desc = "Share of programming languages by bytes across public repositories."
    return _wrap(width, height, title, desc, body)


def build_activity_card(p: dict[str, str], locale: str, stats: dict[str, Any]) -> str:
    """Contribution heatmap, streak summary, and latest public commits."""
    t = TEXT[locale]
    activity = stats.get("activity") or {}
    calendar = activity.get("contributions")
    latest = activity.get("latest_commits") or []
    metrics = stats.get("metrics") or {}
    width = CARD_WIDTH

    heat_x, heat_top = 130, 104
    cell, step = 11, 14
    heat_width = 53 * step - 3
    heat_height = 7 * step - 3
    rows = max(1, len(latest))
    commit_start = 340
    if latest:
        last_baseline = commit_start + (rows - 1) * 29
    else:
        last_baseline = commit_start
    height = last_baseline + 34

    body = _card_frame(p, width, height)
    body += _card_header(p, t["activity_title"], t["activity_right"])

    days = (calendar or {}).get("days") or []
    day_map: dict[date, dict[str, Any]] = {}
    for item in days:
        try:
            day_map[date.fromisoformat(str(item.get("date")))] = item
        except (TypeError, ValueError):
            continue

    if day_map:
        first_day = min(day_map)
        last_day = max(day_map)
        first_sunday = first_day - timedelta(days=(first_day.weekday() + 1) % 7)
        last_sunday = last_day - timedelta(days=(last_day.weekday() + 1) % 7)
        weeks = min(53, ((last_sunday - first_sunday).days // 7) + 1)

        previous_month: int | None = None
        for col in range(weeks):
            column_start = first_sunday + timedelta(days=col * 7)
            candidate: date | None = None
            for offset in range(7):
                probe = column_start + timedelta(days=offset)
                if probe in day_map:
                    candidate = probe
                    break
            if candidate is None:
                continue
            label_x = heat_x + col * step
            if candidate.month != previous_month and (col == 0 or label_x + 30 <= 964):
                body.append(_t(label_x, heat_top - 12, t["months"][candidate.month - 1], size=9, fill=p["faint"], spacing=1))
                previous_month = candidate.month

        for day_value, info in sorted(day_map.items()):
            col = (day_value - first_sunday).days // 7
            row = (day_value.weekday() + 1) % 7
            if col >= weeks:
                continue
            x = heat_x + col * step
            y = heat_top + row * step
            try:
                level = int(info.get("level") or 0)
            except (TypeError, ValueError):
                level = 0
            count = info.get("count")
            if isinstance(count, int) and count > 0 and level == 0:
                level = 1
            level = max(0, min(4, level))
            body.append(
                f'  <rect x="{x}" y="{y}" width="{cell}" height="{cell}" fill="{p[f"level{level}"]}"/>'
            )

        for row, label in ((1, t["days"][0]), (3, t["days"][1]), (5, t["days"][2])):
            body.append(_t(heat_x - 12, heat_top + row * step + 9, label, size=9, fill=p["faint"], anchor="end", spacing=1))
    else:
        body.append(
            f'  <rect x="{heat_x}" y="{heat_top}" width="{heat_width}" height="{heat_height}" '
            f'fill="{p["panel"]}" stroke="{p["border"]}" stroke-width="1" stroke-dasharray="4 4"/>'
        )
        body.append(
            _t(heat_x + heat_width / 2, heat_top + 52, t["calendar_unavailable"], size=11, fill=p["muted"], anchor="middle", spacing=1.5)
        )

    body.append(_rule(36, 964, 216, p))

    summary = calendar or {}
    cards = [
        (_fmt(summary.get("total"), locale), t["c_contribs"]),
        (_fmt(summary.get("active_days"), locale), t["c_active"]),
        (_fmt(summary.get("longest_streak"), locale), t["c_longest"]),
        (_fmt(summary.get("current_streak"), locale), t["c_current"]),
    ]
    for index, (value, label) in enumerate(cards):
        x = 36 + index * 232
        body.append(_t(x, 250, value, size=26, fill=p["text"], weight=800))
        body.append(_t(x, 269, label, size=10, fill=p["muted"], spacing=1.2))

    body.append(_rule(36, 964, 286, p))

    body.append(_t(36, 312, t["latest_title"], size=11, fill=p["muted"], weight=600, spacing=2))
    repo_count = metrics.get("repos_total")
    right_text = t["latest_right"].format(n="—" if repo_count is None else repo_count)
    body.append(_t(964, 312, right_text, size=10, fill=p["faint"], spacing=1.2, anchor="end"))

    if latest:
        for index, commit in enumerate(latest):
            y = commit_start + index * 29
            repo = _clip(commit.get("repo", ""), 19)
            message = _clip(commit.get("message", ""), 62)
            body.append(_t(36, y, repo, size=12, fill=p["text"], weight=700))
            body.append(_t(212, y, message, size=12, fill=p["muted"]))
            body.append(_t(964, y, commit.get("date", ""), size=11, fill=p["faint"], anchor="end", spacing=0.5))
    else:
        body.append(_t(36, commit_start, t["no_commits"], size=12, fill=p["muted"]))

    title = "GitHub activity" if locale == "en" else "Активность на GitHub"
    desc = "Contribution calendar for the last 12 months and the latest public commits."
    return _wrap(width, height, title, desc, body)


# ------------------------------------------------------------------ facade


def resolve_palettes(config: dict[str, Any]) -> dict[str, dict[str, str]]:
    """Merge user palette overrides from config with the built-in palettes."""
    overrides = ((config.get("theme") or {}).get("palette")) or {}
    palettes: dict[str, dict[str, str]] = {}
    for mode in ("dark", "light"):
        palette = dict(DEFAULT_PALETTE[mode])
        custom = overrides.get(mode) or {}
        if isinstance(custom, dict):
            for key, value in custom.items():
                if key in palette and isinstance(value, str) and value:
                    palette[key] = value
        palettes[mode] = palette
    return palettes


def generate_assets(
    config: dict[str, Any],
    stats: dict[str, Any],
    *,
    locales: tuple[str, ...] = ("en", "ru"),
) -> dict[str, str]:
    """Build every SVG asset and return ``{relative_path: content}``.

    Each SVG is parsed with ElementTree before it is returned, so invalid XML
    fails the run instead of being committed.
    """
    palettes = resolve_palettes(config)
    profile = stats.get("profile") or {}
    username = str(config.get("username") or profile.get("login") or "")
    assets: dict[str, str] = {}

    def add(path: str, content: str) -> None:
        try:
            ET.fromstring(content)
        except ET.ParseError as error:
            raise ValueError(f"Generated invalid SVG for {path}: {error}") from error
        assets[path] = content

    for locale in locales:
        suffix = "" if locale == "en" else f"_{locale}"
        for mode in ("dark", "light"):
            add(f"assets/header{suffix}{'' if mode == 'dark' else '_light'}.svg", build_header(palettes[mode], locale, config, profile))
            add(f"assets/{mode}_stats{suffix}.svg", build_stats_card(palettes[mode], locale, stats))
            add(f"assets/{mode}_languages{suffix}.svg", build_languages_card(palettes[mode], locale, stats))
            add(f"assets/{mode}_activity{suffix}.svg", build_activity_card(palettes[mode], locale, stats))

    return assets
