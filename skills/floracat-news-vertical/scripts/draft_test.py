"""本地测试。替换 API 客户端，不读取真实密钥或连接网络。"""

import contextlib
import io
import json
import os
from importlib.util import find_spec
from pathlib import Path
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch

import draft


URL = "https://example.org/article"
TITLE = "先看工作做成了多少"
KEY = "fixture-no-real-credential"


def example():
    return dict(title=TITLE, series_name="诗与沅方", episode="工作量", summary="测试流程",
                total_seconds=100, aspect_ratio="9:16", voice="自然", publishing_caption="待审",
                source_urls=[URL], headline=["一条新消息值多少钱", "做完交给谁来检查", "先看工作做成了多少"],
                slides=[dict(slide_no=i, layout="facts", eyebrow="举例", title="把例子说清",
                             subtitle="试着数一数", bullets=["第一步", "第二步"], narration="举个例子。",
                             motion="focus", source_urls=[URL]) for i in range(1, 6)])


optional_api = unittest.skipUnless(
    all(find_spec(name) for name in ("openai", "httpx", "dotenv", "ip_studio")),
    "仅在安装了可选的 FloraTeam 写稿依赖时测试模拟 API",
)


class DraftTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.request = self.root / "request.json"
        self.target = self.root / draft.LESSON
        self.write_request()
        self.log = io.StringIO()
        self.enterContext(contextlib.redirect_stdout(self.log))
        self.enterContext(contextlib.redirect_stderr(self.log))
        self.enterContext(patch.object(draft, "TEAM", self.root))
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError("禁止联网")))

    def write_request(self, **updates):
        row = dict(confirmed_by_user=True, approval_source="local_cli", generation_channels=["course_video"],
                   topic_title=TITLE, summary_zh="一条待核实的消息", url=URL, unrelated_field="omit-this")
        self.request.write_text(draft.as_json(row | updates), encoding="utf-8")

    def run_cli(self, *args):
        draft.main([str(self.root), *args])

    def test_guard(self):
        with patch.object(draft, "deepseek") as send:
            for change in (dict(confirmed_by_user=1), dict(confirmed_by_user="true"),
                           dict(approval_source="manual"), dict(generation_channels="course_video"),
                           dict(generation_channels=["wechat"]), dict(topic_title=" "),
                           dict(url="file:///tmp"), dict(url="https://admin@example.org"),
                           dict(url=URL+"?access_token=123"), dict(summary_zh=" "),
                           dict(source_urls=[URL, "https://elsewhere.org"]),
                           dict(video_format="tool_demo")):
                with self.subTest(change=change), self.assertRaises(SystemExit):
                    self.write_request(**change)
                    self.run_cli("--deepseek")
            send.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), [self.request])

    def test_offline(self):
        with patch.object(draft, "deepseek") as send:
            for source in ("local_cli", "website_ai_news_radar", "feishu"):
                self.write_request(approval_source=source, generation_channels=["wechat", "course_video"],
                                   summary_zh="", editor_notes="请核实日期。")
                draft.evidence(self.root)
            self.run_cli()
            brief = (self.root / "brief.md").read_text()
            for word in (TITLE, URL, "请核实日期。", draft.LESSON):
                self.assertIn(word, brief)
            self.assertNotIn("omit-this", brief)
            self.assertFalse(self.target.exists())
            send.assert_not_called()

    def test_existing_lesson(self):
        self.target.write_text("保留原稿")
        with patch.object(draft, "deepseek") as send, self.assertRaises(SystemExit):
            self.run_cli("--deepseek")
        send.assert_not_called()
        self.assertEqual(self.target.read_text(), "保留原稿")

    def test_content_rules(self):
        for bad in (dict(title="换题"), dict(aspect_ratio="16:9"), dict(source_urls=[]),
                    dict(headline=["只有一行"]), dict(slides=[]), dict(total_seconds=150),
                    dict(publishing_caption="来看看 https://elsewhere.org")):
            with self.subTest(change=bad), self.assertRaises(ValueError):
                draft.validate(example() | bad, draft.evidence(self.root))

    def fake_api(self, result):
        (self.root / ".env").write_text(f"DEEPSEEK_API_KEY={KEY}\nDEEPSEEK_BASE_URL=http://example.org")
        create = AsyncMock(return_value=NS(choices=[NS(message=NS(content=json.dumps(result)))]))
        factory = self.enterContext(patch("openai.AsyncOpenAI", return_value=NS(chat=NS(completions=NS(create=create)))))
        return factory, create

    @optional_api
    def test_schema_and_endpoint(self):
        before = os.getenv("DEEPSEEK_API_KEY")
        factory, create = self.fake_api(example())
        self.run_cli("--deepseek")
        self.assertEqual(factory.call_args.kwargs["base_url"], "https://api.deepseek.com")
        self.assertEqual(factory.call_args.kwargs["api_key"], KEY)
        self.assertEqual(os.getenv("DEEPSEEK_API_KEY"), before)
        self.assertEqual(create.await_count, 1)
        messages = create.await_args.kwargs["messages"]
        self.assertIn("VerticalPackage", messages[0]["content"])
        self.assertNotIn("omit-this", str(messages))
        self.assertEqual(json.loads(self.target.read_text()), example())
        self.assertNotIn(KEY, self.log.getvalue() + str(messages) + self.target.read_text())

    @optional_api
    def test_wrong_source_no_write(self):
        package = example()
        package["slides"][1]["source_urls"] = ["https://elsewhere.org/"]
        self.fake_api(package)
        with self.assertRaises(SystemExit):
            self.run_cli("--deepseek")
        self.assertFalse(self.target.exists())

    @optional_api
    def test_error_redaction(self):
        _, create = self.fake_api(example())
        create.side_effect = RuntimeError(KEY)
        with self.assertRaises(SystemExit):
            self.run_cli("--deepseek")
        self.assertNotIn(KEY, self.log.getvalue())
        self.assertFalse(self.target.exists())


if __name__ == "__main__":
    unittest.main()
