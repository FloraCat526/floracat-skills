"""9:16 视频画面。坐标单位为 1080 × 1920 输出像素，所有运动按帧号计算。"""
import math,glob,re,os
from pathlib import Path
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFont,ImageOps,ImageChops
W,H=1080,1920
X,Y,A,B=48,655,984,722
INK='#09265b'; BLUE='#075ce9'; WHITE='#fafafa'; GRAY='#486187'; RULE='#d6e4f5'
YELLOW='#bfebff'; PAPER='#fbfdff'; RED='#c83c50'
FONTS=Path('/System/Library/Fonts/Supplemental')
CJK=os.getenv("FLORA_CJK") or next(iter(glob.glob('/System/Library/AssetsV2/*/*/AssetData/PingFang.ttc')), '/System/Library/Fonts/PingFang.ttc')
@lru_cache(maxsize=140)
def font(size,face='b'):
    extra={'wordmark':('Supplemental/Songti.ttc',0),'av':('Avenir Next.ttc',0),'din':('Supplemental/DIN Alternate Bold.ttf',0)}
    if face in extra:
        name,idx=extra[face]
        return ImageFont.truetype('/System/Library/Fonts/'+name,size,index=idx)
    if face in ('b','r','m'):
        return ImageFont.truetype(CJK,size,index={'b':11,'r':3,'m':7}[face])
    return ImageFont.truetype(str(FONTS/({'ab':'Arial Bold','mono':'Courier New Bold','serif':'Georgia','sb':'Georgia Bold','black':'Arial Black'}[face]+'.ttf')),size)

def txt(d,x,y,s,sz=42,color=INK,face='b',width=None,align='l',stroke=0,minsize=22):
    s=str(s).strip()
    if not s:return 0
    while True:
        f=font(sz,face)
        l,t,r,b=f.getbbox(s,stroke_width=stroke)
        if width is None or r-l<=width:break
        sz-=1
        if sz<minsize:raise ValueError('单行文字过长，请缩写或换行：'+s)
    x=round(x-(r-l)*{'c':.5,'r':1,'l':0}[align])
    y=round(y-(b-t)/2)
    if x<0 or y<0 or x+r-l>d._image.width or y+b-t>d._image.height:raise ValueError('文本越界：'+s)
    d.text((x-l,y-t),s,font=f,fill=color,stroke_width=stroke,stroke_fill=color)
    return r-l
def marker(d,x,y,w,h,color=YELLOW):
    d.polygon([(x-4,y+2),(x+w,y-3),(x+w-3,y+h-2),(x+1,y+h+2)],fill=color)
def divider(d,y):
    d.line((59,y,A-59,y),RULE,width=2)
def window(label=None):
    """标签保留给旧版调用方，内页只显示正文。"""
    p=Image.new('RGB',(A,B),PAPER)
    return p,ImageDraw.Draw(p)

def headlines(lesson):
    """Prefer the author's line break. Otherwise split at punctuation or between tokens."""
    rows=lesson.get('headline')
    if rows is not None:
        if not isinstance(rows,list) or len(rows) not in (2,3):
            raise ValueError('请提供两行或三行标题')
        return rows
    title=lesson['title'].strip()
    punct='，。！？：；、,!?;:'
    tokens=list(re.finditer(r'[a-zA-Z0-9_./+-]+|[^\s]',title))
    candidates=[]
    for token in tokens[1:]:
        cut=token.start()
        left,right=title[:cut].strip(),title[cut:].strip()
        if right[0] in punct+'）】」' or not left.strip(punct):continue
        a=left.rstrip('，：,:')
        if not a:continue
        score=abs(font(80).getlength(a)-font(80).getlength(right))
        if left[-1] in punct:score-=325
        elif title[cut-1].isspace():score-=80
        candidates.append((score,[a,right]))
    if candidates:return min(candidates,key=lambda item:item[0])[1]
    second=lesson['slides'][0].get('title','').strip()
    if not second or title==second:raise ValueError('请在 headline 中写出两行核心标题')
    return [title,second]

def _marked_source(photo,shot):
    """Frame a light screenshot once. All rectangles refer to the original pixels."""
    def inside(rect,outer):
        return (isinstance(rect,(list,tuple)) and len(rect)==4 and all(type(v) is int for v in rect)
                and outer[0]<=rect[0]<rect[2]<=outer[2] and outer[1]<=rect[1]<rect[3]<=outer[3])
    if any(k in shot for k in ('quadrant','x','y','zoom')):
        raise ValueError('原文划线镜头用 mark_crop 定取景框，不叠加自动推近或四宫格裁切')
    full=(0,0,*photo.size)
    crop=shot.get('mark_crop',full)
    lines=shot.get('mark_lines')
    if not inside(crop,full) or not isinstance(lines,list) or not lines or not all(inside(r,crop) for r in lines):
        raise ValueError('请按原图像素标注 mark_lines，每行须完整位于 mark_crop 和原图内')
    span=shot.get('mark_span',[.12,.76])
    if not (isinstance(span,(list,tuple)) and len(span)==2 and all(type(v) in (int,float) for v in span)
            and 0<=span[0]<span[1]<=1):
        raise ValueError('mark_span 需给出从 0 到 1 递增的起止比例')
    part=ImageOps.contain(photo.crop(crop),(A,B),method=Image.Resampling.LANCZOS)
    x,y=(A-part.width)//2,(B-part.height)//2
    frame=Image.new('RGB',(A,B),'#fbfbfb')
    frame.paste(part,(x,y))
    sx,sy=part.width/(crop[2]-crop[0]),part.height/(crop[3]-crop[1])
    rows=[(x+round((l-crop[0])*sx),y+round((t-crop[1])*sy),
           x+round((r-crop[0])*sx),y+round((b-crop[1])*sy)) for l,t,r,b in lines]
    if any(l>=r or t>=b for l,t,r,b in rows):
        raise ValueError('原文划线区域过小，请放大取景')
    return frame,rows,span

def _sweep(source,fraction):
    base,rows,(start,end)=source
    remaining=round(max(0,min(1,(fraction-start)/(end-start)))*sum(r-l for l,t,r,b in rows))
    frame=base.copy()
    for l,t,r,b in rows:
        if remaining<=0:break
        patch=base.crop((l,t,min(r,l+remaining),b))
        frame.paste(ImageChops.multiply(patch,Image.new('RGB',patch.size,'#ffe285')),(l,t))
        remaining-=r-l
    return frame

def photo(root,shot):
    path=(root/shot['asset']).resolve()
    if root.resolve() not in path.parents:raise ValueError('素材须位于 assets 目录内')
    with Image.open(path) as source:
        photo=ImageOps.exif_transpose(source).convert('RGB')
    if 'mark_lines' in shot:return _marked_source(photo,shot)
    if 'quadrant' in shot:
        q=shot['quadrant']
        if q not in range(4):raise ValueError('无效素材索引')
        w,h=photo.width//2,photo.height//2
        x=q%2*w;y=q//2*h
        photo=photo.crop((x+5,y+5,x+w-5,y+h-5))
    return photo
def photo_frame(p,s,fraction):
    if 'mark_lines' in s:return _sweep(p,fraction)
    z=float(s.get('zoom',1.0))*(1+.052*fraction)
    w=min(p.width,p.height*A/B)/z
    h=w*B/A
    x=(p.width-w)*s.get('x',.5);y=(p.height-h)*s.get('y',.5)
    return p.resize((A,B),Image.Resampling.BILINEAR,(x,y,x+w,y+h))

def render_panel(s,progress=1.0):
    k=s['kind'];ln=s['lines'];f=s.get('focus',0);t=progress
    p,d=window()
    if k=='paper':
        for i,line in enumerate(ln[:2]):
            size=75 if len(line)<=18 else 62
            if i==f:marker(d,58,83+112*i,round(min(875,font(size,'sb').getlength(line)+14)*t),80)
            txt(d,60,123+112*i,line,size,INK,'sb',864)
        divider(d,348)
        txt(d,60,439,ln[2],38,GRAY,'m',866)
        if f==3:marker(d,59,539,round(min(870,font(64).getlength(ln[3])+15)*t),71)
        txt(d,60,574,ln[3],64,INK,'b',864,stroke=1)
    elif k=='calc':
        txt(d,492,123,ln[0],68,INK,'m',850,'c')
        marker(d,150,261,round(684*t),142)
        txt(d,492,332,ln[1],114,INK,'b',826,'c',3)
        divider(d,494)
        txt(d,492,596,ln[2],45,GRAY,'m',860,'c')
    elif k=='grid':
        txt(d,60,102,ln[0],62,INK,'b',865)
        for i in range(10):
            x=61+(i%5)*176;y=216+(i//5)*151
            active=i<f and i<round(t*10)
            col=BLUE if active else '#dce2e8'
            d.rounded_rectangle((x,y,x+151,y+112),10,col)
            txt(d,x+21,y+34,f'{i+1:02}',32,'white' if active else '#88929f','mono')
            for j in range(2):
                d.line((x+22,y+68+j*16,x+121-j*24,y+68+j*16),'white' if active else '#a3afbf',5)
        txt(d,60,595,ln[1],65,BLUE,'b',868,stroke=1)
    elif k=='compare':
        txt(d,58,102,ln[0],66,INK,'b',875,stroke=1)
        headings=s.get('headers',['','总成本','合格稿件'])
        for i,word in enumerate(headings):txt(d,[62,277,677][i],243,word,37,GRAY,'m',[180,370,233][i])
        divider(d,300)
        for i,line in enumerate(ln[1:3]):
            y=385+170*i
            if f==i+1:marker(d,56,y-55,round(t*868),110,'#ffd7cf' if s.get('bad') else YELLOW)
            for j,word in enumerate(line.split('|')):
                color=(RED if s.get('bad') else BLUE) if j==2 else INK
                txt(d,[62,277,677][j],y,word,49,color,'b',[182,375,244][j])
            divider(d,y+85)
    elif k=='proof':
        for i in range(2):
            y=103+313*i
            if i>f:continue
            txt(d,61,y,ln[i*2],38,GRAY,'m',863)
            if i==f:marker(d,60,y+73,round(t*(732 if i==0 else 495)),100)
            txt(d,60,y+123,ln[i*2+1],76,INK if i==0 else RED,'b',847,stroke=1)
            if not i:divider(d,329)
        if f:d.line((54,599,54+round(485*t),599),RED,width=7)
    elif k=='chart':
        txt(d,58,100,ln[0],62,INK,'b',880,stroke=1)
        for i in range(4):d.line((72,218+i*114,916,218+i*114),'#d6dfe3',2)
        for i,col in enumerate([BLUE,'#d17510']):
            if i>=f:break
            frac=t if i==f-1 else 1
            ex=int(95+frac*562); ey=int(560-frac*(337 if i==0 else 132))
            d.line((95,560,ex,ey),col,10); d.ellipse((ex-13,ey-13,ex+13,ey+13),col)
            txt(d,695,223+205*i,ln[i+1],40,col,'b',245)
        for i,x in enumerate([95,660]):txt(d,x,640,ln[3+i],35,GRAY,'m',188,'c')
    elif k=='console':
        p=Image.new('RGB',(A,B),'#101a29');d=ImageDraw.Draw(p)
        txt(d,53,100,ln[0],55,'#ffffff','b',862)
        for i,word in enumerate(ln[1:4]):
            y=218+i*99
            txt(d,56,y,'0'+str(i+1),31,'#76869e','mono')
            txt(d,155,y,word,37,'#d5dfed','m',625)
            if i<min(3,f) and t>i*.25:txt(d,895,y,'PASS',33,'#57e0b2','mono',130,'r')
        d.line((52,492,930,492),'#465268',2)
        if f>=4:
            clr='#ff887b' if f==5 else '#61e4ae'
            txt(d,57,583,ln[4],58,clr,'b',850,stroke=1)
    elif k=='split':
        txt(d,55,101,ln[0],60,INK,'b',875,stroke=1)
        for side in range(2):
            x=57+side*450
            col=[BLUE,'#df8c12'][side] if f>side else '#cdd4dc'
            for j in range(50):
                xx=x+(j%10)*41; yy=209+(j//10)*47
                d.rounded_rectangle((xx,yy,xx+31,yy+32),5,fill=col if j<round(51*t) or f>side+1 else '#cdd4dc')
            txt(d,x,522,ln[1+side],52,INK,'b',412)
            txt(d,x,619,ln[3+side],34,GRAY,'m',418)
    elif k=='bars':
        txt(d,58,101,ln[0],60,INK,'b',878,stroke=1)
        maximum=max(abs(float(v.split('|')[1])) for v in ln[1:3]) or 1
        for i,a in enumerate(ln[1:3]):
            word,value=a.split('|');value=float(value)
            y=238+183*i
            txt(d,61,y,word,44,INK,'b',584)
            d.rounded_rectangle((61,y+50,921,y+84),9,fill='#dde2e8')
            if f>i:
                ratio=1 if i+1<f else t
                w=max(4,round(abs(value)*858/maximum*ratio))
                col=BLUE if value>=0 else RED
                d.rounded_rectangle((61,y+50,61+w,y+84),7,fill=col)
                txt(d,916,y,f'{value:+.2f}',56,col,'b',240,'r',1)
        divider(d,582);txt(d,61,644,ln[3],34,GRAY,'m',871)
    elif k=='metric':
        txt(d,58,114,ln[0],58,INK,'b',870)
        color=RED if f<0 else BLUE
        txt(d,57,332,ln[1],143,color,'b',880,stroke=2)
        d.line((60,490,60+round(857*t),490),color,9)
        txt(d,58,599,ln[2],44,INK,'m',878)
    elif k=='map':
        # Schematic, not navigation data.
        p=Image.new('RGB',(A,B),'#e9edf1');d=ImageDraw.Draw(p)
        for i in range(8):
            for j in range(6):
                x=134*i-52;y=121*j-71
                d.rounded_rectangle((x,y,x+112,y+98),12,fill='#d4e8d2' if (i+j*3)%9==2 else '#dae0e6')
        d.line([(-20,175),(152,220),(566,45),(774,70),(1038,125)],fill='#aed6eb',width=64,joint='curve')
        d.line([(-30,344),(580,344),(825,563),(1020,563)],fill='white',width=19,joint='curve')
        pts=[(204,526),(204,344),(473,344),(473,161),(739,161)]
        d.line(pts,'white',width=31,joint='curve')
        if f>=2:
            for i,(a,b) in enumerate(zip(pts,pts[1:])):
                r=max(0,min(1,t*4-i))
                d.line([a,(round(a[0]+(b[0]-a[0])*r),round(a[1]+(b[1]-a[1])*r))],BLUE,width=17,joint='curve')
        for i,(x,y) in enumerate([pts[0],pts[-1]]):
            d.ellipse((x-22,y-22,x+22,y+22),fill=[BLUE,'#1a9859'][i],outline='white',width=7)
        d.rounded_rectangle((576,201,937,315),19,'white')
        txt(d,604,258,ln[0],39,INK,'b',320)
        d.rounded_rectangle((51,566,932,689),20,'#142134')
        txt(d,92,630,ln[1],44,'white','b',807)
    elif k=='ending':
        txt(d,60,157,ln[0],95,INK,'b',855,stroke=2)
        marker(d,58,269,round(662*t),114)
        txt(d,60,326,ln[1],103,INK,'b',855,stroke=2)
        divider(d,483)
        txt(d,60,597,ln[2],43,GRAY,'m',877)
    elif k=='list':
        txt(d,58,106,ln[0],62,INK,'b',863,stroke=1,minsize=32)
        for i,line in enumerate(ln[1:4]):
            y=round(188+(i+.5)*478/min(3,len(ln)-1))
            hit=f==i+1
            if hit:marker(d,55,y-43,round(870*t),89)
            txt(d,69,y,'0'+str(i+1),37,BLUE,'mono',84)
            txt(d,170,y,line,47,INK if f==0 or hit else GRAY,'b' if hit else 'm',743,minsize=27)
            divider(d,y+64)
    else:raise ValueError('不支持的画面类型 '+k)
    return p
