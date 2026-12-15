from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field


def normalize_text(value: str) -> str:
    """Normalize text for matching and fingerprinting.

    Matching is intentionally simple and explainable: case, whitespace, and
    common punctuation are ignored, while the original title is preserved for
    display.
    """

    lowered = value.casefold()
    return re.sub(
        r"[\s\-_/\\|·•:：;；,，.。()（）\[\]{}<>《》\"'“”‘’]+",
        "",
        lowered,
    )


@dataclass(slots=True)
class Notice:
    source_id: str
    source_name: str
    title: str
    url: str
    published_at: str = ""
    summary: str = ""
    project_code: str = ""
    procurement_method: str = ""
    purchaser: str = ""
    budget_amount: str = ""
    award_amount: str = ""
    supplier: str = ""
    deadline: str = ""
    matched_rule_ids: list[str] = field(default_factory=list)
    matched_rule_labels: list[str] = field(default_factory=list)
    matched_terms: list[str] = field(default_factory=list)
    score: int = 0
    is_new: bool = True

    @property
    def fingerprint(self) -> str:
        raw = f"{normalize_text(self.title)}\n{self.url.strip()}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def to_dict(self) -> dict[str, object]:
        return {
            "fingerprint": self.fingerprint,
            "source_id": self.source_id,
            "source_name": self.source_name,
            "title": self.title,
            "url": self.url,
            "published_at": self.published_at,
            "summary": self.summary,
            "project_code": self.project_code,
            "procurement_method": self.procurement_method,
            "purchaser": self.purchaser,
            "budget_amount": self.budget_amount,
            "award_amount": self.award_amount,
            "supplier": self.supplier,
            "deadline": self.deadline,
            "matched_rule_ids": self.matched_rule_ids,
            "matched_rule_labels": self.matched_rule_labels,
            "matched_terms": self.matched_terms,
            "score": self.score,
            "is_new": self.is_new,
        }
