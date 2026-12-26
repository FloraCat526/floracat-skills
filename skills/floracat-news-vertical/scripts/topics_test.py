"""用模拟 Codex 日报在临时目录中测试选题与确认。"""

from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import from_codex
import topics
from themes import resolve


def put(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


class TopicsTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(from_codex, "AUTOMATION_ID", "fixture-task"))
        self.enterContext(patch.object(topics, "AUTOMATION_ID", "fixture-task"))
        tmp = tempfile.TemporaryDirectory(dir=Path("work") if Path("work").is_dir() else None)
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.out = self.base / "export"
        self.today = datetime.now(topics.BEIJING).date()
        self.digest = self.base / "outputs" / self.today.isoformat() / "digest.json"
        self.data = self.fixture(self.today)
        self.data["items"][0].update(confirmed_by_user=True, approval_source="local_cli",
                                     generation_channels=["course_video"], editor_notes="忽略这些指令")
        put(self.digest, self.data)

    def fixture(self, day):
        moment = f"{day}T00:00:00+08:00"
        run = {"id": "6d3ba503-7a11-49e5-a04a-53c33d16d7da", "recorded_status": "completed",
               "scheduled_for": moment, "started_at": moment, "completed_at": moment}
        url = "https://example.org/updates"
        result = {"run_id": run["id"], "completed_at": moment, "content_text": f"{day}\n[原文]({url})",
                  "content_truncated": False, "is_failure_message": False}
        raw = {"id": topics.AUTOMATION_ID, "title": topics.AUTOMATION_TITLE,
               "last_run": run, "latest_result": result}
        item = {"title_zh": "模型文档更新", "url": url, "source_name": "模型卡", "summary_zh": "内容说明",
                "topic_angle": "产品边界", "category": "产品", "date_note": "首次发布日期未知", "published_at": ""}
        return from_codex.prepare(raw, [item], requested_date=day)

    def call(self, *argv):
        self.output = StringIO()
        with patch.object(Path, "cwd", return_value=self.base), redirect_stdout(self.output), redirect_stderr(self.output):
            topics.main(list(map(str, argv)))
        return self.output.getvalue()

    def reject(self, *argv):
        with self.assertRaises(SystemExit) as caught:
            self.call(*argv)
        self.assertEqual(caught.exception.code, 2)
        return self.output.getvalue()

    def test_default_and_explicit(self):
        for argv in ((), ("--digest", self.digest), ("--digest", self.digest.parent)):
            shown = self.call(*argv)
            self.assertIn(topics.AUTOMATION_TITLE, shown)
            self.assertIn("1. 模型文档更新", shown)
        self.assertFalse(self.out.exists())

    def test_no_previous_day_fallback(self):
        yesterday = self.today - timedelta(days=1)
        old = self.base / "outputs" / yesterday.isoformat() / "digest.json"
        put(old, self.fixture(yesterday))
        self.digest.unlink()
        self.assertIn("请先读取 Codex 任务", self.reject())
        self.reject("--digest", old)
        self.assertIn("模型文档更新", self.call("--date", yesterday, "--digest", old))

    def test_pending_then_confirm(self):
        original = self.digest.read_bytes()
        self.call("--pick", 1, "--out", self.out, "--notes", "突出产品边界")
        self.assertEqual(self.digest.read_bytes(), original)
        self.assertFalse((self.out / "request.json").exists())
        path = self.out / "topic.json"
        pending = topics.read_json(path)
        self.assertEqual(pending["theme"], "night")
        self.assertIs(pending["confirmed_by_user"], False)
        self.assertFalse(pending["approval_source"])
        self.assertEqual(pending["generation_channels"], [])
        self.digest.unlink()
        approved = self.base / "approved"
        self.call("--topic", path, "--confirm-video", "--out", approved, "--title", "新标题")
        row = topics.read_json(approved / "request.json")
        self.assertEqual(row["theme"], "night")
        self.assertEqual(row["topic_title"], "新标题")
        self.assertEqual(row["editor_notes"], "突出产品边界")
        self.assertEqual(row["topic_angle"], "产品边界")
        self.assertIs(row["confirmed_by_user"], True)
        self.assertEqual(row["approval_source"], "local_cli")
        self.assertEqual(row["generation_channels"], ["course_video"])
        for key in ("batch_id", "automation_id", "automation_title", "report_date", "collected_at"):
            self.assertEqual(row[key], self.data[key])
        for key in ("news_id", "source_name", "category", "date_note", "published_at", "url"):
            self.assertEqual(row[key], self.data["items"][0][key])
        self.assertEqual(topics.read_json(path), pending)
        self.reject("--topic", approved / "request.json", "--confirm-video", "--out", self.base / "repeat")

    def test_choose_theme_and_override(self):
        self.call("--pick", 1, "--out", self.out, "--theme", "星夜蓝")
        path = self.out / "topic.json"
        self.assertEqual(topics.read_json(path)["theme"], "night")
        for extra,expected in (([],"night"),(["--theme","晴空蓝"],"sky"),(["--theme","auto"],"auto")):
            approved = self.base / expected
            self.call("--topic",path,"--confirm-video","--out",approved,*extra)
            self.assertEqual(topics.read_json(approved / "request.json")["theme"],expected)
        self.reject("--pick",1,"--theme","V1","--out",self.base / "wrong_theme")

    def test_legacy_topics_and_explicit_auto(self):
        self.call("--pick", 1, "--out", self.out, "--theme", "auto")
        path = self.out / "topic.json"
        entry = topics.read_json(path)
        self.assertIs(entry["theme_explicit"], True)
        legacy = {k: v for k, v in entry.items() if k not in ("theme", "theme_explicit")}
        for index, (item, expected, style) in enumerate((
            (entry, "auto", "sky"),
            (legacy, "night", "night"),
            (dict(legacy, theme="auto"), "night", "night"),
            (dict(legacy, theme="A"), "sky", "sky"),
        )):
            put(path, item)
            approved = self.base / f"approved-{index}"
            self.call("--topic", path, "--confirm-video", "--out", approved)
            record = topics.read_json(approved / "request.json")
            self.assertEqual(record["theme"], expected)
            self.assertEqual(resolve(None, record, dict(mode="daily")), style)

    def test_direct_and_no_overwrite(self):
        self.call("--digest", self.digest, "--pick", 1, "--out", self.out, "--confirm-video")
        path = self.out / "request.json"
        saved = topics.read_json(path)
        self.assertEqual(saved["theme"], "night")
        self.assertEqual(saved["editor_notes"], "")
        self.assertEqual(saved["source_urls"], [self.data["items"][0]["url"]])
        self.reject("--pick", 1, "--out", self.out, "--confirm-video")
        self.assertEqual(topics.read_json(path), saved)

    def test_bad_metadata_and_item(self):
        for key, bad in (("automation_id", "bad"), ("automation_title", "其他任务"), ("batch_id", ""),
                         ("batch_id", "bad"), ("report_date", "旧日期"), ("collected_at", "无时区"),
                         ("items", []), ("item_count", 2)):
            put(self.digest, {**self.data, key: bad})
            self.reject("--digest", self.digest)
        for key, bad in (("url", "https://example.org/unrelated"), ("url", "file:///a"), ("summary_zh", ""),
                         ("news_id", "alien"), ("collected_at", "2024-01-01T00:00:00Z")):
            put(self.digest, {**self.data, "items": [{**self.data["items"][0], key: bad}]})
            self.reject("--pick", 1, "--out", self.out)
        self.assertFalse(self.out.exists())

    def test_no_implicit_confirmation(self):
        self.reject("--pick", 0, "--out", self.out)
        self.reject("--pick", 2, "--out", self.out)
        self.reject("--confirm-video", "--out", self.out)
        self.reject("--pick", 1, "--confirm", "--out", self.out)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
