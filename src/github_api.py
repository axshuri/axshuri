"""GitHub REST and GraphQL client for the profile statistics generator.

Only the Python standard library is used. The client handles:
- pagination through the ``Link`` response header
- primary and secondary rate limits (short waits are retried, long waits raise)
- transient 5xx and network errors (exponential backoff)
- authentication errors with a clear message
"""

from __future__ import annotations

import json
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Iterator

API_URL = "https://api.github.com"
GRAPHQL_URL = "https://api.github.com/graphql"
DEFAULT_USER_AGENT = "axshuri-profile-readme/1.0 (+https://github.com/axshuri/axshuri)"

_LOG = logging.getLogger("profile.github")
_LINK_NEXT_RE = re.compile(r'<([^>]+)>\s*;\s*rel="next"')
_RATE_HINTS = ("rate limit", "secondary rate limit", "abuse detection")


class GitHubError(RuntimeError):
    """Base class for GitHub API errors."""


class AuthenticationError(GitHubError):
    """The token is missing, invalid, or lacks the required permissions."""


class NotFoundError(GitHubError):
    """The requested GitHub resource does not exist or is not visible."""


class RateLimitError(GitHubError):
    """The GitHub API rate limit is exhausted."""

    def __init__(self, message: str, reset_at: float | None = None) -> None:
        super().__init__(message)
        self.reset_at = reset_at


class _NetworkFailure(Exception):
    """Internal wrapper for connection-level failures."""


def _lower_headers(headers: Any) -> dict[str, str]:
    if not headers:
        return {}
    return {str(key).lower(): str(value) for key, value in dict(headers).items()}


def _int_or_none(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _float_or_none(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _redact(url: str) -> str:
    """Drop query strings so logs stay short and never show parameters."""
    return url.split("?", 1)[0]


def _error_message(payload: bytes) -> str:
    if not payload:
        return ""
    try:
        parsed = json.loads(payload.decode("utf-8", errors="replace"))
    except json.JSONDecodeError:
        return payload.decode("utf-8", errors="replace")[:200].strip()
    if isinstance(parsed, dict):
        message = parsed.get("message") or ""
        return str(message)[:300]
    return ""


def _is_rate_limit(headers: dict[str, str], message: str) -> bool:
    if headers.get("x-ratelimit-remaining") == "0":
        return True
    if headers.get("retry-after"):
        return True
    lowered = (message or "").lower()
    return any(hint in lowered for hint in _RATE_HINTS)


def _wait_seconds(headers: dict[str, str], reset_at: float | None) -> float | None:
    retry_after = _float_or_none(headers.get("retry-after"))
    if retry_after is not None:
        return max(0.0, retry_after)
    if reset_at is not None:
        return max(0.0, reset_at - time.time())
    return None


class GitHubClient:
    """Thin, dependency-free GitHub API client."""

    def __init__(
        self,
        token: str | None = None,
        *,
        timeout: float = 30.0,
        max_retries: int = 3,
        user_agent: str = DEFAULT_USER_AGENT,
        api_url: str = API_URL,
        graphql_url: str = GRAPHQL_URL,
    ) -> None:
        self.token = token or None
        self.timeout = timeout
        self.max_retries = max(0, max_retries)
        self.user_agent = user_agent
        self.api_url = api_url.rstrip("/")
        self.graphql_url = graphql_url
        self.rate_limit_remaining: int | None = None
        self.rate_limit_reset: float | None = None

    # ------------------------------------------------------------------ HTTP

    def _headers(self, accept: str, content_type: str | None = None, *, authenticated: bool = True) -> dict[str, str]:
        headers = {
            "Accept": accept,
            "User-Agent": self.user_agent,
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if content_type:
            headers["Content-Type"] = content_type
        if authenticated and self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _send(self, method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, bytes, dict[str, str]]:
        request = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return response.status, response.read(), _lower_headers(response.headers)
        except urllib.error.HTTPError as error:
            try:
                payload = error.read()
            except Exception:  # pragma: no cover - defensive
                payload = b""
            return error.code, payload, _lower_headers(error.headers)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as error:
            raise _NetworkFailure(str(error)) from error

    def _request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        body: bytes | None = None,
        accept: str = "application/vnd.github+json",
        content_type: str | None = None,
        allow_404: bool = False,
        authenticated: bool = True,
    ) -> tuple[bytes, dict[str, str]]:
        if params:
            query = urllib.parse.urlencode({key: value for key, value in params.items() if value is not None})
            separator = "&" if "?" in url else "?"
            url = f"{url}{separator}{query}"

        headers = self._headers(accept, content_type, authenticated=authenticated)
        attempt = 0
        while True:
            attempt += 1
            try:
                status, payload, response_headers = self._send(method, url, headers, body)
            except _NetworkFailure as error:
                if attempt <= self.max_retries:
                    delay = min(2 ** attempt, 10)
                    _LOG.warning("Network error on %s %s (%s). Retrying in %ss.", method, _redact(url), error, delay)
                    time.sleep(delay)
                    continue
                raise GitHubError(f"Network error while calling {method} {_redact(url)}: {error}") from None

            remaining = _int_or_none(response_headers.get("x-ratelimit-remaining"))
            reset_at = _float_or_none(response_headers.get("x-ratelimit-reset"))
            if remaining is not None:
                self.rate_limit_remaining = remaining
            if reset_at is not None:
                self.rate_limit_reset = reset_at

            if 200 <= status < 300:
                return payload, response_headers

            message = _error_message(payload)

            if status == 404:
                if allow_404:
                    return b"", response_headers
                raise NotFoundError(f"Not found: {method} {_redact(url)}")

            if status == 401:
                raise AuthenticationError(
                    "GitHub rejected the token (HTTP 401). Check the token value and its permissions."
                )

            if status in (403, 429):
                if _is_rate_limit(response_headers, message):
                    wait = _wait_seconds(response_headers, reset_at)
                    if attempt <= self.max_retries and wait is not None and 0 <= wait <= 60:
                        _LOG.warning("Rate limited on %s. Waiting %.0fs (attempt %d).", _redact(url), wait, attempt)
                        time.sleep(wait + 1)
                        continue
                    reset_text = (
                        time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(reset_at)) if reset_at else "unknown"
                    )
                    hint = (
                        ""
                        if self.token
                        else " Set GITHUB_TOKEN to raise the limit from 60 to 5,000 requests per hour."
                    )
                    raise RateLimitError(
                        f"GitHub API rate limit reached for {_redact(url)}. Resets at {reset_text}.{hint}",
                        reset_at,
                    )
                raise GitHubError(
                    f"Access denied (HTTP {status}) for {method} {_redact(url)}: {message or 'forbidden'}"
                )

            if status >= 500:
                if attempt <= self.max_retries:
                    delay = min(2 ** attempt, 10)
                    _LOG.warning("GitHub error HTTP %s on %s. Retrying in %ss.", status, _redact(url), delay)
                    time.sleep(delay)
                    continue
                raise GitHubError(f"GitHub API error HTTP {status} for {method} {_redact(url)}: {message}")

            if status == 409:
                # Empty repository: the commits endpoint answers 409.
                if allow_404:
                    return b"[]", response_headers
                raise GitHubError(f"Conflict (HTTP 409) for {method} {_redact(url)}: {message}")

            raise GitHubError(
                f"Unexpected GitHub API response HTTP {status} for {method} {_redact(url)}: {message}"
            )

    # --------------------------------------------------------------- REST API

    def get_json(
        self, path: str, params: dict[str, Any] | None = None, *, allow_404: bool = False
    ) -> tuple[Any, dict[str, str]]:
        """GET a JSON resource. ``path`` may be an API path or a full URL."""
        url = path if path.startswith("http") else f"{self.api_url}{path}"
        payload, headers = self._request("GET", url, params=params, allow_404=allow_404)
        if not payload:
            return None, headers
        try:
            return json.loads(payload.decode("utf-8")), headers
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise GitHubError(f"Invalid JSON from {_redact(url)}: {error}") from None

    def paginate(
        self, path: str, params: dict[str, Any] | None = None, *, max_pages: int = 20
    ) -> Iterator[Any]:
        """Yield every item of a list endpoint, following ``Link: rel="next"``."""
        url = path if path.startswith("http") else f"{self.api_url}{path}"
        query: dict[str, Any] | None = dict(params or {})
        query.setdefault("per_page", 100)
        for _ in range(max_pages):
            data, headers = self.get_json(url, query)
            query = None
            if not isinstance(data, list):
                return
            yield from data
            link = headers.get("link", "")
            match = _LINK_NEXT_RE.search(link)
            if not match:
                return
            url = match.group(1)
        _LOG.warning("Pagination limit (%d pages) reached for %s; list may be incomplete.", max_pages, _redact(url))

    def get_text(self, url: str, *, accept: str = "text/html", authenticated: bool = False) -> str:
        """Download a text resource (used for the public contributions page)."""
        payload, _ = self._request("GET", url, accept=accept, authenticated=authenticated)
        return payload.decode("utf-8", errors="replace")

    # ------------------------------------------------------------ GraphQL API

    def graphql(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        """Execute a GraphQL query. Requires a token."""
        if not self.token:
            raise AuthenticationError("GraphQL API requires a token.")
        body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
        payload, _ = self._request(
            "POST",
            self.graphql_url,
            body=body,
            accept="application/json",
            content_type="application/json",
        )
        try:
            parsed = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise GitHubError(f"Invalid GraphQL response: {error}") from None
        errors = parsed.get("errors")
        if errors:
            messages = []
            for item in errors:
                if isinstance(item, dict):
                    messages.append(str(item.get("message", item)))
                else:
                    messages.append(str(item))
            raise GitHubError(f"GitHub GraphQL error: {'; '.join(messages)}")
        data = parsed.get("data")
        return data if isinstance(data, dict) else {}

    # ----------------------------------------------------------- Binary files

    def download(self, url: str, *, max_bytes: int) -> bytes | None:
        """Download a binary resource with a size cap.

        Returns None when the resource is missing, too large, or unavailable.
        Archives are downloaded unauthenticated; public repositories need no token.
        """
        headers = self._headers("*/*", authenticated=False)
        attempt = 0
        while attempt <= self.max_retries:
            attempt += 1
            request = urllib.request.Request(url, headers=headers, method="GET")
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    chunks: list[bytes] = []
                    size = 0
                    while True:
                        chunk = response.read(1 << 16)
                        if not chunk:
                            break
                        size += len(chunk)
                        if size > max_bytes:
                            _LOG.warning("Archive %s exceeds %d bytes; skipped.", _redact(url), max_bytes)
                            return None
                        chunks.append(chunk)
                    return b"".join(chunks)
            except urllib.error.HTTPError as error:
                if error.code == 404:
                    _LOG.warning("Archive not found: %s", _redact(url))
                    return None
                if error.code >= 500 and attempt <= self.max_retries:
                    time.sleep(min(2 ** attempt, 10))
                    continue
                _LOG.warning("Download failed with HTTP %s for %s", error.code, _redact(url))
                return None
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as error:
                if attempt <= self.max_retries:
                    time.sleep(min(2 ** attempt, 10))
                    continue
                _LOG.warning("Download failed for %s: %s", _redact(url), error)
                return None
        return None
