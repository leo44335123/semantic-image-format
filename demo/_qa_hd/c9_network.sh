#!/usr/bin/env bash
# C9: zero network / zero API references + demo/disclosure markers still present.
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 1
HTML="viewer/sif_viewer_hd.html"
JS="demo/_qa_hd/logs/hd_extracted.js"

PAT='fetch[[:space:]]*\(|XMLHttpRequest|<script[^>]*src[[:space:]]*=|https?://|type=["'"'"']module["'"'"']'
echo "=== effective network references in HD HTML ==="
grep -nE "$PAT" "$HTML" || echo "(none)"
hits_h=$(grep -Ec "$PAT" "$HTML" || true)
echo "html_hits=${hits_h:-0}"
echo "=== effective network references in extracted JS ==="
if [ -f "$JS" ]; then
  grep -nE "$PAT" "$JS" || echo "(none)"
  hits_j=$(grep -Ec "$PAT" "$JS" || true)
  echo "js_hits=${hits_j:-0}"
else
  echo "extracted JS missing (run c3 first)"; hits_j=99
fi

echo "=== disclosure markers ==="
for pat in '示例/虚构' 'token 为估算' '不调用任何 API' '零网络请求'; do
  c=$(grep -Fc "$pat" "$HTML" || true)
  echo "html[$pat]=${c:-0}"
done
for pat in '"data_status": "示例/虚构"' '不代表任何真实 AI 识别结果' '8 倍最近邻放大'; do
  c=$(grep -Fc "$pat" demo/semantic_hd.json || true)
  echo "semantic_hd[$pat]=${c:-0}"
done

if [ "${hits_h:-0}" -eq 0 ] && [ "${hits_j:-0}" -eq 0 ] \
  && [ "$(grep -Fc '示例/虚构' "$HTML")" -gt 0 ] \
  && [ "$(grep -Fc 'token 为估算' "$HTML")" -gt 0 ] \
  && [ "$(grep -Fc '不调用任何 API' "$HTML")" -gt 0 ] \
  && [ "$(grep -Fc '"data_status": "示例/虚构"' demo/semantic_hd.json)" -gt 0 ]; then
  echo "C9_EXIT=0"; exit 0
fi
echo "C9_EXIT=1"; exit 1
