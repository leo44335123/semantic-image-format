# Semantic Image Format (SIF)

> 自带 AI 语义层的图片/视频格式：标准底图字节原样保留，尾部叠加可校验的语义 JSON。读取端把语义转成文本注入大模型，无需逐像素识别。
> 最后更新：`2026-12-10T19:04:33+08:00`（shell `date -Iseconds` 实取）
> 仓库：https://github.com/leo44335123/semantic-image-format

## 一句话

`.sif` = 标准 PNG/JPEG/视频字节 + SIF trailer（语义 JSON + CRC32）。旧看图软件仍能打开底图；解析器只读尾部文本即可回答“图里有什么”。

## 核心能力

| 能力 | 入口 | 说明 |
|---|---|---|
| SIF v1 编解码 | `src/sif_core.py` | `encode_bytes` / `decode_bytes` / `validate_semantic`；纯标准库 |
| CLI 三件套与扩展 | `src/sif_cli.py` | `encode` / `decode` / `prompt` / `ai_decode` / `wm_embed` / `wm_extract` / `ask` / `fastread` / `bench` |
| AI 生成意图智能编码 | `src/ai_encoding.py` | `extensions.x_ai_encoding`，记录 prompt、模型、采样参数与解码指令，零外联 |
| 256B 抗压缩水印载荷 | `src/watermark_payload.py`、`src/dct_watermark.py` | RS(255,223) + DCT 中频嵌入；边界见 `data/T7_水印载荷规范.md` 与 `data/T12_OBS01闭环实验报告.md` |
| FastRead / UltraRead | `src/fast_read.py`、`src/ultra_read.py` | 按意图切片、置信度门控、token 预算裁剪；L0/L1/L2 三层读取 |
| 智能编码库与格式转换 | `src/sif_smart.py`、`src/sif_convert.py` | `.sif` ↔ PNG/JPEG/WebP；`describe` / `answer` / `intent` / `inspect` |
| 视频 SIF | `src/sif_video.py`、`src/sif_video_cli.py` | 视频字节当底图，视频语义挂 `extensions.x_video_semantics`；不转码 |
| 浏览器查看器 | `viewer/sif_viewer*.html` | 烧杯/杯子、HD、机械、视频五个示例入口 |
| Rust 核心库 | `rust/sif-core/` | 零依赖；与 Python 样本逐字节兼容；encode 47.3×、decode 5.0× |

## SIF v1 字节布局

设 `M` = 底图/视频字节长度，`len` = 语义 JSON 的 UTF-8 字节数。

| 区间 | 长度 | 内容 |
|---|---:|---|
| `[0, M)` | `M` | 原始底图或视频字节，一个字节都不改 |
| `[M, M+8)` | 8 | magic：`89 53 49 46 0D 0A 1A 0A`（`\x89SIF\r\n\x1a\n`） |
| `[M+8, M+12)` | 4 | `payload_len`，大端无符号整数 |
| `[M+12, M+12+len)` | `len` | UTF-8 JSON，schema v1.0.0 |
| `[M+12+len, M+16+len)` | 4 | JSON 字节的 CRC32，大端 |

固定开销：`HEADER_OVERHEAD = 12`，`TRAILER_OVERHEAD = 16`。解码从尾部反向定位 magic，依次校验长度、CRC32、UTF-8 JSON 与 schema。

## 快速开始

### 环境

- Python 3：`sif_core` 等核心模块只用标准库；绘图/转换类脚本按需使用 Pillow。
- Rust（可选）：`cargo --version` 可运行即可；crate 零外部依赖。
- 视频：本机 `ffmpeg`；查看器用浏览器打开 HTML 即可。

### Python 核心

在项目根目录执行：

```bash
python src/selftest.py
python src/sif_cli.py encode --image demo/base.png --semantic demo/semantic.json --out demo/reencoded.sif
python src/sif_cli.py decode --sif demo/sample.sif --out-semantic demo/decoded_semantic.json --out-image demo/decoded_base.png
python src/sif_cli.py prompt --sif demo/sample.sif --question "图里有什么？"
python src/sif_cli.py fastread --sif demo/sample.sif --question "OCR 有什么？"
```

### Rust 核心

```bash
cd rust/sif-core
cargo test --all-targets
cargo build --release
./target/release/sif selftest
./target/release/sif info --sif ../../demo/sample_video.sif
./target/release/sif bench --sif ../../demo/sample_video.sif --iterations 2000
```

Rust CLI 命令：`encode`、`decode`、`validate`、`info`、`bench`、`selftest`、`video2sif`、`sif2video`。库 API：`encode_bytes`、`decode_bytes`（零拷贝借用切片）、`decode_bytes_owned`、`validate_semantic`、`crc32`、`inspect_bytes`。

### 格式转换与智能库

```bash
python src/sif_convert.py sif2png --sif demo/sample.sif --out demo/out.png
python src/sif_convert.py png2sif --image demo/base.png --out demo/from_png.sif
python src/sif_convert.py describe --sif demo/sample.sif
python src/sif_convert.py answer --sif demo/sample.sif --question "杯子在哪里？"
python src/sif_convert.py intent --sif demo/sample_ai.sif
```

### 视频 SIF

```bash
python src/sif_video_cli.py sif2video --sif demo/sample_video.sif --out demo/video.mp4
python src/sif_video_cli.py timeline --sif demo/sample_video.sif
python src/sif_video_cli.py answer --sif demo/sample_video.sif --question "10 到 17 秒讲什么？"
```

`demo/sample_video.sif` 实测：`406311 B = 视频 404144 B + trailer 2167 B`，增量仅 `+0.54%`；视频元数据由 ffmpeg 探测，场景时间轴来自制作脚本常量，不臆造 AI 识别结果。

## 实测性能

同机、同一样本 `demo/sample_video.sif`（406311 B），2000 次迭代、预热 64 次：

| 操作 | Python | Rust | 结论 |
|---|---:|---:|---|
| encode | 434.25 µs | 9.19 µs | Rust 快 47.3× |
| decode | 59.35 µs | 11.85 µs | Rust 快 5.0× |
| CRC32 | 0.49 µs | 0.85 µs | Rust 单项仍慢；全链路反超 |

说明：Rust decode 采用零拷贝切片；CRC32 使用 slicing-by-8。视频探测的 ffmpeg 子进程仍是主要瓶颈，本轮未优化。

## 验收

| 项目 | 结果 |
|---|---|
| `python src/selftest.py` | `[ALL PASS]` |
| `cargo test --all-targets` | 7/7 PASS |
| `rust/sif-core` 的 `sif selftest` | 4 PASS，CRC 标准向量 `cbf43926` |
| 四样本 decode→encode 往返 | 逐字节完全一致 |
| CLI 图片/视频往返 | `cmp` 均 IDENTICAL |
| `DELIVERABLES_T29.sha256` | 17/17 OK |

## 诚实边界

1. 主流大模型不会自动读取 `.sif` trailer。必须经 `prompt` / `fastread` / `describe` 等解析器转为文本并注入上下文，才能实现“免像素识别”。
2. 本仓库 demo 的识别字段均为“示例/虚构”，不调用真实大模型 API，也不声称完成真实识别。
3. 经截图、重编码或会剥离尾部字节的上传链路后，语义层可能丢失；价值场景是原始 `.sif` 文件端到端传递。
4. trailer 只有 CRC32 完整性校验，可发现意外损坏，但不能证明语义来源可信；本项目未实现 C2PA 签名。
5. 视频语义中的场景时间轴来自制作脚本常量，来源标为 `production_script`，不是 AI 逐帧识别结果。

## 文档索引

- `SPEC.md`：SIF v1 格式总规范
- `data/T2_语义schema.md`：语义层 schema v1.0.0
- `data/T5_AI编码扩展规范.md`、`data/T7_水印载荷规范.md`
- `data/T10_FastRead协议规范.md`、`data/T21_UltraRead规范.md`
- `data/T14_SIF查看器规范.md`、`data/T19_效率对比报告.md`
- `data/T25_智能编码库与格式转换规范.md`、`data/T28_视频SIF规范.md`
- 各 `DELIVERABLES*.sha256` 为对应阶段交付物磁盘实测清单
