#!/usr/bin/env bash
# C1: baseline SHA256 (from task brief) + T15/T16 manifests, disk-measured.
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 1
echo "C1_START=$(date -Iseconds)"
echo "CWD=$ROOT"
TMP=$(mktemp)
trap 'rm -f "$TMP"' EXIT
cat > "$TMP" <<'EOF'
e7d8962fdf4c99706558b8c8ee056ef68ae5888bde5ca49051a4c5bd94f69eed *src/sif_core.py
bf0f739178f29bc7a154e11a0b152e3fa7f93c098a6fe3211c0078c6d344e496 *src/sif_cli.py
e7f5e241d604da6e423c9c212e0070f128c4c6f8aa86214b41d70481860a14f8 *src/selftest.py
f8a5260c806ccd5009248a00f60bce61ca353a48243eaec2c55daa89cd42c61e *SPEC.md
4aec4bc1d8463a892a2b241f0c3a9862d0e2c9d4c1fda981dab7c6e977dcb508 *demo/sample.sif
b73b0838e83921e549e74b7a14f2891a1a230f541b61d12475dc0cb317c9677b *demo/sample_ai.sif
e98bc51285e737b7923ab5f53f227fc445708b5b756f524d31b2551747b11877 *data/T13_验收报告.md
cecb16a116fe49cc33ed3803fbe93a99893194d7daed785f491cec807bbfecf3 *viewer/sif_viewer.html
db860526b52c49f7425b8330e29ef5540283c80df226d59241986ac78ba12b0e *viewer/sif_viewer_panel.html
6b0778cd893d1d846d3199231db31835b01bbcaf09dcb43025c86d5c86b9ea65 *DELIVERABLES_T15.sha256
392d779e5f2d81d48ec7311545c2902db1b540fccf90e34c7772058f8afd050d *DELIVERABLES_T16.sha256
EOF
sha256sum -c "$TMP"
r1=$?
echo "BASELINE_11_EXIT=$r1"
for m in DELIVERABLES_T15.sha256 DELIVERABLES_T16.sha256; do
  echo "--- sha256sum -c $m ---"
  sha256sum -c "$m"
  e=$?
  echo "MANIFEST_$(basename "$m")_EXIT=$e"
  [ "$e" -ne 0 ] && r1=1
done
echo "C1_EXIT=$r1"
exit "$r1"
