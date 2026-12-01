#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""步骤18：版面修整（在 08 之后、10 之前跑）。

解决三类 OCR 版面残留：
  1. 图注/表题被 07 拼进正文段落 → 断成独立段（14 才锚得住，图才不会错位）
  2. 书眉章名残留（"第六章 脉象示意图和实测图"整句混入正文）→ 删
  3. OCR 拉丁噪声（FUeSSMCM / MNNA / AUAAB）与孤立单字符行 → 删

用法:
  python3 18_fix_layout.py --src fixed --out fixed2
"""
import argparse, glob, os, re, sys

CHAP_NAME = re.compile(r'^第[一二三四五六七八九十]{1,3}章[\u4e00-\u9fff、]{2,14}$')
FIG_CAP = re.compile(r'(图\s?\d+\s?[-\u2010-\u2015]\s?\d+\s?[-\u2010-\u2015]\s?\d+[a-zA-Z]?)')
TAB_CAP = re.compile(r'(表\s?\d+\s?[-\u2010-\u2015]\s?\d+\s?[-\u2010-\u2015]\s?\d+)')
LATIN_NOISE = re.compile(r'[A-Z]{3,}[a-z]{0,2}')


def split_caption(text, pattern):
    """把段中嵌的图注/表题逐个切成独立行，跳过"（图 6-3-1）"这种正文引用。"""
    hits = []
    for m in pattern.finditer(text):
        s = m.start()
        prev = text[s - 1] if s > 0 else ''
        if prev in '（(《':          # 正文括注引用，不动
            continue
        hits.append(s)
    if not hits:
        return text
    parts, pos = [], 0
    for i, s in enumerate(hits):
        if s > pos:
            head = text[pos:s].strip()
            if head:
                parts.append(head)
        nxt = hits[i + 1] if i + 1 < len(hits) else len(text)
        seg = text[s:nxt]
        cut = len(seg)
        for j, ch in enumerate(seg):
            if ch in '。' and j > 4:
                cut = j + 1
                break
        parts.append(seg[:cut].strip())
        pos = s + cut
    tail = text[pos:].strip()
    if tail:
        parts.append(tail)
    return "\n\n".join(parts)


def fix(text, chaps=()):
    text = LATIN_NOISE.sub('', text)
    lines = text.split('\n')
    for i, ln in enumerate(lines):
        if ln.lstrip().startswith('#'):   # 标题行不动，否则会把自己删空
            continue
        for c in chaps:                   # 章名书眉碎片（常带逗号混进图注）
            ln = re.sub(r'第[一二三四五六七八九十]{1,3}章\s*[，、]?\s*' + re.escape(c), '', ln)
        lines[i] = ln
    text = '\n'.join(lines)
    text = re.sub(r'\n[^\u4e00-\u9fff]{0,3}\n', '\n', text)
    blocks = [b.strip() for b in re.split(r'\n{2,}', text) if b.strip()]
    out = []
    for b in blocks:
        if b.startswith('#') or len(b) <= 3:
            out.append(b)
            continue
        if CHAP_NAME.match(b):        # 书眉整句残留
            continue
        if FIG_CAP.search(b) and b.count('。') <= 1 and len(b) > 8:
            out.append(split_caption(b, FIG_CAP))
            continue
        if TAB_CAP.search(b) and len(b) > 8:
            out.append(split_caption(b, TAB_CAP))
            continue
        out.append(b)
    dedup = []
    for b in out:                      # 相邻重复段去重（书眉拼进图注会造成整段重复）
        if dedup and dedup[-1] == b:
            continue
        dedup.append(b)
    return "\n\n".join(dedup) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    n = 0
    files = sorted(glob.glob(os.path.join(a.src, '*.md')))
    chaps = []
    for f in files:
        for line in open(f, encoding='utf-8'):
            if line.startswith('# '):
                chaps.append(re.sub(r'^第[一二三四五六七八九十]{1,3}章\s*', '', line[2:].strip()))
    chaps = [c for c in chaps if c]
    for f in files:
        t = open(f, encoding='utf-8').read()
        nt = fix(t, chaps)
        if nt != t: n += 1
        open(os.path.join(a.out, os.path.basename(f)), 'w', encoding='utf-8').write(nt)
    print(f'修整 {n} 页 → {a.out}')


if __name__ == '__main__':
    main()
