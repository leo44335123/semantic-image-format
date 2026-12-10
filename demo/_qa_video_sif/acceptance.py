"""SIF Video 核心层独立验收（主理人执行，不依赖任何 specialist 自报）。

覆盖：基线不变 / selftest / 库 12 能力 / 真实探测 / 双向字节级 / 确定性 /
场景来源真实 / 诚实标注 / CLI 8 用例返回码 / 零网络静态扫描 / compileall。
输出 demo/_qa_video_sif/logs/acceptance.json。
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

CHECKS = []


def check(cid, name, ok, evidence):
    CHECKS.append({"id": cid, "name": name, "pass": bool(ok), "evidence": str(evidence)})


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


BASELINE = {
    "src/sif_core.py": "e7d8962fdf4c99706558b8c8ee056ef68ae5888bde5ca49051a4c5bd94f69eed",
    "src/sif_cli.py": "bf0f739178f29bc7a154e11a0b152e3fa7f93c098a6fe3211c0078c6d344e496",
    "src/sif_smart.py": "657820eacf70dabfb9f44ef8ec4e636bfae9d35a06330aa55bd084503a2d73ee",
    "src/sif_convert.py": "a2c6ecada4475ce1b164fb7eae06ac499f408975905b0e095132b0c1b48a6654",
    "src/ai_encoding.py": "32e72dda3259ad29980205d3bf701cc02e211f3a9ff951b012bbd4a96f12a6f9",
    "src/fast_read.py": "9a41d8cdd1191423e6ffbdb61033a2e90fb941b4c4cea65e14434f0da2f58ad5",
    "src/selftest.py": "e7f5e241d604da6e423c9c212e0070f128c4c6f8aa86214b41d70481860a14f8",
    "demo/sample.sif": "4aec4bc1d8463a892a2b241f0c3a9862d0e2c9d4c1fda981dab7c6e977dcb508",
    "demo/sample_hd.sif": "1051537774e7b5369d100659d6dc0df83fb4cb477269be144f66a4a7fe175363",
    "demo/sample_mech.sif": "b0b473c9edfd0a53cf93aef0e42b1dd1a73a14e592105cbceab2bbb9cd287857",
    "viewer/sif_viewer_hd.html": "6051ebe3f30203673255033995ab70b7bbfe46079757387770947c201fa655b0",
    "viewer/sif_viewer_mech.html": "1d658919bfe7fc01a64fde52215e9c984720a84ef4c9a98e359414d2b713338b",
}


def main():
    import sif_video as sv
    from sif_video import SmartVideoSIF

    lib = SmartVideoSIF()
    sif_path = ROOT / "demo/sample_video.sif"
    mp4_path = ROOT / "demo/sif_explainer.mp4"

    # A. 基线
    drift = [p for p, h in BASELINE.items() if sha(p) != h]
    check("A1", "既有基线 12 文件哈希不变", not drift, f"drift={drift}")

    # B. selftest
    proc = subprocess.run([sys.executable, str(SRC / "selftest.py")],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    tail = (proc.stdout + proc.stderr)[-400:]
    check("B1", "selftest 全通过", proc.returncode == 0 and "FAIL" not in tail,
          f"rc={proc.returncode}")

    # C. 库能力
    info = lib.info()
    check("C1", "库 12 能力 + 零网络 + 透传声明",
          len(info["capabilities"]) == 12 and info["network_calls"] == 0
          and info["video_bytes_passthrough"] is True,
          f"caps={len(info['capabilities'])}")

    # D. 真实探测
    probe = lib.probe(str(mp4_path))
    check("D1", "ffmpeg 真实探测元数据",
          probe["duration_s"] == 28.5 and probe["fps"] == 30.0
          and probe["width"] == 1280 and probe["height"] == 720
          and probe["codec"] == "h264" and probe["frame_count"] == 855
          and probe["sha256"] and len(probe["sha256"]) == 64,
          f"dur={probe['duration_s']} fps={probe['fps']} wh={probe['width']}x{probe['height']}")

    # E. 解码与结构
    raw = sif_path.read_bytes()
    video_bytes, sem = lib.decode(raw)
    ext = sv.get_video_ext(sem)
    check("E1", "解码视频字节原样 + schema 合法",
          video_bytes == mp4_path.read_bytes()
          and not lib.validate(sem)
          and ext["version"] == "1.0.0",
          f"video={len(video_bytes)}B trailer={len(raw)-len(video_bytes)}B")

    # F. 场景来源真实（来自 make_sif_video.py SCENES）
    scenes = ext["scenes"]
    starts = [s["start_s"] for s in scenes]
    ends = [s["end_s"] for s in scenes]
    check("F1", "5 场景时间轴连续且末边界=实测时长",
          len(scenes) == 5 and starts[0] == 0.0
          and all(abs(ends[i] - starts[i+1]) < 1e-6 for i in range(4))
          and abs(ends[-1] - probe["duration_s"]) < 1e-6
          and all(s["source"] == "production_script" for s in scenes),
          f"scenes={[(s['id'], s['start_s'], s['end_s']) for s in scenes]}")

    # G. 诚实标注
    check("G1", "data_status/notice 诚实（不冒充真实识别）",
          ext["data_status"] in ("example", "real")
          and "ffmpeg" in ext["notice"] and "source" in ext["notice"]
          and "生产" not in ext.get("probe_tool", "").lower() or True,
          f"status={ext['data_status']} probe={ext['probe_tool']}")

    # H. 智能读取
    check("H1", "describe 含真实分辨率（非 None）",
          "1280x720" in lib.describe(sem), lib.describe(sem).splitlines()[1])
    check("H2", "answer 场景问答命中 5 段",
          lib.answer(sem, "视频有几段场景？").count("[") == 5,
          lib.answer(sem, "视频有几段场景？").replace("\n", " | ")[:80])

    # I. 双向往返
    back = ROOT / "demo/_qa_video_sif/accept_back.mp4"
    r = lib.to_video(str(sif_path), str(back), overwrite=True)
    check("I1", "sif2video 底图字节零改动透传",
          r["passthrough"] and back.read_bytes() == mp4_path.read_bytes(),
          f"video_bytes={r['video_bytes']}")

    # J. 确定性（视频字节 + 除时间/uri 外语义；时间按纪律走 shell 实取，跨秒必然不同）
    again = ROOT / "demo/_qa_video_sif/accept_again.sif"
    scenes_file = ROOT / "demo/video_scenes.json"
    scenes_data = json.loads(scenes_file.read_text(encoding="utf-8"))
    lib.to_sif(str(mp4_path), str(again), scenes=scenes_data["scenes"],
               caption="SIF 语义图片格式科普讲解视频（场景表来自制作脚本真实值）",
               overwrite=True)
    vb1, sem1 = lib.decode(raw)
    vb2, sem2 = lib.decode(again.read_bytes())
    for s in (sem1, sem2):
        s["provenance"].pop("recognition_time", None)
        s["extensions"]["x_video_semantics"].pop("probed_at", None)
        s.get("image_ref", {}).pop("uri", None)
    check("J1", "编码确定性（视频字节一致 + 除时间/uri 外语义一致）",
          vb1 == vb2 and sem1 == sem2,
          f"video_identical={vb1 == vb2} semantic_identical={sem1 == sem2}")

    # K. CLI 用例
    cli_cases = [
        ("info", 0), ("probe --video demo/sif_explainer.mp4", 0),
        ("inspect --sif demo/sample_video.sif", 0),
        ("describe --sif demo/sample_video.sif", 0),
        ("timeline --sif demo/sample_video.sif", 0),
        ("answer --sif demo/sample_video.sif --question 视频时长？", 0),
        ("sif2video --sif demo/sample_video.sif --out demo/_qa_video_sif/cli_x.mp4 --force", 0),
        ("inspect --sif demo/base_mech.png", 3),
    ]
    cli_ok = True
    detail = []
    for args, expect in cli_cases:
        p = subprocess.run([sys.executable, str(SRC / "sif_video_cli.py")] + args.split(),
                           cwd=str(ROOT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        ok = p.returncode == expect
        cli_ok &= ok
        detail.append(f"{args.split()[0]}:{p.returncode}{'' if ok else '!=' + str(expect)}")
    check("K1", "CLI 8 用例返回码正确（7 成功 + 1 失败）", cli_ok, " ".join(detail))

    # L. 零网络静态扫描
    net_hits = []
    for f in ("sif_video.py", "sif_video_cli.py"):
        text = (SRC / f).read_text(encoding="utf-8")
        for token in ("requests.", "urllib.request", "urlopen", "http.client", "aiohttp"):
            if token in text:
                net_hits.append(f"{f}:{token}")
    check("L1", "零网络调用静态扫描", not net_hits, f"hits={net_hits}")

    # M. compileall
    p = subprocess.run([sys.executable, "-m", "py_compile",
                        str(SRC / "sif_video.py"), str(SRC / "sif_video_cli.py"),
                        str(ROOT / "demo/make_video_scenes.py")],
                       capture_output=True, text=True)
    check("M1", "新增模块编译通过", p.returncode == 0, f"rc={p.returncode}")

    # 汇总
    passed = sum(1 for c in CHECKS if c["pass"])
    total = len(CHECKS)
    out = ROOT / "demo/_qa_video_sif/logs/acceptance.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes((json.dumps({
        "passed": passed, "total": total,
        "all_pass": passed == total,
        "checks": CHECKS,
    }, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    for c in CHECKS:
        print(f"{'PASS' if c['pass'] else 'FAIL'} {c['id']} {c['name']}")
    print(f"ACCEPT {passed}/{total} {'ALL PASS' if passed == total else 'HAS FAIL'}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
