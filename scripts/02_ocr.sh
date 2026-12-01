#!/bin/bash
# 步骤2：批量 OCR（Mediakit image-ocr），多进程并行
# 用法: bash 02_ocr.sh <图片目录> <输出json目录> [并发数=4]
IMG_DIR="${1:?图片目录}"
OUT_DIR="${2:?输出目录}"
P="${3:-4}"
mkdir -p "$OUT_DIR"
# 单图约束: 长边≤3840、短边≤2160、≤10MB，超出先缩小
ocr_one() {
  f="$1"; b=$(basename "$f" .png)
  [ -s "$OUT_DIR/$b.json" ] && return 0
  mediakit-cli image image-ocr --image-url "$(readlink -f "$f")" > "$OUT_DIR/$b.json.tmp" 2>/dev/null \
    && mv "$OUT_DIR/$b.json.tmp" "$OUT_DIR/$b.json" || echo "FAIL $b"
}
export -f ocr_one; export OUT_DIR
ls "$IMG_DIR"/*.png | xargs -P"$P" -I{} bash -c 'ocr_one "$@"' _ {}
echo "done: $(ls "$OUT_DIR"/*.json 2>/dev/null | wc -l) json"
