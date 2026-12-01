#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""步骤10：把按页 md 合并成全稿（可直接喂给 05 排版）。

不做这一步而直接 `cat content/*.md` 会踩两个坑：
1. `p000.md`（封面/版权残片）被按文件名顺序排到最前，混进正文首页；
2. 单独的页码行（`1371`、`1199l`、`一1691`）留在正文里。

用法:
  python3 10_merge.py --dir W/fixed --out W/全稿.md --min-page 10
"""
import argparse, glob, os, re

PAGENO_LINE = re.compile(r'^[一]?[0-9]{3,4}[丨|lI]?$')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', required=True, help='按页 md 目录（08 输出）')
    ap.add_argument('--out', required=True)
    ap.add_argument('--min-page', type=int, default=10, help='正文起始页号（封面/版权/原书目录之前）')
    a = ap.parse_args()

    files = []
    for f in sorted(glob.glob(os.path.join(a.dir, 'p*.md'))):
        m = re.search(r'p(\d{3})\.md$', os.path.basename(f))
        if m and int(m.group(1)) >= a.min_page:
            files.append(f)
    parts, dropped = [], 0
    for f in files:
        txt = open(f, encoding='utf-8').read()
        lines = []
        for l in txt.split('\n'):
            if PAGENO_LINE.match(l.strip()):
                dropped += 1
                continue
            lines.append(l)
        parts.append('\n'.join(lines).strip())
    full = re.sub(r'\n{3,}', '\n\n', '\n\n'.join(parts)).strip() + '\n'
    open(a.out, 'w', encoding='utf-8').write(full)
    print(f'合并 {len(files)} 页，删页码行 {dropped}，汉字 {len(re.findall(r"[一-鿿]", full))}，'
          f'H1 {len(re.findall(chr(10) + "# ", full))}，标题 {len(re.findall(r"^#+ ", full, re.M))}')


if __name__ == '__main__':
    main()
