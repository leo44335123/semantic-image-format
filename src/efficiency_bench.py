"""常规视觉读图 vs SIF FastRead 读语义 —— 真实口径效率对比基准（T19 叠加层）。

本模块是**纯叠加**实现：只新增文件，不改动 sif_core / fast_read / build_prompt /
SPEC.md / demo 数据 / 任何既有报告。 不调用任何 API、不联网。

计量口径（三者严格分列，禁止混用）：
  1. 文本侧 —— tiktoken o200k_base 真实 tokenizer 计数（非 fast_read.estimate_tokens 估算）。
  2. 视觉侧 —— OpenAI 官方 32px patch 规则的**建模值**（patch_count = ceil(w/32)*ceil(h/32)；
     billable = ceil(patch_count * multiplier)），multiplier 官方公开片段未给出具体数值，
     本轮不取值、不编造费用，只呈现乘数前 patch 数。
  3. 耗时侧 —— 纯本地测量（SIF trailer 解析 / Pillow 逐像素遍历），
     与「模型推理延迟」无关，绝不冒充推理耗时。

数据声明：demo/semantic.json 的语义为示例/虚构，不代表任何真实 AI 识别结果。
"""

import functools
import json
import math
import os
import statistics
import subprocess
import sys
import time

# ---------------------------------------------------------------------------
# 强制依赖：tiktoken。禁止静默降级为估算值冒充真实 token。
# ---------------------------------------------------------------------------
try:
    import tiktoken
except ImportError as _exc:  # pragma: no cover - environment guard
    raise SystemExit(
        "[efficiency_bench] 致命错误：tiktoken 不可用，无法进行真实 tokenizer 计数。"
        "本工具禁止用估算值冒充真实 token，也不会静默降级。"
        "请先安装 tiktoken 后重试（本轮基线：tiktoken 0.14.0 / o200k_base）。"
    ) from _exc

# 复用既有实现（只读导入，不修改）
_HERE = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_HERE)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import sif_core                                  # noqa: E402
from build_prompt import build_prompt            # noqa: E402
from fast_read import (                          # noqa: E402
    BENCH_INTENTS,
    estimate_tokens,
    render_fast_prompt,
    slice_semantic,
)

DEMO_DIR = os.path.join(_PROJECT_ROOT, "demo")
SEMANTIC_PATH = os.path.join(DEMO_DIR, "semantic.json")
SIF_PATH = os.path.join(DEMO_DIR, "sample.sif")
LEGACY_BENCH_PATH = os.path.join(DEMO_DIR, "fastread_bench.txt")
RESULTS_PATH = os.path.join(DEMO_DIR, "efficiency_results.json")
REPORT_PATH = os.path.join(DEMO_DIR, "efficiency_report.md")

DEFAULT_ENCODING = "o200k_base"
TOKEN_METHOD = "tiktoken o200k_base (real tokenizer)"
VISION_METHOD = "OpenAI 官方 32px patch 规则建模"
DATA_STATUS = "示例/虚构"
MIN_CONFIDENCE = 0.7  # 与 fast_read.bench_compare 默认阈值一致

MULTIPLIER_NOTE = (
    "billable token = patch_count × multiplier，multiplier 依模型而异；"
    "官方文档可抓取片段未给出具体数值 → 本次未取值（数据不足），不编造计费 token。"
)
BUDGET_NOTE = (
    "主理人查证官方公开文档：gpt-5.4/5.5 有 patch budget（2500/10000，超出按官方规则缩放）；"
    "gpt-4o/4.1 采用 tile 规则（low 档固定 / high 档按 tile）。"
    "预算/tile 规则与 patch 口径不同，本基准只做 32px patch 建模，不外推计费值。"
)

HONEST_BOUNDARIES = [
    "1. 512×512 图在官方 patch 口径下约 256 patches（乘数前），SIF ocr 紧凑切片 144 真 token → 更省；"
    "但 SIF 渲染后提示词为 337 真 token，反而多于 256 patches（乘数前），优势在渲染口径下反转。",
    "2. 64×64 小图仅 4 patches（乘数前；远程计费 low 档为固定 token），SIF 切片 144–229 真 token → "
    "小图场景 SIF 未必更省，不能宣称普遍优势。",
    "3. 视觉侧 token 是官方规则的建模值（且 multiplier 未取值），不是 API 实测账单；"
    "文本侧是 tiktoken 真实计数，也不是任何模型的实际计费账单。两者均非真实费用。",
    "4. 推理延迟、准确率、费用：数据不足（不接真实 API、demo 语义为示例/虚构），一律不给出数字，"
    "仅提供本地解析/像素遍历耗时并明确标注非模型推理。",
    "5. 省 token 的适用条件：大图 + 窄意图 + 紧凑切片 + 高分辨率场景；"
    "全量注入或渲染提示词时优势消失甚至反转（见边界 1/2）。",
]


# ---------------------------------------------------------------------------
# shell 实取时间戳（禁止手算 / 硬编码）
# ---------------------------------------------------------------------------
def shell_timestamp():
    """用 shell `date -Iseconds` 实取带时区时间戳；失败则明确报错，不伪造。"""
    try:
        out = subprocess.check_output(["date", "-Iseconds"], text=True).strip()
    except Exception as exc:
        raise RuntimeError(
            "无法通过 shell `date -Iseconds` 实取时间戳；本工具禁止手算/硬编码时间戳。"
        ) from exc
    if not out:
        raise RuntimeError("`date -Iseconds` 返回空值，拒绝继续。")
    return out


# ---------------------------------------------------------------------------
# A1. 真实 tokenizer 计数
# ---------------------------------------------------------------------------
@functools.lru_cache(maxsize=8)
def _encoding(encoding_name):
    return tiktoken.get_encoding(encoding_name)


def count_real_tokens(text, encoding_name=DEFAULT_ENCODING):
    """用 tiktoken 真实 tokenizer 计数；tiktoken 不可用时模块导入即已失败退出。"""
    if not isinstance(text, str):
        text = str(text)
    return len(_encoding(encoding_name).encode(text))


# ---------------------------------------------------------------------------
# A2. 官方视觉 patch 规则建模（乘数前）
# ---------------------------------------------------------------------------
def vision_patch_count(width, height, patch=32):
    """把图像尺寸映射为官方 32px patch 覆盖口径下的 patch 数。

    返回 dict 中 ``patch_count`` 为乘数前 patch 数；``billable_tokens`` 恒为 None，
    因为 multiplier 数据不足，绝不编造。
    """
    width = int(width)
    height = int(height)
    patch = int(patch)
    if width <= 0 or height <= 0 or patch <= 0:
        raise ValueError("width / height / patch 必须为正整数")
    cols = math.ceil(width / patch)
    rows = math.ceil(height / patch)
    return {
        "width": width,
        "height": height,
        "patch": patch,
        "cols": cols,
        "rows": rows,
        "patch_count": cols * rows,
        "formula": "patch_count = ceil(width/patch) * ceil(height/patch)",
        "multiplier": None,
        "billable_tokens": None,
        "billable_formula": "billable_tokens = ceil(patch_count * multiplier)",
        "multiplier_note": MULTIPLIER_NOTE,
        "model_budget_note": BUDGET_NOTE,
        "data_status": DATA_STATUS,
        "token_method": TOKEN_METHOD,
        "vision_method": VISION_METHOD,
        "is_api_measured": False,
    }


# ---------------------------------------------------------------------------
# A3. 历史旧估算值（磁盘实读，不硬编码）
# ---------------------------------------------------------------------------
def load_legacy_bench(path=LEGACY_BENCH_PATH):
    """从既有 demo/fastread_bench.txt 读取旧估算值，作为历史口径并列展示。

    该文件为历史快照（全量文本 1246 字符），与当前 build_prompt 输出（1242 字符）
    不完全一致；差异本身在报告中如实说明。
    """
    legacy = {"source": os.path.relpath(path, _PROJECT_ROOT).replace("\\", "/"),
              "generated_at": None, "full": {}, "intents": {}}
    if not os.path.isfile(path):
        return legacy
    with open(path, "r", encoding="utf-8") as handle:
        for raw in handle:
            line = raw.strip()
            if line.startswith("# 生成时间"):
                legacy["generated_at"] = line.split("：", 1)[-1].strip()
            if not line.startswith("|") or "---" in line:
                continue
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if len(cells) < 5:
                continue
            scope, intent, chars, est, comp = cells[:5]
            try:
                record = {
                    "chars": int(chars),
                    "old_estimate_tokens": int(est),
                    "old_reported_compression": float(comp.rstrip("x")),
                }
            except ValueError:
                continue
            if scope == "全量":
                legacy["full"] = record
            elif scope == "切片":
                legacy["intents"][intent] = record
    return legacy


# ---------------------------------------------------------------------------
# A4. SIF 文本侧基准（真实 token + 旧估算并列）
# ---------------------------------------------------------------------------
def bench_sif(semantic, min_confidence=MIN_CONFIDENCE, legacy=None):
    """全量 prompt 与六意图切片的真实 token 基准。

    三口径并列表述：
      * ``real_tokens``       —— tiktoken o200k_base 真 token（主口径）
      * ``old_estimate_tokens``—— 历史 demo/fastread_bench.txt 旧估算（并列，不混用）
      * ``same_text_estimate_tokens`` —— 用当前文本重算的 fast_read.estimate_tokens
    """
    if legacy is None:
        legacy = load_legacy_bench()

    full_text = build_prompt(semantic)
    full_real = count_real_tokens(full_text)
    full_legacy = legacy.get("full", {})
    full_result = {
        "scope": "全量",
        "intent": "v1 prompt",
        "chars": len(full_text),
        "real_tokens": full_real,
        "old_estimate_tokens": full_legacy.get("old_estimate_tokens"),
        "same_text_estimate_tokens": estimate_tokens(full_text),
        "old_reported_compression": 1.0,
        "real_compression": 1.0,
        "compression_basis": "self (baseline)",
    }

    intents = {}
    for intent in BENCH_INTENTS:
        sliced = slice_semantic(semantic, intent, min_confidence=min_confidence)
        # 与 fast_read.bench_compare 完全同一份紧凑 JSON 文本
        compact_text = json.dumps(
            sliced["fields"], ensure_ascii=False, separators=(",", ":")
        )
        rendered_text = render_fast_prompt(sliced)
        compact_real = count_real_tokens(compact_text)
        rendered_real = count_real_tokens(rendered_text)
        legacy_row = legacy.get("intents", {}).get(intent, {})
        intents[intent] = {
            "scope": "切片",
            "intent": intent,
            "compact_chars": len(compact_text),
            "compact_real_tokens": compact_real,
            "compact_old_estimate_tokens": legacy_row.get("old_estimate_tokens"),
            "compact_same_text_estimate_tokens": sliced["token_estimate"],
            "rendered_chars": len(rendered_text),
            "rendered_real_tokens": rendered_real,
            "rendered_compression_vs_full": round(full_real / rendered_real, 2)
            if rendered_real else 0.0,
            "real_compression": round(full_real / compact_real, 2)
            if compact_real else 0.0,
            "old_reported_compression": legacy_row.get("old_reported_compression"),
            "data_status": sliced.get("data_status", DATA_STATUS),
        }

    return {
        "data_status": DATA_STATUS,
        "token_method": TOKEN_METHOD,
        "vision_method": VISION_METHOD,
        "min_confidence": min_confidence,
        "full": full_result,
        "intents": intents,
        "compression_method_note": (
            "真实压缩比 = 全量真 token / 紧凑切片真 token；"
            "旧报告压缩比 = 全量字符 / 切片字符（历史 bench 口径，本质是字符比而非 token 比）。"
        ),
        "estimate_gap_note": (
            "旧估算口径为 CJK 字符 1.5 / 其他字符 0.3 后向上取整，并非真实 BPE；"
            "差异来源：①旧报告压缩比是字符比不是 token 比；"
            "②估算把 ASCII 结构符按 0.3 低估（紧凑 JSON 以 ASCII 标点/键名为主，真实 BPE 约 2.5 字符/token）；"
            "③历史快照全量文本 1246 字符，当前 build_prompt 为 1242 字符，故旧估算 877 vs 当前同文本 873。"
        ),
    }


# ---------------------------------------------------------------------------
# A5. 本地耗时实测（绝非模型推理延迟）
# ---------------------------------------------------------------------------
def measure_parse_time(sif_bytes, repeats=200):
    """用 sif_core.decode_bytes 实测本地解析耗时（含 magic 定位 / CRC32 / schema 校验）。"""
    repeats = int(repeats)
    if repeats <= 0:
        raise ValueError("repeats 必须为正整数")
    samples_ms = []
    checksum = None
    for _ in range(repeats):
        t0 = time.perf_counter()
        image_bytes, semantic = sif_core.decode_bytes(sif_bytes)
        samples_ms.append((time.perf_counter() - t0) * 1000.0)
        if checksum is None:
            checksum = (len(image_bytes), semantic.get("schema_version"))
    ordered = sorted(samples_ms)
    return {
        "repeats": repeats,
        "sif_bytes": len(sif_bytes),
        "decode_ok": True,
        "image_bytes_and_schema": checksum,
        "mean_ms": round(statistics.fmean(samples_ms), 4),
        "median_ms": round(statistics.median(samples_ms), 4),
        "min_ms": round(ordered[0], 4),
        "max_ms": round(ordered[-1], 4),
        "note": (
            "纯本地 SIF trailer 解析（magic 反向定位 + payload_len/CRC32 校验 + JSON schema 校验），"
            "不代表模型推理延迟、不代表 API 往返耗时。"
        ),
        "data_status": DATA_STATUS,
        "token_method": TOKEN_METHOD,
        "vision_method": VISION_METHOD,
        "is_api_measured": False,
    }


def measure_pixel_scan_time(width=512, height=512, repeats=5):
    """用 Pillow load() 逐像素访问模拟「读图」，仅本地遍历，非模型推理。"""
    width, height, repeats = int(width), int(height), int(repeats)
    if width <= 0 or height <= 0 or repeats <= 0:
        raise ValueError("width / height / repeats 必须为正整数")
    result = {
        "width": width,
        "height": height,
        "pixels_per_run": width * height,
        "repeats": repeats,
        "available": False,
        "per_run_ms": [],
        "note": (
            "仅本地像素遍历（Pillow Image.load() 逐像素访问），非模型推理、非 API 计费；"
            "checksum 用于证明像素确被读取（防止空循环）。"
        ),
        "data_status": DATA_STATUS,
        "token_method": TOKEN_METHOD,
        "vision_method": VISION_METHOD,
        "is_api_measured": False,
    }
    try:
        from PIL import Image
    except ImportError:
        result["reason"] = "Pillow 不可用（数据不足），未产出耗时数字，不估算。"
        return result

    image = Image.new("RGB", (width, height))
    pixels = image.load()
    checksum = 0
    for _ in range(repeats):
        t0 = time.perf_counter()
        acc = 0
        for y in range(height):
            for x in range(width):
                r, g, b = pixels[x, y]
                acc += r + g + b
        result["per_run_ms"].append(round((time.perf_counter() - t0) * 1000.0, 4))
        checksum = acc % 1000003
    result["available"] = True
    result["checksum_mod_1000003"] = checksum
    result["mean_ms"] = round(statistics.fmean(result["per_run_ms"]), 4)
    result["median_ms"] = round(statistics.median(result["per_run_ms"]), 4)
    return result


# ---------------------------------------------------------------------------
# A6. 报告渲染
# ---------------------------------------------------------------------------
def _fmt(value, suffix=""):
    return "数据不足" if value is None else f"{value}{suffix}"


def render_markdown(results):
    """把结果渲染为含三口径主对比表的 Markdown 文本。"""
    bench = results["token_comparison"]
    full = bench["full"]
    vision = results["vision_model"]
    timing = results["local_timing"]
    lines = [
        "# 常规视觉读图 vs SIF FastRead 读语义 —— 真实口径效率对比",
        "",
        f"- 生成时间：`{results['generated_at']}`（shell `date -Iseconds` 实取）",
        f"- data_status: `{results['data_status']}`",
        f"- token_method: `{results['token_method']}`",
        f"- vision_method: `{results['vision_method']}`",
        "",
        "## 1. 主对比表（三口径分列，禁止混用）",
        "",
        "| 对比对象 | 口径 | 计量值 | 是否 API 实测 | 备注 |",
        "|---|---|---:|---|---|",
    ]
    for sample in vision["samples"]:
        lines.append(
            f"| 常规视觉读图 {sample['width']}×{sample['height']} | 官方 32px patch 规则（乘数前） | "
            f"{sample['patch_count']} patch | 否（规则建模） | "
            f"ceil({sample['width']}/32)×ceil({sample['height']}/32)={sample['cols']}×{sample['rows']}；"
            "billable 未取值（数据不足） |"
        )
    lines.append(
        f"| SIF 全量 prompt | tiktoken 真实 token | {full['real_tokens']} token | 否（本地 tokenizer 实测） | "
        f"{full['chars']} 字符；旧估算 {_fmt(full['old_estimate_tokens'])} 仅并列 |"
    )
    for intent, row in bench["intents"].items():
        lines.append(
            f"| SIF 切片 {intent}（紧凑） | tiktoken 真实 token | {row['compact_real_tokens']} token | "
            f"否（本地 tokenizer 实测） | {row['compact_chars']} 字符；旧估算 "
            f"{_fmt(row['compact_old_estimate_tokens'])} |"
        )
        lines.append(
            f"| SIF 切片 {intent}（渲染提示词） | tiktoken 真实 token | {row['rendered_real_tokens']} token | "
            f"否（本地 tokenizer 实测） | {row['rendered_chars']} 字符；相对全量 "
            f"{row['rendered_compression_vs_full']:.2f}x |"
        )
    lines.extend([
        "",
        "## 2. 真实压缩比 vs 旧估算压缩比（并列表）",
        "",
        "| 意图 | 紧凑切片真 token | 真实压缩比（真 token） | 旧报告压缩比（历史字符比） | 旧估算 token（历史） |",
        "|---|---:|---:|---:|---:|",
    ])
    for intent, row in bench["intents"].items():
        lines.append(
            f"| {intent} | {row['compact_real_tokens']} | {row['real_compression']:.2f}x | "
            f"{_fmt(row['old_reported_compression'], 'x')} | "
            f"{_fmt(row['compact_old_estimate_tokens'])} |"
        )
    lines.extend([
        "",
        f"差异原因：{bench['estimate_gap_note']}",
        f"口径说明：{bench['compression_method_note']}",
        "",
        "## 3. 视觉 patch 规则与边界",
        "",
        f"- 规则：{vision['formula']}",
        f"- 乘数：{MULTIPLIER_NOTE}",
        f"- 预算：{BUDGET_NOTE}",
        "",
        "| 尺寸 | cols | rows | patch_count（乘数前） | billable token |",
        "|---|---:|---:|---:|---|",
    ])
    for sample in vision["samples"]:
        lines.append(
            f"| {sample['width']}×{sample['height']} | {sample['cols']} | {sample['rows']} | "
            f"{sample['patch_count']} | 数据不足（multiplier 未取值） |"
        )
    lines.extend([
        "",
        "## 4. 本地耗时（非模型推理）",
        "",
        f"- SIF 解析：repeats={timing['parse']['repeats']}，均值 {timing['parse']['mean_ms']} ms，"
        f"中位 {timing['parse']['median_ms']} ms。{timing['parse']['note']}",
        f"- 像素遍历：{timing['pixel_scan']['width']}×{timing['pixel_scan']['height']}，"
        f"repeats={timing['pixel_scan']['repeats']}，"
        + (
            f"均值 {timing['pixel_scan']['mean_ms']} ms，中位 {timing['pixel_scan']['median_ms']} ms。"
            if timing["pixel_scan"].get("available")
            else "数据不足（" + timing["pixel_scan"].get("reason", "不可用") + "）。"
        )
        + timing["pixel_scan"]["note"],
        "",
        "## 5. 诚实边界（逐条）",
        "",
    ])
    lines.extend(HONEST_BOUNDARIES)
    lines.extend([
        "",
        "## 6. 适用 / 不适用矩阵",
        "",
        "| 场景 | 结论 | 依据 |",
        "|---|---|---|",
        "| 大图 + 窄意图 + 紧凑切片 | 适用（省 token） | 512×512 视觉 256 patches（乘数前） vs ocr 紧凑 144 真 token |",
        "| 小图（64×64） | 不适用 / 未必更省 | 4 patches（乘数前）/ low 档固定 token vs 切片 144–229 真 token |",
        "| 全量注入 prompt | 不适用 | 全量 835 真 token，无切片压缩 |",
        "| 渲染后提示词 | 不适用 / 反转 | ocr 渲染 337 真 token > 512×512 的 256 patches（乘数前） |",
        "| 推理延迟 / 准确率 / 费用 | 数据不足 | 不接 API、语义示例/虚构，不给出数字 |",
        "",
        "## 7. 复现",
        "",
        "```bash",
        "python src/efficiency_bench.py",
        "python -c \"import json;json.load(open('demo/efficiency_results.json',encoding='utf-8'))\"",
        "sha256sum -c DELIVERABLES_T19.sha256",
        "```",
        "",
        "注：重跑会用 shell `date -Iseconds` 刷新时间戳并重新实测本地耗时，"
        "因此 JSON/MD 内容会变化；DELIVERABLES_T19.sha256 固定的是交付快照。",
        "",
    ])
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# A7. main
# ---------------------------------------------------------------------------
def main():
    with open(SEMANTIC_PATH, "r", encoding="utf-8") as handle:
        semantic = json.load(handle)
    with open(SIF_PATH, "rb") as handle:
        sif_bytes = handle.read()

    legacy = load_legacy_bench()
    results = {
        "data_status": DATA_STATUS,
        "token_method": TOKEN_METHOD,
        "vision_method": VISION_METHOD,
        "generated_at": shell_timestamp(),
        "description": (
            "常规视觉读图（官方 patch 规则建模） vs SIF FastRead 读语义（tiktoken 真 token）"
            "效率对比；demo 语义为示例/虚构，非真实识别结果；不调用任何 API、不联网。"
        ),
        "token_comparison": bench_sif(semantic, legacy=legacy),
        "vision_model": {
            "data_status": DATA_STATUS,
            "token_method": TOKEN_METHOD,
            "vision_method": VISION_METHOD,
            "formula": "patch_count = ceil(width/32) * ceil(height/32)",
            "multiplier_note": MULTIPLIER_NOTE,
            "model_budget_note": BUDGET_NOTE,
            "samples": [
                vision_patch_count(64, 64),
                vision_patch_count(512, 512),
            ],
            "is_api_measured": False,
        },
        "local_timing": {
            "data_status": DATA_STATUS,
            "token_method": TOKEN_METHOD,
            "vision_method": VISION_METHOD,
            "parse": measure_parse_time(sif_bytes, repeats=200),
            "pixel_scan": measure_pixel_scan_time(512, 512, repeats=5),
            "disclaimer": "以上均为本地实测，不是模型推理延迟；推理延迟/准确率/费用：数据不足。",
        },
        "legacy_benchmark": legacy,
        "honest_boundaries": HONEST_BOUNDARIES,
    }

    with open(RESULTS_PATH, "w", encoding="utf-8") as handle:
        json.dump(results, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    with open(REPORT_PATH, "w", encoding="utf-8") as handle:
        handle.write(render_markdown(results))

    full = results["token_comparison"]["full"]
    ocr = results["token_comparison"]["intents"]["ocr"]
    samples = results["vision_model"]["samples"]
    print(f"[efficiency_bench] generated_at={results['generated_at']}")
    print(f"[efficiency_bench] full real_tokens={full['real_tokens']}")
    print(f"[efficiency_bench] ocr compact={ocr['compact_real_tokens']} rendered={ocr['rendered_real_tokens']}")
    print(f"[efficiency_bench] patches 64={samples[0]['patch_count']} 512={samples[1]['patch_count']}")
    print(f"[efficiency_bench] wrote {os.path.relpath(RESULTS_PATH, _PROJECT_ROOT)}")
    print(f"[efficiency_bench] wrote {os.path.relpath(REPORT_PATH, _PROJECT_ROOT)}")
    return results


if __name__ == "__main__":
    main()
