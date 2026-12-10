"""SIF v1 real assertions for V1-V6 and V8. Do not delete or weaken any assert."""

import copy
import json
import subprocess
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from build_prompt import build_prompt  # noqa: E402
from make_demo import build_demo_semantic, make_minimal_png  # noqa: E402
from sif_core import (  # noqa: E402
    CRC_FIELD_LEN,
    HEADER_OVERHEAD,
    LEN_FIELD_LEN,
    MAGIC,
    MAGIC_LEN,
    TRAILER_OVERHEAD,
    CorruptSIFError,
    NotSIFError,
    SIFError,
    SchemaError,
    decode_bytes,
    encode_bytes,
    validate_semantic,
)

CLI = HERE / "sif_cli.py"
TMP = ROOT / "demo" / "_selftest_tmp"


def ok(name, detail=""):
    print(f"[PASS] {name}" + (f" — {detail}" if detail else ""))


def run_cli(arguments):
    return subprocess.run(
        [sys.executable, str(CLI)] + arguments, capture_output=True, text=True
    )


def flip_one_bit(data, position):
    mutable = bytearray(data)
    mutable[position] ^= 0x01
    return bytes(mutable)


def png_chunk_types_ok(data):
    signature = b"\x89PNG\r\n\x1a\n"
    if not data.startswith(signature):
        return False
    offset = len(signature)
    types = []
    while offset < len(data):
        if offset + 8 > len(data):
            return False
        length = int.from_bytes(data[offset:offset + 4], "big")
        chunk_type = data[offset + 4:offset + 8]
        if offset + 12 + length > len(data):
            return False
        payload = data[offset + 8:offset + 8 + length]
        stored_crc = int.from_bytes(data[offset + 8 + length:offset + 12 + length], "big")
        if (zlib.crc32(chunk_type + payload) & 0xFFFFFFFF) != stored_crc:
            return False
        types.append(chunk_type)
        offset += 12 + length
    return types == [b"IHDR", b"IDAT", b"IEND"]


def main():
    TMP.mkdir(parents=True, exist_ok=True)
    image = make_minimal_png()
    semantic = build_demo_semantic(image)

    # ---------- V1: byte-exact round trip ----------
    sif = encode_bytes(image, semantic)
    decoded_image, decoded_semantic = decode_bytes(sif)
    assert decoded_image == image, "V1: decoded image bytes differ from input"
    assert decoded_semantic == semantic, "V1: decoded semantic dict differs from input"
    payload_len = int.from_bytes(
        sif[len(image) + MAGIC_LEN:len(image) + HEADER_OVERHEAD], "big"
    )
    assert len(sif) == len(image) + TRAILER_OVERHEAD + payload_len, (
        "V1: trailer length formula mismatch"
    )
    assert MAGIC_LEN == 8 and LEN_FIELD_LEN == 4 and CRC_FIELD_LEN == 4
    ok(
        "V1 往返一致",
        f"image={len(image)}B payload={payload_len}B trailer={len(sif) - len(image)}B sif={len(sif)}B",
    )

    # ---------- V2: any flipped trailer byte must fail ----------
    magic_at = len(image)
    corruption_cases = [
        ("magic[0]", magic_at, NotSIFError),
        ("payload_len[0]", magic_at + MAGIC_LEN, CorruptSIFError),
        ("json[0]", magic_at + HEADER_OVERHEAD, CorruptSIFError),
        ("crc[last]", len(sif) - 1, CorruptSIFError),
    ]
    for label, position, expected_error in corruption_cases:
        damaged = flip_one_bit(sif, position)
        try:
            decode_bytes(damaged)
        except expected_error as exc:
            ok("V2 损坏检测", f"{label} -> {type(exc).__name__}: {exc}")
        else:
            raise AssertionError(f"V2: flipping {label} did not raise {expected_error.__name__}")

    # Exhaustive V2: flip EVERY trailer byte, one at a time. Single-bit flips are
    # always caught by CRC32 / length / magic checks, so all must raise SIFError.
    trailer_length = len(sif) - len(image)
    for offset in range(trailer_length):
        try:
            decode_bytes(flip_one_bit(sif, magic_at + offset))
        except SIFError:
            pass
        else:
            raise AssertionError(f"V2: flipping trailer byte {offset} did not raise")
    ok("V2 穷举损坏检测", f"trailer 全部 {trailer_length} 字节逐位翻转均抛错")

    damaged_path = TMP / "corrupt.sif"
    damaged_path.write_bytes(flip_one_bit(sif, len(sif) - 1))
    result = run_cli([
        "decode", "--sif", str(damaged_path),
        "--out-semantic", str(TMP / "corrupt.json"),
    ])
    assert result.returncode != 0, "V2: CLI exit code must be non-zero on corruption"
    ok("V2 CLI 退出码", f"returncode={result.returncode}; stderr={result.stderr.strip()}")

    # ---------- V3: plain image must be rejected as not a legal .sif ----------
    try:
        decode_bytes(image)
    except NotSIFError as exc:
        assert "非合法" in str(exc), "V3: error text must say 非合法 .sif"
        ok("V3 纯图片拒绝", str(exc))
    else:
        raise AssertionError("V3: plain image without trailer was accepted")

    plain_path = TMP / "plain.png"
    plain_path.write_bytes(image)
    result = run_cli([
        "decode", "--sif", str(plain_path),
        "--out-semantic", str(TMP / "plain.json"),
    ])
    assert result.returncode != 0, "V3: CLI must exit non-zero for plain image"
    assert "非合法" in result.stderr, "V3: CLI must say 非合法 .sif"
    ok("V3 CLI 拒绝", f"returncode={result.returncode}; stderr={result.stderr.strip()}")

    # ---------- V4: missing required schema fields must be rejected ----------
    for required_key in ("schema_version", "provenance", "image_ref", "caption"):
        incomplete = copy.deepcopy(semantic)
        del incomplete[required_key]
        errors = validate_semantic(incomplete)
        assert errors and any(required_key in item for item in errors), (
            f"V4: deleting {required_key} did not produce a validation error"
        )
        try:
            encode_bytes(image, incomplete)
        except SchemaError as exc:
            ok("V4 必填校验", f"-{required_key} -> {exc}")
        else:
            raise AssertionError(f"V4: encode accepted semantic missing {required_key}")

    # ---------- V5: prompt text alone must answer "what is in the picture" ----------
    prompt = build_prompt(semantic, "图里有什么？")
    assert semantic["caption"]["short"] in prompt, "V5: prompt lacks full caption.short"
    assert semantic["caption"]["detailed"] in prompt, "V5: prompt lacks full caption.detailed"
    categories = [obj["category"] for obj in semantic["objects"]]
    assert any(category in prompt for category in categories), "V5: prompt lacks an object category"
    ocr_texts = [item["content"] for item in semantic["ocr"]["texts"]]
    assert all(text in prompt for text in ocr_texts), "V5: prompt lacks OCR text"
    assert "图里有什么？" in prompt, "V5: prompt lacks the supplied question"
    assert "示例/虚构" in prompt, "V5: prompt must declare example/fictional data"
    ok(
        "V5 提示词充分性",
        f"{len(prompt)} chars; categories={categories}; ocr={ocr_texts}",
    )

    # ---------- V6: appending trailer must not damage the base image ----------
    assert sif.startswith(image), "V6: base image bytes were modified"
    assert png_chunk_types_ok(image), "V6: generated base PNG is not structurally legal"
    assert png_chunk_types_ok(sif[:len(image)]), "V6: PNG structure damaged after appending trailer"
    assert image.startswith(b"\x89PNG\r\n\x1a\n"), "V6: PNG signature lost"
    assert image.endswith(b"IEND" + b"\xaeB\x60\x82"), "V6: PNG IEND chunk lost"
    ok("V6 底图不破坏", "signature / IHDR / IDAT / IEND / chunk CRC all intact")

    # ---------- V8: SPEC numbers must match real code constants ----------
    spec_text = (ROOT / "SPEC.md").read_text(encoding="utf-8")
    assert MAGIC.hex().upper() in spec_text, "V8: SPEC.md missing exact magic hex"
    assert "payload_len" in spec_text, "V8: SPEC.md missing payload_len field name"
    assert "CRC32" in spec_text, "V8: SPEC.md missing CRC32 field name"
    assert str(TRAILER_OVERHEAD) in spec_text, "V8: SPEC.md missing trailer overhead"
    ok("V8 文档数值对齐", f"magic={MAGIC.hex().upper()} overhead={TRAILER_OVERHEAD}")

    # ==== T2-AI BEGIN ====
    # T2 叠加功能增量断言。上方原有的 16 条 ok() 断言（10 处调用点）逐字节不动。
    import hashlib
    import re

    from ai_encoding import (  # noqa: E402
        AI_EXT_KEY,
        SUPPORTED_EXT_VERSION,
        attach_ai_encoding,
        build_ai_encoding_block,
        decode_ai_intent_text,
        get_ai_encoding,
    )
    from make_demo import shell_now  # noqa: E402
    from sif_core import REQUIRED_TOP_LEVEL, SCHEMA_VERSION_SUPPORTED  # noqa: E402

    ISO8601_TZ = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"

    # ---------- T2-V1: 意图编码写入 + CRC + 原样往返 ----------
    ai_time = shell_now()
    assert re.match(ISO8601_TZ, ai_time), "T2-V1: shell_now() 未返回 ISO8601 带时区时间"
    ai_prompt = "示例/虚构：白色陶瓷杯放在木桌上，杯碟相衬，暖光胶片质感，浅景深"
    ai_negative = "示例/虚构：模糊，畸形，多余肢体，水印"
    ai_seed = 123456789
    ai_sampler = "示例/虚构-DPM++ 2M Karras"
    ai_steps = 30
    ai_cfg = 7.5
    generation_intent = {
        "prompt": ai_prompt,
        "negative_prompt": ai_negative,
        "seed": ai_seed,
        "model": {
            "name": "示例/虚构-Stable Diffusion XL",
            "version": "示例/虚构-1.0.3",
        },
        "sampler": ai_sampler,
        "steps": ai_steps,
        "cfg_scale": ai_cfg,
        "generation_time": ai_time,
    }
    decode_profile = {
        "decode_instruction": "示例/虚构：读取 caption.short 与 objects[].category 拼为一句中文描述；不外联。",
        "target_model_prompt": "示例/虚构：你是图片描述助手，依据 {{caption.short}} 与 {{objects}} 输出中文场景说明。",
        "output_expectation": {
            "description": "示例/虚构：输出 200 字以内中文场景说明，不添加未标注细节",
            "format": "plain_text",
            "language": "zh-CN",
            "max_length": 200,
        },
    }
    ai_block = build_ai_encoding_block(
        generation_intent,
        decode_profile,
        data_status="example",
        example_notice="示例/虚构：本块全部参数为结构演示值，不代表真实生成记录。",
    )
    assert ai_block["version"] == SUPPORTED_EXT_VERSION == "1.0.0", "T2-V1: 扩展块版本须为 1.0.0"
    assert ai_block["intent_type"] == "generation_intent", "T2-V1: intent_type 须为 generation_intent"
    assert {
        "version", "intent_type", "generation_intent", "decode_profile",
        "data_status", "example_notice",
    } <= set(ai_block), "T2-V1: 块级字段缺失"
    ai_semantic = attach_ai_encoding(semantic, ai_block)
    assert ai_semantic["extensions"][AI_EXT_KEY] == ai_block, "T2-V1: 写入路径不符"
    assert ai_semantic["extensions"]["x_demo_notice"] == semantic["extensions"]["x_demo_notice"], (
        "T2-V1: 兄弟扩展 x_demo_notice 被改动"
    )
    for core_key in REQUIRED_TOP_LEVEL:
        assert ai_semantic[core_key] == semantic[core_key], f"T2-V1: 核心字段 {core_key} 被改动"
    assert get_ai_encoding(ai_semantic) == ai_block, "T2-V1: 读取路径取回的块不一致"
    ai_sif = encode_bytes(image, ai_semantic)
    _, ai_back = decode_bytes(ai_sif)
    assert ai_back == ai_semantic, "T2-V1: encode/decode 后 AI 块未原样读回"
    payload_start = len(image) + HEADER_OVERHEAD
    stored_crc = int.from_bytes(ai_sif[-CRC_FIELD_LEN:], "big")
    assert zlib.crc32(ai_sif[payload_start:-CRC_FIELD_LEN]) & 0xFFFFFFFF == stored_crc, (
        "T2-V1: trailer CRC32 不正确"
    )
    ok("T2-V1 意图编码写入与 CRC 往返", f"block={len(json.dumps(ai_block))}chars sif={len(ai_sif)}B crc=OK")

    # ---------- T2-V2: ai_decode 命令输出全部意图字段 ----------
    ai_sif_path = TMP / "ai_sample.sif"
    ai_sif_path.write_bytes(ai_sif)
    ai_question = "这张图当初是怎么生成的？"
    result = run_cli(["ai_decode", "--sif", str(ai_sif_path), "--question", ai_question])
    assert result.returncode == 0, f"T2-V2: ai_decode 退出码 {result.returncode}: {result.stderr}"
    ai_text = result.stdout
    required_fragments = [
        ai_prompt, ai_negative, str(ai_seed),
        ai_semantic["extensions"][AI_EXT_KEY]["generation_intent"]["model"]["name"],
        ai_semantic["extensions"][AI_EXT_KEY]["generation_intent"]["model"]["version"],
        ai_sampler, str(ai_steps), str(ai_cfg), ai_time,
        decode_profile["decode_instruction"], decode_profile["target_model_prompt"],
        "示例/虚构：输出 200 字以内中文场景说明，不添加未标注细节",
        "plain_text", "zh-CN", "200", ai_question,
    ]
    for fragment in required_fragments:
        assert fragment in ai_text, f"T2-V2: 解码文本缺少「{fragment}」"
    assert "示例/虚构" in ai_text, "T2-V2: 示例数据未显式标注"
    ok("T2-V2 ai_decode 解码文本", f"{len(ai_text)} 字符，含 prompt/seed/model/sampler/steps/cfg/decode_profile")

    # ---------- T2-V3: 六种缺块/降级场景一律软降级且退出码 0 ----------
    degrade_cases = []
    case = copy.deepcopy(ai_semantic)
    del case["extensions"]
    degrade_cases.append(("缺 extensions", case, "该图未携带 AI 意图编码"))
    case = copy.deepcopy(ai_semantic)
    del case["extensions"][AI_EXT_KEY]
    degrade_cases.append(("缺 x_ai_encoding", case, "该图未携带 AI 意图编码"))
    case = copy.deepcopy(ai_semantic)
    del case["extensions"][AI_EXT_KEY]["generation_intent"]
    degrade_cases.append(("缺 generation_intent", case, "generation_intent"))
    case = copy.deepcopy(ai_semantic)
    del case["extensions"][AI_EXT_KEY]["decode_profile"]
    degrade_cases.append(("缺 decode_profile", case, "decode_profile"))
    case = copy.deepcopy(ai_semantic)
    case["extensions"][AI_EXT_KEY]["version"] = "9.0.0"
    degrade_cases.append(("版本 MAJOR 过高", case, "MAJOR 高于"))
    case = copy.deepcopy(ai_semantic)
    case["extensions"][AI_EXT_KEY]["data_status"] = "example"
    case["extensions"][AI_EXT_KEY]["example_notice"] = "示例/虚构：降级演示"
    degrade_cases.append(("data_status=example", case, "示例/虚构"))

    for index, (label, case_semantic, expected_fragment) in enumerate(degrade_cases, 1):
        case_path = TMP / f"ai_degrade_{index}.sif"
        case_path.write_bytes(encode_bytes(image, case_semantic))
        degraded = run_cli(["ai_decode", "--sif", str(case_path)])
        assert degraded.returncode == 0, (
            f"T2-V3: {label} 退出码 {degraded.returncode}, stderr={degraded.stderr}"
        )
        assert "Traceback" not in degraded.stderr, f"T2-V3: {label} 抛出了异常栈"
        assert "SchemaError" not in degraded.stderr and "SchemaError" not in degraded.stdout, (
            f"T2-V3: {label} 抛出了 SchemaError"
        )
        assert expected_fragment in degraded.stdout, (
            f"T2-V3: {label} 未输出说明「{expected_fragment}」"
        )
        ok("T2-V3 软降级", f"{label} -> exit=0, 含「{expected_fragment}」")

    # ---------- T2-V4: 纯文本消费，全仓无外联 / 凭据代码 ----------
    forbidden_tokens = [
        "im" + "port " + "reque" + "sts",
        "fr" + "om " + "reque" + "sts",
        "ur" + "ll" + "ib." + "reque" + "st",
        "ur" + "ll" + "ib" + "3",
        "ht" + "tp." + "cl" + "ient",
        "ai" + "oht" + "tp",
        "ht" + "tpx",
        "ap" + "i_ke" + "y",
        "AP" + "I_KE" + "Y",
        "so" + "cket." + "cre" + "ate_connection",
    ]
    scanned = [path for path in HERE.glob("*.py") if path.name != "selftest.py"]
    for source_path in scanned:
        source_text = source_path.read_text(encoding="utf-8")
        for token in forbidden_tokens:
            assert token not in source_text, f"T2-V4: {source_path.name} 含外联/凭据代码 {token!r}"
    assert decode_ai_intent_text(ai_semantic, ai_question).strip() == ai_text.strip(), (
        "T2-V4: 解码器不是确定性的纯文本拼装（CLI print 会补一个换行）"
    )
    ok("T2-V4 纯文本不接外部服务", f"扫描 {len(scanned)} 个源码文件，无网络/凭据代码")

    # ---------- T2-V5: 向后兼容，核心与原三命令不变 ----------
    assert REQUIRED_TOP_LEVEL == ("schema_version", "provenance", "image_ref", "caption")
    assert SCHEMA_VERSION_SUPPORTED == "1.0.0"
    assert validate_semantic(ai_semantic) == [], "T2-V5: 扩展块不得触发核心校验"
    sample_sif = ROOT / "demo" / "sample.sif"
    assert hashlib.sha256(sample_sif.read_bytes()).hexdigest() == (
        "4aec4bc1d8463a892a2b241f0c3a9862d0e2c9d4c1fda981dab7c6e977dcb508"
    ), "T2-V5: demo/sample.sif 字节发生变化"
    assert hashlib.sha256((HERE / "sif_core.py").read_bytes()).hexdigest() == (
        "e7d8962fdf4c99706558b8c8ee056ef68ae5888bde5ca49051a4c5bd94f69eed"
    ), "T2-V5: sif_core.py 被改动"
    old_prompt = run_cli(["prompt", "--sif", str(sample_sif), "--question", "图里有什么？"])
    assert old_prompt.returncode == 0, "T2-V5: 原 prompt 命令行为改变"
    expected_old_prompt = build_prompt(
        json.loads((ROOT / "demo" / "semantic.json").read_text(encoding="utf-8")),
        "图里有什么？",
    )
    assert old_prompt.stdout.strip() == expected_old_prompt.strip(), "T2-V5: 原 prompt 输出改变"
    old_sem_path = TMP / "orig_sem.json"
    old_img_path = TMP / "orig_img.png"
    old_out_path = TMP / "orig_round.sif"
    old_sem_path.write_text(json.dumps(semantic, ensure_ascii=False), encoding="utf-8")
    old_img_path.write_bytes(image)
    encoded_old = run_cli([
        "encode", "--image", str(old_img_path),
        "--semantic", str(old_sem_path), "--out", str(old_out_path),
    ])
    assert encoded_old.returncode == 0, "T2-V5: 原 encode 命令行为改变"
    decoded_old = run_cli([
        "decode", "--sif", str(old_out_path),
        "--out-semantic", str(TMP / "orig_out.json"),
    ])
    assert decoded_old.returncode == 0, "T2-V5: 原 decode 命令行为改变"
    assert json.loads((TMP / "orig_out.json").read_text(encoding="utf-8")) == semantic
    ok("T2-V5 向后兼容", "原 encode/decode/prompt 三命令 + sample.sif + 核心校验均未变")

    # ---------- T2-V6: 原有 16 条断言逐字节未删改 ----------
    original_labels = [
        "V1 往返一致", "V2 损坏检测", "V2 穷举损坏检测", "V2 CLI 退出码",
        "V3 纯图片拒绝", "V3 CLI 拒绝", "V4 必填校验", "V5 提示词充分性",
        "V6 底图不破坏", "V8 文档数值对齐",
    ]
    selftest_bytes = (HERE / "selftest.py").read_bytes()
    for label in original_labels:
        assert label.encode("utf-8") in selftest_bytes, f"T2-V6: 原有断言标记 {label} 丢失"
    begin_marker = b"    # ==== T2-AI BEGIN ====\n"
    end_marker = b"    # ==== T2-AI END ====\n"
    begin_at = selftest_bytes.index(begin_marker)
    end_at = selftest_bytes.index(end_marker) + len(end_marker)
    reconstructed = selftest_bytes[:begin_at] + selftest_bytes[end_at:]
    assert hashlib.sha256(reconstructed).hexdigest() == (
        "7efb52f77405111ccbf65e9941031988c28ad3100393f464e7372d752128ab80"
    ), "T2-V6: 移除增量块后的 selftest.py 与原始字节不一致"
    ok("T2-V6 原断言不退", "原 16 条断言 10 个调用点全部在位；移除增量块后 SHA256 与基线相同")

    # ---------- T2-V7: 示例标注 + generation_time 实取 ----------
    demo_ai_path = ROOT / "demo" / "semantic_ai.json"
    assert demo_ai_path.exists(), "T2-V7: 缺少 demo/semantic_ai.json"
    demo_block = json.loads(demo_ai_path.read_text(encoding="utf-8"))["extensions"][AI_EXT_KEY]
    assert demo_block["data_status"] == "example", "T2-V7: demo 未标 data_status=example"
    assert "示例/虚构" in demo_block["example_notice"], "T2-V7: example_notice 未含示例/虚构"
    demo_time = demo_block["generation_intent"]["generation_time"]
    assert re.match(ISO8601_TZ, demo_time), "T2-V7: generation_time 非 ISO8601 带时区"
    demo_gi = demo_block["generation_intent"]
    for key in ("prompt", "negative_prompt", "sampler"):
        assert "示例/虚构" in demo_gi[key], f"T2-V7: demo {key} 未标示例/虚构"
    assert "示例/虚构" in demo_gi["model"]["name"]
    assert "示例/虚构" in demo_gi["model"]["version"]
    demo_dp = demo_block["decode_profile"]
    for key in ("decode_instruction", "target_model_prompt"):
        assert "示例/虚构" in demo_dp[key], f"T2-V7: demo decode_profile.{key} 未标示例/虚构"
    assert "示例/虚构" in demo_dp["output_expectation"]["description"]
    demo_source = (HERE / "make_ai_demo.py").read_text(encoding="utf-8")
    assert "shell_now()" in demo_source, "T2-V7: 未使用 shell date -Iseconds"
    assert "2026-12-10T03:38:29+08:00" not in demo_source, "T2-V7: generation_time 被硬编码"
    ok("T2-V7 示例标注与时间实取", f"generation_time={demo_time} (shell date -Iseconds)")

    # ---------- T2-V8: 文档字段/命令名与代码逐字一致 ----------
    spec_text = (ROOT / "SPEC.md").read_text(encoding="utf-8")
    for doc_fragment in (
        "ai_decode", "--sif", "--question", "extensions.x_ai_encoding",
        AI_EXT_KEY, SUPPORTED_EXT_VERSION, "generation_intent", "decode_profile",
    ):
        assert doc_fragment in spec_text, f"T2-V8: SPEC.md 未对齐 {doc_fragment}"
    ok("T2-V8 文档字段对齐", "命令名/字段路径/版本与代码逐字一致")
    # ==== T2-WM BEGIN ====
    # T2 叠加层：DCT 不可见水印 + T7 v1.1 256B 载荷 + 真实 JPEG 往返。
    # 本块嵌在 T2-AI 块内部，移除本块后 selftest.py 字节级还原到基线
    # e14b311c...8066；移除整个 T2-AI 块（含本块）还原到 7efb52f7...ab80。
    import io as _wm_io
    import random as _wm_random

    from PIL import Image as _WMImage
    from dct_watermark import (
        bit_error_count as wm_bit_errors,
        dct2 as wm_dct2,
        embed_watermark as wm_embed,
        extract_watermark as wm_extract,
        idct2 as wm_idct2,
        psnr as wm_psnr,
    )
    from make_wm_demo import (  # noqa: E402
        build_wm_semantic as wm_build_semantic,
        make_base512_png as wm_make_base,
    )
    from watermark_payload import (  # noqa: E402
        WM_PAYLOAD_BYTES,
        WM_RS_NSYM,
        WM_SENTINEL,
        crc16_ccitt_false,
        decode_watermark as wm_decode,
        encode_watermark as wm_encode,
        rs_decode,
        rs_encode,
        rs_generator,
    )

    wm_t7_hex = (
        "A553572BED08070006E69DAFE5AD900000000000000000000000000000000000"
        "0048E4B880E58FAAE799BDE889B2E999B6E793B7E69DAFE694BEE59CA8E69CA8"
        "E6A18CE4B88AEFBC8CE69DAFE7A29FE79BB8E8A1ACEFBC8CE69DAFE58FA3E58D"
        "87E8B5B7E783ADE6B0940000000000000000000000000000000000000000005B"
        "9AEA172D5B2C844C0904CBDFA3212654F24E6875A820E7677C13A2297BF698B9"
        "6AF8079EEFADF0DCA9512848496D6C20A8CBD0F33A5C23536284975BD2FF375D"
        "FB99C6218FDDD3652508C10E307CAA40AA27CC7E37708682C772F6EA9796EC33"
        "CC5F2E6CD910B52BF917D3B337B5F8CA55F9AF3DB8EF36785BDBF33DB40C0FFC"
    )
    wm_reference_payload = bytes.fromhex(wm_t7_hex)
    wm_caption = "一只白色陶瓷杯放在木桌上，杯碟相衬，杯口升起热气"
    wm_base_bytes = wm_make_base()
    wm_semantic = wm_build_semantic(wm_base_bytes)
    wm_payload = wm_encode(wm_semantic)

    # ---------- T2WM-V1: 256B 载荷 + T7 示例字节 + 完整 caption + 软降级 ----------
    assert len(wm_payload) == WM_PAYLOAD_BYTES == 256, "T2WM-V1: 载荷须恰好 256 字节"
    assert wm_payload[0] == WM_SENTINEL == 0xA5, "T2WM-V1: 哨兵须为 0xA5"
    assert wm_payload == wm_reference_payload, "T2WM-V1: 载荷须与 T7 §7.2 示例逐字节一致"
    wm_decoded = wm_decode(wm_reference_payload)
    assert wm_decoded["status"] == "OK", "T2WM-V1: T7 示例载荷须解码成功"
    wm_fields = wm_decoded["fields"]
    assert wm_fields["caption"]["short"] == wm_caption, "T2WM-V1: caption 72B 须完整不截断"
    assert len(wm_caption.encode("utf-8")) == 72, "T2WM-V1: demo caption 须为 72 字节"
    assert wm_fields["ocr"]["texts"][0]["content"] == "杯子", "T2WM-V1: OCR 字段错误"
    assert [o["category"] for o in wm_fields["objects"]] == ["cup", "table"], (
        "T2WM-V1: 物体字段须为 cup/table"
    )
    assert abs(wm_fields["confidence"] - 0.929) < 0.002, "T2WM-V1: 置信度量化误差超界"
    for wm_pos in (0, 1, 129, 255):
        wm_bad = bytearray(wm_payload)
        wm_bad[wm_pos] ^= 0xFF
        wm_result = wm_decode(bytes(wm_bad))
        if wm_result["status"] != "OK":
            assert wm_result["fields"] is None, "T2WM-V1: 失败路径禁止输出半截字段"
    wm_bad64 = bytearray(wm_payload)
    for wm_index in range(64):
        wm_bad64[1 + wm_index] ^= 0xFF
    wm_over = wm_decode(bytes(wm_bad64))
    assert wm_over["fields"] is None and wm_over["status"] in ("RS_FAIL", "CRC_FAIL"), (
        "T2WM-V1: 超纠错能力须软降级且 fields=None"
    )
    ok("T2WM-V1 载荷256B/T7示例/完整caption/软降级",
       f"payload=256B sentinel=0xA5 caption=72B exact_match=True over64={wm_over['status']}")

    # ---------- T2WM-V2: RS(255,128) 参数 + 注入纠错 + CRC 二次确认 ----------
    wm_generator = rs_generator(WM_RS_NSYM)
    assert len(wm_generator) == WM_RS_NSYM + 1 and wm_generator[-1] == 1, (
        "T2WM-V2: 生成多项式须 monic 且长度 nsym+1"
    )
    wm_codeword = rs_encode(wm_payload[1:129], WM_RS_NSYM)
    assert wm_codeword == wm_payload[1:], "T2WM-V2: 系统码字须等于载荷码字区"
    assert rs_decode(wm_codeword)[1] == 0, "T2WM-V2: 干净码字 syndrome 须全零"
    assert crc16_ccitt_false(b"123456789") == 0x29B1, "T2WM-V2: CRC-16/CCITT-FALSE 检验值不符"
    wm_rng = _wm_random.Random(20261210)
    for wm_errors in (16, 32, 48, 63):
        wm_good = 0
        for _ in range(10):
            wm_trial = list(wm_codeword)
            for wm_pos in wm_rng.sample(range(255), wm_errors):
                wm_trial[wm_pos] ^= wm_rng.randrange(1, 256)
            wm_fixed, _ = rs_decode(wm_trial)
            wm_good += 1 if wm_fixed == list(wm_codeword) else 0
        assert wm_good == 10, f"T2WM-V2: 注入 {wm_errors} 字节错误仅恢复 {wm_good}/10"
    wm_rejected = 0
    for _ in range(10):
        wm_trial = list(wm_codeword)
        for wm_pos in wm_rng.sample(range(255), 64):
            wm_trial[wm_pos] ^= wm_rng.randrange(1, 256)
        wm_fixed, _ = rs_decode(wm_trial)
        wm_rejected += 1 if wm_fixed is None else 0
    assert wm_rejected == 10, "T2WM-V2: 注入 64 字节（超 t=63）须正确拒绝不误纠"
    ok("T2WM-V2 RS纠错", "16/32/48/63 各 10/10 恢复；64 字节 10/10 拒绝；CRC check=0x29B1")

    # ---------- T2WM-V3: 8x8 DCT/IDCT + 2048bit 嵌入提取 + PSNR ----------
    wm_block = [[float((x * 13 + y * 7) % 256) for y in range(8)] for x in range(8)]
    wm_restored = wm_idct2(wm_dct2(wm_block))
    wm_precision = max(
        abs(wm_block[x][y] - wm_restored[x][y]) for x in range(8) for y in range(8)
    )
    assert wm_precision < 1e-9, "T2WM-V3: DCT/IDCT 往返误差超界"
    with _WMImage.open(_wm_io.BytesIO(wm_base_bytes)) as wm_img:
        wm_base_pixels = wm_img.convert("RGB").tobytes()
    wm_marked_pixels = wm_embed(wm_base_pixels, wm_payload)
    assert len(wm_marked_pixels) == len(wm_base_pixels), "T2WM-V3: 嵌入后像素数须不变"
    wm_clean_extract = wm_extract(wm_marked_pixels)
    assert wm_bit_errors(wm_payload, wm_clean_extract) == 0, "T2WM-V3: 干净往返须零误码"
    wm_psnr_value = wm_psnr(wm_base_pixels, wm_marked_pixels)
    assert wm_psnr_value >= 40.0, f"T2WM-V3: PSNR {wm_psnr_value:.2f}dB 低于 40dB"
    ok("T2WM-V3 DCT嵌入提取", f"512x512 2048bit zero_error PSNR={wm_psnr_value:.2f}dB")

    # ---------- T2WM-V4: 真实 JPEG q75/q50 往返（如实记录，不美化） ----------
    with _WMImage.open(_wm_io.BytesIO(wm_make_demo_png := (
        (ROOT / "demo" / "watermarked.png").read_bytes()
    ))) as wm_img:
        wm_jpeg_source = wm_img.convert("RGB")
    wm_roundtrip_log = []
    for wm_quality in (75, 50):
        wm_buffer = _wm_io.BytesIO()
        wm_jpeg_source.save(wm_buffer, format="JPEG", quality=wm_quality)
        wm_buffer.seek(0)
        with _WMImage.open(wm_buffer) as wm_img:
            wm_round_pixels = wm_img.convert("RGB").tobytes()
        wm_extracted = wm_extract(wm_round_pixels)
        wm_result = wm_decode(wm_extracted)
        wm_errors = wm_bit_errors(wm_payload, wm_extracted)
        wm_rs_fixed = wm_result["fields"]["rs_corrected_symbols"] if wm_result["fields"] else None
        wm_roundtrip_log.append(
            f"q{wm_quality}: biterr={wm_errors} status={wm_result['status']} "
            f"rs_fixed={wm_rs_fixed}"
        )
        assert wm_errors <= 8 * WM_RS_NSYM, f"T2WM-V4: q{wm_quality} 误码数异常"
        if wm_result["status"] == "OK":
            assert wm_result["fields"]["caption"]["short"] == wm_caption, (
                f"T2WM-V4: q{wm_quality} 还原文本与写入不一致"
            )
        else:
            assert wm_result["fields"] is None, "T2WM-V4: 软降级禁止输出半截文本"
    assert "status=OK" in wm_roundtrip_log[0], "T2WM-V4: q75 必须成功还原载荷"
    assert (ROOT / "demo" / "watermarked_q75.jpg").exists()
    assert (ROOT / "demo" / "watermarked_q50.jpg").exists()
    ok("T2WM-V4 真实JPEG往返", "; ".join(wm_roundtrip_log))

    # ---------- T2WM-V5: 向后兼容 + 新增 CLI 实测 ----------
    assert hashlib.sha256((HERE / "sif_core.py").read_bytes()).hexdigest() == (
        "e7d8962fdf4c99706558b8c8ee056ef68ae5888bde5ca49051a4c5bd94f69eed"
    ), "T2WM-V5: sif_core.py 被改动"
    wm_originals = {
        "base.png": "622cbd8de1dc523f1285206e616f9694824fd3beea570a777c8c11c9ebfc708e",
        "sample.sif": "4aec4bc1d8463a892a2b241f0c3a9862d0e2c9d4c1fda981dab7c6e977dcb508",
        "sample_ai.sif": "b73b0838e83921e549e74b7a14f2891a1a230f541b61d12475dc0cb317c9677b",
    }
    for wm_name, wm_sha in wm_originals.items():
        assert hashlib.sha256((ROOT / "demo" / wm_name).read_bytes()).hexdigest() == wm_sha, (
            f"T2WM-V5: 原 demo 三件套 {wm_name} 字节发生变化"
        )
    wm_sem_path = TMP / "wm_cli_sem.json"
    wm_img_path = TMP / "wm_cli_base.png"
    wm_out_path = TMP / "wm_cli_marked.png"
    wm_json_path = TMP / "wm_cli_extracted.json"
    wm_sem_path.write_text(
        json.dumps(wm_semantic, ensure_ascii=False), encoding="utf-8"
    )
    wm_img_path.write_bytes(wm_base_bytes)
    wm_embed_result = run_cli([
        "wm_embed", "--image", str(wm_img_path),
        "--semantic", str(wm_sem_path), "--out", str(wm_out_path),
    ])
    assert wm_embed_result.returncode == 0, (
        f"T2WM-V5: wm_embed 退出码 {wm_embed_result.returncode}: {wm_embed_result.stderr}"
    )
    wm_extract_result = run_cli([
        "wm_extract", "--image", str(wm_out_path),
        "--out-semantic", str(wm_json_path),
    ])
    assert wm_extract_result.returncode == 0, (
        f"T2WM-V5: wm_extract 退出码 {wm_extract_result.returncode}: {wm_extract_result.stderr}"
    )
    wm_cli_json = json.loads(wm_json_path.read_text(encoding="utf-8"))
    assert wm_cli_json["status"] == "OK", "T2WM-V5: CLI 提取须成功"
    assert wm_cli_json["fields"]["caption"]["short"] == wm_caption, (
        "T2WM-V5: CLI 往返 caption 不一致"
    )
    ok("T2WM-V5 向后兼容", "原三件套/sif_core 未变；wm_embed/wm_extract 往返 OK")

    # ---------- T2WM-V6: 原断言不退 + 移除增量块字节级还原基线 ----------
    wm_tag = "T2-" + "WM"
    wm_begin_marker = b"    # " + b"==== " + wm_tag.encode() + b" BEGIN ====\n"
    wm_end_marker = b"    # " + b"==== " + wm_tag.encode() + b" END ====\n"
    wm_selftest_bytes = (HERE / "selftest.py").read_bytes()
    wm_start = wm_selftest_bytes.index(wm_begin_marker)
    wm_stop = wm_selftest_bytes.index(wm_end_marker, wm_start) + len(wm_end_marker)
    wm_reconstructed = wm_selftest_bytes[:wm_start] + wm_selftest_bytes[wm_stop:]
    assert hashlib.sha256(wm_reconstructed).hexdigest() == (
        "e14b311c949e2d729a9a1a8a42b390dbf562ee4b05c15655ca6fadd0ebc18066"
    ), "T2WM-V6: 移除 T2-WM 增量块后 selftest.py 与基线字节不一致"
    for wm_label in original_labels:
        assert wm_label.encode("utf-8") in wm_reconstructed, (
            f"T2WM-V6: 原有断言标记 {wm_label} 丢失"
        )
    wm_cli_bytes = (HERE / "sif_cli.py").read_bytes().splitlines(keepends=True)
    wm_cli_rebuilt = []
    wm_cli_skipping = False
    for wm_line in wm_cli_bytes:
        if b"T2-WM-CLI BEGIN" in wm_line:
            wm_cli_skipping = True
            continue
        if b"T2-WM-CLI END" in wm_line:
            wm_cli_skipping = False
            continue
        if not wm_cli_skipping:
            wm_cli_rebuilt.append(wm_line)
    assert hashlib.sha256(b"".join(wm_cli_rebuilt)).hexdigest() == (
        "39b250c41585302931f3f27646202205bb2ef02b5eb7364d725a306cbcdeea6b"
    ), "T2WM-V6: 移除 CLI 增量块后 sif_cli.py 与基线字节不一致"
    ok("T2WM-V6 原断言不退", "原29断言未删改；移除WM块后 selftest=SHA256基线 CLI=SHA256基线")

    # ---------- T2WM-V7: 纯标准库（Pillow 仅 PNG/JPEG 读写） ----------
    wm_banned = (
        "import numpy", "from numpy", "import scipy", "from scipy",
        "import cv2", "from cv2",
    )
    for wm_source in sorted(HERE.glob("*.py")):
        if wm_source.name == "selftest.py":
            continue
        wm_text = wm_source.read_text(encoding="utf-8")
        for wm_token in wm_banned:
            assert wm_token not in wm_text, (
                f"T2WM-V7: {wm_source.name} 含禁用的科学计算库 {wm_token}"
            )
    for wm_module in ("watermark_payload.py", "dct_watermark.py"):
        wm_text = (HERE / wm_module).read_text(encoding="utf-8")
        assert "PIL" not in wm_text and "Image" not in wm_text, (
            f"T2WM-V7: {wm_module} 不应依赖 Pillow"
        )
    ok("T2WM-V7 纯标准库", "无 numpy/scipy/cv2；Pillow 仅用于 PNG/JPEG 读写")

    # ---------- T2WM-V8: 示例标注 + 时间戳实取 + 产物齐全 ----------
    wm_report = json.loads(
        (ROOT / "demo" / "wm_extracted.json").read_text(encoding="utf-8")
    )
    assert "示例/虚构" in wm_report["data_status"], "T2WM-V8: 提取结果未标示例/虚构"
    assert "示例/虚构" in wm_report["notice"], "T2WM-V8: 提取结果声明缺失"
    assert re.match(ISO8601_TZ, wm_report["generated_at"]), "T2WM-V8: 时间戳非 ISO8601 带时区"
    assert wm_report["time_source"] == "shell date -Iseconds", "T2WM-V8: 时间来源非 shell 实取"
    for wm_name in (
        "base512.png", "watermarked.png", "watermarked_q75.jpg",
        "watermarked_q50.jpg", "wm_extracted.json", "wm_往返实测.txt",
    ):
        assert (ROOT / "demo" / wm_name).exists(), f"T2WM-V8: 缺少演示产物 {wm_name}"
    wm_log_text = (ROOT / "demo" / "wm_往返实测.txt").read_text(encoding="utf-8")
    assert "q75" in wm_log_text and "q50" in wm_log_text, "T2WM-V8: 往返实测缺 q75/q50 档"
    assert "PSNR" in wm_log_text, "T2WM-V8: 往返实测缺 PSNR 记录"
    ok("T2WM-V8 示例标注与时间", f"generated_at={wm_report['generated_at']} (shell date -Iseconds)")
    # ==== T2-FR BEGIN ====
    # FastRead v1.0 读取端快速消费协议增量断言（F1–F9）。
    # 本块嵌在 T2-WM 增量区内（T2-WM 又嵌在 T2-AI 区内），因此：
    #   - 移除 T2-AI 块 -> 仍是 7efb52f7...ab80（T2-V6）
    #   - 移除 T2-WM 块 -> 仍是 e14b311c...8066（T2WM-V6）
    #   - 仅移除本块     -> 回到改动前基线 7e89d4b3...e77b7（F8）
    import hashlib as _fr_hashlib

    from ai_encoding import decode_ai_intent_text as _fr_decode_ai_intent_text
    from fast_read import (  # noqa: E402
        BENCH_INTENTS,
        SLICED_KEYS,
        VALID_INTENTS,
        classify_intent,
        estimate_tokens,
        render_fast_prompt,
        slice_semantic,
    )

    # ---------- F1: 六种意图分类 + 无法判定回退 all + 不抛异常 ----------
    fr_cases = [
        ("请描述这张图片的内容", "describe"),
        ("图中有哪些物体？", "objects"),
        ("图片里写了什么文字？", "ocr"),
        ("杯子相对碟子的位置关系是什么？", "spatial"),
        ("这些信息来自哪个模型和管线？", "provenance"),
        ("这些识别结果的置信度如何？", "confidence"),
        ("describe the image", "describe"),
        ("what objects are there", "objects"),
        ("read the text", "ocr"),
        ("where is the cup", "spatial"),
        ("who generated this", "provenance"),
        ("how confident", "confidence"),
    ]
    for fr_question, fr_expected in fr_cases:
        fr_got = classify_intent(fr_question)
        assert fr_got == fr_expected, (
            f"F1: 问题「{fr_question}」意图误判为 {fr_got}，应为 {fr_expected}"
        )
    for fr_unknown in ("", "asdfghjkl", None, 12345):
        assert classify_intent(fr_unknown) == "all", (
            f"F1: 无法判定须软降级 all，实际 {classify_intent(fr_unknown)!r}"
        )
    ok("F1 意图分类", "中英各 6 例正确；4 类无法判定回退 all；全程无异常")

    # ---------- F2: 每个意图只含映射字段 ----------
    fr_expected_keys = {
        "describe": {"caption", "visual_style"},
        "objects": {"objects"},
        "ocr": {"ocr"},
        "spatial": {"spatial_relations", "objects"},
        "provenance": {"provenance"},
        "confidence": {"confidence_summary"},
        "all": set(semantic.keys()),
    }
    for fr_intent in VALID_INTENTS:
        fr_sliced = slice_semantic(semantic, fr_intent, min_confidence=0.0)
        assert tuple(fr_sliced.keys()) == SLICED_KEYS, (
            f"F2: {fr_intent} 切片键集合不符: {tuple(fr_sliced.keys())}"
        )
        assert fr_sliced["intent"] == fr_intent, f"F2: {fr_intent} intent 回显错误"
        assert set(fr_sliced["fields"].keys()) == fr_expected_keys[fr_intent], (
            f"F2: {fr_intent} 字段越界: {set(fr_sliced['fields'].keys())}"
        )
        assert fr_sliced["data_status"] == "示例/虚构", "F2: data_status 取值错误"
        assert fr_sliced["truncated_by_budget"] is False, "F2: 未给预算却标记裁剪"
        assert fr_sliced["token_estimate"] == estimate_tokens(fr_sliced["fields"]), (
            "F2: token_estimate 与估算函数不一致"
        )
    fr_ocr_fields = slice_semantic(semantic, "ocr", min_confidence=0.0)["fields"]
    assert "objects" not in fr_ocr_fields, "F2: ocr 切片混入 objects"
    assert set(fr_ocr_fields["ocr"].keys()) == {"texts"}, "F2: ocr 切片只应为 texts"
    fr_obj_fields = slice_semantic(semantic, "objects", min_confidence=0.0)["fields"]["objects"]
    assert all(
        set(item).issubset({"category", "confidence", "bbox_2d", "attributes"})
        for item in fr_obj_fields
    ), "F2: objects 切片字段超映射表"
    fr_spatial_objs = slice_semantic(semantic, "spatial", min_confidence=0.0)["fields"]["objects"]
    assert all(
        set(item).issubset({"id", "category", "bbox_2d"})
        for item in fr_spatial_objs
    ), "F2: spatial 的 objects 只应含 id/category/bbox_2d"
    ok("F2 意图字段映射", "7 意图字段集合精确匹配；ocr 不含 objects；spatial 只带三字段")

    # ---------- F3: 置信度门控与 needs_pixel_fallback ----------
    fr_low = copy.deepcopy(semantic)
    fr_low["objects"][1]["confidence"] = 0.62
    fr_low_slice = slice_semantic(fr_low, "objects", min_confidence=0.7)
    assert any(
        "objects[1].confidence=0.62" in item
        for item in fr_low_slice["needs_pixel_fallback"]
    ), f"F3: 低置信度对象未进入回退清单: {fr_low_slice['needs_pixel_fallback']}"
    assert len(fr_low_slice["fields"]["objects"]) == len(semantic["objects"]) - 1, (
        "F3: 低置信度对象未被裁掉"
    )
    fr_high_slice = slice_semantic(semantic, "objects", min_confidence=0.7)
    assert fr_high_slice["needs_pixel_fallback"] == [], (
        f"F3: 全高置信度时不应有回退: {fr_high_slice['needs_pixel_fallback']}"
    )
    fr_low_ocr = copy.deepcopy(semantic)
    fr_low_ocr["ocr"]["texts"][0]["confidence"] = 0.55
    fr_low_ocr_slice = slice_semantic(fr_low_ocr, "ocr", min_confidence=0.7)
    assert any(
        "ocr.texts[0].confidence=0.55" in item
        for item in fr_low_ocr_slice["needs_pixel_fallback"]
    ), "F3: 低置信度 OCR 文本未进入回退清单"
    fr_conf_all = slice_semantic(fr_low, "confidence", min_confidence=0.7)
    assert any(
        "objects[1].confidence=0.62" in item
        for item in fr_conf_all["needs_pixel_fallback"]
    ), "F3: confidence 意图未给出全量回退"
    ok("F3 置信度门控", "0.62 对象/0.55 OCR 均被裁并标注；高置信度零回退；confidence 全量")

    # ---------- F4: max_tokens 裁剪生效且结构合法 ----------
    fr_budget = slice_semantic(
        semantic, "describe", min_confidence=0.0, max_tokens=12
    )
    assert fr_budget["truncated_by_budget"] is True, "F4: 超预算未标记裁剪"
    assert fr_budget["token_estimate"] <= 12, (
        f"F4: 裁剪后仍超预算 {fr_budget['token_estimate']}"
    )
    assert isinstance(fr_budget["fields"], dict), "F4: 裁剪破坏 dict 结构"
    json.dumps(fr_budget["fields"], ensure_ascii=False, allow_nan=False)
    assert any(
        "token预算裁剪" in item for item in fr_budget["needs_pixel_fallback"]
    ), "F4: 裁剪路径未写入回退清单"
    fr_loose = slice_semantic(
        semantic, "describe", min_confidence=0.0, max_tokens=10000
    )
    assert fr_loose["truncated_by_budget"] is False, "F4: 预算充足却标记裁剪"
    fr_no_budget = slice_semantic(semantic, "describe", min_confidence=0.0)
    assert fr_loose["fields"] == fr_no_budget["fields"], "F4: 充足预算不应改变字段"
    ok("F4 token 预算裁剪", f"max=12 -> 估算 {fr_budget['token_estimate']}；truncated=True；dict 合法")

    # ---------- F5: 渲染含数据声明 / 无需读像素 / 回看像素提示 ----------
    fr_desc_prompt = render_fast_prompt(
        slice_semantic(semantic, "describe", min_confidence=0.0)
    )
    assert fr_desc_prompt.startswith("【数据声明】"), "F5: 数据声明不在开头"
    assert "示例/虚构" in fr_desc_prompt, "F5: 未显式标注示例/虚构"
    assert "仅据随图语义作答" in fr_desc_prompt, "F5: 缺少免像素作答说明"
    assert "无需读像素" in fr_desc_prompt, "F5: 缺少「无需读像素」"
    fr_fb_prompt = render_fast_prompt(fr_low_slice)
    assert "以下字段置信度不足，若问题依赖它们请回看像素" in fr_fb_prompt, (
        "F5: 低置信度缺少回看像素提示"
    )
    assert "objects[1].confidence=0.62" in fr_fb_prompt, "F5: 回退字段未列出"
    fr_budget_prompt = render_fast_prompt(fr_budget)
    assert "请回看像素" in fr_budget_prompt, "F5: 预算裁剪缺少回看像素提示"
    assert "非真实 tokenizer" in fr_budget_prompt, "F5: 未声明 token 为估算"
    ok("F5 极简提示词", "首行数据声明 + 无需读像素 + 两类回看像素提示齐全")

    # ---------- F6: CLI ask / fastread / bench 三命令 ----------
    fr_sif_path = TMP / "fr_sample.sif"
    fr_sif_path.write_bytes(encode_bytes(image, semantic))
    fr_ask = run_cli(["ask", "--sif", str(fr_sif_path), "--question", "图中有哪些物体？"])
    assert fr_ask.returncode == 0 and "Traceback" not in fr_ask.stderr, (
        f"F6: ask 失败 exit={fr_ask.returncode} stderr={fr_ask.stderr}"
    )
    assert "示例/虚构" in fr_ask.stdout and "无需读像素" in fr_ask.stdout
    assert "objects" in fr_ask.stdout, "F6: ask 未输出 objects 意图"
    fr_fast = run_cli([
        "fastread", "--sif", str(fr_sif_path), "--question", "图片里写了什么文字？",
    ])
    assert fr_fast.returncode == 0 and "Traceback" not in fr_fast.stderr, (
        f"F6: fastread 失败 exit={fr_fast.returncode} stderr={fr_fast.stderr}"
    )
    fr_json = json.loads(fr_fast.stdout)
    assert fr_json["intent"] == "ocr" and "objects" not in fr_json["fields"], (
        "F6: fastread JSON 意图/字段不符"
    )
    assert tuple(fr_json.keys()) == SLICED_KEYS, "F6: fastread JSON 键不符"
    fr_bench_cli = run_cli(["bench", "--sif", str(fr_sif_path)])
    assert fr_bench_cli.returncode == 0 and "Traceback" not in fr_bench_cli.stderr, (
        f"F6: bench 失败 exit={fr_bench_cli.returncode} stderr={fr_bench_cli.stderr}"
    )
    assert "估算" in fr_bench_cli.stdout and "非真实 tokenizer" in fr_bench_cli.stdout
    for fr_intent in BENCH_INTENTS:
        assert fr_intent in fr_bench_cli.stdout, f"F6: bench 缺意图 {fr_intent}"
    ok("F6 CLI 三命令", "ask/fastread/bench 均 exit=0，输出含预期片段，无 Traceback")

    # ---------- F7: 原 prompt/encode/decode/ai_decode 与 T9 基线一致 ----------
    fr_sample_sif = ROOT / "demo" / "sample.sif"
    fr_sample_sem = json.loads(
        (ROOT / "demo" / "semantic.json").read_text(encoding="utf-8")
    )
    fr_prompt = run_cli([
        "prompt", "--sif", str(fr_sample_sif), "--question", "图里有什么？",
    ])
    assert fr_prompt.returncode == 0, "F7: 原 prompt 命令行为改变"
    assert fr_prompt.stdout.strip() == build_prompt(
        fr_sample_sem, "图里有什么？"
    ).strip(), "F7: 原 prompt 输出与基线不一致"
    fr_dec_sem = TMP / "fr_baseline_sem.json"
    fr_dec_img = TMP / "fr_baseline_img.png"
    fr_decode = run_cli([
        "decode", "--sif", str(fr_sample_sif),
        "--out-semantic", str(fr_dec_sem), "--out-image", str(fr_dec_img),
    ])
    assert fr_decode.returncode == 0, "F7: 原 decode 命令行为改变"
    assert json.loads(fr_dec_sem.read_text(encoding="utf-8")) == fr_sample_sem, (
        "F7: 原 decode 语义与基线不一致"
    )
    assert fr_dec_img.read_bytes() == (ROOT / "demo" / "base.png").read_bytes(), (
        "F7: 原 decode 底图与基线不一致"
    )
    fr_reenc = TMP / "fr_baseline_reenc.sif"
    fr_encode = run_cli([
        "encode", "--image", str(fr_dec_img),
        "--semantic", str(fr_dec_sem), "--out", str(fr_reenc),
    ])
    assert fr_encode.returncode == 0, "F7: 原 encode 命令行为改变"
    assert fr_reenc.read_bytes() == fr_sample_sif.read_bytes(), (
        "F7: 原 encode 输出字节与 sample.sif 不一致"
    )
    fr_ai_sem = json.loads(
        (ROOT / "demo" / "semantic_ai.json").read_text(encoding="utf-8")
    )
    fr_ai_question = "这张图当初是怎么生成的？"
    fr_ai_cli = run_cli([
        "ai_decode", "--sif", str(ROOT / "demo" / "sample_ai.sif"),
        "--question", fr_ai_question,
    ])
    assert fr_ai_cli.returncode == 0, "F7: 原 ai_decode 命令行为改变"
    assert fr_ai_cli.stdout.strip() == _fr_decode_ai_intent_text(
        fr_ai_sem, fr_ai_question
    ).strip(), "F7: 原 ai_decode 输出与基线不一致"
    ok("F7 原命令零改动", "prompt/encode/decode/ai_decode 用 demo 样本实测与基线逐字一致")

    # ---------- F8: 移除 T2-FR 块后 selftest.py 回到基线哈希 ----------
    fr_tag = "T2-" + "FR"
    fr_begin_marker = b"    # " + b"==== " + fr_tag.encode() + b" BEGIN ====\n"
    fr_end_marker = b"    # " + b"==== " + fr_tag.encode() + b" END ====\n"
    fr_selftest_bytes = (HERE / "selftest.py").read_bytes()
    fr_start = fr_selftest_bytes.index(fr_begin_marker)
    fr_stop = fr_selftest_bytes.index(fr_end_marker, fr_start) + len(fr_end_marker)
    fr_reconstructed = fr_selftest_bytes[:fr_start] + fr_selftest_bytes[fr_stop:]
    fr_reconstructed_sha = _fr_hashlib.sha256(fr_reconstructed).hexdigest()
    assert fr_reconstructed_sha == (
        "7e89d4b3e5c445fbab874e44bc78cca467c5740ad2319c3a2f91ea603e3e77b7"
    ), f"F8: 移除 T2-FR 块后哈希异常 {fr_reconstructed_sha}"
    for fr_label in original_labels + ["V7 = 本次真实运行记录"]:
        assert fr_label.encode("utf-8") in fr_reconstructed, (
            f"F8: 原断言标记 {fr_label} 丢失"
        )
    ok("F8 增量块可逆", f"移除 T2-FR 后 SHA256={fr_reconstructed_sha}；V1–V8 标记仍在")

    # ---------- F9: 核心基线文件零改动 ----------
    fr_expected_hashes = [
        (HERE / "sif_core.py",
         "e7d8962fdf4c99706558b8c8ee056ef68ae5888bde5ca49051a4c5bd94f69eed"),
        (HERE / "build_prompt.py",
         "0d1cf56c67c5ca85fe44b4c370e0ac45f35ebc39bc2974db9c4a62ce6913788c"),
        (ROOT / "SPEC.md",
         "f8a5260c806ccd5009248a00f60bce61ca353a48243eaec2c55daa89cd42c61e"),
    ]
    for fr_path, fr_sha in fr_expected_hashes:
        assert _fr_hashlib.sha256(fr_path.read_bytes()).hexdigest() == fr_sha, (
            f"F9: 核心基线文件被改动 {fr_path.name}"
        )
    ok("F9 核心文件零改动", "sif_core.py / build_prompt.py / SPEC.md 三文件 SHA256 与基线一致")

    # ---------- F10: 口语问句路由（QA-FR-001 / P2） ----------
    fr_colloquial_cases = [
        ("有几个杯子？", "objects"),
        ("有哪些元素？", "objects"),
        ("数数看有几个盘子和杯子", "objects"),
        ("谁画的？", "provenance"),
        ("图片上写的啥字？", "ocr"),
        ("杯子在碟子上面吗？", "spatial"),
        ("这些结果可信吗？", "confidence"),
        ("给我讲讲这张图片", "describe"),
        ("写了什么文字？", "ocr"),
        ("图里有什么文字？", "ocr"),
    ]
    for fr_question, fr_expected in fr_colloquial_cases:
        fr_got = classify_intent(fr_question)
        assert fr_got == fr_expected, (
            f"F10: 口语问句「{fr_question}」误判为 {fr_got}，应为 {fr_expected}"
        )
        fr_colloquial_slice = slice_semantic(
            semantic, fr_got, min_confidence=0.7
        )
        assert set(fr_colloquial_slice["fields"].keys()) == fr_expected_keys[fr_got], (
            f"F10: 「{fr_question}」命中 {fr_got} 后字段交叉污染: "
            f"{set(fr_colloquial_slice['fields'].keys())}"
        )
    ok("F10 口语问句路由", "10/10 命中期望意图；字段无交叉污染；全程无异常")
    # ==== T2-FR END ====
    # ==== T2-WM END ====
    # ==== T2-AI END ====
    print("\n[ALL PASS] V1-V6 + V8 全部断言通过；V7 = 本次真实运行记录。")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"[FAIL] {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
