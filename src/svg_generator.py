"""Generate graphics-first SVG dashboard cards in GitHub's native palettes.

Every card is plain, static SVG: no scripts, no external fonts, no animations.
Dark cards use GitHub Dark tokens; light cards use GitHub Light tokens. Labels
are trilingual (English, Russian, Persian) and short. Persian text is marked
with RTL direction; charts and numbers keep left-to-right order.
"""

from __future__ import annotations

import hashlib
import math
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from typing import Any
from xml.sax.saxutils import escape

FONT = (
    "'JetBrains Mono','IBM Plex Mono','DejaVu Sans Mono','Liberation Mono',Consolas,Menlo,"
    "'Vazirmatn',Tahoma,'Noto Sans Arabic','DejaVu Sans',monospace,sans-serif"
)
CARD_WIDTH = 1000

DEFAULT_PALETTE: dict[str, dict[str, str]] = {
    "dark": {
        "background": "#0D1117",
        "panel": "#161B22",
        "panel2": "#21262D",
        "border": "#30363D",
        "grid": "#21262D",
        "text": "#E6EDF3",
        "muted": "#9198A1",
        "faint": "#6E7681",
        "accent": "#2F81F7",
        "green": "#3FB950",
        "yellow": "#D29922",
        "red": "#F85149",
        "purple": "#A371F7",
        "level0": "#161B22",
        "level1": "#0E4429",
        "level2": "#006D32",
        "level3": "#26A641",
        "level4": "#39D353",
        "chart1": "#2F81F7",
        "chart2": "#3FB950",
        "chart3": "#A371F7",
        "chart4": "#D29922",
        "chart5": "#F85149",
        "chart6": "#9198A1",
        "chart7": "#6E7681",
        "chart8": "#484F58",
    },
    "light": {
        "background": "#FFFFFF",
        "panel": "#F6F8FA",
        "panel2": "#EAEEF2",
        "border": "#D0D7DE",
        "grid": "#EAEEF2",
        "text": "#1F2328",
        "muted": "#656D76",
        "faint": "#6E7781",
        "accent": "#0969DA",
        "green": "#1A7F37",
        "yellow": "#9A6700",
        "red": "#CF222E",
        "purple": "#8250DF",
        "level0": "#EBEDF0",
        "level1": "#9BE9A8",
        "level2": "#40C463",
        "level3": "#30A14E",
        "level4": "#216E39",
        "chart1": "#0969DA",
        "chart2": "#1A7F37",
        "chart3": "#8250DF",
        "chart4": "#9A6700",
        "chart5": "#CF222E",
        "chart6": "#656D76",
        "chart7": "#6E7781",
        "chart8": "#8C959F",
    },
}

CHART_KEYS = ("chart1", "chart2", "chart3", "chart4", "chart5", "chart6", "chart7", "chart8")

MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]

# Short trilingual labels: (English, Russian, Persian).
TRI: dict[str, tuple[str, str, str]] = {
    "header": ("PROFILE", "ПРОФИЛЬ", "نمایه"),
    "statistics": ("STATISTICS", "СТАТИСТИКА", "آمار"),
    "contributions": ("CONTRIBUTIONS", "ВКЛАД", "مشارکت‌ها"),
    "languages": ("LANGUAGES", "ЯЗЫКИ", "زبان‌ها"),
    "activity": ("ACTIVITY", "АКТИВНОСТЬ", "فعالیت"),
    "repositories": ("REPOSITORIES", "РЕПОЗИТОРИИ", "مخازن"),
    "featured": ("FEATURED", "ИЗБРАННОЕ", "برگزیده‌ها"),
    "metrics": ("METRICS", "МЕТРИКИ", "شاخص‌ها"),
    "commits": ("COMMITS", "КОММИТЫ", "کامیت‌ها"),
    "stars": ("STARS", "ЗВЁЗДЫ", "ستاره‌ها"),
    "forks": ("FORKS", "ФОРКИ", "انشعاب‌ها"),
    "followers": ("FOLLOWERS", "ПОДПИСЧИКИ", "دنبال‌کنندگان"),
    "loc": ("LINES OF CODE", "СТРОК КОДА", "خطوط کد"),
    "data": ("DATA", "ДАННЫЕ", "داده"),
    "total": ("TOTAL", "ИТОГО", "مجموع"),
    "bytes": ("BYTES", "БАЙТ", "بایت"),
    "less": ("LESS", "МЕНЬШЕ", "کمتر"),
    "more": ("MORE", "БОЛЬШЕ", "بیشتر"),
    "latest_commits": ("LATEST COMMITS", "ПОСЛЕДНИЕ КОММИТЫ", "آخرین کامیت‌ها"),
    "by_language": ("BY LANGUAGE", "ПО ЯЗЫКАМ", "بر اساس زبان"),
    "active_days": ("ACTIVE DAYS", "АКТИВНЫЕ ДНИ", "روزهای فعال"),
    "longest_streak": ("LONGEST STREAK", "ЛУЧШАЯ СЕРИЯ", "بهترین سری"),
    "current_streak": ("CURRENT STREAK", "ТЕКУЩАЯ СЕРИЯ", "سری فعلی"),
    "best_day": ("BEST DAY", "ЛУЧШИЙ ДЕНЬ", "بهترین روز"),
    "files_counted": ("FILES COUNTED", "ФАЙЛОВ", "فایل‌ها"),
    "avg_day": ("AVG / ACTIVE DAY", "СРЕДНЕЕ В ДЕНЬ", "میانگین"),
    "updated": ("UPDATED", "ОБНОВЛЕНО", "به‌روزرسانی"),
    "unavailable": ("UNAVAILABLE", "НЕДОСТУПНО", "در دسترس نیست"),
    "no_commits": ("NO PUBLIC COMMITS", "НЕТ КОММИТОВ", "کامیتی نیست"),
    "no_repos": ("NO REPOSITORIES", "НЕТ РЕПОЗИТОРИЕВ", "مخزنی نیست"),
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


def _fmt(value: Any) -> str:
    if value is None:
        return "—"
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return "—"


def _fmt_percent(value: Any) -> str:
    if value is None:
        return "—"
    try:
        return f"{float(value):.1f}%"
    except (TypeError, ValueError):
        return "—"


def _tri(key: str, **kwargs: Any) -> str:
    en, ru, fa = TRI[key]
    if kwargs:
        en, ru, fa = en.format(**kwargs), ru.format(**kwargs), fa.format(**kwargs)
    return f"{en} · {ru} · {fa}"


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
    extra: str = "",
) -> str:
    attrs = [f'x="{x}"', f'y="{y}"', f'font-size="{size}"', f'fill="{fill}"']
    if weight and weight != 400:
        attrs.append(f'font-weight="{weight}"')
    if anchor != "start":
        attrs.append(f'text-anchor="{anchor}"')
    if spacing is not None:
        attrs.append(f'letter-spacing="{spacing}"')
    if extra:
        attrs.append(extra)
    return f'  <text {" ".join(attrs)}>{escape(str(text))}</text>'


def _rtl(x: float, y: float, text: str, *, size: float, fill: str, weight: int = 400) -> str:
    """Persian label with right-to-left direction, anchored at the right edge ``x``."""
    return (
        f'  <text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
        f'text-anchor="start" direction="rtl" style="direction:rtl">{escape(str(text))}</text>'
    )


def _rule(x1: float, x2: float, y: float, p: dict[str, str], key: str = "border") -> str:
    return f'  <line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{p[key]}" stroke-width="1"/>'


def _rect(x: float, y: float, w: float, h: float, fill: str, stroke: str | None = None, extra: str = "") -> str:
    attrs = f'x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"'
    if stroke:
        attrs += f' stroke="{stroke}" stroke-width="1"'
    if extra:
        attrs += " " + extra
    return f"  <rect {attrs}/>"


def _wrap(width: int, height: int, title: str, desc: str, body: list[str]) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{_attr(title)}" '
        f'font-family="{FONT}">\n'
        f"  <title>{escape(title)}</title>\n"
        f"  <desc>{escape(desc)}</desc>\n"
        + "\n".join(body)
        + "\n</svg>\n"
    )


def _frame(p: dict[str, str], width: int, height: int) -> list[str]:
    return [
        _rect(0, 0, width, height, p["background"]),
        f'  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" fill="none" stroke="{p["border"]}" stroke-width="1"/>',
    ]


def _card_header(p: dict[str, str], key: str) -> list[str]:
    en, ru, fa = TRI[key]
    return [
        _t(36, 40, f"{en} / {ru}", size=14, fill=p["text"], weight=700, spacing=2.5),
        _rtl(964, 40, fa, size=13, fill=p["muted"]),
        _rule(36, 964, 56, p),
    ]


def _subhead(p: dict[str, str], key: str, y: float) -> list[str]:
    en, ru, fa = TRI[key]
    return [
        _t(36, y, f"{en} / {ru}", size=11, fill=p["muted"], weight=600, spacing=2),
        _rtl(964, y, fa, size=11, fill=p["faint"]),
    ]


def _tile(
    p: dict[str, str],
    x: float,
    y: float,
    w: float,
    h: float,
    index: int,
    label: str,
    value: str,
    *,
    label_size: float = 9,
    value_size: float = 30,
    sub: str | None = None,
    pad: float = 12,
) -> list[str]:
    parts = [
        _rect(x, y, w, h, p["panel"], p["border"]),
        _t(x + pad, y + 20, f"{index:02d}", size=9, fill=p["faint"], spacing=1),
        _t(x + pad + 22, y + 20, label, size=label_size, fill=p["muted"]),
        _t(x + pad, y + h - 18, value, size=value_size, fill=p["text"], weight=800),
    ]
    if sub:
        parts.append(_t(x + w - pad, y + h - 18, sub, size=10, fill=p["faint"], anchor="end"))
    return parts


def _star(cx: float, cy: float, outer: float, inner: float, fill: str) -> str:
    points: list[str] = []
    for i in range(10):
        radius = outer if i % 2 == 0 else inner
        angle = math.radians(-90 + i * 36)
        points.append(f"{cx + radius * math.cos(angle):.1f},{cy + radius * math.sin(angle):.1f}")
    return f'  <polygon points="{" ".join(points)}" fill="{fill}"/>'


def _barcode(x0: float, y0: float, width: float, height: float, seed: str, p: dict[str, str]) -> list[str]:
    """Deterministic barcode strip built from the username."""
    digest = hashlib.sha256(seed.encode("utf-8")).digest()
    rects: list[str] = []
    x = x0
    index = 0
    while x < x0 + width and index < 120:
        byte = digest[index % len(digest)] ^ digest[(index * 7 + 3) % len(digest)]
        bar_w = 2 + (byte % 3) * 2
        if x + bar_w > x0 + width:
            break
        opacity = "0.85" if index % 2 == 0 else "0.35"
        rects.append(_rect(x, y0, bar_w, height, p["faint"], extra=f'opacity="{opacity}"'))
        x += bar_w + 3 + (byte % 2)
        index += 1
    return rects


def _lang_colors(p: dict[str, str]) -> list[str]:
    return [p[key] for key in CHART_KEYS]


def _language_index(stats: dict[str, Any]) -> dict[str, int]:
    entries = ((stats.get("languages") or {}).get("languages")) or []
    return {str(entry.get("name")): index for index, entry in enumerate(entries)}


def _months_from_calendar(calendar: dict[str, Any] | None) -> list[tuple[int, int, int]]:
    """Group contribution counts by month: [(year, month, count), ...]."""
    if not calendar:
        return []
    buckets: dict[tuple[int, int], int] = {}
    for day in calendar.get("days") or []:
        try:
            parsed = date.fromisoformat(str(day.get("date")))
        except (TypeError, ValueError):
            continue
        count = day.get("count")
        if not isinstance(count, int):
            count = 1 if int(day.get("level") or 0) > 0 else 0
        key = (parsed.year, parsed.month)
        buckets[key] = buckets.get(key, 0) + count
    ordered = sorted(buckets.items())
    return [(year, month, total) for (year, month), total in ordered][-12:]


# --------------------------------------------------------------------- cards


def build_header(p: dict[str, str], config: dict[str, Any], profile: dict[str, Any]) -> str:
    """Minimal visual header: brand, display name, handle, barcode strip."""
    width, height = CARD_WIDTH, 150
    display = str(config.get("display_name") or profile.get("login") or "").upper()
    full_name = str(config.get("full_name") or "").upper()
    username = str(config.get("username") or profile.get("login") or "")
    brand = str(config.get("brand") or "").upper()
    brand_fa = str(config.get("brand_fa") or "")
    joined_year = profile.get("joined_year")

    body: list[str] = [_rect(0, 0, width, height, p["background"])]
    body.append(_rect(0, 0, 4, height, p["accent"]))
    body.append(
        f'  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" fill="none" stroke="{p["border"]}" stroke-width="1"/>'
    )
    body += [
        _t(36, 32, brand, size=10, fill=p["muted"], weight=700, spacing=2.5),
        _rtl(964, 33, brand_fa, size=12, fill=p["muted"]),
        _rule(36, 964, 46, p),
        _t(36, 112, display, size=62, fill=p["text"], weight=800, spacing=4),
        _t(38, 134, full_name, size=10, fill=p["faint"], spacing=2.2),
        _t(964, 112, f"@{username}", size=20, fill=p["muted"], weight=600, anchor="end", spacing=0.5),
        _t(964, 134, str(joined_year or ""), size=10, fill=p["faint"], anchor="end", spacing=1.5),
    ]
    body += _barcode(700, 96, 120, 16, username, p)
    return _wrap(width, height, f"{display} — GitHub profile header", "Minimal header with display name and GitHub handle.", body)


def build_stats_card(p: dict[str, str], stats: dict[str, Any]) -> str:
    """Six metric tiles: repositories, commits, stars, followers, contributions, LOC."""
    metrics = stats.get("metrics") or {}
    width, height = CARD_WIDTH, 292
    tiles = [
        (_tri("repositories"), _fmt(metrics.get("public_repositories"))),
        (_tri("commits"), _fmt(metrics.get("commits"))),
        (_tri("stars"), _fmt(metrics.get("stars"))),
        (_tri("followers"), _fmt(metrics.get("followers"))),
        (_tri("contributions"), _fmt(metrics.get("contributions"))),
        (_tri("loc"), _fmt(metrics.get("lines_of_code"))),
    ]

    body = _frame(p, width, height)
    body += _card_header(p, "statistics")

    tile_w, tile_h, gap_x, gap_y = 300, 86, 14, 14
    x0, y0 = 36, 72
    for index, (label, value) in enumerate(tiles):
        col, row = index % 3, index // 3
        x = x0 + col * (tile_w + gap_x)
        y = y0 + row * (tile_h + gap_y)
        value_size = 30 if len(value) <= 9 else 24
        body += _tile(p, x, y, tile_w, tile_h, index + 1, label, value, value_size=value_size)

    data_through = metrics.get("latest_activity") or "—"
    body.append(_t(36, 276, f"{TRI['data'][0]} · {TRI['data'][1]} · {data_through}", size=9, fill=p["faint"]))
    body.append(_rtl(964, 276, TRI["data"][2], size=9, fill=p["faint"]))

    return _wrap(
        width,
        height,
        "GitHub statistics",
        "Repositories, commits, stars, followers, contributions in the last year, and lines of code.",
        body,
    )


def build_contributions_card(p: dict[str, str], stats: dict[str, Any]) -> str:
    """Contribution heatmap with GitHub's native green levels and a legend."""
    activity = stats.get("activity") or {}
    calendar = activity.get("contributions")
    width, height = CARD_WIDTH, 266

    heat_x, heat_top = 132, 98
    cell, step = 11, 14
    weeks = 53
    heat_width = weeks * step - 3
    heat_height = 7 * step - 3

    body = _frame(p, width, height)
    body += _card_header(p, "contributions")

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
                body.append(_t(label_x, heat_top - 12, MONTHS[candidate.month - 1], size=9, fill=p["faint"], spacing=0.8))
                previous_month = candidate.month

        for day_value, info in sorted(day_map.items()):
            col = (day_value - first_sunday).days // 7
            row = (day_value.weekday() + 1) % 7
            if col >= weeks or col < 0:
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
            body.append(_rect(x, y, cell, cell, p[f"level{level}"]))
    else:
        body.append(
            _rect(
                heat_x,
                heat_top,
                heat_width,
                heat_height,
                p["panel"],
                p["border"],
                extra='stroke-dasharray="4 4"',
            )
        )
        body.append(_t(heat_x + heat_width / 2, heat_top + 52, _tri("unavailable"), size=10, fill=p["muted"], anchor="middle"))

    # Legend: LESS [][][][][] MORE
    legend_y = 222
    less = _tri("less")
    body.append(_t(36, legend_y + 9, less, size=9, fill=p["muted"]))
    cursor = 36 + _mono_w(less, 9) + 12
    for level in range(5):
        body.append(_rect(cursor + level * 15, legend_y, 11, 11, p[f"level{level}"]))
    cursor += 5 * 15 + 8
    body.append(_t(cursor, legend_y + 9, _tri("more"), size=9, fill=p["muted"]))

    summary = calendar or {}
    total = _fmt(summary.get("total"))
    start = summary.get("from") or (min(day_map).isoformat() if day_map else "—")
    end = summary.get("to") or (max(day_map).isoformat() if day_map else "—")
    body.append(_t(36, 250, f"{TRI['total'][0]} · {TRI['total'][1]} · {total} · {start} → {end}", size=9, fill=p["faint"]))
    body.append(_rtl(964, 250, TRI["total"][2], size=9, fill=p["faint"]))

    return _wrap(width, height, "GitHub contribution calendar", "Contribution heatmap for the last 12 months.", body)


def build_languages_card(p: dict[str, str], stats: dict[str, Any]) -> str:
    """Ranked language bars measured by bytes in public repositories."""
    data = stats.get("languages") or {}
    entries = data.get("languages") or []
    total_bytes = data.get("total_bytes") or 0
    colors = _lang_colors(p)
    width = CARD_WIDTH
    row_h = 36
    top = 76
    rows = max(1, len(entries))
    footer_y = top + rows * row_h + 6
    height = footer_y + 24

    body = _frame(p, width, height)
    body += _card_header(p, "languages")

    track_x, track_w, track_h = 190, 620, 7
    for index, entry in enumerate(entries):
        row_top = top + index * row_h
        name = _clip(entry.get("name", ""), 20)
        percent = _fmt_percent(entry.get("percent"))
        repo_count = entry.get("repos", 0)
        color = p["muted"] if name.lower() == "other" else colors[index % len(colors)]
        body.append(_rect(36, row_top + 2, 10, 10, color))
        body.append(_t(54, row_top + 12, name, size=13, fill=p["text"], weight=700))
        body.append(
            f'  <text x="964" y="{row_top + 12}" font-size="11" text-anchor="end" fill="{p["muted"]}">'
            f'<tspan fill="{p["text"]}" font-weight="700">{escape(percent)}</tspan>'
            f"<tspan> · {escape(str(repo_count))} REP</tspan></text>"
        )
        body.append(_rect(track_x, row_top + 20, track_w, track_h, p["panel"]))
        try:
            share = max(0.0, min(100.0, float(entry.get("percent") or 0)))
        except (TypeError, ValueError):
            share = 0.0
        bar_width = max(3, round(track_w * share / 100.0))
        if entries:
            body.append(_rect(track_x, row_top + 20, bar_width, track_h, color))

    if not entries:
        body.append(_t(36, top + 20, _tri("unavailable"), size=11, fill=p["muted"]))

    footer = (
        f"{TRI['total'][0]} · {TRI['total'][1]} · {_fmt(total_bytes)} {TRI['bytes'][0]} · {TRI['bytes'][1]} · "
        f"{data.get('total_languages', 0)} {TRI['languages'][0]} · {TRI['languages'][1]}"
    )
    body.append(_t(36, footer_y + 10, footer, size=9, fill=p["faint"]))
    body.append(
        _rtl(964, footer_y + 10, f"{TRI['total'][2]} · {TRI['bytes'][2]} · {TRI['languages'][2]}", size=9, fill=p["faint"])
    )

    return _wrap(width, height, "Programming languages", "Share of programming languages by bytes across public repositories.", body)


def build_activity_card(p: dict[str, str], stats: dict[str, Any]) -> str:
    """Monthly contribution bars and the latest public commits."""
    activity = stats.get("activity") or {}
    calendar = activity.get("contributions")
    latest = activity.get("latest_commits") or []
    width = CARD_WIDTH

    months = _months_from_calendar(calendar)
    baseline = 200 if months else 140
    chart_top = 84
    rule_y = baseline + 34
    list_title_y = rule_y + 24
    rows_start = list_title_y + 24
    if latest:
        last_baseline = rows_start + (len(latest) - 1) * 26
    else:
        last_baseline = rows_start
    height = last_baseline + 28

    body = _frame(p, width, height)
    body += _card_header(p, "activity")

    if months:
        max_count = max((count for _, _, count in months), default=0) or 1
        col_w = 928 / max(1, len(months))
        bar_w = 40
        chart_h = baseline - chart_top - 18
        for index, (year, month, count) in enumerate(months):
            col_x = 36 + index * col_w
            bar_x = col_x + (col_w - bar_w) / 2
            bar_h = round(chart_h * count / max_count) if count > 0 else 2
            bar_y = baseline - bar_h
            color = p["accent"] if count > 0 else p["panel2"]
            body.append(_rect(bar_x, bar_y, bar_w, bar_h, color))
            if count > 0:
                body.append(_t(round(col_x + col_w / 2, 1), bar_y - 6, _fmt(count), size=9, fill=p["muted"], anchor="middle"))
            body.append(_t(round(col_x + col_w / 2, 1), baseline + 16, MONTHS[month - 1], size=9, fill=p["faint"], anchor="middle", spacing=0.8))
            if index == 0 or (month == 1 and index > 0):
                body.append(_t(round(col_x + col_w / 2, 1), baseline + 28, str(year), size=8, fill=p["faint"], anchor="middle"))
        body.append(_rule(36, 964, baseline, p))
    else:
        body.append(_rect(36, chart_top, 928, 56, p["panel"], p["border"], extra='stroke-dasharray="4 4"'))
        body.append(_t(500, chart_top + 34, _tri("unavailable"), size=10, fill=p["muted"], anchor="middle"))

    body.append(_rule(36, 964, rule_y, p))
    body += _subhead(p, "latest_commits", list_title_y)

    if latest:
        for index, commit in enumerate(latest):
            y = rows_start + index * 26
            body.append(_t(36, y, _clip(commit.get("repo", ""), 22), size=12, fill=p["text"], weight=700))
            body.append(_t(220, y, commit.get("sha", ""), size=11, fill=p["faint"]))
            body.append(_t(964, y, commit.get("date", ""), size=11, fill=p["faint"], anchor="end"))
    else:
        body.append(_t(36, rows_start, _tri("no_commits"), size=11, fill=p["muted"]))

    return _wrap(width, height, "Contribution activity", "Contributions by month and the latest public commits.", body)


def build_repositories_card(p: dict[str, str], stats: dict[str, Any]) -> str:
    """Repository totals and repository count by primary language."""
    metrics = stats.get("metrics") or {}
    repositories = stats.get("repositories") or []
    colors = _lang_colors(p)
    lang_index = _language_index(stats)
    window = metrics.get("activity_window_days", 30)

    counts: dict[str, int] = {}
    for repo in repositories:
        language = repo.get("language")
        if language:
            counts[str(language)] = counts.get(str(language), 0) + 1
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:6]
    max_count = max((count for _, count in ranked), default=0) or 1

    width = CARD_WIDTH
    tile_w, tile_h, gap = 223, 84, 12
    tiles_y0 = 72
    rule_y = tiles_y0 + tile_h + 24
    list_title_y = rule_y + 22
    rows_start = list_title_y + 22
    rows = max(1, len(ranked))
    height = rows_start + (rows - 1) * 34 + 30 if ranked else rows_start + 34

    tiles = [
        (_tri("repositories"), _fmt(metrics.get("public_repositories"))),
        (_tri("stars"), _fmt(sum(int(repo.get("stars") or 0) for repo in repositories))),
        (_tri("forks"), _fmt(sum(int(repo.get("forks") or 0) for repo in repositories))),
        (f"{TRI['updated'][0]} {window}D · {TRI['updated'][1]} {window}Д · {TRI['updated'][2]}", _fmt(metrics.get("repos_updated_recently"))),
    ]

    body = _frame(p, width, height)
    body += _card_header(p, "repositories")
    for index, (label, value) in enumerate(tiles):
        x = 36 + index * (tile_w + gap)
        body += _tile(p, x, tiles_y0, tile_w, tile_h, index + 1, label, value, label_size=8.2, value_size=28, pad=10)

    body.append(_rule(36, 964, rule_y, p))
    body += _subhead(p, "by_language", list_title_y)

    if ranked:
        track_x, track_w, track_h = 190, 620, 7
        for index, (language, count) in enumerate(ranked):
            row_top = rows_start + index * 34
            color = colors[lang_index.get(language, len(colors) - 1) % len(colors)]
            body.append(_rect(36, row_top - 6, 10, 10, color))
            body.append(_t(54, row_top + 4, _clip(language, 20), size=12, fill=p["text"], weight=700))
            body.append(_t(964, row_top + 4, str(count), size=12, fill=p["text"], weight=700, anchor="end"))
            body.append(_rect(track_x, row_top + 12, track_w, track_h, p["panel"]))
            bar_width = max(3, round(track_w * count / max_count))
            body.append(_rect(track_x, row_top + 12, bar_width, track_h, color))
    else:
        body.append(_t(36, rows_start, _tri("no_repos"), size=11, fill=p["muted"]))

    return _wrap(width, height, "Repository statistics", "Repository totals and repositories grouped by primary language.", body)


def build_featured_card(p: dict[str, str], config: dict[str, Any], stats: dict[str, Any]) -> str:
    """Grid of repository cards with minimal labels and live star counts."""
    repositories = {str(repo.get("name")): repo for repo in stats.get("repositories") or []}
    colors = _lang_colors(p)
    lang_index = _language_index(stats)

    projects = list(config.get("featured_projects") or []) + list(config.get("additional_repositories") or [])
    width = CARD_WIDTH
    card_w, card_h = 456, 92
    gap_x, gap_y = 16, 14
    y0 = 76
    rows = max(1, (len(projects) + 1) // 2)
    height = y0 + rows * (card_h + gap_y) - gap_y + 24 if projects else 180

    body = _frame(p, width, height)
    body += _card_header(p, "featured")

    if not projects:
        body.append(_t(36, y0 + 24, _tri("no_repos"), size=11, fill=p["muted"]))
        return _wrap(width, height, "Featured repositories", "Featured repository cards.", body)

    for index, project in enumerate(projects):
        col, row = index % 2, index // 2
        cx = 36 + col * (card_w + gap_x)
        cy = y0 + row * (card_h + gap_y)
        name = str(project.get("name") or project.get("repo") or "")
        live = repositories.get(name) or {}
        language = str(live.get("language") or (project.get("stack") or [""])[0] or "")
        stars = int(live.get("stars") or 0)
        pushed = str(live.get("pushed_at") or "")[:10] or "—"
        stack = [str(item) for item in (project.get("stack") or []) if item]
        stack_text = _clip(" · ".join(stack), 68)

        body.append(_rect(cx, cy, card_w, card_h, p["panel"], p["border"]))
        body.append(_t(cx + 16, cy + 30, _clip(name, 26), size=16, fill=p["text"], weight=700))
        body.append(_star(cx + 412, cy + 25, 6, 2.6, p["yellow"]))
        body.append(_t(cx + 440, cy + 30, str(stars), size=12, fill=p["muted"], anchor="end"))
        color = colors[lang_index.get(language, len(colors) - 1) % len(colors)]
        body.append(f'  <circle cx="{cx + 21}" cy="{cy + 46}" r="4" fill="{color}"/>')
        body.append(_t(cx + 32, cy + 50, _clip(language or "—", 18), size=11, fill=p["muted"]))
        body.append(_t(cx + 440, cy + 50, pushed, size=10, fill=p["faint"], anchor="end"))
        if stack_text:
            body.append(_t(cx + 16, cy + 74, stack_text, size=10, fill=p["faint"]))

    return _wrap(width, height, "Featured repositories", "Repository cards with language, stars, last push date, and stack.", body)


def build_metrics_card(p: dict[str, str], stats: dict[str, Any]) -> str:
    """Coding metrics: active days, streaks, best day, file count, average per active day."""
    metrics = stats.get("metrics") or {}
    summary = (stats.get("activity") or {}).get("contributions") or {}
    best = summary.get("best_day") or {}
    contributions = metrics.get("contributions")
    active_days = metrics.get("active_days")
    average = None
    if isinstance(contributions, int) and isinstance(active_days, int) and active_days > 0:
        average = f"{contributions / active_days:.1f}"

    width, height = CARD_WIDTH, 292
    tiles = [
        (_tri("active_days"), _fmt(active_days), None),
        (_tri("longest_streak"), _fmt(summary.get("longest_streak")), None),
        (_tri("current_streak"), _fmt(summary.get("current_streak")), None),
        (_tri("best_day"), _fmt(best.get("count")), str(best.get("date")) if best.get("date") else None),
        (_tri("files_counted"), _fmt(metrics.get("files_counted")), None),
        (_tri("avg_day"), average if average is not None else "—", None),
    ]

    body = _frame(p, width, height)
    body += _card_header(p, "metrics")

    tile_w, tile_h, gap_x, gap_y = 300, 86, 14, 14
    x0, y0 = 36, 72
    for index, (label, value, sub) in enumerate(tiles):
        col, row = index % 3, index // 3
        x = x0 + col * (tile_w + gap_x)
        y = y0 + row * (tile_h + gap_y)
        value_size = 30 if len(value) <= 9 else 24
        body += _tile(p, x, y, tile_w, tile_h, index + 1, label, value, value_size=value_size, sub=sub)

    body.append(_t(36, 276, f"{TRI['data'][0]} · {TRI['data'][1]} · {metrics.get('latest_activity') or '—'}", size=9, fill=p["faint"]))
    body.append(_rtl(964, 276, TRI["data"][2], size=9, fill=p["faint"]))
    return _wrap(width, height, "Coding metrics", "Active days, streaks, best day, counted files, and average contributions per active day.", body)


# --------------------------------------------------------------------- facade


def resolve_palettes(config: dict[str, Any]) -> dict[str, dict[str, str]]:
    """Merge optional palette overrides from config with the GitHub palettes."""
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


def generate_assets(config: dict[str, Any], stats: dict[str, Any]) -> dict[str, str]:
    """Build every SVG asset and return ``{relative_path: content}``."""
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

    for mode in ("dark", "light"):
        p = palettes[mode]
        suffix = "" if mode == "dark" else "_light"
        add(f"assets/header{suffix}.svg", build_header(p, config, profile))
        add(f"assets/{mode}_stats.svg", build_stats_card(p, stats))
        add(f"assets/{mode}_contributions.svg", build_contributions_card(p, stats))
        add(f"assets/{mode}_languages.svg", build_languages_card(p, stats))
        add(f"assets/{mode}_activity.svg", build_activity_card(p, stats))
        add(f"assets/{mode}_repositories.svg", build_repositories_card(p, stats))
        add(f"assets/{mode}_featured.svg", build_featured_card(p, config, stats))
        add(f"assets/{mode}_metrics.svg", build_metrics_card(p, stats))

    return assets
