#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""步骤14：把提取好的图插回全稿 md（@@IMG 指令流）。

正文图：靠图注行的文本在图注处前插 @@IMG，原位不动（图注仍由 04 按 @@CAP 排版）。
彩图版：原书书末集中图版，按页序整体追加为"附录"，每页一个 @@SUB 小标题。

未能在全稿中定位的图，统一收进附录末尾的"未定位"小节，不丢图。

用法:
  python3 14_insert_figures.py --md W/全稿_new.md --textfigs W/figures_text.md \
      --plates W/figures.md --out W/全稿_fig.md
"""
import argparse, json, os, re


def roman(n):
    m = [(10, 'X'), (9, 'IX'), (5, 'V'), (4, 'IV'), (1, 'I')]
    out = ''
    for v, sym in m:
        while n >= v:
            out += sym; n -= v
    return out


def norm(s):
    return re.sub(r'[\s，,．.、。：:；;（）()“”"\'·]', '', s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--md', required=True)
    ap.add_argument('--textfigs', required=True)
    ap.add_argument('--plates', required=True)
    ap.add_argument('--tables', default='', help='15 产出的 tables.json（影印表替换表体行）')
    ap.add_argument('--tables-grid', default='', help='17 产出的 tables_grid.md（真表格优先）')
    ap.add_argument('--drop-plate-text', action='store_true',
                    help='删掉正文里被 OCR 成段落的书末彩图版图注（附录会重新给出全部图）')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()

    lines = open(a.md, encoding='utf-8').read().split('\n')
    if a.drop_plate_text:                       # 彩图版页的文字只作 OCR 残留，正文里全删
        _cut = next((i for i, l in enumerate(lines)
                     if l.startswith('彩图版') and i > len(lines) * 0.6), None)
        if _cut is not None:
            lines = lines[:_cut]
    feats, img = [], None
    for l in open(a.textfigs, encoding='utf-8'):
        l = l.strip()
        if l.startswith('@@IMG '):
            img = l
        elif l.startswith('@@CAP ') and img:
            feats.append((img, l[6:]))
            img = None

    nl = [norm(l) for l in lines]
    out, placed, unmatched = [], 0, []
    pending = {}
    for img, cap in feats:
        key = norm(cap)[:12]
        idx = next((i for i, l in enumerate(nl) if key and key in l), None)
        if idx is None:
            unmatched.append((img, cap))
        else:
            pending.setdefault(idx, []).append(img)

    # 结构化表格（17）：能落成真表格的优先
    grid_txt, grid_map = [], {}
    if a.tables_grid and os.path.exists(a.tables_grid):
        gl, cap = [], ''
        for line in open(a.tables_grid, encoding='utf-8'):
            t = line.rstrip('\n')
            if t.strip().startswith('|'):
                gl.append(t.strip())
            elif t.startswith('@@CAP '):
                cap = t[6:].strip()
                _m = re.match(r'表\s?(\d{1,2})', cap)
                if gl and _m:
                    grid_map[_m.group(1)] = (gl, cap)
                    grid_txt.append(gl)
                gl, cap = [], ''
            elif not t.strip():
                if gl and cap:
                    pass
        if gl and cap:
            _m = re.match(r'表\s?(\d{1,2})', cap)
            if _m:
                grid_map.setdefault(_m.group(1), (gl, cap))

    # 表格：标题行后插影印图，并删掉被拆成段落的表体行
    tabs = json.load(open(a.tables, encoding='utf-8')) if a.tables else []
    tab_at, tab_del = {}, set()
    for t in tabs:
        key = norm(t['cap'])[:12]
        idx = next((i for i, l in enumerate(nl) if key and key in l), None)
        if idx is None:                          # 表号兜底：标题被规则改写时按"表N"认
            _m = re.match(r'表\s?(\d{1,2})', t['cap'])
            if _m:
                pat = re.compile(rf'^表\s?{_m.group(1)}(?!\d)')
                idx = next((i for i, l in enumerate(nl) if pat.match(l)), None)
            if idx is None:                       # 最后兜底：用表体首行反查位置
                for br in t.get('body_rows', [])[:2]:
                    bk = norm(br)[:8]
                    if len(bk) < 4:
                        continue
                    idx = next((i for i, l in enumerate(nl) if bk in l), None)
                    if idx is not None:
                        break
        if idx is None:
            continue
        tab_at.setdefault(idx, []).append(t)
        for br in t.get('body_rows', []):
            bk = norm(br)[:10]
            for j in range(idx + 1, min(len(lines), idx + 40)):
                if bk and bk in nl[j]:
                    tab_del.add(j)
                    break

    for i, l in enumerate(lines):
        for img in pending.get(i, []):
            out.append(img)
            out.append('')
            placed += 1
        out.append(l)
        if i in tab_at:
            for t in tab_at[i]:
                out.append('')
                out.append(f"@@IMG {t['img']} {t['width']}")
                out.append(f"@@CAP {t['cap']}（原表影印，原书第 {t['page']} 页）")
    out = [l for j, l in enumerate(out) if j not in tab_del] if not tab_del else out
    # 上面按原始行号删不掉插入行，改用标记法
    if tab_at or tab_del:
        def numratio(s):
            c = [ch for ch in s if not ch.isspace()]
            return sum(ch.isdigit() or ch in '~～—－-.,;:%×' for ch in c) / max(1, len(c))
        out = []
        for i, l in enumerate(lines):
            for img in pending.get(i, []):
                out.append(img); out.append('')
            if i in tab_del:
                continue
            if i in tab_at:                       # 表标题行本身由 @@CAP 承担，避免重复
                for t in tab_at[i]:
                    _m = re.match(r'表\s?(\d{1,2})', t['cap'])
                    g = grid_map.get(_m.group(1)) if _m else None
                    if g:
                        out.append('')
                        out.extend(g[0])
                        out.append('')
                        out.append('@@CAP ' + g[1])
                    else:
                        out.append(f"@@IMG {t['img']} {t['width']}")
                        out.append(f"@@CAP {t['cap']}（原表影印，原书第 {t['page']} 页）")
                    out.append('')
                # 紧随其后的数字行（表体被 OCR 拆出的碎行）
                for j in range(i + 1, min(len(lines), i + 5)):
                    if len(lines[j].strip()) > 8 and numratio(lines[j]) > 0.45:
                        tab_del.add(j)
                continue
            out.append(l)

    body = '\n'.join(out).rstrip() + '\n'

    # 附录：彩图版
    plate_blocks = [b for b in open(a.plates, encoding='utf-8').read().split('\n\n') if b.strip()]
    app = ['', '# 彩图版', '',
           '（原书书末集中排印，位置与顺序同原书；图注保留原样，不作改写。）', '']
    plate_no = 0
    for b in plate_blocks:
        for l in b.split('\n'):
            if l.startswith('@@PGTITLE '):
                plate_no += 1                        # 页眉编号 OCR 不可靠，按页序重排罗马数字
                _pg = re.search(r'原书第\s*(\d+)\s*页', l)
                tag = f'彩图版 {roman(plate_no)}' + (f'（原书第 {_pg.group(1)} 页）' if _pg else '')
                app.append('# ' + tag)          # 每版独立起页，目录里可直接查页码对照原书
                app.append('')
            elif l.startswith('@@IMG '):
                app.append(l)
                app.append('')
            elif l.startswith('@@CAP '):
                app.append(l)
                app.append('')
        app.append('')
    if unmatched:
        app += ['@@SUB 正文插图补录（原稿中未定位到图注位置）', '']
        for img, cap in unmatched:
            app += [img, '', '@@CAP ' + cap, '']

    final = body + '\n'.join(app)
    open(a.out, 'w', encoding='utf-8').write(final)
    print(f'正文图插入 {placed}/{len(feats)}，未定位 {len(unmatched)}；'
          f'彩图版 {sum(1 for l in app if l.startswith("@@IMG "))} 张 → {a.out}')
    for img, cap in unmatched:
        print('  未定位:', cap[:40])


if __name__ == '__main__':
    main()
