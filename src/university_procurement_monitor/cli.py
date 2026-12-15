from __future__ import annotations

import argparse
import sys
import time
from datetime import date
from pathlib import Path

from .config import ConfigError, MonitorConfig, load_config
from .fetch import fetch_detail, fetch_source
from .matching import dedupe_notices, match_notices, sort_notices
from .models import Notice
from .output import render
from .parsers import enrich_notice_from_detail, parse_notices
from .state import load_state, mark_new, update_state


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="university-procurement-monitor",
        description="Monitor public university procurement notices with configurable rules.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate = subparsers.add_parser(
        "validate-config", help="Validate a JSON configuration file."
    )
    validate.add_argument("--config", required=True, help="Path to config JSON.")

    check = subparsers.add_parser(
        "check", help="Fetch configured sources and report matching notices."
    )
    check.add_argument("--config", required=True, help="Path to config JSON.")
    check.add_argument(
        "--format",
        choices=["markdown", "csv", "json"],
        default="markdown",
        help="Output format (default: markdown).",
    )
    check.add_argument("--output", help="Write output to this file instead of stdout.")
    check.add_argument("--state", help="Path to the seen-notices state JSON file.")
    check.add_argument(
        "--update-state",
        action="store_true",
        help="Record output notices in --state after a successful run.",
    )
    check.add_argument(
        "--only-new",
        action="store_true",
        help="Only output notices absent from --state.",
    )
    check.add_argument(
        "--include-unmatched",
        action="store_true",
        help="Include notices that match no rule.",
    )
    check.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Maximum notices to output; 0 means no limit.",
    )
    check.add_argument(
        "--min-score",
        type=int,
        default=0,
        help="Only output notices with at least this rule score.",
    )
    check.add_argument(
        "--since",
        help="Exclude dated notices published before YYYY-MM-DD; undated notices are kept.",
    )
    check.add_argument(
        "--fetch-details",
        action="store_true",
        help="Fetch notice detail pages and extract labelled fields.",
    )
    check.add_argument(
        "--detail-scope",
        choices=["matched", "all"],
        default="matched",
        help="Fetch details for matched notices only, or all parsed notices before matching.",
    )
    check.add_argument(
        "--detail-limit",
        type=int,
        default=50,
        help="Maximum detail pages to fetch; 0 means no limit.",
    )
    return parser


def _wait_before_request(config: MonitorConfig, counter: list[int]) -> None:
    if counter[0] and config.request_delay_seconds:
        time.sleep(config.request_delay_seconds)
    counter[0] += 1


def _enrich_details(
    notices: list[Notice],
    config: MonitorConfig,
    *,
    limit: int,
    request_counter: list[int],
) -> tuple[int, list[str]]:
    selected = notices[:limit] if limit else notices
    fetched = 0
    errors: list[str] = []
    for notice in selected:
        _wait_before_request(config, request_counter)
        try:
            detail = fetch_detail(notice.url, config)
            enrich_notice_from_detail(notice, detail.text)
        except Exception as exc:  # A detail failure should not lose the notice.
            errors.append(f"{notice.source_id} detail {notice.url}: {exc}")
            continue
        fetched += 1
    return fetched, errors


def _run_validate(config_path: str) -> int:
    config = load_config(config_path)
    enabled = sum(1 for source in config.sources if source.enabled)
    print(
        f"Config OK: {len(config.sources)} sources ({enabled} enabled), "
        f"{len(config.rules)} rules."
    )
    return 0


def _run_check(args: argparse.Namespace) -> int:
    if args.limit < 0:
        raise ConfigError("--limit must not be negative")
    if args.min_score < 0:
        raise ConfigError("--min-score must not be negative")
    if args.detail_limit < 0:
        raise ConfigError("--detail-limit must not be negative")
    if args.update_state and not args.state:
        raise ConfigError("--update-state requires --state")
    since = ""
    if args.since:
        try:
            since = date.fromisoformat(args.since).isoformat()
        except ValueError as exc:
            raise ConfigError("--since must use YYYY-MM-DD") from exc

    config = load_config(args.config)
    state = load_state(args.state)
    parsed_notices: list[Notice] = []
    errors: list[str] = []
    successful_sources = 0
    enabled_sources = [source for source in config.sources if source.enabled]
    request_counter = [0]

    for source in enabled_sources:
        source_ok = False
        for page_url in source.urls():
            _wait_before_request(config, request_counter)
            try:
                fetched = fetch_source(source, config, page_url)
                notices = parse_notices(fetched.text, source, fetched.final_url)
            except Exception as exc:  # Keep other pages and sources running.
                errors.append(f"{source.id} {page_url}: {exc}")
                continue
            source_ok = True
            parsed_notices.extend(notices)
        if source_ok:
            successful_sources += 1

    detail_fetched = 0
    if args.fetch_details and args.detail_scope == "all":
        parsed_notices = dedupe_notices(parsed_notices)
        detail_fetched, detail_errors = _enrich_details(
            parsed_notices,
            config,
            limit=args.detail_limit,
            request_counter=request_counter,
        )
        errors.extend(detail_errors)

    matched = match_notices(parsed_notices, config.rules)
    if not args.include_unmatched:
        matched = [notice for notice in matched if notice.matched_rule_ids]
    if args.min_score:
        matched = [notice for notice in matched if notice.score >= args.min_score]
    if since:
        matched = [
            notice
            for notice in matched
            if not notice.published_at or notice.published_at >= since
        ]
    matched = sort_notices(dedupe_notices(matched))
    mark_new(matched, state)

    output_notices = matched
    if args.only_new:
        output_notices = [notice for notice in output_notices if notice.is_new]
    if args.limit:
        output_notices = output_notices[: args.limit]

    if args.fetch_details and args.detail_scope == "matched":
        detail_fetched, detail_errors = _enrich_details(
            output_notices,
            config,
            limit=args.detail_limit,
            request_counter=request_counter,
        )
        errors.extend(detail_errors)

    rendered = render(output_notices, args.format)
    if args.output:
        output_path = Path(args.output).expanduser()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)

    if args.update_state and successful_sources:
        update_state(args.state, output_notices, state)

    print(
        "Summary: "
        f"{successful_sources}/{len(enabled_sources)} sources OK, "
        f"{len(parsed_notices)} notices parsed, "
        f"{len(matched)} matched, {len(output_notices)} output, "
        f"{detail_fetched} detail pages fetched.",
        file=sys.stderr,
    )
    for error in errors:
        print(f"Source error: {error}", file=sys.stderr)
    return 0 if successful_sources else 2


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "validate-config":
            return _run_validate(args.config)
        if args.command == "check":
            return _run_check(args)
    except (ConfigError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
