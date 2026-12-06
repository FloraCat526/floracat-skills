#!/usr/bin/env python3
"""Render a Shi Yu Yuan Fang article as a WeChat fragment and a browser preview."""

import argparse
import base64
from html import escape
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit


ASSETS = Path(__file__).resolve().parent.parent / "assets"
ACCENT = "#476fa9"
TITLE_BG = "#95b9ed"
FONT = "-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif"
TEXT = "color:#3e3e3e;font-size:16px;line-height:1.85;letter-spacing:.035em;overflow-wrap:anywhere"
PARAGRAPH = f"margin:0 0 21px;{TEXT}"


def tag(name, content, style, attrs=""):
    return f'<{name}{attrs} style="{escape(style, quote=True)}">{content}</{name}>'


def https_url(value):
    if (not isinstance(value, str) or any(char.isspace() or ord(char) < 32 for char in value)
            or "\\" in value):
        raise ValueError("链接或图片需要有效的 HTTPS 地址")
    url = urlsplit(value)
    if url.scheme != "https" or not url.hostname or url.username or url.password:
        raise ValueError("链接或图片需要有效的 HTTPS 地址")
    return escape(value, quote=True)


def text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("标题及文字项须为非空字符串")
    return escape(value)


def runs(value):
    if isinstance(value, str):
        return text(value)
    if not isinstance(value, list) or not value:
        raise ValueError("正文须为字符串或非空文字片段数组")
    result = []
    for part in value:
        if isinstance(part, str):
            result.append(escape(part))
            continue
        label = text(part["text"])
        mark = part["mark"]
        if mark == "accent":
            result.append(tag("span", label, f"color:{ACCENT};font-weight:600"))
        elif mark == "bold":
            result.append(tag("strong", label, "font-weight:700"))
        elif mark == "link":
            result.append(tag("a", label, f"color:{ACCENT};text-decoration:underline", f' href="{https_url(part["url"])}"'))
        else:
            raise ValueError(f"未知的文字样式 {mark}")
    return "".join(result)


def blocks(items, categories=False):
    if not isinstance(items, list):
        raise ValueError("正文块须为数组")
    result = []
    for item in items:
        kind = item["type"]
        if kind == "p":
            result.append(tag("p", runs(item["text"]), PARAGRAPH))
        elif kind == "quote":
            result.append(tag("p", runs(item["text"]), f"{PARAGRAPH};padding:2px 0 2px 12px;border-left:2px solid #b7cdec"))
        elif kind == "category" and categories:
            label = tag("span", text(item["title"]), f"display:inline-block;box-sizing:border-box;max-width:100%;padding:2px 8px;border-left:3px solid {TITLE_BG};background-color:#f0f5fc;overflow-wrap:anywhere")
            heading = tag("h3", label, f"margin:0 0 8px;font-size:15px;line-height:1.55;color:{ACCENT};font-weight:700")
            result.append(tag("section", heading + blocks(item["blocks"]), "margin:19px 0 0"))
        elif kind in ("ul", "ol"):
            entries = item["items"]
            if not isinstance(entries, list) or not entries:
                raise ValueError("列表须提供非空 items 数组")
            lis = "".join(tag("li", runs(entry), "margin:0 0 6px") for entry in entries)
            result.append(tag(kind, lis, f"{PARAGRAPH};padding:0 0 0 1.55em"))
        elif kind == "image":
            alt = item.get("alt", "")
            if not isinstance(alt, str):
                raise ValueError("图片 alt 须为字符串")
            image = f'<img src="{https_url(item["url"])}" alt="{escape(alt, quote=True)}" style="max-width:100%;height:auto;vertical-align:middle">'
            if item.get("caption"):
                image += tag("p", text(item["caption"]), "margin:7px 0 0;font-size:13px;line-height:1.6;color:#616b78")
            result.append(tag("section", image, "margin:0 0 21px;text-align:center"))
        else:
            raise ValueError(f"该位置不支持正文块 {kind}")
    return "".join(result)


def brand(avatar):
    first = tag("span", "诗与沅方", "display:inline-block;vertical-align:middle")
    second = tag("span", "知行合一", "display:inline-block;vertical-align:middle")
    if avatar:
        center = (f'<img src="{avatar}" alt="" width="54" height="54" '
                  'style="width:54px;height:54px;margin:-11px 14px;border:3px solid #fff;border-radius:50%;vertical-align:middle">')
    else:
        center = tag("span", "&nbsp;·&nbsp;", "display:inline-block;margin:0 8px;vertical-align:middle")
    inner = tag("p", first + center + second, "margin:0;padding:0 2px;border-top:1px solid #9ec2f0;border-bottom:1px solid #9ec2f0;line-height:1.65")
    return tag("section", inner, f"margin:0 0 34px;padding:7px 9px;background-color:#f0f5fb;text-align:center;color:{ACCENT};font-size:16px;letter-spacing:.06em")


def chapter(number, title):
    label = tag("span", f"{number}. {text(title)}", f"display:inline-block;vertical-align:middle;max-width:88%;box-sizing:border-box;padding:4px 10px;background-color:{TITLE_BG};color:#fff;font-size:19px;line-height:1.5;font-weight:700;overflow-wrap:anywhere")
    tip = tag("span", "", f"display:inline-block;vertical-align:middle;width:0;height:0;border-top:18px solid transparent;border-bottom:18px solid transparent;border-left:10px solid {TITLE_BG}", ' aria-hidden="true"')
    return tag("h2", label + tip, "margin:29px 0 22px;font-size:19px;line-height:1.5;background-image:linear-gradient(to right,#95c5ee,#f1f6fc 86%,transparent);background-position:left center;background-repeat:no-repeat;background-size:100% 1px")


def fragment(article, avatar, include_brand):
    sections = article["sections"]
    if not isinstance(sections, list) or not sections:
        raise ValueError("sections 须至少包含一个章节")
    body = brand(avatar) if include_brand else ""
    body += blocks(article.get("intro", []))
    for number, section in enumerate(sections, 1):
        body += chapter(number, section["title"]) + blocks(section["blocks"], categories=True)
    body += blocks(article.get("outro", []))
    return tag("section", body, f"font-family:{FONT};{TEXT}", ' lang="zh-CN"')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="article JSON")
    parser.add_argument("--output-dir", type=Path, required=True)
    avatar = parser.add_mutually_exclusive_group()
    avatar.add_argument("--avatar-url", help="HTTPS avatar already available to the editor")
    avatar.add_argument("--no-avatar", action="store_true")
    parser.add_argument("--no-brand", action="store_true")
    args = parser.parse_args()
    try:
        article = json.loads(args.source.read_text(encoding="utf-8-sig"))
        title = text(article["title"])
        image = None
        if args.avatar_url and not args.no_brand:
            image = https_url(args.avatar_url)
        elif not args.no_avatar and not args.no_brand:
            image = "data:image/jpeg;base64," + base64.b64encode((ASSETS / "floracat-avatar.jpg").read_bytes()).decode("ascii")
        body = fragment(article, image, not args.no_brand)
        template = (ASSETS / "preview.html").read_text(encoding="utf-8")
        values = {"TITLE": title, "ARTICLE": body}
        preview = re.sub(r"\{\{(TITLE|ARTICLE)\}\}", lambda match: values[match[1]], template)
        args.output_dir.mkdir(parents=True, exist_ok=True)
        (args.output_dir / "wechat-body.html").write_text(body + "\n", encoding="utf-8")
        (args.output_dir / "wechat-preview.html").write_text(preview, encoding="utf-8")
    except (OSError, ValueError, AttributeError, KeyError, TypeError) as exc:
        sys.exit(f"排版失败：{exc}")


if __name__ == "__main__":
    main()
