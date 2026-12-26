"""视频样式与视频选题编号分开处理。"""
import re

NAMES = {'sky': '晴空蓝', 'night': '星夜蓝'}
DEFAULT_THEME = 'night'
ALIASES = {'auto':'auto', '自动':'auto', '按内容选择':'auto',
           'sky':'sky', 'a':'sky', '晴空蓝':'sky', 'a晴空蓝':'sky',
           'night':'night', 'b':'night', '星夜蓝':'night', 'b星夜蓝':'night'}


def normalize(value):
    key = re.sub(r'\s+', '', str(value)).lower()
    if key not in ALIASES:
        raise ValueError('模板请选晴空蓝、星夜蓝或按内容选择。')
    return ALIASES[key]


def saved_theme(record):
    """旧选题会自动写入 auto。只在本期主动选择按内容匹配时保留 auto。"""
    value = record.get('theme')
    if value is None or (isinstance(value, str) and not value.strip()):
        return DEFAULT_THEME
    style = normalize(value)
    if style == 'auto' and record.get('theme_explicit') is not True:
        return DEFAULT_THEME
    return style


def resolve(choice, request, design):
    """默认星夜蓝。出片时指定的模板优先，显式 auto 才按内容选择。"""
    style = normalize(choice) if choice is not None else saved_theme(request)
    if style != 'auto':
        return style
    mode = design.get('mode', 'auto')
    if mode not in ('daily', 'deep', 'auto'):
        raise ValueError('mode 应为 daily、deep 或 auto')
    if mode != 'auto':
        return 'night' if mode == 'deep' else 'sky'
    category = ' '.join(str(s) for s in (request.get('category',''), design.get('section','')))
    research = request.get('source_type') in ('preprint','paper','research')
    deep = re.search(r'论文解读|技术深度|技术拆解|架构解析|模型评测|研究方法|评测解析',category)
    return 'night' if deep or research else 'sky'
