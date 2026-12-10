"""从 make_sif_video.py 的真实 SCENES 常量派生视频场景时间轴 JSON。

场景时长与标签直接读取源码常量（非虚构），并标注 source=production_script。
时间轴边界由累加真实时长得到，末边界应与 ffmpeg 实测 duration 一致。
"""

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "make_sif_video.py"
OUT = ROOT / "video_scenes.json"

LABELS = {
    "intro": "片头：SIF · 语义图片格式",
    "structure": "文件结构：底图 + trailer 四段",
    "convert": "双向转换：常规图片 ⇄ .sif",
    "volume": "体积对比：四样本实测柱状图",
    "outro": "片尾：固定几千字节换免逐像素读图",
}
SUMMARIES = {
    "intro": "标题与标语居中呈现",
    "structure": "展开 magic/len/JSON/CRC32 四段，标注真实字节数",
    "convert": "png2sif 与 sif2video 双向流程及透传/转码分支",
    "volume": "sample/sample_ai/sample_hd/sample_mech 四样本增量对比",
    "outro": "三行要点收尾，说明核心价值",
}


def read_scenes_from_source():
    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "SCENES" for t in node.targets
        ):
            return [(elts[0].value, elts[1].value) for elts in
                    (elt.elts for elt in node.value.elts)]
    raise RuntimeError("make_sif_video.py 中未找到 SCENES 常量")


def main():
    scenes_src = read_scenes_from_source()
    scenes = []
    cursor = 0.0
    for index, (name, duration) in enumerate(scenes_src):
        start = cursor
        cursor = round(cursor + float(duration), 3)
        scenes.append({
            "id": name,
            "label": LABELS.get(name, name),
            "start_s": round(start, 3),
            "end_s": cursor,
            "summary": SUMMARIES.get(name, ""),
            "source": "production_script",
        })
    payload = {
        "source_file": "demo/make_sif_video.py:SCENES",
        "source_note": "场景时长逐字取自制作脚本真实 SCENES 常量，非 AI 识别结果",
        "duration_s": cursor,
        "scenes": scenes,
    }
    OUT.write_bytes((json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(f"[scenes] {OUT}: {len(scenes)} scenes, total {cursor}s")
    for s in scenes:
        print(f"  [{s['start_s']}s-{s['end_s']}s] {s['id']}")


if __name__ == "__main__":
    main()
