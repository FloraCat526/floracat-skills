import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import film
from screen import W,H,A,B,render_panel

class VerticalTest(unittest.TestCase):
    def setUp(self):
        self.scratch=TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.r=Path(self.scratch.name)
        req=dict(topic_title="智能体更新后，原来的题还能做对吗？",url="https://example.com/article",summary_zh="一个问题",approval_source="local_cli",generation_channels=["course_video"],confirmed_by_user=True)
        self.req=req
        self.data=dict(title=req['topic_title'],source_urls=[req['url']],slides=[
          dict(slide_no=i+1,title="复核结果",bullets=["独立评估","核实原文"],narration="本次测试分为两组。换一道题，答案会改变吗？") for i in range(5)])
        film.write(self.r/'request.json',req)
        film.write(self.r/'04-course-video.json',self.data)
    def test_other_topic_and_fallback(self):
        d,words,ix,shots,voice,base=film.prepare(self.r)
        self.assertEqual((W,H),base.size)
        self.assertEqual(len(ix),5)
        self.assertTrue(5<=len(shots)<=15)
        self.assertEqual(voice.replace('\n',''),''.join(words))
        self.assertEqual([s['at'] for s in shots],sorted(set(s['at'] for s in shots)))
        for shot in shots:self.assertEqual(render_panel(shot).size,(A,B))
    def test_approval_and_url(self):
        film.write(self.r/'request.json',{**self.req,'confirmed_by_user':False})
        with self.assertRaises(ValueError):film.prepare(self.r)
        film.write(self.r/'request.json',self.req)
        self.data['slides'][2]['source_urls']=['https://other.example.com']
        film.write(self.r/'04-course-video.json',self.data)
        with self.assertRaises(ValueError):film.prepare(self.r)
    def test_keep_media_local(self):
        with self.assertRaises(ValueError):film.safe_asset(self.r,'../request.json')
    def test_edits_should_invalidate_old_cuts(self):
        self.data['slides'][1]['cuts']=['内容与原文不符。']
        film.write(self.r/'04-course-video.json',self.data)
        with self.assertRaises(ValueError):film.prepare(self.r)
    def test_stamps(self):
        self.assertEqual(film.stamp(59.9997),'00:01:00,000')
if __name__=='__main__':unittest.main()
