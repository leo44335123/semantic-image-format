"""QA 独立盲测：C3 意图路由与切片正确性。
用例由 QA 自行设计，未读取 selftest F1/F2 断言内容。
数据源直接 decode demo/sample.sif，走真实读取路径。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

from sif_core import decode_bytes  # noqa: E402
from fast_read import classify_intent, slice_semantic  # noqa: E402

# QA 自设计问题集（中英混合 / 歧义 / 无法判定）
# expected: QA 依据文档关键词规则给出的期望意图；None 表示 QA 认为应软降级 all
CASES = [
    # --- 明确意图：中文 ---
    ("请描述这张图片的内容", "describe"),
    ("概括一下画面内容", "describe"),
    ("图中有哪些物体？", "objects"),
    ("图里有哪些东西？", "objects"),
    ("图片里写了什么文字？", "ocr"),
    ("杯子相对碟子的位置关系是什么？", "spatial"),
    ("这些信息来自哪个模型和管线？", "provenance"),
    ("这些识别结果的置信度如何？", "confidence"),
    # --- 明确意图：英文 ---
    ("summarize this image for me", "describe"),
    ("what objects are detected here?", "objects"),
    ("read the text on the sign", "ocr"),
    ("where is the cup relative to the saucer?", "spatial"),
    ("what is the provenance of this data?", "provenance"),
    ("how reliable is this detection?", "confidence"),
    # --- 歧义消解：同时含"什么"与"文字"，应先命中 ocr ---
    ("写了什么文字？", "ocr"),
    # --- 无法判定 / 常见自然语言问法（待评估现象） ---
    ("有几个杯子？", "all"),
    ("有哪些元素？", "all"),
    ("谁画的？", "all"),
    ("图里有啥？", "all"),
    ("asdfghjkl zxcvbn", "all"),
    ("", "all"),            # 空串
    (None, "all"),          # 非字符串，不得抛异常
]

# 各意图 fields 允许的顶层键（依据 T10 映射表）
ALLOWED = {
    "describe": {"caption", "visual_style"},
    "objects": {"objects"},
    "ocr": {"ocr"},
    "spatial": {"spatial_relations", "objects"},
    "provenance": {"provenance", "x_ai_encoding"},
    "confidence": {"confidence_summary"},
    "all": None,  # 全字段，不约束
}


def main():
    _, semantic = decode_bytes((ROOT / "demo" / "sample.sif").read_bytes())
    fails = []
    print("=== C3 意图路由盲测（QA 自设计 22 例）===")
    print(f"{'问题':<40} {'期望':<12} {'实得':<12} {'判定'}")
    for question, expected in CASES:
        try:
            got = classify_intent(question)
            raised = False
        except Exception as exc:  # noqa: BLE001
            got = f"EXC:{type(exc).__name__}"
            raised = True
        verdict = "OK" if got == expected and not raised else "FAIL"
        if verdict == "FAIL":
            fails.append((question, expected, got))
        q_show = repr(question) if question is None or question == "" else question
        print(f"{q_show:<40} {expected:<12} {got:<12} {verdict}")

    print("\n=== 字段映射核验（每意图 fields 顶层键）===")
    field_fails = []
    for intent in ("describe", "objects", "ocr", "spatial", "provenance", "confidence", "all"):
        sliced = slice_semantic(semantic, intent)
        keys = set(sliced["fields"].keys())
        allowed = ALLOWED[intent]
        if allowed is None:
            verdict = "OK(all)"
        else:
            extra = keys - allowed
            verdict = "OK" if not extra else f"FAIL extra={extra}"
            if extra:
                field_fails.append((intent, extra))
        print(f"[{verdict}] {intent}: fields keys={sorted(keys)}")

    print("\n=== 交叉污染核验 ===")
    ocr_fields = slice_semantic(semantic, "ocr")["fields"]
    obj_fields = slice_semantic(semantic, "objects")["fields"]
    c1 = "objects" not in ocr_fields
    c2 = "ocr" not in obj_fields
    print(f"[{'OK' if c1 else 'FAIL'}] ocr 意图 fields 不含 objects: {c1}")
    print(f"[{'OK' if c2 else 'FAIL'}] objects 意图 fields 不含 ocr: {c2}")
    if not c1:
        field_fails.append(("ocr", {"objects"}))
    if not c2:
        field_fails.append(("objects", {"ocr"}))

    print("\n=== 软降级不抛异常核验 ===")
    for bad in (None, 123, "", "   ", [], {}):
        try:
            r = classify_intent(bad)
            s = slice_semantic(semantic, r)
            assert s["intent"] in ("describe", "objects", "ocr", "spatial",
                                   "provenance", "confidence", "all")
            print(f"[OK] classify_intent({bad!r})={r}, slice 正常")
        except Exception as exc:  # noqa: BLE001
            print(f"[FAIL] {bad!r} -> {type(exc).__name__}: {exc}")
            fails.append((bad, "no exception", str(exc)))

    total_fail = len(fails) + len(field_fails)
    print(f"\n=== C3 TOTAL: route_fails={len(fails)} field_fails={len(field_fails)} ===")
    return 0 if total_fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
