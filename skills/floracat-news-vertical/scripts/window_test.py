"""Window identity and geometry checks for both templates."""
import unittest
from PIL import Image, ImageDraw, ImageChops
import blue
import screen


EXAMPLES = {
    'bars': ['得分变化', '第一组|8.33', '第二组|0.55', '单位为百分点'],
    'console': ['自检', '列名', '行数', '取值', '评测得分 0'],
    'list': ['检查哪些内容？', '列名', '行数', '取值'],
    'metric': ['完成时间', '2', '单位为分钟'],
    'paper': ['Real-time', 'Interaction', '论文标题', '实时互动'],
    'split': ['分组', '第一组', '第二组', '先运行', '再比较'],
    'ending': ['先看', '再操作', '用副本验证结果'],
    'compare': ['两组对比', '甲|20|2', '乙|30|3'],
    'calc': ['两组相差多少？', '30 − 20', '相差十个单位'],
    'grid': ['一共十项', '其中五项达标'],
    'proof': ['起点', '先看', '终点', '再操作'],
    'map': ['终点', '步行十分钟'],
    'chart': ['耗时', '第一组', '第二组', '昨天', '今天'],
}


class WindowTest(unittest.TestCase):
    def test_only_brand_in_left_window_bar(self):
        box = (85, 613, 833, 671)
        for theme, bg, fg in [('night', '#203965', '#e7f5ff'), ('sky', 'white', blue.INK)]:
            base = blue.background(dict(theme=theme, issue='题名', section='分类'))
            expected = Image.new('RGB', base.size, bg)
            screen.txt(ImageDraw.Draw(expected), 92, 641, '诗与沅方', 38, fg, 'b')
            self.assertIsNone(ImageChops.difference(base.crop(box), expected.crop(box)).getbbox())

    def test_label_is_metadata_for_every_kind(self):
        for kind, lines in EXAMPLES.items():
            shot = dict(kind=kind, lines=lines, focus=5 if kind=='console' else 2, closing=True)
            labelled = dict(shot, label='来源   /   表 2   ·   节选')
            for renderer, args in [(blue.panel, (1, True)), (blue.panel, (1, False)),
                                   (screen.render_panel, (1,))]:
                with self.subTest(kind=kind, renderer=renderer.__name__, args=args):
                    clean = renderer(shot, *args)
                    self.assertEqual(clean.size, (screen.A, screen.B))
                    self.assertIsNone(ImageChops.difference(clean, renderer(labelled, *args)).getbbox())

    def test_body_uses_header_space_without_a_separator(self):
        for kind, lines in EXAMPLES.items():
            if kind == 'map':
                continue
            with self.subTest(kind=kind):
                page = blue.panel(dict(kind=kind, lines=lines), 1, True)
                plain = Image.new('RGB', page.size, screen.PAPER)
                left, top, right, bottom = ImageChops.difference(page, plain).getbbox()
                self.assertGreaterEqual(top, 40)
                self.assertLess(top, 140)
                self.assertGreaterEqual(left, 40)
                self.assertLessEqual(right, screen.A - 40)
                self.assertLessEqual(bottom, screen.B - 35)
                for y in (106, 110, 114):
                    self.assertEqual(page.getpixel((920, y)), plain.getpixel((920, y)))
