#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""步骤11（分支 B-EPUB）：EPUB 电子书 → Markdown 草稿（含图片下载）。

适用：有文字层的 EPUB（reflowable），如中医药行业规划教材。**不是扫描件，不要跑 OCR。**

与 06_text_extract（PDF）的区别：
- 输入是 zip 里的 xhtml，按文件名 split_NNN 升序即阅读顺序（opf 的 spine 有时是逆序的，别信它）；
- 标题层级按 class 映射（firsttitle/secondtitle/thirdtitle/fourthtitle/fifthtitle），比 h1~h6 更可靠；
- 图片常是**远程 URL**（微信读书等），本地只有封面 → 必须先全部下载，再嵌入（否则 @@IMG 落空）。

用法:
  python3 11_epub_extract.py --epub book.epub --work W [--no-img] [--img-width 9]

输出: W/draft/content.md + W/draft/pNNN.md + W/img/*.jpg
"""
import argparse, glob, os, re, subprocess, sys, zipfile

from bs4 import BeautifulSoup
from PIL import Image

HEAD_MAP = {'firsttitle': 1, 'secondtitle': 1, 'secondtitle1': 1,
            'thirdtitle': 2, 'fourthtitle': 3, 'fifthtitle': 4}
FRONT_WORDS = ('前言', '编写说明', '编委会', '编审专家组', '数字化资源')


def img_name(url):
    return re.sub(r'[^\w.\-]', '_', os.path.basename(url.split('?')[0]))


def target_w(path, maxw=9.0, maxh=8.5):
    """图宽自适应：高图（h/w 大）按高度 8.5cm 封顶，避免一图占满一页。"""
    try:
        w, h = Image.open(path).size
    except Exception:
        return maxw
    if h and h / w * maxw > maxh:
        return round(maxh * w / h, 1)
    return maxw


def clean(t):
    t = t.replace('\u00a0', ' ').replace('\u3000', ' ')
    return re.sub(r'\s+', ' ', t).strip()


def level_of(cls, text):
    if text.startswith(('上篇', '下篇', '绪论', '主要参考书目')):
        return 1
    if any(text.startswith(w) for w in FRONT_WORDS):
        return 2
    return HEAD_MAP.get(cls, 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--epub', required=True)
    ap.add_argument('--work', required=True)
    ap.add_argument('--no-img', action='store_true')
    ap.add_argument('--img-width', type=float, default=9.0)
    a = ap.parse_args()

    W = a.work
    edir = os.path.join(W, 'epub')
    imgdir = os.path.join(W, 'img')
    os.makedirs(edir, exist_ok=True)
    os.makedirs(imgdir, exist_ok=True)
    os.makedirs(os.path.join(W, 'draft'), exist_ok=True)
    zipfile.ZipFile(a.epub).extractall(edir)
    files = sorted(glob.glob(os.path.join(edir, '*_split_*.html')))
    if not files:
        files = sorted(glob.glob(os.path.join(edir, '*.html')))

    soups = {f: BeautifulSoup(open(f, encoding='utf-8').read(), 'lxml') for f in files}

    # pass 1：先收集全部图片并下载（@@IMG 依赖文件已存在）
    urls = []
    for s in soups.values():
        for im in (s.body or s).find_all('img'):
            if im.get('src'):
                urls.append(im['src'])
    ok = fail = 0
    if not a.no_img:
        for u in sorted(set(urls)):
            fn = os.path.join(imgdir, img_name(u))
            if os.path.exists(fn) and os.path.getsize(fn) > 300:
                ok += 1
                continue
            subprocess.run(['curl', '-sL', '--max-time', '30', '-o', fn, u], capture_output=True)
            if os.path.exists(fn) and os.path.getsize(fn) > 300:
                ok += 1
            else:
                fail += 1

    # pass 2：按文档顺序输出
    items = []
    for f in files:
        body = soups[f].body or soups[f]
        for el in body.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'img']):
            if el.name == 'img':
                url = el.get('src', '')
                if 'frontcover' in url:      # 封面由 04 生成的封面页承担，不重复插图
                    continue
                if url and not a.no_img and os.path.exists(os.path.join(imgdir, img_name(url))):
                    items.append(f'@@IMG img/{img_name(url)} {target_w(os.path.join(imgdir, img_name(url)), a.img_width)}')
                continue
            if el.name.startswith('h'):
                txt = clean(el.get_text())
                if not txt:
                    continue
                cls = (el.get('class') or [''])[0]
                if cls in ('frontcover', 'copyrighttitle'):
                    continue
                items.append('#' * level_of(cls, txt) + ' ' + txt)
                continue
            # <p>
            cls = (el.get('class') or [''])[0]
            txt = clean(el.get_text())
            if not a.no_img:
                for im in el.find_all('img'):
                    url = im.get('src', '')
                    if url and os.path.exists(os.path.join(imgdir, img_name(url))):
                        items.append(f'@@IMG img/{img_name(url)} {target_w(os.path.join(imgdir, img_name(url)), a.img_width)}')
            if not txt:
                continue
            if any(w in txt for w in ('微信读书', '品牌方')):
                continue   # 电子版发行/水印信息，不进正文
            if cls in ('contentcr', 'contentcr1', 'contentcr2'):
                # 版权页的书名/作者/出版社等元信息，按普通段落保留，不套图注样式
                head = any(w in txt for w in ('书名：', '作者：', '出版社：', '出版时间：', 'ISBN：', '版权所有'))
                items.append(txt if head else '@@CAP ' + txt)
                continue
            if cls == 'content-right':
                txt = '（右栏）' + txt  # 表格右侧列，原样保留待人工整理
            items.append(txt)

    md = '\n\n'.join(items).strip() + '\n'
    open(os.path.join(W, 'draft', 'content.md'), 'w', encoding='utf-8').write(md)

    parts = re.split(r'\n\n(?=# )', md.strip())
    for i, p in enumerate(parts):
        open(os.path.join(W, 'draft', f'p{i + 1:03d}.md'), 'w', encoding='utf-8').write(p.strip() + '\n')

    print(f'文件 {len(files)}｜标题 {len(re.findall(r"^#+ ", md, re.M))}｜段落块 {len(items)}｜'
          f'图 {len(set(urls))}（下载 {ok} / 失败 {fail}）｜汉字 {len(re.findall(r"[\u4e00-\u9fff]", md))}')
    if fail:
        print(f'⚠ {fail} 张图下载失败，Word 会缺图；重跑本脚本可补（已下载的跳过）', file=sys.stderr)


if __name__ == '__main__':
    main()
