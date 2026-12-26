import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import delivery


class DeliveryTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run_dir = Path(tmp.name)
        self.folder = self.run_dir / 'course-video'
        self.folder.mkdir()
        self.video = self.folder / 'video.mp4'
        self.ff = os.getenv('FLORA_FFMPEG') or delivery.imageio_ffmpeg.get_ffmpeg_exe()
        subprocess.run([self.ff, '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=90x160:r=10:d=1',
                        '-c:v', 'libx264', self.video], check=True)
        self.timeline = dict(title='<script>危险</script>', duration=1, fps=10, slides=[
            dict(start=0, title='开场 & 介绍', captions=[dict(text='AI', spoken_text='人工智能', end=.5)]),
            dict(start=.5, title='结尾', captions=[dict(text='下期见。', end=1)])])
        (self.folder / 'timeline.json').write_text(json.dumps(self.timeline), encoding='utf-8')

    def frame_count(self, path):
        raw = subprocess.check_output([self.ff, '-v', 'error', '-xerror', '-i', path,
                                       '-pix_fmt', 'gray', '-f', 'rawvideo', 'pipe:1'])
        return len(raw) // (90 * 160)

    def test_preview_sentence_boundary(self):
        slides = [dict(captions=[dict(text='介绍完了。', end=20.433, speech_end=20.12)]),
                  dict(captions=[dict(text='接下来，', end=23), dict(text='演示。', end=27)])]
        self.assertEqual(delivery._preview_end(slides, 60), 20.433)
        self.assertEqual(delivery._preview_end([], 60), 23)
        self.assertEqual(delivery._preview_end(slides, 8), 8)

    def test_short_silent_movie_and_escaped_page(self):
        old = self.video.read_bytes()
        lesson = dict(slides=[
            dict(narration='人工智能', evidence_note='</p><script>alert(1)</script>',
                 evidence_links=['https://example.org/a?name=1&value=2', 'javascript:x',
                                 'file:///secret', 'https://[x', 'https://user:pw@example.org/',
                                 'https://example.org:abcdef', 'https://x/"onclick="evil']),
            dict(narration='下期见。')])
        (self.run_dir / '04-course-video.json').write_text(json.dumps(lesson), encoding='utf-8')
        result = delivery.export(self.run_dir)
        self.assertEqual(result['preview_sec'], 1)
        self.assertEqual(self.frame_count(self.run_dir / '开场预览.mp4'), 10)
        self.assertEqual(self.video.read_bytes(), old)
        for name in ['片尾.png', '封面.png']:
            self.assertTrue((self.run_dir / name).read_bytes().startswith(b'\x89PNG'))
        page = (self.run_dir / '选题与核验.html').read_text(encoding='utf-8')
        for text in ['&lt;script&gt;', '开场 &amp; 介绍', 'data-t="0.5"', 'name=1&amp;value=2', '未核验']:
            self.assertIn(text, page)
        for text in ['javascript:', 'file://', 'user:pw', ':abcdef', 'onclick="evil', '<script>alert', 'audio.mp3']:
            self.assertNotIn(text, page)

    def test_cli_and_spoken_text_fallback(self):
        raw = subprocess.check_output([sys.executable, '-B', delivery.__file__, self.run_dir,
                                       '--cover-sec', '0', '--preview-sec', '.4'])
        self.assertEqual(json.loads(raw)['cover_sec'], 0)
        self.assertEqual(self.frame_count(self.run_dir / '开场预览.mp4'), 4)
        self.assertEqual((self.run_dir / '口播稿.txt').read_text(encoding='utf-8'), '人工智能\n下期见。\n')

    def test_invalid_timing_and_failed_encoding(self):
        for values in [dict(cover_sec=-1), dict(cover_sec=1), dict(preview_sec=0), dict(preview_sec=float('nan'))]:
            with self.assertRaises(ValueError):
                delivery.export(self.run_dir, **values)
        old = self.run_dir / '封面.png'
        old.write_bytes(b'previous cover')
        with patch.dict(os.environ, FLORA_FFMPEG=str(self.run_dir / 'missing')), self.assertRaises(OSError):
            delivery.export(self.run_dir)
        self.assertEqual(old.read_bytes(), b'previous cover')
        self.assertFalse(list(self.run_dir.glob('.delivery-*')))


if __name__ == '__main__':
    unittest.main()
