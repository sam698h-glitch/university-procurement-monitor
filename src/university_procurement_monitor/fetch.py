from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

from .config import MonitorConfig, Source


@dataclass(slots=True)
class FetchResult:
    text: str
    final_url: str


def _decode(data: bytes, charset: str | None) -> str:
    candidates: list[str] = []
    if charset:
        candidates.append(charset)
    candidates.extend(["utf-8", "gb18030"])
    for encoding in candidates:
        try:
            return data.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            continue
    return data.decode("utf-8", errors="replace")


def _local_candidates(url: str, config: MonitorConfig) -> list[Path]:
    raw_path = Path(url).expanduser()
    if raw_path.is_absolute():
        return [raw_path]
    return [
        Path.cwd() / raw_path,
        config.config_dir / raw_path,
        config.config_dir.parent / raw_path,
    ]


def _check_robots(url: str, config: MonitorConfig) -> None:
    if not config.respect_robots:
        return
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    parser = RobotFileParser()
    parser.set_url(robots_url)
    try:
        parser.read()
    except Exception:
        # A missing or unreachable robots.txt should not make every public
        # notice page unusable. An explicit disallow rule is still honoured.
        return
    if not parser.can_fetch(config.user_agent, url):
        raise PermissionError(f"robots.txt disallows fetching {url}")


def fetch_url(
    url: str,
    config: MonitorConfig,
    *,
    base_url: str = "",
) -> FetchResult:
    parsed = urlparse(url)
    if parsed.scheme in {"http", "https"}:
        _check_robots(url, config)
        request = Request(
            url,
            headers={
                "User-Agent": config.user_agent,
                "Accept": "text/html,application/xhtml+xml,application/rss+xml,application/atom+xml;q=0.9,*/*;q=0.5",
            },
        )
        with urlopen(request, timeout=config.timeout_seconds) as response:
            data = response.read()
            charset = response.headers.get_content_charset()
            return FetchResult(
                text=_decode(data, charset),
                final_url=response.geturl(),
            )

    if parsed.scheme == "file":
        path = Path(parsed.path)
        return FetchResult(
            text=path.read_text(encoding="utf-8", errors="replace"),
            final_url=base_url or url,
        )

    for candidate in _local_candidates(url, config):
        if candidate.is_file():
            return FetchResult(
                text=candidate.read_text(encoding="utf-8", errors="replace"),
                final_url=base_url or str(candidate),
            )
    raise FileNotFoundError(f"local file not found: {url}")


def fetch_source(
    source: Source,
    config: MonitorConfig,
    url: str | None = None,
) -> FetchResult:
    return fetch_url(url or source.url, config, base_url=source.base_url)


def fetch_detail(url: str, config: MonitorConfig) -> FetchResult:
    """Fetch a notice detail page, applying configured URL rewrites first.

    Rewrites are useful for mirrors and offline fixtures. The original notice
    URL remains the one shown in output.
    """

    return fetch_url(config.rewrite_url(url), config)
