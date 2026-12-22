"""Entry point: collect GitHub data, write SVG dashboard cards and README.md.

Usage:
    python -m src.main [--verbose] [--mode full|analytics|light] [--config config.json]

Modes:
    light      Account and repository data plus cached analytics (every 30 min).
    analytics  Everything, with LOC and languages refreshed for changed repositories.
    full       Full historical recalculation: ignores LOC and language caches.

The script only writes files whose content actually changed, so an automated
run with identical data produces no diff. Generated assets are built in memory
first; a failed run leaves the last valid assets untouched.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "src"

from . import readme_builder, svg_generator  # noqa: E402
from .github_api import GitHubClient, GitHubError  # noqa: E402
from .statistics import collect_statistics  # noqa: E402
from .util import read_json, write_json_if_changed, write_text_if_changed  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LOC_CACHE_PATH = Path("assets/data/loc_cache.json")
API_CACHE_PATH = Path("assets/data/api_cache.json")
STATS_JSON_PATH = Path("assets/data/stats.json")
SYNC_PATH = Path("assets/data/sync.json")

_LOG = logging.getLogger("profile")


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Update the GitHub profile graphics, statistics, and README.")
    parser.add_argument("--config", default=str(ROOT / "config.json"), help="Path to config.json (default: %(default)s)")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")
    parser.add_argument(
        "--mode",
        choices=("full", "analytics", "light"),
        default="analytics",
        help="Update depth (default: %(default)s)",
    )
    parser.add_argument("--skip-loc", action="store_true", help="Read LOC from cache only (same as --mode light)")
    return parser.parse_args(argv)


def _load_config(path: Path) -> dict:
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SystemExit(f"Config file not found: {path}")
    except json.JSONDecodeError as error:
        raise SystemExit(f"Config file is not valid JSON ({path}): {error}")
    if not isinstance(config, dict):
        raise SystemExit("Config file must contain a JSON object.")
    for key in ("username", "display_name", "featured_projects"):
        if key not in config:
            raise SystemExit(f"Config is missing the required key: {key}")
    return config


def _write_sync(now: datetime, mode: str, *, status: str, changed: list[str], error: str | None = None) -> None:
    """Record the last successful synchronization in a local, untracked state file."""
    path = ROOT / SYNC_PATH
    previous = read_json(path, {}) if path.exists() else {}
    if not isinstance(previous, dict):
        previous = {}
    state = dict(previous)
    state["last_attempt"] = now.isoformat(timespec="seconds")
    state["last_mode"] = mode
    state["status"] = status
    if status == "success":
        state["last_success"] = now.isoformat(timespec="seconds")
        state["files_updated"] = changed
        state.pop("error", None)
    elif error:
        state["error"] = error
    write_json_if_changed(path, state)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)-7s %(name)s: %(message)s",
    )

    mode = "light" if args.skip_loc else args.mode
    skip_loc = mode == "light"
    refresh = mode == "full"
    _LOG.info("Update mode: %s", mode)

    config = _load_config(Path(args.config))
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or None
    if not token:
        _LOG.warning("No GITHUB_TOKEN set: using unauthenticated requests (60 requests/hour).")
    else:
        _LOG.info("GITHUB_TOKEN is set: authenticated requests enabled.")

    now = datetime.now(timezone.utc)
    client = GitHubClient(token)

    try:
        stats = collect_statistics(
            client,
            config,
            cache_path=ROOT / LOC_CACHE_PATH,
            api_cache_path=ROOT / API_CACHE_PATH,
            now=now,
            skip_loc=skip_loc,
            refresh=refresh,
        )
    except GitHubError as error:
        _LOG.error("Statistics collection failed: %s", error)
        _write_sync(now, mode, status="failed", changed=[], error=str(error))
        return 1
    except (KeyError, TypeError, ValueError) as error:
        _LOG.error("Statistics collection failed: %s", error)
        if args.verbose:
            _LOG.exception("Details")
        _write_sync(now, mode, status="failed", changed=[], error=str(error))
        return 1

    try:
        assets = svg_generator.generate_assets(config, stats)
        readme = readme_builder.build_readme(config, stats)
    except (KeyError, TypeError, ValueError) as error:
        _LOG.error("Rendering failed: %s", error)
        if args.verbose:
            _LOG.exception("Details")
        _write_sync(now, mode, status="failed", changed=[], error=str(error))
        return 1

    changed: list[str] = []
    for relative_path, content in assets.items():
        if write_text_if_changed(ROOT / relative_path, content):
            changed.append(relative_path)
            _LOG.info("wrote %s", relative_path)
    if write_json_if_changed(ROOT / STATS_JSON_PATH, stats):
        changed.append(str(STATS_JSON_PATH))
        _LOG.info("wrote %s", STATS_JSON_PATH)
    if write_text_if_changed(ROOT / "README.md", readme):
        changed.append("README.md")
        _LOG.info("wrote README.md")

    _write_sync(now, mode, status="success", changed=changed)

    metrics = stats["metrics"]
    _LOG.info(
        "Summary: repos=%s commits=%s stars=%s followers=%s contributions=%s loc=%s languages=%s",
        metrics.get("public_repositories"),
        metrics.get("commits"),
        metrics.get("stars"),
        metrics.get("followers"),
        metrics.get("contributions"),
        metrics.get("lines_of_code"),
        metrics.get("languages_measured"),
    )
    if changed:
        _LOG.info("%d file(s) updated: %s", len(changed), ", ".join(changed))
    else:
        _LOG.info("No file changes. Everything is already up to date.")
    _LOG.info("Last successful sync: %s", now.isoformat(timespec="seconds"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
