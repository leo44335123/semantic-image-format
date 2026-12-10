# Semantic Image Format (SIF / SIFv)

> 自带 AI 语义层的二进制格式：标准图片/视频字节原样保留，尾部叠加可校验的语义 JSON。读取端把语义转成文本注入大模型，无需逐像素识别。
> 最后更新：`2026-12-10T19:36:05+08:00`（shell `date -Iseconds` 实取）
> 仓库：https://github.com/leo44335123/semantic-image-format

## 一句话

- `.sif` = **图片**：PNG/JPEG 字节 + SIF trailer（语义 JSON + CRC32），magic `895349460D0A1A0A`。
- `.sifv` = **视频**：视频字节 + SIF trailer，magic `895349560D0A1A0A`。

两者 magic 等长 8 字节、**只差一个字节**（`F`→`V`），trailer 布局完全相同；从文件尾读 magic 即可机械区分图片与视频。旧看图/播放软件仍能打开底图；解析器只读尾部文本即可回答“图里有什么”。

> 本仓库现在**只保留 Rust 实现**——Python 源码已按用户要求全部删除（Git 历史与删除前备份可回滚）。HTML 查看器是纯前端单文件，运行时不依赖 Python。

## 核心能力

| 能力 | 入口 | 说明 |
|---|---|---|
| SIF 图片编解码 | `rust/sif-core` 的 `encode_bytes` / `decode_bytes` | 零依赖；`decode_bytes` 返回零拷贝借用切片；图片 magic 只认 `SIF` |
| SIFv 视频编解码 | `encode_video_bytes` / `decode_video_bytes` / `decode_any_bytes` | 视频 magic `SIV`；双 magic 解码；`sif2sifv` 迁移只换 magic、字节零漂移 |
| 语义 schema 校验 | `validate_semantic` | schema v1.0.0；必填 `schema_version` / `provenance` / `image_ref` / `caption` |
| 完整性校验 | `crc32`（slicing-by-8） | CRC32 标准向量 `123456789 = cbf43926` |
| 视频语义读取 | `describe` / `timeline` / `answer` 的数据来源 | `extensions.x_video_semantics`：时长/分辨率/fps/codec/场景轴；来自 ffmpeg 探测与制作脚本，非逐帧识别 |
| CLI | `rust/sif-core` 的 `sif` 二进制 | `encode` / `decode` / `validate` / `info` / `bench` / `selftest` + 视频四命令 |
| 浏览器查看器 | `viewer/sif_viewer*.html` | 五个纯前端单文件；视频版支持 `.sif` 与 `.sifv` 双 magic |
| 内置自测与集成测试 | `sif selftest`、`cargo test --all-targets` | 覆盖往返一致、magic 区分、类型保护、Python 历史样本兼容 |

## 字节布局

设 `M` = 底图/视频字节长度，`len` = 语义 JSON 的 UTF-8 字节数。

| 区间 | 长度 | 内容 |
|---|---:|---|
| `[0, M)` | `M` | 原始底图或视频字节，一个字节都不改 |
| `[M, M+8)` | 8 | magic：图片 `89 53 49 46 0D 0A 1A 0A`（SIF）／视频 `89 53 49 56 0D 0A 1A 0A`（SIV） |
| `[M+8, M+12)` | 4 | `payload_len`，大端无符号整数 |
| `[M+12, M+12+len)` | `len` | UTF-8 JSON，schema v1.0.0 |
| `[M+12+len, M+16+len)` | 4 | JSON 字节的 CRC32，大端 |

固定开销：`HEADER_OVERHEAD = 12`，`TRAILER_OVERHEAD = 16`。解码从尾部反向定位 magic（**用 rfind 的实际位置，不能用 `len - 16` 推算，因为 payload 变长**），依次校验长度、CRC32、UTF-8 JSON 与 schema。

## 快速开始

### 环境

- Rust：`cargo --version` 可运行即可；crate **零外部依赖**。
- 视频元数据由本机 `ffmpeg -i` 探测（离线，非识别）。
- 查看器：浏览器直接打开 `viewer/*.html`，零外链、零网络。

### 编译与自测

```bash
cd rust/sif-core
cargo test --all-targets
cargo build --release
./target/release/sif selftest
./target/release/sif info --sif ../../demo/sample.sif
./target/release/sif info --sifv ../../demo/sample_video.sifv
./target/release/sif bench --sif ../../demo/sample.sif --iterations 1000
```

### 图片编解码

```bash
cd rust/sif-core
./target/release/sif encode --input ../../demo/base.png \
  --semantic ../../demo/semantic.json --output ../../demo/from_rust.sif
./target/release/sif decode --sif ../../demo/sample.sif \
  --image-out /tmp/base.png --semantic-out /tmp/semantic.json
./target/release/sif validate --semantic ../../demo/semantic.json
```

### 视频：旧 `.sif` → 新 `.sifv`（推荐）

```bash
cd rust/sif-core
# 迁移只换 magic：视频字节与语义 JSON 逐字节不变
./target/release/sif sif2sifv --sif ../../demo/sample_video.sif \
  --output ../../demo/sample_video.sifv
./target/release/sif info --sifv ../../demo/sample_video.sifv
./target/release/sif sifv2video --sifv ../../demo/sample_video.sifv \
  --output /tmp/back.mp4
```

从视频 + 语义 JSON 直接生成 `.sifv`，以及旧别名（继续兼容既有 `.sif` 视频）：

```bash
./target/release/sif video2sifv --video ../../demo/sif_explainer.mp4 \
  --semantic ../../demo/_qa_rust/video_semantic.json --output /tmp/out.sifv
./target/release/sif video2sif  --video ../../demo/sif_explainer.mp4 \
  --semantic ../../demo/_qa_rust/video_semantic.json --output /tmp/out.sif
./target/release/sif sif2video  --sif ../../demo/sample_video.sif --output /tmp/back.mp4
```

### 查看器

直接用浏览器打开 `viewer/sif_viewer_video.html`，点击：
- 「加载 sample_video.sifv（SIFv 视频版）」→ 状态栏显示 magic `895349560D0A1A0A/SIV`，视频可播放、5 场景可跳转。
- 「加载 sample_video.sif（视频版）」→ 旧 magic `895349460D0A1A0A/SIF`，验证向后兼容。

其余查看器：`sif_viewer.html`（基础）、`_panel.html`（面板）、`_hd.html`（高清）、`_mech.html`（机械主题）。

## 实测数据

| 项 | 实测值 |
|---|---|
| `demo/sample.sif` | 3,498 B，SHA256 `4aec4bc1d8463a892a2b241f0c3a9862d0e2c9d4c1fda981dab7c6e977dcb508` |
| `demo/sample_video.sif`（旧） | 406,311 B，SHA256 `16440f2729b84cd79692bbbdab4beff20b03daa10e8384a506bf347c6c9f5884` |
| `demo/sample_video.sifv`（新） | 406,311 B，SHA256 `0e814238020517ca877019a5f76aa2d543ba5746a15769464876751c893ec5bf`；与旧 `.sif` **仅 magic 1 字节不同** |
| 视频字节 | 404,144 B，H.264 / 1280×720 / 30fps / 28.5s；两路提取 `cmp` 逐字节相同 |
| trailer 增量 | 2,167 B（+0.54%） |

### Rust 性能（同机 `sample.sif`，1000 次迭代）

| 操作 | 耗时 |
|---|---:|
| encode | 6,406.8 ns/op |
| decode | 21,515.2 ns/op |
| crc32 | 1,263.9 ns/op |
| json | 16,947.4 ns/op |
| validate | 1,221.0 ns/op |

decode 采用零拷贝切片，CRC32 使用 slicing-by-8。视频探测的 ffmpeg 子进程是视频链路主瓶颈，本轮未优化。

## 验收

| 项目 | 结果 |
|---|---|
| `cargo test --all-targets` | 17/17 PASS（lib 6 + compat 11，含类型保护 2 条） |
| `sif selftest` | 8 行全 PASS（含 magic 区分、类型保护、SIFv 往返） |
| SIFv 浏览器 CDP 真点 | 21/21 PASS |
| 旧视频浏览器 CDP（兼容回归） | 17/17 PASS |
| 图片/视频/SIFv 往返 | `cmp` 逐字节完全一致 |
| 类型保护 | 图片解码器拒绝 `.sifv`（exit 1）；视频解码入口共用 `require_video_semantic`，`sif2video` / `sifv2video` 均拒绝纯图片（exit 1、不落盘） |
| Python 删除 | 73 个 `.py` 全部移除；5 个 HTML / 28 份 data 文档 / demo 数据 / Rust 源码保留 |
| 删 Python 后回归 | selftest、release 编译、两套 CDP 全绿 |

## 诚实边界

1. 主流大模型不会自动读取 `.sif` / `.sifv` trailer。必须把语义 JSON 转成文本注入上下文，才能实现“免像素识别”；本仓库只提供编解码与查看器，不含大模型调用。
2. demo 的识别/场景字段均为“示例/虚构”或来自制作脚本常量（`source=production_script`），**不是 AI 逐帧识别结果**；客观元数据（时长/分辨率/fps/codec/sha256）来自本机 ffmpeg 探测。
3. 经截图、重编码或会剥离尾部字节的上传链路后，语义层可能丢失；价值场景是原始文件端到端传递。
4. trailer 只有 CRC32 完整性校验，可发现意外损坏，但不能证明语义来源可信；本项目未实现 C2PA 签名。
5. `sif2sifv` 只换 magic、不重编码视频；`decode_bytes`（图片路径）天然拒绝 `.sifv`，需用 `decode_any_bytes` / `sifv2video` 读取视频。

## 文档索引

- `SPEC.md`：SIF v1 格式总规范（图片 magic 与字节布局）
- `data/T2_语义schema.md`：语义层 schema v1.0.0
- `data/T28_视频SIF规范.md`：视频 SIF 规范（`.sifv` 拆分的基线，本轮 magic 变更见下）
- `data/T30_SIFv规范.md`、`data/T31_验收报告.md`：本轮 `.sifv` / SIV magic 拆分规范与验收
- 其余 `data/T*.md` 为各阶段规范与验收报告；`DELIVERABLES*.sha256` 为对应阶段磁盘实测清单（早期清单含已删除的 Python 文件，属历史记录，保留不删）
