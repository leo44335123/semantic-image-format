# T42 规范：任意大模型生成图片 → SIF 封装接口

> 时间戳：`2026-12-11T01:20:03+08:00`（shell `date -Iseconds` 实取）
> 定位：**模型无关（model-agnostic）封装层**。库不生成图片、不接任何生图 API、不枚举任何大模型；调用方把任意来源（本地生成 / base64 / 网络响应落盘）的图片字节 + 生成意图交给库，库只构造 schema v1.0.0 语义并封装成 `.sif`。
> 用户口径：「做一个所有大模型生成图片保存成 sif 的接口」+ 拍板「封装接口（推荐）」。
> 对齐历史决策：D01/D06（零依赖、不接 API）、D04（生成意图编码）、D05（挂 `extensions.x_*`、核心校验零改、软降级、禁假值）、B05（客观元数据实测、识别语义不臆造）。字段口径逐字对齐 T5 `x_ai_encoding`。

## 一、需求 ↔ 实现 ↔ 验收（逐项对照）

| # | 需求 | 实现 | 验收证据 |
|---|---|---|---|
| R1 | 所有大模型通用，不绑定具体厂商 | `AiGenerationOptions.model_name/model_version` 为开放字符串；不做任何模型枚举、不内置 endpoint | `full_optional_fields_written_when_given` 写入 `AnyVendorGen/2.0` 与 `Flux.1-dev/fp8` 两种无关模型均 PASS |
| R2 | 生成图片字节原样保存 | `encode_ai_generated_bytes` 直接把 `image_bytes` 透传给 `encode_bytes`，底图零改动 | `real_record_roundtrip_schema_ok`：`decode_bytes` 取回的 image 与输入 `==`；CLI 实测底图 369 B 不变 |
| R3 | 生成意图随图写入 | `generation_intent` = prompt / negative_prompt / seed / model{name,version} / sampler / steps / cfg_scale / generation_time | `full_optional_fields_written_when_given` 8 字段全命中 |
| R4 | 可选字段不造假值 | 可选字段为 `Option`，`None` 即真正不写；seed/steps/cfg 非法值拒绝 | `optional_fields_truly_absent_not_placeholder` + `rejects_fake_or_missing_values`（12 个非法 case）PASS |
| R5 | 示例记录强制标注 | `data_status=example` 时写 `example_notice`（含「示例/虚构」）；`real` 时该字段为 `null` | `example_status_forces_notice` / `real_status_has_null_notice` PASS |
| R6 | 客观元数据实测 | `image_dimensions`（尺寸/格式）+ `sha256_hex`（SHA-256）从图片字节实测 | `image_ref_is_measured_not_faked`：64×64/png/sha `622cbd8d…` 与 `sha256sum demo/base.png` 一致 |
| R7 | 不臆造视觉识别 | caption.short 取自调用方 prompt，detailed 明写「由提示词派生、未做视觉识别」；objects/ocr/persons/faces 一律不写 | `caption_derived_from_prompt_not_vision` PASS |
| R8 | 解码指令纯文本 | `decode_profile` = decode_instruction / target_model_prompt / output_expectation，全为文本模板，无 endpoint/key/callback | `decode_profile_is_pure_text_no_api`：payload 全文无 `http(s)://`/`api_key`/`endpoint`/`callback` |
| R9 | 同步信息随画面 | 写一条 `x_image_ops`（`op=ai_generate`）含 `synced_image_ref`，逐字段等于 `image_ref`（沿用 T38 `last`） | `history_record_is_single_synced_snapshot`：4 字段 `dumps` 逐字节相等 |
| R10 | 覆盖 API 常见返回形态 | CLI `sif ai-gen` 支持 `--image`（文件）与 `--image-base64`（零依赖 base64 解码）二选一 | CLI 实测两路均成功；base64 输入来自 `base64 -w0 demo/base.png` |
| R11 | 时间实取不硬编码 | 库收 `generation_time` 参数（必须含 `T`）；CLI 缺省走 shell `date -Iseconds`，也可显式传 | CLI 默认实测 `time=2026-12-11T01:19:37+08:00`（实取）；显式传 `01:18:00` 生效 |
| R12 | 核心校验零改、断言零改 | 只新增函数/命令/测试；`validate_semantic`、`compat.rs`、lib 测试块、`cmd_selftest` 全不碰 | 全量 `cargo test` 57/57；三处哈希与 T38 基线逐字节相等；selftest 8 行 PASS |

## 二、接口契约（库）

```rust
pub struct AiGenerationOptions<'a> {
    pub image_bytes: &'a [u8],      // 已生成的图片字节（必填，须可解析 PNG/JPEG/GIF/WebP 头）
    pub prompt: &'a str,             // 正向提示词，必填非空
    pub negative_prompt: Option<&'a str>, // 可选，None=不写（禁止空串）
    pub seed: Option<i64>,           // 可选，>=0，None=不写（禁止 0 冒充）
    pub model_name: &'a str,         // 开放模型名，非空；不可用填 "unknown"
    pub model_version: &'a str,      // 开放版本号，非空；不可用填 "unknown"
    pub sampler: Option<&'a str>,    // 可选，非空
    pub steps: Option<i64>,          // 可选，>0
    pub cfg_scale: Option<f64>,      // 可选，有限且 >=0
    pub generation_time: &'a str,    // ISO8601 带时区（含 T），调用方实取
    pub data_status: &'a str,        // "real" | "example"
    pub source_uri: Option<&'a str>, // 可选，写 image_ref.uri
}

pub fn encode_ai_generated_bytes(options: &AiGenerationOptions) -> Result<Vec<u8>, SifError>;
```

**拒绝项（SifError::Schema）**：空 prompt / 空模型名或版本 / `generation_time` 不含 `T` / 非法 `data_status` / 负 seed / steps<=0 / cfg 非有限或负数 / 空 negative_prompt 或 sampler / 非图片字节（后者经 `image_dimensions` 抛错）。

**字段挂载**（唯一扩展点 `extensions.x_ai_encoding`，对齐 T5 §2.2）：

```
x_ai_encoding
├── version = "1.0.0"
├── intent_type = "generation_intent"
├── generation_intent = { prompt, negative_prompt?, seed?, model{name,version}, sampler?, steps?, cfg_scale?, generation_time }
├── decode_profile = { decode_instruction, target_model_prompt, output_expectation{description,format,language,max_length} }
├── data_status = "real" | "example"
└── example_notice = "示例/虚构…" | null
```

## 三、CLI 契约

```bash
sif ai-gen \
  --image <图片> | --image-base64 <base64>   # 二选一，--image 优先（覆盖 API 返回形态）
  --prompt <提示词> --model <名字> --model-version <版本> --output <输出.sif> \
  [--negative-prompt <文本>] [--seed <整数>] [--sampler <名>] [--steps <整数>] \
  [--cfg-scale <数>] [--data-status real|example] [--source-uri <标识>] \
  [--generation-time <ISO8601>]              # 缺省 shell date -Iseconds 实取
```

## 四、实测数据（本机 release/debug 真跑）

| 项 | 实测值 |
|---|---|
| 库层测试 | `cargo test --all-targets` **57/57 PASS**（新增 ai_generation 12 项） |
| 既有断言哈希 | `compat.rs` `037e7da4…0b93`、`lib_test_block` `a3a4230a…7a`、`cmd_selftest` `2db530c3…bd` 与 T38 逐字节相等 |
| selftest | 8 行全 PASS |
| CLI 本地图 real | image 369 B / payload 1,880 B / total 2,265 B / CRC32 `945172f6` / 时间实取 `01:19:37+08:00` |
| CLI base64 example | image 369 B / payload 1,889 B / total 2,274 B / CRC32 `5bf782e5` / 显式时间 `01:18:00+08:00` |
| 产物 SHA256 | `flux_real.sif` `6f173587…ac7`；`b64_example.sif` `c82d6057…842`（`sha256sum` 实取） |
| 底图 sha256 | `622cbd8d…708e`（与 `demo/base.png` 一致，实测非伪造） |

复现：

```bash
cd semantic-image-format
cargo test --manifest-path rust/sif-core/Cargo.toml --all-targets
SIF=rust/sif-core/target/debug/sif.exe
"$SIF" ai-gen --image demo/base.png --prompt "机械齿轮徽章，铜色" \
  --model "Flux.1-dev" --model-version "fp8" --seed 42 --steps 20 \
  --cfg-scale 3.5 --sampler "euler" --data-status real \
  --source-uri "demo/base.png" --output demo/_ai_gen/flux_real.sif
B64=$(base64 -w0 demo/base.png)
"$SIF" ai-gen --image-base64 "$B64" --prompt "示例：一只杯子" \
  --model "AnyVendorGen" --model-version "2.0" --data-status example \
  --generation-time "2026-12-11T01:18:00+08:00" --output demo/_ai_gen/b64_example.sif
```

## 五、诚实边界

1. **库不生成图片、不识别图片**："AI 生成"发生在本接口之外；库只封装已生成的字节。caption 来自调用方 prompt，不是视觉识别结果，detailed 已明写此点。
2. **不接真实 API、不含 endpoint/key**：decode_profile 是纯文本指令模板；本接口不会触发任何网络调用。
3. **generation_time 由调用方负责**：库只校验含 `T` 的格式，不验证是否真实时刻；CLI 缺省用 shell 实取，可被 `--generation-time` 覆盖，请勿伪造。
4. **example 不等于 real**：`data_status=example` 的记录带 `example_notice`，仅演示结构；真实记录须由生成端如实填 `real`。
5. **payload 更小是因不臆造识别字段**：本接口 payload 约 1,880 B vs 旧 sample 3,498 B（含 objects/ocr），差异来自不写视觉识别结果，不是压缩算法提升。
6. **base64 走命令行参数**：超大模型响应可能触及系统参数长度上限，此时先把 base64 落盘再自行解码为图片，用 `--image` 传入。

## 六、Git 与归档

- 提交：`132bb10 feat: model-agnostic AI-generated image to SIF wrapper (T42)`，已推 GitHub main（本地/远端 `ls-remote` 一致）
- 仓库：`github.com/leo44335123/semantic-image-format`
- 云端资料库归档：T42 本文档
