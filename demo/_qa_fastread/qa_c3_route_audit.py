"""QA 独立量化：待评估现象——常见中文问法落 all 的比例与性质。
QA 自列一份"普通用户可能怎么问"的语料，按语义可判定性人工标注 should_be，
统计 classify_intent 落 all 的情况，区分：
  - 语义可判定却落 all（路由缺口，损耗效率但答案不错）
  - 真正无法判定落 all（合法降级）
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from fast_read import classify_intent  # noqa: E402

# (问法, 语义上应属意图, 是否语义可判定)
CORPUS = [
    ("描述一下这张图", "describe", True),
    ("这张图讲了什么", "describe", True),
    ("给我讲讲这张图片", "describe", True),
    ("画面里大概是什么情况", "describe", True),
    ("总结图片内容", "describe", True),
    ("图中有几个杯子", "objects", True),
    ("有几个杯子？", "objects", True),
    ("有哪些元素", "objects", True),
    ("图里都有啥东西", "objects", True),
    ("能识别出什么物件吗", "objects", True),
    ("数数看有几个盘子和杯子", "objects", True),
    ("谁画的", "provenance", True),
    ("谁生成的这张图", "provenance", True),
    ("这是什么模型做的", "provenance", True),
    ("用的什么生成管线", "provenance", True),
    ("图片上写的啥字", "ocr", True),
    ("上面的文字是什么", "ocr", True),
    ("能读到什么标语", "ocr", True),
    ("杯子在碟子上面吗", "spatial", True),
    ("左边那个是什么", "spatial", True),
    ("两个物体的相对位置", "spatial", True),
    ("识别把握有多大", "confidence", True),
    ("这些结果可信吗", "confidence", True),
    ("这图真的假的呀", None, False),  # 真正无法判定/越界
    ("asdf 随便敲的", None, False),
]

gap = []       # 语义可判定却落 all
legit_all = [] # 真无法判定落 all
hit = 0
determinable = 0
for q, should, is_det in CORPUS:
    got = classify_intent(q)
    if is_det:
        determinable += 1
    if got == "all":
        if is_det:
            gap.append((q, should))
        else:
            legit_all.append(q)
    else:
        hit += 1

print(f"语料总数={len(CORPUS)}  命中具体意图={hit}  落 all={len(gap)+len(legit_all)}")
print(f"其中语义可判定={determinable}")
print(f"落 all 中：路由缺口(语义可判定却落all)={len(gap)}  合法降级(真无法判定)={len(legit_all)}")
print(f"可判定问法的路由命中率={hit}/{determinable}={hit/determinable:.1%}")
print("\n--- 路由缺口明细（效率损耗，但 all 返回全量，答案不会错）---")
for q, should in gap:
    print(f"  [{should:<11}] {q}")
print("\n--- 合法降级明细（无法判定，all 兜底正确）---")
for q in legit_all:
    print(f"  {q}")
