"""视频样式与视频选题编号分开处理。"""
import re

NAMES = {'sky': '晴空蓝', 'night': '星夜蓝'}
ALIASES = {'auto':'auto', '自动':'auto', '按内容选择':'auto',
           'sky':'sky', 'a':'sky', '晴空蓝':'sky', 'a晴空蓝':'sky',
           'night':'night', 'b':'night', '星夜蓝':'night', 'b星夜蓝':'night'}


def normalize(value):
    key = re.sub(r'\s+', '', str(value)).lower()
    if key not in ALIASES:
        raise ValueError('模板请选晴空蓝、星夜蓝或按内容选择。')
    return ALIASES[key]


def resolve(choice, request, design):
    """出片时明确指定的模板优先。自动模式先看本期讲解深度，再看选题分类。"""
    style = normalize(choice if choice is not None else request.get('theme', 'auto'))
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
