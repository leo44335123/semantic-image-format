# T5 ·「AI 生成意图智能编码」SIF 扩展字段规范 v1.0.0

> 产物：`semantic-image-format/data/T5_AI编码扩展规范.md`
> 责任：顾鉴微（vision-curator-agent）｜ 任务：T1（规范定义）
> 文档时间戳：`2026-12-10T03:38:29+08:00`（shell `date -Iseconds` 实取，仅用于文档落款与示例时间格式示范）
> 唯一挂载点：`extensions.x_ai_encoding`
> 性质：**W2 局部迭代，纯叠加**。不新增、不改写、不重定义任何 SIF v1 核心字段。

---

## 〇、评审对象与基准

| 项 | 内容 |
|---|---|
| 评审对象 | 在既有 SIF v1 语义 schema（T2 v1.0.0）之上，为「AI 生成图片时的生成意图」定义一组扩展字段，供编码端写入、解码端读取 |
| 用户原话（本轮） | "加入 AI智能编码 ，作为图片编码和解码，图片有AI生成使用智能编码写入，读取用智能编码解码出来，你看如何？" |
| 用户拍板（AskUserQuestion 2026-12-10 03:31） | 编码 = **A 生成意图编码**；解码端 = **解码器 + 指令模板，不接真实 API** |
| 设计基准文件 | `data/T2_语义schema.md` 第 34–52 行（命名与类型总则）、第 55–72 行（顶层字段表）、第 240–245 行（extensions 规则）、第 496–508 行（读取端兼容规则） |
| 代码基准文件 | `src/sif_core.py` 第 28–36 行（常量与校验规则）、第 161–260 行（`validate_semantic` 全函数） |
| 写法参考 | `demo/semantic.json` 第 222–228 行 `extensions.x_demo_notice` |
| 本任务边界 | 只定义字段与语义；不改 `sif_core.py`、不改 T2 schema、不改 SPEC.md、不改任何现有文件；解码指令为纯文本模板，不定义任何网络调用 |

**先说现象，再说判断。** `validate_semantic` 全文（第 161–260 行）只校验 `REQUIRED_TOP_LEVEL`、`schema_version`、`provenance`、`image_ref`、`caption`、`objects`、`ocr`、`persons`、`faces`、`visual_style`，**完全没有遍历 `extensions` 的分支**。这意味着扩展块只要挂在 `extensions` 下，现有编码器与读取器一行都不用改就能通过校验——这是本规范选择"纯扩展、零核心改动"的机械依据，不是权宜之计。

---

## 一、已记住的要求（原文，不可改写）

| 要求（原文） | 本轮如何适用 |
|---|---|
| "新增维度一律视为「叠加」要求，不得覆盖或替换用户已确立的基线要求；冲突时先问，不许自行取舍。" | 全部字段只挂在 `extensions.x_ai_encoding` 下；核心字段（schema_version / provenance / image_ref / caption / objects / ocr / persons / faces / visual_style / spatial_relations / depth）一个字节不动；与 `x_demo_notice` 等兄弟扩展并列共存 |
| "所有时间戳必须由 shell `date -Iseconds` 实取，禁止凭记忆手算或硬编码。" | 文档落款与示例 `generation_time` 均取 shell 实值 `2026-12-10T03:38:29+08:00`；并在字段表中规定生产端 `generation_time` 必须由系统时间 API 实取，禁止硬编码 |
| "设计文档数值必须取自真实代码值，不得虚构；示例数据须标注示例/虚构以免冒充真实记录。" | 类型与规则全部对照 `sif_core.py` 真实实现；JSON 示例加 `data_status: "example"` + `example_notice` + 逐字段「示例/虚构」标注清单；唯一真实值为 shell 实取时间戳 |
| "成员禁写云端记忆，只落本地，经主理人中转。" | 本轮不写云端记忆；规范仅落本地 T5 文件，结论由主理人中转 |
| 用户本轮原话（见"评审对象与基准"） | 编码侧记录"AI 生成时的输入"，解码侧提供"指令模板 + 输出期望"，构成写入/读取闭环 |
| 用户已拍板：编码=A 生成意图编码；解码端=解码器+指令模板，不接真实 API | `decode_profile` 三个字段全部定义为纯文本模板；明确禁止写入 API endpoint / 密钥 / 触发真实网络调用 |

> 无冲突项，无需向用户确认。若后续有人要求把任何生成字段提升到核心层，须先向用户确认，本规范不自行取舍。

---

## 二、字段总览表

### 2.1 挂载结构（唯一路径）

```
<semantic object>                          ← T2 v1.0.0 顶层，不变
└── extensions                             ← T2 §10 已定义，可选 object，不变
    ├── x_demo_notice                      ← 兄弟扩展，互不影响
    └── x_ai_encoding                      ← 本规范新增的唯一挂载点
        ├── version                        ← 扩展块自身版本（不是 schema_version）
        ├── intent_type                    ← 机器可读身份声明
        ├── generation_intent              ← 【编码侧】生成时的输入参数
        │   ├── prompt
        │   ├── negative_prompt
        │   ├── seed
        │   ├── model { name, version }
        │   ├── sampler
        │   ├── steps
        │   ├── cfg_scale
        │   └── generation_time
        ├── decode_profile                 ← 【解码侧】解码器 + 指令模板
        │   ├── decode_instruction
        │   ├── target_model_prompt
        │   └── output_expectation { description, format, language, max_length }
        ├── data_status                    ← 真实记录 / 示例演示标记
        └── example_notice                 ← 示例时的「示例/虚构」声明
```

### 2.2 块级字段 `extensions.x_ai_encoding`

| 字段名 | 类型 | 必填 | 取值域 / 说明 |
|---|---|---|---|
| `version` | `string` | 必填 | 本扩展块版本，`MAJOR.MINOR.PATCH`，初始值 `"1.0.0"`。**与核心 `schema_version` 相互独立**，核心版本继续固定 `"1.0.0"` |
| `intent_type` | `enum<"generation_intent">` | 必填 | 封闭枚举，恒为 `"generation_intent"`。机器可读地声明"本块记录的是生成意图，不是识别结果" |
| `generation_intent` | `object` | 必填 | 编码侧：AI 生成图片时的**输入参数**；见 2.3 |
| `decode_profile` | `object` | 必填 | 解码侧：解码器指令 + 目标模型提示 + 输出期望；见 2.4 |
| `data_status` | `enum<"real"\|"example">` | 可选 | `"real"` = 真实生成记录；`"example"` = 示例/虚构演示。缺省视为 `"real"` |
| `example_notice` | `string` | 条件必填 | 当 `data_status = "example"` 时必填，内容须含"示例/虚构"字样并声明不代表真实生成记录 |

### 2.3 编码侧 `generation_intent`

> 来源：用户拍板的编码 = A 生成意图编码。记录的是"生成这张图时喂给生成器的是什么"，不是"这张图里有什么"。

| 字段名 | 类型 | 必填 | 取值域 / 说明 |
|---|---|---|---|
| `prompt` | `string` | 必填 | 正向提示词，非空；建议 ≤ 2000 字符（软约束，不作硬校验）。无提示词不得写 `""`，应省略整个块 |
| `negative_prompt` | `string` | 可选 | 反向提示词，非空；无反向提示时**省略字段或填 `null`**，禁止用 `""` 冒充（对齐 T2 §2 空值语义） |
| `seed` | `integer` | 可选 | 随机种子，`≥ 0`；未固定 / 未记录时省略字段或填 `null`，**禁止用 `0` 冒充真实种子** |
| `model` | `object` | 必填 | 生成模型溯源，结构见 2.3.1。**注意**：这是生成模型，不是 `provenance.models[]` 里的识别模型 |
| `sampler` | `string` | 可选 | 采样器名，非空开放取值，如 `"DPM++ 2M Karras"` / `"euler"`；不可用填 `"unknown"` |
| `steps` | `integer` | 可选 | 采样步数，`> 0`，常见 1~150；未记录时省略或 `null` |
| `cfg_scale` | `number` | 可选 | 提示词引导系数，**有限** number，`≥ 0`，常见 1~30；不得为 `NaN` / `Infinity`（对齐 `sif_core.py` 第 66–71 行 `_is_number` 的有限性要求） |
| `generation_time` | `string` | 必填 | 生成完成时间，ISO 8601 / RFC 3339 **带时区**，必须含 `T` 与 `+HH:MM`（或 `Z`），如 `2026-12-10T03:38:29+08:00`。必须由生成端系统时间 API 实取，禁止硬编码（对齐 T2 §12.2.4） |

#### 2.3.1 `model`（生成模型）

| 字段名 | 类型 | 必填 | 取值域 / 说明 |
|---|---|---|---|
| `model.name` | `string` | 必填 | 生成模型名，非空，如 `"Stable Diffusion XL"`；不可用填 `"unknown"` |
| `model.version` | `string` | 必填 | 权重 / 版本号，非空，如 `"1.0"` / `"base-1.0.3"`；不可用填 `"unknown"`（对齐 T2 §3.1 `models[].version` 的处理方式） |

### 2.4 解码侧 `decode_profile`

> 来源：用户拍板"解码端 = 解码器 + 指令模板，不接真实 API"。以下三字段**全部是纯文本模板**，不得写入 API endpoint、密钥、回调地址，也不得触发真实网络调用。

| 字段名 | 类型 | 必填 | 取值域 / 说明 |
|---|---|---|---|
| `decode_instruction` | `string` | 必填 | 给解码器/读取端的动作指令，非空。可含 `{{占位符}}` 模板变量（如 `{{caption.short}}`）；须自包含，不依赖外部接口 |
| `target_model_prompt` | `string` | 必填 | 喂给目标模型（大模型）的提示词模板，非空；说明如何把语义层内容还原为文字/结构化输出 |
| `output_expectation` | `object` | 必填 | 输出期望，结构见 2.4.1；把"解出来应该长什么样"变成可校验的字段 |

#### 2.4.1 `output_expectation`

| 字段名 | 类型 | 必填 | 取值域 / 说明 |
|---|---|---|---|
| `output_expectation.description` | `string` | 必填 | 输出期望的自然语言描述，非空，如"输出一段 200 字以内的中文场景说明" |
| `output_expectation.format` | `enum<"markdown"\|"plain_text"\|"json"\|"bullets">` | 可选 | 期望输出格式，封闭枚举；未知意图用 `"plain_text"`，不得自造枚举值 |
| `output_expectation.language` | `string` | 可选 | 期望输出语言，BCP-47 标签，如 `"zh-CN"` / `"en"`（对齐 T2 §2 语言规则） |
| `output_expectation.max_length` | `integer` | 可选 | 期望输出长度上限，`> 0`，单位由 `description` 说明（字符/词/条）；未约束时省略 |

---

## 三、完整 JSON 示例

### 3.1 挂载位置示意（结构树，非可直接解析对象）

```json
{
  "schema_version": "1.0.0",
  "provenance": { "/* 核心字段，原样保留 */": null },
  "image_ref": { "/* 核心字段，原样保留 */": null },
  "caption": { "/* 核心字段，原样保留 */": null },
  "extensions": {
    "x_demo_notice": { "data_status": "示例/虚构" },
    "x_ai_encoding": { "/* 见 3.2 完整对象 */": null }
  }
}
```

> 上述仅为"挂在哪里"的示意（核心字段值以 `null` 占位，不可当真实对象使用）。本章唯一的可解析示例是 3.2。

### 3.2 `extensions.x_ai_encoding` 完整示例对象

> **⚠️ 数据声明（务必先读）**：以下 JSON 中 `generation_intent.*` 与 `decode_profile.*` 的**每一个参数值均为「示例 / 虚构」**，仅用于演示字段结构与类型，**不代表任何真实图片的生成记录或真实提示词**，不得被当作真实数据引用。块内 `data_status: "example"` 与 `example_notice` 是这一声明的在带标注。
> **唯一真实值**：`generation_time = "2026-12-10T03:38:29+08:00"`，由 shell `date -Iseconds` 实取，仅作 ISO 8601 带时区格式示范（沿用 T2 第 250 行同一处理方式），不代表真实生成时刻。

```json
{
  "version": "1.0.0",
  "intent_type": "generation_intent",
  "generation_intent": {
    "prompt": "示例/虚构：一只橘猫坐在窗边，午后的光斜照进来，胶片质感，浅景深",
    "negative_prompt": "示例/虚构：模糊，畸形，多余肢体，水印",
    "seed": 123456789,
    "model": {
      "name": "示例/虚构-Stable Diffusion XL",
      "version": "示例/虚构-1.0.3"
    },
    "sampler": "示例/虚构-DPM++ 2M Karras",
    "steps": 30,
    "cfg_scale": 7.5,
    "generation_time": "2026-12-10T03:38:29+08:00"
  },
  "decode_profile": {
    "decode_instruction": "示例/虚构：读取本图语义层的 caption.short 与 objects[].category，按顺序拼接为一句中文描述；不得调用任何外部 API。",
    "target_model_prompt": "示例/虚构：你是一名图片描述助手。根据提供的语义层字段，输出一段连贯的中文场景说明，不要编造字段中不存在的细节。输入：{{caption.short}}；{{objects}}",
    "output_expectation": {
      "description": "示例/虚构：输出一段 200 字以内的中文场景说明，不添加未标注内容",
      "format": "plain_text",
      "language": "zh-CN",
      "max_length": 200
    }
  },
  "data_status": "example",
  "example_notice": "示例/虚构：本块全部生成参数与解码期望均为结构演示值，不代表任何真实 AI 生成记录。"
}
```

### 3.3 示例值标注清单（逐字段「示例/虚构」）

| 字段路径 | 示例值 | 标注 |
|---|---|---|
| `version` | `"1.0.0"` | 规范版本号（非生成参数，规范定义值） |
| `intent_type` | `"generation_intent"` | 规范枚举值（非生成参数，规范定义值） |
| `generation_intent.prompt` | 橘猫窗边提示词 | **示例/虚构** |
| `generation_intent.negative_prompt` | 模糊/畸形/水印 | **示例/虚构** |
| `generation_intent.seed` | `123456789` | **示例/虚构** |
| `generation_intent.model.name` | `示例/虚构-Stable Diffusion XL` | **示例/虚构** |
| `generation_intent.model.version` | `示例/虚构-1.0.3` | **示例/虚构** |
| `generation_intent.sampler` | `示例/虚构-DPM++ 2M Karras` | **示例/虚构** |
| `generation_intent.steps` | `30` | **示例/虚构** |
| `generation_intent.cfg_scale` | `7.5` | **示例/虚构** |
| `generation_intent.generation_time` | `2026-12-10T03:38:29+08:00` | **真实值**：shell `date -Iseconds` 实取，仅作格式示范，非真实生成时刻 |
| `decode_profile.decode_instruction` | 拼接描述指令 | **示例/虚构** |
| `decode_profile.target_model_prompt` | 描述助手提示词 | **示例/虚构** |
| `decode_profile.output_expectation.description` | 200 字中文说明 | **示例/虚构** |
| `decode_profile.output_expectation.format` | `"plain_text"` | 规范枚举值（非生成参数） |
| `decode_profile.output_expectation.language` | `"zh-CN"` | 规范枚举值（非生成参数） |
| `decode_profile.output_expectation.max_length` | `200` | **示例/虚构** |
| `data_status` / `example_notice` | `"example"` / 声明文本 | 规范标注字段，明示全块为示例 |

---

## 四、兼容与降级规则（V5）

### 4.1 版本策略

- 扩展块版本字段为 `extensions.x_ai_encoding.version`，**不是**核心 `schema_version`。核心版本保持 `"1.0.0"` 不变。
- 版本语义沿用 T2 §12.1：`MAJOR`+1 = 破坏性变更（删字段 / 改字段名 / 改类型 / 收窄必填）；`MINOR`+1 = 叠加可选字段或枚举值；`PATCH`+1 = 不改变解析行为的描述修正。
- 本规范初始版本 `"1.0.0"`。叠加字段一律走 `MINOR`，不得改动既有字段含义。

### 4.2 旧读取器（不认识 `x_ai_encoding`）

| 场景 | 行为 |
|---|---|
| `validate_semantic` 校验 | 无影响。该函数（第 161–260 行）不遍历 `extensions`，扩展块原样透传，校验结果不变 |
| 读取语义层 | 按 T2 §12.3.1 静默忽略未知 `x_` 键，不报错、不丢弃整份语义层 |
| 编码-解码往返 | `encode_bytes` / `decode_bytes` 对 `extensions` 不做增删改，扩展块随 JSON payload 原样保留并经 CRC32 校验 |
| 结论 | **旧读取器无需任何改动**，符合"同一 MAJOR 内向后兼容"承诺 |

### 4.3 新读取器遇到缺块（降级行为）

| 缺失情况 | 降级动作 |
|---|---|
| `extensions` 不存在 | 视为"本图无 AI 生成意图元数据"，**不得报错**；按 T2 核心字段正常工作 |
| `extensions.x_ai_encoding` 不存在 | 同上；不得因缺块拒绝整份语义层 |
| 存在块但缺 `generation_intent` | 标记为"生成意图不完整"，跳过编码侧展示，不回退到猜测 |
| 存在块但缺 `decode_profile` | 标记为"无内置解码指令"，解码器退化为**直接输出核心 `caption` + `ocr` + `objects`**，不调用任何 API |
| `version` 的 MAJOR 高于读取器支持版本 | 尝试读取共有字段；无法识别的字段按未知字段忽略，不解析失败 |
| `data_status = "example"` | 读取端必须在展示时显式标注"示例/虚构"，禁止以真实生成记录呈现 |

> 降级红线：任何缺块场景都**不得**用默认值（如 `seed: 0`、`steps: 30`）伪造生成参数。缺失就是缺失，与 T2 §2「禁止用 `0` / `""` / `[]` 冒充未识别」同源。

---

## 五、与核心字段的边界说明（V2 + V6）

### 5.1 核心字段零改动

| 核心字段 | 本规范是否触碰 | 说明 |
|---|---|---|
| `schema_version` | ❌ 不触碰 | 继续 `"1.0.0"`；扩展版本另放 `x_ai_encoding.version` |
| `provenance` | ❌ 不触碰 | 识别模型的溯源仍在核心层 |
| `image_ref` | ❌ 不触碰 | 尺寸/校验仍在核心层 |
| `caption` / `objects` / `ocr` | ❌ 不触碰 | 识别结果仍在核心层 |
| `persons` / `faces` / `visual_style` / `spatial_relations` / `depth` | ❌ 不触碰 | 识别维度仍在核心层 |
| `extensions` | ✅ 仅在此对象下新增一个 `x_` 键 | 符合 T2 §10「键须 `x_` 前缀」「核心字段不得放 extensions」 |

### 5.2 "生成意图" ≠ "识别结果"（V6 身份声明）

| 对比项 | `extensions.x_ai_encoding.generation_intent` | 核心 `caption` / `objects` / `ocr` / `provenance` |
|---|---|---|
| 记录的是什么 | **AI 生成时的输入**（提示词、种子、采样参数、生成模型、生成时刻） | **事后识别的结果**（图里有什么、写了什么、谁识别的） |
| 产生时机 | 生成图片**之前/之中**，由生成器写入 | 生成图片**之后**，由识别管线写入 |
| 数据来源 | 生成工具的参数记录 | 识别模型的输出 |
| 可信度性质 | 作者自述的意图，未必等于画面实际内容 | 模型对画面内容的判断，带置信度 |
| 语义关系 | **互补**：意图解释"为什么画成这样"，识别结果说明"实际画成了什么" | **互补**：二者可同时存在、可不一致，不一致时各自独立保留 |
| 机器可读判据 | `intent_type = "generation_intent"` | 核心字段路径，无此标记 |

**规矩**：不得用 `generation_intent.prompt` 覆盖 `caption.short`；不得用 `generation_intent.model` 冒充 `provenance.models[]`。二者同名概念（model）分属两个命名空间，含义不同，读取端必须按路径区分。一旦有人试图拿生成提示词当识别描述，就是越界——这不是风格偏好，是语义纪律。

### 5.3 同名易混字段对照

| 字段 | 所在路径 | 含义 |
|---|---|---|
| `model.name` | `x_ai_encoding.generation_intent.model.name` | 生成这张图用的模型 |
| `models[].name` | `provenance.models[].name` | 识别这张图用的模型 |
| `generation_time` | `x_ai_encoding.generation_intent.generation_time` | 生成完成时刻 |
| `recognition_time` | `provenance.recognition_time` | 识别完成时刻 |

---

## 六、设计取舍（先现象，后判断）

| # | 现象 | 判断 / 取舍 |
|---|---|---|
| 1 | 用户要"AI 生成用智能编码写入、读取用智能编码解码"，但 SIF v1 核心字段已经定稿且被 `validate_semantic` 强校验 | 只走 `extensions.x_ai_encoding`，不改核心、不改校验函数。叠加优于重构，一致性比"更完整"重要 |
| 2 | 解码端被拍板为"解码器 + 指令模板，不接真实 API" | `decode_profile` 三字段全部定义为纯文本模板，明令禁止 endpoint/密钥/网络调用；用 `output_expectation` 把"解出来应该是什么"变成可校验字段，而不是空泛的"智能解码" |
| 3 | 生成模型与识别模型都叫 `model`，识别时间也叫 `time` | 不复用核心字段，不抢名字；用完整路径 + `intent_type` 判别，并在 §5.3 列出易混对照。名字像不是问题，路径混用才是 |
| 4 | 用户要求"示例数据须标注示例/虚构"，同时要求"时间戳必须 shell 实取" | 沿用 T2 第 250 行处理方式：示例全块标 `data_status: "example"` + `example_notice` + 逐字段标注清单；仅 `generation_time` 用 shell 实值作格式示范并单独说明。两条要求都满足，不二选一 |
| 5 | 向后兼容依赖"读取器忽略未知字段" | 已核对 `sif_core.py` 第 161–260 行无 `extensions` 分支，扩展块原样透传；再写明缺块降级动作，形成双向保证 |
| 6 | `seed` 常见随机值用 `-1` 或 `0` 表示，但 T2 §2 禁止用 `0` 冒充未知 | 本规范定义 `seed ≥ 0` 且"未记录则省略或 null"，从源头杜绝伪值；宁可少一个字段，不可多一个假数据 |
| 7 | 采样器名、提示词没有封闭枚举 | `prompt` / `sampler` 用开放 string 而非枚举，`output_expectation.format` 等可枚举项才用封闭枚举；开放字段给软约束，封闭字段给硬域，不强行统一 |

---

## 七、V1–V6 逐条自检对照

| 验收项 | 要求 | 本规范落点 | 结论 |
|---|---|---|---|
| V1 | `generation_intent` 含 prompt / negative_prompt / seed / model(name/version) / sampler / steps / cfg_scale / generation_time | §2.3 + §2.3.1 全部 9 项逐项给类型/必填/取值域 | ✅ 通过 |
| V1 | `decode_profile` 含解码指令 / 目标模型提示 / 输出期望 | §2.4 `decode_instruction` / `target_model_prompt` / `output_expectation`（+§2.4.1 四项） | ✅ 通过 |
| V2 | 整块挂 `extensions.x_ai_encoding`，x_ 前缀，不改核心字段 | §2.1 唯一挂载点；§5.1 逐核心字段声明"不触碰"；符合 T2 §10 | ✅ 通过 |
| V3 | 字段表逐项类型/必填/取值域，snake_case，时间 ISO8601 带时区 | §2.2–§2.4.1 全部字段表；`generation_time` 明确 ISO8601+时区 | ✅ 通过 |
| V4 | 完整 JSON 示例，所有生成参数标示例/虚构 | §3.2 完整对象 + `data_status`/`example_notice` + §3.3 逐字段标注清单 | ✅ 通过 |
| V5 | 旧读取器忽略、新读取器缺块降级、版本用 `x_ai_encoding.version` | §4.1 版本；§4.2 旧读取器（含 `validate_semantic` 实证）；§4.3 缺块降级表 | ✅ 通过 |
| V6 | 声明记录"生成意图"非"识别结果"，与 caption/objects 互补不混淆 | §2.2 `intent_type` 机器可读 + §5.2 身份声明对照表 + §5.3 易混字段 | ✅ 通过 |

**总评：六项验收判据全部满足，本规范可直接交付 T2 实现。**

---

## 八、给实现者（T2 / text-forge-agent）的交接项

1. **写入路径**：`semantic["extensions"]["x_ai_encoding"]`，键名严格为 `x_ai_encoding`（`x_` 前缀）。兄弟扩展 `x_demo_notice` 原样保留，不得删除或合并。
2. **读取路径**：`semantic.get("extensions", {}).get("x_ai_encoding")`，取不到走 §4.3 降级，**不得抛 SchemaError**。
3. **不改核心**：不得在 `sif_core.py` 中新增/修改 `REQUIRED_TOP_LEVEL`、`SCHEMA_VERSION_SUPPORTED`、`validate_semantic` 的任何分支；本规范不需要改核心校验。
4. **不校验扩展必填**：`validate_semantic` 保持忽略 `extensions`；`generation_intent` / `decode_profile` 的必填性由读取端按 §4.3 做软降级，不进核心硬校验。
5. **字段清单（确切名）**：`version` / `intent_type` / `generation_intent{prompt,negative_prompt,seed,model{name,version},sampler,steps,cfg_scale,generation_time}` / `decode_profile{decode_instruction,target_model_prompt,output_expectation{description,format,language,max_length}}` / `data_status` / `example_notice`。
6. **时间来源**：`generation_time` 必须由系统时间 API 实取带时区值；测试示例可沿用 `2026-12-10T03:38:29+08:00`，但须带 `data_status: "example"`。
7. **解码器行为**：`decode_profile` 三字段只作为文本模板消费；不得实现任何 HTTP 请求、API key 读取或外部模型调用（用户已拍板"不接真实 API"）。
8. **示例标注**：任何示例数据一律 `data_status: "example"` + `example_notice` 含"示例/虚构"，禁止以真实生成记录呈现。

---

---

## 附：场景替换修订说明（2026-12-10 05:05 +08:00，shell 实取）

上方 §3.2 的示例 JSON 为 T2 完成时的历史定稿，原样保留（含旧场景"橘猫坐窗边"提示词与当时的 `generation_time` 示例）。本轮按主理人要求把演示场景整体换为陶瓷杯，**字段结构、类型、标注纪律、解码器行为一字未改**，仅当前 demo 的示例提示词更新为：

```
"prompt": "示例/虚构：一只白色陶瓷杯放在木桌上，杯碟相衬，杯口升起热气，暖光胶片质感，浅景深"
```

该值位于 `demo/semantic_ai.json` 的 `extensions.x_ai_encoding.generation_intent.prompt`，仍带 `data_status="example"` 与"示例/虚构"前缀；`generation_time` 仍由 `make_demo.shell_now()` 经 shell `date -Iseconds` 实取（本次实取 `2026-12-10T05:05:52+08:00`）。旧示例提示词不外联、不被当作真实生成记录。

*（文档完 · T1 产出 · 时间戳 `2026-12-10T03:38:29+08:00` 由 `date -Iseconds` 实取；附场景替换修订说明）*
