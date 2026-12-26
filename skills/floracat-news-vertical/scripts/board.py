#!/usr/bin/env python3
"""从一份日报的候选数据生成独立的本地选题页，不执行选题指令。"""
import argparse
import base64
import hashlib
from datetime import date
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from topics import candidates
from themes import DEFAULT_THEME

OPTIONS = (
    ("night", "B 星夜蓝", "本期指定 B 星夜蓝模板。"),
    ("sky", "A 晴空蓝", "本期指定 A 晴空蓝模板。"),
    ("auto", "按内容选择", "仅本期按内容选模板，日常用晴空蓝，技术深度解读用星夜蓝。"),
)
DEFAULT_PROMPT = next(prompt for key, _, prompt in OPTIONS if key == DEFAULT_THEME)


STYLE = """
:root{--ink:#09265b;--blue:#0758d6;--dim:#486187;--line:#ccdeee;--white:#fff}
*{box-sizing:border-box}
body{margin:0;background:var(--white);color:var(--ink);font:16px/1.65 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif;overflow-wrap:anywhere}
.wrap{width:min(1120px,90%);margin:auto}
header{background:linear-gradient(120deg,#06132f,#143b7c);color:white;padding:22px 0 34px}
.brand,.number,.count,time,.source{font-family:"SFMono-Regular",Consolas,"Liberation Mono",monospace;font-variant-numeric:tabular-nums}
.bar,.mast,.about,.meta,.source{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.bar,.mast{justify-content:space-between}
.bar{padding-bottom:16px;border-bottom:1px solid #426599;color:#e1efff;font-size:14px}
.brand{color:#fff;font-size:18px;font-weight:800;letter-spacing:.05em}
.brand:before{display:inline-block;content:"";width:11px;height:11px;background:#4679ff;margin-right:10px}
h1,h2,p{margin:0}
.mast{margin:30px 0 12px;align-items:baseline}
h1{font-size:clamp(28px,4.6vw,54px);line-height:1.2;letter-spacing:-.035em}
h1 span{color:#79dbff}
.count{font-size:14px;color:#d2d5df}
.about{font-size:16px;color:#eceef4}
.picker{display:flex;align-items:center;flex-wrap:wrap;gap:10px 22px;padding:22px 0 0}
.picker[hidden]{display:none}
.picker p{font-size:14px;color:var(--dim)}
.options{display:inline-flex;align-items:stretch;gap:4px;padding:4px;border-radius:12px;background:#eef5ff}
.options label{position:relative;flex:1 0 auto;cursor:pointer}
.options input{position:absolute;opacity:0;inset:0;width:100%;height:100%;margin:0;cursor:pointer}
.options span{display:flex;align-items:center;justify-content:center;gap:8px;border-radius:9px;padding:8px 15px;min-height:42px;font-size:15px;font-weight:600}
.options input:checked+span{background:white;color:var(--blue);box-shadow:inset 0 0 0 1.5px var(--blue),0 2px 6px #16346110}
.options input:focus-visible+span{outline:3px solid #79a4ff;outline-offset:3px}
.options span:before{content:"";width:15px;height:15px;border-radius:50%;box-shadow:inset 0 0 0 1px #22456822}
.options [value=sky]+span:before{background:linear-gradient(145deg,#68baff,#ebf8ff)}
.options [value=night]+span:before{background:linear-gradient(145deg,#071b41,#2356a6)}
.options [value=auto]+span:before{background:linear-gradient(115deg,#87d3ff 50%,#143b7c 50%)}
.guide{display:flex;align-items:center;gap:12px;border-bottom:2px solid var(--ink);padding:14px 0 18px;font-size:15px}
.guide:before{content:"↳";font:700 24px/1 Arial;color:var(--blue)}
article{display:grid;grid-template-columns:78px minmax(0,1fr) 178px;gap:24px 28px;border-bottom:1px solid var(--line);padding:34px 0}
.number{font-size:44px;font-weight:bold;color:var(--blue);line-height:1;letter-spacing:-.055em}
.meta{font-size:14px;color:var(--dim);line-height:1.5}
.category{color:var(--blue);font-weight:700}
h2{font-size:clamp(22px,2.2vw,28px);line-height:1.4;letter-spacing:-.02em;margin:9px 0 10px;text-wrap:pretty}
.summary{color:#414753;line-height:1.8}
.angle{margin-top:15px;padding:1px 0 1px 14px;border-left:3px solid var(--blue);font-weight:600;line-height:1.6}
.angle b{font-size:14px;margin-right:.8em;color:var(--blue);white-space:nowrap}
.actions{display:flex;flex-direction:column;align-items:flex-end;justify-content:flex-start;gap:14px;padding-top:4px}
a{color:var(--ink);text-decoration:underline;text-underline-offset:4px}
.source{font-size:14px;gap:4px;display:inline;text-align:right}
a:hover,summary:hover{color:var(--blue)}
button,summary{font:inherit;cursor:pointer}
button{background:var(--blue);color:white;border:0;font-weight:600;font-size:15px;border-radius:6px;min-height:46px;display:inline-flex;align-items:center;justify-content:center;gap:9px;padding:11px 18px;min-width:144px}
button:hover{background:#073cc2}
button:active{transform:translateY(1px)}
:focus-visible{outline:3px solid #79a4ff;outline-offset:4px}
.command{grid-column:2/-1;margin-top:-12px}
summary{width:fit-content;font-size:13px;color:var(--dim);padding:3px 0}
textarea{display:block;width:100%;font:inherit;color:var(--ink);background:#f2f5fc;border:1px solid #cbd6f1;padding:12px;margin:8px 0;resize:vertical;border-radius:4px}
.notice{font-size:14px;color:var(--blue)}
footer{font-size:14px;color:var(--dim);padding:26px 0 46px}
@media(max-width:850px){
article{grid-template-columns:54px minmax(0,1fr);gap:16px 20px}
.number{font-size:34px}
.actions{grid-column:2;flex-direction:row-reverse;align-items:center;justify-content:space-between}
.source{text-align:left}
.command{margin-top:-5px}
}
@media(max-width:540px){
.wrap{width:calc(100% - 36px)}
header{padding:17px 0 24px}
.brand{font-size:16px}
.bar,.count,.meta{font-size:13px}
.mast{margin:20px 0 10px;gap:8px}
.about,.guide,.summary,.angle{font-size:15px}
.picker{gap:8px;padding-top:16px}
.options{width:100%;gap:1px}
.options span{font-size:14px;padding:7px 3px;gap:5px}
.options span:before{width:12px;height:12px}
.picker p{font-size:13px}
.guide{align-items:flex-start;gap:8px;padding:16px 0}
article{grid-template-columns:minmax(0,1fr);gap:14px;padding:24px 0}
.number{font-size:24px;position:absolute}
.meta{min-height:24px;padding-left:47px;gap:8px}
.actions,.command{grid-column:1}
button{min-width:122px;padding:10px;flex-shrink:0;font-size:14px}
h2{font-size:21px;margin-top:11px}
.command{margin-top:-6px}
}
@media(max-width:350px){.options span:before{display:none}.options span{font-size:13px}}
@media print{header{background:white;color:#111}.bar,.about,.brand,.count{color:#333}.picker,.guide,.actions button,details{display:none}article{break-inside:avoid}}
"""

SCRIPT = """
const picker = document.querySelector('.picker');
function updateCommands() {
  const selected = picker.querySelector('input:checked');
  for (const row of document.querySelectorAll('article')) {
    const field = row.querySelector('textarea');
    field.value = field.dataset.base + selected.dataset.prompt;
    row.querySelector('.notice').textContent = '';
  }
}
picker.addEventListener('change', updateCommands);
updateCommands();
picker.hidden = false;
for (const button of document.querySelectorAll('article button')) {
  button.addEventListener('click', async () => {
    const row = button.closest('article');
    const field = row.querySelector('textarea');
    const notice = row.querySelector('.notice');
    const details = row.querySelector('details');
    const opened = details.open;
    const command = field.value;
    let ok = false;
    try {
      await navigator.clipboard.writeText(command);
      ok = true;
    } catch {
      if (field.value !== command) return;
      details.open = true;
      field.focus();
      field.select();
      field.setSelectionRange(0, field.value.length);
      try { ok = document.execCommand('copy'); } catch {}
      if (ok) {
        details.open = opened;
        button.focus();
      }
    }
    if (field.value === command) {
      notice.textContent = ok ? '已复制。请在 Codex 粘贴并发送。' : '请手动复制选中的口令，再到 Codex 发送。';
    }
  });
}
"""


def value(data, key, required=True):
    field = data.get(key) or ""
    if not isinstance(field, str) or (required and not field.strip()):
        raise ValueError(f"请检查 {key} 字段")
    return " ".join(field.split())


def item_html(item, index, day, report):
    if not isinstance(item, dict):
        raise ValueError(f"第 {index} 条不是有效选题")
    title = value(item, "title_zh")
    url = value(item, "url")
    parsed = urlsplit(url)
    if (parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None
            or re.search(r'[\s\\<>"\x00-\x1f]', url)):
        raise ValueError(f"第 {index} 条缺少有效原文链接")
    published = value(item, "published_at", False)
    date_label = value(item, "date_note", False).rstrip("。") or "发布于"
    if date_label == "arXiv 首次提交日，UTC":
        date_label = "首次提交（UTC）"
    pub = f'<span>{escape(date_label)} {escape(published)}</span>' if published else ""
    command = (f"用 {day.isoformat()} 的「{report}」视频选题页第 {index} 条《{title}》做竖屏视频，"
               "使用 $floracat-news-vertical 和 Flora 音色，生成本地待审样片。")
    return f"""
<article aria-labelledby="title{index}">
  <div class="number">{index:02d}</div>
  <div>
    <div class="meta"><span class="category">{escape(value(item, "category"))}</span>{pub}</div>
    <h2 id="title{index}">{escape(title)}</h2>
    <p class="summary">{escape(value(item, "summary_zh"))}</p>
    <p class="angle"><b>选题切口</b>{escape(value(item, "topic_angle"))}</p>
  </div>
  <div class="actions">
    <button type="button" aria-label="复制第 {index} 条视频口令">
      <svg aria-hidden="true" width="17" height="17" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.5">
        <rect x="6" y="6" width="10" height="10" rx="1.5"/><path d="M3.5 12H2V2h10v1.5"/>
      </svg>复制口令
    </button>
    <a class="source" href="{escape(url)}" target="_blank" rel="noopener noreferrer">{escape(value(item, "source_name"))} ↗</a>
  </div>
  <div class="command">
    <details>
      <summary>查看口令</summary>
      <textarea aria-label="第 {index} 条视频口令" readonly rows="5" data-base="{escape(command)}">{escape(command + DEFAULT_PROMPT)}</textarea>
    </details>
    <div class="notice" role="status" aria-live="polite"></div>
  </div>
</article>"""


def render(digest):
    if not isinstance(digest, dict) or not isinstance(digest.get("items"), list) or not digest["items"]:
        raise ValueError("日报里没有可供选择的条目")
    day = date.fromisoformat(value(digest, "report_date"))
    report = value(digest, "automation_title")
    items = candidates(digest, day)
    rows = "".join(item_html(item, i, day, report) for i, item in enumerate(items, 1))
    choices = "".join(
        f'<label><input type="radio" name="theme" value="{key}" data-prompt="{escape(prompt)}"'
        f'{" checked" if key == DEFAULT_THEME else ""}><span>{escape(label)}</span></label>'
        for key, label, prompt in OPTIONS
    )
    script_hash = base64.b64encode(hashlib.sha256(SCRIPT.encode()).digest()).decode()
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-{script_hash}'; base-uri 'none'; form-action 'none'">
<title>诗与沅方 · 视频选题</title>
<style>{STYLE}</style>
</head>
<body>
<header><div class="wrap">
  <div class="bar"><span class="brand">FLORACAT</span><time datetime="{day.isoformat()}">{day:%Y.%m.%d} 日报</time></div>
  <div class="mast"><h1>诗与沅方 · <span>视频选题</span></h1><span class="count">{len(items):02d} 条候选</span></div>
  <p class="about">来自「{escape(report)}」</p>
</div></header>
<main class="wrap">
  <div class="picker" hidden>
    <strong id="template-label">视频模板</strong>
    <div role="radiogroup" class="options" aria-labelledby="template-label" aria-describedby="template-note">{choices}</div>
    <p id="template-note">默认使用星夜蓝。手动选择只对本期生效。</p>
  </div>
  <noscript>默认使用星夜蓝。可在复制口令后改为晴空蓝或按内容选择。</noscript>
  <p class="guide">选好一条，复制口令后到 Codex 粘贴并发送。复制不会启动制作或发布。</p>
  {rows}
</main>
<footer class="wrap">只列有原文链接的选题，编号按本页顺序排列。页首日期为日报日期，条目发布日期以原文为准。</footer>
<script>{SCRIPT}</script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("digest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.output.suffix.lower() != ".html":
            raise ValueError("输出路径须以 .html 结尾")
        page = render(json.loads(args.digest.read_text(encoding="utf-8-sig")))
        with args.output.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(page)
        print(args.output)
    except FileExistsError:
        parser.error("目标已存在，请指定新的 HTML 文件名")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
