# T45 · SVG 双向转换接口规范

> 日期：2026-12-12（实测时间见文末）  
> 范围：`rust/sif-core` 纯叠加接口；只处理图片 `.sif`（magic `895349460D0A1A0A`），不碰 `.sifv` / 视频语义。  
> 定位：**SVG 是可视化导出/交换层，语义层仍是 `.sif` trailer JSON，绝不替换 JSON。**

---

## 1. 结论先行

| 项 | 内容 |
|---|---|
| 库函数 | `export_svg_bytes(&[u8], &SvgExportOptions) -> Result<Vec<u8>, SifError>`、`import_svg_bytes(&[u8], Option<&[u8]>, &SvgImportOptions) -> Result<Vec<u8>, SifError>` |
| CLI | `sif export-svg --sif <x.sif> --out <x.svg> [--embed-image]`；`sif import-svg --svg <x.svg> --out <x.sif> --image <底图> [--no-embed]` |
| 依赖 | `[dependencies]` 保持空；XML 扫描、base64、sha256 全为标准库/自产实现 |
| 校验 | 导入产出走 `encode_bytes`，`validate_semantic` 零改动；必备字段缺失/非法数字明确报错、不臆造 |
| 往返 | caption.short、objects 的 id/category/confidence/bbox_2d、faces、ocr、底图字节逐字段等价（实测数据见第 7 节） |

---

## 2. 接口与选项

```rust
pub struct SvgExportOptions<'a> {
    pub embed_image: bool,          // 是否内嵌 <image id="sif_base">
    pub exported_at: Option<&'a str>, // None 时库内调用 date -Iseconds 实取
}

pub struct SvgImportOptions<'a> {
    pub embed_image: bool,          // 无显式底图时，是否允许从 SVG data URI 提取；CLI --no-embed 置 false
    pub imported_at: Option<&'a str>,
    pub verify_image_sha256: bool,  // 是否核对 image_ref.data-sha256 与真实底图
}
```

- 导出只接受图片 `.sif`：内部走 `decode_bytes`，天然拒绝 SIV magic；含 `extensions.x_video_semantics` 的文件明确拒绝。
- 导入底图优先级：显式 `image_bytes`（CLI `--image`）> SVG 内嵌 `<image id="sif_base">`（需 `options.embed_image=true`）；两者都没有 → `SifError::Schema`，不落盘。
- 时间戳一律 `date -Iseconds` 实取或调用方显式传入，禁止硬编码；测试使用固定值仅为了可复现断言。

---

## 3. SVG 映射契约

### 3.1 根与必备元素

```
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1" data-sif-schema="1" ...>
<title>{caption.short}</title>
<desc data-confidence="..." data-tags="空格分隔">{caption.detailed}</desc>
<metadata id="provenance" data-pipeline="..." data-version="..." data-time="..." data-models="..."/>
<rect id="image_ref" x="0" y="0" width="1" height="1" data-format="..." data-width="..." data-height="..." data-sha256="..."/>
</svg>
```

### 3.2 根 `data-*` 属性（含为「必备字段可无损还原」补充的三项）

| 属性 | 来源 / 用途 | 备注 |
|---|---|---|
| `data-sif-schema="1"` | SVG 格式版本，导入端强校验 | 契约固定值 |
| `data-schema-version` | SIF `schema_version` 原值（如 `1.0.0`） | **补充**：`data-sif-schema=1` 是 SVG 版本，不能冒充 SIF 语义版本；缺失时导入明确报错，不臆造 minor/patch |
| `data-direction="export"` | 方向标记 | 导入只接受 export |
| `data-exported-at` | `date -Iseconds` 实取 | |
| `data-source-sha256` | 语义 JSON（`json::dumps` 口径）sha256 | 可审计，导入写进 `x_svg_roundtrip.source_svg_sha256` 的是 SVG 自身 sha |
| `data-embed-image` | `true|false` | |

### 3.3 语义元素

| SVG | SIF 字段 | 说明 |
|---|---|---|
| `<rect id="{objects[].id}" data-category data-confidence data-attributes x y width height>` | `objects[]` | 坐标取 `bbox_2d.coords_norm` 原值（0..1），`width=x1-x0`、`height=y1-y0`，不乘像素 |
| `<rect id="{faces[].id}" data-category="face" ...>` | `faces[]` | 导入端**不写** `faces[].category`，避免把 SVG 渲染标记当成原语义字段 |
| `<text id="ocr{i}" x y width height data-confidence>{content}</text>` | `ocr.texts[]` | 契约以 `ocr{i}` 为元素 id |
| `<text data-id>` | `ocr.texts[].id` | **补充**：否则原文本 id（`txt-01`）无法逐字段往返 |
| `<text data-language>` | `ocr.texts[].language` | **补充**：`validate_semantic` 要求 language 非空，缺此属性则无法合法导入，故明确报错而非臆造 |
| `<metadata id="parts-{object_id}" data-category data-parts="k=v ...">` | `extensions.x_object_parts[object_id]` | 引用不存在的对象 id → 拒绝归属；`_dict_version` 不承载 |
| `<image id="sif_base" href="data:image/{fmt};base64,...">` | 底图字节 | 仅 `--embed-image` 时出现 |

> 上述三项补充属性均**不改**主理人既定字段名，只为满足「schema_version/OCR 必备字段不臆造」而补全承载位。

### 3.4 扩展

- 导出：不修改 SIF 语义，扩展信息写 SVG 根 `data-*`。
- 导入：`extensions.x_svg_roundtrip = {schema:"sif-svg-v1", direction:"import", imported_at, source_svg_sha256, embed_image}`；`extensions.x_object_parts` 仅当 SVG 有 parts metadata 时写入。其余取不到的扩展走软降级，不写空串/0/默认步数。

---

## 4. 解析与错误处理

- 零依赖手写 XML 扫描：跳过 XML 声明、注释、CDATA、DOCTYPE；支持单/双引号属性、`&amp;/&lt;/&gt;/&quot;/&apos;` 与数值实体；检查标签闭合与配对。不做通用 XML 校验。
- 数字：一律 `parse::<f64>()` 并显式拒绝 `NaN`/`Inf`；写入 `Value::Number` 时保留原 lexeme。坐标差 `x1-x0` 用 12 位小数规范化，反解 `x1=x+width` 后得到稳定 lexeme。
- 必备缺失 → `SifError::Schema`，CLI 报错退出码 1 且不落盘：非 `<svg>` 根、缺 `title`/`desc`/provenance/image_ref、缺 `data-schema-version`、缺 confidence、bbox 不是 4 数、坐标越界/顺序非法、缺 language、parts 引用未知对象、底图缺失。
- 软降级：可选字段（attributes、tags、detailed、parts、faces/ocr 分组）缺失即省略，不抛错、不臆造。

---

## 5. CLI

```
sif export-svg --sif demo/sample.sif --out out.svg [--embed-image] [--exported-at <ISO8601>]
sif import-svg --svg out.svg --out back.sif [--image demo/base.png] [--no-embed] [--imported-at <ISO8601>]
```

- 内嵌底图时可省 `--image`；`--no-embed` 表示忽略内嵌底图、必须给 `--image`。
- `--out` 兼容 `--output`；输出目录不存在时自动创建；失败不写文件。

---

## 6. 已知边界（SVG 不是 JSON 的替代）

| 不承载的 SIF 字段 | 行为 |
|---|---|
| `semantic_id`、`image_ref.uri`、`bbox.coords_px`、`ocr.detected_languages`、`ocr.texts[].text_type` | 导出丢弃，导入不臆造 |
| `visual_style`、`spatial_relations`、`depth`、`x_ai_encoding`、`x_image_ops`、`x_compose`、`x_object_parts._dict_version` | 导出丢弃；需要完整语义请用原始 `.sif` |
| `objects[].category="face"` | 与 faces 组渲染歧义，导出明确拒绝并要求放入 `faces` |
| `faces[].category` | 导入不写，避免把 SVG 的 `data-category="face"` 误当作原语义 |
| 部件值含空格 | `data-parts` 以空格分隔，含空格的值无法无损承载（契约限制） |
| `bbox_2d.coords_norm` 中 `>12 位小数` | 坐标差 `width=x1-x0`/`height=y1-y0` 按 12 位小数规范化，反解 `x1=x+width` 后末位不保真；实测 `0.123456789012345 → 0.123456789012`（delta 3.45e-13）。常规坐标不受影响（测试容差 1e-9） |

---

## 7. 实测记录（真实代码/真实落盘，2026-12-12）

| 项 | 结果 |
|---|---|
| `cargo test --all-targets` | 见回传实测表（全部 target 通过；`tests/svg_bridge.rs` 8/8） |
| CLI 内嵌往返 | `EXPORT SVG OK sif=3498B svg=2449B embed=true` → `IMPORT SVG OK svg=2449B sif=2388B image=369B` → `validate=PASS` |
| CLI 显式底图往返 | `svg=1906B` → `sif=2389B image=369B` → `validate=PASS` |
| 逐字段核对 | 内嵌 35/35、显式底图 35/35；底图 sha256 `622cbd8de1dc523f1285206e616f9694824fd3beea570a777c8c11c9ebfc708e` 字节一致 |
| 拒绝路径 | `--no-embed` 无 `--image`：exit 1；非 `<svg>` 根：exit 1；均不落盘 |
| 实测证据 | `demo/_svg_bridge/cli_roundtrip.json`、`demo/_svg_bridge/*.svg/.sif/.json/.png`、`demo/_svg_bridge/verify_cli.py` |

---

## 8. 与既有决策的关系

- D05：新维度挂 `extensions.x_*`；核心 `validate_semantic` 零改动；读取端缺扩展软降级，不抛 `SchemaError`、不臆造未知值。
- D10：只做图片 `.sif`，视频 `.sifv` 与本接口无关。
- T44：不建议用 SVG 替换 JSON 语义层；本实现把 SVG 定位为可视化导出层，JSON trailer 仍是唯一语义真值。

---

> 实测签发时间：`2026-12-12T06:03:01+08:00`（shell `date -Iseconds` 实取；用于兑现第 3 行「实测时间见文末」承诺）。
> T3 独立验收：V1–V8 PASS，V9 经本次 §6 补行 + 本时间戳后闭合，结论由「有条件通过」转「通过」。
