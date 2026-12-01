#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""步骤17：把影印表还原成可编辑的 Word 表格（md 表格语法）。

用户口径：原书本身就是"表"（框线表、可识别行列）的，要扫成真表格；
只有极少数"整块排版当图"的才保留图片。所以默认走结构化，失败才退回影印。

原理：15 已给出表体 bbox。在 bbox 内
  - 竖线 → 列边界；横线 → 行边界（横线不足则按 OCR 行的行距聚类分行）
  - 每个单元格 = 行区间 × 列区间内、x 中心落入该列的 OCR 片段拼接

防呆：列数 >12、行数 >16、或某行整行落空 → 判为"结构不可靠"，退回影印图。

用法:
  python3 17_tables_to_grid.py --pages W/pages3 --rows W/dump_new \
      --tables W/tables.json --out W/tables_grid.md
输出: tables_grid.md（每张表一段 md 表格 + @@CAP），并打印成功/退回清单。
"""
import argparse, json, os, re

import cv2
import numpy as np


def load_rows(ocr_dir, idx):
    """表格落格必须用**原始 OCR 块**（词级 bbox）。

    03_rows 产出的"行"会把整行数字粘成一条（x0..x1 横跨全表），
    落格时中心点只落一列，整张表就变成一格——这是最初 17 全退回的根因。
    """
    p = os.path.join(ocr_dir, f'p{idx:03d}.json')
    if not os.path.exists(p):
        return []
    res = json.load(open(p, encoding='utf-8')).get('ocr_result', [])
    return [(b['top_left_x'], b['top_left_y'], b['bottom_right_x'], b['bottom_right_y'],
             b['content']) for b in res]


def vlines(bw, x0, x1, y0, y1):
    sub = bw[y0:y1, x0:x1]
    vm = cv2.morphologyEx(sub, cv2.MORPH_OPEN,
                          cv2.getStructuringElement(cv2.MORPH_RECT, (1, 25)))
    col = vm.sum(0) / 255.0
    xs = [i for i, v in enumerate(col) if v > (y1 - y0) * 0.55]
    merged = []
    for x in xs:
        if merged and x - merged[-1][-1] <= 12:
            merged[-1].append(x)
        else:
            merged.append([x])
    return [int(np.mean(g)) + x0 for g in merged]


def hlines(bw, x0, x1, y0, y1):
    sub = bw[y0:y1, x0:x1]
    hm = cv2.morphologyEx(sub, cv2.MORPH_OPEN,
                          cv2.getStructuringElement(cv2.MORPH_RECT, (30, 1)))
    row = hm.sum(1) / 255.0
    ys = [i for i, v in enumerate(row) if v > (x1 - x0) * 0.45]
    merged = []
    for y in ys:
        if merged and y - merged[-1][-1] <= 8:
            merged[-1].append(y)
        else:
            merged.append([y])
    return [int(np.mean(g)) + y0 for g in merged]


def build_grid(rows, x0, y0, x1, y1, cols, bands):
    grid = [['' for _ in cols[:-1]] for _ in bands[:-1]]
    for r in rows:
        cy = (r[1] + r[3]) / 2
        cx = (r[0] + r[2]) / 2
        if not (y0 <= cy <= y1 and x0 <= cx <= x1):
            continue
        ri = next((i for i in range(len(bands) - 1) if bands[i] <= cy < bands[i + 1]), None)
        ci = next((i for i in range(len(cols) - 1) if cols[i] <= cx < cols[i + 1]), None)
        if ri is None or ci is None:
            continue
        txt = r[4].strip()
        grid[ri][ci] = (grid[ri][ci] + ' ' + txt).strip() if grid[ri][ci] else txt
    return grid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pages', required=True)
    ap.add_argument('--rows', required=True, help='OCR 原始 json 目录（ocr3/），不是 dump_new/')
    ap.add_argument('--tables', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()

    tabs = json.load(open(a.tables, encoding='utf-8'))
    md, ok, back = [], 0, []

    for t in tabs:
        if 'bbox' not in t:
            back.append((t['cap'], '无 bbox')); continue
        pno = t['page']
        img = cv2.imread(os.path.join(a.pages, f'p{pno - 1:03d}.png'))
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        bw = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
                                   cv2.THRESH_BINARY_INV, 25, 8)
        x0, y0, x1, y1 = t['bbox']
        rows = [r for r in load_rows(a.rows, pno - 1)]
        cols = vlines(bw, x0, x1, y0, y1)
        if cols and cols[0] - x0 > 25:          # 表体外框/首列（行标签列）必须含进来
            cols = [x0] + cols
        if cols and x1 - cols[-1] > 25:
            cols = cols + [x1]
        if len(cols) < 3:
            back.append((t['cap'], f'竖线不足（{len(cols)} 条）')); continue
        hs = hlines(bw, x0, x1, y0, y1)
        inrows = [r for r in rows if y0 - 6 <= r[1] <= y1]
        if len(hs) >= 3:
            bands = hs
        else:                                  # 三线表 / 无内框线：按 OCR 行聚类分行
            bands = [y0 - 4]
            for r in sorted(inrows, key=lambda r: r[1]):
                if r[1] - bands[-1] > 26:
                    bands.append(r[1] - 4)
            bands.append(y1 + 4)
        if len(bands) - 1 > 16 or len(cols) - 1 > 12:
            back.append((t['cap'], f'规模过大 {len(bands)-1}行×{len(cols)-1}列')); continue
        grid = build_grid(inrows, x0, y0, x1, y1, cols, bands)
        grid = [r for r in grid if any(c for c in r)]
        if not grid or sum(1 for c in sum(grid, []) if c) < 4:
            back.append((t['cap'], '单元格几乎全空')); continue
        head = grid[0]
        body = grid[1:]
        lines = ['| ' + ' | '.join(c or ' ' for c in head) + ' |',
                 '|' + '|'.join(['---'] * len(head)) + '|']
        for r in body:
            lines.append('| ' + ' | '.join((c or ' ') for c in r) + ' |')
        md.append('\n'.join(lines) + f"\n\n@@CAP {t['cap']}（原表，原书第 {pno} 页）")
        ok += 1

    open(a.out, 'w', encoding='utf-8').write('\n\n'.join(md) + '\n')
    print(f'结构化成功 {ok} 张，退回影印 {len(back)} 张 → {a.out}')
    for cap, why in back:
        print(f'  退回: {cap[:34]} ← {why}')


if __name__ == '__main__':
    main()
