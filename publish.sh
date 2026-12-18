#!/bin/bash
# ── 改这两行 ─────────────────────────────
BUCKET="改成你的bucket名"
OSSUTIL="$HOME/duanlin/ossutil"
# ───────────────────────────────────────
DIR="$(cd "$(dirname "$0")" && pwd)"
"$OSSUTIL" cp -r -f "$DIR/oss/" "oss://$BUCKET/"
echo "上传完成。若套了 CDN，请刷新 content.js"
