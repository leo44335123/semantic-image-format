"""生成带 x_ai_encoding 意图编码的演示 .sif（不触碰原有 demo/sample.sif）。

复用 make_demo.build_demo_semantic() 作为底稿，因此兄弟扩展 x_demo_notice
逐字保留。本脚本只写一个新文件 demo/sample_ai.sif（及便于查看的 JSON 副本）。

数据声明：generation_intent / decode_profile 的每一个参数值都是「示例/虚构」，
仅演示字段结构与写入/解码闭环，不代表任何真实 AI 生成记录。唯一取自真实
系统时间的是 generation_time，由 shell `date -Iseconds` 实取（make_demo.shell_now）。
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from ai_encoding import (  # noqa: E402
    AI_EXT_KEY,
    SUPPORTED_EXT_VERSION,
    build_ai_encoding_block,
    attach_ai_encoding,
)
from make_demo import build_demo_semantic, make_minimal_png, shell_now  # noqa: E402
from sif_core import encode_bytes  # noqa: E402

EXAMPLE_NOTICE = (
    "示例/虚构：本块全部生成参数（提示词/种子/模型/采样器/步数/CFG）与解码期望"
    "均为结构演示值，不代表任何真实 AI 生成记录。"
)


def build_example_generation_intent(generation_time):
    """构造示例/虚构的生成意图；generation_time 必须由调用方传 shell 实取值。"""
    return {
        "prompt": "示例/虚构：一只白色陶瓷杯放在木桌上，杯碟相衬，杯口升起热气，暖光胶片质感，浅景深",
        "negative_prompt": "示例/虚构：模糊，畸形，多余肢体，水印",
        "seed": 123456789,
        "model": {
            "name": "示例/虚构-Stable Diffusion XL",
            "version": "示例/虚构-1.0.3",
        },
        "sampler": "示例/虚构-DPM++ 2M Karras",
        "steps": 30,
        "cfg_scale": 7.5,
        "generation_time": generation_time,
    }


def build_example_decode_profile():
    """构造示例/虚构的解码模板；decode_instruction 明确写明不外联。"""
    return {
        "decode_instruction": (
            "示例/虚构：读取本图语义层的 caption.short 与 objects[].category，"
            "按顺序拼接为一句中文描述；只做文本读取与拼装，不调用任何外部服务。"
        ),
        "target_model_prompt": (
            "示例/虚构：你是一名图片描述助手。根据提供的语义层字段，输出一段连贯的"
            "中文场景说明，不要编造字段中不存在的细节。"
            "输入：{{caption.short}}；{{objects}}"
        ),
        "output_expectation": {
            "description": "示例/虚构：输出一段 200 字以内的中文场景说明，不添加未标注内容",
            "format": "plain_text",
            "language": "zh-CN",
            "max_length": 200,
        },
    }


def build_ai_demo_semantic(image_bytes, generation_time=None):
    """返回带 x_ai_encoding 的完整语义 dict（核心字段与兄弟扩展均不改）。"""
    if generation_time is None:
        generation_time = shell_now()
    base = build_demo_semantic(image_bytes)
    block = build_ai_encoding_block(
        build_example_generation_intent(generation_time),
        build_example_decode_profile(),
        version=SUPPORTED_EXT_VERSION,
        data_status="example",
        example_notice=EXAMPLE_NOTICE,
    )
    return attach_ai_encoding(base, block)


def main():
    demo_dir = ROOT / "demo"
    demo_dir.mkdir(parents=True, exist_ok=True)

    image_bytes = make_minimal_png()
    generation_time = shell_now()
    semantic = build_ai_demo_semantic(image_bytes, generation_time)
    sif_bytes = encode_bytes(image_bytes, semantic)

    sif_path = demo_dir / "sample_ai.sif"
    semantic_path = demo_dir / "semantic_ai.json"
    sif_path.write_bytes(sif_bytes)
    semantic_path.write_text(
        json.dumps(semantic, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    intent = semantic["extensions"][AI_EXT_KEY]["generation_intent"]
    print(f"[make_ai_demo] SIF 文件   -> {sif_path} ({len(sif_bytes)} 字节)")
    print(f"[make_ai_demo] 语义副本   -> {semantic_path}")
    print(f"[make_ai_demo] 块版本     = {SUPPORTED_EXT_VERSION}")
    print(f"[make_ai_demo] 生成时间   = {intent['generation_time']} (shell date -Iseconds)")
    print(f"[make_ai_demo] 兄弟扩展   = {sorted(semantic['extensions'].keys())}")
    print("[make_ai_demo] 声明：全部生成参数与解码期望为示例/虚构，非真实 AI 生成记录")
    print("[make_ai_demo] 原 demo/sample.sif 未被本脚本写入")
    return 0


if __name__ == "__main__":
    sys.exit(main())
