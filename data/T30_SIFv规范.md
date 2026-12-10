# T30 规范：SIFv 视频格式拆分（.sif 图片 / .sifv 视频）

> 最后更新：`2026-12-10T19:36:05+08:00`（shell `date -Iseconds` 实取）
> 状态：已落地，验收见 `data/T31_验收报告.md`

## 1. 需求与决策来源

| 用户原文 | 决策 |
|---|---|
| 「支持sif视频格式改成sifv，sif是图片，sifv是视频」 | 扩展名拆分：`.sif`=图片，`.sifv`=视频 |
| 「区分开来更好辨别和扩展」 | 不止改扩展名，还要字节 magic 层面区分，为两者独立演进留空间 |
| 「保留Rust 版本就好了」 | 删除全部 Python，只留 Rust 实现（范围经确认：只删 `.py`，保留 HTML 查看器/data 文档/demo 数据/Rust） |

经 AskUserQuestion 三次拍板（均选推荐项）：①扩展名+字节 magic 都区分；②新增 `.sifv` 并保留旧 `.sif` 视频兼容；③只删 `.py`。

## 2. 格式规格

### 2.1 magic

| 类型 | 扩展名 | magic 字节 | hex | 说明 |
|---|---|---|---|---|
| 图片 | `.sif` | `\x89SIF\r\n\x1a\n` | `895349460D0A1A0A` | **基线，零改动** |
| 视频 | `.sifv` | `\x89SIV\r\n\x1a\n` | `895349560D0A1A0A` | 新增，SIV = Semantic Image Video |

- 两者**等长 8 字节**，仅第 5 字节不同（`0x46 'F'` → `0x56 'V'`）。
- 为何用 3 字母 SIV 而非 4 字母 SIFV：magic 固定 8 字节 PNG 风格布局（`\x89` + 3 字母 + `\r\n\x1a\n`），用 3 字母才能不破坏 `MAGIC_LEN=8` / `TRAILER_OVERHEAD=16` 与既有 trailer 布局。
- 从文件尾 rfind 两个 magic，取**位置更靠后者**作为真 trailer，据此机械区分图片/视频。

### 2.2 trailer 布局（不变）

```
[0, M)             底图/视频字节，零改动
[M,   M+8)         magic（SIF 或 SIV）
[M+8, M+12)        payload_len，4B 大端
[M+12, M+12+len)   UTF-8 JSON，schema v1.0.0
[M+12+len, M+16+len) CRC32，4B 大端
```

`HEADER_OVERHEAD=12`、`TRAILER_OVERHEAD=16`、schema `1.0.0`、视频语义扩展 `extensions.x_video_semantics` 全部不变。

### 2.3 编解码规则（叠加，不改基线）

| 函数 | 行为 |
|---|---|
| `encode_bytes`（既有） | 只写 `MAGIC`(SIF)，函数体未动 |
| `encode_video_bytes`（新增） | 同布局，唯一差别写 `VIDEO_MAGIC`(SIV) |
| `decode_bytes`（既有） | 只认 SIF，图片解码器**天然拒绝** `.sifv`（类型保护） |
| `decode_any_bytes`（新增） | 双 magic 零拷贝解码，返回 `(底图切片, 语义, SifMagic)`；SIV 时强制要求 `extensions.x_video_semantics` |
| `decode_video_bytes`（新增） | 双 magic + 视频扩展校验 |
| `SifMagic` enum（新增） | `Image`/`Video`，提供 `bytes()/hex()/label()/extension()` |

## 3. 迁移与兼容

> ⚠️ **本节描述的迁移/旧别名命令已于 2026-12-10 按用户要求全部移除，不再可执行。** 以下文字作为当时的设计记录保留不删；当前有效口径见文末 §7 注记与 README。

- `sif sif2sifv --sif <旧视频.sif> --output <新.sifv>`：走 `decode_bytes`→`encode_video_bytes`，**只换 magic**。
  - 强守护：写出前把输入在 magic 偏移处按 `F→V` 替换后与结果全量逐字节比对，任何视频字节/语义 JSON 漂移都报错不落盘。
  - magic 偏移必须用 `magic_offset()`（尾部 rfind 实际位置），**禁止用 `len - TRAILER_OVERHEAD` 推算**——payload 变长（本例 2151 B）时推算会错位。这是本轮真实踩坑。
- 旧别名 `video2sif` / `sif2video` 继续可用，兼容既有 `.sif` 视频。
- `sample_video.sif` 与 `sample_video.sifv` 并存，前者作为向后兼容样本，哈希零改动。

## 4. 实测样本（真实代码/磁盘值）

| 文件 | 字节 | SHA256 |
|---|---:|---|
| `demo/sample.sif`（图片基线） | 3,498 | `4aec4bc1d8463a892a2b241f0c3a9862d0e2c9d4c1fda981dab7c6e977dcb508` |
| `demo/sample_video.sif`（旧视频） | 406,311 | `16440f2729b84cd79692bbbdab4beff20b03daa10e8384a506bf347c6c9f5884` |
| `demo/sample_video.sifv`（新视频） | 406,311 | `0e814238020517ca877019a5f76aa2d543ba5746a15769464876751c893ec5bf` |

- 两个视频文件仅 magic 1 字节不同；视频字节 404,144 B（H.264/1280×720/30fps/28.5s），两路提取 `cmp` 逐字节相同。
- trailer 增量 2,167 B（+0.54%）。

## 5. 查看器

`viewer/sif_viewer_video.html` 新增 SIV 识别（`findAnyMagicFromEnd`，双 magic 取靠后者）、`demoSifvBtn`、`b64SifvDemoBtn`、`DEMOS.sifv`（由 `sample_video.sifv` 真实字节注入的 base64）。状态栏显示实际 magic 类型以体现区分。旧 `.sif` 视频路径完全不变。

`accept` 属性支持 `.sif,.sifv`；面板标题与拖拽提示文案同步 `.sifv`。CRLF 换行保持。其余四个查看器零改动。

## 6. 诚实边界

1. `.sifv` 与 `.sif` 的差别是 magic 1 字节 + 扩展名，视频字节零重编码；magic 是格式标记，不是加密或压缩。
2. 图片解码器拒绝 `.sifv` 是设计选择（类型保护），读取视频须用 `decode_any_bytes` / `sifv2video`。
3. 视频场景时间轴来自制作脚本常量（`production_script`），不是 AI 逐帧识别；客观元数据来自 ffmpeg 探测。
4. Python 实现已删除，历史报告中的 Python 命令仅作历史记录，不再可执行；Rust 是当前唯一运行时。

## 7. 追加注记：旧 `.sif` 视频命令移除（2026-12-10T19:55:42+08:00）

> 主理人注记。**上文本节 3 描述的三个命令 `video2sif` / `sif2video` / `sif2sifv` 已按用户本轮拍板移除**，对外只保留 `.sifv` 视频命令（`video2sifv` / `sifv2video`）。本节 3 的迁移命令描述作为历史设计记录保留不删，但不再可执行。
>
> `demo/sample_video.sif` 按用户第二项拍板**物理保留，仅作断言输入**（纯测试基线）；无任何 CLI 会把它当视频读取。其 SHA256 `16440f2729b84cd79692bbbdab4beff20b03daa10e8384a506bf347c6c9f5884` 与 `.sifv` 样本均零改动。
>
> 库层 `decode_any_bytes` 的双 magic 解码能力保留（断言与类型保护依赖），删除的仅是 CLI 的三个旧命令名。断言文件 `tests/compat.rs` 与 `cmd_selftest` 函数体字节零改动。
