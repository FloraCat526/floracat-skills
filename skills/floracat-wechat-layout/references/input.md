# 排版输入与复用

命令接受 UTF-8 JSON。根对象包含 `title`、`sections`，也可包含 `intro`、`outro`。

```json
{
  "title": "文章标题",
  "intro": [{"type": "p", "text": "导语"}],
  "sections": [
    {
      "title": "本节标题",
      "blocks": [
        {"type": "p", "text": ["正文中的", {"text": "重点短语", "mark": "accent"}, "。"]},
        {"type": "category", "title": "分类标题", "blocks": [{"type": "p", "text": "分类内容"}]}
      ]
    }
  ],
  "outro": []
}
```

| 正文块 `type` | 字段 |
|---|---|
| `p`、`quote` | `text` 为字符串，或由字符串和带样式文字对象组成的数组 |
| `category` | `title` 与 `blocks`，可在章节中出现多次。分类内可放段落、引用、列表和图片 |
| `ul`、`ol` | `items` 为字符串或文字片段数组，每项对应一个列表条目 |
| `image` | `url` 为 HTTPS 图片地址，`alt` 为替代文字，可附 `caption` |

带样式的文字对象含 `text` 和 `mark`。`accent` 为深蓝强调，`bold` 为粗体，`link` 需附 HTTPS `url`。脚本对文字做 HTML 转义。原稿的本地图片可先保留图片位置，再通过公众号编辑器插入，或填写已有素材库图片地址。

完整的五章、含分类示例见 [demo.json](demo.json)。从 skill 目录运行以下命令可复现。

```bash
python3 scripts/render_article.py references/demo.json --output-dir ./preview
```

编号、字号、段距和配色集中在 `scripts/render_article.py`。箭头蓝底取自原截图转换为 sRGB 后的 `#95B9ED`。章内分类字号为 15px，淡蓝底随标题宽度延伸。保留原文已有的步骤号，普通分类直接使用名称。

箭头与延长线属于装饰，正文靠文字标题与段距区分章节。示例头像为本地原图缩略件，HTML 用 Data URL 保证离线可看。粘贴后应在手机草稿中核对远程图、头像、超链接和颜色。平台关联的图文组件应通过编辑器插入。
