"""本机已授权的公众号头像，供字幕下方署名和片尾共用。"""
from functools import lru_cache
from pathlib import Path
import math
import shutil
from PIL import Image, ImageDraw, ImageOps
from local_settings import CONFIG, setting
from screen import txt

DEFAULT = CONFIG.parent / 'floracat-news-vertical-assets' / '公众号头像.jpg'
FORMATS = ('.jpg', '.jpeg', '.png', '.webp')


def resolve(run, cfg, *, save=False):
    """Design paths are episode-relative. Only local settings can point outside assets/."""
    root = (Path(run) / 'assets').resolve()
    byline = cfg.get('masthead') or {}
    specified = cfg.get('closing_avatar') or (byline.get('avatar') if isinstance(byline, dict) else None)
    if specified:
        if not isinstance(specified, str) or Path(specified).is_absolute():
            raise ValueError('头像需使用本期 assets 下的相对路径')
        p = (Path(run) / specified).resolve()
        if root not in p.parents or not p.is_file() or p.suffix.lower() not in FORMATS:
            raise ValueError('请检查本期 assets 内的公众号头像')
        return p
    for ext in FORMATS:
        p = root / ('公众号头像' + ext)
        if p.is_file() and root in p.resolve().parents:
            return p
    preferred = setting('FLORA_NEWS_AVATAR')
    p = Path(preferred).expanduser() if preferred else DEFAULT
    if not preferred and not p.exists():
        return None
    if not p.is_file() or p.suffix.lower() not in FORMATS:
        raise ValueError('请检查本机 FLORA_NEWS_AVATAR 头像图片')
    if save:
        root.mkdir(parents=True, exist_ok=True)
        target = root / ('公众号头像' + p.suffix.lower())
        with p.open('rb') as src, target.open('xb') as dst:
            shutil.copyfileobj(src, dst)
        return target
    return p


@lru_cache(maxsize=8)
def _round(path, mtime, size):
    with Image.open(path) as src:
        pic = ImageOps.fit(ImageOps.exif_transpose(src).convert('RGBA'), (size, size), Image.Resampling.LANCZOS)
    mask = Image.new('L', (size*3, size*3))
    ImageDraw.Draw(mask).ellipse((0, 0, size*3-1, size*3-1), 255)
    mask = mask.resize((size, size), Image.Resampling.LANCZOS)
    return Image.composite(pic, Image.new('RGBA', pic.size), mask)


def circle(path, size):
    return _round(path, path.stat().st_mtime_ns, size)


def masthead(im, dark, avatar=None):
    mark = Image.new('RGBA', (300, 90))
    if avatar:
        mark.alpha_composite(circle(avatar, 76), (0, 7))
    txt(ImageDraw.Draw(mark), 90 if avatar else 0, 45, '诗与沅方', 38,
        '#e9f3ff' if dark else '#193c66', 'm')
    mark = mark.crop(mark.getbbox())
    im.paste(mark, (round((im.width-mark.width)/2), 1723-mark.height//2), mark)


def signoff(avatar, seconds, message='我们下期见'):
    """A native 960×704 panel. No substituted face if the local image is unavailable."""
    im = Image.new('RGB', (960, 704), '#f9fbff')
    g = ImageDraw.Draw(im)
    accent = '#1062e6'
    if avatar:
        for r, col, w in ((153, '#cce4ff', 5), (145, '#a9cefc', 3)):
            g.ellipse((480-r, 231-r, 480+r, 231+r), outline=col, width=w)
        pic = circle(avatar, 276)
        im.paste(pic, (342, 93), pic)
        for side in (-1, 1):
            for j in range(11):
                x = 480 + side*(188+17*j)
                h = round(9 + 44*(1-j/12)*(.57+.43*math.sin(12*seconds+j*.88+side*2)))
                g.rounded_rectangle((x-4, 231-h, x+4, 231+h), 4, accent if j < 6 else '#68b3ff')
    txt(g, 480, 470 if avatar else 285, '诗与沅方', 65, '#0b2a55', 'b', 850, 'c')
    txt(g, 480, 589 if avatar else 415, message, 53, accent, 'b', 850, 'c')
    return im
