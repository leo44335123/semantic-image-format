"""QA 复验：V2 点名10问命中表 + V3 消歧15用例。
期望意图由 QA 依据规则优先级 confidence>provenance>spatial>ocr>objects>describe 独立推导，
不读取 F10 断言内容。
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from fast_read import classify_intent  # noqa: E402

# V2：上轮 10 条路由缺口问句（QA 上轮实测落 all 的那 10 条）
NAMED10 = [
    ("给我讲讲这张图片", "describe"),
    ("图中有几个杯子", "objects"),
    ("有几个杯子？", "objects"),
    ("有哪些元素", "objects"),
    ("图里都有啥东西", "objects"),
    ("数数看有几个盘子和杯子", "objects"),
    ("谁画的", "provenance"),
    ("图片上写的啥字", "ocr"),
    ("杯子在碟子上面吗", "spatial"),
    ("这些结果可信吗", "confidence"),
]

# V3：消歧/冲突用例。上轮2条歧义 + 13条新增冲突（多意图关键词共存，靠优先级消歧）
DISAMBIG = [
    ("写了什么文字？", "ocr"),            # 上轮歧义例："什么"(describe) vs "文字"(ocr)
    ("图里有什么文字？", "ocr"),           # 上轮歧义例
    ("这张图片有几个物体", "objects"),     # "这张图片"(describe) vs "几个"(objects)
    ("这张图片写了什么字", "ocr"),         # "这张图片"(describe) vs "写了什么"(ocr)
    ("讲讲这张图片的位置关系", "spatial"),  # "讲讲"(describe) vs "位置关系"(spatial)
    ("这张图片是谁画的", "provenance"),    # "这张图片"(describe) vs "谁画的"(provenance)
    ("有多少个元素", "objects"),          # "多少"+"元素"(objects)
    ("这些识别结果有多可靠", "confidence"), # "有多可靠"(confidence)
    ("谁做的图里写了啥字", "provenance"),  # "谁做的"(prov) vs "啥字"(ocr) -> prov在前
    ("杯子上面吗有多少个", "spatial"),     # "上面吗"(spatial) vs "多少"(objects) -> spatial在前
    ("描述一下这张图片", "describe"),      # 原词"描述"仍生效
    ("图中有哪些文字", "ocr"),            # "哪些"(objects) vs "文字"(ocr) -> ocr在前
    ("图里有几个杯子在哪里", "spatial"),   # "几个"(objects) vs "在哪里"(spatial) -> spatial在前
    ("这些结果可信度高吗", "confidence"),  # "可信吗"变体 + 原词"可信度"
    ("总结一下谁画的", "provenance"),     # "总结"(describe) vs "谁画的"(prov) -> prov在前
]


def run(title, cases):
    print(f"=== {title} ===")
    ok = 0
    for q, expected in cases:
        got = classify_intent(q)
        hit = got == expected
        ok += hit
        print(f"[{'OK' if hit else 'FAIL'}] {q:<28} 期望={expected:<11} 实得={got}")
    print(f"--- 命中 {ok}/{len(cases)} ---\n")
    return ok, len(cases)


def main():
    n1, t1 = run("V2 点名10问（上轮落all，现应命中具体意图）", NAMED10)
    n2, t2 = run("V3 消歧15用例", DISAMBIG)
    print(f"=== 总计: 点名 {n1}/{t1}, 消歧 {n2}/{t2} ===")
    return 0 if (n1 == t1 and n2 == t2) else 1


if __name__ == "__main__":
    raise SystemExit(main())
