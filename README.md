# Semantic Image Format (SIF / SIFv)

> 自带 AI 语义层的二进制格式：标准图片/视频字节原样保留，尾部叠加可校验的语义 JSON。读取端把语义转成文本注入大模型，无需逐像素识别。
> 最后更新：`2026-12-11T01:52:39+08:00`（shell `date -Iseconds` 实取）
> 仓库：https://github.com/leo44335123/semantic-image-format

## 一句话

- `.sif` = **图片**：PNG/JPEG 字节 + SIF trailer（语义 JSON + CRC32），magic `895349460D0A1A0A`。
- `.sifv` = **视频**：视频字节 + SIF trailer，magic `895349560D0A1A0A`。

两者 magic 等长 8 字节、**只差一个字节**（`F`→`V`），trailer 布局完全相同；从文件尾读 magic 即可机械区分图片与视频。旧看图/播放软件仍能打开底图；解析器只读尾部文本即可回答“图里有什么”。

> 本仓库现在**只保留 Rust 实现**——Python 源码已按用户要求全部删除（Git 历史与删除前备份可回滚）。HTML 查看器是纯前端单文件，运行时不依赖 Python。

## 为什么设计 SIF（设计目的）

传统流程里，大模型“看图”本质是逐像素/图像块（patch）编码：一张 1280×720 画面按 32px patch 规则约 **920 个视觉 patch**，抽 5 帧就是 **4,600 个**；视频每一帧都要重新编码。同时图片自带的 EXIF/XMP/IPTC 元数据在截图、转码、上传时会被平台剥掉——语义信息既贵又不稳。

SIF 的设计目的，是把“识别”从**每次读取**前移到**制作时一次**，用一层不会被常规元数据流程剥离、且可校验的结构承载它：

| 目的 | 做法 | 达成情况 |
|---|---|---|
| 让模型免逐像素读图 | 底图字节原样保留，尾部叠加 UTF-8 语义 JSON；读取端把 JSON 转成文本注入模型 | ✅ 库一次返回结构化语义、解码 25.6 µs；⚠️ 主流模型不会自动读 trailer，须调用方注入（见「诚实边界」1） |
| 语义抗元数据剥离 | 独立于 EXIF/XMP 的 trailer 层 + CRC32，magic 从文件尾定位 | ✅ 固定 16 B + payload；⚠️ 截图/重编码/上传链路仍可能剥掉尾部，价值场景是原始文件端到端（见「诚实边界」3） |
| 兼容既有软件 | 底图一个字节不改，旧看图/播放软件照常打开 | ✅ 图片/视频/SIFv 往返 `cmp` 逐字节一致 |
| 视频同样免解码 | `.sifv` 把场景/语义写进 trailer，库读不碰 H.264/AAC 主体 | ✅ 46.9 MB 视频只读尾部 4,087 B，视频主体读取 **0 B** |
| 读取结果确定可校验 | CRC32 + schema 校验，语义字节固定 | ✅ 每次读出一致；⚠️ 只保证完整性，不证明语义来源可信（无 C2PA，见「诚实边界」4） |
| 图片/视频可机械区分 | 等长 8 B magic，仅第 5 字节 `F→V`（`.sif`/`.sifv`） | ✅ 图片解码器拒绝 `.sifv` |

**一句话目的**：用固定的几千字节 trailer，换取大模型读取时**零视觉编码、零视频解码**，且底图字节零改动、语义随文件走。

## 效率与性能：SIF 库读 vs 传统识别（实测）

对比口径（诚实声明）：传统路径 = ffmpeg 抽帧 + 真实多模态模型逐帧看图；SIF 路径 = Rust 库从 trailer 读取**制作时预置**的语义。两者不是同一种“智能”——前者**当场识别**，后者**读缓存/索引**。这里只比“拿到画面内容描述”的成本，不宣称 SIF 替代首次识别。

两组真机实测（均 5 帧抽帧、o200k_base 真计数、32px patch 规则建模）：

| 指标 | 科普样片（T33，1280×720） | 录屏（T34，1920×1080） |
|---|---|---|
| 传统：抽 5 帧耗时 | 1,064 ms | 2,309 ms |
| SIF：纯解析（尾部定位 + UTF-8，无 CRC） | 1.27 µs | 2.085 µs |
| SIF：完整 CLI（含进程启动 + CRC32 + schema） | 13.0 ms | 51.791 ms |
| 同机可计时加速比（报告判读） | 库读快约 3 个数量级 | CLI 比抽帧快 44.6×；纯解析约 110 万× |
| 视觉 patch：传统 → SIF | 4,600 → **0** | 10,200 → **0** |
| 注入文本 token：传统转录 / SIF payload | 328 / 686 | 508 / 1,336 |
| 视频主体读取量：传统 → SIF | 整段解码/seek → **0 B** | 整段解码/seek → **0 B** |

关键判读：

- **收益来自消除视觉编码与视频解码**，不是文本 token 更少——两组里模型转录文本反而比 SIF payload 短。SIF 把 4,600 / 10,200 个视觉 patch 的成本前移到制作时一次。
- **“100 倍”只在特定口径成立**：同机可计时的读取路径（µs 级解析 / ms 级 CLI）对比抽帧（1–2 s）确实快数十到上百万倍；端到端墙钟 T34 观测约 42 s（含工具往返与思考等待），**不是模型纯推理基准**，不可当作“推理快 811 倍”宣称。
- **图操作同样 µs 级**（T40 实测）：`update` 38.7 / `flip` 45.9 / `crop` 49.1 / `rescale` 66.8 µs；CLI 端到端 14.6–20.1 ms 中约 99% 是进程启动，批量处理应走库 API 而非反复启 CLI。
- **token 效率**（T19）：同一语义按意图切片，全量 835 token → OCR 切片 144 token（5.80×），六种意图 3.03×–5.80×；50–100× 普遍提升未达成，只有“大图 + 窄意图 + 紧凑切片”才划算。

来源：`data/T33_验收报告.md`、`data/T34_验收报告.md`、`data/T40_图操作性能与效率报告.md`、`data/T19_效率对比报告.md` 及对应 `demo/_*/measure.json`。

## 核心能力

| 能力 | 入口 | 说明 |
|---|---|---|
| SIF 图片编解码 | `rust/sif-core` 的 `encode_bytes` / `decode_bytes` | 零依赖；`decode_bytes` 返回零拷贝借用切片；图片 magic 只认 `SIF` |
| SIFv 视频编解码 | `encode_video_bytes` / `decode_video_bytes` / `decode_any_bytes` | 视频 magic `SIV`；双 magic 解码；对外只提供 `.sifv` 视频命令 |
| 语义 schema 校验 | `validate_semantic` | schema v1.0.0；必填 `schema_version` / `provenance` / `image_ref` / `caption` |
| 完整性校验 | `crc32`（slicing-by-8） | CRC32 标准向量 `123456789 = cbf43926` |
| 视频语义读取 | `describe` / `timeline` / `answer` 的数据来源 | `extensions.x_video_semantics`：时长/分辨率/fps/codec/场景轴；来自 ffmpeg 探测与制作脚本，非逐帧识别 |
| AI 识别接口 | `recognize_video_bytes` / `recognize_video_at`、`sif recognize` | 只读 `.sifv` trailer 直接返回结构化 AI 语义 JSON；不解码视频、不抽帧、不做视觉推理；`--at` 返回该秒所属 scene |
| 逐帧/抽帧语义接口 | `attach_frame_index` / `recognize_video_frame`、`video2sifv --frames`、`sif recognize --frame` | 视频转 `.sifv` 时可挂载逐帧/抽帧索引（`frame_sampling` + `frames`），按帧号或时间查询帧级语义；精确/最近邻匹配；库不执行视觉识别 |
| 图操作接口 | `rescale_image_bytes` / `crop_image_bytes` / `rotate_image_bytes` / `flip_image_bytes` / `update_semantic_bytes`、`sif edit <op>` | 底图缩放/裁剪/旋转/翻转/语义更新；重算 `image_ref`（尺寸+sha256）、按操作改写归一化框；底图变了须重封装，AI 语义不会自动同步（见 T37） |
| 历史策略 | `*_with_history` + `HistoryPolicy`、`sif edit --history last\|full\|none` | 默认 `last`：`x_image_ops` 只保留一条与当前底图同步的记录（`synced_image_ref`），体积恒定；`full` 恢复追加、`none` 不写。解决历史线性膨胀（见 T38） |
| 多图合成 | `compose_image_bytes` / `compose_sifs`、`sif compose` | 多张 `.sif` 合成一张；**不重叠**独立槽位，不做图层覆盖；默认仅合并语义并沿用首图底图，给定已拼贴底图时按 `列x行` 重映射 bbox（见 T39） |
| AI 生成图封装 | `encode_ai_generated_bytes` + `AiGenerationOptions`、`sif ai-gen` | **模型无关**：把任意大模型生成的图片字节 + 生成意图（prompt/seed/model/sampler/steps/cfg）封装成含 `x_ai_encoding` 的 `.sif`；库不生成图片、不接 API、不枚举厂商；可选字段缺席即真正缺席、不造假值；caption 由 prompt 派生且不臆造识别字段（见 T42） |
| 对象分类部件细化 | `OBJECT_PART_DICT` / `check_object_parts` / `apply_object_parts`、`sif parts` | **AI 信息分类细化**：8 类部件字典（人形需头/身/手/脚、脸部需眼镜/嘴/耳/发型，类推动物/车/建筑/植物/食物/电子）；独立软校验只警告不拒绝，挂 `extensions.x_object_parts`，核心 `validate_semantic` 零改、旧 SIF 全兼容（见 T43） |
| 文件哈希 | `sha256_hex`、`sif hash --input` | 手写零依赖 SHA-256，与 `sha256sum` 标准向量一致 |
| CLI | `rust/sif-core` 的 `sif` 二进制 | `encode` / `edit` / `compose` / `ai-gen` / `parts` / `hash` / `decode` / `validate` / `info` / `recognize` / `bench` / `selftest` + `video2sifv` / `sifv2video` |
| 浏览器查看器 | `viewer/sif_viewer*.html` | 五个纯前端单文件；视频版展示 `.sifv` magic，并保留旧 `.sif` 视频样本作兼容对照 |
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

### 视频：`.sifv`

```bash
cd rust/sif-core
./target/release/sif video2sifv --video ../../demo/sif_explainer.mp4 \
  --semantic ../../demo/_qa_rust/video_semantic.json --output /tmp/out.sifv
./target/release/sif info --sifv /tmp/out.sifv
./target/release/sif sifv2video --sifv /tmp/out.sifv --output /tmp/back.mp4
```

> 旧 `.sif` 视频命令（`video2sif` / `sif2video` / `sif2sifv`）已按用户要求移除；对外只提供 `.sifv` 视频命令。`demo/sample_video.sif` 仅作测试基线物理保留，无任何 CLI 会把它当视频读取。

### AI 识别接口：直接返回语义，不抽帧

```bash
cd rust/sif-core
# 全局 AI 信息（caption / tags / objects / scenes / provenance / video_ref）
./target/release/sif recognize --sifv ../../demo/_screen_sifv/screen_recording.sifv
# 追加时间点场景查询
./target/release/sif recognize --sifv ../../demo/_screen_sifv/screen_recording.sifv --at 100
# 写入文件而不是 stdout
./target/release/sif recognize --sifv ../../demo/_screen_sifv/screen_recording.sifv --out /tmp/recognition.json
```

库函数：

```rust
use sif_core::{recognize_video_bytes, recognize_video_at};
let bytes = std::fs::read("video.sifv").unwrap();
let ai = recognize_video_bytes(&bytes).unwrap();       // Value JSON
let at = recognize_video_at(&bytes, 100.0).unwrap();   // 多一个 query.scene
```

- 只接受 SIV magic + `x_video_semantics`；旧 `.sif` 视频、普通 `.sif` 图片一律拒绝。
- `frame_decode = "none"` 是返回值的一部分，明确告知调用方没有发生抽帧或视觉推理。
- 本接口返回的是 trailer 里**已写好的语义原文**，不是当场识别；若 trailer 的场景时间标注有误，接口如实返回原文（见 `data/T34_验收报告.md`）。

实测（200 次 CLI 均值）：**82.875 ms/次**（含进程启动、CRC32 与 schema 校验），输出 4,060 B / 1,301 token；纯库调用函数不含进程启动，量级见 `sif bench`。这与“抽帧后让模型看图”不是同一口径。

#### 逐帧 / 抽帧语义

视频转 `.sifv` 时可同时写入逐帧索引，之后按帧号或时间直接查询帧级 AI 信息：

```bash
# 封装时挂载逐帧信息（--frames 可选；不传则与旧行为完全一致）
sif video2sifv --video in.mp4 --semantic semantic.json --output out.sifv \
  --frames frames.json [--frame-sampling frame_sampling.json]

# 查询
sif recognize --sifv out.sifv --frame 900     # 精确/最近邻帧
sif recognize --sifv out.sifv --at 30         # 时间点所属场景
```

帧记录含 `frame_idx` / `t_s` / `source`，可选 `sha256` / `scene_id` / `caption`。精确命中返回 `match=exact`，否则最近邻并给 `index_delta`。库只挂载并校验结构，**不做视觉识别**；`source` 标明信息是 `model_vision_recognition` 还是 `scene_axis_projection`。详见 `data/T36_逐帧语义接口规范.md`。

### 图操作：底图缩放/裁剪/旋转/翻转后同步 AI 信息

`.sif` 的语义不会自动跟随底图变化。底图一旦改变，必须重封装以重算 `image_ref` 的绝对尺寸与 sha256；归一化框按操作改写。默认 `x_image_ops` **只保留一条**与当前画面同步的记录（含 `synced_image_ref`），体积恒定，不随操作次数膨胀（见 T38）。

```bash
# 2 倍放大（归一化框原样保留，等比下仍对齐相对位置）
sif edit rescale --sif in.sif --image big.png --width 512 --height 512 --output out.sif
# 左上半区裁剪（框按窗口重映射）
sif edit crop --sif in.sif --image out.png --window 0,0,0.5,0.5 --output crop.sif
# 旋转 90° / 水平翻转
sif edit rotate --sif in.sif --image rot.png --deg 90 --output rot.sif
sif edit flip   --sif in.sif --image mir.png --axis h --output mir.sif
# 只改语义、底图零改动
sif edit update --sif in.sif --patch patch.json --output updated.sif
sif hash --input big.png     # 手写零依赖 SHA-256，等同 sha256sum

# 历史策略：默认 last（只留当前画面同步记录，体积恒定）
sif edit rescale --sif in.sif --image big.png --width 512 --height 512 --output out.sif --history last
sif edit rescale --sif in.sif --image big.png --width 512 --height 512 --output audit.sif --history full  # 保留完整链
sif edit rescale --sif in.sif --image big.png --width 512 --height 512 --output lean.sif  --history none  # 不写历史
```

`--width/--height` 缺省时从新底图头解析（PNG/GIF/JPEG/WebP）。**裁剪/旋转后框是几何变换的结果，不是重新看图**；内容变化（裁剪掉的区域、letterbox 黑边）应显式给窗口或重新识别。详见 `data/T37_图操作接口规范.md`、`data/T38_历史策略规范.md`。

**历史膨胀实测**（连续 200 次 rescale）：旧 `full` 行为 payload 79,123 B 且线性增长；默认 `last` 恒定 3,638 B（-95.4%），唯一记录的 `synced_image_ref` 与 `image_ref` 逐字段一致。

### 多图合成：多张 `.sif` → 一张 `.sif`（不重叠）

**不做图层叠加/覆盖**：每张输入占独立槽位，或只合并语义、画面仍用首图。

```bash
# 语义合并：底图沿用首图，AI 信息一次读完（无像素覆盖）
sif compose --inputs a.sif,b.sif,c.sif --output all.sif

# 真拼贴：调用方先拼好不重叠底图，再按 3x1 行优先槽位重映射 bbox
sif compose --inputs a.sif,b.sif,c.sif --image stitched.png --layout 3x1 --output grid.sif
```

合并 `caption/objects/ocr/persons/faces/visual_style/extensions`，重算 `image_ref`，写 `x_compose` 来源清单与一条 `x_image_ops`（沿用 T38 `last`）。库**不解码/拼贴像素**；`--layout` 必须与 `--image` 同给，输入数不得超过槽位数。实测：两图语义合并 7,346 B；三图 3×1 拼接 12,249 B、`bbox_count=16`；旧 `.sif` 视频输入 exit=1 且不落盘。详见 `data/T39_多图合成规范.md` 与 `demo/_compose/measure.json`。

### AI 生成图片 → SIF（模型无关封装，T42）

任意大模型（Flux / SDXL / 豆包 / gpt-image 等）生成的图片都能封装成 `.sif`——库**不生成图片、不接任何生图 API、不枚举厂商**，只把「已生成图片字节 + 生成意图」写进 `extensions.x_ai_encoding`（对齐 T5 字段口径）。生成时间缺省用 shell `date -Iseconds` 实取。

```bash
# 本地已生成图片：完整生成意图
sif ai-gen --image gen.png --prompt "机械齿轮徽章，铜色" \
  --model "Flux.1-dev" --model-version "fp8" --seed 42 --steps 20 \
  --cfg-scale 3.5 --sampler "euler" --data-status real \
  --source-uri "gen.png" --output gen.sif

# 大模型 API 常返回 base64：直接吃 base64；示例记录强制带 example_notice
B64=$(base64 -w0 gen.png)
sif ai-gen --image-base64 "$B64" --prompt "示例：一只杯子" \
  --model "AnyVendorGen" --model-version "2.0" --data-status example \
  --output example.sif
```

可选字段（negative_prompt/seed/sampler/steps/cfg_scale）**缺席即真正缺席**，不用 `0`/空串冒充；`image_ref` 的尺寸与 SHA-256 从图片字节实测；caption.short 取自 prompt 并明写「未做视觉识别」，不臆造 objects/ocr。实测：本地图 real payload 1,880 B / CRC32 `945172f6`，base64 example payload 1,889 B；全量 57/57 PASS。详见 `data/T42_AI生成图片封装接口规范.md`。

### 对象分类部件细化（T43）

按用户要求把「AI 信息分类细化」做成可执行字典 + 独立软校验：人形（`person`）必须有 `head/body/hands/feet`，脸部（`face`）必须有 `glasses/mouth/ears/hairstyle`，并类推动物/交通工具/建筑/植物/食物/电子设备共 8 类。24 条别名（human→person、cat→animal、car→vehicle…），解析走「精确→别名→前缀」三级。

```
sif parts list                                       # 字典全表（8 类 + 24 别名）
sif parts prompt --category person                    # 「…标注头部、身体、手、脚；可选手臂、腿、脖子。缺失部位请显式标 null，不要臆造。」
sif parts check   --sif x.sif [--out report.json]     # 软校验报告：missing_required / needs_attention
sif parts apply   --sif x.sif --object-id p1 --part hands=present --part feet=present --output out.sif
```

**只警告不拒绝**：`check_object_parts` 是独立函数，永不报错、不改语义，缺部位仅报告 `needs_attention`；`validate_semantic` 与核心 `objects`/`faces` 结构零改，部件一律写进 `extensions.x_object_parts`。旧 `.sif`（无该扩展）走软降级返回 `unknown_category`，不抛 SchemaError。object_id 不存在则拒绝写入（防臆造部件归属）。实测：person 夹具缺 hands/feet 时报告 `objects_with_gaps=2`，apply 后再查 `missing_required=[] / status=ok`；全量 70/70 PASS。详见 `data/T43_对象分类部件字典规范.md`。

### 图操作性能与效率（T40 实测）

独立基准 `rust/sif-core/examples/bench_ops.rs`（不改任何既有函数/断言）实测，release + 两次独立进程复跑：

| 维度 | 实测 |
|---|---|
| 库层原语 | `image_dimensions` 0.020 µs（只读头）、`sha256_hex`(369 B) 1.26 µs、`encode_bytes` 6.14 µs、`decode_bytes`(3,498 B) 25.6 µs |
| 图操作（last） | update 38.7 µs / flip 45.9 µs / rotate 47.4 µs / crop 49.1 µs / rescale 66.8 µs |
| 200 步链 payload | last 3,646 B（1 条历史）/ full 106,923 B（200 条）/ none 3,109 B（0 条） |
| 200 步链耗时 | last 11.5 ms / full 155.1 ms / none 9.5 ms —— full 体积与时间双线性膨胀，印证 T38 默认 last |
| CLI 端到端 | 每命令 14.6–20.1 ms（40 次均值），**进程启动占大头**，库层算法仅 µs 级；hash CLI 14.59 ms vs 库层 sha256 1.26 µs |

复现：`cargo run --release --manifest-path rust/sif-core/Cargo.toml --example bench_ops -- "$(date -Iseconds)"`。详见 `data/T40_图操作性能与效率报告.md` 与 `demo/_ops_perf/measure.json`。

### 查看器图操作（浏览器端，T41）

`viewer/sif_viewer.html` 加载 `.sif` 后，可在「SIF 图操作」面板直接做缩放 / 裁剪 / 旋转 / 翻转 / 语义更新：canvas 真实处理底图像素，按 Rust T37/T38 口径重算 `image_ref`（含纯 JS SHA-256）与归一化框，写 `x_image_ops`（last/full/none），导出可下载的新 `.sif`，支持「还原原始」。零外部依赖、零上传；实测 Node 对齐 20/20 + 真实 Edge 浏览器端到端 20/20（5 种操作全部成功）。详见 `data/T41_查看器图操作规范.md`、`tools/test_viewer_ops.js`、`tools/cdp_ops_test.js`。

### 查看器

直接用浏览器打开 `viewer/sif_viewer_video.html`，点击：
- 「加载 sample_video.sifv（SIFv 视频版）」→ 状态栏显示 magic `895349560D0A1A0A/SIV`，视频可播放、5 场景可跳转。
- 「加载 sample_video.sif（视频版）」→ 旧 magic `895349460D0A1A0A/SIF`，验证向后兼容。

其余查看器：`sif_viewer.html`（基础）、`_panel.html`（面板）、`_hd.html`（高清）、`_mech.html`（机械主题）。

## 实践效果（实测 → 结论）

> 口径声明：以下数字均来自仓库内 `data/T*.md` 验收报告的磁盘/脚本实测，时间戳与 SHA256 用 shell 实取；demo 语义为**示例/虚构**，不接真实大模型 API，故不给出推理延迟、准确率或费用数字。

### 效果总览

| 设计目标 | 实践结果 | 判定 |
|---|---|---|
| 免逐像素识别 | trailer JSON 直接转文本注入；图片/视频底图字节零改，旧软件仍可打开 | ✅ 格式层达成；⚠️ 需调用方注入，模型不自动读 trailer |
| 高效率读取（理想 50–100x） | 真实 tokenizer：全量 835 token → OCR 紧凑切片 144 token（**5.80x**）；六种意图切片压缩 3.03x–5.80x | ⚠️ 大图 + 窄意图 + 紧凑切片下省 token；**未达成 50–100x 普遍结论** |
| 本地解析速度 | SIF 解析均值 0.0292 ms / 中位 0.0284 ms（repeats=200，sample.sif 3,498 B）；512×512 逐像素遍历均值 10.6964 ms（repeats=5） | ✅ 量级差明显；⚠️ 两者非同口径，均**不是模型推理延迟** |
| 视觉侧量级参考 | 官方 32px patch 规则建模：64×64=4 patch、512×512=256 patch（乘数前） | ⚠️ billable token 数据不足未取值；与文本 token 不可精确换算 |
| 体积增量 | 图片样本 3,498 B；视频 trailer 增量 2,167 B（+0.54%） | ✅ 底图字节零重编码，开销恒定结构 + JSON |
| 图片/视频区分 | magic 仅 1 字节差；双 magic 解码 + 视频语义校验；三旧命令删除、CLI 出口穷举封闭 | ✅ 类型保护与「不要 sif2video」诉求闭环 |
| 兼容性 | 图片/视频/SIFv 往返 `cmp` 逐字节一致；Python 历史样本兼容 | ✅ 17/17 集成测试 + selftest 8 行 PASS |
| 查看器可用性 | 浏览器直开、零外链；SIFv CDP 21/21、旧版 17/17 | ✅ 文件选择、magic 显示、场景跳转、真播放均验证 |
| 抗压缩水印（历史探索） | 520 组 JPEG 网格：322 组 biterr=0，0 组 RS 可纠窗口；42 组块扰动：4 组 RS 纠 1–7 bit 且 caption 完整 | ⚠️ 机制边界已确证；`data/T12_OBS01闭环实验报告.md`；**当前 Rust-only 仓库不含该水印模块** |

### 效率与边界（来自 `data/T19_效率对比报告.md`）

| 切片意图 | 紧凑真 token | 真实压缩比（全量 835 / 紧凑） | 旧字符比（历史快照） |
|---|---:|---:|---:|
| describe | 276 | 3.03x | 2.05x |
| objects | 171 | 4.88x | 2.84x |
| ocr | **144** | **5.80x** | 3.37x |
| spatial | 229 | 3.65x | 2.07x |
| provenance | 153 | 5.46x | 2.51x |
| confidence | 225 | 3.71x | 1.42x |

五条诚实边界（不美化）：① 512×512 图渲染后 OCR 提示词 337 token，反而多于 256 patch，**优势只在紧凑切片口径成立**；② 64×64 小图仅 4 patch，SIF 切片 144–229 token **未必更省**；③ 视觉 patch 是规则建模、文本是本地 tokenizer，两者**都不是 API 计费账单**；④ 推理延迟/准确率/费用**数据不足**，不接真实 API、demo 语义示例/虚构；⑤ 省 token 条件是**大图 + 窄意图 + 紧凑切片**，全量注入或渲染提示词时优势消失甚至反转。

### 工程效果（来自验收报告）

- `cargo test --all-targets` **17/17 PASS**；`sif selftest` **8 行全 PASS**；release build exit 0。
- 类型保护：图片解码器拒绝 `.sifv`（exit 1）；`sifv2video` 拒绝纯图片与旧 `.sif` 视频（exit 1、零落盘）；旧三命令全部「未知命令」。
- 断言零改硬规则：`lib.rs` SHA `03a0ea31…140f4`、`compat.rs` SHA `037e7da4…0b93`、`cmd_selftest` 函数体 SHA `2db530c3…10bd` 均与基线一致。
- 独立验收两轮返工闭环：T31 修 `sif2video` 假 mp4 P1，T32 三轮封闭全部视频等价出口；详见 `data/T31_验收报告.md`、`data/T32_验收报告.md`。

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
| 类型保护 | 图片解码器拒绝 `.sifv`（exit 1）；视频解码入口共用 `require_video_semantic`，`sifv2video` 拒绝纯图片（exit 1、不落盘） |
| Python 删除 | 73 个 `.py` 全部移除；5 个 HTML / 28 份 data 文档 / demo 数据 / Rust 源码保留 |
| 删 Python 后回归 | selftest、release 编译、两套 CDP 全绿 |

**最新回归（T43 对象分类部件细化叠加后）**：`cargo test --all-targets` **70/70 PASS**（lib 6 + compat 11 + ai_generation 12 + compose 6 + frame_info 5 + history_policy 5 + image_ops 9 + object_parts 13 + recognize 3 + bin 0），`sif selftest` 8 行全 PASS；三处既有断言哈希（`compat.rs` / `lib.rs` 测试块 / `cmd_selftest()`）与 T38 记录逐字节相等。上表及以下分期历史结果保留不删。

## 诚实边界

1. 主流大模型不会自动读取 `.sif` / `.sifv` trailer。必须把语义 JSON 转成文本注入上下文，才能实现“免像素识别”；本仓库只提供编解码与查看器，不含大模型调用。
2. demo 的识别/场景字段均为“示例/虚构”或来自制作脚本常量（`source=production_script`），**不是 AI 逐帧识别结果**；客观元数据（时长/分辨率/fps/codec/sha256）来自本机 ffmpeg 探测。
3. 经截图、重编码或会剥离尾部字节的上传链路后，语义层可能丢失；价值场景是原始文件端到端传递。
4. trailer 只有 CRC32 完整性校验，可发现意外损坏，但不能证明语义来源可信；本项目未实现 C2PA 签名。
5. `decode_bytes`（图片路径）天然拒绝 `.sifv`，需用 `decode_any_bytes` / `sifv2video` 读取视频；旧 `.sif` 视频命令已移除，`demo/sample_video.sif` 仅作断言输入保留。

## 文档索引

- `SPEC.md`：SIF v1 格式总规范（图片 magic 与字节布局）
- `data/T2_语义schema.md`：语义层 schema v1.0.0
- `data/T28_视频SIF规范.md`：视频 SIF 规范（`.sifv` 拆分的基线，本轮 magic 变更见下）
- `data/T12_OBS01闭环实验报告.md`：DCT 中频共轭对水印抗 JPEG 机制边界（历史探索，非当前 Rust 交付）
- `data/T19_效率对比报告.md`：真实 tokenizer / patch 建模的效率实测（「实践效果」数值来源）
- `data/T30_SIFv规范.md`、`data/T31_验收报告.md`：本轮 `.sifv` / SIV magic 拆分规范与验收
- `data/T32_验收报告.md`：删除三个旧 `.sif` 视频命令、封闭全部等价出口的终验
- `data/T33_验收报告.md`：真实大模型识别 mp4 vs 库读 `.sifv`（科普样片）
- `data/T34_验收报告.md`：录屏 mp4 直接识别 vs 库读 `.sifv`，并记录场景时间标注瑕疵
- `data/T35_识别接口规范.md`：`recognize` API / CLI 契约与验收
- `data/T36_逐帧语义接口规范.md`：逐帧/抽帧语义挂载与按帧查询接口规范与验收
- `data/T37_图操作接口规范.md`：缩放/裁剪/旋转/翻转/语义更新接口、`x_image_ops` 追溯与验收
- `data/T38_历史策略规范.md`：默认 `last` 只留当前画面同步记录、`full`/`none` 切换、体积与同步实测
- `data/T39_多图合成规范.md`：多张 `.sif` 合成一张、不重叠槽位坐标映射、合并规则与实测
- `data/T40_图操作性能与效率报告.md`：库层/CLI 双层实测、三种历史策略体积与速度、复现命令
- `data/T41_查看器图操作规范.md`：浏览器端五种图操作、SHA-256/bbox/历史口径对齐与双层实测
- `data/T42_AI生成图片封装接口规范.md`：任意大模型生成图片→SIF 的模型无关封装、字段口径、CLI 与实测
- `data/T43_对象分类部件字典规范.md`：8 类对象部件字典 + 24 别名、独立软校验、`extensions.x_object_parts` 写入、CLI 与实测
- 其余 `data/T*.md` 为各阶段规范与验收报告；`DELIVERABLES*.sha256` 为对应阶段磁盘实测清单（早期清单含已删除的 Python 文件，属历史记录，保留不删）
