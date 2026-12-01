#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""步骤1：PDF 侦查 + 渲染。

子命令:
  render  <pdf> <workdir>            整页渲染 pages/pNNN.png（默认 300dpi），并报告文本层情况
  crop    <pdf> <workdir> [--dpi 400] 依据 ocr0/ 的坐标去掉左右竖排书眉，渲染到 pages3/

裁切策略（书本扫描件常见：左右各有一条竖排书名/丛书名书眉）:
  left  = 该页最左正文块的 x0 × 0.93（前 --skip 页不裁）
  right = left + --body-width-pt（默认 281.5pt，即正文版心宽）
裁切过窄会截断行尾字，过宽会带进书眉；发现行尾缺字时，把该页改用 pages/ 未裁切图重跑 OCR。
"""
import argparse, json, os, sys

import pymupdf


def cmd_render(pdf, workdir, dpi):
    doc = pymupdf.open(pdf)
    print('页数', doc.page_count, '页面尺寸(pt)', doc[0].rect)
    print('文本层字符数', sum(len(pg.get_text().strip()) for pg in doc),
          '（≈0 表示纯扫描件，必须走 OCR）')
    os.makedirs(os.path.join(workdir, 'pages'), exist_ok=True)
    for i in range(doc.page_count):
        out = os.path.join(workdir, 'pages', f'p{i:03d}.png')
        if not os.path.exists(out):
            doc[i].get_pixmap(dpi=dpi).save(out)
    print('已输出', os.path.join(workdir, 'pages'))


def minx(jsonp, min_w=70):
    d = json.load(open(jsonp, encoding='utf-8')).get('ocr_result', [])
    xs = [b['top_left_x'] for b in d
          if (b['bottom_right_x'] - b['top_left_x']) > min_w and b['content'].strip()]
    return min(xs) if xs else 300


def cmd_crop(pdf, workdir, dpi, body_w, skip, src_dpi):
    doc = pymupdf.open(pdf)
    os.makedirs(os.path.join(workdir, 'pages3'), exist_ok=True)
    for i in range(doc.page_count):
        jp = os.path.join(workdir, 'ocr0', f'p{i:03d}.json')
        left_px = 0 if (i < skip or not os.path.exists(jp)) else minx(jp) * 0.93
        left = left_px * 72 / src_dpi
        r = doc[i].rect
        right = min(r.width, left + body_w)
        clip = pymupdf.Rect(left, 0, right, r.height * 0.97)
        doc[i].get_pixmap(dpi=dpi, clip=clip).save(
            os.path.join(workdir, 'pages3', f'p{i:03d}.png'))
    print('已输出', os.path.join(workdir, 'pages3'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['render', 'crop'])
    ap.add_argument('pdf'); ap.add_argument('workdir')
    ap.add_argument('--dpi', type=int, default=None)
    ap.add_argument('--body-width-pt', type=float, default=281.5, help='正文版心宽度(pt)')
    ap.add_argument('--skip', type=int, default=4, help='前 N 页不裁切（封面/前言/目录）')
    ap.add_argument('--src-dpi', type=int, default=300, help='ocr0 用的整页渲染 dpi')
    a = ap.parse_args()
    if a.cmd == 'render':
        cmd_render(a.pdf, a.workdir, a.dpi or 300)
    else:
        cmd_crop(a.pdf, a.workdir, a.dpi or 400, a.body_width_pt, a.skip, a.src_dpi)


if __name__ == '__main__':
    main()
