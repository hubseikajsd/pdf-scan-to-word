#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""步骤4：把校对好的 Markdown 全稿排成 Word。

约定（全稿.md）:
  # / ## / ###  -> Heading 1/2/3（自动进目录，H1 前分页）
  普通段落      -> 宋体 12pt（小四）、1.5 倍行距、首行缩进 2 字符
  含全角空格的行 -> 视为韵文/四言句，左缩进 0.75cm、不首行缩进（保持每行 4 句）
  行首【原文】【提要】… -> 该标记黑体加粗
  「编者谨识」「1999年7月16日」-> 右对齐落款

用法:
  python3 04_build_docx.py --src 全稿.md --out 书.docx [--toc pages.json] \
      --title 书名 --subtitle 第三版 --author 编者 --publisher 出版社

--toc pages.json 为 05_toc_calibrate.py 生成的「与 entries 顺序一致的页码数组」；
不给则不出目录（用于第一步测页码）。
"""
import argparse, json, os, re, sys
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement


def cn_font(run, name, size, bold=False):
    run.font.name = 'Times New Roman'
    run.font.size = Pt(size)
    run.bold = bold
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts'); rPr.append(rFonts)
    rFonts.set(qn('w:eastAsia'), name)



def _emit_table(doc, buf):
    """md 表格（| a | b |）→ 真 Word 表格。第二行 |---| 为分隔行。"""
    rows = []
    for r in buf:
        cells = [c.strip() for c in r.strip().strip('|').split('|')]
        rows.append(cells)
    if len(rows) >= 2 and all(set(c) <= set('-: ') for c in rows[1]):
        head, body = rows[0], rows[2:]
    else:
        head, body = None, rows
    ncol = max(len(r) for r in rows)
    tb = doc.add_table(rows=0, cols=ncol)
    tb.style = 'Table Grid'
    tb.alignment = WD_TABLE_ALIGNMENT.CENTER
    tb.autofit = True
    all_rows = ([head] if head else []) + body
    for r in all_rows:
        cells = tb.add_row().cells
        for i in range(ncol):
            txt = r[i] if i < len(r) else ''
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pf = p.paragraph_format
            pf.space_before = Pt(1); pf.space_after = Pt(1); pf.first_line_indent = Pt(0)
            cn_font(p.add_run(txt), '宋体', 9, bold=(head is not None and r is head))
    doc.add_paragraph().paragraph_format.space_after = Pt(2)

def collect_entries(lines, depth=3):
    e = []
    for line in lines:
        t = line.strip()
        if depth >= 3 and t.startswith('### '): e.append((3, t[4:].strip()))
        if depth >= 2 and t.startswith('## '): e.append((2, t[3:].strip()))
        if t.startswith('# '): e.append((1, t[2:].strip()))
    return e


def build(src, out, title, subtitle='', author='', publisher='',
          toc_pages=None, page_size=(21.0, 29.7), margins=(3.0, 3.0, 2.8, 2.5),
          base_dir=None, toc_depth=3):
    base_dir = base_dir or os.path.dirname(os.path.abspath(src))
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(page_size[0]), Cm(page_size[1])
    sec.left_margin = sec.right_margin = Cm(margins[0])
    sec.top_margin, sec.bottom_margin = Cm(margins[2]), Cm(margins[3])

    st = doc.styles['Normal']
    st.font.name = 'Times New Roman'; st.font.size = Pt(12)
    st.element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
    st.paragraph_format.line_spacing = 1.5
    st.paragraph_format.space_after = Pt(0)

    for name, size, align, before, after in (
            ('Heading 1', 22, WD_ALIGN_PARAGRAPH.CENTER, 0, 18),
            ('Heading 2', 16, WD_ALIGN_PARAGRAPH.CENTER, 12, 12),
            ('Heading 3', 14, WD_ALIGN_PARAGRAPH.LEFT, 12, 6),
            ('Heading 4', 12, WD_ALIGN_PARAGRAPH.LEFT, 8, 4)):
        s = doc.styles[name]
        s.font.name = 'Times New Roman'
        s.font.size = Pt(size); s.font.bold = True
        s.font.color.rgb = RGBColor(0, 0, 0)
        s.element.rPr.rFonts.set(qn('w:eastAsia'), '黑体')
        s.paragraph_format.alignment = align
        s.paragraph_format.space_before = Pt(before)
        s.paragraph_format.space_after = Pt(after)
        s.paragraph_format.line_spacing = 1.5
        s.paragraph_format.first_line_indent = Pt(0)
        s.paragraph_format.keep_with_next = True

    # 封面
    for _ in range(4):
        p = doc.add_paragraph(); cn_font(p.add_run(''), '宋体', 12)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cn_font(p.add_run(title), '黑体', 36, True)
    if subtitle:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(24)
        cn_font(p.add_run(subtitle), '黑体', 18)
    for _ in range(9):
        p = doc.add_paragraph(); cn_font(p.add_run(''), '宋体', 12)
    if author:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cn_font(p.add_run(author), '宋体', 14)
    for _ in range(6):
        p = doc.add_paragraph(); cn_font(p.add_run(''), '宋体', 12)
    if publisher:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cn_font(p.add_run(publisher), '宋体', 14)
    doc.add_page_break()

    lines = open(src, encoding='utf-8').read().split('\n')
    entries = collect_entries(lines, toc_depth)

    # 目录（静态，页码由 05 校准）
    if toc_pages:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(16)
        cn_font(p.add_run('目　　录'), '黑体', 22, True)
        for i, (lvl, text) in enumerate(entries):
            p = doc.add_paragraph()
            f = p.paragraph_format
            f.line_spacing = 1.35
            f.space_before = Pt(8 if lvl == 1 else 0)
            f.space_after = Pt(0)
            f.left_indent = Cm(0 if lvl < 3 else 0.75)
            f.first_line_indent = Pt(0)
            f.tab_stops.add_tab_stop(Cm(page_size[0] - margins[0] - margins[1]),
                                     WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
            size = 13 if lvl == 1 else (12 if lvl == 2 else 10.5)
            cn_font(p.add_run(text), '黑体' if lvl <= 2 else '宋体', size, lvl == 1)
            rp = p.add_run('\t' + str(toc_pages[i]))
            cn_font(rp, '宋体', size)
        doc.add_page_break()

    # 正文
    first_h1 = True
    _tbuf = []
    for line in lines:
        t = line.strip()
        if not t:
            continue
        if t.startswith('|'):
            _tbuf.append(t)
            continue
        if _tbuf:
            _emit_table(doc, _tbuf); _tbuf = []
        if t.startswith('@@IMG '):
            _rest = t[6:].strip()
            _path, _, _w = _rest.partition(' ')
            path = os.path.join(base_dir, _path)
            _width = Cm(float(_w)) if _w.strip() else Cm(12)
            p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(6); p.paragraph_format.space_after = Pt(4)
            p.add_run().add_picture(path, width=_width)
            continue
        if '![](' in t:
            import re as _re
            pat = _re.compile(r'!\[\]\(([^)]+)\)')
            rest = pat.sub('', t).strip()
            p = doc.add_paragraph()
            f = p.paragraph_format
            if not rest:
                f.line_spacing = 1.5
                f.alignment = WD_ALIGN_PARAGRAPH.CENTER
                f.space_before = Pt(6); f.space_after = Pt(4)
                p.add_run().add_picture(os.path.join(base_dir, pat.findall(t)[0]), width=Cm(12))
            else:
                f.line_spacing = 1.5
                f.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                f.first_line_indent = Pt(24)
                segs = pat.split(t)
                for k, sg in enumerate(segs):
                    if k % 2 == 1:
                        p.add_run().add_picture(os.path.join(base_dir, sg), height=Pt(11.5))
                    elif sg:
                        cn_font(p.add_run(sg), '宋体', 12)
            continue

        if t.startswith('@@SUB '):
            p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            f = p.paragraph_format
            f.space_before = Pt(6); f.space_after = Pt(10); f.first_line_indent = Pt(0)
            f.line_spacing = 1.3; f.keep_with_next = True
            cn_font(p.add_run(t[6:].strip()), '黑体', 16); continue
        if t.startswith('@@CAP '):
            p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            f = p.paragraph_format
            f.space_before = Pt(2); f.space_after = Pt(8); f.first_line_indent = Pt(0)
            f.line_spacing = 1.2
            r = p.add_run(t[6:].strip()); cn_font(r, '宋体', 10.5)
            r.font.color.rgb = RGBColor(0x55, 0x55, 0x55); continue
        if t.startswith('@@CENTER '):
            p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            f = p.paragraph_format
            f.first_line_indent = Pt(0); f.left_indent = Cm(0.6); f.right_indent = Cm(0.6)
            f.line_spacing = 1.5
            cn_font(p.add_run(t[8:].strip()), '宋体', 12); continue
        if t.startswith('□ '):
            p = doc.add_paragraph()
            f = p.paragraph_format
            f.first_line_indent = Pt(0); f.left_indent = Cm(0.9); f.line_spacing = 1.5
            f.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            cn_font(p.add_run(t), '宋体', 12); continue
        if t.startswith('#### '):
            doc.add_heading(t[5:].strip(), level=4); continue
        if t.startswith('### '):
            doc.add_heading(t[4:].strip(), level=3); continue
        if t.startswith('## '):
            doc.add_heading(t[3:].strip(), level=2); continue
        if t.startswith('# '):
            if not first_h1:
                doc.add_page_break()
            h = doc.add_heading(t[2:].strip(), level=1)
            if re.match(r'^(上篇|中篇|下篇|附录[一二三四]?)', t[2:].strip()):
                h.paragraph_format.space_before = Cm(7)
            first_h1 = False; continue

        p = doc.add_paragraph()
        f = p.paragraph_format
        f.line_spacing = 1.5
        f.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        if t == '编者谨识' or re.match(r'^\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日$', t):
            f.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            f.first_line_indent = Pt(0)
            cn_font(p.add_run(t), '宋体', 12)
            continue
        if '\u3000' in t and '。' not in t:
            f.first_line_indent = Pt(0)
            f.line_spacing = 1.45
            f.left_indent = Cm(0.75)
        else:
            f.first_line_indent = Pt(24)
        m = re.match(r'^(【[^】]{1,6}】)', t)
        if m:
            cn_font(p.add_run(m.group(1)), '黑体', 12, True)
            if t[m.end():]:
                cn_font(p.add_run(t[m.end():]), '宋体', 12)
        else:
            cn_font(p.add_run(t), '宋体', 12)

    if _tbuf:
        _emit_table(doc, _tbuf)

    # 页脚页码
    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = fp.add_run(); e1 = OxmlElement('w:fldChar'); e1.set(qn('w:fldCharType'), 'begin'); r._element.append(e1)
    r2 = fp.add_run(); it = OxmlElement('w:instrText'); it.set(qn('xml:space'), 'preserve'); it.text = 'PAGE'; r2._element.append(it)
    r3 = fp.add_run(); e2 = OxmlElement('w:fldChar'); e2.set(qn('w:fldCharType'), 'end'); r3._element.append(e2)
    for rr in (r, r2, r3):
        cn_font(rr, '宋体', 10.5)

    doc.save(out)
    return len(entries)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--title', required=True)
    ap.add_argument('--subtitle', default='')
    ap.add_argument('--author', default='')
    ap.add_argument('--publisher', default='')
    ap.add_argument('--toc', default=None)
    ap.add_argument('--base-dir', default=None)
    ap.add_argument('--toc-depth', type=int, default=3)
    a = ap.parse_args()
    tp = json.load(open(a.toc, encoding='utf-8')) if a.toc else None
    n = build(a.src, a.out, a.title, a.subtitle, a.author, a.publisher, tp,
              base_dir=a.base_dir, toc_depth=a.toc_depth)
    print('saved', a.out, 'entries', n, 'toc' if tp else 'no-toc')
