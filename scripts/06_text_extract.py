#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分支 B：有文字层的 PDF（电子书/高清扫描+OCR 层）直接提取成 Markdown。

不走 OCR，用 pymupdf 的 dict 提取 block/行/span；用「字号分层」识别标题层级，
用「block = 段落」保留段落，用「x0 是否缩进」判断跨页/跨块续行。

用法:
  python3 06_text_extract.py <pdf> <workdir>
      [--skip "1-9,14,285"]     排除页（封面/版权/目录/水印页），1-based，支持区间
      [--body-size 15]          强制指定正文字号（默认自动取众数）
      [--dump-blocks]           额外输出 blocks.json 供排查

产物: <workdir>/content.md（可直接交给 04/05 排版），图片标记 @@IMG pN
"""
import argparse, collections, json, os, re, sys

import pymupdf  # noqa

CJK = re.compile(r'[\u4e00-\u9fff]')


def parse_skip(s):
    out = set()
    if not s:
        return out
    for part in s.split(','):
        part = part.strip()
        if '-' in part:
            a, b = part.split('-')
            out |= set(range(int(a), int(b) + 1))
        elif part:
            out.add(int(part))
    return out


def extract(doc):
    pages = []
    for p in doc:
        blocks = []
        for b in p.get_text('dict')['blocks']:
            if b['type'] != 0:
                blocks.append({'img': [round(x) for x in b['bbox']]})
                continue
            lines = []
            for l in b['lines']:
                sp = sorted(l['spans'], key=lambda s: s['bbox'][0])
                txt = ''.join(s['text'] for s in sp)
                if not txt.strip():
                    continue
                lines.append({'x0': round(l['bbox'][0]), 'y0': round(l['bbox'][1]),
                              'size': round(max(s['size'] for s in sp), 1), 't': txt})
            if not lines:
                continue
            blocks.append({'x0': lines[0]['x0'], 'y0': lines[0]['y0'],
                           'size': round(max(l['size'] for l in lines), 1),
                           't': ' '.join(l['t'].strip() for l in lines)})
        pages.append(blocks)
    return pages


def clean(t):
    if CJK.search(t):
        t = re.sub(r'(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])', '', t)
        t = re.sub(r'(?<=[，。；：、（）“”！？])\s+', '', t)
        t = re.sub(r'\s+(?=[，。；：、（）“”！？])', '', t)
        t = re.sub(r'(?<=[0-9A-Za-z])\s+(?=[\u4e00-\u9fff])', '', t)
        t = t.replace(',', '，').replace(';', '；').replace(':', '：')
        t = t.replace('?', '？').replace('!', '！')
        t = t.replace('(', '（').replace(')', '）')
        out, f = [], 0
        for ch in t:
            if ch == '"':
                out.append('“' if f % 2 == 0 else '”'); f += 1
            else:
                out.append(ch)
        t = ''.join(out)
    return re.sub(r'[ \t]{2,}', ' ', t).strip()


def size_levels(pages, body_size=None):
    """按字号聚类：众数=正文；比正文大的字号按降序映射到 h1/h2/h3。"""
    cnt = collections.Counter()
    for pg in pages:
        for b in pg:
            if 'size' in b:
                cnt[b['size']] += 1
    if body_size is None:
        body_size = cnt.most_common(1)[0][0]
    big = sorted([s for s, n in cnt.items() if s > body_size * 1.03 and n >= 3], reverse=True)
    small = sorted([s for s, n in cnt.items() if s < body_size * 0.95])
    levels = {}
    names = ['h1', 'h2', 'h3']
    for i, s in enumerate(big[:3]):
        levels[s] = names[i]
    body_lo = min(s for s in cnt if s >= body_size * 0.95)
    small_hi = max(small) if small else body_lo
    return levels, body_size, body_lo, small_hi, cnt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pdf'); ap.add_argument('workdir')
    ap.add_argument('--skip', default='')
    ap.add_argument('--body-size', type=float, default=None)
    ap.add_argument('--dump-blocks', action='store_true')
    ap.add_argument('--blocks', default='', help='复用已提取的 blocks.json，跳过 PDF 解析')
    a = ap.parse_args()
    if a.blocks:
        pages = json.load(open(a.blocks, encoding='utf-8'))
    else:
        doc = pymupdf.open(a.pdf)
        if sum(len(p.get_text().strip()) for p in doc) < doc.page_count * 30:
            print('WARN 文本层过少，应走 OCR 分支（01~03）', file=sys.stderr)
        pages = extract(doc)
    skip = parse_skip(a.skip)
    levels, body, body_lo, small_hi, cnt = size_levels(pages, a.body_size)
    print('字号分布(块数):', cnt.most_common(8))
    print('正文号', body, '层级映射', levels)

    items, open_tail = [], False
    H4 = re.compile(r'^(?:（[0-9]{1,2}）|[0-9]{1,2}\.)(?=[^\d])')
    for pi, pg in enumerate(pages):
        if pi + 1 in skip:
            continue
        for bi, b in enumerate(pg):
            if 'img' in b:
                items.append({'k': 'img', 'page': pi + 1, 'bbox': b['img']})
                open_tail = False
                continue
            t = clean(b['t'])
            if not t:
                continue
            s = b['size']
            lvl = levels.get(s)
            if lvl == 'h1' and items and items[-1]['k'] == 'h1' \
               and items[-1]['page'] == pi + 1 and 0 < b['y0'] - items[-1].get('y0', -999) < 60:
                items[-1]['t'] += t      # 大标题在 PDF 里被折成两个 block
                continue
            if lvl:
                items.append({'k': lvl, 't': t, 'page': pi + 1, 'y0': b['y0']}); open_tail = False
            elif body_lo <= s <= body * 1.03:
                if open_tail and b['x0'] <= 100 and items and items[-1]['k'] == 'p':
                    items[-1]['t'] += t
                elif len(t) < 40 and '。' not in t and H4.match(t):
                    items.append({'k': 'h4', 't': t, 'page': pi + 1})
                else:
                    items.append({'k': 'p', 't': t, 'page': pi + 1})
                open_tail = not t.endswith(('。', '？', '！', '”', '）'))
            else:
                items.append({'k': 'p', 't': t, 'page': pi + 1, 'small': True})
                open_tail = False

    def render(it):
        k, t = it['k'], it.get('t', '')
        if k in ('h1', 'h2', 'h3', 'h4'):
            lv = int(k[1])
            if lv == 1:
                m = re.match(r'^(第[一二三四五六七八九十百]+[讲章篇])([^\s　].*)$', t)
                if m:
                    t = f"{m.group(1)}　{m.group(2)}"
                m2 = re.match(r'^(上篇|中篇|下篇|附录[一二三四]?)([^\s　].*)$', t)
                if m2:
                    t = f"{m2.group(1)}　{m2.group(2)}"
            return '#' * lv + ' ' + t
        if k == 'img':
            return f"@@IMG p{it['page']}"
        return t

    md = '\n\n'.join(render(x) for x in items) + '\n'
    os.makedirs(a.workdir, exist_ok=True)
    open(os.path.join(a.workdir, 'content.md'), 'w', encoding='utf-8').write(md)
    if a.dump_blocks:
        json.dump(pages, open(os.path.join(a.workdir, 'blocks.json'), 'w'), ensure_ascii=False)
    print('输出', os.path.join(a.workdir, 'content.md'), '块数', len(items))


if __name__ == '__main__':
    main()
