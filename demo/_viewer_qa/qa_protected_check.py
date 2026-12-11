"""viewer-qa 独立核验：受保护函数/常量的“函数体零改动”硬约束。
方法：按花括号配平从 HEAD 版与工作版分别抽取每个函数源码，逐字节比对。"""
import hashlib, subprocess, sys

ROOT = "C:/Users/Administrator/WorkBuddy/2026-12-10-02-54-44/semantic-image-format"
REL = "viewer/sif_viewer.html"
new_src = open(ROOT + "/" + REL, encoding="utf-8").read()
old_src = subprocess.check_output(["git", "show", "HEAD:" + REL], cwd=ROOT).decode("utf-8")

FUNCS = ["validateSemantic", "decodeSIF", "findMagicFromEnd", "crc32", "readU32BE",
         "sha256Hex", "encodeSIF", "transformCoordsNorm", "applyBboxOps", "runImageOp"]


def extract(src, name):
    """返回 function <name>(...) {...} 的完整文本（花括号配平），找不到返回 None。"""
    m = re.search(r"\bfunction\s+" + re.escape(name) + r"\s*\(", src)
    if not m:
        return None
    i = src.find("{", m.end())
    if i < 0:
        return None
    depth, j, in_s, esc = 0, i, False, False
    while j < len(src):
        c = src[j]
        if in_s:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_s = False
        else:
            if c == '"':
                in_s = True
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return src[m.start():j + 1]
        j += 1
    return None


import re
print("=== 受保护函数体逐字节比对 (HEAD vs 工作版) ===")
all_ok = True
for fn in FUNCS:
    o, n = extract(old_src, fn), extract(new_src, fn)
    if o is None or n is None:
        print("  %-22s MISSING (old=%s new=%s)" % (fn, o is None, n is None))
        all_ok = False
        continue
    same = (o == n)
    all_ok &= same
    print("  %-22s %s  old_sha=%s new_sha=%s len=%d/%d" % (
        fn, "IDENTICAL" if same else "*** CHANGED ***",
        hashlib.sha256(o.encode()).hexdigest()[:12],
        hashlib.sha256(n.encode()).hexdigest()[:12], len(o), len(n)))

print("\n=== 常量定义逐字节比对 ===")
consts = ["MAGIC", "MAGIC_LEN", "HEADER_OVERHEAD", "TRAILER_OVERHEAD", "SCHEMA_MAJOR", "REQUIRED_TOP_LEVEL"]
for c in consts:
    def line(src):
        for ln in src.splitlines():
            if re.match(r"\s*(var|const|let)\s+" + re.escape(c) + r"\b", ln):
                return ln.strip()
        return None
    o, n = line(old_src), line(new_src)
    same = (o == n)
    all_ok &= same
    print("  %-22s %s" % (c, "IDENTICAL" if same else "*** CHANGED ***"))
    if not same:
        print("     old:", o)
        print("     new:", n)

print("\n=== 三类错误分类 ===")
for token in ['"not_sif"', '"corrupt"', '"schema"']:
    print("  %-14s old=%d new=%d" % (token, old_src.count(token), new_src.count(token)))

print("\nPROTECTED_ALL_IDENTICAL:", all_ok)
sys.exit(0 if all_ok else 1)
