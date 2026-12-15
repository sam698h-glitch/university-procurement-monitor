from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class ConfigError(ValueError):
    """Raised when a monitor configuration is invalid."""


@dataclass(slots=True)
class Source:
    id: str
    name: str
    url: str
    type: str = "auto"
    enabled: bool = True
    base_url: str = ""
    pages: int = 1
    page_url_template: str = ""

    def urls(self) -> list[str]:
        """Return the first-page URL plus any configured following pages."""

        urls = [self.url]
        for page in range(2, self.pages + 1):
            urls.append(self.page_url_template.format(page=page))
        return urls


@dataclass(slots=True)
class UrlRewrite:
    from_prefix: str
    to_prefix: str

    def apply(self, url: str) -> str:
        if url.startswith(self.from_prefix):
            return self.to_prefix + url[len(self.from_prefix) :]
        return url


@dataclass(slots=True)
class Rule:
    id: str
    label: str
    include_any: list[str] = field(default_factory=list)
    include_all: list[str] = field(default_factory=list)
    exclude_any: list[str] = field(default_factory=list)
    weight: int = 1


@dataclass(slots=True)
class MonitorConfig:
    sources: list[Source]
    rules: list[Rule]
    user_agent: str = "university-procurement-monitor/0.2"
    request_delay_seconds: float = 1.0
    timeout_seconds: float = 20.0
    respect_robots: bool = True
    url_rewrites: list[UrlRewrite] = field(default_factory=list)
    config_dir: Path = field(default_factory=Path.cwd)

    def rewrite_url(self, url: str) -> str:
        rewritten = url
        for rewrite in self.url_rewrites:
            rewritten = rewrite.apply(rewritten)
        return rewritten


def _require_mapping(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(f"{label} must be a JSON object")
    return value


def _string_list(value: Any, label: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ConfigError(f"{label} must be a list of strings")
    return [item.strip() for item in value if item.strip()]


def _parse_source(raw: Any, index: int) -> Source:
    item = _require_mapping(raw, f"sources[{index}]")
    source_id = str(item.get("id", "")).strip()
    name = str(item.get("name", "")).strip()
    url = str(item.get("url", "")).strip()
    source_type = str(item.get("type", "auto")).strip().lower()
    if not source_id or not name or not url:
        raise ConfigError(f"sources[{index}] requires id, name, and url")
    if source_type not in {"auto", "html", "rss", "atom"}:
        raise ConfigError(
            f"sources[{index}].type must be one of auto, html, rss, or atom"
        )
    try:
        pages = int(item.get("pages", 1))
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"sources[{index}].pages must be an integer") from exc
    page_url_template = str(item.get("page_url_template", "")).strip()
    if pages < 1 or pages > 50:
        raise ConfigError(f"sources[{index}].pages must be between 1 and 50")
    if pages > 1 and "{page}" not in page_url_template:
        raise ConfigError(
            f"sources[{index}].page_url_template must contain {{page}} when pages > 1"
        )
    if page_url_template and "{page}" not in page_url_template:
        raise ConfigError(
            f"sources[{index}].page_url_template must contain {{page}}"
        )
    return Source(
        id=source_id,
        name=name,
        url=url,
        type=source_type,
        enabled=bool(item.get("enabled", True)),
        base_url=str(item.get("base_url", "")).strip(),
        pages=pages,
        page_url_template=page_url_template,
    )


def _parse_rule(raw: Any, index: int) -> Rule:
    item = _require_mapping(raw, f"rules[{index}]")
    rule_id = str(item.get("id", "")).strip()
    label = str(item.get("label", rule_id)).strip()
    include_any = _string_list(item.get("include_any"), f"rules[{index}].include_any")
    include_all = _string_list(item.get("include_all"), f"rules[{index}].include_all")
    exclude_any = _string_list(item.get("exclude_any"), f"rules[{index}].exclude_any")
    try:
        weight = int(item.get("weight", 1))
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"rules[{index}].weight must be an integer") from exc
    if not rule_id:
        raise ConfigError(f"rules[{index}] requires id")
    if not include_any and not include_all:
        raise ConfigError(f"rules[{index}] requires include_any or include_all terms")
    if weight < 0:
        raise ConfigError(f"rules[{index}].weight must not be negative")
    return Rule(
        id=rule_id,
        label=label or rule_id,
        include_any=include_any,
        include_all=include_all,
        exclude_any=exclude_any,
        weight=weight,
    )


def _parse_url_rewrites(raw: Any) -> list[UrlRewrite]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ConfigError("url_rewrites must be a list")
    rewrites: list[UrlRewrite] = []
    for index, item in enumerate(raw):
        mapping = _require_mapping(item, f"url_rewrites[{index}]")
        from_prefix = str(mapping.get("from_prefix", "")).strip()
        to_prefix = str(mapping.get("to_prefix", "")).strip()
        if not from_prefix or not to_prefix:
            raise ConfigError(
                f"url_rewrites[{index}] requires from_prefix and to_prefix"
            )
        rewrites.append(UrlRewrite(from_prefix=from_prefix, to_prefix=to_prefix))
    return rewrites


def load_config(path: str | Path) -> MonitorConfig:
    config_path = Path(path).expanduser()
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigError(f"config file not found: {config_path}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(f"invalid JSON in {config_path}: {exc}") from exc

    data = _require_mapping(raw, "config")
    raw_sources = data.get("sources")
    raw_rules = data.get("rules")
    if not isinstance(raw_sources, list) or not raw_sources:
        raise ConfigError("config requires a non-empty sources list")
    if not isinstance(raw_rules, list) or not raw_rules:
        raise ConfigError("config requires a non-empty rules list")

    sources = [_parse_source(item, index) for index, item in enumerate(raw_sources)]
    rules = [_parse_rule(item, index) for index, item in enumerate(raw_rules)]

    source_ids = [source.id for source in sources]
    if len(source_ids) != len(set(source_ids)):
        raise ConfigError("source ids must be unique")
    rule_ids = [rule.id for rule in rules]
    if len(rule_ids) != len(set(rule_ids)):
        raise ConfigError("rule ids must be unique")
    if not any(source.enabled for source in sources):
        raise ConfigError("at least one source must be enabled")

    try:
        delay = float(data.get("request_delay_seconds", 1.0))
        timeout = float(data.get("timeout_seconds", 20.0))
    except (TypeError, ValueError) as exc:
        raise ConfigError("request delay and timeout must be numbers") from exc
    if delay < 0:
        raise ConfigError("request_delay_seconds must not be negative")
    if timeout <= 0:
        raise ConfigError("timeout_seconds must be positive")

    return MonitorConfig(
        sources=sources,
        rules=rules,
        user_agent=str(
            data.get("user_agent", "university-procurement-monitor/0.2")
        ).strip()
        or "university-procurement-monitor/0.2",
        request_delay_seconds=delay,
        timeout_seconds=timeout,
        respect_robots=bool(data.get("respect_robots", True)),
        url_rewrites=_parse_url_rewrites(data.get("url_rewrites")),
        config_dir=config_path.resolve().parent,
    )
