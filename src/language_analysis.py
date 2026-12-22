"""Aggregate programming language usage for the profile cards."""

from __future__ import annotations

from typing import Any


def analyze_languages(
    repo_languages: dict[str, dict[str, int]],
    *,
    top_n: int = 8,
) -> dict[str, Any]:
    """Merge GitHub ``/languages`` results into one ranked list.

    ``repo_languages`` maps a repository name to ``{language: bytes}`` as
    returned by the GitHub Languages API. Percentages are byte based, which is
    how GitHub measures language share.

    Returns a dictionary with:
    - ``total_bytes``: bytes across all measured repositories
    - ``measured_repositories``: number of repositories that returned languages
    - ``total_languages``: number of distinct languages found
    - ``languages``: up to ``top_n`` entries ``{name, bytes, percent, repos}``;
      the final entry is ``Other`` when more languages exist than ``top_n``
    """
    totals: dict[str, int] = {}
    repos_by_language: dict[str, set[str]] = {}
    for repo_name, languages in repo_languages.items():
        if not isinstance(languages, dict):
            continue
        for name, raw_bytes in languages.items():
            try:
                byte_count = int(raw_bytes)
            except (TypeError, ValueError):
                continue
            if byte_count <= 0:
                continue
            totals[name] = totals.get(name, 0) + byte_count
            repos_by_language.setdefault(name, set()).add(repo_name)

    total_bytes = sum(totals.values())
    ranked = sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    top_n = max(1, int(top_n))

    def percent(value: int) -> float:
        if total_bytes <= 0:
            return 0.0
        return round(value / total_bytes * 100, 1)

    entries: list[dict[str, Any]] = [
        {
            "name": name,
            "bytes": byte_count,
            "percent": percent(byte_count),
            "repos": len(repos_by_language.get(name, ())),
        }
        for name, byte_count in ranked
    ]

    if len(entries) > top_n:
        visible = entries[: top_n - 1]
        rest = ranked[top_n - 1 :]
        other_bytes = sum(value for _, value in rest)
        other_languages = {name for name, _ in rest}
        other_repos: set[str] = set()
        for name in other_languages:
            other_repos.update(repos_by_language.get(name, ()))
        visible.append(
            {
                "name": "Other",
                "bytes": other_bytes,
                "percent": percent(other_bytes),
                "repos": len(other_repos),
            }
        )
        entries = visible

    return {
        "total_bytes": total_bytes,
        "measured_repositories": sum(1 for languages in repo_languages.values() if languages),
        "total_languages": len(totals),
        "languages": entries,
    }
