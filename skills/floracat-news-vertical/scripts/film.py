#!/usr/bin/env python3
"""把已确认的 FloraCat 讲稿与实际录音合成为私有的 9:16 视频草稿。"""
from __future__ import annotations
import argparse,hashlib,html,json,os,re,subprocess,sys,shutil,tempfile,wave,math,contextlib
from pathlib import Path
from urllib.parse import urlsplit
from datetime import datetime
import imageio_ffmpeg
from screen import W,H,Image,photo
import blue, branding, delivery
from themes import NAMES, normalize
from draft import evidence, public_url
from local_settings import ASR_HOME, VOICE_NAME
HOME=Path.home()
_runtime=HOME/'.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3.12'
ASRPY=Path(os.getenv('FLORA_ASR_PYTHON') or (_runtime if _runtime.is_file() else sys.executable)).expanduser()
FF=os.getenv('FLORA_FFMPEG') or imageio_ffmpeg.get_ffmpeg_exe()
FPS=30
HERE=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def ff(*args):
    subprocess.run([FF,'-nostdin','-v','error','-y',*map(str,args)],check=True)
def check(cond,msg):
    if not cond:raise ValueError(msg)
def split(text):
    # Keep punctuation, English tokens, and decimal numbers intact.
    parts=re.findall(r'.+?(?:[，、。！？；：,!?;…]+[”」』]*|$)',text.replace('\n',''))
    out=[]
    for phrase in parts:
        words=re.findall(r'[a-zA-Z0-9.+_/-]+|.',phrase)
        while len(words)>15:
            k=min(13,(len(words)+1)//2)
            out.append(''.join(words[:k]));words=words[k:]
        if out and (len(phrase)<=4 or len(out[-1])<=4) and len(out[-1])+len(''.join(words))<=14 and not out[-1].endswith(('？','！','。')):
            out[-1]+=''.join(words)
        else:out.append(''.join(words))
    return [s for s in out if s.strip()]
def default_shots(sl,cuts,assets):
    n=sl['slide_no']
    hint=sl.get('eyebrow') or 'AI 资讯喵'
    lines=[sl['title']]+[x for x in sl['bullets'] if x.strip()][:3]
    pics=sorted((x for x in assets.glob(f'{n:02d}.*') if x.suffix.lower() in {'.jpg','.png','.webp','.jpeg','.mp4','.mov'}),
                key=lambda x:(x.suffix.lower() not in ('.mp4','.mov'), x.name))
    cover=1 if pics and len(cuts)>1 else 0
    result=[]
    if pics:
        filename=pics[0].name
        result.append(dict(kind='clip' if pics[0].suffix.lower() in {'.mp4','.mov'} else 'photo',asset=filename,at=0))
        if not cover:return result
    count=min(len(lines)-1,len(cuts)-cover)
    for i in range(count):
        at=cover+i*(len(cuts)-cover)//count
        result.append(dict(at=at,kind='list',label=hint,lines=lines,focus=i+1))
    return result

def prepare(run,theme=None,design=None,*,require_media=True):
    req=evidence(run)
    data=read(run/'04-course-video.json')
    check(data['source_urls']==[req['url']] and data['title'].strip()==req['topic_title'].strip(),'选题或引用与确认记录不一致')
    check(5<=len(data['slides'])<=12,'本模板支持 5 至 12 段')
    data.setdefault('source_label',(req.get('source_name') or urlsplit(req['url']).hostname)+'   '+req.get('published_at','')[:10].replace('-','.'))
    if design is None:
        for path in (run/'design.json',run/'course-video/design.json'):
            if path.is_file():
                design=path
                break
    spec=read(design) if design is not None else None
    cfg=blue.config(data,read(run/'request.json'),spec,theme)
    data['design']=cfg
    avatar=branding.resolve(run,cfg)
    words=[];shots=[];idx=[];texts=[]
    for n,sl in enumerate(data['slides'],1):
        check(sl.get('slide_no',n)==n and sl.get('source_urls',data['source_urls']) in ([],data['source_urls']),f'第 {n} 段编号或出处不符')
        refs=sl.get('evidence_links',[])
        check(isinstance(refs,list) and all(public_url(link) for link in refs),f'第 {n} 段补充来源无效')
        sl['slide_no']=n
        txt=sl['narration'].strip()
        cuts=sl.get('cuts') or split(txt)
        check(cuts and all(s.strip() for s in cuts) and re.sub(r'\s','',''.join(cuts))==re.sub(r'\s','',txt),f'第 {n} 段字幕与口播不一致')
        seq=sl.get('shots') or default_shots(sl,cuts,run/'assets')
        if not sl.get('shots') and n==len(data['slides']) and cuts[-1].strip().rstrip('。！!') in ('我们下期见','下期见'):
            seq=[q for q in seq if q['at']<len(cuts)-1]+[dict(at=len(cuts)-1,kind='signoff')]
        check(bool(seq) and all(type(q.get('at'))==int for q in seq) and seq[0]['at']==0 and [s['at'] for s in seq]==sorted(set(s['at'] for s in seq)) and seq[-1]['at']<len(cuts),f'第 {n} 段分镜位置有误')
        for s in seq:
            shot={**s,'at':s['at']+len(words),'slide':n}
            if any(k in shot for k in ('mark_lines','mark_span','mark_crop')):
                check(shot['kind']=='photo' and 'mark_lines' in shot,'原文划线请使用 photo 镜头并提供 mark_lines')
            if shot['kind'] in ('photo','clip','wipe'):
                safe_asset(run,shot['asset'],required=require_media)
                if require_media and 'mark_lines' in shot:
                    photo(run/'assets',shot)
                if shot['kind']=='wipe':
                    safe_asset(run,shot['right_asset'],required=require_media)
                    labels=shot.get('labels')
                    if labels is not None:
                        check(isinstance(labels,list) and len(labels)==2 and all(isinstance(v,str) and v.strip()
                              and v.splitlines()==[v] for v in labels),'对比标签须为两个短词')
                        blue.wipe(Image.new('RGB',(960,704)),Image.new('RGB',(960,704)),.5,labels)
                for field in ('offset','right_offset'):
                    if field in shot:
                        value=float(shot[field])
                        check(math.isfinite(value) and value>=0,'素材起点须为非负秒数')
            else:blue.panel(shot,1,cfg['theme']=='night',avatar)
            shots.append(shot)
        idx.append(len(words));words.extend(cuts);texts.append(txt)
    overrides=data.get('caption_overrides',{})
    for k,v in overrides.items():
        check(str(k).isdigit() and int(k)<len(words) and isinstance(v,str) and v.strip(), '显示字幕覆盖项有误')
    base=blue.validate(cfg,[overrides.get(str(i),word) for i,word in enumerate(words)],avatar)
    return data,words,idx,shots,'\n'.join(texts),base
def safe_asset(run,name,*,required=True):
    root=(run/'assets').resolve()
    p=(root/name).resolve()
    check(not Path(name).is_absolute() and root in p.parents and (not required or p.is_file()),'请检查本期 assets 内的素材 '+str(name))
    return p
def voice_api(text,out,profile):
    check(VOICE_NAME,"使用 API 前请在本机设置已获授权的 FLORA_VOICE_NAME。")
    from ip_studio.audio.profiles import VoiceProfileStore
    from ip_studio.audio.minimax import MiniMaxSpeechProvider
    check(os.environ.get('MINIMAX_API_KEY'),'没有可用的 MiniMax API 配置。可用网页音色生成后传入 --audio。')
    check(not out.exists(),'已有录音，未重复合成。请使用 --audio。')
    try:
        v=VoiceProfileStore().get(profile)
        check(v.status=='ready' and v.provider=='minimax' and v.display_name==VOICE_NAME,'音色不匹配')
        MiniMaxSpeechProvider(base_url='https://api.minimaxi.com').synthesize(text,v,out)
    except Exception:
        raise ValueError('未能合成。请核对音色、账户或服务状态。未自动重试。') from None
def wav_seconds(p):
    with wave.open(str(p),'rb') as f:return f.getnframes()/f.getframerate()
def align(w,words,temp):
    check(ASRPY.exists(),'找不到本机 ASR Python 3.12，请设置 FLORA_ASR_PYTHON')
    write(temp/'cuts.json',words)
    subprocess.run([str(ASRPY),'-B',str(HERE/'align.py'),str(w),str(temp/'cuts.json'),str(temp/'aligned.json')],check=True)
    return read(temp/'aligned.json')
def voice_edit(audio,speed,words,temp):
    source=temp/'read.wav'
    ff('-i',audio,'-vn','-ac',1,'-ar',32000,'-c:a','pcm_s16le',source)
    raw=align(source,words,temp)
    with wave.open(str(source),'rb') as src:
        rate=src.getframerate()
        pcm=src.readframes(src.getnframes())
    # Shorten only measured gaps. Keep the release and intake at the edges.
    edited=bytearray();last=0
    for left,right in zip(raw,raw[1:]):
        a,b=left['end'],right['start']
        if b-a<.5:continue
        stop=round((a+.16)*rate)*2
        start=round((b-.19)*rate)*2
        edited.extend(pcm[last:stop]);last=start
    edited.extend(pcm[last:])
    with wave.open(str(temp/'trim.wav'),'wb') as out:
        out.setparams((1,2,rate,0,'NONE','not compressed'));out.writeframes(edited)
    wav=temp/'voice.wav'
    ff('-i',temp/'trim.wav','-af',f'atempo={speed},highpass=f=65,acompressor=threshold=0.09:ratio=2.2:attack=8:release=140,loudnorm=I=-16:TP=-2:LRA=7','-ar',48000,'-c:a','pcm_s16le',wav)
    aligned=align(wav,words,temp)
    return wav,wav_seconds(wav),aligned
def stamp(sec):
    x=int(round(sec*1000))
    return f'{x//3600000:02}:{x//60000%60:02}:{x//1000%60:02},{x%1000:03}'
def make_timeline(data,ix,shots,rows,dur,out,voice):
    # Display holds through the short quiet gap. Retain the acoustic boundaries separately.
    edges=[0]+[round(max(0,r['start']-.05)*FPS) for r in rows[1:]]+[math.ceil(dur*FPS-1e-8)]
    srt=[]
    for j,r in enumerate(rows):
        check(edges[j+1]>edges[j],f'第 {j+1} 句过短')
        r['speech_start']=r['start'];r['speech_end']=r['end']
        r['start']=round(edges[j]/FPS,3);r['end']=round(min(dur,edges[j+1]/FPS),3)
        srt.append(f"{j+1}\n{stamp(r['start'])} --> {stamp(r['end'])}\n{r['text'].strip().rstrip('。，、；：')}\n")
    slides=[]
    for i,sl in enumerate(data['slides']):
        rg=rows[ix[i]:ix[i+1] if i+1<len(ix) else None]
        slides.append(dict(slide_no=i+1,title=sl['title'],start=rg[0]['start'],duration=round(rg[-1]['end']-rg[0]['start'],3),motion=sl.get('motion','focus'),captions=rg))
    plan=[dict(start_frame=edges[s['at']],kind=s['kind'],slide=s['slide'],caption_index=s['at']) for s in shots]
    for i,item in enumerate(plan):
        item['end_frame']=plan[i+1]['start_frame'] if i+1<len(plan) else edges[-1]
        item['frames']=item['end_frame']-item['start_frame']
        for field in ('asset','right_asset','offset','right_offset','mark_lines','mark_span','mark_crop'):
            if field in shots[i]:item[field]=shots[i][field]
    timing=dict(title=data['title'],tts_provider=voice['provider'],voice=voice['name'],duration=round(dur,4),fps=FPS,frames=edges[-1],slides=slides,shots=plan)
    write(out/'timeline.json',timing)
    (out/'captions.srt').write_text('\n'.join(srt),encoding='utf8')
    return edges
@contextlib.contextmanager
def clip_reader(root,s):
    path=safe_asset(root,s['asset'])
    A,B=blue.AW,blue.AH
    limit=s.get('_frames')
    count=0
    command=[FF,'-v','error','-nostdin','-stream_loop','-1','-ss',str(float(s.get('offset',0))),
             '-i',str(path),'-an','-vf',f'fps={FPS},scale={A}:{B}:force_original_aspect_ratio=increase,crop={A}:{B}']
    if limit is not None:command+=['-frames:v',str(limit)]
    command+=['-f','rawvideo','-pix_fmt','rgb24','pipe:1']
    p=subprocess.Popen(command,stdout=subprocess.PIPE)
    def get():
        nonlocal count
        buf=p.stdout.read(A*B*3)
        check(len(buf)==A*B*3,'无法读取视频素材 '+path.name)
        count+=1
        return Image.frombytes('RGB',(A,B),buf)
    try:
        yield get
        if count==limit:check(p.wait()==0,'素材解码失败 '+path.name)
    finally:
        # A cancelled render may leave a read-only decoder blocked on an unfinished frame.
        if p.poll() is None:
            p.kill()
            p.wait()
        p.stdout.close()
def render(story,ix,mix,out,copy_audio=False):
    edges=story.edges
    audio_args=['-c:a','copy'] if copy_audio else ['-c:a','aac','-b:a','192k']
    cmd=[FF,'-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','pipe:0','-i',str(mix),'-map','0:v','-map','1:a','-vf','scale=out_color_matrix=bt709:in_range=full:out_range=tv,format=yuv420p','-c:v','libx264','-preset','veryfast','-crf','16','-threads','5','-g','60','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',*audio_args,'-movflags','+faststart','-metadata','comment=AI-assisted editorial draft / FloraCat',str(out/'video.mp4')]
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    catches={min(edges[-1]-1,edges[k]+14):n+1 for n,k in enumerate(ix)}
    (out/'slides').mkdir()
    try:
        for fr,canvas in enumerate(story.frames()):
            if fr in catches:
                n=catches[fr]
                canvas.save(out/'slides'/f'slide-{n:02}.png')
                print(f'画面 {n} / {len(ix)}',flush=True)
            p.stdin.write(canvas.tobytes())
        p.stdin.close()
        check(p.wait()==0,'视频编码失败')
    finally:
        if p.poll() is None:p.terminate();p.wait()
def probe_video(p):
    script="""import sys,json,av
with av.open(sys.argv[1]) as c:
    v=c.streams.video[0];a=c.streams.audio[0]
    print(json.dumps([v.width,v.height,float(v.average_rate),float(v.duration*v.time_base),float(a.duration*a.time_base),v.frames]))
"""
    env=os.environ.copy()
    env['PYTHONPATH']=str(ASR_HOME/'asr-deps')
    return json.loads(subprocess.check_output([ASRPY,'-B','-c',script,p],env=env))
def restyle(args,run,data,words,ix,shots,bg):
    """仅重绘画面，完整保留同一片的音轨和字幕时序。"""
    check(not args.audio and not args.profile,'换模板时不接受新音轨或合成请求')
    check(args.out is not None,'换模板请传 --out 指定新 MP4 文件')
    dest=args.out.expanduser().resolve()
    check(not dest.exists(),'请指定未使用的输出文件名')
    original=run/'course-video'
    meta=read(original/'render-manifest.json')
    check(sha(run/'04-course-video.json')==meta['lesson_sha256'],'讲稿已变动，请重新对齐')
    files={item['path']:item['sha256'] for item in meta['artifacts']}
    for name in ('timeline.json','video.mp4'):
        check(sha(original/name)==files[name],'原片或时间线发生变更，请先核对')
    tl=read(original/'timeline.json')
    cues=[c for sl in tl['slides'] for c in sl['captions']]
    display=[data.get('caption_overrides',{}).get(str(i),w) for i,w in enumerate(words)]
    check([c['text'] for c in cues]==display and tl['fps']==FPS,'字幕内容或帧率与原片不一致')
    edges=[round(c['start']*FPS) for c in cues]+[tl['frames']]
    check(edges[0]==0 and edges==sorted(set(edges)),'时间线无效')
    check([(edges[s['at']],s['kind']) for s in shots]==[(q['start_frame'],q['kind']) for q in tl['shots']],'镜头与原片不一致')
    story=blue.Story(run,data['design'],ix,edges,shots,display,clip_reader,bg)
    dest.parent.mkdir(parents=True,exist_ok=True)
    if args.still is not None:
        check(dest.suffix.lower()=='.png' and 0<=args.still<len(shots),'指定正确的镜头序号和新 PNG 文件名')
        still=story.still(args.still)
        with dest.open('xb') as f:still.save(f,format='PNG')
    else:
        check(dest.suffix.lower()=='.mp4','输出文件名应为 MP4')
        with tempfile.TemporaryDirectory(dir=dest.parent,prefix='.restyle-') as d:
            temp=Path(d)
            render(story,[],original/'video.mp4',temp,copy_audio=True)
            new=temp/'video.mp4'
            w,h,fps,vd,ad,n=probe_video(new)
            check((w,h,fps,n)==(W,H,FPS,tl['frames']) and abs(vd-ad)<.08,'音画时长或格式错误')
            ff('-xerror','-i',new,'-f','null','-')
            os.link(new,dest)
    print(NAMES[data['design']['theme']],dest)

def timed_voice(audio,speed,words,temp,tail,cache):
    """Reuse exact voice and cuts only. Render-time caption spellings do not change the audio."""
    key=dict(source=sha(audio),speed=speed,tail=tail,cuts=words.copy(),fps=FPS)
    if (cache/'key.json').is_file():
        old=read(cache/'key.json')
        if all(old.get(k)==v for k,v in key.items()):
            wav=cache/'voice.wav'
            check(sha(wav)==old['voice_sha256'] and sha(cache/'rows.json')==old['rows_sha256'],
                  '对时文件已变动，请核对 timing 目录或在新目录重新对时。')
            return wav,wav_seconds(wav),read(cache/'rows.json'),True
    wav,dur,rows=voice_edit(audio,speed,words,temp)
    frames=math.ceil(dur*FPS-1e-8)+round(tail*FPS)
    padded=temp/'padded.wav'
    ff('-i',wav,'-af',f'apad=whole_len={frames*(48000//FPS)}','-ar',48000,'-ac',1,padded)
    return padded,wav_seconds(padded),rows,False

def preview(args,run,data,words,ix,shots,bg):
    """Draft layout before voice generation. Indicative durations never enter the final timeline."""
    check(not args.audio and not args.profile,'排版预览无需音频或配音')
    check(args.out is not None and args.out.suffix.lower()=='.png','请用 --out 指定新 PNG 文件')
    j=args.still if args.still is not None else 0
    check(0<=j<len(shots),'镜头序号从 0 开始，请检查 --still 参数')
    dest=args.out.expanduser().resolve()
    check(not dest.exists(),'保留已有文件，请更换预览文件名')
    display=[data.get('caption_overrides',{}).get(str(i),w) for i,w in enumerate(words)]
    edges=[i*FPS for i in range(len(words)+1)]
    story=blue.Story(run,data['design'],ix,edges,shots,display,clip_reader,bg)
    frame=story.still(j)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open('xb') as f:frame.save(f,format='PNG')
    print(NAMES[data['design']['theme']],dest)

def build(args):
    run=args.directory.expanduser().resolve()
    data,words,ix,shots,text,bg=prepare(run,args.theme,args.design,require_media=args.command in ('render','restyle'))
    if args.command=='preview':
        return preview(args,run,data,words,ix,shots,bg)
    if args.command=='restyle':
        return restyle(args,run,data,words,ix,shots,bg)
    check(args.out is None and args.still is None,'--out 和 --still 仅供 preview 或 restyle 使用')
    target=run/'course-video'
    if args.command=='script':
        with (run/'口播稿.txt').open('x',encoding='utf-8') as f:f.write(text+'\n')
        print(run/'口播稿.txt');return
    check(not target.exists(),'保留已有成片，请在新的选题目录制作。')
    check(.9<=args.speed<=1.25,'语速设置应在 0.9 至 1.25 之间')
    check(0<=args.tail<=5,'片尾停留秒数请设在 0 到 5 之间')
    cache=run/'timing'
    if args.command=='time':
        check(not args.profile,'对时只使用已导入的录音')
        check(not cache.exists(),'已有对时记录，请复用或另存后再对时。')
    else:
        for name in delivery.FILES:
            dest=run/name
            if name=='口播稿.txt' and dest.is_file() and not dest.is_symlink() and dest.read_text(encoding='utf8').strip()==text.strip():continue
            check(not dest.exists() and not dest.is_symlink(),'为保留现有文件，请另存后再渲染：'+name)
    avatar=branding.resolve(run,data['design'],save=args.command=='render')
    if avatar is None:print('本机未配置公众号头像，草稿将仅显示文字署名。',file=sys.stderr)
    elif args.command=='render':
        data['design']['closing_avatar']='assets/'+avatar.relative_to((run/'assets').resolve()).as_posix()
    assets=run/'assets';assets.mkdir(exist_ok=True)
    track=safe_asset(run,data['music']) if args.command=='render' and data.get('music') else None
    if args.profile:
        audio=assets/'Flora.wav'; voice_api(text,audio,args.profile)
        voice=dict(name=VOICE_NAME,provider='minimax-api')
    else:
        audio=(args.audio or assets/'Flora.wav').expanduser().resolve()
        check(audio.is_file(),'请传入本期旁白文件 --audio，或在 assets 下放入 Flora.wav。')
        voice=dict(name=args.voice,provider='minimax-web' if args.voice==VOICE_NAME else 'imported')
    with tempfile.TemporaryDirectory(dir=run,prefix='.building-') as d:
        temp=Path(d);out=temp/'course-video';out.mkdir()
        wav,dur,rows,reused=timed_voice(audio,args.speed,words,temp,args.tail,cache)
        if args.command=='time':
            shutil.copyfile(wav,out/'voice.wav')
            write(out/'rows.json',rows)
            write(out/'key.json',dict(source=sha(audio),speed=args.speed,tail=args.tail,cuts=words.copy(),fps=FPS,
                                      voice_sha256=sha(wav),rows_sha256=sha(out/'rows.json')))
        for k,v in data.get('caption_overrides',{}).items():
            check(str(k).isdigit() and int(k)<len(words) and isinstance(v,str) and v.strip(), '显示字幕覆盖项有误')
            rows[int(k)]['spoken_text']=words[int(k)]
            rows[int(k)]['text']=words[int(k)]=v
        edges=make_timeline(data,ix,shots,rows,dur,out,voice)
        if args.command=='time':
            out.rename(cache)
            print(f"{cache/'timeline.json'}   {dur:.2f} 秒，{len(shots)} 个镜头。")
            return
        ff('-i',wav,'-c:a','libmp3lame','-b:a','160k',out/'audio.mp3')
        mix=wav
        if track:
            mix=temp/'mix.wav'
            ff('-i',wav,'-stream_loop','-1','-i',track,'-filter_complex',
               f'[1:a]loudnorm=I=-33:TP=-7:LRA=7,aresample=48000,afade=t=in:st=0:d=0.32,afade=t=out:st={max(0,dur-2.4)}:d=2.35[bg];[0:a]aformat=channel_layouts=stereo[vo];[vo][bg]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.94:level=0:latency=1[out]',
               '-map','[out]','-ar',48000,'-t',dur,mix)
        story=blue.Story(run,data['design'],ix,edges,shots,words,clip_reader,bg)
        write(out/'design.json',data['design'])
        render(story,ix,mix,out)
        width,height,fps,vd,ad,nframes=probe_video(out/'video.mp4')
        check((width,height,fps,nframes)==(W,H,FPS,edges[-1]) and abs(vd-ad)<.08 and abs(dur-vd)<.08,'音画时长或编码不符合要求')
        ff('-xerror','-i',out/'video.mp4','-f','null','-')
        ff('-xerror','-i',out/'audio.mp3','-f','null','-')
        title=html.escape(data['title']);link=html.escape(data['source_urls'][0],quote=True)
        (out/'index.html').write_text(f'''<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · 本地审片</title><style>body{{background:#0c0d12;color:#f8f9fa;text-align:center;font:16px system-ui}}video{{width:min(94vw,44vh);display:block;margin:1em auto}}a{{color:#8fb3ff;margin:0 9px}}h1{{font-size:18px}}</style>
<h1>{title}</h1><video controls playsinline preload="metadata" src="video.mp4" poster="slides/slide-01.png"></video>
<p>草稿待审核　·　{vd:.1f} 秒　·　AI 辅助制作</p><p><a href="video.mp4" download>下载视频</a><a href="captions.srt" download>字幕</a><a href="audio.mp3" download>纯旁白</a><a href="{link}" rel="noreferrer" target="_blank">原文</a></p></html>''',encoding='utf8')
        manifest=dict(status='rendered',review_status='草稿待审核',renderer='blue-vertical',theme=data['design']['theme'],theme_name=NAMES[data['design']['theme']],tts_provider=voice['provider'],voice=voice['name'],source_voice_sha256=sha(audio),speed=args.speed,music=track.name if track else None,resolution=[W,H],fps=fps,frames=nframes,video_duration_seconds=vd,audio_duration_seconds=dur,muxed_audio_seconds=ad,captions=len(rows),shots=len(shots),source_urls=data['source_urls'],lesson_sha256=sha(run/'04-course-video.json'),public_urls={},artifacts=[dict(path=str(p.relative_to(out)),size=p.stat().st_size,sha256=sha(p)) for p in sorted(out.rglob('*')) if p.is_file()])
        manifest.update(title=data['title'],headline=data['design']['chapters'][0]['lines'],
                        headline_layout=data['design'].get('headline_layout'),tail_seconds=round(args.tail*FPS)/FPS,
                        avatar_sha256=sha(avatar) if avatar else None,reused_timing=reused,
                        selection_origin=read(run/'request.json').get('selection_origin'),
                        source_urls=list(dict.fromkeys(data['source_urls']+
                            [url for slide in data['slides'] for url in slide.get('evidence_links',[])])))
        write(out/'render-manifest.json',manifest)
        out.rename(target)
        try:
            delivery.export(run)
        except (OSError,ValueError,KeyError,TypeError,subprocess.CalledProcessError) as exc:
            raise ValueError(f'成片已保存。请修复问题后用 delivery.py 单独补导出，无需重新配音：{exc}') from exc
        print(f"{target/'video.mp4'}   {vd:.2f} 秒，{len(rows)} 条字幕，{len(shots)} 个画面，草稿待审核。")
if __name__=='__main__':
    pr=argparse.ArgumentParser(description=__doc__)
    pr.add_argument('command',choices=['script','preview','time','render','restyle']);pr.add_argument('directory',type=Path)
    pr.add_argument('--theme',type=normalize,metavar='晴空蓝|星夜蓝|auto',help='覆盖选题时的模板选择')
    pr.add_argument('--design',type=Path,help='本期固定标题与字幕强调词 JSON')
    pr.add_argument('--out',type=Path,help='preview 输出新 PNG，restyle 输出新 MP4 或 PNG')
    pr.add_argument('--still',type=int,help='preview 或 restyle 按镜头序号出 PNG，从 0 开始')
    group=pr.add_mutually_exclusive_group()
    group.add_argument('--audio',type=Path)
    group.add_argument('--profile',help='调用已配置的 MiniMax API 音色档案，可能计费。')
    pr.add_argument('--voice',default=VOICE_NAME or '本地录音',help='导入录音的音色说明')
    pr.add_argument('--speed',type=float,default=1.12,help='旁白后期语速，默认 1.12')
    pr.add_argument('--tail',type=float,default=.9,help='片尾额外停留秒数，默认 0.9')
    try:build(pr.parse_args())
    except (OSError,ValueError,KeyError,TypeError,subprocess.CalledProcessError) as exc:pr.error(str(exc))
