#!/usr/bin/env bash
# QA-T15 full reproduction. Run from anywhere; all paths are absolute.
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 1
OUT="$ROOT/demo/_qa_viewer"
LOG="$OUT/run_all.log"
exec > >(tee "$LOG") 2>&1
echo "RUN_START=$(date -Iseconds)"
echo "ROOT=$ROOT"

echo "=== C1 baseline + new-file hashes / mtimes ==="
sha256sum src/sif_core.py src/sif_cli.py src/selftest.py SPEC.md \
  demo/sample.sif demo/sample_ai.sif data/T13_验收报告.md \
  viewer/sif_viewer.html data/T14_SIF查看器规范.md DELIVERABLES_T15.sha256 demo/base.png
stat -c '%n | %s | %y' viewer/sif_viewer.html data/T14_SIF查看器规范.md DELIVERABLES_T15.sha256

echo "=== C2 selftest ==="
python src/selftest.py > "$OUT/c2_selftest.log" 2>&1
echo "SELFTEST_EXIT=$?"
echo "PASS_COUNT=$(grep -c '\[PASS\]' "$OUT/c2_selftest.log")"

echo "=== C3/C4/C10 static + node --check ==="
python "$OUT/extract_and_check.py"

echo "=== C6 fixtures ==="
python "$OUT/make_error_cases.py"

echo "=== C4-C8/C11 dynamic harness ==="
node "$OUT/harness.js" | tail -n 8
echo "HARNESS_EXIT=${PIPESTATUS[0]}"

echo "=== C9 Python cross-check ==="
python "$OUT/crosscheck.py" > "$OUT/c9_crosscheck.log" 2>&1
echo "CROSSCHECK_EXIT=$?"
python -c "import json,pathlib;s=json.loads(pathlib.Path('demo/_qa_viewer/crosscheck_results.json').read_text(encoding='utf-8'))['summary'];print('comparisons',s['comparisons'],'fields_mismatch',s['fields_mismatches'],'fallback_mismatch',s['fallback_mismatches'],'all_token_diffs_explained',s['all_token_diffs_explained_by_serialization'])"

echo "=== C12 mapping + manifest ==="
python "$OUT/c12_mapping.py" | tail -n 4
sha256sum -c DELIVERABLES_T15.sha256
echo "MANIFEST_EXIT=$?"
echo "RUN_END=$(date -Iseconds)"
