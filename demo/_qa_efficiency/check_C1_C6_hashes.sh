#!/usr/bin/env bash
# C1/C6: independent hash verification
cd "C:/Users/Administrator/WorkBuddy/2026-12-10-02-54-44/semantic-image-format"
echo "=== C1: 5 new deliverables disk hash + mtime ==="
for f in src/efficiency_bench.py demo/efficiency_results.json demo/efficiency_report.md data/T19_效率对比报告.md DELIVERABLES_T19.sha256; do
  printf '%s  bytes=' "$f"; stat -c %s "$f" | tr -d '\n'; printf '  mtime='; stat -c %y "$f"; sha256sum "$f";
done
echo
echo "=== C1b: sha256sum -c DELIVERABLES_T19.sha256 ==="
sha256sum -c DELIVERABLES_T19.sha256; echo "EXIT=$?"
echo
echo "=== manifest content ==="
cat DELIVERABLES_T19.sha256
echo
echo "=== C6: forbidden baseline files (given expected) ==="
cat <<'EXPECTED' > /tmp/expected_c6.txt
e7d8962fdf4c99706558b8c8ee056ef68ae5888bde5ca49051a4c5bd94f69eed  src/sif_core.py
bf0f739178f29bc7a154e11a0b152e3fa7f93c098a6fe3211c0078c6d344e496  src/sif_cli.py
e7f5e241d604da6e423c9c212e0070f128c4c6f8aa86214b41d70481860a14f8  src/selftest.py
9a41d8cdd1191423e6ffbdb61033a2e90fb941b4c4cea65e14434f0da2f58ad5  src/fast_read.py
0d1cf56c67c5ca85fe44b4c370e0ac45f35ebc39bc2974db9c4a62ce6913788c  src/build_prompt.py
4aec4bc1d8463a892a2b241f0c3a9862d0e2c9d4c1fda981dab7c6e977dcb508  demo/sample.sif
b73b0838e83921e549e74b7a14f2891a1a230f541b61d12475dc0cb317c9677b  demo/sample_ai.sif
1051537774e7b5369d100659d6dc0df83fb4cb477269be144f66a4a7fe175363  demo/sample_hd.sif
e98bc51285e737b7923ab5f53f227fc445708b5b756f524d31b2551747b11877  data/T13_验收报告.md
EXPECTED
sha256sum -c /tmp/expected_c6.txt; echo "EXIT_GIVEN_9=$?"
echo
echo "=== T18 actual (verify prefix 689f487e39f55153) ==="
sha256sum data/T18_验收报告.md
