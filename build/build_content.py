#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""content/ 下的页面级 Markdown → oss/content.js，并把「图片/」同步进 oss/assets"""
import hashlib, json, os, re, shutil, sys

try:
    from PIL import Image
    HAS_PIL = True
except Exception:
    HAS_PIL = False

try:
    import numpy as np
    HAS_NUMPY = True
except Exception:
    HAS_NUMPY = False

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(HERE, 'content')
IMGDIR = os.path.join(CONTENT, '图片')
OSS = os.path.join(HERE, 'oss')
ASSETS = os.path.join(OSS, 'assets')
OUT = os.path.join(OSS, 'content.js')

# 位图统一转 WebP：源文件可以是 png/jpg/gif 等，落到 oss/assets 一律是 .webp
RASTER = re.compile(r'\.(png|jpe?g|gif|bmp|tif|tiff)$', re.I)
WEBP_Q = 82          # 画质：与站点现有图片同一档
WEBP_MAXW = 1600     # 超宽图等比缩到 1600，再宽对网页无意义
# 去色带抖动：暗棚背景是极浅的渐变，8 位只有十几级灰阶，压成 WebP 后原始胶片的
# 颗粒会被抹平，墙上就出现一圈圈台阶（色带）。编码前在暗部加一点随机抖动，
# 把台阶边缘打散；亮部按亮度加权压到几乎没有，人眼看不到颗粒。
DITHER_SIGMA = 1.6   # 抖动幅度（灰阶级），0 = 关闭


def dither_dark(im, sigma=DITHER_SIGMA):
    """暗部加权随机抖动，用来打散浅渐变的色带；需要 numpy，没有就原样返回"""
    if not (HAS_NUMPY and sigma > 0):
        return im
    a = np.array(im).astype(np.float32)
    rng = np.random.default_rng()
    n = rng.normal(0.0, sigma, a.shape[:2])[:, :, None]
    lum = a[:, :, :3].mean(axis=2, keepdims=True) / 255.0
    w = np.clip(1.0 - lum * 1.4, 0.3, 1.0)      # 暗部抖得狠，亮部几乎不动
    a[:, :, :3] = np.clip(a[:, :, :3] + n * w, 0, 255)   # 只抖颜色，别碰 alpha
    return Image.fromarray(a.astype(np.uint8), im.mode)


def to_webp(src, dst, quality=WEBP_Q, max_w=WEBP_MAXW):
    """读任意位图 → 写 WebP；带透明通道的保留透明"""
    im = Image.open(src)
    if im.mode not in ('RGB', 'RGBA'):
        alpha = im.mode in ('P', 'LA', 'PA') or 'transparency' in im.info
        im = im.convert('RGBA' if alpha else 'RGB')
    if im.size[0] > max_w:
        im = im.resize((max_w, round(im.size[1] * max_w / im.size[0])), Image.LANCZOS)
    im.save(dither_dark(im), 'WEBP', quality=quality, method=6)


def webp_name(name):
    """a.jpg → a.webp；fs-* 是内容表里的原始文件名，由 index.html 的映射表解析，不改"""
    if os.path.basename(name).lower().startswith('fs-'):
        return name
    return RASTER.sub('.webp', name)

TID = {
    '站点设置': 'tuuBHa', '模块表': 'tV53bY', '章节表': 'tLdo7T', 'FAQ 表': 't5mzPD',
    '知识条目表': 'tW8Q1O', '公告表': 'tyEfon', '渠道表': 'tW4kol', '馆藏表': 'tdG2sY',
    '售后场景表': 'tmQOqb', '页面文案': 'tblJ9G3VMjGWxUVG',
    '世界线表': 'tWLd01', '飞龙表': 'tFLy01',
}
OPTIONS = {
    '章节表': {'所属页面': ['新手启航', '售后支持'],
               '区块类型': ['正文', '卡片', '步骤', '时间线', '提示条', '折叠']},
    '模块表': {'指标来源': ['新手必读', '锻麟知识库', '公告', '锻麟版图', '锻麟博物馆', '品牌介绍', '售后支持', '飞龙纪', '无']},
    '知识条目表': {'分类': ['材质工艺', '拼装技巧', '工具使用', '保养收藏', '设计命名']},
    '公告表': {'类型': ['新品', '活动', '政策', '停业', '其他'], '重要度': ['紧急', '重要', '普通']},
    '渠道表': {'类型': ['微信公众号', '短视频账号', '图文账号', '视频账号', '客服', '线下门店',
                        '设计师/品牌主理人', '淘宝店铺', '抖店', '小红书店']},
    '馆藏表': {'现状': ['在售', '售罄', '停产', '筹备中', '复刻计划中']},
    '售后场景表': {'是否收费': ['免费', '收费', '视情况']},
    'FAQ 表': {'所属页面': ['新手启航', '售后支持']},
}


def to_bool(v, default=False):
    s = str(v or '').strip().lower()
    if s in ('true', '1', '是', 'yes'):
        return True
    if s in ('false', '0', '否', 'no'):
        return False
    return default


def to_num(v, default=0):
    try:
        f = float(str(v).strip() or default)
        return int(f) if f == int(f) else f
    except Exception:
        return default


def img(v, multi=False):
    """图片字段：a.jpg → assets/a.webp（位图统一转 WebP）；多个用 | 分隔"""
    if not v:
        return ''
    parts = [p.strip() for p in str(v).split('|') if p.strip()]
    out = []
    for p in parts:
        if p.startswith(('assets/', 'http', './')):
            out.append(p)
        else:
            name = p.lstrip('/')
            out.append('assets/' + (webp_name(name) if HAS_PIL else name))
    return '|'.join(out)


def sections(path):
    """## 标题 → 字段行 → 空行 → 正文"""
    lines = open(path, encoding='utf-8').read().replace('\r\n', '\n').split('\n')
    out, cur, in_meta = [], None, True
    for line in lines:
        if line.startswith('## '):
            if cur:
                out.append(cur)
            cur = {'title': line[3:].strip(), 'meta': {}, 'body': []}
            in_meta = True
            continue
        if cur is None:
            continue
        if in_meta:
            s = line.strip()
            if not s:
                in_meta = False
            elif ':' in s:
                k, v = s.split(':', 1)
                cur['meta'][k.strip()] = v.strip()
            else:
                in_meta = False
                cur['body'].append(line)
        else:
            cur['body'].append(line)
    if cur:
        out.append(cur)
    for s in out:
        s['body'] = '\n'.join(s['body']).strip()
    return out


def table(path):
    rows = []
    for line in open(path, encoding='utf-8').read().replace('\r\n', '\n').split('\n'):
        s = line.strip()
        if not s.startswith('|') or re.match(r'^\|[\s\-:|]+\|$', s):
            continue
        rows.append([c.strip().replace('<br>', '\n') for c in s.strip('|').split('|')])
    return rows[1:] if rows else []


def main_part(body):
    """正文里第一个 `### 小节` 之前的部分（章节主文/物种档案）"""
    m = re.search(r'^###\s', body, re.M)
    return (body[:m.start()] if m else body).strip()


def sub_section(body, head):
    m = re.search(r'^###\s*%s\s*$' % re.escape(head), body, re.M)
    if not m:
        return ''
    nxt = re.search(r'^###\s', body[m.end():], re.M)
    return (body[m.end(): m.end() + nxt.start()] if nxt else body[m.end():]).strip()


def main():
    if not os.path.isdir(CONTENT):
        print('找不到 content 目录')
        return 1

    # 图片同步：content/图片 → oss/assets（含子目录，保持相对路径不变）
    # 例：content/图片/carousel/a.jpg → oss/assets/carousel/a.jpg
    if os.path.isdir(IMGDIR):
        os.makedirs(ASSETS, exist_ok=True)
        n = 0
        for root, _dirs, files in os.walk(IMGDIR):
            rel = os.path.relpath(root, IMGDIR)
            outdir = ASSETS if rel == '.' else os.path.join(ASSETS, rel)
            for fn in files:
                if not re.search(r'\.(png|jpe?g|webp|gif|svg|avif)$', fn, re.I):
                    continue
                os.makedirs(outdir, exist_ok=True)
                src = os.path.join(root, fn)
                # 位图 → WebP：不再把原图拷进 assets，避免双份体积
                if HAS_PIL and RASTER.search(fn):
                    dst = os.path.join(outdir, RASTER.sub('.webp', fn))
                    if (not os.path.exists(dst)
                            or os.path.getmtime(dst) < os.path.getmtime(src)):
                        try:
                            to_webp(src, dst)
                            n += 1
                            continue
                        except Exception as e:
                            print('！转 WebP 失败 %s：%s' % (fn, e))
                dst = os.path.join(outdir, fn)
                if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(src):
                    shutil.copy2(src, dst)
                    n += 1
        if n:
            print('· 同步图片 %d 张' % n)

    tables = {k: [] for k in TID}
    # 品牌介绍页为静态版式，正文来自「页面文案」(文案.md)，不再走章节表
    pages = (('01', '新手启航'), ('03', '售后支持'))

    for idx, page in pages:
        p = os.path.join(CONTENT, '%s-%s.md' % (idx, page))
        if not os.path.exists(p):
            print('！缺少 %s' % p)
            continue
        for i, s in enumerate(sections(p), 1):
            m = s['meta']
            tables['章节表'].append({
                'id': '%s%03d' % ('abc'[int(idx) - 1], i),
                '所属页面': page, '章节标题': s['title'],
                '编号': m.get('编号', ''), '排序': to_num(m.get('排序'), i),
                '区块类型': m.get('类型', '正文'), '正文': s['body'],
                '配图': img(m.get('配图')), '视频链接': m.get('视频链接', ''),
                '视频标题': m.get('视频标题', ''), '视频说明': m.get('视频说明', ''),
                '是否显示': to_bool(m.get('显示'), True)})

    p = os.path.join(CONTENT, '04-公告.md')
    if os.path.exists(p):
        for i, s in enumerate(sections(p), 1):
            m = s['meta']
            # 类型支持多个标签：「活动、社交、分享」，页面上逐个显示
            tags = [t.strip() for t in re.split(r'[、,，|]', m.get('类型', '')) if t.strip()]
            tables['公告表'].append({
                'id': 'n%02d' % i, '标题': s['title'], '类型': tags or ['其他'],
                '重要度': m.get('重要度', '普通'), '正文': s['body'],
                '发布日期': m.get('发布日期', ''), '失效日期': m.get('失效日期', ''),
                '置顶': to_bool(m.get('置顶')), '配图': img(m.get('配图'))})

    p = os.path.join(CONTENT, '05-知识库.md')
    if os.path.exists(p):
        for i, s in enumerate(sections(p), 1):
            m = s['meta']
            tags = [t.strip() for t in re.split(r'[、,，|]', m.get('标签', '')) if t.strip()]
            tables['知识条目表'].append({
                'id': 'k%02d' % i, '标题': s['title'], '分类': m.get('分类', ''),
                '难度': m.get('难度', ''), '摘要': m.get('摘要', '') or s['body'][:80],
                '正文': s['body'], '标签': tags, '配图': img(m.get('配图')),
                '视频链接': m.get('视频链接', ''), '视频标题': m.get('视频标题', ''),
                '排序': to_num(m.get('排序'), i), '置顶': to_bool(m.get('置顶'))})

    p = os.path.join(CONTENT, '06-博物馆.md')
    if os.path.exists(p):
        for i, s in enumerate(sections(p), 1):
            m = s['meta']
            tables['馆藏表'].append({
                'id': 'ex%02d' % i, '展品名称': s['title'], '馆藏编号': m.get('编号', ''),
                '系列': m.get('系列', ''), '型号': m.get('型号', ''),
                '上市年份': to_num(m.get('年份'), 0), '现状': m.get('现状', '在售'),
                '设计理念': sub_section(s['body'], '设计理念'),
                '设计思路': sub_section(s['body'], '设计思路'),
                '背景故事': sub_section(s['body'], '背景故事'),
                '规格': m.get('规格', ''), '图集': img(m.get('图集'), True),
                '视频链接': m.get('视频链接', ''), '视频标题': m.get('视频标题', ''),
                '排序': to_num(m.get('排序'), i)})

    p = os.path.join(CONTENT, '07-常见问题.md')
    if os.path.exists(p):
        for i, s in enumerate(sections(p), 1):
            m = s['meta']
            tables['FAQ 表'].append({
                'id': 'f%02d' % i, '问题': s['title'], '答案': s['body'],
                '所属页面': m.get('页面', '售后支持'), '分类': m.get('分类', ''),
                '置顶': to_bool(m.get('置顶')), '排序': to_num(m.get('排序'), i)})

    p = os.path.join(CONTENT, '售后细则.md')
    if os.path.exists(p):
        for i, row in enumerate(table(p), 1):
            if len(row) < 5:
                continue
            tables['售后场景表'].append({
                'id': 's%02d' % i, '判断标准': row[0], '问题类型': row[1], '需提供材料': row[2],
                '处理方案': row[3], '处理时效': row[4],
                '是否收费': row[5] if len(row) > 5 else '视情况',
                '排序': to_num(row[6], i) if len(row) > 6 else i})

    p = os.path.join(CONTENT, '模块.md')
    if os.path.exists(p):
        for i, row in enumerate(table(p), 1):
            if len(row) < 5:
                continue
            tables['模块表'].append({
                'id': 'm%02d' % i, '模块名称': row[0].strip(), '编号': row[1], '排序': to_num(row[2]),
                '是否上线': to_bool(row[3]), '卡片说明': row[4],
                '指标来源': row[5] if len(row) > 5 else '无'})

    p = os.path.join(CONTENT, '渠道.md')
    if os.path.exists(p):
        for i, row in enumerate(table(p), 1):
            if len(row) < 4:
                continue
            home = row[3]
            shop = row[4] if len(row) > 4 else ''
            tables['渠道表'].append({
                'id': 'ch%02d' % i, '名称': row[0], '类型': row[1], '账号或ID': row[2],
                '链接': home + ('|' + shop if shop else ''),
                '说明': row[5] if len(row) > 5 else '',
                '排序': to_num(row[6], i) if len(row) > 6 else i})

    p = os.path.join(CONTENT, '08-飞龙纪.md')
    if os.path.exists(p):
        for i, s in enumerate(sections(p), 1):
            m = s['meta']
            tables['世界线表'].append({
                'id': 'wl%02d' % i, '序号': m.get('序号', '%02d' % i),
                '章节标题': s['title'], '正文': s['body'],
                '排序': to_num(m.get('排序'), i)})

    p = os.path.join(CONTENT, '09-飞龙档案.md')
    if os.path.exists(p):
        for i, s in enumerate(sections(p), 1):
            m = s['meta']
            tables['飞龙表'].append({
                'id': 'dr%02d' % i, '名称': m.get('名称', s['title']),
                '物种': m.get('物种', ''), '体型': m.get('体型', ''),
                '稀有度': m.get('稀有度', ''), '代号': m.get('代号', ''),
                '排序': to_num(m.get('排序'), i), '摘要': m.get('摘要', ''),
                '档案': main_part(s['body']),
                '故事标题': m.get('故事标题', ''),
                '故事': sub_section(s['body'], '专属小故事'),
                '产品参数': sub_section(s['body'], '产品参数'),
                '图集': img(m.get('图集')),
                '故事图': img(m.get('故事图')),
                '视频': m.get('视频', '')})

    p = os.path.join(CONTENT, '文案.md')
    if os.path.exists(p):
        txt = open(p, encoding='utf-8').read()
        for m in re.finditer(r'^###\s*(\S+)\s*$', txt, re.M):
            seg = txt[m.end():]
            nxt = re.search(r'^###\s', seg, re.M)
            seg = seg[:nxt.start()] if nxt else seg
            seg = re.sub(r'<!--.*?-->', '', seg, flags=re.S).strip()
            tables['页面文案'].append({'id': 'cp-' + m.group(1), '文案键': m.group(1), '内容': seg})

    p = os.path.join(CONTENT, '站点设置.json')
    site = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}
    for i, (k, v) in enumerate(sorted(site.items()), 1):
        is_img = isinstance(v, str) and bool(re.search(r'\.(png|jpe?g|webp|gif)$', v, re.I))
        tables['站点设置'].append({'id': 'st%02d' % i, '配置项': k,
                                   '值': '' if is_img else (v if v is not None else ''),
                                   '图片': img(v) if is_img else ''})

    out = []
    for name, tid in TID.items():
        out.append({'tableId': tid, 'tableName': name, 'records': tables[name],
                    'options': OPTIONS.get(name, {})})
        print('· %-8s %3d 行' % (name, len(tables[name])))

    os.makedirs(OSS, exist_ok=True)
    js = 'window.__SITE_CONTENT__=' + json.dumps({'tables': out}, ensure_ascii=False,
                                                separators=(',', ':')) + ';'
    open(OUT, 'w', encoding='utf-8').write(js)

    ver = hashlib.sha1(js.encode('utf-8')).hexdigest()[:8]
    idxp = os.path.join(OSS, 'index.html')
    if os.path.exists(idxp):
        h = open(idxp, encoding='utf-8').read()
        h2 = re.sub(r'content\.js\?v=[0-9a-f]+', 'content.js?v=' + ver, h)
        if h2 != h:
            open(idxp, 'w', encoding='utf-8').write(h2)
        print('index.html 版本号 → ' + ver)
    print('完成：content.js %.0f KB' % (os.path.getsize(OUT) / 1024.0))
    return 0


if __name__ == '__main__':
    sys.exit(main())
