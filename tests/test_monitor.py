from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from university_procurement_monitor.cli import main
from university_procurement_monitor.config import ConfigError, Rule, Source, load_config
from university_procurement_monitor.matching import dedupe_notices, match_notice
from university_procurement_monitor.models import Notice
from university_procurement_monitor.output import render_markdown
from university_procurement_monitor.parsers import (
    enrich_notice_from_detail,
    parse_detail_fields,
    parse_feed_notices,
    parse_html_notices,
)
from university_procurement_monitor.state import load_state, mark_new, update_state


class ParserTests(unittest.TestCase):
    def test_html_parser_extracts_title_url_and_date(self) -> None:
        source = Source(
            id="demo",
            name="示例来源",
            url="sample.html",
            type="html",
        )
        html = """
        <ul>
          <li><a href="/notices/1.html">示例大学教学服务采购公告</a><span>2026-01-05</span></li>
          <li><a href="/notices/2.html">示例大学实训平台采购公告</a><span>2026-01-06</span></li>
          <li><a href="javascript:void(0)">无效链接</a></li>
        </ul>
        """
        notices = parse_html_notices(html, source, "https://example.edu/procurement/")
        self.assertEqual(len(notices), 2)
        self.assertEqual(notices[0].title, "示例大学教学服务采购公告")
        self.assertEqual(notices[0].url, "https://example.edu/notices/1.html")
        self.assertEqual(notices[0].published_at, "2026-01-05")
        self.assertEqual(notices[1].published_at, "2026-01-06")

    def test_feed_parser_extracts_item(self) -> None:
        source = Source(id="feed", name="示例订阅", url="feed.xml", type="rss")
        xml = """<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0"><channel><item>
          <title>示例学院课程服务成交公告</title>
          <link>https://example.edu/notices/2.html</link>
          <pubDate>Fri, 09 Jan 2026 09:00:00 +0800</pubDate>
          <description>合成示例</description>
        </item></channel></rss>
        """
        notices = parse_feed_notices(xml, source, "https://example.edu/")
        self.assertEqual(len(notices), 1)
        self.assertEqual(notices[0].published_at, "2026-01-09")
        self.assertEqual(notices[0].summary, "合成示例")

    def test_html_parser_uses_title_attribute_and_nearby_summary(self) -> None:
        source = Source(id="demo", name="示例来源", url="sample.html", type="html")
        html = """
        <ul><li>
          <span>教学服务</span>
          <a href="/notices/3.html" title="示例大学课程服务采购公告">查看详情</a>
          <span>2026-01-10</span>
        </li></ul>
        """
        notices = parse_html_notices(html, source, "https://example.edu/")
        self.assertEqual(notices[0].title, "示例大学课程服务采购公告")
        self.assertEqual(notices[0].summary, "教学服务")

    def test_detail_fields_are_extracted_from_table_and_paragraphs(self) -> None:
        html = """
        <h1>示例大学教学服务采购公告</h1>
        <table>
          <tr><th>项目编号</th><td>DEMO-2026-001</td></tr>
          <tr><th>采购方式</th><td>竞争性磋商</td></tr>
          <tr><th>预算金额</th><td>人民币 120 万元</td></tr>
        </table>
        <p>采购人：示例大学</p>
        <p>响应文件提交截止时间：2026年1月20日 09:30</p>
        """
        fields = parse_detail_fields(html)
        self.assertEqual(fields["project_code"], "DEMO-2026-001")
        self.assertEqual(fields["procurement_method"], "竞争性磋商")
        self.assertEqual(fields["budget_amount"], "人民币 120 万元")
        self.assertEqual(fields["purchaser"], "示例大学")
        self.assertEqual(fields["deadline"], "2026年1月20日 09:30")

        notice = Notice("demo", "示例来源", "示例公告", "https://example.edu/1")
        enrich_notice_from_detail(notice, html)
        self.assertEqual(notice.project_code, "DEMO-2026-001")


class MatchingTests(unittest.TestCase):
    def test_rule_matching_and_exclusions(self) -> None:
        rules = [
            Rule(
                id="teaching",
                label="教学服务",
                include_any=["教学服务", "实训平台"],
                exclude_any=["食堂"],
                weight=10,
            )
        ]
        notice = Notice(
            source_id="demo",
            source_name="示例来源",
            title="示例大学实训平台采购公告",
            url="https://example.edu/1",
        )
        match_notice(notice, rules)
        self.assertEqual(notice.matched_rule_ids, ["teaching"])
        self.assertEqual(notice.matched_terms, ["实训平台"])
        self.assertEqual(notice.score, 11)

        excluded = Notice(
            source_id="demo",
            source_name="示例来源",
            title="示例大学食堂教学服务公告",
            url="https://example.edu/2",
        )
        match_notice(excluded, rules)
        self.assertEqual(excluded.matched_rule_ids, [])

    def test_dedupe_keeps_highest_score(self) -> None:
        first = Notice("a", "来源甲", "同一公告", "https://example.edu/1", score=1)
        second = Notice("b", "来源乙", "同一公告", "https://example.edu/1", score=5)
        deduped = dedupe_notices([first, second])
        self.assertEqual(len(deduped), 1)
        self.assertEqual(deduped[0].source_id, "b")


class ConfigAndStateTests(unittest.TestCase):
    def test_invalid_config_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "config.json"
            path.write_text(
                json.dumps({"sources": [], "rules": []}),
                encoding="utf-8",
            )
            with self.assertRaises(ConfigError):
                load_config(path)

    def test_state_round_trip_marks_seen_notice(self) -> None:
        notice = Notice(
            source_id="demo",
            source_name="示例来源",
            title="示例公告",
            url="https://example.edu/notice",
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            update_state(state_path, [notice], {})
            state = load_state(state_path)
            mark_new([notice], state)
            self.assertFalse(notice.is_new)


class PaginationAndCliTests(unittest.TestCase):
    def test_source_urls_include_following_pages(self) -> None:
        source = Source(
            id="demo",
            name="示例来源",
            url="https://example.edu/list.html",
            pages=3,
            page_url_template="https://example.edu/list_{page}.html",
        )
        self.assertEqual(
            source.urls(),
            [
                "https://example.edu/list.html",
                "https://example.edu/list_2.html",
                "https://example.edu/list_3.html",
            ],
        )

    def test_pagination_requires_page_placeholder(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "config.json"
            path.write_text(
                json.dumps(
                    {
                        "sources": [
                            {
                                "id": "demo",
                                "name": "示例来源",
                                "url": "https://example.edu/list.html",
                                "pages": 2,
                                "page_url_template": "https://example.edu/list.html",
                            }
                        ],
                        "rules": [
                            {"id": "rule", "include_any": ["教学服务"]}
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ConfigError):
                load_config(path)

    def test_cli_pagination_filters_and_detail_enrichment(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "details").mkdir()
            (root / "page1.html").write_text(
                """
                <ul>
                  <li><a href="/notices/old.html">示例大学教学服务采购公告</a>
                  <span>2025-12-31</span></li>
                  <li><a href="/notices/new.html">示例大学实训平台软件采购公告</a>
                  <span>2026-01-06</span></li>
                </ul>
                """,
                encoding="utf-8",
            )
            (root / "page2.html").write_text(
                """
                <ul><li><a href="/notices/other.html">示例大学食堂服务公告</a>
                <span>2026-01-07</span></li></ul>
                """,
                encoding="utf-8",
            )
            (root / "details" / "new.html").write_text(
                """
                <h1>示例大学实训平台软件采购公告</h1>
                <p>项目编号：DEMO-2026-002</p>
                <p>最高限价：人民币 260 万元</p>
                <p>投标截止时间：2026-01-28 10:00</p>
                """,
                encoding="utf-8",
            )
            config_path = root / "config.json"
            output_path = root / "output.json"
            config_path.write_text(
                json.dumps(
                    {
                        "request_delay_seconds": 0,
                        "url_rewrites": [
                            {
                                "from_prefix": "https://example.edu/notices/",
                                "to_prefix": "details/",
                            }
                        ],
                        "sources": [
                            {
                                "id": "demo",
                                "name": "示例来源",
                                "url": "page1.html",
                                "base_url": "https://example.edu/procurement/",
                                "type": "html",
                                "pages": 2,
                                "page_url_template": "page{page}.html",
                            }
                        ],
                        "rules": [
                            {
                                "id": "teaching",
                                "label": "教学服务",
                                "include_any": ["教学服务", "实训平台"],
                                "weight": 10,
                            },
                            {
                                "id": "software",
                                "label": "软件采购",
                                "include_any": ["软件采购"],
                                "weight": 8,
                            },
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            with contextlib.redirect_stderr(io.StringIO()):
                exit_code = main(
                    [
                        "check",
                        "--config",
                        str(config_path),
                        "--format",
                        "json",
                        "--output",
                        str(output_path),
                        "--since",
                        "2026-01-01",
                        "--min-score",
                        "15",
                        "--fetch-details",
                    ]
                )
            self.assertEqual(exit_code, 0)
            payload = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertEqual(len(payload), 1)
            self.assertEqual(payload[0]["project_code"], "DEMO-2026-002")
            self.assertEqual(payload[0]["budget_amount"], "人民币 260 万元")
            self.assertEqual(payload[0]["deadline"], "2026-01-28 10:00")


class OutputTests(unittest.TestCase):
    def test_markdown_escapes_pipes(self) -> None:
        notice = Notice(
            source_id="demo",
            source_name="示例|来源",
            title="示例|公告",
            url="https://example.edu/notice",
            matched_rule_labels=["教学服务"],
            matched_terms=["教学服务"],
            score=11,
        )
        rendered = render_markdown([notice])
        self.assertIn("示例\\|来源", rendered)
        self.assertIn("示例\\|公告", rendered)


if __name__ == "__main__":
    unittest.main()
