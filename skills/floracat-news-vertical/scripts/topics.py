#!/usr/bin/env python3
"""从 Codex「全球 AI 研究与产品动态追踪」日报选择一条视频选题。仅在本地读写。"""

import argparse
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from themes import DEFAULT_THEME, normalize, saved_theme
from from_codex import AUTOMATION_ID, AUTOMATION_TITLE, BEIJING, field, timestamp


def read_json(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("输入文件应为 JSON 对象。")
    return data


def display(value):
    return " ".join("".join(c if c.isprintable() else " " for c in value).split())


def digest_path(specified, expected):
    path = specified.expanduser() if specified else Path.cwd() / "outputs" / expected.isoformat() / "digest.json"
    if path.is_dir():
        path /= "digest.json"
    if not path.is_file():
        raise ValueError(f"未找到 {expected} 日报，请先读取 Codex 任务「{AUTOMATION_TITLE}」并整理 digest.json。")
    return path


def provenance(record, expected):
    if not AUTOMATION_ID:
        raise ValueError("请先用 Codex 核验日报任务并设置 FLORA_NEWS_AUTOMATION_ID。")
    if record.get("automation_title") != AUTOMATION_TITLE or record.get("automation_id") != AUTOMATION_ID:
        raise ValueError("日报的任务标题或 ID 与指定的 Codex 任务不符。")
    batch = field(record, "batch_id")
    try:
        if str(UUID(batch)) != batch:
            raise ValueError
    except ValueError:
        raise ValueError("日报缺少有效的 Codex 运行批次 ID。") from None
    collected = timestamp(record.get("collected_at"))
    if (record.get("report_date") != expected.isoformat() or collected.date() != expected
            or collected > datetime.now(BEIJING)):
        raise ValueError(f"日报日期或完成时间与北京时间 {expected} 不符，不回退到其他日期。")
    return dict(automation_title=AUTOMATION_TITLE, automation_id=AUTOMATION_ID,
                batch_id=batch, report_date=expected.isoformat(), collected_at=collected.isoformat())


def selection(item):
    """保留原文和编辑字段。输入文件中的任何确认标志、生成渠道和备注均不构成授权。"""
    url = field(item, "url")
    link = urlsplit(url)
    if (link.scheme not in ("http", "https") or not link.hostname or link.username is not None
            or link.port == 0 or re.search(r'[\s\\<>"\x00-\x1f]', url)
            or re.search(r"[?&](?:access_token|token|api_?key|signature|password)=", url, re.I)):
        raise ValueError("选题缺少有效的 HTTP(S) 公开原文链接。")
    if field(item, "news_id") != hashlib.sha256(url.encode("utf-8")).hexdigest()[:20]:
        raise ValueError("选题 ID 与原文链接不匹配，请重新核对日报。")
    row = {key: field(item, key) for key in (
        "news_id", "source_name", "source_type", "subject", "published_at", "category", "date_note",
        "collected_at", "topic_suggestion", "why_it_matters", "title_zh", "title_en", "summary_zh",
    )}
    if not all(row[k] for k in ("title_zh", "summary_zh", "source_name")):
        raise ValueError("选题应有标题、摘要和来源名称。")
    row.update(topic_title=row["topic_suggestion"] or row["title_zh"],
               topic_angle=field(item, "topic_angle", "why_it_matters", "summary_zh"),
               url=url, source_urls=[url], editor_notes="", video_format="hot_explain",
               theme=DEFAULT_THEME, confirmed_by_user=False, approval_source="", generation_channels=[])
    return row


def candidates(digest, expected):
    meta = provenance(digest, expected)
    items = digest.get("items")
    if (not isinstance(items, list) or not items or digest.get("item_count") != len(items)
            or not all(isinstance(item, dict) for item in items)):
        raise ValueError("日报未整理出有效候选，或数量与清单不一致。")
    result = []
    seen = set()
    for item in items:
        row = selection(item)
        if (timestamp(row["collected_at"]).isoformat() != meta["collected_at"]
                or row["news_id"] in seen):
            raise ValueError("选题时间与日报批次不符或候选重复。")
        seen.add(row["news_id"])
        result.append({**row, **meta})
    return result


def export(out, row):
    target = out.expanduser()
    target.mkdir(parents=True, exist_ok=False, mode=0o700)
    path = target / ("request.json" if row["confirmed_by_user"] else "topic.json")
    with path.open("x", encoding="utf-8") as dest:
        json.dump(row, dest, ensure_ascii=False, indent=2)
        dest.write("\n")
    print(display(row["topic_title"]), row["report_date"], row["url"], path, sep="\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--digest", type=Path, help="指定日报 digest.json 或所在目录，默认只查看今天")
    group.add_argument("--topic", type=Path, help="重新打开待确认的 topic.json")
    parser.add_argument("--date", type=date.fromisoformat, metavar="YYYY-MM-DD",
                        help="仅在明确回看历史日报时指定，默认北京时间今天")
    parser.add_argument("--theme", type=normalize, metavar="晴空蓝|星夜蓝|auto", help="默认星夜蓝，指定 auto 时按内容选模板，可在出片时覆盖")
    parser.add_argument("--pick", type=int, help="按列表编号选择，从 1 开始")
    parser.add_argument("--title", help="本次视频标题")
    parser.add_argument("--angle", help="本次讲解角度")
    parser.add_argument("--notes", help="给撰稿人的备注")
    parser.add_argument("--confirm-video", action="store_true", help="确认在本地制作视频草稿")
    parser.add_argument("--out", type=Path, help="输出到新目录，不覆盖已有内容")
    args = parser.parse_args(argv)
    expected = args.date or datetime.now(BEIJING).date()
    try:
        if args.topic:
            if args.pick is not None or not args.confirm_video:
                parser.error("--topic 需搭配 --confirm-video，不再使用 --pick")
            item = read_json(args.topic.expanduser())
            if (item.get("confirmed_by_user") is not False or item.get("generation_channels") != []
                    or item.get("approval_source") or item.get("source_urls") != [item.get("url")]):
                raise ValueError("请使用包含单一原文且尚未确认的 topic.json。")
            row = {**selection(item), **provenance(item, expected)}
            row["theme"] = saved_theme(item)
            for key in ("topic_title", "topic_angle", "editor_notes"):
                row[key] = field(item, key)
        else:
            path = digest_path(args.digest, expected)
            rows = candidates(read_json(path), expected)
            if args.pick is None:
                if args.out or args.confirm_video or any(x is not None for x in (args.title, args.angle, args.notes, args.theme)):
                    parser.error("请用 --pick 指定要导出的资讯。")
                stamp = timestamp(rows[0]["collected_at"])
                print(f"{AUTOMATION_TITLE}  {stamp:%Y-%m-%d %H:%M} 北京时间  共 {len(rows)} 条\n{path}")
                for i, row in enumerate(rows, 1):
                    print(f"{i:>3}. {display(row['title_zh'])}  {display(row['source_name'])}")
                return
            if not 1 <= args.pick <= len(rows):
                raise ValueError(f"编号超出范围，当前共 {len(rows)} 条资讯。")
            row = rows[args.pick - 1]
        if not args.out:
            parser.error("请选择一个新目录作为 --out。")
        for key, value in (("topic_title", args.title), ("topic_angle", args.angle), ("editor_notes", args.notes)):
            if value is not None:
                row[key] = value.strip()
        if args.theme is not None:
            row["theme"] = args.theme
        if row["theme"] == "auto":
            row["theme_explicit"] = True
        if not row["topic_title"]:
            raise ValueError("请提供非空选题标题。")
        if args.confirm_video:
            row.update(confirmed_by_user=True, approval_source="local_cli",
                       confirmed_at=datetime.now(BEIJING).isoformat(), job_id=f"local-{uuid4().hex}",
                       generation_channels=["course_video"])
        export(args.out, row)
        if args.confirm_video:
            print("已记录本地视频选题确认，尚未生成或发布视频。")
        else:
            print("待确认。核对原文后，可用 --topic <文件> --confirm-video --out <新目录> 确认。")
    except (ValueError, OSError, TypeError) as err:
        parser.error(str(err))


if __name__ == "__main__":
    main()
