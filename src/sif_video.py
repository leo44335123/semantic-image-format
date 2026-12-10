"""SIF Video v1.0.0 —— 视频流 + 语义 trailer（纯叠加层）。

设计纪律（与 SIF 项目一贯一致）：
  * 复用 sif_core 的 SIF v1 trailer（magic + len + JSON + CRC32）。视频字节流
    直接作为「底图」原样保留，完全向后兼容现有 .sif 解码器。
  * 视频专有语义挂 extensions.x_video_semantics，不新增顶层必填字段、不改
    T2 v1.0.0 的既有字段语义；移除本文件后所有既有 SHA256 不变。
  * 客观元数据（时长/分辨率/fps/codec/sha256）来自本机 ffmpeg -i 真实探测，
    不是识别结果；场景时间轴由调用方提供，须标注 source（production_script /
    caller_provided / example_placeholder）。无场景输入时不臆造，只给占位骨架
    并明确 data_status=example。
  * 零网络：不接任何大模型 API，不做逐帧像素识别。
  * 时间源统一走 shell date -Iseconds（make_demo.shell_now），不手算。

标准库；ffmpeg 仅用于探测元数据（无 ffprobe 时解析 ffmpeg -i 的 stderr）。
"""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from sif_core import (  # noqa: E402
    MAGIC,
    SIFError,
    decode_bytes,
    encode_bytes,
    validate_semantic,
)

LIB_VERSION = "1.0.0"
VIDEO_EXT_KEY = "x_video_semantics"
VIDEO_MAGIC_EXPECT = "1.0.0"
EXAMPLE_NOTICE = (
    "示例/虚构：场景时间轴未由外部提供，本语义层仅含 ffmpeg 实测的客观元数据"
    "与占位描述；场景字段为待补全占位，不代表任何真实视频内容识别结果。"
)
MERGED_NOTICE = (
    "客观元数据（时长/分辨率/fps/codec/sha256）由本机 ffmpeg 真实探测；"
    "场景时间轴由调用方提供并标注 source，未经本库做任何逐帧识别。"
)

FFMPEG_CANDIDATES = (
    "D:/ComfyUI/Wav2Lip/ffmpeg.exe",
    "D:/FeverApps/party_pc/bin/ffmpeg.exe",
    "C:/ffmpeg/bin/ffmpeg.exe",
)


# ---- 内部工具 -----------------------------------------------------------------
def _shell_now():
    from make_demo import shell_now

    return shell_now()


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def find_ffmpeg():
    """返回可用的 ffmpeg 路径字符串；找不到返回 None（不抛错，探测函数会降级）。"""
    for candidate in FFMPEG_CANDIDATES:
        if Path(candidate).is_file():
            return candidate
    import shutil

    return shutil.which("ffmpeg")


def _parse_duration(text):
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", text)
    if not m:
        return None
    hours, minutes, seconds = int(m.group(1)), int(m.group(2)), float(m.group(3))
    return round(hours * 3600 + minutes * 60 + seconds, 3)


def _parse_ffmpeg_probe(text):
    """从 ffmpeg -i 的 stderr 解析真实视频元数据；解析不到的字段为 None。"""
    duration_s = _parse_duration(text)
    bitrate = None
    m = re.search(r"Duration:[^\n]*?bitrate:\s*(\d+)\s*kb/s", text)
    if m:
        bitrate = int(m.group(1))

    video_line = ""
    for line in text.splitlines():
        if "Video:" in line and "Stream" in line:
            video_line = line
            break

    codec = width = height = fps = pixel_format = None
    if video_line:
        m = re.search(r"Video:\s*([A-Za-z0-9_]+)", video_line)
        if m:
            codec = m.group(1).lower()
        m = re.search(r"(\d{2,5})x(\d{2,5})", video_line)
        if m:
            width, height = int(m.group(1)), int(m.group(2))
        m = re.search(r"(\d+(?:\.\d+)?)\s*fps", video_line)
        if m:
            fps = float(m.group(1))
        m = re.search(r",\s*(yuv[a-z0-9]+|rgb[a-z0-9]+|gray)(?:\(|,)", video_line)
        if m:
            pixel_format = m.group(1)
    return {
        "duration_s": duration_s,
        "width": width,
        "height": height,
        "fps": fps,
        "codec": codec,
        "pixel_format": pixel_format,
        "bitrate_kb_s": bitrate,
    }


# ---- 公开：探测 ----------------------------------------------------------------
def probe_video(video_path):
    """用本机 ffmpeg -i 探测视频客观元数据（零网络，非识别结果）。

    返回 dict：duration_s / width / height / fps / codec / pixel_format /
    bitrate_kb_s / container / sha256 / bytes / probe_tool / frame_count(推导)。
    ffmpeg 不可用时探测字段为 None，但 bytes/sha256 仍为真实值。
    """
    video_path = Path(video_path)
    if not video_path.is_file():
        raise FileNotFoundError(f"视频文件不存在：{video_path}")
    data = video_path.read_bytes()
    ffmpeg = find_ffmpeg()
    info = {
        "duration_s": None,
        "width": None,
        "height": None,
        "fps": None,
        "codec": None,
        "pixel_format": None,
        "bitrate_kb_s": None,
    }
    probe_tool = "unavailable"
    if ffmpeg:
        try:
            proc = subprocess.run(
                [ffmpeg, "-hide_banner", "-i", str(video_path)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
            )
            parsed = _parse_ffmpeg_probe(proc.stderr or "")
            parsed = {k: v for k, v in parsed.items() if v is not None}
            info.update(parsed)
            probe_tool = "ffmpeg -i (local)"
        except (OSError, subprocess.SubprocessError):
            probe_tool = "ffmpeg -i failed (degraded)"
    info["container"] = video_path.suffix.lstrip(".").lower() or None
    info["sha256"] = _sha256(data)
    info["bytes"] = len(data)
    info["probe_tool"] = probe_tool
    # 帧数由 duration*fps 推导，标注来源，绝不当作实测帧数
    if info.get("duration_s") is not None and info.get("fps"):
        info["frame_count"] = int(round(info["duration_s"] * info["fps"]))
        info["frame_count_source"] = "derived_from_duration_x_fps"
    else:
        info["frame_count"] = None
        info["frame_count_source"] = None
    return info


# ---- 公开：校验 ----------------------------------------------------------------
def validate_video_semantic(semantic):
    """校验 x_video_semantics 扩展块；返回错误列表（空 = 合法）。

    同时跑 sif_core.validate_semantic 保证底层 T2 schema 合法。
    """
    errors = validate_semantic(semantic)
    if not isinstance(semantic, dict):
        return errors
    ext = (semantic.get("extensions") or {}).get(VIDEO_EXT_KEY)
    if not isinstance(ext, dict):
        errors.append(f"extensions.{VIDEO_EXT_KEY} 必须是 object")
        return errors
    if ext.get("version") != VIDEO_MAGIC_EXPECT:
        errors.append(f"extensions.{VIDEO_EXT_KEY}.version 必须为 {VIDEO_MAGIC_EXPECT}")
    if ext.get("data_status") not in ("example", "real"):
        errors.append(f"extensions.{VIDEO_EXT_KEY}.data_status 必须为 example 或 real")
    video_ref = ext.get("video_ref")
    if not isinstance(video_ref, dict):
        errors.append(f"extensions.{VIDEO_EXT_KEY}.video_ref 必须是 object")
    else:
        if not isinstance(video_ref.get("duration_s"), (int, float)) or isinstance(
            video_ref.get("duration_s"), bool
        ) or video_ref["duration_s"] <= 0:
            errors.append("video_ref.duration_s 必须是正数")
        # 分辨率唯一权威在 image_ref（已由 sif_core.validate_semantic 校验），
        # video_ref 不重复存 width/height，避免双源不一致。
        fps = video_ref.get("fps")
        if not isinstance(fps, (int, float)) or isinstance(fps, bool) or fps <= 0:
            errors.append("video_ref.fps 必须是正数")
    scenes = ext.get("scenes")
    if not isinstance(scenes, list):
        errors.append(f"extensions.{VIDEO_EXT_KEY}.scenes 必须是 array")
    else:
        duration = (video_ref or {}).get("duration_s")
        prev_end = 0.0
        for index, scene in enumerate(scenes):
            path = f"scenes[{index}]"
            if not isinstance(scene, dict):
                errors.append(f"{path} 必须是 object")
                continue
            for key in ("id", "label", "source"):
                if not isinstance(scene.get(key), str) or not scene[key].strip():
                    errors.append(f"{path}.{key} 必须是非空字符串")
            if scene.get("source") not in (
                "production_script", "caller_provided", "example_placeholder"
            ):
                errors.append(f"{path}.source 不是合法枚举值: {scene['source']}")
            start, end = scene.get("start_s"), scene.get("end_s")
            for key, value in (("start_s", start), ("end_s", end)):
                if not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0:
                    errors.append(f"{path}.{key} 必须是非负数字")
            if isinstance(start, (int, float)) and isinstance(end, (int, float)):
                if start >= end:
                    errors.append(f"{path} 需 start_s < end_s")
                if start + 1e-6 < prev_end:
                    errors.append(f"{path} 与前一场景时间重叠")
                if isinstance(duration, (int, float)) and end > duration + 1e-6:
                    errors.append(f"{path}.end_s 超出视频时长 {duration}s")
                prev_end = max(prev_end, float(end))
    return errors


# ---- 公开：语义构造 ------------------------------------------------------------
def make_video_semantic(video_path, *, caption=None, scenes=None, example=True, uri=None):
    """从视频构造 schema 合法的语义层。

    - image_ref：ffmpeg 实测的 width/height/container/sha256（客观元数据）。
    - extensions.x_video_semantics.video_ref：实测 duration/fps/codec/frame_count。
    - scenes：调用方提供的场景时间轴；未提供时给单个 example_placeholder 骨架，
      绝不臆造视频内容。data_status=example/real 由 example 参数决定。
    """
    probe = probe_video(video_path)
    if probe["width"] is None or probe["height"] is None:
        raise SIFError(
            "ffmpeg 未能解析分辨率，无法生成合规 image_ref；"
            f"probe_tool={probe['probe_tool']}"
        )
    if scenes is None:
        scenes = [
            {
                "id": "placeholder",
                "label": "[示例/虚构·待补全] 未识别场景",
                "start_s": 0.0,
                "end_s": probe["duration_s"] or 1.0,
                "summary": (
                    "未提供场景时间轴；请用 --scenes 提供真实场景表，"
                    "或人工补全 x_video_semantics.scenes。"
                ),
                "source": "example_placeholder",
            }
        ]
    if caption is None:
        caption = (
            "[示例/虚构·待补全] 视频转 .sif 时未附加场景语义；"
            "请用 --scenes / --semantic 提供真实识别结果。"
        )
    # notice 按场景来源判定：有真实场景时用「客观元数据+调用方场景」说明，
    # 只有占位场景时才说「未由外部提供」，避免与实际内容自相矛盾。
    has_real_scenes = any(s.get("source") != "example_placeholder" for s in scenes)
    notice = MERGED_NOTICE if has_real_scenes else (EXAMPLE_NOTICE if example else MERGED_NOTICE)
    sem = {
        "schema_version": "1.0.0",
        "provenance": {
            "pipeline_name": "sif_video.make_semantic/1.0.0",
            "pipeline_version": LIB_VERSION,
            "recognition_time": _shell_now(),
            "global_confidence_threshold": 0.0,
            "models": [
                {
                    "name": (
                        "[示例/虚构] ffmpeg-metadata-probe (客观元数据，非内容识别)"
                        if example
                        else "ffmpeg-metadata-probe (objective metadata only)"
                    ),
                    "version": "local-ffmpeg",
                    "task": "caption",
                    "confidence_threshold": 0.0,
                }
            ],
        },
        "image_ref": {
            "width": probe["width"],
            "height": probe["height"],
            "format": probe["container"] or "video",
            "sha256": probe["sha256"],
        },
        "caption": {
            "short": caption,
            "confidence": 0.0,
            "tags": [],
        },
        "extensions": {
            VIDEO_EXT_KEY: {
                "version": VIDEO_MAGIC_EXPECT,
                "data_status": "example" if example else "real",
                "notice": notice,
                "time_source": "shell date -Iseconds",
                "probed_at": _shell_now(),
                "probe_tool": probe["probe_tool"],
                "video_ref": {
                    "duration_s": probe["duration_s"],
                    "fps": probe["fps"],
                    "codec": probe["codec"],
                    "pixel_format": probe["pixel_format"],
                    "bitrate_kb_s": probe["bitrate_kb_s"],
                    "frame_count": probe["frame_count"],
                    "frame_count_source": probe["frame_count_source"],
                    "container": probe["container"],
                },
                "scenes": scenes,
            }
        },
    }
    if uri:
        sem["image_ref"]["uri"] = str(uri)
    errors = validate_video_semantic(sem)
    if errors:
        raise SIFError("生成的视频语义层未通过 schema 校验：" + "；".join(errors))
    return sem


# ---- 公开：编解码 --------------------------------------------------------------
def encode_video(video_bytes, semantic):
    """视频字节 + 语义 -> .sif bytes（复用 sif_core，视频字节原样保留）。"""
    errors = validate_video_semantic(semantic)
    if errors:
        raise SIFError("；".join(errors))
    return encode_bytes(video_bytes, semantic)


def decode_video(sif_bytes):
    """.sif bytes -> (video_bytes, semantic)；同时校验视频扩展块存在。"""
    video_bytes, semantic = decode_bytes(sif_bytes)
    ext = (semantic.get("extensions") or {}).get(VIDEO_EXT_KEY)
    if not isinstance(ext, dict):
        raise SIFError(
            "该 .sif 未含视频语义扩展（extensions.x_video_semantics）；"
            "可能是图片 .sif 而非视频 .sif"
        )
    return video_bytes, semantic


def get_video_ext(semantic):
    """取视频语义扩展块；不存在返回 None（软降级，供通用读取器复用）。"""
    if not isinstance(semantic, dict):
        return None
    return (semantic.get("extensions") or {}).get(VIDEO_EXT_KEY)


# ---- 公开：格式转换 ------------------------------------------------------------
def _guard_out(path, overwrite):
    if path.exists() and not overwrite:
        raise FileExistsError(f"输出文件已存在（如需覆盖请 overwrite=True）：{path}")


def video_to_sif(video_path, out_sif, *, scenes=None, caption=None, semantic=None,
                 example=True, overwrite=False):
    """常规视频 -> .sif。返回 dict 说明。

    - 视频字节原样封装（零改动、零重编码），sha256 与原视频一致。
    - semantic 为 dict 时优先使用（调用方提供的完整语义，原样校验）；
      否则用 make_video_semantic 从 ffmpeg 实测 + 可选 scenes 构造。
    """
    video_path = Path(video_path)
    out_sif = Path(out_sif)
    _guard_out(out_sif, overwrite)
    video_bytes = video_path.read_bytes()
    probe = probe_video(video_path)
    if semantic is None:
        sem = make_video_semantic(
            video_path, caption=caption, scenes=scenes, example=example,
            uri=str(video_path),
        )
        source = "ffmpeg_probe_plus_scenes" if scenes else "ffmpeg_probe_placeholder"
    else:
        if not isinstance(semantic, dict):
            raise TypeError("semantic 必须是 dict")
        sem = semantic
        source = "caller_provided"
    errors = validate_video_semantic(sem)
    if errors:
        raise SIFError("语义层未通过视频 schema 校验：" + "；".join(errors))
    sif_bytes = encode_bytes(video_bytes, sem)
    out_sif.write_bytes(sif_bytes)
    return {
        "out": str(out_sif),
        "source_video": str(video_path),
        "semantic_source": source,
        "video_bytes": len(video_bytes),
        "sif_bytes": len(sif_bytes),
        "trailer_bytes": len(sif_bytes) - len(video_bytes),
        "video_sha256": _sha256(video_bytes),
        "probe": probe,
        "scenes_count": len(get_video_ext(sem).get("scenes") or []),
    }


def sif_to_video(sif_path, out_video, *, overwrite=False):
    """.sif -> 常规视频（底图字节零改动透传）。返回 dict 说明。"""
    sif_path = Path(sif_path)
    out_video = Path(out_video)
    _guard_out(out_video, overwrite)
    sif_bytes = sif_path.read_bytes()
    video_bytes, semantic = decode_video(sif_bytes)
    out_video.write_bytes(video_bytes)
    ext = get_video_ext(semantic)
    return {
        "out": str(out_video),
        "sif_bytes": len(sif_bytes),
        "video_bytes": len(video_bytes),
        "passthrough": True,
        "video_sha256": _sha256(video_bytes),
        "base_sha256": (semantic.get("image_ref") or {}).get("sha256"),
        "duration_s": (ext.get("video_ref") or {}).get("duration_s"),
        "container": (semantic.get("image_ref") or {}).get("format"),
        "scenes_count": len(ext.get("scenes") or []),
    }


# ---- 公开：智能读取（FastRead 式，只读文本不逐帧） -----------------------------
def timeline(semantic):
    """返回场景时间轴 list（只读语义，不解码视频帧）。"""
    ext = get_video_ext(semantic) or {}
    return list(ext.get("scenes") or [])


def describe_video(semantic):
    """生成视频语义摘要文本（不接大模型、不逐帧识别）。"""
    ext = get_video_ext(semantic) or {}
    vr = ext.get("video_ref") or {}
    img = semantic.get("image_ref") or {}
    cap = semantic.get("caption") or {}
    lines = [
        f"[SIF Video] {cap.get('short', '')}",
        f"时长 {vr.get('duration_s')}s | {img.get('width')}x{img.get('height')} "
        f"@ {vr.get('fps')}fps | codec={vr.get('codec')}",
        f"数据来源：{ext.get('data_status')} / {ext.get('notice', '')}",
    ]
    scenes = timeline(semantic)
    if scenes:
        lines.append("场景时间轴：")
        for scene in scenes:
            lines.append(
                f"  [{scene.get('start_s')}s-{scene.get('end_s')}s] "
                f"{scene.get('label')} — {scene.get('summary', '')} "
                f"(source={scene.get('source')})"
            )
    else:
        lines.append("场景时间轴：（未提供，语义层仅含客观元数据）")
    return "\n".join(lines)


def answer_video(semantic, question):
    """按问题关键词从语义层取答案（意图路由，零像素解码）。"""
    q = (question or "").strip()
    ext = get_video_ext(semantic) or {}
    vr = ext.get("video_ref") or {}
    scenes = timeline(semantic)
    if any(k in q for k in ("时长", "多长", "duration", "几秒")):
        return f"视频时长 {vr.get('duration_s')} 秒。"
    if any(k in q for k in ("分辨率", "尺寸", "多大", "width", "height")):
        img = semantic.get("image_ref") or {}
        return f"分辨率 {img.get('width')}x{img.get('height')}。"
    if any(k in q for k in ("帧率", "fps")):
        return f"帧率 {vr.get('fps')} fps（帧数 {vr.get('frame_count')}，推导值）。"
    if any(k in q for k in ("场景", "段落", "时间轴", "几段", "章节")):
        if not scenes:
            return "未提供场景时间轴。"
        return "\n".join(
            f"[{s.get('start_s')}s-{s.get('end_s')}s] {s.get('label')}" for s in scenes
        )
    if any(k in q for k in ("编码", "codec", "格式")):
        return f"codec={vr.get('codec')}, pixel_format={vr.get('pixel_format')}, container={vr.get('container')}。"
    # 默认：整体摘要
    return describe_video(semantic)


def inspect_video(sif_path):
    """.sif -> 视频结构化元信息（含完整性、时间轴、诚实标注状态）。"""
    raw = Path(sif_path).read_bytes()
    video_bytes, semantic = decode_video(raw)
    ext = get_video_ext(semantic)
    img_ref = semantic.get("image_ref") or {}
    return {
        "file": str(sif_path),
        "sif_bytes": len(raw),
        "video_bytes": len(video_bytes),
        "trailer_bytes": len(raw) - len(video_bytes),
        "magic_ok": raw.rfind(MAGIC) == len(video_bytes),
        "schema_version": semantic.get("schema_version"),
        "image_ref": img_ref,
        "caption_short": (semantic.get("caption") or {}).get("short"),
        "video_ref": ext.get("video_ref"),
        "data_status": ext.get("data_status"),
        "notice": ext.get("notice"),
        "probe_tool": ext.get("probe_tool"),
        "scenes": timeline(semantic),
        "scenes_count": len(timeline(semantic)),
        "validation_errors": validate_video_semantic(semantic),
    }


def info():
    """库能力清单。"""
    return {
        "library": "sif_video",
        "version": LIB_VERSION,
        "extension_key": VIDEO_EXT_KEY,
        "capabilities": [
            "probe_video", "validate_video_semantic", "make_video_semantic",
            "encode_video", "decode_video", "video_to_sif", "sif_to_video",
            "describe_video", "answer_video", "timeline", "inspect_video", "info",
        ],
        "network_calls": 0,
        "frame_by_frame_recognition": False,
        "video_bytes_passthrough": True,
        "metadata_source": "local ffmpeg -i (objective, not recognition)",
        "scene_source_policy": (
            "scenes must declare source: production_script / caller_provided / "
            "example_placeholder; no fabricated recognition"
        ),
        "ffmpeg_path": find_ffmpeg(),
        "honesty_notice": EXAMPLE_NOTICE,
        "source": "pure overlay on sif_core + make_demo.shell_now",
    }


class SmartVideoSIF:
    """SIF Video 统一门面（零网络、不逐帧识别、视频字节零改动透传）。"""

    VERSION = LIB_VERSION

    probe = staticmethod(probe_video)
    validate = staticmethod(validate_video_semantic)
    make_semantic = staticmethod(make_video_semantic)
    encode = staticmethod(encode_video)
    decode = staticmethod(decode_video)
    to_sif = staticmethod(video_to_sif)
    to_video = staticmethod(sif_to_video)
    describe = staticmethod(describe_video)
    answer = staticmethod(answer_video)
    timeline = staticmethod(timeline)
    inspect = staticmethod(inspect_video)
    info = staticmethod(info)


__all__ = [
    "SmartVideoSIF", "LIB_VERSION", "VIDEO_EXT_KEY", "EXAMPLE_NOTICE",
    "find_ffmpeg", "probe_video", "validate_video_semantic", "make_video_semantic",
    "encode_video", "decode_video", "get_video_ext", "video_to_sif", "sif_to_video",
    "describe_video", "answer_video", "timeline", "inspect_video", "info",
]


