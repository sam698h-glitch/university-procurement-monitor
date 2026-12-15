from __future__ import annotations

from .config import Rule
from .models import Notice, normalize_text


def _contains(normalized_text: str, term: str) -> bool:
    normalized_term = normalize_text(term)
    return bool(normalized_term) and normalized_term in normalized_text


def match_notice(notice: Notice, rules: list[Rule]) -> Notice:
    haystack = normalize_text(f"{notice.title} {notice.summary}")
    matched_ids: list[str] = []
    matched_labels: list[str] = []
    matched_terms: list[str] = []
    score = 0

    for rule in rules:
        if any(_contains(haystack, term) for term in rule.exclude_any):
            continue
        if rule.include_all and not all(
            _contains(haystack, term) for term in rule.include_all
        ):
            continue
        any_hits = [term for term in rule.include_any if _contains(haystack, term)]
        if rule.include_any and not any_hits:
            continue

        all_hits = [term for term in rule.include_all if _contains(haystack, term)]
        hits = any_hits + [term for term in all_hits if term not in any_hits]
        matched_ids.append(rule.id)
        matched_labels.append(rule.label)
        for term in hits:
            if term not in matched_terms:
                matched_terms.append(term)
        score += rule.weight + len(hits)

    notice.matched_rule_ids = matched_ids
    notice.matched_rule_labels = matched_labels
    notice.matched_terms = matched_terms
    notice.score = score
    return notice


def match_notices(notices: list[Notice], rules: list[Rule]) -> list[Notice]:
    return [match_notice(notice, rules) for notice in notices]


def dedupe_notices(notices: list[Notice]) -> list[Notice]:
    by_fingerprint: dict[str, Notice] = {}
    for notice in notices:
        existing = by_fingerprint.get(notice.fingerprint)
        if existing is None or notice.score > existing.score:
            by_fingerprint[notice.fingerprint] = notice
    return list(by_fingerprint.values())


def sort_notices(notices: list[Notice]) -> list[Notice]:
    return sorted(
        notices,
        key=lambda notice: (notice.score, notice.published_at, notice.title),
        reverse=True,
    )
