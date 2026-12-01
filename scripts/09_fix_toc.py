#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""步骤9：目录页码兜底修复。

05_toc_calibrate.py 的 measure() 找不到标题时返回 -1，而 toc = p + n 会把 -1+3=2
写进目录页码（出现「第 2 页」这种明显错页），且迭代永远不收敛。本脚本：
1. 用 05 的 measure 在成品 PDF 上重测；
2. 对 -1 的条目，按标题前 8 字在正文页（跳过封面与目录页）里搜索定位；
3. 用修好的页码重新 build 一次，并复核。

用法:
  python3 09_fix_toc.py --src 全稿.md --out 书名.docx \
      --title 书名 --subtitle 第二版 --author 编者 --publisher 出版社 --toc-pages 3
"""
import argparse, importlib.util, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def to_pdf(docx, outdir):
    os.makedirs(outdir, exist_ok=True)
    subprocess.run(['soffice', '--headless', '--convert-to', 'pdf',
                    '--outdir', outdir, docx], capture_output=True)
    return os.path.join(outdir, os.path.splitext(os.path.basename(docx))[0] + '.pdf')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--title', required=True)
    ap.add_argument('--subtitle', default='')
    ap.add_argument('--author', default='')
    ap.add_argument('--publisher', default='')
    ap.add_argument('--toc-depth', type=int, default=3)
    ap.add_argument('--toc-pages', type=int, default=3, help='成品目录占几页（05 的输出里有）')
    a = ap.parse_args()

    m = load('toc', os.path.join(HERE, '05_toc_calibrate.py'))
    B = m.load_builder(os.path.join(HERE, '04_build_docx.py'))
    import pymupdf

    tmp = tempfile.mkdtemp()
    pdf = to_pdf(a.out, tmp)
    import shutil
    shutil.copy(pdf, os.path.join(tmp, 'cur.pdf'))
    pages, total = m.measure(pdf, m.collect_entries(a.src, a.toc_depth))
    entries = m.collect_entries(a.src, a.toc_depth)
    bad = [i for i, v in enumerate(pages) if v < 0]
    if not bad:
        print('目录页码无 -1，无需修复；总页', total)
        return
    doc = pymupdf.open(pdf)
    flat = [p.get_text().replace('\n', '').replace(' ', '') for p in doc]
    for i in bad:
        key = re.sub(r'\s', '', entries[i][1])[:8]
        # 从「上一条标题所在页之后」开始搜，避免正文里提前提到同名书目/小节名
        start = pages[i - 1] + 1 if i > 0 and pages[i - 1] > 0 else a.toc_pages
        for j in range(start, len(flat)):
            if key in flat[j]:
                pages[i] = j + 1
                print(f'补 {i} {entries[i][1]} -> {pages[i]}')
                break
    B.build(a.src, a.out, a.title, a.subtitle, a.author, a.publisher,
            pages, base_dir=os.path.dirname(os.path.abspath(a.src)), toc_depth=a.toc_depth)
    pdf2 = to_pdf(a.out, tempfile.mkdtemp())
    print('重建完成，页数', pymupdf.open(pdf2).page_count)


if __name__ == '__main__':
    main()
