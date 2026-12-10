# T28 SIF Video 规范（视频 .sif 支持）

> 定稿时间：`2026-12-10T18:20:59+08:00`（shell `date -Iseconds` 实取）
> 责任：主理人｜纯叠加增量，既有基线零改动

---

## 一、已记住的要求与满足方式

| 要求（原文/纪律） | 本轮满足方式 |
|---|---|
| "新增维度一律视为叠加，不得覆盖已确立基线；冲突先问" | 视频支持全部新增文件（`sif_video.py`/`sif_video_cli.py`/`sif_viewer_video.html`…），既有 12 基线文件哈希不变 |
| "时间戳必须 shell `date -Iseconds` 实取，禁止手算" | `recognition_time`/`probed_at` 走 `make_demo.shell_now()`；本文时间戳 shell 实取 |
| "设计文档数值取自真实代码值，禁止虚构" | 所有字节数/元数据来自 `demo/sample_video.sif` 与 `ffmpeg -i` 真实读取 |
| "成员禁写云端记忆" | 本轮 specialist 不写云端；归档由主理人收尾执行 |
| 用户本轮："就是支持 .sif 文件的视频" | 视频流 + 语义 trailer 封装为可播放 .sif，配套查看器与双向转换 |

> 无冲突，无需向用户确认。

---

## 二、设计目标与边界

- **目标**：让 `.sif` 容器支持视频——大模型/查看器拿到文件后直接读语义（时长、分辨率、场景时间轴），**不必逐帧解码识别画面**。
- **路线**：复用 SIF v1 trailer（视频字节当"底图"），视频专有语义挂 `extensions.x_video_semantics`，完全向后兼容现有 `.sif` 解码器。
- **本轮不做**：不调用大模型 API；不做逐帧像素识别；不重编码/压缩视频；不内联帧图/embedding。
- **客观 vs 识别的分界**：时长/分辨率/fps/codec/帧数/sha256 是 **ffmpeg 客观探测**；场景时间轴必须由调用方提供并标注 `source`，本库绝不臆造。

---

## 三、字节布局（复用 SIF v1，逐字对齐 `sif_core.py`）

设视频字节长度 `M`，语义 JSON UTF-8 字节数 `len`：

| 区间 | 长度 | 内容 | 常量 |
|---|---|---|---|
| `[0, M)` | M | 原视频字节，一个字节不改 | `video_bytes` |
| `[M, M+8)` | 8 | trailer magic `89 53 49 46 0D 0A 1A 0A` | `MAGIC` |
| `[M+8, M+12)` | 4 | `payload_len`，大端无符号 = len | `LEN_FIELD_LEN` |
| `[M+12, M+12+len)` | len | UTF-8 JSON（T2 语义 + x_video_semantics） | — |
| `[M+12+len, M+16+len)` | 4 | CRC32(payload)，大端 | `CRC_FIELD_LEN` |

固定开销 `TRAILER_OVERHEAD = 16 B`。

### 实测值（`demo/sample_video.sif`，非示意）

| 项 | 字节 |
|---|---|
| 文件总计 | 406,311 B |
| 视频底图（`sif_explainer.mp4` 原样） | 404,144 B |
| trailer | 2,167 B |
| └ 语义 JSON | 2,151 B |
| └ 固定开销 | 16 B |

---

## 四、语义层结构

顶层仍为 T2 v1.0.0（必填 `schema_version`/`provenance`/`image_ref`/`caption`）。视频专用块：

```
extensions.x_video_semantics = {
  version: "1.0.0",
  data_status: "example" | "real",
  notice: "...",                      # 诚实标注
  time_source: "shell date -Iseconds",
  probed_at: ISO8601,
  probe_tool: "ffmpeg -i (local)",
  video_ref: {
    duration_s, fps, codec, pixel_format, bitrate_kb_s,
    frame_count, frame_count_source, container
  },
  scenes: [
    { id, label, start_s, end_s, summary, source }
  ]
}
```

### 字段纪律

- `image_ref.{width,height,format,sha256}`：唯一权威的分辨率/容器/视频哈希，来自 ffmpeg 与字节哈希，**不重复存到 `video_ref`**（避免双源不一致）。
- `frame_count_source = "derived_from_duration_x_fps"`：帧数由时长×帧率推导并标注，**不冒充实测帧数**。
- `scenes[].source` 枚举：`production_script`（制作脚本真实值）/ `caller_provided` / `example_placeholder`。无场景时给单条占位并标 `data_status=example`，**不臆造视频内容**。
- `notice` 按场景来源判定：有真实场景用"客观元数据+调用方场景"说明；仅占位时才说"未由外部提供"，避免与实际内容自相矛盾。

### 实测元数据（`demo/sif_explainer.mp4`）

| 字段 | 实测值 |
|---|---|
| 时长 | 28.5 s |
| 分辨率 | 1280×720 |
| 帧率 | 30 fps |
| codec / pixel_format | h264 / yuv420p |
| 推导帧数 | 855 |
| sha256（前 12） | `4b6c68afd64e` |

### 实测场景时间轴（来源 `make_video_scenes.py` 从制作脚本 `SCENES` 常量派生）

| id | 区间 | 标签 |
|---|---|---|
| intro | 0.0–4.0 s | 片头：SIF · 语义图片格式 |
| structure | 4.0–10.5 s | 文件结构：底图 + trailer 四段 |
| convert | 10.5–17.0 s | 双向转换：常规图片 ⇄ .sif |
| volume | 17.0–24.5 s | 体积对比：四样本实测柱状图 |
| outro | 24.5–28.5 s | 片尾：固定几千字节换免逐像素读图 |

场景连续无重叠，末边界 28.5 s 与 ffmpeg 实测时长一致。

---

## 五、API（纯叠加门面 `SmartVideoSIF`）

| 方法 | 作用 |
|---|---|
| `probe_video(path)` | ffmpeg `-i` 探测客观元数据（无 ffprobe 时解析 stderr） |
| `validate_video_semantic(sem)` | T2 基础校验 + 视频扩展块校验 |
| `make_video_semantic(path, scenes=…, caption=…, example=…)` | 构造合法语义 |
| `encode_video / decode_video` | 复用 `sif_core`，视频字节原样 |
| `video_to_sif / sif_to_video` | 双向转换，视频字节零改动透传 |
| `describe_video / answer_video / timeline / inspect_video / info` | 只读语义的智能读取（零像素解码） |

CLI（`src/sif_video_cli.py`）：`info`/`probe`/`video2sif`/`sif2video`/`inspect`/`describe`/`timeline`/`answer` 共 8 子命令，JSON 输出。

---

## 六、诚实边界（OBS-01 一贯）

- 不声称"视频语义经 AI 逐帧识别"——本轮场景来自制作脚本真实常量，已标注 `source=production_script`。
- 不声称"帧数实测"——帧数为推导值，已标注来源。
- 不接任何大模型 API，零网络；元数据探测走本机 ffmpeg。
- 占位语义明确 `data_status=example` + "示例/虚构"字样。

---

## 七、交付文件

| 文件 | 说明 |
|---|---|
| `src/sif_video.py` | 视频 SIF 核心库（门面 + 12 能力） |
| `src/sif_video_cli.py` | 视频转换 CLI（8 子命令） |
| `demo/make_video_scenes.py` / `demo/video_scenes.json` | 场景表从制作脚本派生（真实值） |
| `demo/sample_video.sif` | 视频 .sif 成品 |
| `viewer/sif_viewer_video.html` / `viewer/make_video_variant.py` | 视频查看器与派生脚本 |
| `demo/_qa_video_sif/**` / `demo/_qa_video_viewer/**` | 核心层与查看器层独立验收 |
| `data/T28_视频SIF规范.md` / `T29_验收报告.md` | 规范与验收 |
