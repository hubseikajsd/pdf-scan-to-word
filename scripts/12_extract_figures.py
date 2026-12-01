#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""步骤12：从扫描页里抠图版（彩照 / 示意图），并按图注锚定输出 @@IMG/@@CAP。

为什么要它：纯 OCR 只拿到文字，中医舌象书的彩照（舌质、舌苔）是核心内容，
Word 里只剩"（1）光剥舌 舌质红绛…"这类图注，等于把书废了一半。

做法：
1. 彩色掩膜（饱和度>40 且亮度>60）→ 闭运算 → 连通域 → 面积>25000 的框；
2. 彩色率为 0 的正文页，仅当 --also-text-pages 时补一轮灰度图形检测
   （深色连通域，且框内 OCR 文本行面积占比 <25%，用于抓黑白线条示意图）；
3. 宽高比 >1.45 的框，在列投影谷底处切成并排的两张；
4. 同一 y 带的图视为"图行"，其下方最近的编号图注块（"(1)…(2)…"连续行）
   按顺序一一对应分配；
5. 裁 300dpi 原图，宽度按 300dpi 折算并夹在 --max-width 以内。

用法:
  python3 12_extract_figures.py --pages W/pages3 --rows W/dump_new --out W/img2 \
      --ranges "302-318" [--also-text-pages]

输出: W/img2/pNNN_i.png + W/figures.md（@@IMG/@@CAP 流，可直接拼进全稿）
"""
import argparse, glob, os, re

import cv2
import numpy as np

CAP_RE = re.compile(r'^[(（]?\s*[0-9０-９OolI①②③④⑤⑥⑦⑧⑨⑩⑴⑵⑶⑷⑸⑹⑺⑻⑼⑽]{1,2}\s*[)）]?\s*[\u4e00-\u9fa5]|^图\s?\d+|^彩图')


def load_rows(rows_dir, idx):
    p = os.path.join(rows_dir, f'p{idx:03d}.txt')
    out = []
    if os.path.exists(p):
        for l in open(p, encoding='utf-8'):
            m = re.match(r'\[(\d+),(\d+),y(\d+),h(\d+),[^\]]*\]\s+(.*)', l.rstrip('\n'))
            if m:
                out.append((int(m.group(1)), int(m.group(2)), int(m.group(3)),
                            int(m.group(4)), m.group(5).strip()))
    return out


def boxes_for(img, rows, gray_mode):
    h, w = img.shape[:2]
    if not gray_mode:
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        mask = ((hsv[:, :, 1] > 40) & (hsv[:, :, 2] > 60)).astype(np.uint8) * 255
    else:
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        mask = (g < 170).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8), iterations=2)
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    out = []
    for c in cnts:
        x, y, bw, bh = cv2.boundingRect(c)
        if bw * bh < 25000 or bw < 90 or bh < 60:
            continue
        if gray_mode:
            inside = [r for r in rows if y < r[2] < y + bh]
            ta = sum(max(0, min(r[1], x + bw) - max(r[0], x)) for r in inside)
            if ta > 0.25 * bw:
                continue
        box = [max(0, x - 6), max(0, y - 6), min(w, x + bw + 6), min(h, y + bh + 6)]
        if bw > 1.45 * bh:                      # 并排两图粘连 → 找谷底切开
            sub = mask[y:y + bh, x:x + bw]
            col = sub.sum(0) / 255.0
            lo, hi = int(bw * 0.30), int(bw * 0.70)
            cut = lo + int(np.argmin(col[lo:hi]))
            if col[cut] < 1.2 and col[lo:hi].mean() > 8:
                out.append([box[0], box[1], x + cut + 2, box[3]])
                out.append([x + cut - 2, box[1], box[2], box[3]])
                continue
        out.append(box)
    return out


def assign_captions(boxes, rows):
    """版式规则：图行之间夹着的行就是该图行的图注块，块内按编号顺序一一分配。"""
    boxes = sorted(boxes, key=lambda b: (b[1], b[0]))
    groups, cur = [], [boxes[0]]
    for b in boxes[1:]:
        if abs(b[1] - cur[-1][1]) < 100:
            cur.append(b)
        else:
            groups.append(cur); cur = [b]
    groups.append(cur)
    groups = [sorted(g, key=lambda b: b[0]) for g in groups]
    groups.sort(key=lambda g: min(b[1] for b in g))

    res = {}
    for gi, g in enumerate(groups):
        lo = max(b[3] for b in g) - 12
        hi = min(b[1] for b in groups[gi + 1]) - 6 if gi + 1 < len(groups) else 10**9
        block = sorted([r for r in rows if lo <= r[2] < hi], key=lambda r: r[2])
        starts, extra = [], []
        for r in block:
            if CAP_RE.match(r[4]):
                starts.append([r[4]])
            elif starts:
                starts[-1].append(r[4])
            else:
                extra.append(r[4])
        texts = [' '.join(t).strip() for t in starts]
        if not texts:
            texts = [' '.join(extra).strip()] if extra else ['']
        for k, b in enumerate(g):
            res[tuple(b)] = texts[k] if k < len(texts) else texts[-1]
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pages', required=True)
    ap.add_argument('--rows', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--ranges', default='', help='强制按彩照处理的页（文件名编号），如 302-318')
    ap.add_argument('--also-text-pages', action='store_true')
    ap.add_argument('--max-width', type=float, default=9.5)
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    force = set()
    for part in filter(None, a.ranges.split(',')):
        s, e = part.split('-')
        force |= set(range(int(s), int(e) + 1))

    fig_md, nfig, report = [], 0, []
    prev_code = None
    for f in sorted(glob.glob(os.path.join(a.pages, 'p*.png'))):
        idx = int(re.search(r'p(\d+)\.png$', f).group(1))
        img = cv2.imread(f)
        rows = load_rows(a.rows, idx)
        modes = [False] if idx in force else ([False, True] if a.also_text_pages else [])
        found = []
        for gm in modes:
            found += boxes_for(img, rows, gm)
        dedup = []
        for b in found:
            if all(abs(b[0] - d[0]) + abs(b[1] - d[1]) > 60 for d in dedup):
                dedup.append(b)
        if not dedup:
            continue
        caps = assign_captions(dedup, rows)
        page_title = next((r[4] for r in rows if r[2] < 300 and ('彩图版' in r[4] or '图版' in r[4])), '')
        if page_title and page_title != prev_code:
            fig_md.append(f'@@PGTITLE {page_title}（原书第 {idx + 1} 页）')
            prev_code = page_title
        for i, b in enumerate(sorted(dedup, key=lambda b: (b[1], b[0])), 1):
            crop = img[b[1]:b[3], b[0]:b[2]]
            fn = f'p{idx:03d}_{i}.png'
            cv2.imwrite(os.path.join(a.out, fn), crop)
            wcm = max(4.5, min(a.max_width, round((b[2] - b[0]) * 2.54 / 300, 1)))
            fig_md.append(f'@@IMG img2/{fn} {wcm}')
            cap = caps.get(tuple(b), '')
            if cap:
                fig_md.append('@@CAP ' + cap)
            nfig += 1
            report.append((idx + 1, fn, b, cap))
    root = os.path.abspath(os.path.join(a.out, '..'))
    open(os.path.join(root, 'figures.md'), 'w', encoding='utf-8').write('\n\n'.join(fig_md) + '\n')
    print(f'提取图 {nfig} 张 / {len({r[0] for r in report})} 页 → {root}/figures.md')
    for pno, fn, b, cap in report[:10]:
        print(f'  p{pno} {fn} {b} | {cap[:46]}')


if __name__ == '__main__':
    main()
