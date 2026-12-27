import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import contextlib,io
from PIL import Image
import film
from screen import W,H,A,B,render_panel,photo,photo_frame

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

    def test_source_sweep_is_ordered_and_keeps_ink_and_context(self):
        src=Image.new('RGB',(A+30,B+50),'white')
        src.putpixel((45,48),(0,0,0))
        src.save(self.r/'post.png')
        shot=dict(kind='photo',asset='post.png',mark_crop=[20,30,A+20,B+30],
                  mark_lines=[[30,40,330,60],[30,90,130,110]],mark_span=[.25,.75])
        prepared=photo(self.r,shot)
        clean,mid,next_row,end,hold=[photo_frame(prepared,shot,f) for f in (0,.5,.6875,.75,1)]
        white=(255,255,255)
        yellow=(255,226,133)
        self.assertEqual(clean.getpixel((20,15)),white)
        self.assertEqual(mid.getpixel((25,18)),(0,0,0))
        self.assertEqual(mid.getpixel((209,15)),yellow)
        self.assertEqual(mid.getpixel((210,15)),white)
        self.assertEqual(mid.getpixel((20,65)),white)
        self.assertEqual(next_row.getpixel((309,15)),yellow)
        self.assertEqual(next_row.getpixel((59,65)),yellow)
        self.assertEqual(next_row.getpixel((60,65)),white)
        self.assertEqual(end.getpixel((109,65)),yellow)
        self.assertEqual(end.getpixel((110,65)),white)
        self.assertEqual(end.tobytes(),hold.tobytes())
        self.assertEqual(clean.tobytes(),src.crop(shot['mark_crop']).tobytes())

    def test_bad_source_marks_rejected_before_render(self):
        (self.r/'assets').mkdir()
        Image.new('RGB',(90,120),'white').save(self.r/'assets'/'source.png')
        shot=dict(kind='photo',at=0,asset='source.png',mark_lines=[[10,20,60,40]])
        self.data['slides'][0]['shots']=[shot]
        film.write(self.r/'04-course-video.json',self.data)
        film.prepare(self.r)
        for change in (dict(kind='clip'),dict(zoom=1.1),dict(mark_crop=[0,0,50,40]),
                       dict(mark_lines=[]),dict(mark_lines=[[20,30,10,35]]),
                       dict(mark_lines=[[0,0,91,120]]),dict(mark_span=[.9,.8])):
            with self.subTest(change=change),patch.dict(shot,change):
                film.write(self.r/'04-course-video.json',self.data)
                with self.assertRaises(ValueError):film.prepare(self.r)

    def test_preview_before_recording_or_animation(self):
        self.data['slides'][0]['shots']=[dict(kind='wipe',at=0,asset='a.mp4',right_asset='b.mp4')]
        self.data['slides'][-1]['narration']='我们下期见。'
        film.write(self.r/'04-course-video.json',self.data)
        with self.assertRaises(ValueError):film.prepare(self.r)
        data,words,ix,shots,text,bg=film.prepare(self.r,require_media=False)
        self.assertEqual(shots[-1]['kind'],'signoff')
        args=SimpleNamespace(directory=self.r,command='preview',theme=None,design=None,
                             still=len(shots)-1,out=self.r/'preview.png',profile=None,audio=None)
        with patch.object(film,'voice_edit',side_effect=AssertionError),patch.object(film,'voice_api',side_effect=AssertionError),contextlib.redirect_stdout(io.StringIO()):
            film.build(args)
        with Image.open(args.out) as preview:
            self.assertEqual(preview.size,(1080,1920))
        self.assertFalse((self.r/'course-video').exists())
        with self.assertRaises(ValueError):film.build(args)

    def test_supplementary_evidence_and_safe_wipe(self):
        sl=self.data['slides'][0]
        sl['evidence_links']=['https://example.com/details']
        sl['shots']=[dict(kind='wipe',at=0,asset='left.mp4',right_asset='right.mp4',labels=['晴','雨'])]
        film.write(self.r/'04-course-video.json',self.data)
        film.prepare(self.r,require_media=False)
        for field,value in [('right_asset','../file.mp4'),('labels',['少一个']),('right_offset',-1)]:
            with self.subTest(field=field),patch.dict(sl['shots'][0],{field:value}):
                film.write(self.r/'04-course-video.json',self.data)
                with self.assertRaises(ValueError):film.prepare(self.r,require_media=False)
        sl['evidence_links']=['https://example.org/a?token=test']
        film.write(self.r/'04-course-video.json',self.data)
        with self.assertRaises(ValueError):film.prepare(self.r,require_media=False)

    def test_timeline_inclusive_start_exclusive_end(self):
        rows=[dict(start=0,end=.6,text='介绍'),dict(start=.85,end=1.4,text='继续')]
        shots=[dict(kind='clip',at=0,asset='片头.mp4',slide=1),dict(kind='signoff',at=1,slide=1)]
        lesson=dict(title='两行标题',slides=[dict(title='开场')])
        edges=film.make_timeline(lesson,[0],shots,rows,2.3,self.r,dict(provider='local',name='voice'))
        self.assertEqual(edges,[0,24,69])
        timeline=film.read(self.r/'timeline.json')
        self.assertEqual([shot['frames'] for shot in timeline['shots']],[24,45])
        self.assertEqual(timeline['shots'][-1]['end_frame'],69)
        self.assertAlmostEqual(timeline['slides'][0]['captions'][1]['speech_end'],1.4)

    def test_time_cache_binds_source_speed_and_script(self):
        audio=self.r/'recording.wav'
        audio.write_bytes(b'original audio')
        wav=self.r/'voice.wav'
        wav.write_bytes(b'edited')
        rows=self.r/'rows.json'
        film.write(rows,[dict(text='开头')])
        film.write(self.r/'key.json',dict(source=film.sha(audio),speed=1.12,tail=.9,cuts=['开头'],fps=30,
                                           voice_sha256=film.sha(wav),rows_sha256=film.sha(rows)))
        with patch.object(film,'wav_seconds',return_value=3),patch.object(film,'voice_edit',side_effect=RuntimeError('fresh')):
            self.assertTrue(film.timed_voice(audio,1.12,['开头'],self.r,.9,self.r)[3])
            for speed,words,tail in [(1.0,['开头'],.9),(1.12,['换词'],.9),(1.12,['开头'],.4)]:
                with self.assertRaisesRegex(RuntimeError,'fresh'):film.timed_voice(audio,speed,words,self.r,tail,self.r)
            wav.write_bytes(b'changed')
            with self.assertRaises(ValueError):film.timed_voice(audio,1.12,['开头'],self.r,.9,self.r)
            audio.write_bytes(b're-recorded')
            with self.assertRaisesRegex(RuntimeError,'fresh'):film.timed_voice(audio,1.12,['开头'],self.r,.9,self.r)

if __name__=='__main__':unittest.main()
