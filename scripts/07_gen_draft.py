#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""步骤7（分支 A 核心）：用 PDF 书签定标题 + 段首缩进重建段落，自动生成草稿。

为什么必须有这一步：300 页的扫描书逐页手录不现实。书签给出标题位置与层级，
OCR 行的 x0 给出「段首 / 续行」，两者结合即可把散行还原成「标题 + 段落」的 md。

用法:
  python3 07_gen_draft.py --pdf book.pdf --work W --skip 1-9 --indent 55
    --dump-dir W/dump3 --out-dir W/draft

要点:
- dump 的页码可能从 000 起（= PDF 页号 - 1），本脚本按「文件名序号 + 1」对齐，可用 --page-offset 改；
- 大标题在书上常被拆成两行（「第 一 章」/「概  说」），除整行匹配外，再按空格切词逐行移除；
- 跨页未收尾的句子用 carry 传递到下一页；
- 标题在行里没匹配到（score < 60）会写入 _toc_miss.txt，这些是必须回图核对的点。
"""
import argparse, glob, os, re, sys

import pymupdf

SKIP_TOC = {'封面', '书名', '版权', '前言', '目录', '序', '序言'}
PAGENO = re.compile(r'^[丨|]\s*\d+\s*[丨|]$|^[—－-]+\s*\d+\s*[—－-]+$|^\d{1,3}$')
# 兼容 03_rows 新旧输出：[x0,x1,h123,c0.95] 或 [x0,x1,y0,h,c]
ROW = re.compile(r'\[(\d+),(\d+),(?:y\d+,)?h\d+,c[\d.]+(?:,y\d+)?\]\s+(.*)')


def norm(s):
    s = re.sub(r'[\s\u3000·・]', '', s)
    return s.replace('—', '-').replace('－', '-')


def load_rows(dump_dir, offset):
    pages = {}
    for f in sorted(glob.glob(os.path.join(dump_dir, 'p*.txt'))):
        pno = int(re.search(r'p(\d+)\.txt$', f).group(1)) + offset
        rows = []
        for l in open(f, encoding='utf-8'):
            m = ROW.match(l.rstrip('\n'))
            if not m:
                continue
            rows.append([int(m.group(1)), int(m.group(2)), m.group(3).strip()])
        pages[pno] = [r for r in rows if not PAGENO.match(r[2])]
    return pages


def parse_skip(s):
    out = set()
    for part in s.split(','):
        part = part.strip()
        if not part:
            continue
        if '-' in part:
            a, b = part.split('-')
            out |= set(range(int(a), int(b) + 1))
        else:
            out.add(int(part))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pdf', required=True)
    ap.add_argument('--work', required=True)
    ap.add_argument('--dump-dir', default=None)
    ap.add_argument('--out-dir', default=None)
    ap.add_argument('--skip', default='1-9', help='不进正文的页（封面/版权/前言/原书目录），如 1-9,14')
    ap.add_argument('--page-offset', type=int, default=1, help='dump 文件名序号 → PDF 页号 的偏移')
    ap.add_argument('--indent', type=int, default=55, help='判段首的 x0 阈值（相对行首中位数，px）')
    ap.add_argument('--toc-depth', type=int, default=3)
    a = ap.parse_args()

    W = a.work
    dump_dir = a.dump_dir or os.path.join(W, 'dump3')
    out_dir = a.out_dir or os.path.join(W, 'draft')
    doc = pymupdf.open(a.pdf)
    TOC = [(pg, t) for lv, t, pg in doc.get_toc()]
    pages = load_rows(dump_dir, a.page_offset)
    skip = parse_skip(a.skip)

    toc_by_page = {}
    for pg, t in TOC:
        toc_by_page.setdefault(pg, []).append(t)

    def level_of(t):
        if re.match(r'^第[一二三四五六七八九十百]{1,3}[章篇卷]', t):
            return 1
        if re.match(r'^第[一二三四五六七八九十百]{1,3}节', t):
            return 2
        if re.match(r'^[（(]?[一二三四五六七八九十]{1,3}[、）)]', t):
            return 3
        return 3 if a.toc_depth >= 3 else 2

    def best_row(rows, used, t):
        n = norm(t)
        best, bi = None, 0
        for i, r in enumerate(rows):
            if i in used:
                continue
            rn = norm(r[2])
            sc = 0
            if rn == n:
                sc = 100
            elif n[:8] in rn or rn[:8] in n:
                sc = 90
            elif len(n) > 6 and n[:5] in rn:
                sc = 60
            # 字形误识（如「苔」被识成「苦」）：长度接近 + 七成字符重合
            elif abs(len(rn) - len(n)) <= 4 and len(n) >= 4 and \
                    sum(1 for c in n if c in rn) >= int(len(n) * 0.7):
                sc = 70
            if sc > bi:
                best, bi = i, sc
        return best, bi

    items, miss = [], []
    carry = ''
    for pno in sorted(pages):
        if pno in skip:
            continue
        rows = pages[pno]
        if not rows:
            continue
        used = set()
        for t in [x for x in toc_by_page.get(pno, []) if norm(x) not in SKIP_TOC]:
            bi, sc = best_row(rows, used, t)
            if sc >= 60:
                used.add(bi)
            else:
                miss.append((pno, t, sc))
            # 折行大标题：按空格切词再逐行移除
            for part in re.split(r'\s{2,}|\s+', t):
                if len(part) < 2:
                    continue
                np_ = norm(part)
                for i, r in enumerate(rows):
                    if i in used:
                        continue
                    rn = norm(r[2])
                    if rn == np_ or (len(np_) >= 3 and (np_ in rn or rn in np_)):
                        used.add(i)
                        break
            items.append(('#' * level_of(t) + ' ' + re.sub(r'\s+', ' ', t).strip(), pno))

        body = [r for i, r in enumerate(rows) if i not in used]
        if not body:
            continue
        xs = sorted(r[0] for r in body)
        M = xs[len(xs) // 2]
        buf = carry
        carry = ''
        for r in body:
            t = r[2].strip()
            if not t:
                continue
            if r[0] > M + a.indent and buf:
                items.append((buf, pno))
                buf = t
            elif not buf:
                buf = t
            else:
                buf += t
            if re.search(r'[。！？”』]$', t):
                items.append((buf, pno))
                buf = ''
        if buf:
            if re.search(r'[。！？”』]$', buf):
                items.append((buf, pno))
            else:
                carry = buf
    if carry:
        items.append((carry, max(pages)))

    os.makedirs(out_dir, exist_ok=True)
    md = '\n\n'.join(t for t, _ in items) + '\n'
    open(os.path.join(out_dir, 'content.md'), 'w', encoding='utf-8').write(md)

    cur, buf, pcur = [], [], 0
    for t, pno in items:
        if pno != pcur and buf:
            open(os.path.join(out_dir, f'p{pcur:03d}.md'), 'w', encoding='utf-8').write('\n\n'.join(buf) + '\n')
            buf = []
        pcur = pno
        buf.append(t)
    if buf:
        open(os.path.join(out_dir, f'p{pcur:03d}.md'), 'w', encoding='utf-8').write('\n\n'.join(buf) + '\n')

    n_head = sum(1 for t, _ in items if t.startswith('#'))
    print(f'标题 {n_head}  段落 {len(items) - n_head}  汉字 {len(re.findall(r'[\u4e00-\u9fff]', md))}')
    print('页数', len({p for _, p in items}), '（跳过', len(skip), '页）')
    if miss:
        with open(os.path.join(out_dir, '_toc_miss.txt'), 'w', encoding='utf-8') as f:
            for pno, t, sc in miss:
                f.write(f'p{pno}\t{sc}\t{t}\n')
        print(f'⚠ {len(miss)} 条书签标题在 OCR 行里没找到（见 _toc_miss.txt），需回图核对', file=sys.stderr)


if __name__ == '__main__':
    main()
