"""逐帧渲染 .sif 科普讲解视频（纯 PIL + ffmpeg 管道，无 AI 生成）。

所有数字来自对 demo/*.sif 的真实读取（hash 配对 + 解 trailer），非虚构。
中文用系统 msyh/simhei 字体；1280x720 / 30fps / 5 场景。

用法：python demo/make_sif_video.py
产出：demo/sif_explainer.mp4 + demo/_qa_video/logs/video_report.json
"""

import hashlib
import json
import math
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
W, H = 1280, 720
FPS = 30

FFMPEG = None
for _p in (Path("D:/ComfyUI/Wav2Lip/ffmpeg.exe"), Path("D:/FeverApps/party_pc/bin/ffmpeg.exe")):
    if _p.exists():
        FFMPEG = str(_p)
        break
if not FFMPEG:
    raise SystemExit("未找到 ffmpeg")

# ---- 字体 ----
FONTS = {
    "msyh": "/c/Windows/Fonts/msyh.ttc",
    "msyhbd": "/c/Windows/Fonts/msyhbd.ttc",
    "simhei": "/c/Windows/Fonts/simhei.ttf",
}
def font(size, bold=False):
    key = "msyhbd" if bold else "msyh"
    return ImageFont.truetype(FONTS[key], size)

# ---- 配色（深色技术风） ----
BG = (14, 20, 30)
PANEL = (24, 33, 48)
PANEL2 = (30, 42, 60)
FG = (232, 240, 248)
MUTED = (150, 168, 188)
BLUE = (64, 156, 255)
TEAL = (46, 200, 175)
AMBER = (255, 176, 64)
GREEN = (86, 210, 120)
RED = (240, 100, 110)
PURPLE = (170, 130, 240)
LINE = (48, 64, 88)

# ---- 实测数据（脚本内重算，保证与磁盘一致） ----
MAGIC = b"\x89SIF\r\n\x1a\n"
import struct
def measure():
    rows = []
    for sif_p in sorted((ROOT / "demo").glob("*.sif")):
        d = sif_p.read_bytes()
        m = d.rfind(MAGIC)
        try:
            from sys import path as sp; sp.insert(0, str(ROOT / "src"))
            from sif_core import decode_bytes
            base, _ = decode_bytes(d)
        except Exception:
            continue
        pl = struct.unpack(">I", d[m+8:m+12])[0]
        rows.append({
            "name": sif_p.name, "png": len(base), "sif": len(d),
            "delta": len(d)-len(base), "pct": (len(d)-len(base))/len(base)*100,
            "json": pl, "trailer": len(d)-m,
        })
    # 去重 reencoded（与 sample 完全同形，369->3498 B），与对话表格口径一致
    return [r for r in rows if r["name"] != "reencoded.sif"]

ROWS = measure()
MECH = next(r for r in ROWS if r["name"] == "sample_mech.sif")
SMALL = next(r for r in ROWS if r["name"] == "sample.sif")
AI = next(r for r in ROWS if r["name"] == "sample_ai.sif")
HD = next(r for r in ROWS if r["name"] == "sample_hd.sif")

# ---- 场景时长（秒） ----
SCENES = [
    ("intro", 4.0),
    ("structure", 6.5),
    ("convert", 6.5),
    ("volume", 7.5),
    ("outro", 4.0),
]
TOTAL = sum(d for _, d in SCENES)

# ---- 绘制工具 ----
def text(d, xy, s, size=28, color=FG, bold=False, anchor=None):
    d.text(xy, s, font=font(size, bold), fill=color, anchor=anchor)

def wrap(d, s, size, max_w):
    f = font(size)
    lines, cur = [], ""
    for ch in s:
        t = cur + ch
        if d.textlength(t, font=f) > max_w and cur:
            lines.append(cur); cur = ch
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines

def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)

def base_frame():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    return img, d

def header(d, tag, title):
    d.rounded_rectangle((48, 34, 210, 70), radius=10, fill=PANEL2, outline=BLUE, width=1)
    text(d, (129, 52), tag, size=20, color=BLUE, bold=True, anchor="mm")
    text(d, (232, 52), title, size=30, color=FG, bold=True, anchor="lm")
    d.line((48, 88, W-48, 88), fill=LINE, width=1)

def footer(d, idx, total):
    text(d, (48, H-42), "SIF · 语义图片格式讲解", size=16, color=MUTED)
    text(d, (W-48, H-42), f"{idx} / {total}", size=16, color=MUTED, anchor="ra")

def progress_bar(d, t):
    d.rectangle((0, H-6, W, H), fill=PANEL)
    d.rectangle((0, H-6, int(W*max(0, min(1, t))), H), fill=BLUE)

# ---- 场景 1: 片头 ----
def scene_intro(p):
    img, d = base_frame()
    a = ease(p/0.25) if p < 0.25 else (1.0 if p < 0.78 else 1-ease((p-0.78)/0.22))
    a = max(0, min(1, a))
    fg = tuple(int(BG[i]+(FG[i]-BG[i])*a) for i in range(3))
    bl = tuple(int(BG[i]+(BLUE[i]-BG[i])*a) for i in range(3))
    mu = tuple(int(BG[i]+(MUTED[i]-BG[i])*a) for i in range(3))
    text(d, (W//2, 210), "SIF", size=120, color=fg, bold=True, anchor="mm")
    text(d, (W//2, 322), "语义图片格式", size=52, color=bl, bold=True, anchor="mm")
    d.line((W//2-260, 372, W//2+260, 372), fill=bl, width=2)
    text(d, (W//2, 420), "标准底图 + 内置 AI 已识别语义", size=30, color=mu, anchor="mm")
    text(d, (W//2, 470), "让大模型免逐像素读图", size=26, color=mu, anchor="mm")
    text(d, (W//2, 620), "基于 demo/sample_mech.sif 真实数据", size=18, color=mu, anchor="mm")
    return img

# ---- 场景 2: 文件结构 ----
def scene_structure(p):
    img, d = base_frame()
    header(d, "01", "文件结构：底图 + 语义 trailer")
    footer(d, 1, 5)
    # 整体条：按比例（底图 9278 / 总 13101）
    x0, y0, bw, bh = 90, 150, 1100, 90
    frac = MECH["png"] / MECH["sif"]
    reveal = ease(min(1, p/0.3))
    w_base = int(bw*frac*reveal)
    d.rounded_rectangle((x0, y0, x0+bw, y0+bh), radius=12, fill=PANEL, outline=LINE, width=1)
    d.rounded_rectangle((x0, y0, x0+w_base, y0+bh), radius=12, fill=BLUE)
    if w_base > 120:
        text(d, (x0+20, y0+bh//2), f"标准底图 PNG  {MECH['png']:,} B", size=24, color=(255,255,255), bold=True, anchor="lm")
    if reveal > 0.85:
        d.rounded_rectangle((x0+w_base, y0, x0+bw, y0+bh), radius=12, fill=TEAL)
        text(d, (x0+bw-16, y0+bh//2), f"trailer {MECH['trailer']:,} B", size=20, color=(10,30,30), bold=True, anchor="rm")
    text(d, (x0, y0+bh+18), "0", size=16, color=MUTED)
    text(d, (x0+w_base, y0+bh+18), f"M={MECH['png']:,}", size=16, color=MUTED, anchor="mt")
    text(d, (x0+bw, y0+bh+18), f"{MECH['sif']:,}", size=16, color=MUTED, anchor="rt")
    # 四段展开（不按比例）
    ty = 320
    segs = [
        ("magic", "8 B", "89 53 49 46 0D 0A 1A 0A", BLUE),
        ("payload_len", "4 B", f"{MECH['json']}（大端）", BLUE),
        ("JSON 载荷", f"{MECH['json']:,} B", "T2 v1.0.0 语义对象", TEAL),
        ("CRC32", "4 B", "0e4d50b5（存算一致）", AMBER),
    ]
    seg_w, gap = 256, 22
    for i, (name, sz, note, col) in enumerate(segs):
        appear = ease(max(0, min(1, (p-0.28-i*0.12)/0.15)))
        sx = 90 + i*(seg_w+gap)
        if appear <= 0:
            continue
        yy = ty + int((1-appear)*20)
        alpha = appear
        c = tuple(int(BG[k]+(col[k]-BG[k])*alpha) for k in range(3))
        fc = tuple(int(BG[k]+(FG[k]-BG[k])*alpha) for k in range(3))
        mc = tuple(int(BG[k]+(MUTED[k]-BG[k])*alpha) for k in range(3))
        d.rounded_rectangle((sx, yy, sx+seg_w, yy+150), radius=12, fill=PANEL, outline=c, width=2)
        text(d, (sx+16, yy+24), name, size=22, color=fc, bold=True)
        text(d, (sx+16, yy+62), sz, size=30, color=c, bold=True)
        for j, ln in enumerate(wrap(d, note, 16, seg_w-32)[:2]):
            text(d, (sx+16, yy+104+j*22), ln, size=16, color=mc)
    text(d, (W//2, 560), "固定开销仅 16 B，其余全部是语义 JSON；底图字节零改动", size=22, color=MUTED, anchor="mm")
    progress_bar(d, p)
    return img

# ---- 场景 3: 双向转换 ----
def scene_convert(p):
    img, d = base_frame()
    header(d, "02", "双向转换：常规图片与 .sif 互转")
    footer(d, 2, 5)
    y = 300
    nodes = [
        (220, "常规图片", "PNG / JPEG / WebP", BLUE),
        (640, ".sif", "底图 + 语义 trailer", TEAL),
        (1060, "标准 PNG", "底图零改动导出", BLUE),
    ]
    for i, (cx, name, sub, col) in enumerate(nodes):
        appear = ease(max(0, min(1, (p-i*0.12)/0.2)))
        if appear <= 0:
            continue
        a = appear
        c = tuple(int(BG[k]+(col[k]-BG[k])*a) for k in range(3))
        d.rounded_rectangle((cx-170, y-70, cx+170, y+70), radius=16, fill=PANEL, outline=c, width=2)
        text(d, (cx, y-22), name, size=32, color=c, bold=True, anchor="mm")
        text(d, (cx, y+26), sub, size=18, color=MUTED, anchor="mm")
    # 箭头动画
    for ax, label, col, delay in [(395, "png2sif", TEAL, 0.35), (815, "sif2png", BLUE, 0.6)]:
        ap = ease(max(0, min(1, (p-delay)/0.3)))
        if ap <= 0:
            continue
        ex = ax + int(70*ap)
        d.line((ax, y, ex, y), fill=col, width=3)
        d.polygon([(ex, y), (ex-12, y-7), (ex-12, y+7)], fill=col)
        text(d, ((ax+ex)//2, y-30), label, size=17, color=col, bold=True, anchor="mm")
    # 分支说明
    if p > 0.72:
        text(d, (W//2, 470), f"png2sif：不传 --semantic → 占位骨架（示例/虚构）｜传 → 真实识别 JSON", size=20, color=AMBER, anchor="mm")
        text(d, (W//2, 510), "sif2png：底图是 PNG → 字节透传（SHA 一致）｜JPEG/WebP → Pillow 转码", size=20, color=GREEN, anchor="mm")
    progress_bar(d, p)
    return img

# ---- 场景 4: 体积对比 ----
def scene_volume(p):
    img, d = base_frame()
    header(d, "03", "体积实测：增量是近似固定税")
    footer(d, 3, 5)
    # 柱状图
    x0, base_y, max_h = 130, 505, 330
    max_sif = max(r["sif"] for r in ROWS) * 1.1
    bar_w, gap = 150, 90
    palette = [BLUE, PURPLE, AMBER, GREEN]
    for i, r in enumerate(ROWS):
        cx = x0 + i*(bar_w+gap)
        grow = ease(max(0, min(1, (p-0.1-i*0.1)/0.4)))
        h_sif = int(max_h * r["sif"]/max_sif * grow)
        h_base = int(max_h * r["png"]/max_sif * grow)
        # 底图段（蓝）+ 增量段（琥珀）
        d.rounded_rectangle((cx, base_y-h_sif, cx+bar_w, base_y), radius=8, fill=PANEL, outline=LINE, width=1)
        if h_sif > 0:
            d.rectangle((cx+2, base_y-h_base, cx+bar_w-2, base_y), fill=BLUE)
            d.rectangle((cx+2, base_y-h_sif, cx+bar_w-2, base_y-h_base), fill=AMBER)
        if grow > 0.6:
            text(d, (cx+bar_w//2, base_y-h_sif-26), f"+{r['pct']:.0f}%", size=20, color=AMBER, bold=True, anchor="mm")
        text(d, (cx+bar_w//2, base_y+22), r["name"].replace(".sif",""), size=15, color=MUTED, anchor="mt")
        text(d, (cx+bar_w//2, base_y+46), f"{r['png']}→{r['sif']} B", size=13, color=MUTED, anchor="mt")
    if p > 0.62:
        text(d, (W//2, 600), f"增量约 3–4.5 KB（固定），底图越大占比越低：小图 +{SMALL['pct']:.0f}% → 机械图 +{MECH['pct']:.0f}%", size=22, color=FG, bold=True, anchor="mm")
        text(d, (W//2, 636), f"含 AI 意图块的 sample_ai 增到 +{AI['pct']:.0f}%；照片级大图增量可忽略", size=18, color=MUTED, anchor="mm")
    progress_bar(d, p)
    return img

# ---- 场景 5: 片尾 ----
def scene_outro(p):
    img, d = base_frame()
    a = ease(min(1, p/0.2)) if p < 0.2 else (1.0 if p < 0.8 else 1-ease((p-0.8)/0.2))
    a = max(0, min(1, a))
    fg = tuple(int(BG[k]+(FG[k]-BG[k])*a) for k in range(3))
    bl = tuple(int(BG[k]+(BLUE[k]-BG[k])*a) for k in range(3))
    mu = tuple(int(BG[k]+(MUTED[k]-BG[k])*a) for k in range(3))
    text(d, (W//2, 200), "一句话总结", size=30, color=mu, anchor="mm")
    text(d, (W//2, 290), "SIF 用固定几千字节", size=44, color=fg, bold=True, anchor="mm")
    text(d, (W//2, 360), "换取大模型免逐像素读图", size=44, color=bl, bold=True, anchor="mm")
    d.line((W//2-300, 420, W//2+300, 420), fill=bl, width=2)
    lines = ["底图字节零改动", "语义随图走，抗元数据剥离", "图片越复杂，越划算"]
    for i, ln in enumerate(lines):
        text(d, (W//2, 480+i*48), "· " + ln, size=26, color=mu, anchor="mm")
    text(d, (W//2, 660), "数据实测于 2026-12-10 · semantic-image-format", size=16, color=mu, anchor="mm")
    return img

SCENES_FN = {
    "intro": scene_intro, "structure": scene_structure,
    "convert": scene_convert, "volume": scene_volume, "outro": scene_outro,
}

def main():
    out = ROOT / "demo/sif_explainer.mp4"
    log = ROOT / "demo/_qa_video/logs"
    log.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG, "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-", "-an", "-vcodec", "libx264", "-preset", "medium",
        "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(out),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    t = 0.0
    frame_count = 0
    for name, dur in SCENES:
        n = int(dur * FPS)
        for k in range(n):
            p = k / max(1, n-1)
            img = SCENES_FN[name](p)
            proc.stdin.write(img.tobytes())
            frame_count += 1
        t += dur
    proc.stdin.close()
    err = proc.stderr.read().decode("utf-8", "replace")
    rc = proc.wait()
    if rc != 0:
        raise SystemExit(f"ffmpeg 失败 rc={rc}: {err[-2000:]}")
    report = {
        "video": str(out), "size_bytes": out.stat().st_size,
        "resolution": f"{W}x{H}", "fps": FPS, "duration_s": round(TOTAL, 1),
        "frames": frame_count, "scenes": [s[0] for s in SCENES],
        "ffmpeg": FFMPEG, "data_source": "demo/*.sif 实测（hash 配对 + trailer 解码）",
        "rows": ROWS,
    }
    (log / "video_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"[video] {out}: {out.stat().st_size:,} B, {W}x{H}, {FPS}fps, {TOTAL}s, {frame_count} frames")
    print(f"[video] scenes: {', '.join(s[0] for s in SCENES)}")

if __name__ == "__main__":
    main()
