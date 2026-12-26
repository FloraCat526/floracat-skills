#!/usr/bin/env python3
"""从本期已渲染的视频和时间线离线导出封面、片尾、预览、口播稿和审片页。"""
from __future__ import annotations

import argparse
import json
import math
import os
from html import escape
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

import imageio_ffmpeg
from draft import public_url


FILES = ('封面.png', '片尾.png', '开场预览.mp4', '口播稿.txt', '选题与核验.html')


def _read(path):
    return json.loads(path.read_text(encoding='utf-8-sig')) if path.is_file() else {}


def _preview_end(slides, duration):
    """优先在一段讲解结束时收尾，其次选完整句子，再选停顿较长的字幕边界。"""
    if duration <= 26:
        return duration
    choices = []
    for slide in slides:
        cues = slide.get('captions', [])
        for cue in cues:
            end = float(cue['end'])
            if not 20 <= end <= 26:
                continue
            pause = end - float(cue.get('speech_end', end))
            complete = str(cue.get('spoken_text') or cue.get('text', '')).rstrip(' ”」』').endswith(tuple('。！？.!?'))
            choices.append((pause >= 0, complete, cue is cues[-1], pause >= .12, -abs(end - 23), end))
    return max(choices)[-1] if choices else 23.


def _links(urls):
    """只生成有明确主机名的 HTTP(S) 链接。页面自身不加载外部资源。"""
    links = []
    for url in dict.fromkeys(v for v in urls if isinstance(v, str)):
        if not public_url(url):
            continue
        parsed = urlsplit(url)
        label = parsed.hostname + parsed.path.rstrip('/')
        links.append(f'<a href="{escape(url)}" target="_blank" rel="noreferrer noopener">{escape(label)}</a>')
    return '<br>'.join(links)


def _page(video_dir, tl, lesson, manifest, request):
    title = escape(tl.get('title') or lesson.get('title') or '视频审阅')
    summary = escape(lesson.get('summary') or request.get('summary_zh') or '')
    entries = []
    sources = [request.get('url')]
    for doc in (lesson, manifest, request):
        sources.extend(doc.get('source_urls') or [])
    for i, slide in enumerate(tl['slides']):
        start = float(slide['start'])
        if not 0 <= start < float(tl['duration']):
            raise ValueError('章节起始时间超出视频范围')
        text = lesson.get('slides', [])[i] if i < len(lesson.get('slides', [])) else {}
        chapter = escape(slide.get('title') or text.get('title') or f'第 {i+1} 段')
        note = escape(text.get('evidence_note') or '')
        sources.extend(text.get('evidence_links') or [])
        links = _links(text.get('evidence_links') or text.get('source_urls') or [])
        stamp = f'{int(start)//60:02d}:{int(start)%60:02d}'
        entries.append(f'<li><button data-t="{start}"><b>{stamp}</b>{chapter}</button><p>{note}</p><div>{links}</div></li>')
    nav = [('course-video/video.mp4', '完整视频'), ('开场预览.mp4', '预览'), ('封面.png', '封面'),
           ('片尾.png', '片尾'), ('口播稿.txt', '口播稿')]
    for filename, label in [('captions.srt', '字幕'), ('audio.mp3', '旁白')]:
        if (video_dir / filename).is_file():
            nav.append(('course-video/' + filename, label))
    downloads = ' '.join(f'<a href="{path}">{label}</a>' for path, label in nav)
    credit = escape(lesson.get('art_credit') or '')
    theme = escape(manifest.get('theme_name') or '')
    return f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer"><title>{title} · 本地审片</title>
<style>
body{{background:#091a37;color:#f0f6ff;font:16px/1.65 system-ui,sans-serif;margin:0}}
main{{max-width:1060px;padding:26px;margin:auto;display:grid;gap:36px;grid-template-columns:minmax(260px,390px) 1fr}}
aside{{position:sticky;top:20px;align-self:start}}video{{width:100%;aspect-ratio:9/16;max-height:74vh;border-radius:16px}}
nav{{display:flex;flex-wrap:wrap;gap:5px 15px}}a,b,small{{color:#8ac5ff}}a{{font-size:14px;overflow-wrap:anywhere}}
h1{{font-size:28px;line-height:1.4}}h2{{font-size:19px}}p{{margin:6px 0;color:#ccdbef}}
ol{{padding:0;list-style:none}}li,footer{{border-top:1px solid #284563;padding:14px 0}}
button{{text-align:left;cursor:pointer;border:0;background:none;color:inherit;font:inherit;font-weight:600;padding:0}}
button:hover,li.now button{{color:#6db8ff}}b{{margin-right:18px;font-variant-numeric:tabular-nums}}
@media(max-width:730px){{main{{display:block;padding:16px}}aside{{position:static;margin-bottom:20px}}video{{max-height:62vh}}}}
</style><main><aside><video id="v" controls playsinline preload="metadata" poster="封面.png" src="course-video/video.mp4"></video>
<nav>{downloads}</nav></aside>
<article><small>诗与沅方　{theme}　{float(tl['duration']):.1f} 秒　·　本地草稿</small>
<h1>{title}</h1><p>{summary}</p><h2>点击章节定位画面</h2><ol>{''.join(entries)}</ol>
<footer><h2>来源与核验</h2><p>请逐项核对原始出处、口播和画面。导出过程未核验事实或发布视频。</p>
{_links(sources) or '未提供可用的来源链接。'}<p>{credit}</p></footer></article></main>
<script>
const video=document.getElementById('v'), buttons=[...document.querySelectorAll('button[data-t]')];
buttons.forEach(b=>b.onclick=()=>{{video.currentTime=Number(b.dataset.t);video.play();if(innerWidth<=730)video.scrollIntoView({{block:'center'}})}});
video.ontimeupdate=()=>buttons.forEach((b,i)=>b.parentElement.classList.toggle('now',video.currentTime>=+b.dataset.t&&(!buttons[i+1]||video.currentTime<+buttons[i+1].dataset.t)));
</script></html>'''


def export(run, *, cover_sec=None, preview_sec=None):
    run = Path(run).expanduser().resolve()
    folder = run / 'course-video'
    video = folder / 'video.mp4'
    if not video.is_file() or not (folder / 'timeline.json').is_file():
        raise ValueError('请提供已渲染的 course-video/video.mp4 与 timeline.json')
    tl = _read(folder / 'timeline.json')
    slides, duration, fps = tl['slides'], float(tl['duration']), float(tl.get('fps', 30))
    if not slides or not all(math.isfinite(n) and n > 0 for n in (duration, fps)):
        raise ValueError('请检查时间线的章节、时长和帧率')
    cover = min(1.2, duration / 3) if cover_sec is None else float(cover_sec)
    preview = _preview_end(slides, duration) if preview_sec is None else float(preview_sec)
    if not 0 <= cover < duration or not math.isfinite(preview) or preview <= 0:
        raise ValueError('封面时间须在片内，预览时长须为正数')
    preview = min(preview, duration)
    lesson = _read(run / '04-course-video.json')
    lines = [sl['narration'].strip() for sl in lesson.get('slides', [])]
    if not lines:
        lines = [''.join(c.get('spoken_text') or c['text'] for c in s['captions']) for s in slides]
    if len(lines) != len(slides) or not all(lines):
        raise ValueError('请检查口播稿与时间线的段落')
    page = _page(folder, tl, lesson, _read(folder / 'render-manifest.json'), _read(run / 'request.json'))
    cmd = [os.getenv('FLORA_FFMPEG') or imageio_ffmpeg.get_ffmpeg_exe(), '-nostdin', '-v', 'error',
           '-xerror', '-protocol_whitelist', 'file,pipe', '-f', 'mov']
    # Stage the five files together. A failed encode must not replace an existing delivery.
    with TemporaryDirectory(dir=run, prefix='.delivery-') as directory:
        tmp = Path(directory)
        for filename, when in zip(FILES[:2], (cover, max(0, duration - .5))):
            frame = max(0, min(int(when * fps), math.ceil(duration * fps) - 1))
            subprocess.run([*cmd, '-ss', f'{frame / fps:.6f}', '-i', video, '-frames:v', '1',
                            '-an', '-update', '1', tmp / filename], check=True)
        fade = min(.12, preview / 4)
        effects = ['-vf', f'fade=t=out:st={preview-fade}:d={fade}',
                   '-af', f'afade=t=out:st={preview-fade}:d={fade}'] if preview < duration else []
        subprocess.run([*cmd, '-i', video, '-t', str(preview), '-map', '0:v:0', '-map', '0:a:0?',
                        *effects, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p',
                        '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', tmp / FILES[2]], check=True)
        (tmp / FILES[3]).write_text('\n'.join(lines) + '\n', encoding='utf-8')
        (tmp / FILES[4]).write_text(page, encoding='utf-8')
        if not all((tmp / f).is_file() and (tmp / f).stat().st_size for f in FILES):
            raise ValueError('导出不完整，请核对时间线与视频时长')
        for f in FILES:
            (tmp / f).replace(run / f)
    return dict(cover_sec=cover, preview_sec=preview, files=list(FILES))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path, metavar='RUN')
    parser.add_argument('--cover-sec', type=float, help='封面位置，单位为秒')
    parser.add_argument('--preview-sec', type=float, help='预览时长，单位为秒')
    args = parser.parse_args()
    try:
        print(json.dumps(export(args.run, cover_sec=args.cover_sec, preview_sec=args.preview_sec), ensure_ascii=False))
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
