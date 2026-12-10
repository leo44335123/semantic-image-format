"""QA 独立复算：C5 效率数字真实性。不调用 bench_compare/format_bench_table，
自己 decode、自己 build_prompt、自己按意图取 fields、自己算字符数与压缩比，
与 CLI bench 输出比对（容差±5%）。
"""
import json
import re
import subprocess
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))
from sif_core import decode_bytes  # noqa: E402
from build_prompt import build_prompt  # noqa: E402
from fast_read import slice_semantic, BENCH_INTENTS  # noqa: E402

py = sys.executable
cli = SRC / "sif_cli.py"
sif = ROOT / "demo" / "sample.sif"

print("=== CLI bench 原始输出 ===")
r = subprocess.run([py, str(cli), "bench", "--sif", str(sif)],
                   capture_output=True, text=True)
print(f"exit={r.returncode}, stderr={r.stderr.strip()!r}")
bench_out = r.stdout
print(bench_out)

# 解析 CLI 表格数字
def parse_cli_rows(text):
    rows = {}
    for line in text.splitlines():
        m = re.match(r"\|\s*(全量|切片)\s*\|\s*(.+?)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*([\d.]+)x\s*\|", line)
        if m:
            rows[m.group(2).strip()] = {"scope": m.group(1), "chars": int(m.group(3)),
                                "tok": int(m.group(4)), "comp": float(m.group(5))}
    return rows

cli_rows = parse_cli_rows(bench_out)

# QA 独立复算
_, sem = decode_bytes(sif.read_bytes())
question = "图里有什么？"
full_text = build_prompt(sem, question)
full_chars = len(full_text)
qa_rows = {"v1 prompt": {"scope": "全量", "chars": full_chars}}
for intent in BENCH_INTENTS:
    sliced = slice_semantic(sem, intent)
    text = json.dumps(sliced["fields"], ensure_ascii=False, separators=(",", ":"))
    qa_rows[intent] = {"scope": "切片", "chars": len(text),
                       "comp": round(full_chars / len(text), 2) if text else 0.0}

print("=== QA 独立复算 vs CLI 输出（字符数/压缩比，容差±5%）===")
fails = []
for name, qa in qa_rows.items():
    cli = cli_rows.get(name)
    if not cli:
        print(f"[FAIL] {name}: CLI 表中未找到")
        fails.append(name)
        continue
    dchar = abs(qa["chars"] - cli["chars"]) / qa["chars"] if qa["chars"] else 0
    dcomp = abs(qa["comp"] - cli["comp"]) / qa["comp"] if qa.get("comp") else 0
    ok = dchar <= 0.05 and (qa.get("comp") is None or dcomp <= 0.05)
    print(f"[{'OK' if ok else 'FAIL'}] {name:<12} chars QA={qa['chars']:<6} CLI={cli['chars']:<6} "
          f"(Δ{dchar:.1%})  comp QA={qa.get('comp')} CLI={cli['comp']} (Δ{dcomp:.1%})")
    if not ok:
        fails.append(name)

print("\n=== token 数字标注核验 ===")
labelled = "token 为估算值" in bench_out or "估算 token" in bench_out
nonreal = "非真实 tokenizer" in bench_out or "非真实tokenizer" in bench_out
print(f"[{'OK' if labelled else 'FAIL'}] bench 输出标注 token 为估算值: {labelled}")
print(f"[{'OK' if nonreal else 'FAIL'}] bench 输出标注非真实 tokenizer: {nonreal}")
if not (labelled and nonreal):
    fails.append("token labelling")

print(f"\n=== C5 TOTAL fails={len(fails)}: {fails} ===")
sys.exit(0 if not fails else 1)
