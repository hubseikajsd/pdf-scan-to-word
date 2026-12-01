#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""步骤16：golden 回归样本——改完 fix_rules.py 后确认"没有改坏"。

为什么需要：规则是 287 条的叠罗汉，改一条修 A 处常连带坏 B 处；只靠人工抽检
看不见回归。固定 5 页覆盖四类风险面：正文页、图注页、表格页、疑难点页×2。

用法:
  python3 16_regression.py --golden W/golden --fixed W/fixed_new --pages "10,70,196,159,108"
  python3 16_regression.py ... --update      # 人工确认新结果更好后，把当前结果立为新基线

退出码：无差异 0；有差异 1（可挂到 CI / pre-commit）。
"""
import argparse, difflib, os, sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--golden', required=True)
    ap.add_argument('--fixed', required=True, help='当前规则输出目录（08_normalize 产物）')
    ap.add_argument('--pages', default='10,70,196,159,108')
    ap.add_argument('--update', action='store_true')
    a = ap.parse_args()
    os.makedirs(a.golden, exist_ok=True)

    bad = 0
    for pg in [p.strip() for p in a.pages.split(',') if p.strip()]:
        fn = f'p{int(pg):03d}.md'
        g, c = os.path.join(a.golden, fn), os.path.join(a.fixed, fn)
        if not os.path.exists(c):
            print(f'✗ 缺当前结果 {c}'); bad += 1; continue
        if a.update or not os.path.exists(g):
            open(g, 'w', encoding='utf-8').write(open(c, encoding='utf-8').read())
            print(f'✓ 基线更新 {fn}')
            continue
        old = open(g, encoding='utf-8').read().split('\n')
        new = open(c, encoding='utf-8').read().split('\n')
        diff = [l for l in difflib.unified_diff(old, new, 'golden', 'current', lineterm='', n=0)
                if l.startswith(('+', '-')) and not l.startswith(('+++', '---'))]
        if diff:
            bad += 1
            print(f'✗ {fn} 变动 {len(diff)} 行')
            for l in diff[:8]:
                print('   ' + l[:110])
        else:
            print(f'✓ {fn} 一致')
    print('回归' + ('通过' if not bad else f'失败：{bad} 页有变动'))
    sys.exit(0 if not bad else 1)


if __name__ == '__main__':
    main()
