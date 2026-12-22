"""Collect real GitHub statistics for the profile README.

Data sources:
- REST: profile, owned repositories, commits authored by the user, languages
- GraphQL: contribution calendar (with a public HTML fallback)
- codeload archives: lines of code in source files, cached per repository

Nothing in this module invents numbers. When a value cannot be measured the
metric is returned as ``None`` and the SVG cards show an em dash.
"""

from __future__ import annotations

import io
import logging
import os
import re
import tarfile
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from typing import Any

from .github_api import (
    AuthenticationError,
    GitHubClient,
    GitHubError,
    RateLimitError,
)
from .language_analysis import analyze_languages
from .util import read_json, write_json_if_changed

_LOG = logging.getLogger("profile.stats")

CODELOAD_URL = "https://codeload.github.com/{full_name}/tar.gz/refs/heads/{branch}"
CONTRIBUTIONS_PAGE = "https://github.com/users/{login}/contributions"
ATOM_URL = "https://github.com/{full_name}/commits/{branch}.atom"
ATOM_NS = {"atom": "http://www.w3.org/2005/Atom"}

SOURCE_EXTENSIONS = {
    ".c", ".cc", ".cpp", ".cs", ".cshtml", ".css", ".cxx", ".go", ".h", ".hpp",
    ".htm", ".html", ".java", ".js", ".jsx", ".kt", ".kts", ".less", ".mjs",
    ".php", ".ps1", ".py", ".razor", ".rb", ".rs", ".sass", ".scss", ".sh",
    ".sql", ".svelte", ".swift", ".ts", ".tsx", ".vue", ".xaml", ".bash",
}
SKIP_DIRECTORIES = {
    "node_modules", "vendor", "dist", "build", "out", "coverage", ".next",
    ".git", "__pycache__", ".venv", "venv", "target", "obj", "bin",
    "bower_components", ".turbo", ".cache",
}
MAX_MEMBERS_PER_ARCHIVE = 20_000

CONTRIBUTIONS_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            contributionLevel
          }
        }
      }
    }
  }
}
"""

_LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}
_TOOLTIP_RE = re.compile(r'<tool-tip\b[^>]*\bfor="([^"]+)"[^>]*>([^<]+)</tool-tip>')
_TD_RE = re.compile(r"<td\b[^>]*>")
_ATTR_RE = re.compile(r'([a-zA-Z-]+)="([^"]*)"')


# --------------------------------------------------------------------- helpers


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _normalize_website(value: str | None) -> str | None:
    if not value:
        return None
    website = value.strip()
    if not website:
        return None
    if not website.startswith(("http://", "https://")):
        website = f"https://{website}"
    return website


def _last_page(link_header: str) -> int | None:
    if not link_header:
        return None
    for part in link_header.split(","):
        if 'rel="last"' in part:
            match = re.search(r"[?&]page=(\d+)", part)
            if match:
                return int(match.group(1))
    return None


def _truncate(text: str, limit: int) -> str:
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 1)].rstrip() + "…"


# ---------------------------------------------------------------- REST sources


def fetch_profile(client: GitHubClient, login: str) -> dict[str, Any]:
    """Fetch the public user profile."""
    user, _ = client.get_json(f"/users/{login}")
    if not isinstance(user, dict) or not user.get("login"):
        raise GitHubError(f"GitHub user {login!r} was not found or is not public.")
    joined = _parse_iso(user.get("created_at"))
    profile = {
        "login": user.get("login"),
        "name": user.get("name") or user.get("login"),
        "url": user.get("html_url"),
        "location": user.get("location"),
        "website": _normalize_website(user.get("blog")),
        "joined": joined.strftime("%Y-%m-%d") if joined else None,
        "joined_year": joined.year if joined else None,
        "followers": int(user.get("followers") or 0),
        "following": int(user.get("following") or 0),
        "public_repositories": int(user.get("public_repos") or 0),
    }
    _LOG.info("Profile: %s (@%s), %s public repositories", profile["name"], profile["login"], profile["public_repositories"])
    return profile


def fetch_repositories(client: GitHubClient, login: str, excluded: set[str]) -> list[dict[str, Any]]:
    """Return owned, non-fork repositories sorted by last push."""
    repositories: list[dict[str, Any]] = []
    for raw in client.paginate(f"/users/{login}/repos", {"type": "owner", "sort": "updated"}):
        if not isinstance(raw, dict) or raw.get("fork"):
            continue
        name = str(raw.get("name") or "")
        full_name = str(raw.get("full_name") or "")
        if name.lower() in excluded or full_name.lower() in excluded:
            continue
        repositories.append(
            {
                "name": name,
                "full_name": full_name,
                "html_url": raw.get("html_url") or f"https://github.com/{full_name}",
                "description": raw.get("description"),
                "language": raw.get("language"),
                "stars": int(raw.get("stargazers_count") or 0),
                "forks": int(raw.get("forks_count") or 0),
                "size": int(raw.get("size") or 0),
                "pushed_at": raw.get("pushed_at") or "",
                "default_branch": raw.get("default_branch") or "main",
                "archived": bool(raw.get("archived")),
            }
        )
    repositories.sort(key=lambda item: item["pushed_at"], reverse=True)
    _LOG.info("Repositories measured: %d (excluding %s)", len(repositories), ", ".join(sorted(excluded)) or "none")
    return repositories


def _count_commits_per_repo(client: GitHubClient, login: str, repositories: list[dict[str, Any]]) -> tuple[int, bool]:
    """Fallback commit counter using one commits request per repository."""
    total = 0
    complete = True
    for repo in repositories:
        try:
            data, headers = client.get_json(
                f"/repos/{repo['full_name']}/commits",
                {"author": login, "per_page": 1},
                allow_404=True,
            )
        except RateLimitError as error:
            _LOG.warning("Commit counting stopped early: %s", error)
            return total, False
        except GitHubError as error:
            _LOG.warning("Skipping commits for %s: %s", repo["full_name"], error)
            complete = False
            continue
        if isinstance(data, list) and data:
            total += _last_page(headers.get("link", "")) or len(data)
    return total, complete


def fetch_commit_total(client: GitHubClient, login: str, repositories: list[dict[str, Any]]) -> tuple[int | None, bool]:
    """Total public commits authored by the user, via the commit search API.

    Falls back to per-repository counting when the search API is unavailable.
    """
    try:
        data, _ = client.get_json("/search/commits", {"q": f"author:{login}", "per_page": 1})
        if isinstance(data, dict) and isinstance(data.get("total_count"), int):
            return int(data["total_count"]), True
        _LOG.warning("Commit search returned an unexpected response; falling back to per-repository counting.")
    except GitHubError as error:
        _LOG.warning("Commit search failed (%s); falling back to per-repository counting.", error)
    total, complete = _count_commits_per_repo(client, login, repositories)
    return (total if complete or total else None), complete


def fetch_latest_commits(client: GitHubClient, login: str, repositories: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Read the latest commits authored by the user from public Atom feeds.

    Atom feeds do not use the REST API quota, so this stays cheap and works
    without a token.
    """
    latest: list[dict[str, Any]] = []
    wanted = login.lower()
    for repo in repositories:
        url = ATOM_URL.format(full_name=repo["full_name"], branch=repo["default_branch"])
        try:
            feed_text = client.get_text(url, accept="application/atom+xml")
        except GitHubError as error:
            _LOG.debug("No Atom feed for %s: %s", repo["full_name"], error)
            continue
        try:
            root = ET.fromstring(feed_text)
        except ET.ParseError:
            _LOG.warning("Could not parse the Atom feed for %s.", repo["full_name"])
            continue
        found = 0
        for entry in root.findall("atom:entry", ATOM_NS):
            author = entry.find("atom:author/atom:name", ATOM_NS)
            if author is None or (author.text or "").strip().lower() != wanted:
                continue
            title = entry.find("atom:title", ATOM_NS)
            updated = entry.find("atom:updated", ATOM_NS)
            link = entry.find("atom:link", ATOM_NS)
            entry_id = entry.find("atom:id", ATOM_NS)
            sha = ""
            match = re.search(r"Commit/([0-9a-f]{40})", (entry_id.text or "") if entry_id is not None else "")
            if match:
                sha = match.group(1)[:7]
            latest.append(
                {
                    "repo": repo["name"],
                    "full_name": repo["full_name"],
                    "sha": sha,
                    "message": _truncate(" ".join((title.text or "").split()) if title is not None else "", 90),
                    "date": ((updated.text or "")[:10]) if updated is not None else "",
                    "url": link.get("href") if link is not None and link.get("href") else repo["html_url"],
                }
            )
            found += 1
            if found >= 3:
                break
    return latest


def fetch_languages(
    client: GitHubClient,
    repositories: list[dict[str, Any]],
    cache: dict[str, Any],
    cache_path: Any,
    *,
    force: bool = False,
) -> tuple[dict[str, dict[str, int]], bool]:
    """Fetch byte counts per language, caching results by repository push time."""
    cache_languages = cache.setdefault("languages", {})
    if not isinstance(cache_languages, dict):
        cache_languages = {}
        cache["languages"] = cache_languages

    result: dict[str, dict[str, int]] = {}
    complete = True
    rate_limited = False
    current: set[str] = set()

    for repo in repositories:
        full_name = repo["full_name"]
        pushed_at = repo.get("pushed_at") or ""
        current.add(full_name)
        entry = cache_languages.get(full_name)
        cached = entry if not force and isinstance(entry, dict) and entry.get("pushed_at") == pushed_at and isinstance(entry.get("data"), dict) else None

        if cached is not None:
            if cached["data"]:
                result[repo["name"]] = {str(key): int(value) for key, value in cached["data"].items() if isinstance(value, (int, float))}
            continue
        if rate_limited:
            complete = False
            if isinstance(entry, dict) and isinstance(entry.get("data"), dict) and entry["data"]:
                result[repo["name"]] = {str(key): int(value) for key, value in entry["data"].items() if isinstance(value, (int, float))}
            continue

        try:
            data, _ = client.get_json(f"/repos/{full_name}/languages", allow_404=True)
        except RateLimitError as error:
            _LOG.warning("Language collection hit the rate limit: %s", error)
            rate_limited = True
            complete = False
            if isinstance(entry, dict) and isinstance(entry.get("data"), dict) and entry["data"]:
                result[repo["name"]] = {str(key): int(value) for key, value in entry["data"].items() if isinstance(value, (int, float))}
            continue
        except GitHubError as error:
            _LOG.warning("Skipping languages for %s: %s", full_name, error)
            complete = False
            if isinstance(entry, dict) and isinstance(entry.get("data"), dict) and entry["data"]:
                result[repo["name"]] = {str(key): int(value) for key, value in entry["data"].items() if isinstance(value, (int, float))}
            continue

        clean = {str(key): int(value) for key, value in data.items() if isinstance(value, (int, float))} if isinstance(data, dict) else {}
        cache_languages[full_name] = {"pushed_at": pushed_at, "data": clean}
        if clean:
            result[repo["name"]] = clean

    for full_name in list(cache_languages):
        if full_name not in current:
            del cache_languages[full_name]

    write_json_if_changed(cache_path, cache)
    if not complete:
        _LOG.warning("Language statistics are partial: at least one repository could not be queried.")
    return result, complete


# ----------------------------------------------------------- Lines of code


def _is_source_file(filename: str) -> bool:
    lower = filename.lower()
    if lower.endswith((".min.js", ".min.css", ".min.mjs")):
        return False
    return os.path.splitext(lower)[1] in SOURCE_EXTENSIONS


def count_source_lines(raw: bytes, settings: dict[str, Any]) -> tuple[int, int]:
    """Count non-empty lines in recognized source files inside a tar.gz archive.

    Returns ``(lines, files)``. Generated folders, hidden files, lock files,
    binaries, and oversized files are ignored.
    """
    max_file_bytes = int(settings.get("max_file_bytes", 2_000_000))
    max_extracted = int(settings.get("max_extracted_bytes", 150_000_000))
    lines = 0
    files = 0
    extracted = 0
    scanned = 0

    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for member in archive:
            scanned += 1
            if scanned > MAX_MEMBERS_PER_ARCHIVE or extracted > max_extracted:
                _LOG.warning("Archive limits reached; remaining files were skipped.")
                break
            if not member.isfile():
                continue
            parts = [part for part in member.name.split("/")[1:] if part]
            if not parts:
                continue
            if any(part in SKIP_DIRECTORIES or part.startswith(".") for part in parts[:-1]):
                continue
            filename = parts[-1]
            if filename.startswith(".") or not _is_source_file(filename):
                continue
            if member.size <= 0 or member.size > max_file_bytes:
                continue
            extracted += member.size
            handle = archive.extractfile(member)
            if handle is None:
                continue
            data = handle.read()
            if b"\x00" in data[:4096]:
                continue
            text = data.decode("utf-8", errors="replace")
            lines += sum(1 for line in text.splitlines() if line.strip())
            files += 1
    return lines, files


def compute_loc(
    client: GitHubClient,
    repositories: list[dict[str, Any]],
    cache: dict[str, Any],
    cache_path: Any,
    settings: dict[str, Any],
    *,
    force: bool = False,
) -> dict[str, Any]:
    """Measure lines of code per repository, reusing cached values when possible."""
    max_archive = int(settings.get("max_archive_bytes", 60 * 1024 * 1024))
    cache_repos = cache.setdefault("repos", {})
    if not isinstance(cache_repos, dict):
        cache_repos = {}
        cache["repos"] = cache_repos

    total = 0
    files_total = 0
    measured = 0
    cached_count = 0
    downloaded = 0
    complete = True
    current: set[str] = set()

    for repo in repositories:
        full_name = repo["full_name"]
        current.add(full_name)
        entry = cache_repos.get(full_name)
        pushed_at = repo.get("pushed_at") or ""

        if (
            not force
            and isinstance(entry, dict)
            and entry.get("pushed_at") == pushed_at
            and isinstance(entry.get("loc"), int)
        ):
            total += entry["loc"]
            files_total += int(entry.get("files") or 0)
            measured += 1
            cached_count += 1
            continue

        url = CODELOAD_URL.format(full_name=full_name, branch=repo["default_branch"])
        raw = client.download(url, max_bytes=max_archive)
        if raw is None:
            complete = False
            if isinstance(entry, dict) and isinstance(entry.get("loc"), int):
                _LOG.warning("Using cached LOC for %s because the archive is unavailable.", full_name)
                total += entry["loc"]
                files_total += int(entry.get("files") or 0)
                measured += 1
                cached_count += 1
            else:
                _LOG.warning("LOC unavailable for %s.", full_name)
            continue

        try:
            loc, files = count_source_lines(raw, settings)
        except (tarfile.TarError, OSError, EOFError, ValueError) as error:
            complete = False
            _LOG.warning("Could not read archive for %s: %s", full_name, error)
            if isinstance(entry, dict) and isinstance(entry.get("loc"), int):
                total += entry["loc"]
                files_total += int(entry.get("files") or 0)
                measured += 1
                cached_count += 1
            continue

        cache_repos[full_name] = {"pushed_at": pushed_at, "loc": loc, "files": files}
        total += loc
        files_total += files
        measured += 1
        downloaded += 1
        _LOG.info("LOC %s: %s lines in %s files", full_name, f"{loc:,}", files)

    for full_name in list(cache_repos):
        if full_name not in current:
            del cache_repos[full_name]

    write_json_if_changed(cache_path, cache)
    if not complete:
        _LOG.warning("LOC total is partial: some repositories could not be measured.")

    return {
        "total": total if measured else None,
        "files": files_total if measured else None,
        "measured_repos": measured,
        "total_repos": len(repositories),
        "cached_repos": cached_count,
        "downloaded_repos": downloaded,
        "complete": complete and measured == len(repositories),
    }


# ------------------------------------------------------------- Contributions


def _scrape_contributions(client: GitHubClient, login: str) -> tuple[int | None, list[dict[str, Any]]]:
    """Read the public contributions page when GraphQL is not available."""
    html = client.get_text(CONTRIBUTIONS_PAGE.format(login=login))

    totals_by_id: dict[str, int] = {}
    for component_id, text in _TOOLTIP_RE.findall(html):
        match = re.search(r"(\d[\d,]*|No)\s+contributions?", text)
        if not match:
            continue
        token = match.group(1)
        totals_by_id[component_id] = 0 if token == "No" else int(token.replace(",", ""))

    days: list[dict[str, Any]] = []
    counts_known = True
    for tag in _TD_RE.findall(html):
        attrs = {key: value for key, value in _ATTR_RE.findall(tag)}
        day = attrs.get("data-date")
        level_raw = attrs.get("data-level")
        if not day or level_raw is None:
            continue
        try:
            level = max(0, min(4, int(level_raw)))
        except ValueError:
            continue
        component_id = attrs.get("id", "")
        count = totals_by_id.get(component_id)
        if count is None:
            counts_known = False
        days.append({"date": day, "level": level, "count": count})

    plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    match = re.search(r"([\d,]+)\s+contributions?\s+in the last year", plain)
    total: int | None = None
    if match:
        total = int(match.group(1).replace(",", ""))
    elif days and counts_known:
        total = sum(int(day["count"] or 0) for day in days)

    if total is None and not days:
        raise ValueError("No contribution data found on the public contributions page.")
    return total, days


def fetch_contributions(client: GitHubClient, login: str, now: datetime) -> dict[str, Any] | None:
    """Fetch the contribution calendar: GraphQL first, public HTML page second."""
    end = now.date()
    start = end - timedelta(days=364)
    start_iso = f"{start.isoformat()}T00:00:00Z"
    end_iso = f"{end.isoformat()}T23:59:59Z"

    if client.token:
        try:
            data = client.graphql(
                CONTRIBUTIONS_QUERY,
                {"login": login, "from": start_iso, "to": end_iso},
            )
            user = data.get("user") or {}
            collection = user.get("contributionsCollection") or {}
            calendar = collection.get("contributionCalendar") or {}
            days: list[dict[str, Any]] = []
            for week in calendar.get("weeks") or []:
                for day in (week or {}).get("contributionDays") or []:
                    if not day.get("date"):
                        continue
                    days.append(
                        {
                            "date": day["date"],
                            "count": int(day.get("contributionCount") or 0),
                            "level": _LEVEL_MAP.get(str(day.get("contributionLevel")), 0),
                        }
                    )
            if days:
                return {
                    "source": "graphql",
                    "from": start.isoformat(),
                    "to": end.isoformat(),
                    "total": int(calendar.get("totalContributions") or 0),
                    "days": days,
                }
            _LOG.warning("GraphQL returned an empty contribution calendar; using the public page.")
        except (AuthenticationError, GitHubError) as error:
            _LOG.warning("GraphQL contributions failed (%s); using the public contributions page.", error)
    else:
        _LOG.info("No token set; reading the public contributions page.")

    try:
        total, days = _scrape_contributions(client, login)
    except (GitHubError, ValueError) as error:
        _LOG.warning("Contribution calendar unavailable: %s", error)
        return None

    return {
        "source": "public_page",
        "from": start.isoformat(),
        "to": end.isoformat(),
        "total": total,
        "days": days,
    }


def summarize_calendar(calendar: dict[str, Any] | None) -> dict[str, Any] | None:
    """Compute contributions total, active days, streaks, and the best day."""
    if not calendar or not calendar.get("days"):
        return None

    parsed: list[tuple[date, dict[str, Any]]] = []
    for day in calendar["days"]:
        try:
            parsed.append((datetime.strptime(day["date"], "%Y-%m-%d").date(), day))
        except (KeyError, ValueError):
            continue
    if not parsed:
        return None
    parsed.sort(key=lambda item: item[0])

    def is_active(day: dict[str, Any]) -> bool:
        count = day.get("count")
        if isinstance(count, int):
            return count > 0
        return int(day.get("level") or 0) > 0

    active_days = sum(1 for _, day in parsed if is_active(day))

    longest = 0
    current_run = 0
    previous_date: date | None = None
    for current_date, day in parsed:
        if is_active(day) and previous_date is not None and (current_date - previous_date).days == 1 and current_run > 0:
            current_run += 1
        elif is_active(day) and previous_date is not None and (current_date - previous_date).days == 1 and current_run == 0:
            current_run = 1
        elif is_active(day):
            current_run = 1
        else:
            current_run = 0
        longest = max(longest, current_run)
        previous_date = current_date

    current_streak = 0
    for index in range(len(parsed) - 1, -1, -1):
        if index < len(parsed) - 1:
            gap = (parsed[index + 1][0] - parsed[index][0]).days
            if gap != 1:
                break
        if not is_active(parsed[index][1]):
            break
        current_streak += 1

    best_day = None
    best_count = 0
    for current_date, day in parsed:
        count = day.get("count")
        if isinstance(count, int) and count > best_count:
            best_count = count
            best_day = {"date": current_date.isoformat(), "count": count}

    total = calendar.get("total")
    if total is None:
        counts = [day.get("count") for _, day in parsed]
        total = sum(counts) if all(isinstance(value, int) for value in counts) else None

    return {
        "source": calendar.get("source"),
        "from": calendar.get("from"),
        "to": calendar.get("to"),
        "total": total,
        "active_days": active_days,
        "longest_streak": longest,
        "current_streak": current_streak,
        "best_day": best_day,
        "days": [day for _, day in parsed],
    }


# ------------------------------------------------------------------ Collector


def collect_statistics(
    client: GitHubClient,
    config: dict[str, Any],
    *,
    cache_path: Any,
    api_cache_path: Any = None,
    now: datetime | None = None,
    skip_loc: bool = False,
    refresh: bool = False,
) -> dict[str, Any]:
    """Collect every statistic needed by the SVG cards and the README."""
    now = now or datetime.now(timezone.utc)
    login = str(config["username"])
    settings = config.get("statistics") or {}
    excluded = {str(name).strip().lower() for name in settings.get("exclude_repos") or []}
    if api_cache_path is None:
        api_cache_path = cache_path.parent / "api_cache.json" if hasattr(cache_path, "parent") else cache_path

    user = fetch_profile(client, login)
    repositories = fetch_repositories(client, login, excluded)

    commits_total, commits_complete = fetch_commit_total(client, login, repositories)
    latest_commits = fetch_latest_commits(client, login, repositories)

    api_cache = read_json(api_cache_path, {"version": 1, "languages": {}})
    if not isinstance(api_cache, dict) or api_cache.get("version") != 1:
        api_cache = {"version": 1, "languages": {}}
    repo_languages, languages_complete = fetch_languages(client, repositories, api_cache, api_cache_path, force=refresh)
    language_stats = analyze_languages(repo_languages, top_n=int(settings.get("top_languages", 8)))

    loc_cache = read_json(cache_path, {"version": 1, "repos": {}})
    if not isinstance(loc_cache, dict) or loc_cache.get("version") != 1:
        loc_cache = {"version": 1, "repos": {}}

    if skip_loc:
        # Light mode: reuse cached LOC values for the current repositories.
        _LOG.info("Light mode: LOC is read from the local cache only.")
        cached_repos = loc_cache.get("repos") if isinstance(loc_cache.get("repos"), dict) else {}
        total = 0
        files_total = 0
        measured = 0
        for repo in repositories:
            entry = cached_repos.get(repo["full_name"])
            if (
                isinstance(entry, dict)
                and entry.get("pushed_at") == (repo.get("pushed_at") or "")
                and isinstance(entry.get("loc"), int)
            ):
                total += entry["loc"]
                files_total += int(entry.get("files") or 0)
                measured += 1
        loc = {
            "total": total if measured else None,
            "files": files_total if measured else None,
            "measured_repos": measured,
            "total_repos": len(repositories),
            "cached_repos": measured,
            "downloaded_repos": 0,
            "complete": measured == len(repositories),
        }
    else:
        loc = compute_loc(client, repositories, loc_cache, cache_path, settings.get("loc") or {}, force=refresh)

    calendar = fetch_contributions(client, login, now)
    contribution_summary = summarize_calendar(calendar)

    window_days = int(settings.get("activity_window_days", 30))
    cutoff = now - timedelta(days=window_days)
    updated_recently = 0
    for repo in repositories:
        pushed = _parse_iso(repo.get("pushed_at"))
        if pushed is not None and pushed >= cutoff:
            updated_recently += 1

    stars = sum(repo["stars"] for repo in repositories)
    latest_commits = sorted(
        latest_commits,
        key=lambda item: item.get("date") or "",
        reverse=True,
    )[: int(settings.get("activity_items", 6))]

    # Latest real data point (newest commit or push). Used instead of a run
    # timestamp so unchanged data never produces a commit.
    date_candidates = [commit["date"] for commit in latest_commits if commit.get("date")]
    date_candidates += [str(repo.get("pushed_at") or "")[:10] for repo in repositories if repo.get("pushed_at")]
    latest_activity = max(date_candidates) if date_candidates else None

    metrics = {
        "public_repositories": user["public_repositories"],
        "commits": commits_total,
        "commit_stats_complete": commits_complete,
        "stars": stars,
        "followers": user["followers"],
        "contributions": contribution_summary["total"] if contribution_summary else None,
        "lines_of_code": loc["total"],
        "files_counted": loc["files"],
        "repos_counted_for_loc": loc["measured_repos"],
        "repos_total": len(repositories),
        "repos_updated_recently": updated_recently,
        "activity_window_days": window_days,
        "languages_measured": language_stats["measured_repositories"],
        "language_stats_complete": languages_complete,
        "active_days": contribution_summary["active_days"] if contribution_summary else None,
        "latest_activity": latest_activity,
    }

    stats = {
        "profile": user,
        "metrics": metrics,
        "languages": language_stats,
        "activity": {
            "window_days": window_days,
            "latest_commits": latest_commits,
            "contributions": contribution_summary,
        },
        "loc": {
            "measured_repos": loc["measured_repos"],
            "total_repos": loc["total_repos"],
            "complete": loc["complete"],
        },
        "repositories": [
            {
                "name": repo["name"],
                "full_name": repo["full_name"],
                "html_url": repo["html_url"],
                "description": repo["description"],
                "language": repo["language"],
                "stars": repo["stars"],
                "forks": repo["forks"],
                "size": repo["size"],
                "pushed_at": repo["pushed_at"],
            }
            for repo in repositories
        ],
    }
    return stats
