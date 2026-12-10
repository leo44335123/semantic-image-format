#!/usr/bin/env bash
# One-click independent QA for T17 HD deliverables. Run from anywhere.
# Usage: bash demo/_qa_hd/run_all.sh
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
QA="$ROOT/demo/_qa_hd"
mkdir -p "$QA/logs" "$QA/shots"
LOG="$QA/logs/run_all.log"
: > "$LOG"
say() { echo "$*" | tee -a "$LOG"; }
say "QA_START=$(date -Iseconds)"
say "ROOT=$ROOT"
cd "$ROOT" || exit 1

run() {
  local name="$1"; shift
  echo "===== $name START $(date -Iseconds) =====" >> "$LOG"
  "$@" > "$QA/logs/${name}.log" 2>&1
  local rc=$?
  echo "===== $name END $(date -Iseconds) EXIT=$rc =====" >> "$LOG"
  tail -n 8 "$QA/logs/${name}.log" | sed 's/^/    /' >> "$LOG"
  echo "$rc"
}

R1=$(run c1 bash "$QA/c1_hashes.sh")
R2=$(run c2 bash "$QA/c2_selftest.sh")
R3=$(run c3 python "$QA/c3_js_check.py")
R4=$(run c4_c5 python "$QA/c4_c5_core_check.py")
R6=$(run c6 python "$QA/c6_variant_check.py")
R7=$(run c7 node "$QA/c7_js_decode.js")
R8=$(run c8 node "$QA/c8_browser_test.js")
R9=$(run c9 bash "$QA/c9_network.sh")
R10=$(run c10 python "$QA/c10_spec_check.py")
CPOST=$(run c1_post bash "$QA/c1_hashes.sh")

EVID="$QA/logs/evidence_raw.txt"
: > "$EVID"
for f in c1 c2 c3 c4_c5 c6 c7 c8 c9 c10 c1_post; do
  echo "===== EVIDENCE $f @ $(date -Iseconds) =====" >> "$EVID"
  cat "$QA/logs/$f.log" >> "$EVID"
done

say "===== SUMMARY ====="
say "C1=$R1 C2=$R2 C3=$R3 C4_C5=$R4 C6=$R6 C7=$R7 C8=$R8 C9=$R9 C10=$R10 C1_POST=$CPOST"
TOTAL=0
for r in "$R1" "$R2" "$R3" "$R4" "$R6" "$R7" "$R8" "$R9" "$R10" "$CPOST"; do
  [ "$r" -ne 0 ] && TOTAL=1
done
say "QA_ALL_EXIT=$TOTAL"
say "QA_END=$(date -Iseconds)"
exit "$TOTAL"
