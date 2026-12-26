import unittest
from pathlib import Path
from PIL import ImageChops
import blue
from themes import normalize,resolve


class ThemeTests(unittest.TestCase):
    def test_modes(self):
        self.assertEqual(resolve(None,{},{}),'sky')
        self.assertEqual(resolve('auto',{'category':'产品发布'},{}),'sky')
        self.assertEqual(resolve(None,{'source_type':'preprint'},{}),'night')
        self.assertEqual(resolve(None,{},dict(mode='deep')),'night')
        self.assertEqual(resolve(None,{'source_type':'preprint'},dict(mode='daily')),'sky')

    def test_precedence(self):
        self.assertEqual(resolve('晴空蓝',{'theme':'night'},dict(mode='deep')),'sky')
        self.assertEqual(resolve('B',{'theme':'sky'},dict(mode='daily')),'night')
        self.assertEqual(resolve(None,{'theme':'星夜蓝'},dict(mode='daily')),'night')
        self.assertEqual(resolve('auto',{'theme':'星夜蓝'},dict(mode='daily')),'sky')
        self.assertEqual(normalize('A 晴空蓝'),'sky')
        self.assertEqual(normalize('B 星夜蓝'),'night')
        with self.assertRaises(ValueError):normalize('V2')

    def test_single_caption_and_unoccupied_bottom(self):
        for theme in ('sky','night'):
            data=dict(title='换一批任务，还管用吗？',slides=[{}],episode='基础模型')
            cfg=blue.config(data,{},choice=theme)
            base=blue.validate(cfg,['一个问题','下一个问题'])
            clean=blue.scenery(theme=='night')
            box=(0,1580,1080,1920)
            self.assertIsNone(ImageChops.difference(base.crop(box),clean.crop(box)).getbbox())
            shots=[dict(kind='list',lines=['结论','第一点','第二点'],at=0)]
            story=blue.Story(Path('.'),cfg,[0],[0,2,5],shots,['一个问题','下一个问题'],None,base)
            for i,frame in enumerate(story.frames()):
                reference=base.copy()
                blue.sub(reference,'一个问题' if i<2 else '下一个问题',[],theme=='night')
                area=(0,1400,1080,1920)
                self.assertIsNone(ImageChops.difference(frame.crop(area),reference.crop(area)).getbbox())
                right=(965,195,1080,510)
                self.assertIsNone(ImageChops.difference(frame.crop(right),clean.crop(right)).getbbox())
            self.assertEqual(i,4)

    def test_reject_bad_chapters(self):
        data=dict(slides=[{},{}],title='研究方法和例子')
        for chapters in ([],[dict(slide=2,lines=['a','b','c'])],[dict(slide=1,lines=['单行'])]):
            with self.assertRaises(ValueError):blue.config(data,{},dict(chapters=chapters))

    def test_hidden_notes_do_not_affect_visuals(self):
        a=dict(title='讲一个有意思的问题',slides=[{}],art_credit='来源说明')
        b=dict(a,art_credit='另一条说明',source_label='资料链接')
        self.assertEqual(blue.config(a,{}),blue.config(b,{}))

    def test_original_window_buttons_only_in_night(self):
        cfg=dict(series='AI 研究手记',section='论文解读',issue='RSIBench')
        for name in ('night','sky'):
            img=blue.background(dict(cfg,theme=name))
            pixels=img.crop((838,615,1007,667))
            colors={rgb for _,rgb in pixels.getcolors(9999)}
            for rgb in ((39,223,162),(255,207,68),(255,91,91)):
                self.assertEqual(rgb in colors,name=='night')
        shot=dict(kind='console',focus=5,lines=['结果','第一点','第二点','第三点','得分   0'])
        self.assertEqual(blue.panel(shot,1,True).getpixel((18,18)),(251,253,255))
        self.assertNotEqual(blue.panel(shot,1,False).getpixel((18,18)),(251,253,255))

    def test_corner_byline_and_plain_title(self):
        for theme in ('sky','night'):
            dark=theme=='night'
            cfg=blue.config(dict(title='如何验证新方法有效？',slides=[dict(title='开场'),dict(title='结果')]),{},dict(series='旧栏目名'),theme)
            base=blue.background(cfg)
            top=(0,0,1080,186)
            ref=blue.scenery(dark).copy()
            blue.ImageDraw.Draw(ref).rectangle((60,62,68,111),'#3986ff' if dark else '#1263ee')
            blue.txt(blue.ImageDraw.Draw(ref),84,87,'诗与沅方',38,'#e9f3ff' if dark else '#193c66','m')
            self.assertIsNone(ImageChops.difference(base.crop(top),ref.crop(top)).getbbox())
            headings=[{'slide':1,'lines':['Agent 改进自己','换一批任务','还管用吗？']},
                      {'slide':2,'lines':['练习时进步了','换成新题','得分还涨吗？']}]
            cfg['chapters']=headings
            shots=[dict(kind='list',lines=['复核','严谨'],at=i) for i in range(2)]
            story=blue.Story(Path('.'),cfg,[0,1],[0,14,28],shots,['开场','结果'],None,base)
            gap=(0,521,1080,597)
            for i,img in enumerate(story.frames()):
                self.assertIsNone(ImageChops.difference(img.crop(gap),base.crop(gap)).getbbox())
                self.assertIsNone(ImageChops.difference(img.crop(top),ref.crop(top)).getbbox())
                if i in (0,13,27):
                    self.assertIsNotNone(ImageChops.difference(img.crop((0,450,1080,550)),base.crop((0,450,1080,550))).getbbox())
            self.assertEqual(i,27)

    def test_night_has_no_local_glow(self):
        sky=blue.scenery(True)
        for y in range(80,1720,20):
            row=sky.crop((0,y,1080,y+1))
            self.assertTrue(all(a==b for a,b in row.getextrema()))
        for a,b in sky.crop((0,80,1080,1720)).getextrema():
            self.assertLessEqual(b-a,12)

    def test_reduced_three_line_heading(self):
        from unittest.mock import patch
        with patch.object(blue,'txt',wraps=blue.txt) as draw:
            blue.title(blue.scenery(True).copy(),['Agent 改进自己','换一批任务','还管用吗？'],True)
            self.assertEqual([c.args[4] for c in draw.call_args_list],[86,89,97])
            self.assertEqual([c.args[2] for c in draw.call_args_list],[247,353,463])

    def test_night_caption_uses_title_blue(self):
        for dark in (True,False):
            frame=blue.scenery(dark).copy()
            blue.masthead(frame,dark)
            blue.title(frame,['练习时进步了','换成新题','得分还涨吗？'],dark)
            blue.sub(frame,'只提高了 0.55 个百分点。',['0.55 个百分点'],dark)
            mark=frame.getpixel((64,90))
            title=frame.crop((0,410,1080,530))
            caption=frame.crop((0,1410,1080,1580))
            self.assertIn(mark,{rgb for _,rgb in title.getcolors(200000)})
            highlight=mark if dark else (0,86,211)
            ordinary=(255,255,255) if dark else (9,38,91)
            colors={rgb:n for n,rgb in caption.getcolors(200000)}
            self.assertGreater(colors.get(highlight,0),1000)
            self.assertGreater(colors.get(ordinary,0),1000)
            self.assertNotIn((107,222,255),colors)

    def test_caption_clearance(self):
        cases=['它自己检查完，还特意写了句，','只提高了 0.55 个百分点。','GPT-5.5，','还要核对营业时间']
        for dark in (True,False):
            plain=blue.scenery(dark)
            for word in cases:
                im=plain.copy()
                blue.sub(im,word,['营业时间','0.55 个百分点'],dark)
                x0,y0,x1,y1=ImageChops.difference(plain,im).getbbox()
                self.assertLessEqual(abs((y0+y1)/2-1493),2)
                self.assertGreaterEqual(y0-1388,64)
                self.assertGreaterEqual(x0,90)
                self.assertLessEqual(x1,990)

    def test_left_alignment_and_shared_blue(self):
        for dark in (False,True):
            clean=blue.scenery(dark)
            base=clean.copy()
            blue.masthead(base,dark)
            mark=base.getpixel((64,90))
            for lines in (['Agent 改进自己','换一批任务','还管用吗？'],
                          ['权重没变','Agent 到底','改了什么？'],
                          ['练习时进步了','换成新题','得分还涨吗？']):
                im=base.copy()
                blue.title(im,lines,dark)
                for y0,y1 in ((186,300),(300,408),(408,530)):
                    band=(0,y0,1080,y1)
                    row=im.crop(band)
                    bbox=ImageChops.difference(row,base.crop(band)).getbbox()
                    self.assertEqual(bbox[0],60)
                    self.assertLessEqual(bbox[2],1020)
                self.assertGreater(sum(n for n,rgb in row.getcolors(200000) if rgb==mark),8000)
