#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""步骤13：正文黑白示意图提取（图注锚定法）。

适用：线条示意图、装置图、显微照片等散落在正文页里的图。
思路：以"图N …"这条图注行为锚，向上搜最近的图像连通域，命中即裁。

为什么不用"纯空白区检测"：铅印正文里图与文字大面积混杂，靠面积阈值会把
整段排版切碎；而图注是稳定、可靠、可 OCR 的锚点。

用法:
  python3 13_extract_textfigures.py --pages W/pages3 --rows W/dump_new --out W/img3
输出: W/img3/fig{图号}.png + W/figures_text.md（@@IMG/@@CAP 流）
"""
import argparse, glob, os, re

import cv2
import numpy as np

CAPN = re.compile(r'图\s?([0-9OoIl]{1,3})[^\d]{0,6}')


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


def candidates(img):
    h, w = img.shape[:2]
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    mask = (((g < 175) | ((hsv[:, :, 1] > 35) & (hsv[:, :, 2] > 55))).astype(np.uint8)) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8), iterations=2)
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    out = []
    for c in cnts:
        x, y, bw, bh = cv2.boundingRect(c)
        if bw < 150 or bh < 80 or bw * bh < 30000:
            continue
        out.append([x - 5, y - 5, x + bw + 5, y + bh + 5])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pages', required=True)
    ap.add_argument('--rows', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--max-width', type=float, default=9.5)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    md, got, miss = [], 0, []
    prev_img, prev_boxes = None, []
    for f in sorted(glob.glob(os.path.join(a.pages, 'p*.png'))):
        idx = int(re.search(r'p(\d+)\.png$', f).group(1))
        rows = load_rows(a.rows, idx)
        caps = sorted([r for r in rows if re.match(r'图\s?[0-9OoIl]', r[4])], key=lambda r: r[2])
        if not caps:
            continue
        img = cv2.imread(f)
        boxes = candidates(img)
        used = set()
        for r in caps:
            nums = CAPN.findall(r[4])
            num = nums[0] if nums else '?'
            pick = None
            for b in boxes:                              # 优先：图在图注正上方
                if id(b) in used:
                    continue
                gap = r[2] - b[3]
                if 0 <= gap < 580 and (pick is None or gap < pick[0]):
                    pick = (gap, b)
            if pick is None:                             # 其次：图在图注下方
                for b in boxes:
                    if id(b) in used or b[1] - r[2] > 120 or b[3] <= r[2]:
                        continue
                    if pick is None:
                        pick = (0, b)
            if pick is None and prev_img is not None:      # 跨页图：图在上一页底部
                hh = prev_img.shape[0]
                for b in prev_boxes:
                    if (b[1] + b[3]) / 2 > hh * 0.45 and b[3] - b[1] > 150:
                        if pick is None or b[3] - b[1] > (pick[1][3] - pick[1][1]):
                            pick = (0, b)
                if pick is not None:
                    crop = prev_img[max(0, pick[1][1]):pick[1][3], max(0, pick[1][0]):pick[1][2]]
                    fn = f'fig{int(num):03d}.png'
                    cv2.imwrite(os.path.join(a.out, fn), crop)
                    wcm = max(4.5, min(a.max_width, round((pick[1][2] - pick[1][0]) * 2.54 / 300, 1)))
                    md.append(f'@@IMG {os.path.basename(a.out)}/{fn} {wcm}\n\n@@CAP {r[4]}')
                    got += 1
                    continue
            if pick is None:
                miss.append((idx + 1, num, r[4][:30]))
                continue
            used.add(id(pick[1]))
            b = pick[1]
            crop = img[max(0, b[1]):b[3], max(0, b[0]):b[2]]
            fn = f'fig{int(num):03d}.png' if num.isdigit() else f'p{idx:03d}_{num}.png'
            cv2.imwrite(os.path.join(a.out, fn), crop)
            wcm = max(4.5, min(a.max_width, round((b[2] - b[0]) * 2.54 / 300, 1)))
            md.append(f'@@IMG {os.path.basename(a.out)}/{fn} {wcm}\n\n@@CAP {r[4]}')
            got += 1
        prev_img, prev_boxes = img, boxes
    open(os.path.join(os.path.abspath(os.path.join(a.out, '..')), 'figures_text.md'),
         'w', encoding='utf-8').write('\n\n'.join(md) + '\n')
    print(f'正文图命中 {got}，未命中 {len(miss)}')
    for m in miss[:10]:
        print('  缺:', m)


if __name__ == '__main__':
    main()
