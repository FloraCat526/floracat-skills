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

    def test_direct_topic_offline(self):
        flags = ["--topic", TITLE, "--url", URL, "--summary", "截图中的主张需查原文", "--confirm-video"]
        with patch.object(draft, "deepseek") as send:
            for theme, expected in (([], "night"), (["--theme", "晴空蓝"], "sky"), (["--theme", "auto"], "auto")):
                out = self.root / expected
                draft.main([str(out), *flags, *theme])
                self.assertEqual({p.name for p in out.iterdir()}, {"request.json", "brief.md"})
                data = json.loads((out / "request.json").read_text())
                self.assertEqual(draft.evidence(out)["topic_title"], TITLE)
                self.assertEqual(data["theme"], expected)
                self.assertEqual(data["theme_explicit"], bool(theme))
                self.assertEqual(data["source_urls"], [URL])
                self.assertEqual(data["selection_origin"], "direct_user_request")
                self.assertFalse({"tool_evidence", "report_date", "batch_id", "automation_id"} & data.keys())
                self.assertNotEqual(data["video_format"], "tool_demo")
                brief = (out / "brief.md").read_text()
                for word in (TITLE, URL, "截图中的主张需查原文", "全片固定两行", "我们下期见", "evidence_links"):
                    self.assertIn(word, brief)
            send.assert_not_called()

    def test_direct_topic_guards(self):
        out = self.root / "new"
        fields = ["--topic", TITLE, "--url", URL, "--summary", "选题摘要"]
        confirm = ["--confirm-video"]
        with patch.object(draft, "deepseek") as send:
            for args in (fields, fields[:4] + confirm, fields[:2] + fields[4:] + confirm,
                         fields[:5] + [" "] + confirm, fields + confirm + ["--deepseek"],
                         fields + confirm + ["--theme", "red"], ["--theme", "auto"], confirm,
                         fields[:3] + [URL + "?token=test"] + fields[4:] + confirm):
                with self.subTest(args=args), self.assertRaises(SystemExit):
                    draft.main([str(out), *args])
                self.assertFalse(out.exists())
            for name in ("request.json", "brief.md", draft.LESSON):
                dest = self.root / ("existing-" + name)
                dest.mkdir()
                existing = dest / name
                existing.write_text("保留")
                with self.subTest(name=name), self.assertRaises(SystemExit):
                    draft.main([str(dest), *fields, *confirm])
                self.assertEqual(list(dest.iterdir()), [existing])
                self.assertEqual(existing.read_text(), "保留")
            send.assert_not_called()

    def test_public_url(self):
        for url in (URL, "https://例子.测试/文档", URL + "?id=3#demo",
                    "https://github.com/NVlabs/nanolize/tree/code2video-rally"):
            self.assertTrue(draft.public_url(url), url)
        for url in (None, 4, [], "", "file:///tmp/a", "https://", "https://us:pw@example.org/",
                    "https://localhost", "http://[::1]", "http://127.0.0.1/a", "https://[bad",
                    "https://example.org:65536", "http://example.org:abc", "http://example..org/",
                    URL + " a", URL + "\\b", URL + "?api_key=123", URL + "?%74oken=1",
                    URL + "#access_token=x", URL + "?X-Amz-Signature=1", URL + "?x=1&password=2"):
            with self.subTest(url=url):
                self.assertFalse(draft.public_url(url))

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
                    dict(headline=["只有一行"]), dict(slides=[]), dict(total_seconds=151),
                    dict(publishing_caption="来看看 https://elsewhere.org")):
            with self.subTest(change=bad), self.assertRaises(ValueError):
                draft.validate(example() | bad, draft.evidence(self.root))

    def test_short_interview_duration(self):
        row = draft.evidence(self.root)
        package = example() | dict(headline=["一次关键选择", "团队怎么追回时间？"])
        for seconds in (60, 87, 90, 150):
            with self.subTest(seconds=seconds):
                draft.validate(package | dict(total_seconds=seconds), row)
        for invalid in (0, -1, True, "87", 87.5, 151):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                draft.validate(package | dict(total_seconds=invalid), row)

    def test_two_line_and_legacy_drafts(self):
        row = draft.evidence(self.root)
        draft.validate(example(), row)
        for title, lines, count, seconds in (
                ("看懂 Skydive 前世今生，从苹果的快捷指令讲起", ["看懂 Skydive 前世今生", "从苹果的快捷指令讲起"], 9, 139),
                ("英伟达开源 AI 视频新玩法，用代码生成可编辑的3D世界", ["英伟达开源 AI 视频新玩法", "用代码生成可编辑的3D世界"], 10, 119),
                (TITLE, ["AI 资讯", "工作量如何评估"], 12, 150)):
            package = example() | dict(title=title, headline=lines, total_seconds=seconds)
            slides = package["slides"]
            slides.extend(dict(slides[0], slide_no=i) for i in range(6, count + 1))
            draft.validate(package, row | {"topic_title": title})
        for lines in (["AI\n标题", "测试"], ["一", "二", "三", "四"], ["过长" * 9, "其他"]):
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                draft.validate(example() | dict(headline=lines), row)
        slides.append(dict(slides[0], slide_no=13))
        with self.assertRaises(ValueError):
            draft.validate(package, row)

    def test_evidence_links_only_on_manually_written_slides(self):
        row = draft.evidence(self.root)
        package = example()
        slide = package["slides"][0]
        extra = "https://example.net/demo"
        slide["evidence_links"] = [URL, extra]
        draft.validate(package, row)
        with self.assertRaises(ValueError):
            draft.validate(package, row, allow_evidence_links=False)
        with self.assertRaises(ValueError):
            draft.validate(package | dict(evidence_links=[extra]), row)
        for links in (None, extra, {"url": URL}, [extra, URL + "?signature=abc"], ["file:///tmp/q"]):
            slide["evidence_links"] = links
            with self.subTest(links=links), self.assertRaises(ValueError):
                draft.validate(package, row)
        slide["evidence_links"] = [extra]
        slide["source_urls"] = [extra]
        with self.assertRaises(ValueError):
            draft.validate(package, row)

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
