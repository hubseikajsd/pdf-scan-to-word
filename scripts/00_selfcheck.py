#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""步骤0：工作流自检。换机器、接手、或改完脚本后先跑这个。

检查四件事：脚本是否齐全、能否编译、外部依赖是否可用、规则模块是否可加载。
用法: python3 00_selfcheck.py
"""
import os
import importlib.util, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = sorted(os.listdir(os.path.dirname(os.path.abspath(__file__))))
SCRIPTS = [x for x in SCRIPTS if x.endswith(('.py', '.sh')) and x != '00_selfcheck.py']
EXES = ['mediakit-cli', 'soffice']
MODS = ['pymupdf', 'docx', 'PIL']
ok = True


def line(tag, msg):
    print(f'[{tag}] {msg}')


for f in SCRIPTS:
    p = os.path.join(HERE, f)
    if not os.path.exists(p):
        line('缺失', f); ok = False
    elif f.endswith('.py'):
        r = subprocess.run([sys.executable, '-c', f'import ast;ast.parse(open(r"{p}",encoding="utf-8").read())'],
                           capture_output=True)
        if r.returncode:
            line('语法错', f'{f}: {r.stderr.decode().strip().splitlines()[-1]}'); ok = False
line('OK', f'脚本 {len(SCRIPTS)} 个')

for e in EXES:
    line('OK' if shutil.which(e) else '缺失', e)
    ok = ok and bool(shutil.which(e))

for m in MODS:
    try:
        __import__(m); line('OK', m)
    except Exception as ex:
        line('缺失', f'{m} ({ex})'); ok = False

sys.path.insert(0, HERE)
spec = importlib.util.spec_from_file_location('fix_rules', os.path.join(HERE, 'fix_rules.py'))
fr = importlib.util.module_from_spec(spec); spec.loader.exec_module(fr)
line('OK', f'fix_rules 规则 {len(fr.all_rules())} 条')
line('结论', 'PASS' if ok else 'FAIL — 按上面缺失项补齐后再跑')
sys.exit(0 if ok else 1)
