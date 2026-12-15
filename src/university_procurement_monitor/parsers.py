from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

from .config import Source
from .models import Notice

_DATE_PATTERNS = [
    re.compile(r"(?P<year>20\d{2})[-/.](?P<month>\d{1,2})[-/.](?P<day>\d{1,2})"),
    re.compile(r"(?P<year>20\d{2})年(?P<month>\d{1,2})月(?P<day>\d{1,2})日"),
]


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def extract_date(value: str) -> str:
    for pattern in _DATE_PATTERNS:
        match = pattern.search(value)
        if match:
            year = int(match.group("year"))
            month = int(match.group("month"))
            day = int(match.group("day"))
            try:
                return datetime(year, month, day).date().isoformat()
            except ValueError:
                return ""
    return ""


class _AnchorParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.text_events: list[str] = []
        self.anchors: list[dict[str, object]] = []
        self._current: dict[str, object] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_name = tag.lower()
        if tag_name in {"li", "tr", "article"} and self._current is None:
            self.text_events.append("\0BOUNDARY")
        if tag_name != "a":
            return
        attributes = dict(attrs)
        href = attributes.get("href") or ""
        self._current = {
            "href": href.strip(),
            "title_attr": _clean_text(attributes.get("title") or ""),
            "parts": [],
            "event_index": len(self.text_events),
        }

    def handle_data(self, data: str) -> None:
        text = _clean_text(data)
        if not text:
            return
        self.text_events.append(text)
        if self._current is not None:
            parts = self._current["parts"]
            assert isinstance(parts, list)
            parts.append(text)

    def handle_endtag(self, tag: str) -> None:
        tag_name = tag.lower()
        if tag_name == "a" and self._current is not None:
            self._current["end_event_index"] = len(self.text_events)
            self.anchors.append(self._current)
            self._current = None
        elif tag_name in {"li", "tr", "article"} and self._current is None:
            self.text_events.append("\0BOUNDARY")


def parse_html_notices(text: str, source: Source, base_url: str) -> list[Notice]:
    parser = _AnchorParser()
    parser.feed(text)
    parser.close()

    notices: list[Notice] = []
    seen: set[tuple[str, str]] = set()
    for anchor in parser.anchors:
        href = str(anchor["href"]).strip()
        parts = anchor["parts"]
        assert isinstance(parts, list)
        anchor_text = _clean_text(" ".join(str(part) for part in parts))
        title_attr = str(anchor.get("title_attr", "")).strip()
        generic_titles = {"详情", "查看", "点击查看", "更多", "公告详情", "查看详情"}
        title = anchor_text
        if title_attr and (
            anchor_text in generic_titles
            or len(anchor_text) < 4
            or len(title_attr) > len(anchor_text) + 8
        ):
            title = title_attr
        if not href or not title:
            continue
        lowered = href.casefold()
        if lowered.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        if len(title) < 4:
            continue

        url = urljoin(base_url, href) if urlparse(base_url).scheme in {"http", "https"} else href
        key = (title, url)
        if key in seen:
            continue
        seen.add(key)

        event_index = int(anchor["event_index"])
        end_event_index = int(anchor.get("end_event_index", event_index))
        after_events: list[str] = []
        for event in parser.text_events[end_event_index : end_event_index + 6]:
            if event == "\0BOUNDARY":
                break
            after_events.append(event)
        before_events: list[str] = []
        for event in reversed(parser.text_events[:event_index]):
            if event == "\0BOUNDARY" or len(before_events) >= 3:
                break
            before_events.append(event)
        before_events.reverse()
        published_at = (
            extract_date(title)
            or extract_date(" ".join(after_events))
            or extract_date(" ".join(before_events))
        )
        summary_parts = []
        for event in before_events + after_events:
            cleaned = _clean_text(event)
            if not cleaned or cleaned == title or cleaned == published_at:
                continue
            if extract_date(cleaned) == cleaned:
                continue
            summary_parts.append(cleaned)
        summary = _clean_text(" ".join(summary_parts))[:300]
        notices.append(
            Notice(
                source_id=source.id,
                source_name=source.name,
                title=title,
                url=url,
                published_at=published_at,
                summary=summary,
            )
        )
    return notices


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _child_text(element: ET.Element, names: set[str]) -> str:
    for child in list(element):
        if _local_name(child.tag) in names:
            return _clean_text("".join(child.itertext()))
    return ""


def _feed_link(element: ET.Element) -> str:
    fallback = ""
    for child in list(element):
        if _local_name(child.tag) != "link":
            continue
        href = (child.attrib.get("href") or "").strip()
        rel = (child.attrib.get("rel") or "alternate").strip().lower()
        text = _clean_text("".join(child.itertext()))
        candidate = href or text
        if candidate and rel in {"alternate", ""}:
            return candidate
        if candidate and not fallback:
            fallback = candidate
    return fallback


def _parse_feed_date(value: str) -> str:
    value = value.strip()
    if not value:
        return ""
    extracted = extract_date(value)
    if extracted:
        return extracted
    try:
        return parsedate_to_datetime(value).date().isoformat()
    except (TypeError, ValueError, OverflowError):
        pass
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        return ""


def parse_feed_notices(text: str, source: Source, base_url: str) -> list[Notice]:
    root = ET.fromstring(text)
    notices: list[Notice] = []
    for element in root.iter():
        if _local_name(element.tag) not in {"item", "entry"}:
            continue
        title = _child_text(element, {"title"})
        link = _feed_link(element)
        if not title or not link:
            continue
        url = urljoin(base_url, link) if urlparse(base_url).scheme in {"http", "https"} else link
        published_raw = _child_text(
            element, {"pubdate", "published", "updated", "date"}
        )
        summary = _child_text(element, {"description", "summary", "content"})
        notices.append(
            Notice(
                source_id=source.id,
                source_name=source.name,
                title=title,
                url=url,
                published_at=_parse_feed_date(published_raw),
                summary=summary,
            )
        )
    return notices


class _DetailTextParser(HTMLParser):
    _block_tags = {
        "article",
        "div",
        "h1",
        "h2",
        "h3",
        "h4",
        "li",
        "p",
        "section",
        "tr",
    }
    _ignored_tags = {"script", "style", "noscript", "svg"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._ignored_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_name = tag.lower()
        if tag_name in self._ignored_tags:
            self._ignored_depth += 1
        elif not self._ignored_depth and tag_name in self._block_tags:
            self.parts.append("\n")
        elif not self._ignored_depth and tag_name in {"td", "th"}:
            self.parts.append("\t")

    def handle_data(self, data: str) -> None:
        if not self._ignored_depth:
            self.parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag_name = tag.lower()
        if tag_name in self._ignored_tags and self._ignored_depth:
            self._ignored_depth -= 1
        elif not self._ignored_depth and tag_name in self._block_tags:
            self.parts.append("\n")


def html_to_text(text: str) -> str:
    parser = _DetailTextParser()
    parser.feed(text)
    parser.close()
    lines = []
    for raw_line in "".join(parser.parts).splitlines():
        line = _clean_text(raw_line.replace("\t", " "))
        if line:
            lines.append(line)
    return "\n".join(lines)


_DETAIL_LABELS: dict[str, tuple[str, ...]] = {
    "project_code": ("项目编号", "采购编号", "招标编号", "公告编号"),
    "procurement_method": ("采购方式", "招标方式", "交易方式"),
    "purchaser": ("采购人", "采购单位", "招标人", "建设单位"),
    "budget_amount": ("预算金额", "采购预算", "项目预算", "最高限价", "控制价"),
    "award_amount": ("中标金额", "成交金额", "中标价", "成交价", "合同金额"),
    "supplier": ("中标供应商", "成交供应商", "中标人", "成交人", "供应商名称"),
    "deadline": (
        "响应文件提交截止时间",
        "投标截止时间",
        "报名截止时间",
        "递交截止时间",
        "截止时间",
        "开标时间",
    ),
}

_ALL_DETAIL_LABELS = tuple(
    sorted(
        {label for labels in _DETAIL_LABELS.values() for label in labels},
        key=len,
        reverse=True,
    )
)


def _clean_detail_value(value: str) -> str:
    cleaned = _clean_text(value).strip(" ：:；;，,。")
    for label in _ALL_DETAIL_LABELS:
        marker = f" {label}"
        if marker in cleaned:
            cleaned = cleaned.split(marker, 1)[0].strip(" ：:；;，,。")
    return cleaned[:160]


def parse_detail_fields(text: str) -> dict[str, str]:
    """Extract common labelled fields from a notice detail page.

    Values are preserved as published text rather than converted to numbers.
    That avoids silently changing amount units or deadline time zones.
    """

    plain_text = html_to_text(text) if "<" in text and ">" in text else text
    lines = [_clean_text(line) for line in plain_text.splitlines() if _clean_text(line)]
    fields: dict[str, str] = {}

    for field_name, labels in _DETAIL_LABELS.items():
        for label in labels:
            pattern = re.compile(
                rf"{re.escape(label)}\s*(?:为|是)?\s*[:：]?\s*(?P<value>.*)$"
            )
            found = ""
            for index, line in enumerate(lines):
                match = pattern.search(line)
                if not match:
                    continue
                value = _clean_detail_value(match.group("value"))
                if not value and index + 1 < len(lines):
                    value = _clean_detail_value(lines[index + 1])
                if value and value not in _ALL_DETAIL_LABELS:
                    found = value
                    break
            if found:
                fields[field_name] = found
                break
    return fields


def enrich_notice_from_detail(notice: Notice, text: str) -> Notice:
    fields = parse_detail_fields(text)
    for field_name, value in fields.items():
        if value and not getattr(notice, field_name):
            setattr(notice, field_name, value)
    if not notice.summary:
        plain_text = html_to_text(text) if "<" in text and ">" in text else text
        meaningful = [
            _clean_text(line)
            for line in plain_text.splitlines()
            if len(_clean_text(line)) >= 20
        ]
        if meaningful:
            notice.summary = meaningful[0][:300]
    return notice


def parse_notices(text: str, source: Source, base_url: str) -> list[Notice]:
    source_type = source.type
    if source_type == "auto":
        stripped = text.lstrip().casefold()
        source_type = "rss" if stripped.startswith("<?xml") or "<rss" in stripped[:500] or "<feed" in stripped[:500] else "html"
    if source_type in {"rss", "atom"}:
        return parse_feed_notices(text, source, base_url)
    return parse_html_notices(text, source, base_url)
