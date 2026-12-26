# 镜头与讲稿格式

## 视觉基准

- 1080 × 1920，30 fps，H.264 与 AAC。全片一个主标题，两个左对齐的可见字框从 x=60 开始，中心分别在 y=334 和 455。每行宽度不超过 960 像素，默认字号上限 86、89，较长的标题自动缩小。默认第二行蓝色，局部强调可跨中英文。无下划线、左上角署名、竖线、星轨或人物装饰。
- 星夜蓝为默认。深蓝底色从 #0A1D45 均匀过渡到 #0E2351，只有边缘少量静态星点，右上角无光斑。普通标题和字幕白色，标题与字幕高亮统一为 #3986FF。深蓝窗栏右侧依次是绿、黄、红的最小化、最大化、关闭按钮。晴空蓝用浅蓝云海、藏蓝字、#1263EE 标题强调、右上角书本图标。
- 素材区在 (60,676)，大小 960 × 704。窗栏左侧仅写「诗与沅方」。图解从内容开始，去掉说明性眉题、分隔线和多余描述。保留必要的单位、比较基线、图例或示意标记。实拍、录屏尽量保留上下文和原色。检查裁切后的鼠标、图标和关键文字。
- 单行字幕中心 y=1493，字号上限 64，每句最多高亮一个语义重点。字幕与下边缘之间的署名整体居中于 (540,1723)，圆形头像 76 像素，间距 14 像素，署名 38 像素。无额外描述、进度条或来源小字。来源在核验页呈现。
- 头像优先读本期 design.json 中的 closing_avatar 或旧稿 masthead.avatar，须指向本期 assets 内的相对路径。其次用本期 assets/公众号头像.jpg（也支持 jpeg、png、webp）、本机 FLORA_NEWS_AVATAR 或 $CODEX_HOME/floracat-news-vertical-assets/公众号头像.jpg。render 会把本机头像复制进本期目录。没有获准的头像时只用文字预览并说明缺口，不用相似人物代替。

## 设计文件

通常把两行直接写在讲稿 headline 中。design.json 的 chapters 仅在另存标题版本时需要，第一项从 slide 1 开始，覆盖讲稿标题。不要按讲稿段落切换标题。旧稿显式指定的三行、多组章节和 closing 三行结论仍能读取。mode 仅用于用户选了 auto 的情况。指定选色用选题参数或 render 的 --theme。出片配置写入 course-video/design.json。

~~~json
{
  "mode": "deep",
  "chapters": [{"slide": 1, "lines": ["看懂 Skydive 前世今生", "从苹果的快捷指令讲起"]}],
  "headline_layout": {"highlight": ["Skydive 前世今生"], "sizes": [86, 89]},
  "emphasis": ["Skydive", "快捷指令", "两次收购"]
}
~~~

highlight 为标题里的原词组，保留前后文字。整行突出第二行时省略 highlight。emphasis 单独决定字幕高亮。长标题可调整 sizes，例如 [81, 76]。标题、数据、名称和选题来源按当期重写。无需给每期复制本例。

## 讲稿与取证

04-course-video.json 沿用 CourseVideoPackage。title 与 request.json 的 topic_title 一致，headline 为两行短标题数组。series_name 为「诗与沅方」，aspect_ratio 为 9:16。其他字段包括 episode、summary、voice、total_seconds、publishing_caption、source_label、art_credit 和 slides。music 可填本期 assets 下的原创音轨文件名。按内容估算 total_seconds，单一转折的短访谈可先按 60 至 90 秒试读，复杂演示可保留约两分钟。优先遵照用户指定的时长，成片以实际录音和必要的原声为准。

顶层和每段的 source_urls 沿用本期已确认的一条主原文。手写稿可按段添加 evidence_links 记录其他直接依据，evidence_note 写清楚哪个数字、版本、演示、人物或引语出自哪里，哪些是推算和情境举例。art_credit 交代取用素材、原声处理、翻译和原创图解。核验项目时辨清开源代码、所需素材和可编辑成品的区别。核验数字时分清样本数与参与者、采样频率与成片帧率、模型费与总成本。

slides 共 5 至 12 段，依次写 slide_no、layout、eyebrow、title、subtitle、bullets、narration、motion、source_urls、evidence_note。title 用于审片页定位，eyebrow 仅留在数据中。每段聚焦一件事，通常 2 至 3 个要点。末段可只用一句「我们下期见」。

- cuts 按完整语义拆开 narration，拼接后还原口播。首句尽量连读，避免把产品名、人名或短语断成孤立字幕。每句通常 7 至 15 个字，混排时以实际宽度为准。
- 顶层 caption_overrides 以全片从 0 起的字幕序号为键，记录读音和显示形式的等价转换。例如口播「每秒要采样四百八十次。」可显示为「每秒要采样 480 次。」。英文人名以可信读音和整句试听为准，字幕保留原拼写。口播和字幕有不同写法时，时间线同时保留 spoken_text 和 text。
- 检查开场画面和首句是否一起交代了核心变化。随后让观众盯住一个具体细节，逐步拆出原因，用结果、限制或另一个真实场景收尾。操作演示优先连续动作，技术讲解可用同帧定格、局部放大、分屏对照、结构图、时间线等。通常每 2 至 5 秒调整画面，动作完整性优先。

## 镜头与时间线

每段 shots 从本段第 0 句开始，at 严格递增。一个镜头持续到下一镜头。缺省时脚本尝试识别按段落编号命名的 01.mp4、01.jpg 等素材，再生成要点卡片。制作正式解读时按内容定制镜头。film.py script 和 time 可在素材生成前校验讲稿与分镜，render 检查文件是否齐全。

需要按旁白逐帧制作时，先写 shots 的文件名并导入原始旁白，用 film.py time 生成 timing/timeline.json、captions.srt 和对时旁白。shots 的 start_frame 包含起始帧，end_frame 不含结束帧，frames 是所需长度。按 960 × 704、30 fps 准备素材。改动录音、口播切句、语速或尾停后应重新核对镜头长度。复用同一录音的视觉修改优先用 restyle。

以下是同步视频对比镜头。两段素材须确认时间轴、取景与比例对应，文件名相对于本期 assets。分界线会从右向左移动，保留左右画面中的同一位置。right_offset 省略时使用左侧 offset。标签可省略，使用时写两个短词。

~~~json
{"at": 0, "kind": "wipe", "asset": "render.mp4", "right_asset": "mesh.mp4", "offset": 2.5, "labels": ["成片", "网格"]}
~~~

尾句单独占用一个镜头时，写 {"at": 0, "kind": "signoff"}，at 按本段实际字幕序号调整。默认显示同一公众号头像、动态声波、署名和「我们下期见」，可用 message 覆盖短句。最后一段没有显式 shots 且最后一个切句是「我们下期见」或「下期见」时自动使用。已有定制片尾 clip 时直接保留，无需重复添加。

- photo 使用 asset 指向本期 assets 内图片名。可选 zoom、x、y，后两项取 0 到 1。四宫格照片素材可用 quadrant 0 到 3 按阅读顺序裁入。
- clip 使用本地 asset 文件名和可选 offset 起始秒，自动静音裁满，片长不足时循环。
- list 的 lines 为短标题及 1 至 3 行要点，focus 取 1 到 3 指定高亮行，0 为不高亮。
- paper 的 lines 为两行英文、来源或释义、中文要点。focus 可用 0、1、3。原文与译述分明。
- compare 的 lines 为标题和两行以竖线分隔的三列文字，自定义 headers 为三列标题，focus 为 0、1、2。
- metric 的 lines 为短标题、主数字和单位解释，负值用 focus 设为 -1。bars 的 lines 为标题、两行“名称|正数”、单位与基线。focus 0 到 2 分别代表已显示几组。
- 旧稿 ending 的 lines 为两行结论和一行行动建议。

每个非照片镜头可用 label 记录事实出处或示意性质。label 与 eyebrow 保留在数据中供核对，不显示在窗内。其他样片专用组件包含固定视觉含义，先读 scripts/screen.py 再复用。不要把旧样片数字作为新题默认数据。最后核对画面文字、讲稿、实测录音及原文。
