#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""步骤3：把 OCR 的散块按坐标重建为「行」。

用法: python3 03_rows.py <json目录> <输出文本目录>
输出每行: [x0,x1,y行中心,h高度,c置信度] 文本
y 用于「回到原图裁剪核对某一行」，别丢；旧格式（无 y）仍能被 07 解析。
x0 用于后续判断「段首缩进 vs 续行」「是否居中标题」，是最重要的版式信号。
"""
import glob, json, os, statistics, sys


def rows_from(jsonp):
    d = json.load(open(jsonp, encoding='utf-8')).get('ocr_result', [])
    items = []
    for b in d:
        t = b['content'].strip()
        if not t:
            continue
        x0, x1 = b['top_left_x'], b['bottom_right_x']
        y0, y1 = b['top_left_y'], b['bottom_right_y']
        items.append(dict(t=t, x0=x0, x1=x1, y0=y0, y1=y1, h=y1 - y0,
                          conf=b.get('confidence', 0)))
    items.sort(key=lambda i: (i['y0'] + i['y1']) / 2)
    rows = []
    for it in items:
        cy = (it['y0'] + it['y1']) / 2
        for r in rows:
            if abs(r['cy'] - cy) < 0.55 * max(it['h'], 1) and abs(r['cy'] - cy) < 45:
                r['items'].append(it)
                r['cy'] = statistics.mean([(i['y0'] + i['y1']) / 2 for i in r['items']])
                break
        else:
            rows.append(dict(cy=cy, items=[it]))
    out = []
    for r in rows:
        r['items'].sort(key=lambda i: i['x0'])
        out.append(dict(t=''.join(i['t'] for i in r['items']),
                        x0=min(i['x0'] for i in r['items']),
                        x1=max(i['x1'] for i in r['items']),
                        cy=r['cy'], h=max(i['h'] for i in r['items']),
                        conf=min(i['conf'] for i in r['items']),
                        n=len(r['items'])))
    return sorted(out, key=lambda o: o['cy'])


if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]
    os.makedirs(dst, exist_ok=True)
    for p in sorted(glob.glob(os.path.join(src, '*.json'))):
        name = os.path.basename(p)[:-5]
        with open(os.path.join(dst, name + '.txt'), 'w', encoding='utf-8') as f:
            for r in rows_from(p):
                f.write(f"[{int(r['x0'])},{int(r['x1'])},y{int(r['cy'])},h{int(r['h'])},"
                        f"c{r['conf']:.2f}] {r['t']}\n")
    print('done ->', dst)
