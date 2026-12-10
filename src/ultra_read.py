"""UltraRead 微语义卡读取层（纯叠加，不改动 SIF v1 语义层与任何既有限制）。

设计要点
--------
* 所有卡片都从 semantic 字段**程序化派生**，不把示例答案当字符串常量。
* token 用真实 tokenizer (tiktoken / o200k_base) 计数；不可用时 SystemExit 硬失败。
* ratio 分母固定为 build_prompt(semantic) 的真 token（全量语义层）。
* 数据声明、token 方法、诚实边界随输出一起落盘。

本模块不读取图片像素、不调用任何外部 API、不修改任何既有文件。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

# ---- 真实 tokenizer：不可用则硬失败，绝不静默退化成字符估算 ----------------------
try:
    import tiktoken
except Exception as exc:  # pragma: no cover - 环境缺依赖时走硬失败
    sys.stderr.write(
        "[UltraRead] 缺少 tiktoken，无法进行真实 token 计数；"
        "拒绝用字符估算冒充。请安装 tiktoken 后重试。原始错误: %s\n" % exc
    )
    raise SystemExit(3)

# build_prompt 是同目录既有文件；把 src 加入 sys.path 以支持 import 与脚本两种用法
_SRC = Path(__file__).resolve().parent
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))
from build_prompt import build_prompt  # noqa: E402  (分母来源，只读调用)

BASE = _SRC.parent
DEMO = BASE / "demo"
ENCODING_NAME = "o200k_base"
DATA_STATUS = "示例/虚构"
TOKEN_METHOD = "tiktoken o200k_base (real tokenizer)"

# 诚实边界逐条复用（JSON 顶层与 T21 文档共用同一组文字）
CLAIM_BOUNDARY = [
    "信息论硬顶：完整图意需 27 token（约 31x），纯工程压缩无法突破；"
    "不得宣称「完整知道图内容还 50x」。50x 以上只可能出现在丢信息的卡上。",
    "50–100x 的代价是信息量减少：L0/L1 只保留关键词或单一意图答案，不是全量语义；"
    "ratio 越高信息越少，二者不可兼得。",
    "旧估算 vs 真实分列：旧 3.37x 是字符比估算，本轮是 tiktoken o200k_base 真 token；"
    "两者口径不同，不可混用、不可相加。",
    "不接 API、语义示例虚构：所有卡片源自 demo 虚构语义，不代表真实识别结果；"
    "推理延迟 / 准确率 / 费用数据不足，本轮不给出任何数字。",
    "视觉侧跨口径不可换算费用：图像 patch 数（64px=4 / 512px=256）只是 OpenAI 官方"
    " patch 规则的建模乘数，属「乘数前、非费用」，不可与 token 直接相加或换算费用。",
]

_ENC_CACHE = {}


def _get_encoding(name):
    if name not in _ENC_CACHE:
        try:
            _ENC_CACHE[name] = tiktoken.get_encoding(name)
        except Exception as exc:
            raise SystemExit(
                "[UltraRead] tiktoken 编码 %s 加载失败（拒绝估算退化）：%s" % (name, exc)
            )
    return _ENC_CACHE[name]


def count_tokens(text, encoding_name="o200k_base"):
    """真实 token 计数。tiktoken 不可用/编码不可加载时 SystemExit 硬失败。"""
    if not isinstance(text, str):
        text = str(text)
    return len(_get_encoding(encoding_name).encode(text))


# ---- 中文标签映射（映射缺失回退原英文串并标注，绝不凭空造词）----------------------
_ZH_LABEL = {
    "cup": "杯", "table": "桌", "saucer": "杯碟", "steam": "热气", "indoor": "室内",
    "ceramic": "陶瓷", "white": "白", "wood": "木", "glass": "玻璃", "metal": "金属",
    "black": "黑", "red": "红", "blue": "蓝", "with_handle": "带把",
    "coffee_cup": "咖啡杯", "cat": "猫", "dog": "狗", "person": "人", "window": "窗",
    "plant": "植物", "lamp": "灯", "chair": "椅",
}
# 视觉前缀只取颜色/材质，按此固定优先级拼在类别前（保证 cup -> 白瓷杯）
_PREFIX_ATTRS = ("white", "black", "red", "blue", "ceramic", "wood", "glass", "metal")
# keywords 用短属性标签（瓷/白），与 full tokens 的「陶瓷」区分，保证紧凑
_ZH_KEYWORD_ATTR = {
    "white": "白", "black": "黑", "red": "红", "blue": "蓝",
    "ceramic": "瓷", "wood": "木", "glass": "玻璃", "metal": "金属",
}
# 极简图意用口语化短标签
_ZH_MINI_LABEL = {
    "cup": "杯", "table": "桌子", "saucer": "带碟", "steam": "冒热气",
    "indoor": "室内", "coffee_cup": "咖啡杯", "cat": "猫", "dog": "狗",
}
_SCENE_TAGS = {"indoor", "outdoor"}  # 极简图意略过场景标签，聚焦主体与动作
_PREDICATE_ZH = {
    "on": "在…上", "above": "在…上方", "under": "在…下", "below": "在…下方",
    "left_of": "在…左侧", "right_of": "在…右侧", "inside": "在…内部",
    "behind": "在…后方", "in_front_of": "在…前方", "near": "靠近", "holding": "持有",
}


def _label(raw, table=None):
    """映射中文；缺失则回退原英文串并显式标注，不凭空造词。"""
    if not isinstance(raw, str) or not raw:
        return "未知"
    table = _ZH_LABEL if table is None else table
    if raw in table:
        return table[raw]
    return "%s(未映射)" % raw


def _caption(semantic):
    cap = semantic.get("caption")
    return cap if isinstance(cap, dict) else {}


def _object_rows(semantic):
    rows = []
    objects = semantic.get("objects")
    if isinstance(objects, list):
        for obj in objects:
            if not isinstance(obj, dict):
                continue
            attrs = obj.get("attributes")
            rows.append({
                "id": obj.get("id"),
                "category": obj.get("category"),
                "confidence": obj.get("confidence"),
                "attributes": [str(a) for a in attrs] if isinstance(attrs, list) else [],
            })
    return rows


def _tags(semantic):
    tags = _caption(semantic).get("tags")
    return [str(t) for t in tags] if isinstance(tags, list) else []


# ---- L0 微卡：四种风格，全部程序化派生 ------------------------------------------
def _micro_keywords(semantic):
    parts = []
    for row in _object_rows(semantic):
        prefix = "".join(
            _ZH_KEYWORD_ATTR[a] for a in _PREFIX_ATTRS
            if a in row["attributes"] and a in _ZH_KEYWORD_ATTR
        )
        parts.append(prefix + _label(row["category"]))
    seen = {r["category"] for r in _object_rows(semantic)}
    for tag in _tags(semantic):
        if tag not in seen:
            parts.append(_label(tag))
    return " ".join(parts)


def _micro_minimal(semantic):
    parts = []
    rows = _object_rows(semantic)
    for row in rows:
        prefix = "".join(
            _ZH_LABEL[a] for a in ("white", "black", "red", "blue")
            if a in row["attributes"] and a in _ZH_LABEL
        )
        parts.append(prefix + _label(row["category"], _ZH_MINI_LABEL))
    seen = {r["category"] for r in rows}
    for tag in _tags(semantic):
        if tag not in seen and tag not in _SCENE_TAGS:
            parts.append(_label(tag, _ZH_MINI_LABEL))
    return "".join(parts)


def _micro_structured(semantic):
    segs = []
    for row in _object_rows(semantic):
        attrs = [a for a in row["attributes"] if a in _PREFIX_ATTRS]
        seg = str(row["category"])
        if attrs:
            seg += ":" + ",".join(attrs)
        segs.append(seg)
    seen = {r["category"] for r in _object_rows(semantic)}
    for tag in _tags(semantic):
        if tag not in seen:
            segs.append(tag)
    return " | ".join(segs)


def _micro_tags_relation(semantic):
    rows = _object_rows(semantic)
    by_id = {r["id"]: r["category"] for r in rows}
    segs = []
    relations = semantic.get("spatial_relations")
    if isinstance(relations, list):
        for rel in relations:
            if not isinstance(rel, dict):
                continue
            subj = by_id.get(rel.get("subject_id"), rel.get("subject_id"))
            obj = by_id.get(rel.get("object_id"), rel.get("object_id"))
            pred = rel.get("predicate", "other")
            segs.append("%s %s %s" % (subj, pred, obj))
    seen = {r["category"] for r in rows}
    for tag in _tags(semantic):
        if tag not in seen:
            segs.append(str(tag))
    return ", ".join(segs)


_MICRO_BUILDERS = {
    "keywords": _micro_keywords,
    "minimal": _micro_minimal,
    "structured": _micro_structured,
    "tags_relation": _micro_tags_relation,
}


def derive_micro_card(semantic, style="keywords"):
    """L0 微卡：从 semantic 字段派生；style ∈ keywords/minimal/structured/tags_relation。"""
    key = str(style).strip().lower()
    if key not in _MICRO_BUILDERS:
        raise ValueError("未知 micro style: %s（支持 %s）" % (key, ", ".join(_MICRO_BUILDERS)))
    return _MICRO_BUILDERS[key](semantic)


# ---- L1 窄答案卡：六意图，全部从 semantic 字段派生 --------------------------------
def _answer_describe(semantic):
    rows = _object_rows(semantic)
    cat_set = {r["category"] for r in rows}
    # 场景标签 = tags 里未被当作物体类别的部分（程序化去重，不写死具体词）
    scene_tags = [_label(t) for t in _tags(semantic) if t not in cat_set]
    cats = [_label(r["category"]) for r in rows]
    attrs = []
    for row in rows:
        for attr in row["attributes"]:
            zh = _ZH_LABEL.get(attr)
            if zh and zh not in attrs:
                attrs.append(zh)
    pieces = []
    if scene_tags:
        pieces.append("场景标签：" + "、".join(scene_tags))
    if cats:
        pieces.append("物体：" + "、".join(cats))
    if attrs:
        pieces.append("属性：" + "、".join(attrs))
    return "；".join(pieces)


def _answer_objects(semantic):
    return "、".join(_label(r["category"]) for r in _object_rows(semantic))


def _answer_ocr(semantic):
    ocr = semantic.get("ocr")
    texts = ocr.get("texts") if isinstance(ocr, dict) else None
    if not isinstance(texts, list):
        return ""
    return " ".join(
        str(t.get("content")) for t in texts
        if isinstance(t, dict) and t.get("content")
    )


def _answer_spatial(semantic):
    rows = _object_rows(semantic)
    by_id = {r["id"]: r["category"] for r in rows}
    segs = []
    relations = semantic.get("spatial_relations")
    if isinstance(relations, list):
        for rel in relations:
            if not isinstance(rel, dict):
                continue
            subj = _label(by_id.get(rel.get("subject_id")))
            obj = _label(by_id.get(rel.get("object_id")))
            pred = _PREDICATE_ZH.get(rel.get("predicate"), str(rel.get("predicate", "其他")))
            segs.append("%s%s%s" % (subj, pred, obj))
    return "，".join(segs)


def _answer_provenance(semantic):
    prov = semantic.get("provenance")
    if not isinstance(prov, dict):
        return ""
    return "%s v%s" % (prov.get("pipeline_name", "未知管线"), prov.get("pipeline_version", "未知版本"))


def _answer_confidence(semantic):
    values = []
    cap = _caption(semantic)
    if isinstance(cap.get("confidence"), (int, float)) and not isinstance(cap["confidence"], bool):
        values.append(float(cap["confidence"]))
    for row in _object_rows(semantic):
        if isinstance(row["confidence"], (int, float)) and not isinstance(row["confidence"], bool):
            values.append(float(row["confidence"]))
    ocr = semantic.get("ocr")
    texts = ocr.get("texts") if isinstance(ocr, dict) else None
    if isinstance(texts, list):
        for t in texts:
            if isinstance(t, dict) and isinstance(t.get("confidence"), (int, float)) \
                    and not isinstance(t["confidence"], bool):
                values.append(float(t["confidence"]))
    if not values:
        return "置信度数据不足"
    return "最低%.2f 最高%.2f 均值%.2f" % (
        min(values), max(values), sum(values) / len(values)
    )


_ANSWER_BUILDERS = {
    "describe": _answer_describe,
    "objects": _answer_objects,
    "ocr": _answer_ocr,
    "spatial": _answer_spatial,
    "provenance": _answer_provenance,
    "confidence": _answer_confidence,
}


def derive_answer_card(semantic, intent):
    """L1 窄答案卡：intent ∈ describe/objects/ocr/spatial/provenance/confidence。"""
    key = str(intent).strip().lower()
    if key not in _ANSWER_BUILDERS:
        raise ValueError("未知 intent: %s（支持 %s）" % (key, ", ".join(_ANSWER_BUILDERS)))
    return _ANSWER_BUILDERS[key](semantic)


def derive_full_card(semantic):
    """L2 完整图意卡 = caption.short 原文（信息论下限基线，不加工）。"""
    short = _caption(semantic).get("short")
    return short if isinstance(short, str) else ""


# ---- 基准：分母固定为 build_prompt 真 token --------------------------------------
def bench_ultra(semantic):
    full_text = build_prompt(semantic)
    full_tokens = count_tokens(full_text)
    floor_text = derive_full_card(semantic)
    floor_tokens = count_tokens(floor_text)

    def pack(text):
        n = count_tokens(text)
        return {"text": text, "tokens": n, "ratio": round(full_tokens / n, 2) if n else None}

    result = {
        "full_chars": len(full_text),
        "full_tokens": full_tokens,
        "theoretical_floor_tokens": floor_tokens,
        "theoretical_floor_ratio": round(full_tokens / floor_tokens, 2) if floor_tokens else None,
        "L0_micro": {},
        "L1_answer": {},
        "L2_full": {},
    }
    for style in ("keywords", "minimal", "structured", "tags_relation"):
        result["L0_micro"][style] = pack(derive_micro_card(semantic, style))
    for intent in ("describe", "objects", "ocr", "spatial", "provenance", "confidence"):
        result["L1_answer"][intent] = pack(derive_answer_card(semantic, intent))
    result["L2_full"]["caption_short"] = pack(floor_text)
    return result


def _shell_timestamp():
    """时间戳只从 shell `date -Iseconds` 实取；取不到则如实标注，绝不手算/硬编码。"""
    try:
        out = subprocess.run(
            ["bash", "-lc", "date -Iseconds"],
            capture_output=True, text=True, timeout=10,
        )
        value = (out.stdout or "").strip()
        return value if value else "数据不足：shell date 未返回"
    except Exception as exc:
        return "数据不足：shell date 不可用（%s）" % exc


def _markdown(payload, bench):
    lines = [
        "# UltraRead 微语义卡 token 对比报告",
        "",
        "> 数据声明：%s；token 方法：%s。" % (DATA_STATUS, TOKEN_METHOD),
        "> 时间戳（shell `date -Iseconds` 实取）：%s" % payload["generated_at"],
        "> ratio 分母 = build_prompt(semantic) 真 token = %d（全量语义层）。" % bench["full_tokens"],
        "",
        "## 三层卡片 token 对比",
        "",
        "| 层级 | 风格/意图 | token | ratio（vs 全量） | 文本 |",
        "|---|---|---:|---:|---|",
    ]
    for layer, key in (("L0 微卡", "L0_micro"), ("L1 窄答案", "L1_answer"), ("L2 完整图意", "L2_full")):
        for name, item in bench[key].items():
            lines.append("| %s | %s | %d | %s | %s |" % (
                layer, name, item["tokens"],
                ("%.2fx" % item["ratio"]) if item["ratio"] is not None else "数据不足",
                item["text"].replace("|", "\\|"),
            ))
    lines += [
        "",
        "## 信息论天花板",
        "",
        "- 完整图意基线 caption.short = %d token，%d/%d = %sx（约 31x）。" % (
            bench["theoretical_floor_tokens"], bench["full_tokens"],
            bench["theoretical_floor_tokens"], bench["theoretical_floor_ratio"],
        ),
        "- 纯工程压缩无法突破该下限；50x 以上只能来自丢信息的 L0/L1 卡。",
        "",
        "## 诚实边界",
        "",
    ]
    lines += ["%d. %s" % (i, text) for i, text in enumerate(CLAIM_BOUNDARY, 1)]
    lines.append("")
    return "\n".join(lines)


def main():
    src = DEMO / "semantic.json"
    with src.open("r", encoding="utf-8") as fh:
        semantic = json.load(fh)

    bench = bench_ultra(semantic)
    payload = {
        "data_status": DATA_STATUS,
        "token_method": TOKEN_METHOD,
        "claim_boundary": CLAIM_BOUNDARY,
        "generated_at": _shell_timestamp(),
        "time_source": "shell date -Iseconds (运行时实取，非手算/硬编码)",
        "source_semantic": "demo/semantic.json",
        "ratio_denominator": "build_prompt(semantic) real tokens",
        "bench": bench,
    }
    out_json = DEMO / "ultraread_results.json"
    out_md = DEMO / "ultraread_report.md"
    with out_json.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    with out_md.open("w", encoding="utf-8") as fh:
        fh.write(_markdown(payload, bench))

    print("[UltraRead] full_tokens=%d floor=%dtok/%.2fx" % (
        bench["full_tokens"], bench["theoretical_floor_tokens"], bench["theoretical_floor_ratio"]))
    for style, item in bench["L0_micro"].items():
        print("  L0 %-14s %3d tok  %7.2fx  %s" % (style, item["tokens"], item["ratio"], item["text"]))
    for intent, item in bench["L1_answer"].items():
        print("  L1 %-14s %3d tok  %7.2fx  %s" % (intent, item["tokens"], item["ratio"], item["text"]))
    print("[UltraRead] written: %s , %s" % (out_json, out_md))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
