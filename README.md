# FloraCat Skills

用于技术内容创作，支持架构图、微信公众号封面、正文排版、AI 资讯竖屏视频和图片元素拼合动画。

## Skills

| Skill | 用途 |
|---|---|
| [floracat-architecture-diagram](skills/floracat-architecture-diagram/SKILL.md) | 生成或修改中文架构图、流程图和时序图，输出可直接打开的 HTML/SVG。 |
| [floracat-wechat-cover](skills/floracat-wechat-cover/SKILL.md) | 使用小沅 IP，根据文章、标题或架构图生成公众号双封面。 |
| [floracat-wechat-layout](skills/floracat-wechat-layout/SKILL.md) | 按「诗与沅方」风格排版公众号正文，输出可复制的 HTML。 |
| [floracat-news-vertical](skills/floracat-news-vertical/SKILL.md) | 从 Codex 日报或指定选题制作 9:16 AI 资讯视频，默认星夜蓝，支持原文逐行划亮、动态对比、两行或三行标题的关键词高亮和头像片尾。 |
| [image-layer-assembly](skills/image-layer-assembly/SKILL.md) | 将图片拆成完整背景与透明元素，按路径拼合，输出离线 HTML 和最终 PNG。 |

## 公众号封面

| 模式 | 输入 | 表达方式 |
|---|---|---|
| 场景化 | 文章 | 让小沅在具体场景中操作、展示或讲解文章主题。 |
| 标题化 | 标题 | 大标题搭配小沅和少量主题元素。 |
| 架构图式 | 架构图 | 核心节点与连接关系搭配小沅讲解。 |

三种模式均支持 **蓝紫色** 和 **浅黄色**，内置小沅 IP 与风格参考素材。

默认交付 **左侧横版大封面 + 右侧方形缩略图** 的组合 PNG，同时保留两张独立封面。缩略图单独排版。

**布局参考：**

![左侧横版大封面与右侧方形缩略图的布局参考](skills/floracat-wechat-cover/assets/references/layout-double-cover.png)

## 使用

将所需的整个 skill 文件夹复制到对应目录，保留随包素材：

- Codex：`~/.codex/skills/`
- Claude Code：`~/.claude/skills/`

Codex 调用示例：

```text
$floracat-wechat-cover 根据这篇文章生成蓝紫色场景化公众号封面。
$floracat-wechat-layout 按「诗与沅方」的风格排版这篇公众号正文。
$floracat-architecture-diagram 把这套系统画成中文架构图。
$floracat-news-vertical 用星夜蓝制作今天日报的第二个视频选题。
$image-layer-assembly 拆解这张图，让元素从不同方向依次拼合，输出 HTML。
```

公众号封面需要支持参考图的图片生成或编辑能力；图片拼接需要 Python 3 和 Pillow。图片元素拆解需要图像编辑能力，HTML 生成需要 Node.js，无需 npm 安装。竖屏视频使用 macOS 字体、Python 3.12 和 FFmpeg，日报任务、音色和公众号头像在本机配置。完整流程见各 skill 的 `SKILL.md`。
