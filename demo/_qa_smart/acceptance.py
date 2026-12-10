"""T25/T26 独立验收脚本：SIF 智能编码库 + 格式转换。

只读基线 + 独立复算，不 import 被测库之外的任何东西来「自证」。
运行：python demo/_qa_smart/acceptance.py
产出：demo/_qa_smart/logs/acceptance.json
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

RESULTS = []
LOG = ROOT / "demo/_qa_smart/logs/acceptance.json"


def check(cid, name, cond, evidence=""):
    RESULTS.append({"id": cid, "name": name, "pass": bool(cond), "evidence": str(evidence)})
    print(f"[{'PASS' if cond else 'FAIL'}] {cid} {name}" + (f" | {evidence}" if evidence else ""))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(cmd):
    return subprocess.run(
        cmd, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace"
    )


def main():
    # --- A. 叠加不覆盖：既有基线哈希 ---
    baseline = {
        "src/sif_core.py": "e7d8962fdf4c99706558b8c8ee056ef68ae5888bde5ca49051a4c5bd94f69eed",
        "src/sif_cli.py": "bf0f739178f29bc7a154e11a0b152e3fa7f93c098a6fe3211c0078c6d344e496",
        "src/ai_encoding.py": "32e72dda3259ad29980205d3bf701cc02e211f3a9ff951b012bbd4a96f12a6f9",
        "src/fast_read.py": "9a41d8cdd1191423e6ffbdb61033a2e90fb941b4c4cea65e14434f0da2f58ad5",
        "src/selftest.py": "e7f5e241d604da6e423c9c212e0070f128c4c6f8aa86214b41d70481860a14f8",
        "demo/sample_mech.sif": "b0b473c9",
    }
    drift = []
    for rel, expected in baseline.items():
        got = sha(ROOT / rel)
        if not got.startswith(expected):
            drift.append(f"{rel}: {got[:12]} != {expected[:12]}")
    check("A1", "既有基线零改动（5 核心源 + sample_mech.sif）", not drift, drift or "6/6 unchanged")

    # --- B. selftest 47 PASS ---
    st = run([sys.executable, "src/selftest.py"])
    st_pass = st.stdout.count("PASS") + st.stderr.count("PASS")
    check("B1", "selftest 全部 PASS", "ALL PASS" in (st.stdout + st.stderr) and st_pass >= 47,
          f"PASS标记={st_pass}, rc={st.returncode}")

    # --- C. 编译 & 零网络静态 ---
    cp = run([sys.executable, "-m", "py_compile", "src/sif_smart.py", "src/sif_convert.py"])
    check("C1", "新增两模块编译通过", cp.returncode == 0, f"rc={cp.returncode}")
    net_pat = ("requests", "urllib", "socket", "http.client", "urlopen", "aiohttp")
    net_hits = []
    for f in ("src/sif_smart.py", "src/sif_convert.py"):
        txt = (ROOT / f).read_text(encoding="utf-8")
        for p in net_pat:
            if p in txt:
                net_hits.append(f"{f}:{p}")
    check("C2", "零网络调用（静态扫描）", not net_hits, net_hits or "no network API")

    # --- D. 库 API ---
    import sif_smart as ss
    from sif_core import decode_bytes

    lib = ss.SmartSIF()
    info = lib.info()
    check("D1", "库版本与能力清单", info["version"] == "1.0.0" and len(info["capabilities"]) == 10
          and info["network_calls"] == 0 and info["real_pixel_recognition"] is False,
          f"v={info['version']}, caps={len(info['capabilities'])}")
    check("D2", "模块级便捷函数齐全", all(hasattr(ss, f) for f in
          ("encode", "decode", "sif_to_png", "png_to_sif", "describe", "answer", "intent", "inspect", "info")),
          "9 functions")

    insp = lib.inspect(str(ROOT / "demo/sample_mech.sif"))
    check("D3", "inspect 语义计数正确", insp["objects_count"] == 4 and insp["ocr_texts_count"] == 2
          and insp["magic_ok"] and not insp["validation_errors"],
          f"obj={insp['objects_count']},ocr={insp['ocr_texts_count']},magic={insp['magic_ok']}")

    # --- E. 转换：sif -> png ---
    qa = ROOT / "demo/_qa_smart/cli"
    png = qa / "accept_mech.png"
    r1 = lib.sif_to_png(str(ROOT / "demo/sample_mech.sif"), str(png), overwrite=True)
    check("E1", "SIF->PNG 底图是 PNG 时字节透传", r1["passthrough"] and r1["base_sha256"] == r1["png_sha256"],
          f"passthrough={r1['passthrough']}, bytes={r1['png_bytes']}")
    from PIL import Image

    check("E2", "输出是合法 PNG", Image.open(png).format == "PNG", "format=PNG")

    # --- F. 转换：png -> sif ---
    sif_auto = qa / "accept_auto.sif"
    r2 = lib.png_to_sif(str(png), str(sif_auto), caption="验收占位", overwrite=True)
    check("F1", "PNG->SIF 自动生成占位骨架", r2["semantic_source"] == "auto_placeholder"
          and r2["width"] == 512 and r2["height"] == 512,
          f"src={r2['semantic_source']}, {r2['width']}x{r2['height']}")
    insp2 = lib.inspect(str(sif_auto))
    _, sem_auto = decode_bytes(sif_auto.read_bytes())
    xsmart = (sem_auto.get("extensions") or {}).get("x_smart_encoding") or {}
    check("F2", "占位语义 schema 合法且标注诚实", not insp2["validation_errors"]
          and xsmart.get("data_status") == "example"
          and "示例/虚构" in xsmart.get("notice", ""),
          f"errors={len(insp2['validation_errors'])}, x_smart data_status={xsmart.get('data_status')}")

    # 往返底图字节一致
    img, _ = decode_bytes(sif_auto.read_bytes())
    check("F3", "PNG->SIF->decode 底图字节零改动", img == png.read_bytes(),
          f"equal={img == png.read_bytes()}")

    # --semantic 真实识别覆盖：确定性字节一致
    sif_real = qa / "accept_real.sif"
    sem = json.loads((ROOT / "demo/semantic_mech.json").read_text(encoding="utf-8"))
    r3 = lib.png_to_sif(str(ROOT / "demo/base_mech.png"), str(sif_real), semantic=sem, overwrite=True)
    check("F4", "--semantic 走调用方真实语义", r3["semantic_source"] == "caller_provided",
          f"src={r3['semantic_source']}")
    check("F5", "编码确定性：real.sif == sample_mech.sif 逐字节",
          sif_real.read_bytes() == (ROOT / "demo/sample_mech.sif").read_bytes(),
          f"equal={sif_real.read_bytes() == (ROOT / 'demo/sample_mech.sif').read_bytes()}")

    # --- G. JPEG 非透传转码路径 ---
    jpg = qa / "accept_mech.jpg"
    Image.open(ROOT / "demo/base_mech.png").convert("RGB").save(jpg, format="JPEG", quality=90)
    sif_jpg = qa / "accept_fromjpg.sif"
    rj = lib.png_to_sif(str(jpg), str(sif_jpg), overwrite=True)
    check("G1", "JPEG 输入识别 source_format=jpeg", rj["source_format"] == "jpeg",
          f"fmt={rj['source_format']}")
    png_jpg = qa / "accept_fromjpg_out.png"
    rj2 = lib.sif_to_png(str(sif_jpg), str(png_jpg), overwrite=True)
    check("G2", "JPEG 底图导出 PNG 走转码（非透传）",
          not rj2["passthrough"] and Image.open(png_jpg).format == "PNG",
          f"passthrough={rj2['passthrough']}")

    # --- H. 智能读取 ---
    ans = lib.answer(str(ROOT / "demo/sample_mech.sif"), "图里有什么物体？")
    check("H1", "answer 走 FastRead 输出非空", len(ans) > 50, f"len={len(ans)}")
    it = lib.intent(str(ROOT / "demo/sample_mech.sif"))
    check("H2", "intent 缺块软降级不崩溃", "降级提示" in it and "AI 生成意图智能解码" in it,
          f"len={len(it)}")
    desc = lib.describe(str(ROOT / "demo/sample_mech.sif"))
    check("H3", "describe 语义摘要非空", len(desc) > 100, f"len={len(desc)}")

    # --- I. CLI 子命令 + 返回码 ---
    for cmd in ("info", "inspect", "describe", "answer", "intent", "sif2png", "png2sif"):
        pass  # 逐一在下方带参验证
    cli_cases = [
        ("info", ["info"], 0),
        ("inspect", ["inspect", "--sif", "demo/sample_mech.sif"], 0),
        ("describe", ["describe", "--sif", "demo/sample_mech.sif"], 0),
        ("answer", ["answer", "--sif", "demo/sample_mech.sif", "--question", "有几个齿轮？"], 0),
        ("intent", ["intent", "--sif", "demo/sample_mech.sif"], 0),
        ("sif2png", ["sif2png", "--sif", "demo/sample_mech.sif", "--out",
                     "demo/_qa_smart/cli/accept_cli.png", "--force"], 0),
        ("png2sif", ["png2sif", "--image", "demo/base_mech.png", "--out",
                     "demo/_qa_smart/cli/accept_cli.sif", "--force"], 0),
        ("bad-inspect", ["inspect", "--sif", "demo/base_mech.png"], 1),  # 非法文件
    ]
    cli_ok = True
    cli_detail = []
    for name, argv, want in cli_cases:
        res = run([sys.executable, "src/sif_convert.py"] + argv)
        ok = res.returncode == want
        cli_ok &= ok
        cli_detail.append(f"{name}:{res.returncode}/{want}")
    check("I1", "CLI 8 用例返回码正确（7 成功 + 1 失败）", cli_ok, " ".join(cli_detail))

    # --- 汇总 ---
    passed = sum(1 for r in RESULTS if r["pass"])
    total = len(RESULTS)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text(
        json.dumps({"summary": {"passed": passed, "total": total},
                    "results": RESULTS}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\nACCEPTANCE: {passed}/{total} " + ("ALL PASS" if passed == total else "HAS FAILURES"))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
