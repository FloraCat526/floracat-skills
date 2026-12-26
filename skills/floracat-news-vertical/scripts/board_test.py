"""选题页模板选择、手动复制和原始选题校验。"""

import base64
import hashlib
import html
import json
import re
import shutil
import subprocess
import unittest
from unittest.mock import patch

import board
import topics


def fixture():
    moment = "2025-03-02T06:32:00+08:00"
    digest = dict(automation_title=topics.AUTOMATION_TITLE, automation_id=topics.AUTOMATION_ID,
                  collected_at=moment, report_date="2025-03-02", batch_id="00112233-0000-4000-b000-001122334455",
                  item_count=2, items=[])
    for i, title in enumerate(["评测结果", '产品 <说明> & "问答"']):
        url = f"https://example.org/article/{i}"
        digest["items"].append(dict(news_id=hashlib.sha256(url.encode()).hexdigest()[:20],
                                    url=url, source_name="原文", category="资讯", title_zh=title,
                                    summary_zh="摘要", topic_angle="角度", collected_at=moment))
    return digest


class BoardTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(topics, "AUTOMATION_ID", "fixture-task"))

    def test_selection_and_fallback(self):
        digest = fixture()
        before = json.dumps(digest)
        page = board.render(digest)
        self.assertEqual(json.dumps(digest), before)
        self.assertEqual(page.count('name="theme"'), 3)
        self.assertEqual(page.count(" checked>"), 1)
        self.assertRegex(page, r'value="night" data-prompt="本期指定 B 星夜蓝模板。" checked>')
        self.assertIn("<noscript>默认使用星夜蓝", page)
        for _, name, prompt in board.OPTIONS:
            self.assertIn(name, page)
            self.assertIn(prompt, page)
        commands = re.findall(r"<textarea[^>]*>(.*?)</textarea>", page)
        self.assertEqual(len(commands), 2)
        for i, (item, command) in enumerate(zip(digest["items"], commands), 1):
            self.assertIn(f'2025-03-02 的「{topics.AUTOMATION_TITLE}」视频选题页第 {i} 条《{item["title_zh"]}》',
                          html.unescape(command))
            self.assertIn(f'href="{item["url"]}"', page)
            self.assertTrue(command.endswith("本期指定 B 星夜蓝模板。"))
        self.assertNotIn("<说明>", page)
        script = page.split("<script>")[1].split("</script>")[0]
        expected = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        self.assertIn(f"script-src 'sha256-{expected}'", page)

    def test_reject_wrong_source_or_batch(self):
        for key, bad in (("automation_title", "其他日报"), ("report_date", "2025-03-01"),
                         ("automation_id", "other"), ("item_count", 3)):
            with self.assertRaises(ValueError):
                board.render({**fixture(), key: bad})
        for key, bad in (("url", "javascript:foo"), ("url", "https://example.org/unrelated"),
                         ("title_zh", "")):
            digest = fixture()
            digest["items"][0][key] = bad
            with self.assertRaises(ValueError):
                board.render(digest)

    @unittest.skipUnless(shutil.which("node"), "本机没有 Node.js")
    def test_theme_changes_and_copy(self):
        # Use a private fake clipboard, never the actual user's clipboard.
        page = board.render(fixture())
        data = dict(choices=[p for _, _, p in board.OPTIONS],
                    commands=[html.unescape(v) for v in re.findall('data-base="([^"]+)"', page)])
        setup = """
const assert=require("node:assert/strict");
let change, copied, manual=false, active;
const fakePicker={addEventListener:(type,fn)=>{change=fn},querySelector:()=>({dataset:{prompt:active}})};
const rows=commands.map(base=>{
  const field={dataset:{base},focus(){},select(){},setSelectionRange(a,b){this.chosen=this.value.slice(a,b)}};
  const notice={},details={open:false};
  const row={querySelector:s=>({textarea:field,'.notice':notice,details})[s],field,notice,details};
  row.button={closest:()=>row,addEventListener:(type,fn)=>{row.click=fn}};
  return row;
});
const document={querySelector:()=>fakePicker,querySelectorAll:s=>s==='article'?rows:rows.map(r=>r.button),execCommand:()=>false};
const navigator={clipboard:{writeText:async text=>{if(manual)throw Error();copied=text}}};
active=choices[0];
"""
        checks = """
for (const option of [...choices,choices[0]]) {
  active=option;
  change();
  for (const [i,row] of rows.entries()) {
    const expected=commands[i]+option;
    assert.equal(row.field.value,expected);
    assert.equal(row.notice.textContent,'');
    manual=false;await row.click();
    assert.equal(copied,expected);
    assert.match(row.notice.textContent,/已复制/);
    manual=true;await row.click();
    assert.equal(row.details.open,true);
    assert.equal(row.field.chosen,expected);
    assert.match(row.notice.textContent,/手动复制/);
  }
}
"""
        program = ("(async()=>{const {choices,commands}=" + json.dumps(data) + ";\n"
                   + setup + board.SCRIPT + checks + "})().catch(e=>{console.error(e);process.exitCode=1});")
        run = subprocess.run(["node", "-"], input=program, capture_output=True, text=True, timeout=10)
        self.assertEqual(run.returncode, 0, run.stderr)


if __name__ == "__main__":
    unittest.main()
