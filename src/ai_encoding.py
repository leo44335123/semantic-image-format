"""AI 生成意图智能编码 / 解码（SIF v1 纯叠加扩展，标准库实现）。

唯一写入路径：semantic["extensions"]["x_ai_encoding"]
唯一读取路径：semantic.get("extensions", {}).get("x_ai_encoding")

编码侧把「生成这张图时喂给生成器的是什么」写入上面这个块；解码侧把块内容
拼装成一段中文指令文本，供人/大模型直接消费。解码侧只把 decode_profile 当
纯文本模板消费，不发起任何网络请求、不读取任何凭据、不调用任何外部模型服务。

缺块、缺字段、版本过高、示例数据等场景一律软降级并给出中文说明：不抛
SchemaError、不崩溃、不猜测 seed / steps 等默认值。核心校验函数 sif_core
完全不感知本模块，兄弟扩展 x_demo_notice 原样保留。
"""

import copy
import math
import re

AI_EXT_KEY = "x_ai_encoding"
SUPPORTED_EXT_VERSION = "1.0.0"
INTENT_TYPE = "generation_intent"

SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
ISO8601_TZ_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)

VALID_DATA_STATUS = ("real", "example")
VALID_OUTPUT_FORMAT = ("markdown", "plain_text", "json", "bullets")


# ---- 编码侧：构造并挂载 x_ai_encoding ---------------------------------------
def build_ai_encoding_block(
    generation_intent,
    decode_profile,
    *,
    version=SUPPORTED_EXT_VERSION,
    intent_type=INTENT_TYPE,
    data_status="real",
    example_notice=None,
):
    """构造一个符合 T5 v1.0.0 的 x_ai_encoding 块（纯 dict，无副作用）。

    generation_intent 至少含 prompt / model{name,version} / generation_time；
    decode_profile 至少含 decode_instruction / target_model_prompt /
    output_expectation.description。本函数只做结构拼装，不改写调用方传入的
    子对象，也不为其填默认值：缺失字段就是缺失。
    """
    if not isinstance(generation_intent, dict):
        raise TypeError("generation_intent 必须是 dict")
    if not isinstance(decode_profile, dict):
        raise TypeError("decode_profile 必须是 dict")
    if data_status not in VALID_DATA_STATUS:
        raise ValueError(f"data_status 必须是 {VALID_DATA_STATUS} 之一")
    # 红线：example 必须有声明；声明须含"示例/虚构"字样。
    if data_status == "example":
        if not isinstance(example_notice, str) or "示例/虚构" not in example_notice:
            raise ValueError('data_status="example" 时 example_notice 必须含"示例/虚构"')

    block = {
        "version": version,
        "intent_type": intent_type,
        "generation_intent": copy.deepcopy(generation_intent),
        "decode_profile": copy.deepcopy(decode_profile),
        "data_status": data_status,
    }
    if example_notice is not None:
        block["example_notice"] = example_notice
    return block


def attach_ai_encoding(semantic, block):
    """把 block 挂到 semantic["extensions"]["x_ai_encoding"]，返回新 dict。

    - 兄弟扩展（如 x_demo_notice）深拷贝后原样保留；
    - 所有核心字段原样保留，一个字节不改；
    - 不修改入参 semantic，便于 selftest 做「前后核心字段相等」断言。
    """
    if not isinstance(semantic, dict):
        raise TypeError("semantic 必须是 dict")
    if not isinstance(block, dict):
        raise TypeError("block 必须是 dict")
    result = copy.deepcopy(semantic)
    extensions = result.get("extensions")
    if not isinstance(extensions, dict):
        extensions = {}
    extensions[AI_EXT_KEY] = copy.deepcopy(block)
    result["extensions"] = extensions
    return result


def encode_ai_intent(semantic, generation_intent, decode_profile, **kwargs):
    """一步完成「构造块 + 挂载块」，返回新 semantic dict。"""
    block = build_ai_encoding_block(generation_intent, decode_profile, **kwargs)
    return attach_ai_encoding(semantic, block)


def get_ai_encoding(semantic):
    """按 T5 唯一读取路径取块；任何异常形状都返回 None，不抛错。"""
    if not isinstance(semantic, dict):
        return None
    extensions = semantic.get("extensions")
    if not isinstance(extensions, dict):
        return None
    block = extensions.get(AI_EXT_KEY)
    return block if isinstance(block, dict) else None


# ---- 解码侧：纯文本拼装，绝不外联 -------------------------------------------
def _core_summary(semantic):
    """核心语义层摘要，用于缺 decode_profile 时退化输出。只读文本，不猜测。"""
    lines = []
    if not isinstance(semantic, dict):
        return ["（语义层不可用）"]

    caption = semantic.get("caption")
    if isinstance(caption, dict):
        short = caption.get("short")
        if isinstance(short, str) and short:
            lines.append(f"- 一句话描述 caption.short：{short}")
        detailed = caption.get("detailed")
        if isinstance(detailed, str) and detailed:
            lines.append(f"- 详细描述 caption.detailed：{detailed}")

    objects = semantic.get("objects")
    if isinstance(objects, list) and objects:
        categories = [
            obj.get("category")
            for obj in objects
            if isinstance(obj, dict) and obj.get("category")
        ]
        lines.append(
            "- 物体类别 objects[]："
            + ("、".join(str(item) for item in categories) if categories else "（未提供）")
        )
    else:
        lines.append("- 物体类别 objects[]：（无检测结果）")

    ocr = semantic.get("ocr")
    if isinstance(ocr, dict):
        texts = ocr.get("texts")
        if isinstance(texts, list) and texts:
            contents = [
                item.get("content")
                for item in texts
                if isinstance(item, dict) and item.get("content")
            ]
            if contents:
                lines.append(
                    "- 图中文字 ocr.texts[]：" + "、".join(f"「{text}」" for text in contents)
                )
    return lines or ["（核心语义层无可展示字段）"]


def _degrade_only(reason, semantic, question):
    """完全取不到块时的统一软降级文本：明确说明 + 核心语义摘要，退出码 0。"""
    lines = [
        "# AI 生成意图智能解码",
        "",
        f"【降级提示】该图未携带 AI 意图编码（或该编码不可用）：{reason}",
        "本图仍按 SIF v1 核心语义层正常读取；未猜测、未伪造任何生成参数，未调用任何外部服务。",
        "",
        "## 随图核心语义层摘要（供大模型免像素读取）",
    ]
    lines.extend(_core_summary(semantic))
    lines.append("")
    if isinstance(question, str) and question:
        lines.append(f"【问题】{question}")
        lines.append("请仅依据以上语义摘要作答，不要读取或推测图片像素。")
    else:
        lines.append("请仅依据以上语义摘要回答「图里有什么」，不要读取或推测图片像素。")
    return "\n".join(lines)


def _text_or_missing(value):
    return value if isinstance(value, str) and value else "（未记录）"


def decode_ai_intent_text(semantic, question=None):
    """semantic -> 中文解码文本。任何缺块/缺字段都软降级，绝不抛 SchemaError。

    覆盖 T5 §4.3 六种场景：缺 extensions / 缺 x_ai_encoding / 缺
    generation_intent / 缺 decode_profile / 版本 MAJOR 过高 / data_status=example。
    """
    if not isinstance(semantic, dict):
        return _degrade_only("语义层顶层不是 object", semantic, question)

    extensions = semantic.get("extensions")
    if not isinstance(extensions, dict):
        return _degrade_only("语义层缺少 extensions 对象", semantic, question)

    block = extensions.get(AI_EXT_KEY)
    if block is None:
        return _degrade_only("extensions 下缺少 x_ai_encoding 块", semantic, question)
    if not isinstance(block, dict):
        return _degrade_only("x_ai_encoding 块不是 object", semantic, question)

    notes = []

    # 版本：MAJOR 过高时仍读取共有字段，未知字段忽略；不解析失败。
    version = block.get("version")
    if not (isinstance(version, str) and SEMVER_RE.match(version)):
        notes.append(f"块版本字段缺失或非法（{version!r}），已按共有字段兼容读取")
    else:
        major = version.split(".")[0]
        supported_major = SUPPORTED_EXT_VERSION.split(".")[0]
        if major != supported_major:
            if major.isdigit() and supported_major.isdigit() and int(major) > int(supported_major):
                notes.append(
                    f"块版本 {version} 的 MAJOR 高于解码器支持的 {SUPPORTED_EXT_VERSION}，"
                    "仅尝试读取共有字段，未知字段已忽略"
                )
            else:
                notes.append(
                    f"块版本 {version} 与解码器 {SUPPORTED_EXT_VERSION} 不同，按共有字段兼容读取"
                )

    intent_type = block.get("intent_type")
    if intent_type != INTENT_TYPE:
        notes.append(
            f"intent_type 不是 {INTENT_TYPE}（实为 {intent_type!r}），按未知意图处理，不猜测生成参数"
        )

    generation_intent = block.get("generation_intent")
    decode_profile = block.get("decode_profile")
    if not isinstance(generation_intent, dict):
        notes.append("缺少 generation_intent（生成意图不完整），跳过生成参数展示，不回退到猜测默认值")
        generation_intent = None
    if not isinstance(decode_profile, dict):
        notes.append(
            "缺少 decode_profile（无内置解码指令），已退化为直接输出核心 caption + ocr + objects；"
            "未调用任何外部服务"
        )
        decode_profile = None

    data_status = block.get("data_status", "real")
    example_notice = block.get("example_notice")
    is_example = data_status == "example"

    lines = ["# AI 生成意图智能解码", ""]

    if notes:
        lines.append("【降级说明】该图携带的 AI 意图编码存在以下问题，已软降级处理：")
        for note in notes:
            lines.append(f"- {note}")
        lines.append("")

    if is_example:
        lines.append("## 【数据声明】示例/虚构")
        lines.append('该图携带的 AI 意图编码标记为 data_status = "example"（示例/虚构）。')
        if isinstance(example_notice, str) and example_notice:
            lines.append(f"example_notice：{example_notice}")
        lines.append("以下生成参数与解码期望均为结构演示值，不代表任何真实 AI 生成记录。")
        lines.append("")

    # ---- 编码侧意图还原 ----
    lines.append("## 一、原始生成意图（编码侧写入，原样还原）")
    if generation_intent is None:
        lines.append("（无可用 generation_intent，不展示、不猜测）")
    else:
        lines.append("- 正向提示词 prompt：" + _text_or_missing(generation_intent.get("prompt")))

        negative_prompt = generation_intent.get("negative_prompt")
        if isinstance(negative_prompt, str) and negative_prompt:
            lines.append(f"- 反向提示词 negative_prompt：{negative_prompt}")

        seed = generation_intent.get("seed")
        if isinstance(seed, int) and not isinstance(seed, bool) and seed >= 0:
            lines.append(f"- 随机种子 seed：{seed}")

        model = generation_intent.get("model")
        if isinstance(model, dict):
            model_parts = []
            model_name = model.get("name")
            model_version = model.get("version")
            if isinstance(model_name, str) and model_name:
                model_parts.append(model_name)
            if isinstance(model_version, str) and model_version:
                model_parts.append(f"version {model_version}")
            lines.append(
                "- 生成模型 model：" + (" / ".join(model_parts) if model_parts else "（未记录）")
            )
        else:
            lines.append("- 生成模型 model：（未记录）")

        sampler = generation_intent.get("sampler")
        if isinstance(sampler, str) and sampler:
            lines.append(f"- 采样器 sampler：{sampler}")

        steps = generation_intent.get("steps")
        if isinstance(steps, int) and not isinstance(steps, bool) and steps > 0:
            lines.append(f"- 采样步数 steps：{steps}")

        cfg_scale = generation_intent.get("cfg_scale")
        if (
            isinstance(cfg_scale, (int, float))
            and not isinstance(cfg_scale, bool)
            and math.isfinite(float(cfg_scale))
            and cfg_scale >= 0
        ):
            lines.append(f"- 引导系数 cfg_scale：{cfg_scale}")

        generation_time = generation_intent.get("generation_time")
        if isinstance(generation_time, str) and generation_time:
            lines.append(f"- 生成时间 generation_time：{generation_time}")
    lines.append("")

    # ---- 解码侧模板消费 ----
    lines.append("## 二、解码指令与输出期望（纯文本模板，不调用外部服务）")
    if decode_profile is None:
        lines.append("（无内置 decode_profile，见上文降级说明）")
    else:
        lines.append(
            "- 解码指令 decode_instruction："
            + _text_or_missing(decode_profile.get("decode_instruction"))
        )
        lines.append(
            "- 目标模型提示 target_model_prompt："
            + _text_or_missing(decode_profile.get("target_model_prompt"))
        )
        expectation = decode_profile.get("output_expectation")
        if isinstance(expectation, dict):
            lines.append(
                "- 输出期望 description："
                + _text_or_missing(expectation.get("description"))
            )
            output_format = expectation.get("format")
            if isinstance(output_format, str) and output_format:
                lines.append(f"- 期望格式 format：{output_format}")
            language = expectation.get("language")
            if isinstance(language, str) and language:
                lines.append(f"- 期望语言 language：{language}")
            max_length = expectation.get("max_length")
            if isinstance(max_length, int) and not isinstance(max_length, bool) and max_length > 0:
                lines.append(f"- 长度上限 max_length：{max_length}")
        else:
            lines.append("- 输出期望 output_expectation：（未记录）")
    lines.append("")

    # ---- 核心语义摘要 ----
    lines.append("## 三、随图核心语义层摘要（供大模型免像素读取）")
    lines.extend(_core_summary(semantic))
    lines.append("")

    if isinstance(question, str) and question:
        lines.append(f"【问题】{question}")
        lines.append("请仅依据以上解码文本与语义摘要作答，不要读取或推测图片像素。")
    else:
        lines.append(
            "请仅依据以上解码文本与语义摘要回答「这张图当初是如何生成的」，不要读取或推测图片像素。"
        )

    return "\n".join(lines)
