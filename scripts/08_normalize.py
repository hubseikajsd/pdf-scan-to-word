#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""步骤8：把草稿按规则表纠错，输出可交付前的 md（按页切分，便于分批核图）。

用法:
  python3 08_normalize.py --src W/draft --out W/fixed          # 目录批量
  python3 08_normalize.py --src W/draft/content.md --out W/fixed/content.md
  python3 08_normalize.py --src W/draft --out W/fixed --extra my_rules.py

--extra 是一个 py 文件，内含 `EXTRA = [(错, 对), ...]`，用于本书专属的临时规则；
通用规则只在 fix_rules.py 里维护一份（不要复制到别处）。

输出末尾报告：改动行数、仍含可疑字符（竖线/拉丁字母混排/连续标点）的行数与页码，
这些行就是要回头对着 pages3/pNNN.png 核对的清单。
"""
import argparse, glob, importlib.util, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fix_rules  # noqa: E402

SUSPECT = re.compile(r'[丨|]|[a-zA-Z]{1,3}[\u4e00-\u9fff]|[\u4e00-\u9fff][a-zA-Z]{1,3}|！！|，，|。。')


def load_extra(path):
    if not path:
        return None
    spec = importlib.util.spec_from_file_location('extra_rules', path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return getattr(m, 'EXTRA', None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True, help='draft 目录或单个 md')
    ap.add_argument('--out', required=True, help='输出目录或单个 md 路径')
    ap.add_argument('--extra', default=None, help='本书专属规则 py（含 EXTRA 列表）')
    a = ap.parse_args()

    rules = fix_rules.all_rules(load_extra(a.extra))
    files = ([a.src] if os.path.isfile(a.src)
             else sorted(glob.glob(os.path.join(a.src, 'p*.md'))))
    out_is_file = a.out.lower().endswith('.md')
    if not out_is_file:
        os.makedirs(a.out, exist_ok=True)

    total_changed = 0
    suspects = []
    n_files = 0
    for f in files:
        txt, changed = fix_rules.fix_markdown(f, rules)
        total_changed += changed
        n_files += 1
        dst = a.out if out_is_file else os.path.join(a.out, os.path.basename(f))
        open(dst, 'w', encoding='utf-8').write(txt)
        page = re.search(r'p(\d{3})\.md', os.path.basename(f))
        for l in txt.split('\n'):
            if l.strip() and not l.startswith('#') and SUSPECT.search(l):
                suspects.append((page.group(1) if page else '?', l.strip()[:38]))

    print(f'处理 {n_files} 个文件，改动行 {total_changed}，可疑行 {len(suspects)}')
    if suspects:
        bad_pages = sorted({p for p, _ in suspects}, key=lambda x: (len(x), x))
        print('可疑页：', ' '.join(bad_pages[:40]), '...' if len(bad_pages) > 40 else '')
        print('（逐个对着 pages3/pNNN.png 核对这些行；规则改不动的，按上下文或原图人工定夺）')


if __name__ == '__main__':
    main()
