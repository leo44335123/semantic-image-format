"""FastRead v1.0 — reading-side "AI 快速消费协议" for SIF v1.

Pure standard library. This module is a *new overlay*: it never modifies
sif_core.py / build_prompt.py / SPEC.md, and never calls a real LLM API.

Core idea
---------
A SIF file carries a full semantic layer. Feeding that whole layer into a
model for every question wastes context. FastRead classifies the question
into one intent, returns only the mapped field slice, and honestly marks
every field that was dropped for low confidence or token budget as
``needs_pixel_fallback`` — i.e. "语义不可信/不可得，请回看像素".

IMPORTANT — token numbers in this file are ESTIMATES, NOT a real tokenizer.
``estimate_tokens`` uses an explicit近似口径: CJK 字符按 1.5、其余按 0.3
累加后向上取整。它是估算值，不可当作任何真实模型的实际 token 计数。
"""

import json
import math

# ---- intent vocabulary -------------------------------------------------------
VALID_INTENTS = (
    "describe", "objects", "ocr", "spatial", "provenance", "confidence", "all",
)

# 关键词规则：中英文都覆盖。按优先级从高到低匹配，命中即返回，否则软降级 all。
# 高优先级放前面是为了消歧（例如 "写了什么文字" 同时含 "什么" 与 "文字"）。
INTENT_RULES = (
    ("confidence", (
        "置信度", "可信度", "把握", "可靠", "确定程度", "置信",
        "confidence", "confident", "reliable", "certainty", "how sure",
        # P2 口语同义词（QA-FR-001）：只追加，原词与规则顺序不变
        "可信吗", "可靠吗", "准吗", "有多大把握", "有多可靠",
    )),
    ("provenance", (
        "来源", "溯源", "管线", "模型", "生成时间", "识别时间", "谁生成", "元数据",
        "provenance", "pipeline", "model", "generated", "generator", "metadata",
        "source", "who made",
        # P2 口语同义词（QA-FR-001）：只追加，原词与规则顺序不变
        "谁画的", "谁做的", "谁创作", "谁做的图",
    )),
    ("spatial", (
        "位置关系", "空间关系", "相对位置", "左右", "上方", "下方", "前后", "方位",
        "关系", "在哪里", "spatial", "relation", "relative", "left of", "right of",
        "above", "below", "where is",
        # P2 口语同义词（QA-FR-001）：只追加，原词与规则顺序不变
        "上面吗", "下面吗", "左边吗", "右边吗", "前面吗", "后面吗", "碟子上面",
    )),
    ("ocr", (
        "文字", "文本", "字样", "写了什么", "写着", "招牌", "标语", "识别文字",
        "ocr", "text", "words", "read the text", "what does it say",
        # P2 口语同义词（QA-FR-001）：只追加，原词与规则顺序不变
        "写的啥字", "写的字", "上面写的", "写的啥", "啥字", "写的文字",
    )),
    ("objects", (
        "物体", "对象", "目标", "有哪些东西", "什么东西", "检测", "物件", "物品",
        "object", "objects", "items", "detect", "what is in the picture",
        # P2 口语同义词（QA-FR-001）：只追加，原词与规则顺序不变
        "几个", "多少个", "有几", "多少", "数数", "有哪些", "哪些",
        "列举", "列出", "元素", "东西",
    )),
    ("describe", (
        "描述", "概括", "总结", "画面", "场景", "什么", "什么样", "内容",
        "describe", "description", "summarize", "summary", "overview",
        "what is this", "tell me about",
        # P2 口语同义词（QA-FR-001）：只追加，原词与规则顺序不变
        "讲讲", "讲一下", "说一说", "这张图片", "讲讲这张",
    )),
)

SLICED_KEYS = (
    "intent", "data_status", "fields", "needs_pixel_fallback",
    "token_estimate", "truncated_by_budget",
)

# token 预算裁剪优先级：从低到高（先裁 detailed，最后才动 caption.short）。
BUDGET_ORDER = (
    "caption.detailed",
    "visual_style",
    "spatial_relations",
    "ocr",
    "objects",
    "caption.short",
    "caption.tags",
    "caption.confidence",
    "other_fields",
)


# ---- intent classification ---------------------------------------------------
def classify_intent(question):
    """自然语言问题 -> 意图枚举；无法判定软降级为 ``all``，永不抛异常。"""
    try:
        if not isinstance(question, str) or not question.strip():
            return "all"
        lowered = question.lower()
        for intent, keywords in INTENT_RULES:
            for keyword in keywords:
                if keyword.lower() in lowered:
                    return intent
        return "all"
    except Exception:
        # 软降级纪律：任何异常都不得冒泡到调用方。
        return "all"


# ---- token estimate (估算，非真实 tokenizer) ---------------------------------
def _is_cjk(character):
    return (
        "\u3400" <= character <= "\u4dbf"
        or "\u4e00" <= character <= "\u9fff"
        or "\uf900" <= character <= "\ufaff"
    )


def estimate_tokens(value):
    """估算 token 数，**非真实 tokenizer**。

    口径（明确写定，便于复现）：把 value 序列化为紧凑 JSON 字符串后逐字符统计，
    CJK 字符按 1.5、其余字符按 0.3 累加，最后向上取整。仅用于切片间的相对比较，
    不代表任何真实模型的实际 token 计数。
    """
    if isinstance(value, str):
        text = value
    else:
        try:
            text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        except (TypeError, ValueError):
            text = str(value)
    total = 0.0
    for character in text:
        total += 1.5 if _is_cjk(character) else 0.3
    return int(math.ceil(total))


# ---- gating helpers ----------------------------------------------------------
def _confidence_of(entry):
    if not isinstance(entry, dict):
        return None
    value = entry.get("confidence")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(float(value)):
        return None
    return float(value)


def _fmt_confidence(value):
    return f"{value:.2f}"


def _gate_fields(fields, min_confidence):
    """裁掉低于阈值的识别条目，返回被裁路径列表（不改动输入的语义原对象）。

    路径格式示例：``objects[1].confidence=0.62`` —— 让 AI 明确知道该字段
    语义不可信，若问题依赖它必须回看像素。
    """
    dropped = []

    caption = fields.get("caption")
    if isinstance(caption, dict):
        caption_conf = _confidence_of(caption)
        if caption_conf is not None and caption_conf < min_confidence:
            for key in ("detailed", "tags"):
                if key in caption:
                    del caption[key]
            dropped.append(f"caption.confidence={_fmt_confidence(caption_conf)}")

    style = fields.get("visual_style")
    style_conf = _confidence_of(style)
    if style_conf is not None and style_conf < min_confidence:
        del fields["visual_style"]
        dropped.append(f"visual_style.confidence={_fmt_confidence(style_conf)}")

    objects = fields.get("objects")
    if isinstance(objects, list):
        kept = []
        for index, obj in enumerate(objects):
            conf = _confidence_of(obj)
            if conf is not None and conf < min_confidence:
                category = obj.get("category", "") if isinstance(obj, dict) else ""
                dropped.append(
                    f"objects[{index}].confidence={_fmt_confidence(conf)}"
                    + (f"（category={category}）" if category else "")
                )
            else:
                kept.append(obj)
        fields["objects"] = kept

    ocr = fields.get("ocr")
    if isinstance(ocr, dict) and isinstance(ocr.get("texts"), list):
        kept_texts = []
        for index, text in enumerate(ocr["texts"]):
            conf = _confidence_of(text)
            if conf is not None and conf < min_confidence:
                dropped.append(f"ocr.texts[{index}].confidence={_fmt_confidence(conf)}")
            else:
                kept_texts.append(text)
        fields["ocr"]["texts"] = kept_texts

    relations = fields.get("spatial_relations")
    if isinstance(relations, list):
        kept_relations = []
        for index, relation in enumerate(relations):
            conf = _confidence_of(relation)
            if conf is not None and conf < min_confidence:
                dropped.append(
                    f"spatial_relations[{index}].confidence={_fmt_confidence(conf)}"
                )
            else:
                kept_relations.append(relation)
        fields["spatial_relations"] = kept_relations

    for group in ("persons", "faces"):
        items = fields.get(group)
        if isinstance(items, list):
            kept_items = []
            for index, item in enumerate(items):
                conf = _confidence_of(item)
                if conf is not None and conf < min_confidence:
                    dropped.append(f"{group}[{index}].confidence={_fmt_confidence(conf)}")
                else:
                    kept_items.append(item)
            fields[group] = kept_items

    return dropped


def _collect_all_low_confidence(semantic, min_confidence):
    """confidence 意图用：跨全部分组收集低置信度路径（全量回退边界）。"""
    paths = []
    candidates = []

    caption = semantic.get("caption")
    if isinstance(caption, dict):
        candidates.append(("caption.confidence", _confidence_of(caption)))

    objects = semantic.get("objects")
    if isinstance(objects, list):
        for index, obj in enumerate(objects):
            candidates.append((f"objects[{index}].confidence", _confidence_of(obj)))

    ocr = semantic.get("ocr")
    if isinstance(ocr, dict) and isinstance(ocr.get("texts"), list):
        for index, text in enumerate(ocr["texts"]):
            candidates.append((f"ocr.texts[{index}].confidence", _confidence_of(text)))

    style = semantic.get("visual_style")
    candidates.append(("visual_style.confidence", _confidence_of(style)))

    relations = semantic.get("spatial_relations")
    if isinstance(relations, list):
        for index, relation in enumerate(relations):
            candidates.append(
                (f"spatial_relations[{index}].confidence", _confidence_of(relation))
            )

    depth = semantic.get("depth")
    candidates.append(("depth.confidence", _confidence_of(depth)))

    for group in ("persons", "faces"):
        items = semantic.get(group)
        if isinstance(items, list):
            for index, item in enumerate(items):
                candidates.append((f"{group}[{index}].confidence", _confidence_of(item)))

    for path, value in candidates:
        if value is not None:
            if value < min_confidence:
                paths.append(f"{path}={_fmt_confidence(value)}")
    return paths


def _confidence_summary(semantic, min_confidence):
    """各字段 confidence 汇总表（含低置信度项，供 confidence 意图完整展示）。"""
    rows = []
    caption = semantic.get("caption")
    if isinstance(caption, dict) and _confidence_of(caption) is not None:
        rows.append({"path": "caption.confidence", "confidence": _confidence_of(caption)})
    objects = semantic.get("objects")
    if isinstance(objects, list):
        for index, obj in enumerate(objects):
            value = _confidence_of(obj)
            if value is not None:
                rows.append({
                    "path": f"objects[{index}].confidence",
                    "category": obj.get("category") if isinstance(obj, dict) else None,
                    "confidence": value,
                })
    ocr = semantic.get("ocr")
    if isinstance(ocr, dict) and isinstance(ocr.get("texts"), list):
        for index, text in enumerate(ocr["texts"]):
            value = _confidence_of(text)
            if value is not None:
                rows.append({
                    "path": f"ocr.texts[{index}].confidence",
                    "content": text.get("content") if isinstance(text, dict) else None,
                    "confidence": value,
                })
    style = semantic.get("visual_style")
    if _confidence_of(style) is not None:
        rows.append({"path": "visual_style.confidence", "confidence": _confidence_of(style)})
    relations = semantic.get("spatial_relations")
    if isinstance(relations, list):
        for index, relation in enumerate(relations):
            value = _confidence_of(relation)
            if value is not None:
                rows.append({
                    "path": f"spatial_relations[{index}].confidence",
                    "confidence": value,
                })
    depth = semantic.get("depth")
    if _confidence_of(depth) is not None:
        rows.append({"path": "depth.confidence", "confidence": _confidence_of(depth)})
    for row in rows:
        row["below_threshold"] = row["confidence"] < min_confidence
    return rows


# ---- field mapping -----------------------------------------------------------
def _extract_fields(semantic, intent):
    """按意图映射表取出字段；返回 (fields, extra_fallback_paths)。"""
    fields = {}
    extra = []

    if intent == "describe":
        caption = semantic.get("caption")
        if isinstance(caption, dict):
            fields["caption"] = {
                key: json.loads(json.dumps(caption[key], ensure_ascii=False))
                for key in ("short", "detailed", "tags", "confidence")
                if key in caption
            }
        style = semantic.get("visual_style")
        if isinstance(style, dict):
            fields["visual_style"] = json.loads(json.dumps(style, ensure_ascii=False))

    elif intent == "objects":
        objects = semantic.get("objects")
        if isinstance(objects, list):
            fields["objects"] = [
                {
                    key: json.loads(json.dumps(obj[key], ensure_ascii=False))
                    for key in ("category", "confidence", "bbox_2d", "attributes")
                    if key in obj
                }
                for obj in objects if isinstance(obj, dict)
            ]

    elif intent == "ocr":
        ocr = semantic.get("ocr")
        if isinstance(ocr, dict) and isinstance(ocr.get("texts"), list):
            fields["ocr"] = {
                "texts": json.loads(json.dumps(ocr["texts"], ensure_ascii=False))
            }

    elif intent == "spatial":
        relations = semantic.get("spatial_relations")
        if isinstance(relations, list):
            fields["spatial_relations"] = json.loads(
                json.dumps(relations, ensure_ascii=False)
            )
        objects = semantic.get("objects")
        if isinstance(objects, list):
            fields["objects"] = [
                {
                    key: json.loads(json.dumps(obj[key], ensure_ascii=False))
                    for key in ("id", "category", "bbox_2d")
                    if key in obj
                }
                for obj in objects if isinstance(obj, dict)
            ]

    elif intent == "provenance":
        provenance = semantic.get("provenance")
        if isinstance(provenance, dict):
            fields["provenance"] = json.loads(json.dumps(provenance, ensure_ascii=False))
        extensions = semantic.get("extensions")
        if isinstance(extensions, dict) and "x_ai_encoding" in extensions:
            fields["x_ai_encoding"] = json.loads(
                json.dumps(extensions["x_ai_encoding"], ensure_ascii=False)
            )

    elif intent == "confidence":
        fields["confidence_summary"] = []  # 由 slice_semantic 填充（依赖阈值）

    elif intent == "all":
        fields = json.loads(json.dumps(semantic, ensure_ascii=False))

    return fields, extra


# ---- budget trimming ---------------------------------------------------------
def _remove_unit(fields, label):
    """按 BUDGET_ORDER 中的一个标签裁掉一块；返回是否真的裁掉了东西。

    只删键不改类型，因此裁完仍是合法 dict，不会破坏下游渲染与 JSON 序列化。
    """
    if label == "caption.detailed":
        caption = fields.get("caption")
        if isinstance(caption, dict) and "detailed" in caption:
            del caption["detailed"]
            return True
        return False
    if label == "caption.short":
        caption = fields.get("caption")
        if isinstance(caption, dict) and "short" in caption:
            del caption["short"]
            return True
        return False
    if label == "caption.tags":
        caption = fields.get("caption")
        if isinstance(caption, dict) and "tags" in caption:
            del caption["tags"]
            return True
        return False
    if label == "caption.confidence":
        caption = fields.get("caption")
        if isinstance(caption, dict) and "confidence" in caption:
            del caption["confidence"]
            return True
        return False
    if label in ("visual_style", "spatial_relations", "ocr", "objects"):
        return fields.pop(label, None) is not None
    if label == "other_fields":
        if not fields:
            return False
        for key in list(fields.keys()):
            del fields[key]
        return True
    return False


def _apply_budget(fields, max_tokens, fallback):
    """超预算时按优先级从低到高裁剪；返回 truncated_by_budget。"""
    if max_tokens is None:
        return False
    if not isinstance(max_tokens, int) or isinstance(max_tokens, bool) or max_tokens < 0:
        return False
    if estimate_tokens(fields) <= max_tokens:
        return False

    truncated = True
    for label in BUDGET_ORDER:
        if estimate_tokens(fields) <= max_tokens:
            break
        if _remove_unit(fields, label):
            fallback.append(f"{label}（token预算裁剪）")
    if estimate_tokens(fields) > max_tokens:
        fallback.append("全部可裁字段已裁剪仍超预算（token预算裁剪，估算值）")
    return truncated


# ---- public API --------------------------------------------------------------
def slice_semantic(semantic, intent, min_confidence=0.7, max_tokens=None):
    """按意图返回紧凑字段切片。

    返回 dict 的键固定为 ``SLICED_KEYS``：
    intent / data_status / fields / needs_pixel_fallback /
    token_estimate / truncated_by_budget。

    ``needs_pixel_fallback`` 列出因低置信度或 token 预算被裁掉的字段路径，
    是「免像素」承诺的诚实边界：问题若依赖这些字段，必须回看像素。
    """
    normalized = intent if intent in VALID_INTENTS else "all"
    if not isinstance(semantic, dict):
        semantic = {}

    extensions = semantic.get("extensions")
    data_status = "未声明"
    if isinstance(extensions, dict):
        notice = extensions.get("x_demo_notice")
        if isinstance(notice, dict) and notice.get("data_status") is not None:
            data_status = notice["data_status"]

    fields, extra = _extract_fields(semantic, normalized)
    fallback = list(extra)

    if normalized == "confidence":
        fields["confidence_summary"] = _confidence_summary(semantic, min_confidence)
        fallback.extend(_collect_all_low_confidence(semantic, min_confidence))
    else:
        fallback.extend(_gate_fields(fields, min_confidence))

    truncated = _apply_budget(fields, max_tokens, fallback)

    return {
        "intent": normalized,
        "data_status": data_status,
        "fields": fields,
        "needs_pixel_fallback": fallback,
        "token_estimate": estimate_tokens(fields),
        "truncated_by_budget": truncated,
    }


def render_fast_prompt(sliced):
    """把切片渲染成给 AI 的极简中文文本（纯拼装，零 API 调用）。"""
    if not isinstance(sliced, dict):
        sliced = {}

    status = sliced.get("data_status") or "未声明"
    intent = sliced.get("intent", "all")
    fields = sliced.get("fields", {})
    fallback = sliced.get("needs_pixel_fallback") or []

    lines = []
    # 数据声明放在最开头：示例/虚构场景显式写出，不允许伪装成真实识别。
    if status == "未声明":
        lines.append("【数据声明】该语义层未声明数据来源状态（数据不足），不得视为真实识别结果。")
    else:
        lines.append(
            f"【数据声明】本语义层识别结果为「{status}」，仅用于演示格式与读取流程，"
            "不代表任何真实 AI 识别结果。"
        )
    lines.append("# 随图语义层 · FastRead 精确切片")
    lines.append("说明：仅据随图语义作答，无需读像素。")
    lines.append(f"【判定意图】{intent}")
    lines.append("【字段切片】")
    lines.append(json.dumps(fields, ensure_ascii=False, indent=2))

    confidence_fallback = [
        item for item in fallback if "（token预算裁剪）" not in item
    ]
    budget_fallback = [
        item for item in fallback if "（token预算裁剪）" in item
    ]
    if confidence_fallback:
        lines.append("以下字段置信度不足，若问题依赖它们请回看像素：")
        lines.extend(f"- {item}" for item in confidence_fallback)
    if budget_fallback:
        lines.append(
            "以下字段因 token 预算被裁剪（估算），若问题依赖它们请回看像素或提高 --max-tokens："
        )
        lines.extend(f"- {item}" for item in budget_fallback)
    if sliced.get("truncated_by_budget"):
        lines.append(
            "【裁剪状态】已按 token 预算裁剪；token 为估算值（非真实 tokenizer），"
            f"当前估算 token={sliced.get('token_estimate')}。"
        )
    return "\n".join(lines)


# ---- bench helpers -----------------------------------------------------------
BENCH_INTENTS = (
    "describe", "objects", "ocr", "spatial", "provenance", "confidence",
)


def bench_compare(semantic, full_prompt_text, intents=BENCH_INTENTS,
                  min_confidence=0.7):
    """生成效率对比行：全量 build_prompt 文本 vs 各意图切片。

    字符数为精确字符数；token 一律为 ``estimate_tokens`` 的估算值，
    **非真实 tokenizer**。
    """
    full_chars = len(full_prompt_text)
    full_tokens = estimate_tokens(full_prompt_text)
    rows = [{
        "scope": "全量",
        "intent": "v1 prompt",
        "chars": full_chars,
        "token_estimate": full_tokens,
        "compression": 1.0,
    }]
    for intent in intents:
        sliced = slice_semantic(semantic, intent, min_confidence=min_confidence)
        # 与 token_estimate 使用同一份紧凑 JSON 文本，保证两列可比。
        text = json.dumps(
            sliced["fields"], ensure_ascii=False, separators=(",", ":")
        )
        chars = len(text)
        rows.append({
            "scope": "切片",
            "intent": intent,
            "chars": chars,
            "token_estimate": sliced["token_estimate"],
            "compression": round(full_chars / chars, 2) if chars else 0.0,
        })
    return rows


def format_bench_table(rows):
    """把 bench_compare 的行渲染为 Markdown 表格文本。"""
    lines = [
        "| 口径 | 意图 | 字符数 | 估算 token | 压缩比（全量字符/切片字符） |",
        "|---|---|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            f"| {row['scope']} | {row['intent']} | {row['chars']} | "
            f"{row['token_estimate']} | {row['compression']:.2f}x |"
        )
    lines.append("")
    lines.append("注：token 为估算值（CJK 字符按 1.5、其余按 0.3 近似后向上取整），非真实 tokenizer。")
    lines.append("注：切片字符数按其 fields 的紧凑 JSON 统计（与 token 估算同一份文本）；")
    lines.append("    全量字符数按 build_prompt 完整文本统计，压缩比 = 全量字符数 / 切片字符数。")
    return "\n".join(lines)
