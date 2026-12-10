# T2 · 图片「AI 语义层」数据 Schema v1.0.0

> 产物：`semantic-image-format/data/T2_语义schema.md`
> 责任：顾鉴微（vision-curator-agent）｜ 任务：T2
> 文档时间戳：`2026-12-10T02:56:37+08:00`（shell `date -Iseconds` 实取，仅用于文档落款与示例格式示范）

---

## 〇、评审对象与基准

| 项 | 内容 |
|---|---|
| 评审对象 | 为新图片格式定义的「AI 语义层」（Semantic Layer）数据 schema —— 随图存储、供大模型免像素识别直接读取的结构化内容 |
| 设计基准 | 用户原话："图片识别都是一个个像素读取识别的，做一个新的图片格式，里面自带AI已经识别的数据。大模型拿到图片不用识别就可以认出图片内容" |
| 本任务边界 | 只定义**语义数据内容字段**；容器/封装格式与编解码由 T1、T3 负责，本文不涉及字节布局 |
| 类型记法 | `string` / `number` / `integer` / `boolean` / `array<T>` / `object` / `null` / `enum<A\|B>` |
| 必填级别 | **必填** = 任何合规语义层都必须有；**可选** = 按识别结果缺省；**条件必填** = 某分组出现时其内部必填 |

---

## 一、已记住的要求（原文，不可改写）

| 要求（原文） | 本轮如何适用 |
|---|---|
| "新增维度一律视为「叠加」要求，不得覆盖或替换用户已确立的基线要求；冲突时先问，不许自行取舍。" | 六大维度与溯源要求全部**叠加**实现，无替换；预留 `extensions` 供后续叠加而不破坏基线 |
| "所有时间戳必须由 shell `date -Iseconds` 实取，禁止凭记忆手算或硬编码。" | 文档落款与示例时间戳均取 `date -Iseconds` 实值 `2026-12-10T02:56:37+08:00` |
| "设计文档数值必须取自真实代码值，不得虚构。"（本任务无代码；示例数据须标注为"示例/虚构"以免冒充真实识别结果） | JSON 示例顶部加显式声明：所有识别结果为**示例/虚构值**，仅演示结构与类型 |
| 用户本轮原话（见"设计基准"） | 语义层的设计目标是"免像素识别、直接读出内容"，据此确定 caption 为必填核心、各检测维度为可选叠加 |

> 无冲突项，无需向用户确认。

---

## 二、命名与类型总则（统一约定）

这是整个 schema 的"语法"，所有字段无一例外遵守。不一致的地方，以本节为准。

| 规则 | 约定 | 反例（禁止） |
|---|---|---|
| 字段命名 | 一律 `snake_case`：小写字母 + 数字 + 下划线 | `bboxColor`、`bbox-color`、`BBox` |
| 数组命名 | 用复数名词：`objects` / `texts` / `faces` / `relations` | `objectList`、`face_arr` |
| 布尔命名 | `is_` / `has_` 前缀：`is_crowd` / `has_face` | `crowd`、`visible` |
| 时间字段 | 以 `_at` 或 `_time` 结尾，值用 ISO 8601 / RFC 3339 **带时区** | `time: "2026/12/10"` |
| 引用字段 | 指向同层对象 id 时用 `_id` 后缀：`person_id` / `parent_id` | `ref`、`link` |
| 坐标 | 统一 `[x_min, y_min, x_max, y_max]`，左上原点，先横后纵；归一化坐标 `coords_norm` 取值 `0.0~1.0` | `[x,y,w,h]`、像素坐标当主字段 |
| 置信度 | 统一 `number`，取值 `0.0~1.0`，字段名一律 `confidence` | 百分比整数 `85`、`score` |
| 空值语义 | 缺失用 `null` 或省略字段；**禁止**用 `""` / `0` / `[]` 冒充"未识别" | `category: ""`、`confidence: 0` 表未知 |
| 空分组 | 无内容时**省略整个字段**，不放空数组/空对象 | `objects: []` |
| 颜色 | `string`，`#RRGGBB` 大写十六进制 | `rgb(1,2,3)`、`red` |
| 语言 | `string`，BCP-47 标签：`zh-CN` / `en` / `ja` | `Chinese`、`中文` |
| id | `string`，同层内局部唯一，建议 UUID v4 | 自增整数 |

---

## 三、字段总览表（顶层）

| 字段名 | 类型 | 必填 | 取值域 / 说明 |
|---|---|---|---|
| `schema_version` | `string` | 必填 | 语义化版本 `MAJOR.MINOR.PATCH`，如 `"1.0.0"`；见第九节 |
| `semantic_id` | `string` | 可选 | 本语义层唯一标识，UUID v4；用于缓存/去重/引用 |
| `provenance` | `object` | 必填 | 模型溯源元数据（谁、用什么模型、何时、何种阈值识别）；见 3.1 |
| `image_ref` | `object` | 必填 | 源图像引用、原始像素尺寸与校验值（坐标换算基准）；见 3.2 |
| `caption` | `object` | 必填 | 整体场景描述（短/长/标签/置信度）；见第四节 |
| `objects` | `array<Object>` | 可选 | 物体检测列表（类别+置信度+bbox+属性）；见第五节 |
| `ocr` | `object` | 可选 | OCR 文字聚合（内容+位置+语言）；见第六节 |
| `persons` | `array<Object>` | 可选 | 人物检测结果；见 7.1 |
| `faces` | `array<Object>` | 可选 | 人脸检测结果（关键点/属性/身份引用）；见 7.2 |
| `visual_style` | `object` | 可选 | 颜色与风格（主色板/风格/光线/氛围/影调）；见第八节 |
| `spatial_relations` | `array<Object>` | 可选 | 空间/深度关系（主谓宾三元组+置信度）；见 9.1 |
| `depth` | `object` | 可选 | 深度估计摘要（远近排序/参考信息）；见 9.2 |
| `extensions` | `object` | 可选 | 厂商/私有扩展命名空间，键须 `x_` 前缀或反向域名；见第十节 |

### 3.1 `provenance`（溯源元数据，必填）

> 这是"数据可信"的底座。没有它，下游无法判断这份语义能信几分、是否需要重识别。三项强制内容：识别模型名 / 版本 / 识别时间 / 置信度阈值，全部落在这里。

| 字段名 | 类型 | 必填 | 取值域 / 说明 |
|---|---|---|---|
| `pipeline_name` | `string` | 必填 | 识别管线名，如 `"semantic-extractor"` |
| `pipeline_version` | `string` | 必填 | 管线版本，语义化版本 |
| `recognition_time` | `string` | 必填 | 识别完成时间，ISO 8601 带时区 |
| `models` | `array<Object>` | 必填 | 实际调用的模型清单，至少 1 项；逐模型溯源 |
| `models[].name` | `string` | 必填 | 模型名，如 `"YOLOv8-x"` / `"PaddleOCR-v4"` |
| `models[].version` | `string` | 必填 | 模型权重/版本号，如 `"8.3.0"` ；不可用填 `"unknown"` |
| `models[].task` | `enum<...>` | 必填 | 任务类型：`caption` / `detection` / `ocr` / `face` / `person` / `segmentation` / `depth` / `style` / `relation` / `classification` |
| `models[].confidence_threshold` | `number` | 必填 | 该模型输出保留阈值，`0.0~1.0`；低于阈值的结果不写入本语义层 |
| `models[].framework` | `string` | 可选 | 推理框架，如 `"onnxruntime-1.17"` |
| `global_confidence_threshold` | `number` | 可选 | 管线整体默认阈值；单模型未指定时回退到此值 |

### 3.2 `image_ref`（源图像引用，必填）

| 字段名 | 类型 | 必填 | 取值域 / 说明 |
|---|---|---|---|
| `width` | `integer` | 必填 | 原始图像像素宽，`> 0`；归一化坐标换算基准 |
| `height` | `integer` | 必填 | 原始图像像素高，`> 0` |
| `format` | `string` | 可选 | 源格式，如 `"jpeg"` / `"png"` |
| `sha256` | `string` | 可选 | 原始图像字节 SHA-256，64 位小写十六进制；用于语义层与图像绑定校验 |
| `uri` | `string` | 可选 | 源图定位符（相对路径 / CID / URL）；**不得**写入敏感签名参数 |

---

## 四、整体场景描述 `caption`（必填）

> 大模型"免像素认图"的第一入口：即使它完全不看图，读这一段也应能复述画面大意。所以这一组是**必填**，且短描述与长描述同时给。

| 字段名 | 类型 | 必填 | 取值域 / 说明 |
|---|---|---|---|
| `short` | `string` | 必填 | 一句话短描述，建议 ≤ 40 字，直陈主体+场景 |
| `detailed` | `string` | 可选 | 详细描述，建议 ≤ 300 字，覆盖主体、动作、环境、光线、文字线索 |
| `tags` | `array<string>` | 可选 | 场景标签，去重，小写短语，如 `["outdoor","cafe","daylight"]` |
| `confidence` | `number` | 必填 | 描述整体置信度，`0.0~1.0` |
| `is_crowd` | `boolean` | 可选 | 是否人群密集场景 |

---

## 五、物体检测 `objects`（可选，逐项结构）

| 字段名 | 类型 | 必填 | 取值域 / 说明 |
|---|---|---|---|
| `id` | `string` | 条件必填 | 物体唯一 id，同层唯一；被关系字段引用时必填 |
| `category` | `string` | 必填 | 类别标签，英文小写蛇形，如 `"person"` / `"coffee_cup"`；未知填 `"unknown"` |
| `category_id` | `integer` | 可选 | 类别数值 id（COCO 风格），便于对齐通用数据集 |
| `confidence` | `number` | 必填 | 检测置信度，`0.0~1.0` |
| `bbox_2d` | `object` | 必填 | 二维框，结构见下 |
| `bbox_2d.coords_norm` | `array<number>` | 必填 | `[x_min,y_min,x_max,y_max]`，归一化 `0.0~1.0`；**主坐标** |
| `bbox_2d.coords_px` | `array<number>` | 可选 | 同顺序像素坐标，相对 `image_ref` 原始尺寸 |
| `bbox_2d.format` | `enum<"xyxy">` | 可选 | 固定 `"xyxy"`，显式声明避免解析歧义 |
| `attributes` | `array<string>` | 可选 | 属性标签，如 `["sitting","white"]` |
| `part_of` | `string` | 可选 | 父物体 id（部件层级），指向本层其他 object.id |
| `is_truncated` | `boolean` | 可选 | 是否被图像边界截断 |

> 六维验收点①（物体检测 = 类别 + 置信度 + bbox 坐标）已由 `category` + `confidence` + `bbox_2d` 三项覆盖。

---

## 六、OCR 文字 `ocr`（可选）

> 文字是"读图"的高价值信息。位置用与物体同一套 bbox，不另起炉灶——统一才有意义。

| 字段名 | 类型 | 必填 | 取值域 / 说明 |
|---|---|---|---|
| `detected_languages` | `array<string>` | 可选 | 全图检出语言汇总，BCP-47，去重 |
| `texts` | `array<Object>` | 条件必填 | 文本条目列表，`ocr` 出现时必填且非空 |
| `texts[].id` | `string` | 可选 | 文本条目 id |
| `texts[].content` | `string` | 必填 | 识别出的文字内容，保留原始换行用 `\n` |
| `texts[].language` | `string` | 必填 | BCP-47 语言标签；无法判定填 `"und"` |
| `texts[].confidence` | `number` | 必填 | 识别置信度，`0.0~1.0` |
| `texts[].bbox_2d` | `object` | 必填 | 文本框，结构同第五节（归一化坐标优先） |
| `texts[].text_type` | `enum<"printed"\|"handwritten"\|"sign"\|"watermark"\|"unknown">` | 可选 | 文字形态 |
| `texts[].orientation_deg` | `number` | 可选 | 文本旋转角，度数，`-180~180`，顺时针为正 |

> 六维验收点③（OCR = 内容 + 位置 + 语言）已由 `content` + `bbox_2d` + `language` 三项覆盖。

---

## 七、人物与人脸 `persons` / `faces`（可选）

### 7.1 人物 `persons[]`

| 字段名 | 类型 | 必填 | 取值域 / 说明 |
|---|---|---|---|
| `id` | `string` | 条件必填 | 人物 id，被关系/人脸引用时必填 |
| `confidence` | `number` | 必填 | 人物检测置信度 |
| `bbox_2d` | `object` | 必填 | 人体框，结构同第五节 |
| `attributes` | `object` | 可选 | 推测属性，见下；**每项必须带置信度且标注推测性** |
| `attributes.age_range` | `enum<"child"\|"teen"\|"adult"\|"senior"\|"unknown">` | 可选 | 年龄段（推测） |
| `attributes.gender_presentation` | `enum<"masculine"\|"feminine"\|"androgynous"\|"unknown">` | 可选 | 外观呈现，非生理性别判定 |
| `attributes.clothing` | `array<string>` | 可选 | 服饰描述标签 |
| `attributes.confidence` | `number` | 条件必填 | 属性整体置信度；`attributes` 出现时必填 |
| `attributes.is_hypothesized` | `boolean` | 条件必填 | 恒为 `true` 时为推测值，下游不得当作确定事实 |
| `pose` | `array<object>` | 可选 | 关键点：`{x, y, confidence}`，`x/y` 归一化 `0~1` |
| `face_id` | `string` | 可选 | 关联人脸 id，指向 `faces[].id` |

### 7.2 人脸 `faces[]`

| 字段名 | 类型 | 必填 | 取值域 / 说明 |
|---|---|---|---|
| `id` | `string` | 可选 | 人脸 id |
| `person_id` | `string` | 可选 | 关联人物 id，指向 `persons[].id` |
| `confidence` | `number` | 必填 | 人脸检测置信度 |
| `bbox_2d` | `object` | 必填 | 人脸框，结构同第五节 |
| `landmarks` | `array<object>` | 可选 | 5 点关键点：`{x, y}`，归一化 `0~1` |
| `identity` | `string \| null` | 可选 | 身份姓名；无比对结果时 `null`，**禁止填入无依据猜测** |
| `emotion` | `enum<"neutral"\|"happy"\|"sad"\|"angry"\|"surprised"\|"fearful"\|"disgusted"\|"unknown">` | 可选 | 表情（推测） |
| `emotion_confidence` | `number` | 条件必填 | `emotion` 出现时必填 |

> 六维验收点④（人物/人脸）由 `persons` + `faces` 两组覆盖。敏感属性一律带 `confidence` 与 `is_hypothesized`，这是纪律，不是可选项——推测被当成事实，比不识别更糟。

---

## 八、颜色与风格 `visual_style`（可选）

| 字段名 | 类型 | 必填 | 取值域 / 说明 |
|---|---|---|---|
| `dominant_colors` | `array<Object>` | 可选 | 主色板，按占比降序，建议 ≤ 6 项 |
| `dominant_colors[].hex` | `string` | 必填 | `#RRGGBB` 大写 |
| `dominant_colors[].name` | `string` | 可选 | 颜色通俗名，如 `"warm_brown"` |
| `dominant_colors[].proportion` | `number` | 必填 | 占画面比例，`0.0~1.0` |
| `color_space` | `enum<"sRGB"\|"Display-P3"\|"AdobeRGB">` | 可选 | 取色色彩空间，默认 `sRGB` |
| `category` | `enum<"photograph"\|"illustration"\|"anime"\|"cartoon"\|"painting"\|"sketch"\|"3d_render"\|"screenshot"\|"diagram"\|"poster"\|"unknown">` | 可选 | 图像风格大类 |
| `sub_style` | `array<string>` | 可选 | 风格细分标签，如 `["minimalist","film_grain"]` |
| `mood` | `array<string>` | 可选 | 氛围标签，如 `["cozy","calm"]` |
| `lighting` | `enum<"daylight"\|"golden_hour"\|"artificial_indoor"\|"night"\|"backlit"\|"low_key"\|"high_key"\|"unknown">` | 可选 | 光线条件 |
| `tone` | `enum<"warm"\|"cool"\|"neutral"\|"monochrome">` | 可选 | 色调倾向 |
| `composition` | `array<string>` | 可选 | 构图标签，如 `["rule_of_thirds","central"]` |
| `confidence` | `number` | 可选 | 风格判断置信度 |

> 六维验收点⑤（颜色与风格）由 `dominant_colors` + `category` + `lighting` + `tone` 等覆盖。颜色只给 HEX 和占比——"好看"不是字段，"#8B5E3C 占 32%"才是。

---

## 九、空间 / 深度关系（可选）

### 9.1 关系三元组 `spatial_relations[]`

| 字段名 | 类型 | 必填 | 取值域 / 说明 |
|---|---|---|---|
| `subject_id` | `string` | 必填 | 主体 id，指向 objects/persons/faces 的 id |
| `predicate` | `enum<...>` | 必填 | 谓词，取值见下 |
| `object_id` | `string \| null` | 条件必填 | 客体 id；背景/无明确客体时 `null` 并用 `object_label` 描述 |
| `object_label` | `string` | 可选 | 客体文字描述，`object_id` 为 null 时必填 |
| `confidence` | `number` | 必填 | 关系置信度 |

`predicate` 取值域（封闭枚举，未知关系用 `"other"`）：
`left_of` / `right_of` / `above` / `below` / `in_front_of` / `behind` / `inside` / `on` / `under` / `holding` / `wearing` / `near` / `far_from` / `occluded_by` / `attached_to` / `same_as` / `other`

### 9.2 深度摘要 `depth`

| 字段名 | 类型 | 必填 | 取值域 / 说明 |
|---|---|---|---|
| `depth_order` | `array<string>` | 可选 | 由近到远的 id 序列，元素指向 objects/persons 的 id |
| `method` | `enum<"monocular_estimation"\|"stereo"\|"lidar"\|"unknown">` | 可选 | 深度来源方法 |
| `confidence` | `number` | 可选 | 深度排序整体置信度 |
| `map_ref` | `string` | 可选 | 若随图附带深度图，指向该资源的引用；v1.0 不内联深度矩阵 |

> 六维验收点⑥（空间/深度关系）由 `spatial_relations` + `depth` 覆盖。语义层存"关系三元组 + 远近排序"，不存稠密深度矩阵——体积与价值权衡，见第十二节。

---

## 十、扩展命名空间 `extensions`（可选，向前兼容的关键）

- 键必须以 `x_` 开头（如 `x_vendor_segmentation`）或使用反向域名（如 `com.example.foo`）。
- 核心字段**不得**放进 `extensions`；扩展只能新增语义，不能重定义核心字段含义。
- 读取器遇到未知 `x_` 键必须忽略、不得报错（见第十一节兼容规则）。

---

## 十一、完整 JSON 示例（一张示例图）

> **⚠️ 数据声明（务必先读）**：以下 JSON 中**所有识别结果**——类别、bbox 坐标、置信度、文字内容、颜色占比、人物属性、关系、风格判断——**均为「示例 / 虚构」值**，仅用于演示字段结构与类型，**不代表任何真实图片的识别结果**，不得被当作真实数据引用。唯一的真值是 `recognition_time`：它由 shell `date -Iseconds` 实取（`2026-12-10T02:56:37+08:00`），仅作时间格式示范。
> 场景设定（虚构）：一张白天街角咖啡店门口的照片，一名成人坐在桌旁，一只猫在台阶上，招牌写着 "COFFEE / 咖啡"。

```json
{
  "schema_version": "1.0.0",
  "semantic_id": "3f2a9c1e-7b64-4d50-9a2f-8e1c6b0d4f37",
  "provenance": {
    "pipeline_name": "semantic-extractor",
    "pipeline_version": "1.0.0",
    "recognition_time": "2026-12-10T02:56:37+08:00",
    "global_confidence_threshold": 0.5,
    "models": [
      {
        "name": "BLIP-2",
        "version": "flan-t5-xxl",
        "task": "caption",
        "confidence_threshold": 0.5,
        "framework": "transformers-4.40"
      },
      {
        "name": "YOLOv8-x",
        "version": "8.3.0",
        "task": "detection",
        "confidence_threshold": 0.5,
        "framework": "onnxruntime-1.17"
      },
      {
        "name": "PaddleOCR-v4",
        "version": "4.0.0",
        "task": "ocr",
        "confidence_threshold": 0.6
      },
      {
        "name": "InsightFace",
        "version": "arcface-r100",
        "task": "face",
        "confidence_threshold": 0.7
      },
      {
        "name": "DINOv2-style-classifier",
        "version": "示例/虚构",
        "task": "style",
        "confidence_threshold": 0.5
      }
    ]
  },
  "image_ref": {
    "width": 1920,
    "height": 1080,
    "format": "jpeg",
    "sha256": "a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90",
    "uri": "images/street_cafe_001.jpg"
  },
  "caption": {
    "short": "白天街角咖啡店门口，一人坐桌旁，猫在台阶上",
    "detailed": "明亮的白天，街角咖啡店门外摆着小桌。一名成人坐在桌边，桌上有一只咖啡杯；一只猫蹲在门口台阶上。招牌上有 'COFFEE' 与 '咖啡' 字样，整体氛围闲适。",
    "tags": ["outdoor", "cafe", "daylight", "cat", "person"],
    "confidence": 0.91,
    "is_crowd": false
  },
  "objects": [
    {
      "id": "obj-01",
      "category": "person",
      "category_id": 1,
      "confidence": 0.97,
      "bbox_2d": {
        "format": "xyxy",
        "coords_norm": [0.31, 0.22, 0.52, 0.86],
        "coords_px": [595, 238, 998, 929]
      },
      "attributes": ["sitting", "wearing_jacket"],
      "is_truncated": false
    },
    {
      "id": "obj-02",
      "category": "cat",
      "confidence": 0.88,
      "bbox_2d": {
        "format": "xyxy",
        "coords_norm": [0.63, 0.55, 0.76, 0.74],
        "coords_px": [1210, 594, 1459, 799]
      },
      "attributes": ["sitting", "orange"]
    },
    {
      "id": "obj-03",
      "category": "coffee_cup",
      "confidence": 0.83,
      "bbox_2d": {
        "format": "xyxy",
        "coords_norm": [0.40, 0.49, 0.45, 0.58],
        "coords_px": [768, 529, 864, 626]
      }
    },
    {
      "id": "obj-04",
      "category": "table",
      "confidence": 0.79,
      "bbox_2d": {
        "format": "xyxy",
        "coords_norm": [0.34, 0.50, 0.56, 0.63],
        "coords_px": [653, 540, 1075, 680]
      }
    },
    {
      "id": "obj-05",
      "category": "signboard",
      "confidence": 0.86,
      "bbox_2d": {
        "format": "xyxy",
        "coords_norm": [0.68, 0.12, 0.90, 0.30],
        "coords_px": [1306, 130, 1728, 324]
      }
    }
  ],
  "ocr": {
    "detected_languages": ["en", "zh-CN"],
    "texts": [
      {
        "id": "txt-01",
        "content": "COFFEE",
        "language": "en",
        "confidence": 0.96,
        "bbox_2d": {
          "format": "xyxy",
          "coords_norm": [0.70, 0.15, 0.87, 0.22],
          "coords_px": [1344, 162, 1670, 238]
        },
        "text_type": "sign",
        "orientation_deg": 0
      },
      {
        "id": "txt-02",
        "content": "咖啡",
        "language": "zh-CN",
        "confidence": 0.93,
        "bbox_2d": {
          "format": "xyxy",
          "coords_norm": [0.72, 0.23, 0.85, 0.29],
          "coords_px": [1382, 248, 1632, 313]
        },
        "text_type": "sign",
        "orientation_deg": 0
      }
    ]
  },
  "persons": [
    {
      "id": "per-01",
      "confidence": 0.96,
      "bbox_2d": {
        "format": "xyxy",
        "coords_norm": [0.31, 0.22, 0.52, 0.86],
        "coords_px": [595, 238, 998, 929]
      },
      "attributes": {
        "age_range": "adult",
        "gender_presentation": "androgynous",
        "clothing": ["jacket", "dark_trousers"],
        "confidence": 0.72,
        "is_hypothesized": true
      },
      "face_id": "fac-01"
    }
  ],
  "faces": [
    {
      "id": "fac-01",
      "person_id": "per-01",
      "confidence": 0.81,
      "bbox_2d": {
        "format": "xyxy",
        "coords_norm": [0.37, 0.24, 0.44, 0.33],
        "coords_px": [710, 259, 845, 356]
      },
      "landmarks": [
        { "x": 0.39, "y": 0.27 },
        { "x": 0.42, "y": 0.27 },
        { "x": 0.405, "y": 0.30 },
        { "x": 0.39, "y": 0.32 },
        { "x": 0.42, "y": 0.32 }
      ],
      "identity": null,
      "emotion": "neutral",
      "emotion_confidence": 0.64
    }
  ],
  "visual_style": {
    "dominant_colors": [
      { "hex": "#C8A97E", "name": "warm_beige", "proportion": 0.34 },
      { "hex": "#8B5E3C", "name": "warm_brown", "proportion": 0.25 },
      { "hex": "#5A6B57", "name": "muted_green", "proportion": 0.18 },
      { "hex": "#E8E2D5", "name": "off_white", "proportion": 0.14 }
    ],
    "color_space": "sRGB",
    "category": "photograph",
    "sub_style": ["minimalist", "film_grain"],
    "mood": ["cozy", "calm"],
    "lighting": "daylight",
    "tone": "warm",
    "composition": ["rule_of_thirds"],
    "confidence": 0.78
  },
  "spatial_relations": [
    { "subject_id": "per-01", "predicate": "holding", "object_id": "obj-03", "confidence": 0.80 },
    { "subject_id": "obj-03", "predicate": "on", "object_id": "obj-04", "confidence": 0.92 },
    { "subject_id": "per-01", "predicate": "left_of", "object_id": "obj-02", "confidence": 0.87 },
    { "subject_id": "obj-02", "predicate": "below", "object_id": "obj-05", "confidence": 0.76 },
    { "subject_id": "obj-05", "predicate": "behind", "object_label": "the seated person", "confidence": 0.63 }
  ],
  "depth": {
    "depth_order": ["obj-03", "obj-04", "per-01", "obj-02", "obj-05"],
    "method": "monocular_estimation",
    "confidence": 0.66
  },
  "extensions": {
    "x_vendor_segmentation": {
      "provider": "示例/虚构",
      "note": "预留：实例分割 mask 引用，v1.0 不内联"
    }
  }
}
```

---

## 十二、版本化与向前兼容规则

### 12.1 版本号语义（`schema_version = MAJOR.MINOR.PATCH`）

| 变更类型 | 版本位 | 定义 | 示例 |
|---|---|---|---|
| 破坏性变更 | `MAJOR` +1 | 删除字段 / 改字段名 / 改字段类型 / 收窄必填范围 / 改坐标语义 | `coords_norm` 改为 `xywh` → `2.0.0` |
| 叠加式新增 | `MINOR` +1 | 新增可选字段、新增枚举值、新增可选分组、新增扩展键 | 增加 `pose` 字段 → `1.1.0` |
| 兼容修正 | `PATCH` +1 | 描述性文字修正、示例补充、不改变解析行为的约束澄清 | 修正字段说明措辞 → `1.0.1` |

### 12.2 写入端（生产者）规则

1. 只能声明自己完整实现的 `MAJOR`；`MINOR`/`PATCH` 取所用规范版本。
2. 新增能力一律以**可选字段**叠加，不得复用/改写既有字段语义。
3. 任何字段值超出枚举域时，写 `null` 或 `"unknown"` / `"other"`，**不得**自造枚举值。
4. `recognition_time` 必须由生产者用系统时间 API 取带时区真实值，禁止硬编码（对齐用户长期要求）。
5. 置信度低于 `confidence_threshold` 的结果不得写入。

### 12.3 读取端（消费者 / 大模型）规则

1. **忽略未知字段**：遇到不认识的字段（含所有 `x_` 扩展键）必须静默忽略，不得报错、不得丢弃整份语义层。
2. **容忍未知枚举值**：读到未知枚举值时回退到 `"unknown"` / `"other"` 处理，不得解析失败。
3. **主版本判断**：`MAJOR` 高于读取器支持版本时，可尝试读取共有字段；低于时按本规范正常读取。
4. **坐标校验**：`coords_norm` 越界（<0 或 >1）视为数据损坏，跳过该框；`coords_px` 应与 `image_ref.width/height` 自洽。
5. **溯源必查**：`provenance` 缺失的语义层应标记为"来源不明"，下游可选择不信任或重新识别。
6. **叠加不覆盖**：多来源语义层合并时，以 `schema_version` 高者为准，同版本冲突字段保留双方并标注来源，不得静默覆盖（对齐用户"叠加不覆盖"要求）。

### 12.4 兼容承诺

- 同一 `MAJOR` 内（当前 `1.x`）保证向后兼容：v1.0 读取器能安全读取任何 v1.x 文档（忽略新增可选字段）。
- 跨 `MAJOR` 升级提供迁移说明，明确字段映射；旧数据不强制升级。

---

## 十三、设计取舍说明（含六维验收对照）

### 13.1 六维覆盖自检

| 验收维度 | 承载字段 | 覆盖 |
|---|---|---|
| ① caption | `caption.short/detailed/tags/confidence` | ✅ |
| ① 物体检测（类别+置信度+bbox） | `objects[].category / confidence / bbox_2d` | ✅ |
| ① OCR（内容+位置+语言） | `ocr.texts[].content / bbox_2d / language` | ✅ |
| ① 人物/人脸 | `persons[]` + `faces[]` | ✅ |
| ① 颜色与风格 | `visual_style.dominant_colors / category / lighting / tone` | ✅ |
| ① 空间/深度关系 | `spatial_relations[]` + `depth` | ✅ |
| ② 模型溯源（模型名/版本/识别时间/阈值） | `provenance.models[].name / version` + `provenance.recognition_time` + `confidence_threshold` | ✅ |
| ③ 完整 JSON 示例 | 第十一节 | ✅ |
| ④ 版本化 + 向前兼容 | 第十二节 | ✅ |
| ⑤ 命名统一 + 类型明确 | 第二节总则 + 各字段表类型列 | ✅ |

### 13.2 关键取舍（先现象，后判断）

1. **`caption` 设为唯一必填的描述字段。** 现象：用户要的是"大模型不识别就能认出内容"。判断：一句话短描述 + 可选长描述是免像素认图的最小充分信息；其余检测维度按场景可选叠加，取舍标准是"读完这段能否复述画面"。

2. **坐标以归一化为主、像素为辅。** 现象：同一张图在不同管线里常被缩放，像素框随之失效。判断：`coords_norm`（0~1）定为主坐标、与分辨率解耦，`coords_px` 仅作可选精确值；两者统一 `[x_min,y_min,x_max,y_max]` 一种顺序，杜绝 `xywh`/`xyxy` 混用导致的解析事故。

3. **置信度是 float，不是"高/中/低"。** "高置信度"是形容词，下游无法据此决策；0.0~1.0 才能被阈值过滤、排序、加权。所有模型阈值写进 `provenance`，可追溯每次识别的松紧。

4. **溯源元数据强制必填。** 现象：一份没有来源的语义数据，下游既不知能否相信，也不知是否该重识别。判断：`provenance` 必填且逐模型记录（名/版本/任务/阈值/时间），把"可信度"变成可查询的数据，而非口头承诺。

5. **人物敏感属性一律带 `is_hypothesized`。** 年龄、性别呈现、表情都是推测。把推测标注为推测是对下游负责——宁可让它知道"这是猜的"，也不能让猜测被当作事实输出。这是纪律，不是审美偏好。

6. **颜色只给 HEX 与占比。** "暖色调"是感受，`#8B5E3C 占 25%` 是数据。字段只收可计算的值，形容词留给 `mood` 这类明确标为主观的标签。

7. **空间关系用三元组，深度用排序而非稠密矩阵。** 存"谁在谁左边/上面/拿着什么"这类稀疏关系，体积可控且直接可读；v1.0 的 `depth` 只给远近排序 `depth_order`，稠密深度矩阵体积远超语义文本，留到扩展按需外挂。

8. **体积取舍：分割 mask 不内联 v1.0。** 像素级 mask 与"轻量随图携带"的初衷相悖；用 `extensions.x_vendor_segmentation` 留引用位，需要时外挂资源。

9. **`extensions` + 忽略未知字段 = 向前兼容的机械保证。** 规范一定会演进；读取器今天不认识的键，明天不该让整张图读不出来。一致性比惊艳重要——这条规则和用户的"叠加不覆盖"要求同源。

### 13.3 版本路线

| 版本 | 状态 | 内容 |
|---|---|---|
| `1.0.0` | 本版 | 六维字段 + 溯源 + 扩展与兼容规则；语义数据内容定义 |
| 后续 | 预留 | 实例分割、音频/视频时序语义、稠密深度矩阵，均以后续叠加维度处理 |

---

*（文档完 · T2 产出 · 时间戳 `2026-12-10T02:56:37+08:00` 由 `date -Iseconds` 实取）*
