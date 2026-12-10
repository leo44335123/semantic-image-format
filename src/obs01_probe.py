"""OBS-01 reproducible grid probe: real JPEG compression vs RS correction window.

Purpose: close T8 observation OBS-01 with a systematic, honest experiment.
Question: does a real JPEG round trip ever produce an intermediate bit-error
state where RS(255,128) actually corrects symbols AND decode status stays OK?

Design:
  1. grid branch   : strength x JPEG-quality grid; embed -> JPEG -> extract ->
                     bit_error_count -> decode_watermark (real Pillow JPEG).
  2. composite branch: start from a grid case that came back biterr=0 (clean),
                     inject local 8x8 block luminance perturbations at several
                     amplitudes, then measure again. This is the positive
                     control proving RS correction is real on pixel-domain
                     disturbance even though the JPEG path has no window.

Constraints: standard library + Pillow only; no numpy/scipy/cv2; no GPU.
All recognition fields come from make_wm_demo.build_wm_semantic and are
explicitly EXAMPLE/FICTIONAL. No live model API is called. The only real
value is the timestamp, obtained from shell `date -Iseconds`.

This is an ADDITIVE investigation script: it never modifies core artifacts.
"""

import argparse
import hashlib
import io
import json
import platform
import random
import subprocess
import sys
from collections import Counter
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from dct_watermark import (  # noqa: E402
    bit_error_count,
    embed_watermark,
    extract_watermark,
    psnr,
)
from make_wm_demo import build_wm_semantic, make_base512_png  # noqa: E402
from watermark_payload import decode_watermark, encode_watermark, rs_decode  # noqa: E402

SIZE = 512
DEFAULT_STRENGTHS = "6,8,10,12,14,16,18,20,24,28"
DEFAULT_QUALITIES = "24..75"
DEFAULT_SEED = 44771103
DEFAULT_OUT = ROOT / "demo" / "_obs01" / "obs01_results.json"

# Positive-control perturbation grid: local blocks outside the sentinel carrier
# (payload byte 0 is carried by blocks 0..15), amplitude in RGB luma steps.
COMPOSITE_BLOCK_COUNTS = (5, 20, 80)
COMPOSITE_AMPLITUDES = (1, 2, 4, 8, 12, 20, 32)


def shell_now():
    """ISO8601 timestamp from shell `date -Iseconds`, never computed by hand."""
    try:
        return subprocess.check_output(["date", "-Iseconds"], text=True).strip()
    except FileNotFoundError:
        return subprocess.check_output(["bash", "-lc", "date -Iseconds"], text=True).strip()


def parse_range_list(text):
    """Parse '24..75', '40,50,75' or mixed forms into a sorted unique int list."""
    values = []
    for token in text.split(","):
        token = token.strip()
        if not token:
            continue
        if ".." in token:
            left, right = token.split("..", 1)
            start, end = int(left), int(right)
            if end < start:
                raise ValueError(f"descending range is not allowed: {token}")
            values.extend(range(start, end + 1))
        else:
            values.append(int(token))
    if not values:
        raise ValueError("empty parameter list")
    return sorted(set(values))


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    return sha256_bytes(Path(path).read_bytes())


def jpeg_roundtrip(pixels, quality):
    """Real Pillow JPEG encode+decode; return (decoded RGB bytes, jpeg bytes)."""
    buffer = io.BytesIO()
    Image.frombytes("RGB", (SIZE, SIZE), pixels).save(buffer, format="JPEG", quality=quality)
    jpeg_bytes = buffer.getvalue()
    with Image.open(io.BytesIO(jpeg_bytes)) as image:
        decoded = image.convert("RGB").tobytes()
    return decoded, jpeg_bytes


def measure(payload, extracted, expected_caption):
    """Shared measurement口径: biterr / status / rs_corrected / caption_ok.

    rs_decode_estimate_t is only populated on decode failure, where
    decode_watermark() soft-degrades and drops the RS estimate. It is recorded
    as diagnostic evidence, not as a successful correction.
    """
    result = decode_watermark(extracted)
    status = result["status"]
    fields = result["fields"]
    biterr = bit_error_count(payload, extracted)
    rs_corrected = fields["rs_corrected_symbols"] if fields else None
    caption_ok = bool(fields and fields["caption"]["short"] == expected_caption)
    estimate_t = None
    if status != "OK":
        _, estimate_t = rs_decode(list(extracted[1:]))
    return {
        "biterr": biterr,
        "status": status,
        "rs_corrected": rs_corrected,
        "caption_ok": caption_ok,
        "rs_decode_estimate_t_on_failure": estimate_t,
    }


def perturb_blocks(pixels, seed, block_count, amplitude):
    """Per-pixel random luminance jitter in selected non-sentinel 8x8 blocks.

    Same physical disturbance model as T8 C7 'directed block perturbation':
    each pixel gets v = rng.randint(-amplitude, amplitude), applied equally to
    R/G/B so chroma is unchanged. Unlike a uniform block offset (which only
    touches DC), this genuinely perturbs the mid-frequency conjugate pair.
    """
    rng = random.Random(seed)
    blocks = rng.sample(range(16, (SIZE // 8) ** 2), block_count)
    out = bytearray(pixels)
    for block_index in blocks:
        bx = block_index % (SIZE // 8)
        by = block_index // (SIZE // 8)
        for y in range(8):
            for x in range(8):
                base = ((by * 8 + y) * SIZE + bx * 8 + x) * 3
                delta = rng.randint(-amplitude, amplitude)
                for channel in range(3):
                    out[base + channel] = max(0, min(255, out[base + channel] + delta))
    return bytes(out), sorted(blocks)


def stats(cases):
    """Aggregate statistics for one branch of the experiment."""
    statuses = Counter(case["status"] for case in cases)
    nonzero = [case["biterr"] for case in cases if case["biterr"] > 0]
    return {
        "total_cases": len(cases),
        "biterr_zero_count": sum(1 for case in cases if case["biterr"] == 0),
        "status_distribution": dict(sorted(statuses.items())),
        "ok_rs_corrected_positive_count": sum(
            1 for case in cases
            if case["status"] == "OK" and (case["rs_corrected"] or 0) > 0
        ),
        "rs_corrected_positive_any_status_count": sum(
            1 for case in cases if (case["rs_corrected"] or 0) > 0
        ),
        "rs_fail_count": statuses.get("RS_FAIL", 0),
        "not_found_count": statuses.get("NOT_FOUND", 0),
        "min_nonzero_biterr": min(nonzero) if nonzero else None,
        "max_biterr": max((case["biterr"] for case in cases), default=None),
    }


def print_table(title, cases):
    print(f"\n--- {title} ({len(cases)} cases) ---")
    print(f"{'idx':>4} {'s':>4} {'q':>4} {'jpegB':>7} {'psnr':>7} "
          f"{'biterr':>7} {'status':<12} {'rs':>5} {'cap':>3}")
    for case in cases:
        rs = case["rs_corrected"]
        strength = case.get("strength", case.get("base_strength"))
        quality = case.get("quality", case.get("base_quality"))
        print(
            f"{case['index']:>4} {strength:>4.1f} {quality:>4} "
            f"{case['jpeg_bytes']:>7} {case['psnr_db']:>7.2f} "
            f"{case['biterr']:>7} {case['status']:<12} "
            f"{'-' if rs is None else rs:>5} {'Y' if case['caption_ok'] else 'N':>3}"
        )


def print_summary(label, data):
    print(f"\n--- {label} ---")
    print(f"total_cases                       = {data['total_cases']}")
    print(f"biterr_zero_count                 = {data['biterr_zero_count']}")
    print(f"RS_FAIL_count                     = {data['rs_fail_count']}")
    print(f"NOT_FOUND_count                   = {data['not_found_count']}")
    print(f"OK_and_rs_corrected_gt_0_count    = {data['ok_rs_corrected_positive_count']}")
    print(f"min_nonzero_biterr                = {data['min_nonzero_biterr']}")
    print(f"status_distribution               = {data['status_distribution']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strengths", default=DEFAULT_STRENGTHS,
                        help="comma list / a..b range of embedding strengths")
    parser.add_argument("--qualities", default=DEFAULT_QUALITIES,
                        help="comma list / a..b range of JPEG qualities")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED,
                        help="integer seed for deterministic block selection")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT,
                        help="output JSON path")
    args = parser.parse_args()

    strengths = [float(value) for value in parse_range_list(args.strengths)]
    qualities = parse_range_list(args.qualities)
    if any(value <= 0 for value in strengths):
        raise ValueError("strength must be positive")
    if any(not 1 <= value <= 100 for value in qualities):
        raise ValueError("JPEG quality must be within 1..100")

    started = shell_now()
    base_bytes = make_base512_png()
    semantic = build_wm_semantic(base_bytes)
    payload = encode_watermark(semantic)
    expected_caption = semantic["caption"]["short"]
    with Image.open(io.BytesIO(base_bytes)) as image:
        base_pixels = image.convert("RGB").tobytes()

    print(f"[obs01_probe] started_at={started} (shell date -Iseconds)")
    print(f"[obs01_probe] strengths={strengths}")
    print(f"[obs01_probe] qualities={qualities[0]}..{qualities[-1]} (n={len(qualities)})")
    print(f"[obs01_probe] seed={args.seed} base_sha256={sha256_bytes(base_bytes)}")
    print(f"[obs01_probe] payload_sha256={sha256_bytes(payload)}")

    grid_cases = []
    marked_by_strength = {}
    for strength in strengths:
        marked = embed_watermark(base_pixels, payload, width=SIZE, height=SIZE,
                                 strength=strength)
        marked_by_strength[strength] = marked
        embed_psnr = psnr(base_pixels, marked)
        for quality in qualities:
            jpeg_pixels, jpeg_bytes = jpeg_roundtrip(marked, quality)
            extracted = extract_watermark(jpeg_pixels)
            case = {
                "index": len(grid_cases),
                "branch": "jpeg_grid",
                "strength": strength,
                "quality": quality,
                "jpeg_bytes": len(jpeg_bytes),
                "jpeg_sha256": sha256_bytes(jpeg_bytes),
                "psnr_db": round(psnr(base_pixels, jpeg_pixels), 4),
                "embed_psnr_db": round(embed_psnr, 4),
                **measure(payload, extracted, expected_caption),
            }
            grid_cases.append(case)

    # Positive control: pick two distinct clean grid cases (highest quality and
    # the clean case closest to the median quality) and perturb their local blocks.
    clean = sorted(
        (case for case in grid_cases if case["biterr"] == 0 and case["status"] == "OK"),
        key=lambda case: (-case["quality"], -case["strength"]),
    )
    base_cases = []
    if clean:
        base_cases.append(clean[0])
        median_quality = qualities[len(qualities) // 2]
        alternative = min(
            (case for case in clean if case["quality"] != clean[0]["quality"]),
            key=lambda case: (abs(case["quality"] - median_quality), -case["strength"]),
            default=None,
        )
        if alternative is not None:
            base_cases.append(alternative)

    composite_cases = []
    for base_case in base_cases:
        clean_pixels, jpeg_bytes = jpeg_roundtrip(
            marked_by_strength[base_case["strength"]], base_case["quality"]
        )
        # Verify the selected base really is clean before perturbing it.
        if bit_error_count(payload, extract_watermark(clean_pixels)) != 0:
            raise RuntimeError("selected composite base is not biterr=0; aborting")
        for block_count in COMPOSITE_BLOCK_COUNTS:
            for amplitude in COMPOSITE_AMPLITUDES:
                case_seed = args.seed + 1000 * base_case["index"] + 100 * block_count + amplitude
                perturbed, blocks = perturb_blocks(
                    clean_pixels, case_seed, block_count, amplitude
                )
                case = {
                    "index": len(composite_cases),
                    "branch": "composite_block_perturbation",
                    "base_grid_index": base_case["index"],
                    "base_strength": base_case["strength"],
                    "base_quality": base_case["quality"],
                    "blocks": block_count,
                    "amplitude": amplitude,
                    "perturb_seed": case_seed,
                    "perturbed_block_indices": blocks,
                    "jpeg_bytes": len(jpeg_bytes),
                    "psnr_db": round(psnr(clean_pixels, perturbed), 4),
                    **measure(payload, extract_watermark(perturbed), expected_caption),
                }
                composite_cases.append(case)

    grid_stats = stats(grid_cases)
    composite_stats = stats(composite_cases)
    summary = {
        # Top-level fields mirror the JPEG grid: the OBS-01 claim under test.
        "total_cases": grid_stats["total_cases"],
        "biterr_zero_count": grid_stats["biterr_zero_count"],
        "RS_FAIL_count": grid_stats["rs_fail_count"],
        "NOT_FOUND_count": grid_stats["not_found_count"],
        "ok_rs_corrected_positive_count": grid_stats["ok_rs_corrected_positive_count"],
        "min_nonzero_biterr": grid_stats["min_nonzero_biterr"],
        "status_distribution": grid_stats["status_distribution"],
        "grid": grid_stats,
        "composite": composite_stats,
        "all_branches_total_cases": len(grid_cases) + len(composite_cases),
    }

    env = {
        "python_version": sys.version,
        "platform": platform.platform(),
        "pillow_version": Image.__version__,
        "source_sha256": {
            name: sha256_file(HERE / name)
            for name in ("obs01_probe.py", "dct_watermark.py", "watermark_payload.py",
                         "make_wm_demo.py", "make_demo.py", "selftest.py")
        },
        "base_png_sha256": sha256_bytes(base_bytes),
        "payload_sha256": sha256_bytes(payload),
        "gpu_used": False,
        "gpu_note": "本任务为 CPU 逐档秒级、全网格约 4 分钟的纯 Python/Pillow 网格实验，未启用 GPU。",
    }
    report = {
        "schema_version": "obs01_probe/1.0",
        "topic": "OBS-01: RS correction window under real JPEG compression",
        "data_status": "示例/虚构",
        "notice": "载荷中的 caption/OCR/物体类别均为示例/虚构，非真实识别结果；"
                  "时间戳为 shell date -Iseconds 实取；未调用任何真实大模型 API。",
        "generated_at": started,
        "finished_at": shell_now(),
        "time_source": "shell date -Iseconds",
        "parameters": {
            "strengths": strengths,
            "qualities": qualities,
            "seed": args.seed,
            "size": SIZE,
            "composite_block_counts": list(COMPOSITE_BLOCK_COUNTS),
            "composite_amplitudes": list(COMPOSITE_AMPLITUDES),
        },
        "measurement_definition": {
            "psnr_db": "psnr(base_pixels, jpeg_decoded_pixels); composite: psnr(clean_jpeg_pixels, perturbed_pixels)",
            "biterr": "bit_error_count(payload_256B, extracted_256B)",
            "rs_corrected": "decode_watermark(extracted).fields.rs_corrected_symbols; None when fields is None",
            "caption_ok": "decode success AND caption.short equals the EXAMPLE/FICTIONAL source caption",
            "ok_rs_corrected_positive_count": "count of cases with status==OK AND rs_corrected>0",
        },
        "env": env,
        "grid_cases": grid_cases,
        "composite_cases": composite_cases,
        "summary": summary,
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print_table("JPEG grid", grid_cases)
    print_table("Composite block perturbation (positive control)", composite_cases)
    print_summary("JPEG grid summary (OBS-01 under test)", grid_stats)
    print_summary("Composite summary (positive control)", composite_stats)
    print(f"\n[obs01_probe] total_cases_all_branches={summary['all_branches_total_cases']}")
    print(f"[obs01_probe] finished_at={report['finished_at']} (shell date -Iseconds)")
    print(f"[obs01_probe] json -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
