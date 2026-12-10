"""C8 零外联 AST 审计：新增 py 文件 import 仅限标准库+本地模块+tiktoken；
openai 字符串仅出现在诚实边界文本非调用；subprocess 仅用于 date。"""

import ast
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
TARGETS = [
    "src/ultra_read.py",
    "src/ultra_cli.py",
    "demo/_qa_ultra/probe_derive.py",
]

STDLIB = {
    "__future__", "json", "subprocess", "sys", "pathlib", "argparse", "copy", "os", "re",
    "hashlib", "datetime", "time", "typing", "math", "functools", "itertools",
}
LOCAL = {"build_prompt", "sif_core", "ultra_read", "sif_cli", "fast_read", "efficiency_bench"}
ALLOWED_THIRD = {"tiktoken"}
NETWORK_BAD = {"requests", "urllib", "http", "httpx", "aiohttp", "socket", "openai", "anthropic"}

lines = []
fails = []
mods_seen = {}

for rel in TARGETS:
    p = BASE / rel
    src = p.read_text(encoding="utf-8")
    tree = ast.parse(src)
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                mods.add(a.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                mods.add(node.module.split(".")[0])
    mods_seen[rel] = sorted(mods)
    bad = [m for m in mods if m not in STDLIB and m not in LOCAL and m not in ALLOWED_THIRD]
    net = [m for m in mods if m in NETWORK_BAD]
    lines.append("[%s] %-34s imports=%s" % (
        "PASS" if not bad and not net else "FAIL", rel, sorted(mods)))
    if bad:
        lines.append("   非白名单模块: %s" % bad)
        fails.append(rel + ":非白名单" + str(bad))
    if net:
        lines.append("   网络/API 模块: %s" % net)
        fails.append(rel + ":网络模块" + str(net))

# openai 字符串只出现在诚实边界文本，不出现在 import/调用
for rel in ("src/ultra_read.py", "src/ultra_cli.py"):
    src = (BASE / rel).read_text(encoding="utf-8")
    occurrences = [i + 1 for i, l in enumerate(src.splitlines()) if "openai" in l.lower()]
    # 允许出现在 CLAIM_BOUNDARY 文本（第 5 条）或注释/文档字符串
    bad_calls = []
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) or isinstance(node, ast.ImportFrom):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            if any("openai" in n.lower() for n in names):
                bad_calls.append(node.lineno)
    ok = not bad_calls
    lines.append("[%s] %-34s 'openai' 出现行=%s ; import调用=%s" % (
        "PASS" if ok else "FAIL", rel, occurrences, bad_calls))
    if not ok:
        fails.append(rel + ":openai调用")

# subprocess 只用于 date
src = (BASE / "src/ultra_read.py").read_text(encoding="utf-8")
sub_calls = []
tree = ast.parse(src)
for node in ast.walk(tree):
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "run":
        seg = ast.get_source_segment(src, node) or ""
        sub_calls.append((node.lineno, "date -Iseconds" in seg))
date_only = all(x[1] for x in sub_calls) and bool(sub_calls)
lines.append("[%s] subprocess.run 调用=%s => 仅用于 date=%s" % (
    "PASS" if date_only else "FAIL", sub_calls, date_only))
if not date_only:
    fails.append("subprocess非仅date")

verdict = "PASS" if not fails else "FAIL"
lines.append("C8 结论：%s ; fails=%s" % (verdict, fails))

payload = {"verdict": verdict, "fails": fails, "imports": mods_seen,
           "subprocess_calls": [[n, b] for n, b in sub_calls]}
(BASE / "demo" / "_qa_ultra" / "qa_ast_imports.json").write_text(
    json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
(BASE / "demo" / "_qa_ultra" / "qa_ast_imports.log").write_text(
    "\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
print("\nSUMMARY C8=%s" % verdict)
