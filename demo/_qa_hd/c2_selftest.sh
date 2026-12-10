#!/usr/bin/env bash
# C2: core selftest must exit 0 with 47 [PASS] and 0 [FAIL].
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 1
echo "C2_START=$(date -Iseconds)"
LOG="demo/_qa_hd/logs/c2_selftest.out"
python src/selftest.py > "$LOG" 2>&1
rc=$?
echo "SELFTEST_EXIT=$rc"
echo "PASS_COUNT=$(grep -c '\[PASS\]' "$LOG")"
echo "FAIL_COUNT=$(grep -c '\[FAIL\]' "$LOG")"
echo "ALLPASS_LINE=$(grep -c '\[ALL PASS\]' "$LOG")"
echo "LOG=$LOG"
tail -n 6 "$LOG"
p=$(grep -c '\[PASS\]' "$LOG")
f=$(grep -c '\[FAIL\]' "$LOG")
if [ "$rc" -eq 0 ] && [ "$p" -eq 47 ] && [ "$f" -eq 0 ]; then
  echo "C2_EXIT=0"; exit 0
fi
echo "C2_EXIT=1"; exit 1
