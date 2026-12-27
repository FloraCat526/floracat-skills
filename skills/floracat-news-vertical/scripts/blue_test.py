import unittest
from pathlib import Path
from PIL import ImageChops,ImageColor,Image
import branding
from tempfile import TemporaryDirectory
from unittest.mock import patch
import blue
from themes import normalize,resolve


class ThemeTests(unittest.TestCase):
    def test_modes(self):
        self.assertEqual(resolve(None,{},{}),'night')
        self.assertEqual(resolve('auto',{'category':'产品发布'},{}),'sky')
        self.assertEqual(resolve(None,{'source_type':'preprint'},{}),'night')
        self.assertEqual(resolve(None,{},dict(mode='deep')),'night')
        self.assertEqual(resolve(None,{'source_type':'preprint'},dict(mode='daily')),'night')
        for value in (None,'','  ','auto','自动','按内容选择'):
            self.assertEqual(resolve(None,{'theme':value},dict(mode='daily')),'night')
        self.assertEqual(resolve(None,{'theme':'A'},dict(mode='deep')),'sky')
        self.assertEqual(resolve(None,{'theme':'auto','theme_explicit':True},dict(mode='daily')),'sky')
        self.assertEqual(resolve('auto',{'source_type':'paper'},{}),'night')
        self.assertEqual(resolve('auto',{},dict(mode='deep')),'night')

    def test_precedence(self):
        self.assertEqual(resolve('晴空蓝',{'theme':'night'},dict(mode='deep')),'sky')
        self.assertEqual(resolve('B',{'theme':'sky'},dict(mode='daily')),'night')
        self.assertEqual(resolve(None,{'theme':'星夜蓝'},dict(mode='daily')),'night')
        self.assertEqual(resolve('auto',{'theme':'星夜蓝'},dict(mode='daily')),'sky')
        self.assertEqual(normalize('A 晴空蓝'),'sky')
        self.assertEqual(normalize('B 星夜蓝'),'night')
        with self.assertRaises(ValueError):normalize('V2')

    def test_single_caption_and_centered_byline(self):
        for theme in ('sky','night'):
            data=dict(title='换一批任务，还管用吗？',slides=[{}],episode='基础模型')
            cfg=blue.config(data,{},choice=theme)
            base=blue.validate(cfg,['一个问题','下一个问题'])
            clean=blue.scenery(theme=='night')
            box=(0,1580,1080,1920)
            l,t,r,b=ImageChops.difference(base.crop(box),clean.crop(box)).getbbox()
            self.assertAlmostEqual((l+r)/2,540,delta=1)
            self.assertAlmostEqual(1580+(t+b)/2,1683,delta=1)
            shots=[dict(kind='list',lines=['结论','第一点','第二点'],at=0)]
            story=blue.Story(Path('.'),cfg,[0],[0,2,5],shots,['一个问题','下一个问题'],None,base)
            for i,frame in enumerate(story.frames()):
                reference=base.copy()
                blue.sub(reference,'一个问题' if i<2 else '下一个问题',[],theme=='night')
                area=(0,1400,1080,1920)
                self.assertIsNone(ImageChops.difference(frame.crop(area),reference.crop(area)).getbbox())
                right=(1021,195,1080,510)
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

    def test_clear_top_and_legacy_chapter_titles(self):
        for theme in ('sky','night'):
            dark=theme=='night'
            cfg=blue.config(dict(title='如何验证新方法有效？',slides=[dict(title='开场'),dict(title='结果')]),{},dict(series='旧栏目名'),theme)
            base=blue.background(cfg)
            top=(0,0,1080,186)
            ref=blue.scenery(dark).copy()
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

    def test_three_line_keywords_preserve_quotes_and_layout(self):
        lines=['纳瓦尔预言「应用末日」','工具退场，系统隐身','未来只剩下两种价值']
        for dark in (True,False):
            layout=dict(highlight=['纳瓦尔','应用末日',lines[2]])
            cfg=blue.config(dict(headline=lines,slides=[{}]),{},dict(headline_layout=layout),'night' if dark else 'sky')
            original=blue.scenery(dark).copy()
            marked=original.copy()
            blue.title(original,lines,dark)
            blue.title(marked,lines,dark,cfg['headline_layout'])
            hot=ImageColor.getrgb(blue.heading_blue(dark))
            plain=ImageColor.getrgb('white' if dark else blue.INK)
            for area in ((55,190,286,300),(514,190,811,300),(55,408,950,535)):
                colors=marked.crop(area).getcolors(120000)
                self.assertGreater(sum(n for n,c in colors if c==hot),1000)
                self.assertFalse(any(c==plain for _,c in colors))
            diff=ImageChops.difference(marked,original)
            for area in ((286,190,514,300),(811,190,1080,300),(0,300,1080,540)):
                self.assertIsNone(diff.crop(area).getbbox())
            # Both night foreground colors have blue=255, so this channel preserves the glyph mask.
            if dark:self.assertIsNone(diff.getchannel('B').getbbox())

    def test_three_line_explicit_highlights_replace_default(self):
        lines=['工具会消失吗','如何用 AI 修图','关键在体验']
        for dark in (True,False):
            hot=ImageColor.getrgb(blue.heading_blue(dark))
            plain=blue.scenery(dark).copy()
            single=plain.copy()
            blue.title(plain,lines,dark,dict(highlight=[]))
            blue.title(single,lines,dark,dict(highlight=['AI']))
            self.assertFalse(any(c==hot for _,c in plain.crop((0,186,1080,530)).getcolors(400000)))
            self.assertTrue(any(c==hot for _,c in single.crop((340,305,440,400)).getcolors(10000)))
            l,t,r,b=ImageChops.difference(plain,single).getbbox()
            self.assertTrue(330<=l<r<=450 and 300<=t<b<=408)

    def test_night_caption_uses_title_blue(self):
        for dark in (True,False):
            frame=blue.scenery(dark).copy()
            blue.masthead(frame,dark)
            blue.title(frame,['换成新题','得分还涨吗？'],dark)
            blue.sub(frame,'只提高了 0.55 个百分点。',['0.55 个百分点'],dark)
            mark=ImageColor.getrgb(blue.heading_blue(dark))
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
            mark=ImageColor.getrgb(blue.heading_blue(dark))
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

    def test_fixed_title_across_shots(self):
        for dark in (True, False):
            title=['开源 AI 视频新玩法','用代码生成可编辑的3D世界']
            cfg=blue.config(dict(slides=[{},{}],headline=title),{},choice='night' if dark else 'sky')
            base=blue.background(cfg)
            shots=[dict(kind='list',lines=['一','二'],at=i) for i in range(2)]
            story=blue.Story(Path('.'),cfg,[0,1],[0,2,4],shots,['开头','结尾'],None,base)
            original=story.still(0).crop((0,0,1080,560))
            delta=ImageChops.difference(original,base.crop((0,0,1080,560)))
            for top,y in ((245,334),(395,455)):
                l,t,r,b=delta.crop((0,top,1080,top+150)).getbbox()
                self.assertEqual(l,60)
                self.assertLessEqual(r,1020)
                self.assertAlmostEqual(top+(t+b)/2,y,delta=1)
            for frame in story.frames():
                self.assertIsNone(ImageChops.difference(original,frame.crop((0,0,1080,560))).getbbox())

    def test_partial_accent_keeps_prefix_and_suffix(self):
        text=['看懂 AI 的变化','从这个例子讲起']
        im=blue.scenery(True).copy()
        blue.title(im,text,True,dict(highlight=['AI']))
        hot=ImageColor.getrgb('#3986ff')
        def colors(x,y,w):return {v for n,v in im.crop((x,y,x+w,y+100)).getcolors(200000)}
        self.assertIn(hot,colors(250,283,120))
        self.assertIn((255,255,255),colors(60,283,160))
        self.assertIn((255,255,255),colors(380,283,300))
        self.assertNotIn(hot,colors(60,404,900))
        with self.assertRaises(ValueError):
            blue.config(dict(headline=text,slides=[{}]),{},dict(headline_layout=dict(highlight=['不存在'])))
        with self.assertRaises(ValueError):
            blue.title(im,['标题'*100,'第二行'],True)

    def test_private_avatar_copy_and_signoff(self):
        with TemporaryDirectory() as tmp:
            run=Path(tmp)/'run'
            icon=Path(tmp)/'personal.png'
            Image.new('RGB',(100,110),'red').save(icon)
            with patch.object(branding,'setting',return_value=str(icon)):
                self.assertEqual(branding.resolve(run,{}),icon)
                self.assertFalse(run.exists())
                saved=branding.resolve(run,{},save=True)
                self.assertEqual(saved.read_bytes(),icon.read_bytes())
                with self.assertRaises(ValueError):
                    branding.resolve(run,{'closing_avatar':'assets/../../personal.png'})
            self.assertEqual(saved,branding.resolve(run,{}))
            self.assertEqual(saved,branding.resolve(run,dict(closing_avatar='assets/公众号头像.png')))
            im=blue.background({'theme':'night'},saved)
            self.assertEqual(im.getpixel((460,1683)),(255,0,0))
            box=(0,1630,1080,1850)
            a,b,c,d=ImageChops.difference(im.crop(box),blue.scenery(True).crop(box)).getbbox()
            self.assertAlmostEqual((a+c)/2,540,delta=1)
            self.assertAlmostEqual((b+d)/2+1630,1683,delta=1)
            self.assertEqual(blue.panel({'kind':'signoff'},1,True,saved).getpixel((480,231)),(255,0,0))

    def test_two_synchronized_clips(self):
        left=Image.new('RGB',(960,704),'red')
        right=Image.new('RGB',(960,704),'blue')
        for f,expected in [(0,(255,0,0)),(1,(0,0,255))]:
            panel=blue.wipe(left,right,f,['之前','之后'])
            self.assertEqual(panel.getpixel((480,200)),expected)
            self.assertEqual(panel.getpixel((50,350)),(255,0,0))
            self.assertEqual(panel.getpixel((910,350)),(0,0,255))
