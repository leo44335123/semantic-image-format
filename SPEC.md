# SIF v1 格式规范（Semantic Image Format）

> 规范定稿时间戳：`2026-12-10T03:03:29+08:00`（shell `date -Iseconds` 实取，禁止手算）
> 责任：柯万象（text-forge-agent）｜任务：T3
> 本文所有字节数值取自 `src/sif_core.py` 的真实常量，不自造数字；语义字段直接引用 T2，不另造字段。

---

## 一、已记住的要求（原文，不可改写）

| 要求（原文） | 本轮如何满足 |
|---|---|
| "新增维度一律视为「叠加」要求，不得覆盖或替换用户已确立的基线要求；冲突时先问，不许自行取舍。" | 底图字节原样保留，语义层以 trailer 叠加；新字段只走 T2 的可选字段与 `extensions`，不改写既有字段语义 |
| "所有时间戳必须由 shell `date -Iseconds` 实取，禁止凭记忆手算或硬编码；结论必须绑定文件 mtime 与 SHA256，不得用任务快照代替磁盘实测。" | 文档落款取 shell 实值；demo 的 `recognition_time` 由 `make_demo.shell_now()` 调 shell `date -Iseconds` 取得；交付物 mtime/SHA256 用 shell 实测并列于回传与 sidecar |
| "设计文档数值必须取自真实代码值，不得虚构；测试断言不可删除或修改，哪怕一个字节也不行。" | 本文 magic、长度、字段名逐字对齐 `src/sif_core.py`；`src/selftest.py` 断言一次写定，未删改 |
| "成员禁写云端记忆，只落本地，经主理人中转。" | 本轮不写任何云端记忆；建议条目在回传中交 team-lead 中转 |
| 用户本轮原话："图片识别都是一个个像素读取识别的，做一个新的图片格式，里面自带AI已经识别的数据。大模型拿到图片不用识别就可以认出图片内容" | `.sif` = 标准图片字节 + 内嵌语义层；`prompt` 子命令把语义层转成文本，实现"只读文本不看像素"的演示 |

> 无冲突项，无需向用户确认。

---

## 二、设计目标与边界

- **目标**：标准 PNG/JPEG 底图照常可看；语义层随文件携带；读取端把语义层转成可注入大模型的文本，使"知道图里有什么"不再依赖像素识别。
- **格式路线**：新扩展名 `.sif` + 内嵌语义层（用户已拍板，不替换）。
- **本轮不做**：不调用真实大模型 API；不做 C2PA 签名；不内联分割 mask / embedding / 稠密深度矩阵；不重编码像素。
- **底层实现**：Python 3 标准库（`zlib` / `struct` / `json` / `hashlib` / `argparse` / `subprocess`），不强制依赖 Pillow。

---

## 三、字节布局（逐字对齐 `src/sif_core.py`）

设 `M` = 原始图像字节长度；`len` = 语义 JSON 的 UTF-8 字节数。

| 区间 | 长度（字节） | 内容 | 代码常量 |
|---|---|---|---|
| `[0, M)` | `M` | 标准图像字节，一个字节都不改动 | `image_bytes` |
| `[M, M+8)` | 8 | SIF trailer magic | `MAGIC` / `MAGIC_LEN` |
| `[M+8, M+12)` | 4 | `payload_len`，大端无符号整数 = 语义 JSON 的 UTF-8 字节数 | `LEN_FIELD_LEN` |
| `[M+12, M+12+len)` | `len` | UTF-8 JSON，内容为 T2 schema v1.0.0 语义对象 | `payload` |
| `[M+12+len, M+16+len)` | 4 | 上述 JSON 字节的 CRC32，大端无符号整数（`zlib.crc32`） | `CRC_FIELD_LEN` |

**magic 值（唯一真值）**

- 字节表示：`0x89 'S' 'I' 'F' 0x0D 0x0A 0x1A 0x0A`
- Python 字面量：`MAGIC = b"\x89SIF\r\n\x1a\n"`
- 十六进制连写：`895349460D0A1A0A`

**固定开销**

- `HEADER_OVERHEAD = MAGIC_LEN + LEN_FIELD_LEN = 8 + 4 = 12`
- `TRAILER_OVERHEAD = MAGIC_LEN + LEN_FIELD_LEN + CRC_FIELD_LEN = 8 + 4 + 4 = 16`
- 完整文件长度恒等于 `M + 16 + payload_len`

**底图约束**

- PNG：以 `89 50 4E 47` 开头，以 `IEND` 块结束；JPEG：以 `FF D8` 开头、以 `FF D9` 结束。
- 追加 trailer 不得改动底图任何字节，因此普通看图软件仍按原格式打开，忽略尾部附加字节（V6）。

---

## 四、合法性判定与错误分类

解码器从文件尾反向 `rfind(MAGIC)` 定位 trailer，不逐段扫描图像结构。按以下顺序校验，任一失败即抛错、CLI 退出码非 0：

| 步骤 | 判定 | 失败时异常类 | 用户可见文案前缀 |
|---|---|---|---|
| 1 | 文件尾存在 trailer magic | `NotSIFError` | `非合法 .sif` |
| 2 | trailer 实际长度 ≥ 16 字节 | `CorruptSIFError` | `SIF 已损坏` |
| 3 | `payload_len` 与 trailer 剩余长度吻合 | `CorruptSIFError` | `SIF 已损坏` |
| 4 | 读出的 CRC32 与 `zlib.crc32(payload)` 相等 | `CorruptSIFError` | `SIF 已损坏` |
| 5 | payload 可按 UTF-8 解出 JSON 且顶层为 object | `SchemaError` | `语义 schema 不合规` |
| 6 | `validate_semantic` 无错误（见下节必填字段） | `SchemaError` | `语义 schema 不合规` |

说明：magic 本身被损坏时无法定位 trailer，归入第 1 类「非合法 .sif」；长度/CRC 失败归入第 2 类「已损坏」；能解析但字段不合规归入第 3 类「语义 schema 不合规」。三类互不混淆。

**顶层必填字段（缺一即不合规）**：`schema_version` / `provenance` / `image_ref` / `caption`。
`caption.short` 与 `caption.confidence` 必填；`provenance.models` 非空且每项含 `name` / `version` / `task` / `confidence_threshold`；`image_ref.width` / `height` 为正整数；置信度 `0.0~1.0`；`coords_norm` 为 `[x_min,y_min,x_max,y_max]` 且取值 `0.0~1.0`。

---

## 五、语义层字段引用

- 语义 JSON 的字段定义**完全引用**：`data/T2_语义schema.md`（T2 · 图片「AI 语义层」数据 Schema v1.0.0），本文不复述、不改写、不另造字段。
- `schema_version` 取 `"1.0.0"`；写入端只声明自己完整实现的 `MAJOR`。
- 空分组省略，不放空数组；未知 `x_` 扩展键读取时静默忽略。
- demo 的所有识别字段（类别、bbox、置信度、OCR 文字、颜色、关系、风格）均为**示例/虚构**，通过 `extensions.x_demo_notice.data_status = "示例/虚构"` 显式声明；唯一真值是 `provenance.recognition_time`，由 shell `date -Iseconds` 取得。不得把 demo 数据当真实 AI 识别结果引用。

---

## 六、版本与兼容策略

| 场景 | 策略 |
|---|---|
| 同一 MAJOR（1.x） | 向后兼容：v1.0 读取器安全读取任何 v1.x 文档，忽略新增可选字段 |
| 新增能力 | 一律以可选字段或 `x_` 扩展叠加，不复用/改写既有字段语义（对齐"叠加不覆盖"要求） |
| 未知枚举值 | 读取端回退到 `"unknown"` / `"other"`，不解析失败 |
| 多来源语义合并 | 以 `schema_version` 高者为准；同版本冲突字段保留双方并标注来源，不静默覆盖 |
| 主版本升级 | 提供字段映射迁移说明，旧数据不强制升级 |
| 未签名数据 | 语义层未做密码学签名，可被伪造；脆弱性如实写入第七节，扩展位预留但本版不实现 |

---

## 七、三条硬局限（如实写，不得淡化）

🔴 **1. 主流大模型仍走像素编码，不会自动读内嵌数据。**
把识别结果写进 `.sif` trailer，模型不会自己去读。读取端配套（本项目的 `sif_cli.py prompt` → `build_prompt.py` → 提示词注入）是硬需求，不是可选锦上添花。"大模型拿到图片不用识别"必须靠"语义层 + 解析器"共同达成，格式本身无法自动实现。

🔴 **2. 元数据在社交平台 / IM 流转中普遍被剥离，截图 100% 丢失。**
本格式的价值场景聚焦**原始文件端到端**（同一信任域内传递 `.sif` 原文件）。一旦经过会重编码图片或剥离尾部附加字节的上传链路，语义层可能丢失；截图必然丢失。本版不实现 C2PA 软绑定（水印/感知哈希）兜底。

🔴 **3. 未签名语义可被伪造，本 MVP 不做 C2PA 签名。**
trailer 只有 CRC32 完整性校验，只能发现意外损坏，不能证明语义来源可信；持有文件者可以重算 CRC 并伪造语义。T2 的 `provenance` 只记录"谁声称识别的"，不提供密码学保证。信任敏感场景需后续叠加 C2PA 自定义 assertion + X.509 签名；本版仅在 `extensions` 与本节预留位置，不虚构已实现能力。

---

## 八、读取端配套与免识别演示

```
python src/sif_cli.py prompt --sif demo/sample.sif --question "图里有什么？"
```

该子命令：解码 `.sif` → 取出语义 dict → `build_prompt.py` 纯字符串拼装中文提示词 → 打印到 stdout。把这段文本单独交给人或模型，**不看图片像素**即可回答"图里有什么"。本演示**不调用真实大模型 API**，也不声称做过真实识别；"答对"由提示词内容的机械断言（V5）证明充分性，而非模型实测。

---

## 九、文件校验信息（磁盘实测，非任务快照）

- 规范定稿时间戳：`2026-12-10T03:03:29+08:00`（shell `date -Iseconds` 实取）。
- 本文件自身的 mtime 与 SHA256 写入独立 sidecar `SPEC.md.sha256`，避免"把哈希写进文件本身会改变哈希"的自指问题；写入 sidecar 不改变本文件。
- 全部交付物（含本文件与 sidecar）的 mtime 与 SHA256 在回传中用 shell 对最终磁盘状态实测列出，不以任务快照代替。

---

## 十、子会话台账

本轮未开子会话（主通道直接实现，无降级、无 spawn）。

---

## 十一、叠加：AI 生成意图智能编码（W2 局部迭代）

> 本节为**纯叠加**附录，前三节的核心字段、字节布局与校验规则一字不改。字段定义唯一依据 `data/T5_AI编码扩展规范.md`；实现位于 `src/ai_encoding.py`，命令实现位于 `src/sif_cli.py`。本节所有命令名、路径、版本、字段名均与代码逐字一致。

### 11.1 唯一挂载点与读取路径

| 项 | 逐字取值 |
|---|---|
| 写入路径 | `semantic["extensions"]["x_ai_encoding"]` |
| 读取路径 | `semantic.get("extensions", {}).get("x_ai_encoding")` |
| 扩展块版本 | `version = "1.0.0"`（`extensions.x_ai_encoding.version`，与核心 `schema_version` 独立） |
| 意图身份 | `intent_type = "generation_intent"` |
| 兄弟扩展 | `extensions.x_demo_notice` 原样保留，互不覆盖 |

`validate_semantic` 不遍历 `extensions`，因此该块原样透传，`encode_bytes` / `decode_bytes` 经 CRC32 校验后原样读回；核心 `REQUIRED_TOP_LEVEL` 与 `SCHEMA_VERSION_SUPPORTED` 均未改动。

### 11.2 字段清单（逐字取自代码与 T5）

```
x_ai_encoding
├── version                      必填, "1.0.0"
├── intent_type                  必填, "generation_intent"
├── generation_intent
│   ├── prompt                   必填, 非空字符串
│   ├── negative_prompt          可选
│   ├── seed                     可选, integer >= 0（未记录则省略，禁止用 0 冒充）
│   ├── model { name, version }  必填 object，两个子字段均为非空字符串
│   ├── sampler                  可选
│   ├── steps                    可选, integer > 0
│   ├── cfg_scale                可选, 有限 number >= 0
│   └── generation_time          必填, ISO8601 带时区（shell `date -Iseconds` 实取）
├── decode_profile
│   ├── decode_instruction       必填, 可含 {{占位符}}
│   ├── target_model_prompt      必填
│   └── output_expectation { description, format, language, max_length }
│       ├── description          必填
│       ├── format               可选, markdown|plain_text|json|bullets
│       ├── language             可选, BCP-47
│       └── max_length           可选, integer > 0
├── data_status                  可选, real|example（缺省 real）
└── example_notice               条件必填：data_status=example 时须含"示例/虚构"
```

### 11.3 新增命令

```
python src/sif_cli.py ai_decode --sif demo/sample_ai.sif [--question "这张图当初是怎么生成的？"]
```

该子命令：解码 `.sif` → 取 `extensions.x_ai_encoding` → 由 `ai_encoding.decode_ai_intent_text()` 纯字符串拼装中文文本 → 打印到 stdout。`decode_profile` 三字段**只作文本模板消费**，不发起网络请求、不读取凭据、不调用任何外部模型服务。原文三命令 `encode` / `decode` / `prompt` 的调用形式与输出一字未改。

解码文本依次包含：`【数据声明】示例/虚构`（当 `data_status="example"`）、`一、原始生成意图`（prompt / negative_prompt / seed / model name+version / sampler / steps / cfg_scale / generation_time）、`二、解码指令与输出期望`（decode_instruction / target_model_prompt / output_expectation 各字段）、`三、随图核心语义层摘要`（caption / objects / ocr）。

### 11.4 软降级规则

| 场景 | 行为 |
|---|---|
| 缺 `extensions` | 输出「该图未携带 AI 意图编码」，附核心语义摘要，退出码 0 |
| 缺 `x_ai_encoding` | 同上 |
| 缺 `generation_intent` | 标注「生成意图不完整」，跳过生成参数展示，不猜测默认值，退出码 0 |
| 缺 `decode_profile` | 标注「无内置解码指令」，退化为直接输出 caption + ocr + objects，退出码 0 |
| `version` MAJOR 高于 `1` | 标注版本过高，仅读取共有字段，未知字段忽略，退出码 0 |
| `data_status="example"` | 显式标注「示例/虚构」，不以真实生成记录呈现，退出码 0 |

任何场景都不抛 `SchemaError`、不崩溃、不用 `seed:0` / `steps:30` 等默认值冒充未知。

### 11.5 演示产物与声明

- `src/make_ai_demo.py` 生成 `demo/sample_ai.sif` 与 `demo/semantic_ai.json`；底稿复用 `make_demo.build_demo_semantic()`，兄弟扩展 `x_demo_notice` 原样保留。
- 演示块 `data_status="example"`，`example_notice` 含「示例/虚构」；全部生成参数与解码期望均为结构演示值。
- 唯一真实值 `generation_time` 由 `make_demo.shell_now()` 经 shell `date -Iseconds` 实取，不硬编码。
- 原 `demo/sample.sif` 不被该脚本写入，字节保持不变。
- `demo/ai_decode_输出示例.txt` 为 `ai_decode` 命令的真实 stdout 留存。
