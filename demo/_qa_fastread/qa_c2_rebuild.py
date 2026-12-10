"""QA 独立脚本：C2 叠加不覆盖字节级重建验证。
不调用 selftest 内任何哈希逻辑，自己定位 marker 切片、自己 sha256。
"""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"

EXPECTED = {
    # 三条核心基线文件
    "core:sif_core.py": "e7d8962fdf4c99706558b8c8ee056ef68ae5888bde5ca49051a4c5bd94f69eed",
    "core:build_prompt.py": "0d1cf56c67c5ca85fe44b4c370e0ac45f35ebc39bc2974db9c4a62ce6913788c",
    "core:SPEC.md": "f8a5260c806ccd5009248a00f60bce61ca353a48243eaec2c55daa89cd42c61e",
    # 四条重建哈希
    "rebuild:selftest_no_AI": "7efb52f77405111ccbf65e9941031988c28ad3100393f464e7372d752128ab80",
    "rebuild:selftest_no_WM": "e14b311c949e2d729a9a1a8a42b390dbf562ee4b05c15655ca6fadd0ebc18066",
    "rebuild:selftest_no_FR": "7e89d4b3e5c445fbab874e44bc78cca467c5740ad2319c3a2f91ea603e3e77b7",
    "rebuild:cli_no_WMCLI": "39b250c41585302931f3f27646202205bb2ef02b5eb7364d725a306cbcdeea6b",
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def cut_block(data: bytes, tag: str) -> bytes:
    """定位 '    # ==== <tag> BEGIN ====\\n' .. END 整块（含两端 marker 行）并移除。"""
    begin = f"    # ==== {tag} BEGIN ====\n".encode()
    end = f"    # ==== {tag} END ====\n".encode()
    s = data.index(begin)
    e = data.index(end, s) + len(end)
    return data[:s] + data[e:]


def cut_wmcli_region(data: bytes) -> bytes:
    """按行剔除 T2-WM-CLI BEGIN/END 区（T2-FR-CLI 嵌套其中一并被剔除）。"""
    out = []
    depth = 0
    for line in data.splitlines(keepends=True):
        if b"T2-WM-CLI BEGIN" in line:
            depth += 1
            continue
        if b"T2-WM-CLI END" in line:
            depth = max(0, depth - 1)
            continue
        if depth == 0:
            out.append(line)
    return b"".join(out)


def main():
    results = {}

    st = (SRC / "selftest.py").read_bytes()
    cli = (SRC / "sif_cli.py").read_bytes()

    # 三条核心文件磁盘实测
    results["core:sif_core.py"] = sha((SRC / "sif_core.py").read_bytes())
    results["core:build_prompt.py"] = sha((SRC / "build_prompt.py").read_bytes())
    results["core:SPEC.md"] = sha((ROOT / "SPEC.md").read_bytes())

    # 四条重建
    results["rebuild:selftest_no_AI"] = sha(cut_block(st, "T2-AI"))
    results["rebuild:selftest_no_WM"] = sha(cut_block(st, "T2-WM"))
    results["rebuild:selftest_no_FR"] = sha(cut_block(st, "T2-FR"))
    results["rebuild:cli_no_WMCLI"] = sha(cut_wmcli_region(cli))

    # 原断言标记字符串仍在（用源码中 ok() label 的完整文本）
    labels = {
        "V1": "V1 往返一致",
        "V2": "V2 损坏检测",
        "V3": "V3 纯图片拒绝",
        "V4": "V4 必填校验",
        "V5": "V5 提示词充分性",
        "V6": "V6 底图不破坏",
        "V8": "V8 文档数值对齐",
    }
    st_text = st.decode("utf-8", "replace")
    marker_presence = {m: label in st_text for m, label in labels.items()}

    all_ok = True
    print("=== C2 独立重建验证 ===")
    for key, want in EXPECTED.items():
        got = results[key]
        ok = got == want
        all_ok = all_ok and ok
        print(f"[{'OK' if ok else 'MISMATCH'}] {key}: {got}")
        if not ok:
            print(f"       期望: {want}")
    print("--- 原断言标记字符串仍在（selftest.py 文本内） ---")
    for m, present in marker_presence.items():
        ok = present
        all_ok = all_ok and ok
        print(f"[{'OK' if ok else 'MISSING'}] 标记 '{m}' present={present}")
    print(f"=== C2 TOTAL: {'ALL OK' if all_ok else 'HAS MISMATCH'} ===")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
