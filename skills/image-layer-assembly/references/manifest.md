# HTML 时间线数据

`scene.json` 与素材放在同一任务目录。所有空间数值使用原始设计画布像素，时间单位为毫秒，旋转单位为度。

```json
{
  "version": 1,
  "title": "图片元素拼合",
  "canvas": {"width": 1536, "height": 1024},
  "durationMs": 5200,
  "autoplay": true,
  "controls": true,
  "fit": "contain",
  "backgroundColor": "#173b62",
  "motions": [
    {
      "id": "subject-entry",
      "pivot": [980, 260],
      "easing": "ease-in-out-cubic",
      "keyframes": [
        {"at": 0, "dx": -110, "dy": -70, "scale": 1.95, "opacity": 1},
        {"at": 300, "dx": -110, "dy": -70, "scale": 1.95, "opacity": 1},
        {"at": 2400, "dx": 0, "dy": 0, "scale": 1, "rotate": 0, "opacity": 1, "blur": 0}
      ]
    },
    {
      "id": "branch-entry",
      "pivot": [250, 850],
      "easing": "ease-out-cubic",
      "keyframes": [
        {"at": 1200, "dx": -900, "dy": 400, "rotate": -8, "opacity": 0, "blur": 10},
        {"at": 1350, "dx": -700, "dy": 300, "rotate": -6, "opacity": 1, "blur": 6},
        {"at": 2800, "dx": 0, "dy": 0, "scale": 1, "rotate": 0, "opacity": 1, "blur": 0}
      ]
    }
  ],
  "layers": [
    {"id": "background", "name": "已补齐的完整底图", "src": "assets/00-background.png", "role": "background", "x": 0, "y": 0, "width": 1536, "height": 1024, "z": 0},
    {"id": "subject", "name": "人物", "src": "assets/01-subject.png", "role": "element", "x": 617, "y": 86, "width": 919, "height": 938, "z": 20, "motionId": "subject-entry"},
    {"id": "branch", "name": "前景花枝", "src": "assets/02-branch.png", "role": "element", "x": 0, "y": 371, "width": 850, "height": 652, "z": 30, "motionId": "branch-entry"}
  ]
}
```

示例只演示格式，位置和时长要依据用户的实际图片设置。文件名必须对应实际完成的素材，不能交付上面的虚构路径。

## 字段规则

- `canvas`：唯一设计坐标系。`layers` 的位置和尺寸、`pivot` 与运动位移全部使用此坐标系。
- `durationMs`：完整时间线长度，至少覆盖全部关键帧。最后一个对象到位后剩余时间就是成图停留。
- `fit`：`contain` 完整显示原图比例；`cover` 铺满容器并裁切边缘。
- `controls`：可省略，默认显示播放器；`false` 可用于首屏。
- `poster`：可选本地图片路径，在初始化期间作为静态预览；不作为动画的合成图层。
- `layers[].src`：相对 `scene.json` 的本地 PNG/WebP/JPEG 路径。生成器内嵌图片，没有远程 URL 或隐式上传。
- `role`：`background` 或 `element`。至少有一张覆盖整个画布的不透明底图，通常 z 最低且不绑定入场运动。
- `(x,y,width,height)`：整张实际输入位图在最终成图上的目标矩形，包括该位图仍保留的透明边距；不是仅不透明像素的包围盒。允许向画布外延伸。若先裁紧素材，应使用裁紧后的文件并计入裁剪偏移。
- `z`：整数，表示独立遮挡顺序。数值较大的层盖住数值较小的层；同 z 时保留清单顺序，完整底图必须排在所有元素之前。复杂遮挡建议使用明确不同的 z。
- `motionId`：绑定 `motions[].id`。不绑定则全程静止显示。两个关联对象可绑定同一运动但保留各自 z。
- `pivot`：画布坐标中的锚点，不是 sprite 内的坐标或百分比。
- `keyframes[].at`：场景内绝对毫秒值，严格递增，第一帧之前该元素不可见。没有绑定运动的背景不受影响。
- `dx/dy`：相对目标位置的平移，默认0；`scale` 默认1；`rotate` 默认0；`opacity` 默认1；`blur` 默认0。
- 每个关键帧中的省略字段采用默认值，不继承前帧。需要持续大尺寸停留时，重复写相同变换。
- 最后一个关键帧必须回到 `dx=dy=rotate=blur=0`、`scale=opacity=1`，以保证动画终态精确抵达目标构图。
- `easing` 可选 `linear`、`ease-out-cubic`、`ease-in-out-cubic`，作用于相邻关键帧之间。

若一条曲线需要明显绕行，用多个位置关键帧描述；不要靠无关联的 scale、x、y 时间线制造人物边缘穿帮。

## 构建与检查

```bash
node <skill目录>/scripts/build_html.cjs ./scene.json --out ./index.html
```

构建会校验数据、读取实际素材、生成自包含页面。该步骤不会补背景、抠图或证明 alpha 质量；必须先完成素材验收。

双击 `index.html` 可离线打开。也可以在任务目录启动本地静态服务器预览。QA 定位例如 `index.html?t=1500&paused=1`；隐藏控件用 `index.html?controls=0`。

点击「导出 PNG」保存最终合成，实际打开图片检查后将其作为 `composite.png` 交付。导出使用设计尺寸，与设备窗口大小无关。

## 与宿主网站集成

页面可直接 iframe 引用，或提取画布容器、样式与时间线代码适配现有项目。保留整画布缩放、预加载、静态兜底、减少动态效果和共用锚点逻辑。素材较多时，可另做相对文件版本以避免单HTML体积过大，但需连同资产目录一并交付。
