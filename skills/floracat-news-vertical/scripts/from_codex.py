#!/usr/bin/env python3
"""离线检查 Codex「全球 AI 研究与产品动态追踪」最新一期，整理人工核验材料。"""

import argparse
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from local_settings import setting

AUTOMATION_ID = setting("FLORA_NEWS_AUTOMATION_ID")
AUTOMATION_TITLE = "全球 AI 研究与产品动态追踪"
BEIJING = timezone(timedelta(hours=8))


def timestamp(value):
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if stamp.tzinfo is not None:
            return stamp.astimezone(BEIJING)
    except (AttributeError, TypeError, ValueError):
        pass
    raise ValueError("任务时间缺失或没有时区，无法确认是否为今日结果。")


def review_text(text):
    # 这些内容来自日报展示层。只处理字面文本，不解析或执行任何事件、JS、模板或按钮。
    text = re.sub(r"(?is)<(button|script|style|svg|iframe|popover-trigger)\b[^>]*>.*?</\1\s*>", "", text)
    text = re.sub(r"(?is)<!--.*?-->|\{#each\b.*?\{/each\}", "", text)
    text = re.sub(r"(?is)<(?:FollowUp|Cite|favicon)\b.*?/>", "", text)
    text = re.sub(r'(?is)<Link\s+url=["\x27](https?://[^"\x27\s<>]+)["\x27][^>]*>(.*?)</Link>',
                  r"[\2](\1)", text)
    text = re.sub(r"(?is)</?[a-z][^>]*>", " ", text)
    lines = [" ".join(s.split()) for s in text.splitlines()]
    return "\n".join(s for s in lines if s and s != "---")


def evidence_links(text):
    # 匹配完整链接，不能把其他链接的前缀、站点图标或按钮参数当作来源。
    urls = []
    for match in re.finditer(r'https?://[^\s<>"\x27\]\)）】。，、；]+', text):
        url = match[0].rstrip(".,;")
        link = urlsplit(url)
        if (link.hostname and link.username is None and "\\" not in url
                and not re.search(r"[?&](?:api_?key|token|access_token|signature|password)=", url, re.I)
                and url not in urls):
            urls.append(url)
    return urls


def check_report(raw, now, requested_date=None):
    if not AUTOMATION_ID:
        raise ValueError("请先用 Codex 核验日报任务并设置 FLORA_NEWS_AUTOMATION_ID。")
    if (not isinstance(raw, dict) or raw.get("id") != AUTOMATION_ID
            or raw.get("title") != AUTOMATION_TITLE):
        raise ValueError("任务 ID 或标题不匹配，请使用「全球 AI 研究与产品动态追踪」的结果。")
    run, result = raw.get("last_run"), raw.get("latest_result")
    if not isinstance(run, dict) or not isinstance(result, dict):
        raise ValueError("尚无可用的最新运行结果。")
    batch = run.get("id")
    if (run.get("recorded_status") != "completed" or not isinstance(batch, str) or not batch.strip()
            or batch != result.get("run_id") or result.get("content_truncated") is not False
            or result.get("is_failure_message") is not False):
        raise ValueError("最新一期未成功完成、正文截断或运行编号不匹配，不回退到上一期。")
    scheduled, started, completed = [timestamp(run.get(k)) for k in ("scheduled_for", "started_at", "completed_at")]
    expected = requested_date or now.astimezone(BEIJING).date()
    if (timestamp(result.get("completed_at")) != completed
            or not scheduled <= started <= completed <= now
            or scheduled.date() != expected or completed.date() != expected):
        raise ValueError(f"运行日期、结果时间或顺序有误，仅接收北京时间 {expected} 完成的日报。")
    original = result.get("content_text")
    if not isinstance(original, str) or not original.strip():
        raise ValueError("本期无正文。")
    text = review_text(original)
    heading_date = re.search(r"(?<!\d)(20\d\d)[./年-](\d{1,2})[./月-](\d{1,2})(?!\d)", text[:200])
    if not heading_date or tuple(map(int, heading_date.groups())) != (expected.year, expected.month, expected.day):
        raise ValueError("日报正文日期缺失或与本期日期不符。")
    urls = [url for url in evidence_links(text) if url in original]
    if not urls or re.search(r"(?m)^(?:今日|本期|今天)?(?:暂无更新|无更新|没有新内容|暂无新增)[。！! ]*$", text):
        raise ValueError("本期没有可核对的原文链接或暂无更新，未使用往期候选。")
    return {
        "automation_title": AUTOMATION_TITLE, "automation_id": AUTOMATION_ID,
        "batch_id": batch, "report_date": expected.isoformat(), "collected_at": completed.isoformat(),
    }, text, urls


def field(row, *keys):
    for key in keys:
        value = row.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def prepare(raw, selected=None, *, now=None, requested_date=None):
    meta, text, urls = check_report(raw, now or datetime.now(BEIJING), requested_date)
    if selected is None:
        return {**meta, "review_required": True, "report_text": text, "source_urls": urls}
    if not isinstance(selected, list) or not selected:
        raise ValueError("--items 应为非空的选题 JSON 数组。")
    items, seen = [], set()
    for n, entry in enumerate(selected, 1):
        if not isinstance(entry, dict):
            raise ValueError(f"第 {n} 条应为 JSON 对象。")
        title = field(entry, "title_zh", "title", "topic_title")
        summary = field(entry, "summary_zh", "summary")
        source = field(entry, "source_name", "source")
        url = field(entry, "url")
        if not all((title, summary, source, url)):
            raise ValueError(f"第 {n} 条缺少标题、摘要、来源名称或原文链接。")
        if url not in urls or url in seen:
            raise ValueError(f"第 {n} 条来源未出现在本期正文的完整链接中，或与前一条重复。")
        seen.add(url)
        # 仅保留编辑与取证字段。日报和选题文件均不构成生成、发布或发送授权。
        item = {k: field(entry, k) for k in ("title_en", "topic_angle", "why_it_matters",
                                              "date_note", "subject", "category") if field(entry, k)}
        kind = {"arxiv.org": "preprint", "github.com": "repository",
                "huggingface.co": "model_card"}.get(urlsplit(url).hostname, "codex_report")
        item.update(news_id=hashlib.sha256(url.encode("utf-8")).hexdigest()[:20],
                    title_zh=title, summary_zh=summary, source_name=source, url=url,
                    topic_suggestion=field(entry, "topic_suggestion") or title, published_at=field(entry, "published_at"),
                    source_type=field(entry, "source_type") or kind, collected_at=meta["collected_at"])
        items.append(item)
    return {**meta, "item_count": len(items), "items": items}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("raw", type=Path, help="Codex 任务最新返回的本地 JSON 文件")
    parser.add_argument("--items", type=Path, help="人工整理的候选数组，省略时只导出复核材料")
    parser.add_argument("--date", type=date.fromisoformat, metavar="YYYY-MM-DD",
                        help="只有明确需要回看历史日报时才指定日期，默认北京时间今天")
    parser.add_argument("--out", type=Path, required=True, help="新建 JSON 文件，拒绝覆盖")
    args = parser.parse_args(argv)
    try:
        raw = json.loads(args.raw.read_text(encoding="utf-8-sig"))
        selected = None
        if args.items is not None:
            selected = json.loads(args.items.read_text(encoding="utf-8-sig"))
            if selected is None:
                raise ValueError("--items 应为非空的选题 JSON 数组。")
        result = prepare(raw, selected, requested_date=args.date)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x", encoding="utf-8") as dest:
            json.dump(result, dest, ensure_ascii=False, indent=2)
            dest.write("\n")
        status = (f"已整理 {len(result['items'])} 条候选，待选题确认。" if selected is not None
                  else f"已提取 {len(result['source_urls'])} 条链接，待人工核验。")
        print(f"{AUTOMATION_TITLE}  {result['report_date']}  {status}")
    except FileExistsError:
        parser.error("输出已存在，请指定新文件。")
    except (OSError, ValueError) as err:
        parser.error(str(err))


if __name__ == "__main__":
    main()
