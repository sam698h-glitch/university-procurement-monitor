from __future__ import annotations

import csv
import io
import json

from .models import Notice


def _markdown_cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def render_markdown(notices: list[Notice]) -> str:
    lines = [
        "| 新公告 | 日期 | 来源 | 标题 | 截止时间 | 金额 | 命中规则 | 命中词 | 分数 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | ---: |",
    ]
    for notice in notices:
        title = _markdown_cell(notice.title)
        linked_title = f"[{title}]({notice.url})" if notice.url else title
        amount = notice.award_amount or notice.budget_amount or "-"
        lines.append(
            "| "
            + " | ".join(
                [
                    "是" if notice.is_new else "否",
                    _markdown_cell(notice.published_at or "-"),
                    _markdown_cell(notice.source_name),
                    linked_title,
                    _markdown_cell(notice.deadline or "-"),
                    _markdown_cell(amount),
                    _markdown_cell("、".join(notice.matched_rule_labels) or "-"),
                    _markdown_cell("、".join(notice.matched_terms) or "-"),
                    str(notice.score),
                ]
            )
            + " |"
        )
    return "\n".join(lines) + "\n"


def render_csv(notices: list[Notice]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(
        buffer,
        fieldnames=[
            "is_new",
            "published_at",
            "source_id",
            "source_name",
            "title",
            "url",
            "project_code",
            "procurement_method",
            "purchaser",
            "budget_amount",
            "award_amount",
            "supplier",
            "deadline",
            "matched_rule_ids",
            "matched_rule_labels",
            "matched_terms",
            "score",
            "fingerprint",
        ],
    )
    writer.writeheader()
    for notice in notices:
        writer.writerow(
            {
                "is_new": str(notice.is_new).lower(),
                "published_at": notice.published_at,
                "source_id": notice.source_id,
                "source_name": notice.source_name,
                "title": notice.title,
                "url": notice.url,
                "project_code": notice.project_code,
                "procurement_method": notice.procurement_method,
                "purchaser": notice.purchaser,
                "budget_amount": notice.budget_amount,
                "award_amount": notice.award_amount,
                "supplier": notice.supplier,
                "deadline": notice.deadline,
                "matched_rule_ids": ";".join(notice.matched_rule_ids),
                "matched_rule_labels": ";".join(notice.matched_rule_labels),
                "matched_terms": ";".join(notice.matched_terms),
                "score": notice.score,
                "fingerprint": notice.fingerprint,
            }
        )
    return buffer.getvalue()


def render_json(notices: list[Notice]) -> str:
    return json.dumps(
        [notice.to_dict() for notice in notices],
        ensure_ascii=False,
        indent=2,
    ) + "\n"


def render(notices: list[Notice], output_format: str) -> str:
    if output_format == "markdown":
        return render_markdown(notices)
    if output_format == "csv":
        return render_csv(notices)
    if output_format == "json":
        return render_json(notices)
    raise ValueError(f"unsupported output format: {output_format}")
