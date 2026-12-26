"""9:16 视频画面。坐标单位为 1080 × 1920 输出像素，所有运动按帧号计算。"""
import math,glob,re,os
from pathlib import Path
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFont,ImageOps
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
def window(label):
    p=Image.new('RGB',(A,B),PAPER)
    d=ImageDraw.Draw(p)
    txt(d,60,62,label,32,GRAY,'m',A-120)
    divider(d,106)
    return p,d

def headlines(lesson):
    rows=lesson.get('headline')
    if isinstance(rows,list) and len(rows)==3 and all(str(x).strip() for x in rows):return rows
    title=lesson['title'].strip()
    # Stay out of the middle of English product names.
    units=re.findall(r'[a-zA-Z0-9_.+-]+|[^\s]',title)
    ends='。，、！？：；）】」？'
    if len(units)<7:return ['AI 资讯喵',title,lesson['slides'][0]['title']]
    best=(10**9,None)
    for i in range(1,len(units)-1):
        for j in range(i+1,len(units)):
            lines=[''.join(t) for t in (units[:i],units[i:j],units[j:])]
            widths=[sum(0.56 if ord(c)<128 else 1 for c in s) for s in lines]
            score=max(widths)-min(widths)+sum(12 if s[0] in ends else 0 for s in lines)
            score-=sum(2 for l in lines[:2] if l[-1] in ends)
            if score<best[0]:best=(score,lines)
    return best[1]
def photo(root,shot):
    path=(root/shot['asset']).resolve()
    if root.resolve() not in path.parents:raise ValueError('素材须位于 assets 目录内')
    with Image.open(path) as source:
        photo=ImageOps.exif_transpose(source).convert('RGB')
    if 'quadrant' in shot:
        q=shot['quadrant']
        if q not in range(4):raise ValueError('无效素材索引')
        w,h=photo.width//2,photo.height//2
        x=q%2*w;y=q//2*h
        photo=photo.crop((x+5,y+5,x+w-5,y+h-5))
    return photo
def photo_frame(p,s,fraction):
    z=float(s.get('zoom',1.0))*(1+.052*fraction)
    w=min(p.width,p.height*A/B)/z
    h=w*B/A
    x=(p.width-w)*s.get('x',.5);y=(p.height-h)*s.get('y',.5)
    return p.resize((A,B),Image.Resampling.BILINEAR,(x,y,x+w,y+h))

def render_panel(s,progress=1.0):
    k=s['kind'];ln=s['lines'];f=s.get('focus',0);t=progress
    p,d=window(s.get('label',''))
    if k=='paper':
        for i,line in enumerate(ln[:2]):
            size=75 if len(line)<=18 else 62
            if i==f:marker(d,58,166+95*i,round(min(875,font(size,'sb').getlength(line)+14)*t),78)
            txt(d,60,201+95*i,line,size,INK,'sb',864)
        divider(d,401)
        txt(d,60,469,ln[2],38,GRAY,'m',866)
        if f==3:marker(d,59,541,round(min(870,font(64).getlength(ln[3])+15)*t),71)
        txt(d,60,574,ln[3],64,INK,'b',864,stroke=1)
    elif k=='calc':
        txt(d,492,222,ln[0],68,INK,'m',850,'c')
        marker(d,150,317,round(684*t),142)
        txt(d,492,387,ln[1],114,INK,'b',826,'c',3)
        divider(d,531)
        txt(d,492,610,ln[2],45,GRAY,'m',860,'c')
    elif k=='grid':
        txt(d,60,197,ln[0],62,INK,'b',865)
        for i in range(10):
            x=61+(i%5)*176;y=277+(i//5)*136
            active=i<f and i<round(t*10)
            col=BLUE if active else '#dce2e8'
            d.rounded_rectangle((x,y,x+151,y+112),10,col)
            txt(d,x+21,y+34,f'{i+1:02}',32,'white' if active else '#88929f','mono')
            for j in range(2):
                d.line((x+22,y+68+j*16,x+121-j*24,y+68+j*16),'white' if active else '#a3afbf',5)
        txt(d,60,615,ln[1],65,BLUE,'b',868,stroke=1)
    elif k=='compare':
        txt(d,58,192,ln[0],66,INK,'b',875,stroke=1)
        headings=s.get('headers',['','总成本','合格稿件'])
        for i,word in enumerate(headings):txt(d,[62,277,677][i],315,word,33,GRAY,'m',[180,370,233][i])
        divider(d,357)
        for i,line in enumerate(ln[1:3]):
            y=425+144*i
            if f==i+1:marker(d,56,y-49,round(t*868),102,'#ffd7cf' if s.get('bad') else YELLOW)
            for j,word in enumerate(line.split('|')):
                color=(RED if s.get('bad') else BLUE) if j==2 else INK
                txt(d,[62,277,677][j],y,word,49,color,'b',[182,375,244][j])
            divider(d,y+72)
    elif k=='proof':
        for i in range(2):
            y=188+269*i
            if i>f:continue
            txt(d,61,y,ln[i*2],38,GRAY,'m')
            if i==f:marker(d,60,y+63,round(t*(732 if i==0 else 495)),100)
            txt(d,60,y+108,ln[i*2+1],76,INK if i==0 else RED,'b',847,stroke=1)
            if not i:divider(d,381)
        if f:d.line((54,570,54+round(485*t),570),RED,width=7)
    elif k=='chart':
        txt(d,58,190,ln[0],62,INK,'b',880,stroke=1)
        for i in range(4):d.line((72,298+i*91,916,298+i*91),'#d6dfe3',2)
        for i,col in enumerate([BLUE,'#d17510']):
            if i>=f:break
            frac=t if i==f-1 else 1
            ex=int(95+frac*562); ey=int(571-frac*(268 if i==0 else 105))
            d.line((95,571,ex,ey),col,10); d.ellipse((ex-13,ey-13,ex+13,ey+13),col)
            txt(d,695,303+163*i,ln[i+1],40,col,'b',245)
        for i,x in enumerate([94,660]):txt(d,x,641,ln[3+i],35,GRAY,'m',190,'c')
    elif k=='console':
        p=Image.new('RGB',(A,B),'#101a29');d=ImageDraw.Draw(p)
        txt(d,51,65,s['label'],32,'#a9c1de','m',866)
        d.line((52,111,930,111),'#465268',2)
        txt(d,53,177,ln[0],51,'#ffffff','b',862)
        for i,word in enumerate(ln[1:4]):
            y=285+i*73
            txt(d,56,y,'0'+str(i+1),31,'#76869e','mono')
            txt(d,155,y,word,37,'#d5dfed','m',625)
            if i<min(3,f) and t>i*.25:txt(d,895,y,'PASS',33,'#57e0b2','mono',130,'r')
        d.line((52,492,930,492),'#465268',2)
        if f>=4:
            clr='#ff887b' if f==5 else '#61e4ae'
            txt(d,57,583,ln[4],58,clr,'b',850,stroke=1)
    elif k=='split':
        txt(d,55,183,ln[0],60,INK,'b',875,stroke=1)
        for side in range(2):
            x=57+side*450
            col=[BLUE,'#df8c12'][side] if f>side else '#cdd4dc'
            for j in range(50):
                xx=x+(j%10)*41; yy=273+(j//10)*43
                d.rounded_rectangle((xx,yy,xx+31,yy+32),5,fill=col if j<round(51*t) or f>side+1 else '#cdd4dc')
            txt(d,x,550,ln[1+side],52,INK,'b',412)
            txt(d,x,627,ln[3+side],34,GRAY,'m',418)
    elif k=='bars':
        txt(d,58,187,ln[0],60,INK,'b',878,stroke=1)
        maximum=max(abs(float(v.split('|')[1])) for v in ln[1:3])
        for i,a in enumerate(ln[1:3]):
            word,value=a.split('|');value=float(value)
            y=297+148*i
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
        txt(d,58,195,ln[0],58,INK,'b',870)
        color=RED if f<0 else BLUE
        txt(d,57,362,ln[1],143,color,'b',880,stroke=2)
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
        d.rounded_rectangle((35,27,411,98),12,'#fcfdff')
        txt(d,55,62,s['label'],29,INK,'b',328)
        d.rounded_rectangle((576,201,937,315),19,'white')
        txt(d,604,258,ln[0],39,INK,'b',320)
        d.rounded_rectangle((51,566,932,689),20,'#142134')
        txt(d,92,630,ln[1],44,'white','b',807)
    elif k=='ending':
        txt(d,60,244,ln[0],95,INK,'b',855,stroke=2)
        marker(d,58,335,round(662*t),114)
        txt(d,60,388,ln[1],103,INK,'b',855,stroke=2)
        divider(d,525)
        txt(d,60,608,ln[2],43,GRAY,'m',877)
    elif k=='list':
        txt(d,58,194,ln[0],62,INK,'b',863,stroke=1,minsize=32)
        for i,line in enumerate(ln[1:4]):
            y=329+i*132
            hit=f==i+1
            if hit:marker(d,55,y-43,round(870*t),89)
            txt(d,69,y,'0'+str(i+1),37,BLUE,'mono',84)
            txt(d,170,y,line,47,INK if f==0 or hit else GRAY,'b' if hit else 'm',743,minsize=27)
            divider(d,y+64)
    else:raise ValueError('不支持的画面类型 '+k)
    return p
