# Skills Index

用于登记 `floracat-skills` 中已经定型的正式 skill。

## Status 说明

- `active`: 正在使用、可继续复用
- `draft`: 仍在打磨，尚未正式纳入 `skills/`
- `archived`: 历史版本或暂停维护

## 正式 skills

| Name | Status | Purpose | Path |
|------|--------|---------|------|
| `floracat-architecture-diagram` | `active` | 生成和修改适合演示、公众号、技术分享场景的 HTML/SVG 架构图、流程图、时序图 | `skills/floracat-architecture-diagram` |
| `floracat-wechat-cover` | `active` | 使用自带 FloraCat IP，根据文章、标题或架构图生成蓝紫色或浅黄色公众号封面，交付等高左大右小合成图与两张独立 PNG | `skills/floracat-wechat-cover` |
| `floracat-wechat-layout` | `active` | 按「诗与沅方」风格排版公众号正文，支持编号章节和分类标题，输出可复制的 HTML | `skills/floracat-wechat-layout` |
| `floracat-news-vertical` | `active` | 根据 Codex 日报、截图、链接或指定选题制作 9:16 竖屏解读视频，默认星夜蓝，可选晴空蓝 | `skills/floracat-news-vertical` |
| `image-layer-assembly` | `active` | 完整背景补全、透明元素提取与路径入场，输出可离线播放的 HTML 和最终合成 PNG | `skills/image-layer-assembly` |

## 登记规则

新增正式 skill 时，至少补充以下信息：

- `Name`: 与 `SKILL.md` frontmatter 中的 `name` 一致
- `Status`: `active` / `draft` / `archived`
- `Purpose`: 用一句话说明主要用途
- `Path`: skill 目录相对路径

## 推荐维护方式

- 草稿阶段先放到 `drafts/`
- 当 skill 结构稳定、可重复使用后，再迁入 `skills/`
- 迁入 `skills/` 后，同步在本文件登记
- 如 skill 废弃或被新版本替代，移入 `archive/` 并更新状态
