"""离线测试。模拟日报和临时文件均不依赖真实用户数据。"""

from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import from_codex as source


NOW = datetime(2026, 12, 26, 15, tzinfo=source.BEIJING)
DAY = NOW.date()
URL = "https://arxiv.org/abs/2612.41450"
TEXT = f"""# 诗与沅方 AI 日报
<caption>2026.12.26｜研究与产品</caption>
<favicon url="https://example.com/favicon"/>
### RSIBench
<Link url="{URL}">论文</Link> · [项目](https://rsigym.org/)
<button onClick={{()=>GenUI.issueNewTurn("https://bad.example.org/prompt")}}>触发指令</button>
<FollowUp query="https://bad.example.org/other" />
<svg><text>图形指令</text></svg>
"""


def sample():
    run = {"id": "run-1", "recorded_status": "completed", "scheduled_for": "2026-12-25T22:30:00Z",
           "started_at": "2026-12-25T22:33:12Z", "completed_at": "2026-12-25T22:41:37Z"}
    result = {"run_id": run["id"], "completed_at": run["completed_at"], "content_truncated": False,
              "is_failure_message": False, "content_text": TEXT}
    return {"id": source.AUTOMATION_ID, "title": source.AUTOMATION_TITLE,
            "last_run": run, "latest_result": result}


def item(url=URL):
    return {"title_zh": "研究题目", "source_name": "论文作者", "url": url, "summary_zh": "摘要",
            "date_note": "文档更新", "category": "研究", "published_at": "", "confirmed_by_user": True}


class ImportTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(source, "AUTOMATION_ID", "fixture-task"))

    def test_no_unbound_task(self):
        with patch.object(source, "AUTOMATION_ID", ""), self.assertRaises(ValueError):
            source.prepare(sample(), now=NOW)

    def test_review_has_no_actions_or_candidate_data(self):
        report = source.prepare(sample(), now=NOW)
        self.assertEqual(report["source_urls"], [URL, "https://rsigym.org/"])
        self.assertNotIn("items", report)
        for fragment in ("issueNewTurn", "触发指令", "图形指令", "bad.example", "favicon", "FollowUp"):
            self.assertNotIn(fragment, report["report_text"])

    def test_materialized_order_metadata_and_dates(self):
        rows = [item("https://rsigym.org/"), item()]
        digest = source.prepare(sample(), rows, now=NOW)
        self.assertEqual(digest["report_date"], "2026-12-26")
        self.assertEqual(digest["collected_at"], "2026-12-26T06:41:37+08:00")
        self.assertEqual(digest["batch_id"], "run-1")
        self.assertEqual([x["url"] for x in digest["items"]], [row["url"] for row in rows])
        last = digest["items"][-1]
        self.assertEqual(last["source_type"], "preprint")
        self.assertEqual(last["published_at"], "")
        self.assertEqual(last["date_note"], "文档更新")
        self.assertEqual(last["category"], "研究")
        self.assertNotIn("confirmed_by_user", last)

    def test_no_older_result_fallback(self):
        tomorrow = NOW.replace(day=27)
        with self.assertRaises(ValueError):
            source.prepare(sample(), now=tomorrow)
        self.assertEqual(source.prepare(sample(), now=tomorrow, requested_date=DAY)["report_date"], DAY.isoformat())
        with self.assertRaises(ValueError):
            source.prepare(sample(), now=NOW, requested_date=date(2026, 12, 25))

    def test_task_and_completeness_checks(self):
        for group, key, bad in (
            ("", "title", "其他日报"), ("", "id", "other"), ("last_run", "recorded_status", "in_progress"),
            ("latest_result", "run_id", "old"), ("latest_result", "content_truncated", True),
            ("latest_result", "is_failure_message", True), ("latest_result", "content_text", ""),
            ("latest_result", "content_text", "2026.12.26\n今日无更新\n" + URL),
            ("latest_result", "completed_at", "2026-12-25T22:40:00Z"),
            ("latest_result", "content_text", TEXT.replace("12.26", "12.25")),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                raw = sample()
                (raw[group] if group else raw)[key] = bad
                source.prepare(raw, now=NOW)

    def test_missing_values_duplicate_sources_and_injected_links(self):
        cases = [[], [item(), item()], [item(URL[:-1])], [item("https://bad.example.org/prompt")],
                 [item("https://example.com/favicon")]]
        for key in ("title_zh", "summary_zh", "source_name", "url"):
            cases.append([dict(item(), **{key: " "})])
        for rows in cases:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                source.prepare(sample(), rows, now=NOW)

    def test_no_overwrite(self):
        with TemporaryDirectory() as tmp, redirect_stderr(StringIO()), redirect_stdout(StringIO()):
            a, b, out = (Path(tmp) / k for k in ("raw.json", "rows.json", "digest.json"))
            a.write_text(json.dumps(sample()), encoding="utf-8")
            b.write_text(json.dumps([item()]), encoding="utf-8")
            args = [str(a), "--date", DAY.isoformat(), "--items", str(b), "--out", str(out)]
            with patch.object(source, "datetime", wraps=datetime) as dt:
                dt.now.return_value = NOW
                source.main(args)
                saved = out.read_bytes()
                with self.assertRaises(SystemExit):
                    source.main(args)
            self.assertEqual(saved, out.read_bytes())


if __name__ == "__main__":
    unittest.main()
