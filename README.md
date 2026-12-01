# pdf-scan-to-word

把扫描版中文书籍（PDF 影印件 / 图片 / 无文字层签到 EPUB）转成**图文表齐全**的 Word 成品的中文工作流。

在六本书上实测跑通：脉学三类（《濒湖脉学白话解》《临证脉学十六讲》《中医脉诊知识》）、舌诊两类（《图解舌诊》《舌诊研究》第 2 版，309 页 / 105 图 / 17 表）、《中医诊断学》EPUB 教材。

## 设计原则

- **SKILL.md 是唯一一份 SOP 母文档**，流程、分支判定、坑表都只写在这里。
- **`scripts/fix_rules.py` 是纠错规则的唯一真相源**，287+ 条规则按字族生成，改规则只改这一处。
- 脚本按序号命名，01→18 就是执行顺序，每一步产物落盘可复查、可回退。

## 目录

```
SKILL.md              总流程（分支 A 扫描件 / B 有文字层 / C 图片 / D EPUB，§1E 图版与表格）
scripts/00-18         按序执行；00 是换机器自检，16 是 golden 回归
scripts/fix_rules.py  纠错规则唯一来源
references/           OCR 常见错字对照表（给人读，改规则请改代码）
```

## 环境

Linux/macOS，Python 3.10+。依赖：

```bash
pip install pymupdf python-docx Pillow numpy opencv-python scipy beautifulsoup4 lxml
# 目录页码校准需要 LibreOffice（soffice 命令）
```

OCR 依赖本机的 `mediakit-cli`（`mediakit-cli image image-ocr`），不依赖本地 tesseract，也无需在脚本里填 endpoint 或密钥。换 OCR 后端时只改 `scripts/02_ocr.sh` 里那一行命令即可。

## 快速开始

```bash
python3 scripts/00_selfcheck.py                  # 自检：脚本齐全、依赖、规则可加载
python3 scripts/01_render.py  --pdf book.pdf --out pages --dpi 300
bash    scripts/02_ocr.sh     pages ocr3 4        # 位置参数：图片目录 输出目录 并发数
python3 scripts/03_rows.py    --ocr ocr3 --out dump_new
python3 scripts/07_gen_draft.py --pdf book.pdf --work . --dump-dir dump_new --skip 1-13
python3 scripts/08_normalize.py --src draft --out fixed
python3 scripts/18_fix_layout.py --src fixed --out fixed2   # 图注断段、书眉/噪声清理
python3 scripts/10_merge.py   --dir fixed2 --out 全稿.md --min-page 14
# 图与表（有图版/表格的书必跑）
python3 scripts/13_extract_textfigures.py --pages pages --rows dump_new --out img3
python3 scripts/15_extract_tables.py      --pages pages --rows dump_new --out img4
# figures_text.md 由 13 产出，tables.json 由 15 产出；书末无彩图版时 figures_plates.md 用空文件占位
python3 scripts/14_insert_figures.py --md 全稿.md --textfigs figures_text.md \
        --plates figures_plates.md --tables tables.json --tables-grid tables_grid.md --out 全稿_fig.md
python3 scripts/04_build_docx.py   --src 全稿_fig.md --out book.docx --title 书名 --author 作者
python3 scripts/05_toc_calibrate.py --src 全稿_fig.md --out book.docx --title 书名 --author 作者
```

## 几条实战经验（详见 SKILL.md 坑表）

- 07 默认读 `dump3`，必须 `--dump-dir` 显式指定，否则输出「标题 0 段落 0」。
- 图注必须先被 18 切成独立段再跑 14；否则 14 会报「100% 插入」却把图落在错误段落。
- 17 落格必须吃 `ocr3/*.json` 的原始块，吃 dump 的行会把整表塌成一格。
- 电子书水印/章名书眉按「位置 + 全书重复次数」判，不能只按 y 阈值。
- 章名清理必须跳过 `#` 标题行，否则 H1 会被删空。
- 改 `fix_rules.py` 后跑 `16_regression.py`（golden 5 页），差异即退出码 1。

## 许可

MIT License，见 [LICENSE](LICENSE)。用于商业项目或二次分发时保留版权声明即可。
