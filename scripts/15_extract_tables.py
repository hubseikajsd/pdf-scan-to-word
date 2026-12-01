#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""步骤15：表格影印提取（表头锚定 + 横线成组）。

铅印书的表格多为完整框线表：用横向长线（形态学开运算）找行分隔，
以"表N"标题行为锚，取其下方连续横线组为表体，整块裁成图片。

为什么先做"影印"而不是"结构化"：老书单元格里常夹注、跨行合并、上下标，
自动重建极易串行错位；影印表保真、可读、零错字，是第一步；结构化留待逐表核对。

用法:
  python3 15_extract_tables.py --pages W/pages3 --rows W/dump_new --out W/img4
输出: W/img4/tab{序号}.png + W/tables.md（@@IMG/@@CAP）
"""
import argparse, glob, json, os, re

import cv2
import numpy as np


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


def hlines(gray, page_w):
    bw = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
                               cv2.THRESH_BINARY_INV, 25, 8)
    raw = []
    for kw in (15, 26, 40):                 # 多尺度：细线、中线、粗线
        hm = cv2.morphologyEx(bw, cv2.MORPH_OPEN,
                              cv2.getStructuringElement(cv2.MORPH_RECT, (kw, 1)))
        cnts, _ = cv2.findContours(hm, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in cnts:
            x, y, w, h = cv2.boundingRect(c)
            if w > 120:
                raw.append((y, x, x + w))
    raw.sort()
    merged = []                             # 同一条线被断成多段 → 按 y 聚类合并
    for y, x0, x1 in raw:
        if merged and abs(y - merged[-1][0]) <= 9:
            merged[-1] = (merged[-1][0], min(merged[-1][1], x0), max(merged[-1][2], x1))
        else:
            merged.append((y, x0, x1))
    return [m for m in merged if m[2] - m[1] > page_w * 0.45]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pages', required=True)
    ap.add_argument('--rows', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--max-width', type=float, default=14.0)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    md, n, meta = [], 0, []
    for f in sorted(glob.glob(os.path.join(a.pages, 'p*.png'))):
        idx = int(re.search(r'p(\d+)\.png$', f).group(1))
        rows = load_rows(a.rows, idx)
        caps = sorted([r for r in rows if re.match(r'表\s?[0-9OoIl]', r[4])], key=lambda r: r[2])
        if not caps:
            continue
        img = cv2.imread(f)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        lines = hlines(gray, img.shape[1])
        for r in caps:
            below = [s for s in lines if s[0] > r[2] + r[3]]
            group = [below[0]]
            for s in below[1:]:
                if s[0] - group[-1][0] < 130:
                    group.append(s)
                else:
                    break
            if len(group) < 2:               # 三线表以外：退回"表体文本行包围盒"
                body = [x for x in rows if x[2] > r[2] + r[3] - 4]
                body.sort(key=lambda x: x[2])
                take = [body[0]] if body else []
                for x in body[1:]:
                    if x[2] - (take[-1][2] + take[-1][3]) < 58 and len(take) < 14:
                        take.append(x)
                    else:
                        break
                if len(take) < 2:
                    print(f'  p{idx+1} 「{r[4][:20]}」无法定位表体，跳过')
                    continue
                y0 = take[0][2] - 8
                y1 = max(t[2] + t[3] for t in take) + 8
                x0 = min(t[0] for t in take) - 8
                x1 = max(t[1] for t in take) + 8
                body_txt = [t[4] for t in take]
            else:
                y0 = group[0][0] - 8
                y1 = group[-1][0] + 10
                x0 = min(g[1] for g in group) - 8
                x1 = max(g[2] for g in group) + 8
                body_txt = [x[4] for x in rows if y0 - 12 <= x[2] <= y1]
            crop = img[max(0, y0):y1, max(0, x0):x1]
            n += 1
            fn = f'tab{n:02d}.png'
            cv2.imwrite(os.path.join(a.out, fn), crop)
            wcm = max(6.0, min(a.max_width, round((x1 - x0) * 2.54 / 300, 1)))
            md.append(f'@@IMG {os.path.basename(a.out)}/{fn} {wcm}\n\n@@CAP {r[4]}')
            meta.append({'page': idx + 1, 'cap': r[4], 'img': f'{os.path.basename(a.out)}/{fn}',
                         'width': wcm, 'body_rows': body_txt,
                         'bbox': [int(max(0, x0)), int(max(0, y0)), int(x1), int(y1)]})
            print(f'  p{idx+1} {fn} {crop.shape[1]}x{crop.shape[0]} ← {r[4][:26]}')
    root = os.path.abspath(os.path.join(a.out, '..'))
    open(os.path.join(root, 'tables.md'), 'w', encoding='utf-8').write('\n\n'.join(md) + '\n')
    json.dump(meta, open(os.path.join(root, 'tables.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print(f'提取表格 {n} 张')


if __name__ == '__main__':
    main()
