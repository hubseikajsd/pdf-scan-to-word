#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""步骤5：目录页码自动校准。

Word 的手动目录页码必须自己算：先出一版无目录的 docx，转 PDF 测出每个标题
的真实页码；再插入目录（目录本身占 N 页，会把正文整体后移 N 页），迭代直到
「目录里写的页码 == 实际页码」。

用法:
  python3 05_toc_calibrate.py --src 全稿.md --out 书.docx \
      --title 书名 --subtitle 第三版 --author 编者 --publisher 出版社

依赖: soffice(libreoffice) + pymupdf。全程自动，通常 2~3 轮收敛。
"""
import argparse, importlib.util, json, os, re, subprocess, sys, tempfile


def load_builder(path):
    spec = importlib.util.spec_from_file_location('builder', path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def collect_entries(src, depth=3):
    e = []
    for line in open(src, encoding='utf-8'):
        t = line.strip()
        if depth >= 3 and t.startswith('### '): e.append((3, t[4:].strip()))
        if depth >= 2 and t.startswith('## '): e.append((2, t[3:].strip()))
        if t.startswith('# '): e.append((1, t[2:].strip()))
    return e


def to_pdf(docx_path, outdir):
    os.makedirs(outdir, exist_ok=True)
    subprocess.run(['soffice', '--headless', '--convert-to', 'pdf',
                    '--outdir', outdir, docx_path],
                   capture_output=True)
    base = os.path.splitext(os.path.basename(docx_path))[0] + '.pdf'
    return os.path.join(outdir, base)


def measure(pdf_path, entries):
    import pymupdf
    doc = pymupdf.open(pdf_path)
    # 展平整页文本：允许标题在 PDF 里被折行后仍能匹配
    pagetext = [re.sub(r'\s', '', pg.get_text()) for pg in doc]
    pages, cur = [], 0
    for lvl, title in entries:
        key = re.sub(r'\s', '', title)
        for i in range(cur, len(pagetext)):
            if pagetext[i].count('.') > 20:   # 点线目录页，跳过
                continue
            if key in pagetext[i]:
                pages.append(i + 1); cur = i; break
        else:
            pages.append(-1)
    return pages, doc.page_count


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--title', required=True)
    ap.add_argument('--subtitle', default='')
    ap.add_argument('--author', default='')
    ap.add_argument('--publisher', default='')
    ap.add_argument('--toc-depth', type=int, default=3)
    ap.add_argument('--builder', default=os.path.join(os.path.dirname(__file__), '04_build_docx.py'))
    a = ap.parse_args()

    B = load_builder(a.builder)
    entries = collect_entries(a.src, a.toc_depth)
    tmp = tempfile.mkdtemp()

    # 1) 无目录版，测基准页码
    p0 = os.path.join(tmp, 'no_toc.docx')
    B.build(a.src, p0, a.title, a.subtitle, a.author, a.publisher, None,
            base_dir=os.path.dirname(os.path.abspath(a.src)), toc_depth=a.toc_depth)
    pages0, n0 = measure(to_pdf(p0, os.path.join(tmp, 'pdf0')), entries)
    print('无目录版页数', n0, '条目', len(entries))

    # 2) 带目录迭代
    n = 0
    for it in range(5):
        toc = [p + n for p in pages0]
        out_docx = a.out
        B.build(a.src, out_docx, a.title, a.subtitle, a.author, a.publisher, toc,
                base_dir=os.path.dirname(os.path.abspath(a.src)), toc_depth=a.toc_depth)
        pnow, total = measure(to_pdf(out_docx, os.path.join(tmp, f'pdf{it+1}')), entries)
        n_new = pnow[0] - pages0[0]
        bad = [i for i in range(len(toc)) if toc[i] != pnow[i]]
        print(f'第{it+1}轮: 目录占{n_new}页, 总{total}页, 不一致{len(bad)}')
        if not bad and n_new == n:
            print('收敛 ✓', a.out)
            return
        n = n_new
    print('未完全收敛，请检查标题是否与正文重复出现', file=sys.stderr)


if __name__ == '__main__':
    main()
