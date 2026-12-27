"""诗与沅方双蓝模板。素材窗外只排品牌、固定标题和单行字幕。"""
import bisect, contextlib, math, random, re
from pathlib import Path
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageColor,ImageOps
import screen as sc
from screen import txt
import branding
from branding import masthead
from themes import resolve
ASSETS=Path(__file__).resolve().parent.parent/'assets'
W,H=1080,1920
X,Y,AW,AH=60,676,960,704
SUB_Y=1493
EASE=lambda z:1-(1-max(0,min(1,z)))**3
INK='#09265b'; GRAY='#486187'; AZ='#075ce9'
family=sc.font
def grad(size,a,b,horiz=False):
    start=ImageColor.getrgb(a);end=ImageColor.getrgb(b)
    g=Image.new('RGB',(256,1))
    g.putdata([tuple(round(j+(k-j)*i/255) for j,k in zip(start,end)) for i in range(256)])
    if not horiz:g=g.transpose(Image.Transpose.TRANSPOSE)
    return g.resize(size)
def flare(d,x,y,rx,ry,c):
    poly=[]
    for i in range(61):
        t=i*math.pi/30;poly.append((x+rx*math.cos(t)**3,y+ry*math.sin(t)**3))
    d.polygon(poly,fill=c)
@lru_cache(2)
def scenery(dark):
    if dark:
        # One quiet vertical gradient. Keep every point on each row equally dark.
        im=grad((W,H),'#0a1d45','#0e2351')
    else:
        img=ASSETS/'sky.png'
        if not img.is_file():raise ValueError('缺少 sky.png')
        im=ImageOps.fit(Image.open(img).convert('RGB'),(W,H),method=Image.Resampling.LANCZOS)
        veil=Image.new('L',(1,H))
        veil.putdata([int(26+55*math.exp(-((i-335)/370)**2)+116*math.exp(-((i-1560)/242)**2)) for i in range(H)])
        im.paste('#f6fbff',(0,0,W,H),veil.resize((W,H)))

    if dark:
        # Tiny static points only in the far margins. No trails or figures.
        g=ImageDraw.Draw(im,'RGBA')
        rng=random.Random(913)
        for _ in range(170):
            x,y=rng.randrange(W),rng.randrange(H)
            if 78<y<1730:continue
            r=rng.choice([1,1,1.5,2])
            g.ellipse((x-r,y-r,x+r,y+r),(186,227,255,rng.randrange(40,116)))
    return im

def heading_blue(dark):
    return '#3986ff' if dark else '#1263ee'

def _title_ink(mask,s,font,origin,highlights,normal,accent,default_blue):
    """Keep one glyph mask, including the text on either side of each accent."""
    layer=Image.new('RGB',mask.size,accent if highlights is None and default_blue else normal)
    g=ImageDraw.Draw(layer)
    for word in highlights or []:
        for match in re.finditer(re.escape(word),s):
            a,b=match.span()
            l=0 if not a else round(origin+font.getlength(s[:a]))
            r=mask.width if b==len(s) else round(origin+font.getlength(s[:b]))
            if r>l:g.rectangle((l,0,r-1,mask.height),fill=accent)
    return layer

def title(im,lines,dark,layout=None):
    """Keep the original baselines and visible left edges for both title layouts."""
    normal='#ffffff' if dark else INK
    accent=heading_blue(dark)
    layout=layout or {}
    highlights=layout.get('highlight')
    if len(lines)==3:
        for i,s in enumerate(lines):
            s=s.strip()
            size=[86,89,97][i]
            while size>48:
                font=family(size)
                l,_,r,_=font.getbbox(s,stroke_width=1)
                if font.getlength(s)<=836 and r-l<=840:break
                size-=1
            font=family(size)
            bounds=font.getmask(s,mode='L',stroke_width=1).getbbox()
            if not bounds:raise ValueError('请检查标题行：'+s)
            x=X-bounds[0]
            mask=Image.new('L',(W,560))
            txt(ImageDraw.Draw(mask),x,[247,353,463][i],s,size,255,'b',840,'l',stroke=1,minsize=48)
            origin=x-font.getbbox(s,stroke_width=1)[0]
            layer=_title_ink(mask,s,font,origin,highlights,normal,accent,i==2)
            im.paste(layer,(0,0),mask)
        return
    sizes=layout.get('sizes',[86,89])
    centers=layout.get('center_y',[334,455])
    for i,(s,y) in enumerate(zip(lines,centers)):
        s=s.strip()
        size=sizes[i]
        while size>48 and family(size).getlength(s)>AW-2:size-=1
        font=family(size)
        if font.getlength(s)>AW+12:
            raise ValueError('标题行过长，请精简文字或调整断行：'+s)
        # Keep the same text mask for all colors, including any suffix after a highlight.
        mask=Image.new('L',(AW+50,220))
        ImageDraw.Draw(mask).text((12,5),s,font=font,fill=255,stroke_width=1)
        bbox=mask.getbbox()
        if not bbox or bbox[2]-bbox[0]>AW:
            raise ValueError('请检查标题行的可见宽度：'+s)
        layer=_title_ink(mask,s,font,12,highlights,normal,accent,i==1)
        im.paste(layer.crop(bbox),(X,y-(bbox[3]-bbox[1])//2),mask.crop(bbox))

def window_controls(im):
    """原版的绿、黄、红三枚窗口图标，按素材栏高度等比排版。"""
    scale=4
    layer=Image.new('RGBA',(156*scale,46*scale))
    g=ImageDraw.Draw(layer)
    ink='#111c30'
    for i,col in enumerate(('#27dfa2','#ffcf44','#ff5b5b')):
        x=(i*55+1)*scale
        y=scale
        g.rounded_rectangle((x,y,x+44*scale,y+44*scale),7*scale,col,outline=ink,width=3*scale)
        def line(x0,y0,x1,y1):
            g.line((x+x0*scale,y+y0*scale,x+x1*scale,y+y1*scale),ink,width=3*scale)
        if i==0:
            line(12,29,32,29)
        elif i==1:
            g.rectangle((x+13*scale,y+13*scale,x+31*scale,y+31*scale),outline=ink,width=3*scale)
        else:
            line(14,14,30,30)
            line(14,30,30,14)
    controls=layer.resize((156,46),Image.Resampling.LANCZOS)
    im.paste(controls,(844,618),controls)

def frame(im,cfg,dark):
    # Issue, section and shot labels remain in the source files only.
    x,y,w,h=52,602,976,786
    shadow=Image.new('L',(W,H))
    ImageDraw.Draw(shadow).rounded_rectangle((x,y+19,x+w,y+h+23),46,135 if dark else 60)
    im.paste('#001f54',(0,0,W,H),shadow.filter(ImageFilter.GaussianBlur(24)))
    g=ImageDraw.Draw(im,'RGBA')
    g.rounded_rectangle((x,y,x+w,y+h),35,fill='#e6f3ff' if not dark else '#203965',outline='white' if not dark else '#72acfb',width=4 if not dark else 3)
    g.rounded_rectangle((x+7,y+6,x+w-7,y+h-7),29,fill='#ffffff' if not dark else '#203965')
    fg='#e7f5ff' if dark else INK
    txt(g,92,641,'诗与沅方',38,fg,'b')
    if dark:
        window_controls(im)
    else:
        # A small, recognisable open-book symbol.
        u=949;v=625
        for sign in [-1,1]:
            g.line(((u,v+4),(u+10*sign,v),(u+20*sign,v),(u+20*sign,v+26),(u+10*sign,v+26),(u,v+30),(u,v+4)),AZ,3,joint='curve')
    g.line((60,Y-1,1019,Y-1),'#43618c' if dark else '#cfdfef',2)
@lru_cache(1)
def mask():
    m=Image.new('L',(AW*2,AH*2),0)
    g=ImageDraw.Draw(m)
    g.rounded_rectangle((0,-100,AW*2-1,AH*2-1),51,fill=255)
    return m.resize((AW,AH),Image.Resampling.LANCZOS)
def sub(im,word,hot,dark):
    s=word.strip().rstrip('。，；：、')
    if not s or '\n' in s or '\r' in s:raise ValueError('请使用单行字幕')
    hits=[w for w in hot if w in s]
    color='#ffffff' if dark else INK
    blue=heading_blue(dark) if dark else '#0056d3'
    d=ImageDraw.Draw(im)
    sz=64
    while family(sz).getlength(s)>880 and sz>36:sz-=1
    f=family(sz)
    if f.getlength(s)>887:raise ValueError('字幕过长 '+s)
    x=540-f.getlength(s)/2
    box=f.getbbox(s);pos=SUB_Y-(box[1]+box[3])/2
    d.text((x,pos),s,color,font=f,stroke_width=1,stroke_fill=color)
    if hits:
        hit=max(hits,key=len);a=s.index(hit);start=x+f.getlength(s[:a])
        d.text((start,pos),hit,blue,font=f,stroke_width=1,stroke_fill=blue)
def panel(s,t,dark=False,avatar=None):
    if s['kind']=='signoff':return branding.signoff(avatar,t,s.get('message','我们下期见'))
    kind=s['kind'];f=s.get('focus',0);ln=s['lines']
    if kind=='console':
        light=dark  # 星夜蓝的文字和图表统一放在同一张白色内页。
        p=Image.new('RGB',(984,722),'#fbfdff') if light else grad((984,722),'#0a2148','#0d3063')
        g=ImageDraw.Draw(p)
        txt(g,55,100,ln[0],62,(INK if light else '#f9fdff'),'b',870)
        for j,word in enumerate(ln[1:4]):
            y=224+j*103
            done=j<f and (f>=4 or t>j*.25)
            g.ellipse((61,y-17,95,y+17),fill=(AZ if light else '#6de4cf') if done else ('#d8e6f2' if light else '#436992'))
            if done:g.line([(69,y),(76,y+7),(87,y-6)],('white' if light else '#103358'),4,joint='curve')
            txt(g,128,y,word,46,(INK if light else '#e5f1ff'),'m',589)
            if done:txt(g,925,y,'通过',39,(AZ if light else '#79e6d1'),'b',140,'r')
        g.line((57,518,921,518),('#ccdeee' if light else '#43658b'),2)
        if f>=4:
            if f==5 and re.search(r'\s0$',ln[4]):
                txt(g,54,605,ln[4].split()[0],52,(INK if light else '#ffffff'),'b',532)
                txt(g,840,598,'0',124,('#c83449' if light else '#ff9e8d'),'din',200,'r')
                txt(g,873,620,'分',46,('#c83449' if light else '#ff9e8d'))
            else:txt(g,55,604,ln[4],62,(AZ if light else '#76edde'),'b',860)
        return p
    if kind not in ('paper','split','bars','list','ending','metric'):
        return sc.render_panel(s,t)
    p=Image.new('RGB',(984,722),'#fbfdff');g=ImageDraw.Draw(p)
    if kind=='list':
        txt(g,55,106,ln[0],64,INK,'b',866,stroke=1)
        for i,line in enumerate(ln[1:4]):
            cy=round(188+(i+.5)*478/min(3,len(ln)-1));hit=f==i+1
            if hit:g.rounded_rectangle((49,cy-59,49+round(879*t),cy+59),17,fill='#e3f1ff')
            txt(g,77,cy,'%02d'%(i+1),39,AZ if hit else '#5778a0','av',80)
            txt(g,173,cy,line,48,AZ if hit else '#385777','b' if hit else 'm',722)
    if kind=='bars':
        txt(g,56,101,ln[0],64,INK,'b',874,stroke=1)
        mx=max([abs(float(i.split('|')[1])) for i in ln[1:3]]) or 1
        for i,row in enumerate(ln[1:3]):
            n,v=row.split('|');v=float(v);cy=238+i*183
            txt(g,60,cy,n,50,INK,'av' if n.isascii() else 'b',562)
            g.rounded_rectangle((60,cy+56,918,cy+97),13,'#e4effa')
            if i<f:
                r=t if f==i+1 else 1
                w=max(2,round(859*abs(v)*r/mx))
                col=AZ if v>=0 else '#c6324b'
                if v!=0:
                    bar=grad((w,42),col,'#3aabff' if v>=0 else '#ff7d73',True)
                    mask1=Image.new('L',(w,42));ImageDraw.Draw(mask1).rounded_rectangle((0,0,w-1,41),13,255)
                    p.paste(bar,(60,cy+56),mask1)
                txt(g,916,cy,f'{v:+.2f}',68,col,'av',283,'r')
        g.line((58,576,924,576),'#cee0f0',2)
        txt(g,59,643,ln[3],36,GRAY,'m',877)
    if kind=='paper':
        for i,line in enumerate(ln[:2]):
            size=70 if f==3 else 62
            y=123+112*i
            if i==f:g.rectangle((55,y-42,55+int(t*min(867,family(size,'sb').getlength(line)+19)),y+42),'#caecff')
            txt(g,61,y,line,size,INK,'sb',867)
        g.line((58,348,924,348),'#ccdeee',2)
        txt(g,59,439,ln[2],38,GRAY,'m',857)
        txt(g,58,576,ln[3],63,AZ,'b',871,stroke=1)
    if kind=='split':
        txt(g,55,101,ln[0],63,INK,'b',867,stroke=1)
        for i in range(2):
            x=59+450*i
            for j in range(50):
                xx=x+(j%10)*41; yy=209+(j//10)*47
                filled=f>i+1 or (f==i+1 and j<round(50*t))
                col=[AZ,'#0b9998'][i] if filled else '#d8e6f2'
                g.rounded_rectangle((xx,yy,xx+33,yy+33),6,fill=col)
            txt(g,x,522,ln[1+i],53,INK,'b',406)
            txt(g,x,619,ln[3+i],35,GRAY,'m',424)
    if kind=='metric':
        txt(g,56,114,ln[0],62,INK,'b',875)
        color='#cb3648' if f<0 else AZ
        txt(g,58,332,ln[1],164,color,'av' if re.fullmatch('[0-9.−+-]*',ln[1]) else 'b',865,stroke=2)
        g.rounded_rectangle((60,486,60+round(858*t),494),4,color)
        txt(g,59,596,ln[2],44,GRAY,'m',874)
    if kind=='ending':
        txt(g,56,157,ln[0],92,INK,'b',864,stroke=2)
        w=txt(g,56,326,ln[1],102,AZ,'b',859,stroke=2)
        if s.get('closing') and w<565 and family(92).getlength(ln[0])<555:
            for i in (0,1):
                xx=650+86*i; yy=122+42*i
                g.rounded_rectangle((xx,yy,xx+161,yy+211),19,fill=['#e0f2ff','#ffffff'][i],outline=['#81bafa','#1464ea'][i],width=6)
                for h in range(2):
                    g.rounded_rectangle((xx+31,yy+40+33*h,xx+130-15*h,yy+48+33*h),3,'#7eb5fb')
            q=[(778,306),(808,331),(857,274)]
            for pos in range(2):
                a,b=q[pos:pos+2];r=max(0,min(1,t*2-pos))
                g.line((a[0],a[1],a[0]+round(r*(b[0]-a[0])),a[1]+round(r*(b[1]-a[1]))),'#075ee4',13)
            flare(g,900,118,21,26,'#46b9ff')
        g.line((58,483,924,483),'#ccdeee',2)
        txt(g,59,597,ln[2],45,GRAY,'m',866)
    return p


def config(data,request,spec=None,choice=None):
    raw=spec if spec is not None else data.get('design',{})
    if not isinstance(raw,dict):raise ValueError('请提供本期设计配置对象')
    cfg=dict(raw)
    cfg['theme']=resolve(choice,request,cfg)
    section=cfg.get('section') or ('论文解读' if request.get('source_type') in ('paper','preprint') else 'AI 动态')
    cfg['section']=section
    cfg.setdefault('issue',str(data.get('episode') or 'AI').strip())
    if 'chapters' not in cfg:
        cfg['chapters']=[{'slide':1,'lines':sc.headlines(data)}]
    cfg.setdefault('emphasis',[])
    def words(seq,n=None):
        return isinstance(seq,list) and (n is None or len(seq)==n) and all(isinstance(v,str) and v.strip() and len(v.splitlines())==1 for v in seq)
    if not words([cfg[k] for k in ('section','issue')]) or not words(cfg['emphasis']):
        raise ValueError('主题、类别和强调词应为非空单行文字')
    if 'closing' in cfg and not words(cfg['closing'],3):
        raise ValueError('结尾需三行')
    if not isinstance(cfg['chapters'],list) or not cfg['chapters']:
        raise ValueError('至少需要一组标题')
    prev=0
    for ch in cfg['chapters']:
        n=ch['slide']
        if type(n)!=int or not prev<n<=len(data['slides']) or (not prev and n!=1) or not words(ch['lines']) or len(ch['lines']) not in (2,3):
            raise ValueError('各章按 slide 升序，从第 1 段开始，每组标题两行或三行')
        prev=n
    layout=cfg.get('headline_layout',{})
    if not isinstance(layout,dict) or layout.get('alignment','left')!='left' or layout.get('x',X)!=X:
        raise ValueError('标题请左对齐，起点 x=60')
    sizes=layout.get('sizes',[86,89])
    ys=layout.get('center_y',[334,455])
    if not isinstance(sizes,list) or len(sizes)!=2 or not all(type(x)==int and 48<=x<=100 for x in sizes):
        raise ValueError('两行字号须为 48 至 100 之间的整数')
    if (not isinstance(ys,list) or len(ys)!=2 or not all(type(y)==int for y in ys)
            or not (245<=ys[0]<ys[1]<=520 and ys[1]-ys[0]>=max(sizes)+6)):
        raise ValueError('请检查两行标题位置及间距')
    hot=layout.get('highlight',[])
    if not words(hot) or any(not any(w in line for ch in cfg['chapters'] for line in ch['lines']) for w in hot):
        raise ValueError('标题高亮词应来自标题原文')
    if any(len(ch['lines'])==2 for ch in cfg['chapters']):
        dark=cfg['theme']=='night'
        cfg['headline_layout']={**layout,'sizes':sizes,'center_y':ys,'alignment':'left','x':X,
            'default':'#ffffff' if dark else INK,'accent':heading_blue(dark)}
    return cfg

def background(cfg,avatar=None):
    dark=cfg['theme']=='night'
    im=scenery(dark).copy()
    masthead(im,dark,avatar)
    frame(im,cfg,dark)
    return im

def validate(cfg,words,avatar=None):
    dark=cfg['theme']=='night'
    clean=background(cfg,avatar)
    preview=clean.copy()
    for chapter in cfg['chapters']:
        title(preview,chapter['lines'],dark,cfg.get('headline_layout'))
    for line in words:sub(preview,line,cfg['emphasis'],dark)
    return clean

def wipe(left,right,fraction,labels=None):
    """Reveal the same point in two synchronized takes. Keep the cursor inside the window."""
    out=left.copy()
    t=max(0,min(1,(fraction-.08)/.84))
    x=round(AW*(.82-.64*t*t*(3-2*t)))
    out.paste(right.crop((x,0,AW,AH)),(x,0))
    g=ImageDraw.Draw(out,'RGBA')
    y=round(AH*.52)
    g.line((x,0,x,AH),(10,30,58,122),11)
    g.line((x,0,x,AH),'white',5)
    g.ellipse((x-35,y-35,x+35,y+35),'white',outline=AZ,width=3)
    for side in (-1,1):
        g.line([(x+side*7,y-11),(x+side*18,y),(x+side*7,y+11)],AZ,5,joint='curve')
    if labels:
        for i,(label,bg,fg) in enumerate(zip(labels,(AZ,'#ffd344'),('white',INK))):
            width=min(138,round(family(32).getlength(label))+32)
            l=20 if i==0 else AW-20-width
            g.rounded_rectangle((l,20,l+width,80),14,bg)
            txt(g,l+width/2,50,label,32,fg,'b',width-20,'c')
    return out


class Story:
    def __init__(self,root,cfg,index,edges,shots,words,clip_reader,base):
        self.root=root
        self.cfg=cfg
        self.dark=cfg['theme']=='night'
        self.chaps=cfg['chapters']
        self.shots=list(shots)
        if cfg.get('closing') and self.shots[-1]['kind']=='ending':
            self.shots[-1]={**self.shots[-1],'lines':cfg['closing'],'closing':True}
        self.words=words
        self.edges=edges
        self.starts=[edges[s['at']] for s in self.shots]+[edges[-1]]
        self.sections=[edges[index[ch['slide']-1]] for ch in self.chaps]+[edges[-1]]
        self.n=edges[-1]
        self.clip_reader=clip_reader
        self.base=base
        self.avatar=branding.resolve(root,cfg) if any(s['kind']=='signoff' for s in self.shots) else None

    def header(self,n):
        im=self.base.copy()
        title(im,self.chaps[n]['lines'],self.dark,self.cfg.get('headline_layout'))
        return im
    @contextlib.contextmanager
    def media(self,shot,frame_count=1):
        if shot['kind'] not in ('clip','wipe'):
            yield None
            return
        with self.clip_reader(self.root,dict(shot,_frames=frame_count)) as left:
            if shot['kind']=='clip':
                yield lambda t:left()
            else:
                other=dict(_frames=frame_count,asset=shot['right_asset'],offset=shot.get('right_offset',shot.get('offset',0)))
                with self.clip_reader(self.root,other) as right:
                    yield lambda t:wipe(left(),right(),t,shot.get('labels'))

    def still(self,j):
        dark=self.dark
        s=self.shots[j];cap=s['at'];fr=min(self.starts[j]+20,self.starts[j+1]-1)
        sec=bisect.bisect_right(self.sections,fr)-1
        im=self.header(sec)
        if s['kind']=='photo':
            v=sc.photo_frame(sc.photo(self.root/'assets',s),s,1 if 'mark_lines' in s else .31)
        elif s['kind'] in ('clip','wipe'):
            with self.media(s) as read:v=read(.5)
        else:v=panel(s,1,dark,self.avatar)
        im.paste(v.resize((AW,AH),Image.Resampling.LANCZOS),(X,Y),mask())
        sub(im,self.words[cap],self.cfg['emphasis'],dark)
        return im
    def frames(self):
        dark=self.dark
        im=self.base.copy()
        current=-1;n=-1;lasthead=None
        for j,s in enumerate(self.shots):
            a,b=self.starts[j:j+2]
            if s['kind']=='photo':src=sc.photo(self.root/'assets',s)
            nextn=bisect.bisect_right(self.sections,a)-1
            if n!=nextn:
                n=nextn;head=self.header(n);im=head.copy()
                lasthead=self.header(n-1).crop((0,186,W,600)) if n else None
            with self.media(s,b-a) as read:
                for fr in range(a,b):
                    if current+1<len(self.words) and fr>=self.edges[current+1]:
                        current+=1
                        im.paste(head.crop((0,1410,W,1640)),(0,1410))
                        sub(im,self.words[current],self.cfg['emphasis'],dark)
                    tick=fr-a;dt=fr-self.sections[n]
                    if n and dt<=5:
                        region=(0,186,W,600)
                        v=Image.blend(lasthead,self.base.crop(region),EASE((dt+1)/5)) if dt<5 else head.crop(region)
                        im.paste(v,(0,186))
                    if s['kind']=='photo':
                        progress=tick/(b-a)
                        if 'mark_lines' in s:
                            progress=tick/(b-a-1) if b-a>1 else 1
                        v=sc.photo_frame(src,s,progress)
                    elif read:v=read(tick/max(1,b-a-1))
                    elif s['kind']=='signoff':v=panel(s,tick/30,dark,self.avatar)
                    elif tick<=13:v=panel(s,EASE((tick+1)/14),dark)
                    else:v=None
                    if v is not None:
                        im.paste(v.resize((AW,AH),Image.Resampling.BILINEAR if s['kind']=='photo' else Image.Resampling.LANCZOS),(X,Y),mask())
                    yield im
