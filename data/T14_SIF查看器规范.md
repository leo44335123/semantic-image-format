# T14 · SIF v1 单文件离线查看器规范

> 文档时间戳：`2026-12-10T07:37:36+08:00`（shell `date -Iseconds` 实取，非手算/硬编码）
> 本文档为**只新增**文件，不覆盖任何历史报告；实现未改动七个基线文件中的任何一个。

---

## 1. 需求—实现映射表（R1–R8）

| 编号 | 需求 | 实现位置（`viewer/sif_viewer.html`） | 验证方式 |
|---|---|---|---|
| R1 | 文件选择 + 拖拽 `.sif` | `#fileInput` + `#dropZone`（`dragover/dragleave/drop`），`loadFile()` 用 `FileReader.readAsArrayBuffer` | 双击 HTML → file:// 打开 → 选择或拖入 `.sif` |
| R2 | 解析 SIF v1 trailer；校验长度/CRC32/JSON/schema 必填；三类错误态中文提示 | `decodeSIF()` 反向找 magic → `readU32BE` → `crc32()` → `TextDecoder(fatal)` → `JSON.parse` → `validateSemantic()`；`NotSIFError/CorruptSIFError/SchemaError` + `showError()` | 功能 harness：无 magic→not_sif、翻 CRC→corrupt、缺必填→schema，三类全部命中 |
| R3 | Blob URL 展示底图，支持 PNG/JPEG | `detectMime()` 识别 PNG/JPEG magic → `URL.createObjectURL(new Blob([...]))` → `#previewImg` | 内置示例加载后显示 64×64 底图（image bytes 369 B） |
| R4 | 叠加 objects/OCR bbox，可开关；列表显示类别/文字/置信度 | `renderBboxes()`：`coords_norm` 优先转百分比，缺则兼容 `coords_px`；`#bboxToggle` 开关；`renderObjectList()`/`renderOcrList()` | harness：objects=3、OCR=2；展开清单见类别/文字/置信度 |
| R5 | 分区展示 caption/provenance/image_ref/visual_style/spatial_relations/depth/extensions | 八个 `#sec*` 容器 + `renderCaption/renderProvenance/fmtVal/renderVisualStyle/renderRelations/renderExtensions` | 加载示例后逐区可见 |
| R6 | 展示 `x_ai_encoding` 的 generation_intent 与 decode_profile；取不到软降级 | `renderAI()`：块缺失/非 object → 降级提示；子块缺失 → `notes[]` 降级说明；`data_status=example` → 示例/虚构横幅 | `sample_ai.sif` 展示完整 gi+dp；`sample.sif` 走软降级，不抛错不伪造 |
| R7 | 问题快捷按钮/输入；本地 JS 复刻六意图关键词路由；渲染切片；诚实标注；无 API | `INTENT_RULES`（复刻 `fast_read.py` 全量关键词）+ `classifyIntent()` + `sliceSemantic()` + `renderFastResult()`；徽章明示「查看器内本地切片 · token 非真实计数」「未调用任何 API」 | 与 Python `fast_read.slice_semantic` 交叉比对：7/7 意图 fields + fallback 逐字一致 |
| R8 | 内置示例 base64 嵌入、一键加载、标示例/虚构；原始 JSON 折叠可复制 | `DEMOS.sample`/`DEMOS.sample_ai`（磁盘 base64 注入）；`loadDemo()`；`#rawJson` + `<details>` + `copyRaw()` | harness 解码两个内置示例通过；按钮标注「内置示例/虚构」 |

---

## 2. 文件布局

```
semantic-image-format/
├── viewer/
│   └── sif_viewer.html          # 新增：单文件查看器（980 行 / 66502 字节）
├── data/
│   └── T14_SIF查看器规范.md      # 新增：本文档（只新增不覆盖）
└── DELIVERABLES_T15.sha256      # 新增：本次新增文件实测哈希（sha256sum 生成）
```

**保持不变（七基线）**：`src/sif_core.py`、`src/sif_cli.py`、`src/selftest.py`、`SPEC.md`、`demo/sample.sif`、`demo/sample_ai.sif`、`data/T13_验收报告.md`。实现后实测 SHA256 与基线逐字相等（见 §7）。

---

## 3. 解析流程（与 `src/sif_core.py::decode_bytes` 对齐）

SIF v1 字节布局：

```
[0, M)                 原图字节（PNG/JPEG），永不修改
[M,   M+8)             magic = 89 53 49 46 0D 0A 1A 0A
[M+8, M+12)            payload_len，4 字节大端无符号
[M+12, M+12+len)       UTF-8 JSON（语义层）
[M+12+len, M+16+len)   CRC32(JSON)，4 字节大端
```

查看器解码步骤：

1. **反向找 magic**：`findMagicFromEnd()` 从尾部向前扫 `MAGIC`，取**最后一次**出现位置（原图内部可能合法包含相似字节）。未找到 → `NotSIFError`。
2. **长度校验**：`trailer.length < 16` → `CorruptSIFError`；`16+payload_len != trailer.length` → `CorruptSIFError`。
3. **CRC32 校验**：`crc32(payload)`（poly `0xEDB88320`，标准 zlib 口径）与尾部 4 字节大端比对，不等 → `CorruptSIFError`。
4. **UTF-8 + JSON**：`TextDecoder('utf-8',{fatal:true})` → `JSON.parse`；失败 → `SchemaError`。
5. **schema 必填**：顶层 object + `schema_version/provenance/image_ref/caption` 必填；`schema_version` 主版本须为 `1`；provenance/models/caption/image_ref/objects/ocr/visual_style 结构校验（复刻 `validate_semantic`）。不合规 → `SchemaError`。
6. 返回 `{ imageBytes, semantic }`，进入渲染。

---

## 4. 错误态（完整复刻三类中文提示）

| 类型 | 触发 | 提示前缀 | 示例 |
|---|---|---|---|
| 非合法 SIF | 未找到 trailer magic / 文件读取失败 | `非合法 .sif：` | `非合法 .sif：未找到 trailer magic（需在文件尾追加 SIF v1 trailer）` |
| 损坏 | trailer 长度不足 / payload_len 不符 / CRC32 不匹配 | `SIF 已损坏：` | `SIF 已损坏：CRC32 不匹配（文件 49c59419 / 计算 49c59…）` |
| schema 不合规 | UTF-8/JSON 解析失败 / 顶层非 object / 必填缺失 / 结构校验失败 | `语义 schema 不合规：` | `语义 schema 不合规：缺少必填顶层字段: caption` |

错误框按类型着色（黄/红/紫），同时显示文件名与字节数；出错时隐藏结果区、清空当前语义，避免展示上一文件的陈旧数据。

---

## 5. 快捷键 / 按钮说明

| 元素 | 行为 |
|---|---|
| `选择文件` | 打开系统文件对话框，读取 `.sif` 并解析 |
| 拖拽区 | 拖入 `.sif` 立即解析 |
| `加载 sample.sif` | 载入内置 base64 示例（示例/虚构），无 AI 意图块 → 走 R6 软降级 |
| `加载 sample_ai.sif（含 AI 意图）` | 载入含 `x_ai_encoding` 的内置示例（示例/虚构） |
| `显示 bbox` 复选框 | 开/关图上 objects（绿实线）与 OCR（红虚线）框 |
| `describe/objects/ocr/spatial/provenance/confidence/all · 问题` 快捷按钮 | 以该意图的代表性问句运行本地切片 |
| 问题输入框 + `本地切片` / `Enter` | 关键词路由 → 字段切片 → 渲染（含数据声明、fallback、估算 token 徽章） |
| `原始语义 JSON` 折叠区 + `复制 JSON` | 展开完整语义 JSON；剪贴板 API 不可用时回退 `execCommand('copy')` |

无全局键盘快捷键（除输入框 `Enter` 触发切片）；所有交互均鼠标可达。

---

## 6. 示例虚构边界与 token 口径

- 两个内置示例的语义字段（类别 / 坐标 / 置信度 / OCR 文字 / 颜色 / 关系 / 风格 / 生成参数）**全部为示例/虚构**，仅演示 SIF v1 格式与读取流程，不代表任何真实 AI 识别或生成记录。
- `sample_ai.sif` 的 `x_ai_encoding.data_status = "example"`，查看器渲染时显式打出「【数据声明】示例/虚构」横幅；`decode_profile` 仅作文本读取展示，**不调用任何外部服务**。
- 切片 token 为**估算值**：口径 `CJK × 1.5 + 其余 × 0.3` 后向上取整（复刻 `fast_read.estimate_tokens`），**非真实 tokenizer**。徽章持续标注「token 非真实计数」。
- 压缩比等数值如出现，均为估算口径，不作为真实性能结论。

---

## 7. 实测证据（本次真实运行）

- `python src/selftest.py`：`EXIT=0`，`[PASS]` 行精确 **47** 条（末行 `[ALL PASS] V1-V6 + V8 全部断言通过`）。
- 七基线 `sha256sum -c`：全部 `OK`（`sif_core/sif_cli/selftest/SPEC.md/sample.sif/sample_ai.sif/T13`）。
- HTML 内 JS 抽取 → `node --check viewer/_extracted.js`：语法通过（临时文件已清理）。
- 功能 harness（Node，基于内嵌 base64 实解码）：两个示例 decode 通过；三类错误态命中；7 个意图路由命中；六意图 + all 切片无异常。
- 与 Python `fast_read.slice_semantic` 交叉比对：7/7 意图 `fields` 与 `needs_pixel_fallback` **逐字一致**。

---

## 8. 已知局限（诚实边界）

1. **token 估算的跨语言微差**：含 `coords_norm` 中 `0.0/1.0` 的意图（objects/spatial/all），JS `JSON.stringify` 将整值浮点写作 `0`/`1`，Python `json.dumps` 写作 `0.0`/`1.0`，导致估算 token 相差 2（如 objects 132→130）。`fields` 与 fallback 完全一致；token 本身明确标注非真实计数，不影响语义正确性。
2. **token 预算裁剪未实现**：查看器切片不做 `max_tokens` 裁剪（`truncated_by_budget` 恒为 `false`）；如需要预算裁剪请用 CLI `sif_cli.py fastread --max-tokens`。
3. **bbox 来源展示而非几何重算**：`coords_px` 回退按 `image_ref` 声明尺寸或实际像素换算百分比，不校验像素坐标与归一化坐标的一致性。
4. **示例数据局限**：仅演示格式，不可用于任何真实识别/生成结论。

---

## 9. 复现命令

在 `semantic-image-format/` 根目录执行（路径含中文时用引号）：

```bash
# 1) 回归自测
python src/selftest.py ; echo "EXIT=$?"

# 2) 七基线哈希校验（与任务书基线逐字比对）
sha256sum src/sif_core.py src/sif_cli.py src/selftest.py SPEC.md \
  demo/sample.sif demo/sample_ai.sif data/T13_验收报告.md

# 3) HTML 内 JS 语法检查（抽取 script 到临时文件）
python -c "import re,pathlib;t=pathlib.Path('viewer/sif_viewer.html').read_text(encoding='utf-8');m=re.search(r'<script>([\\s\\S]*?)</script>',t);pathlib.Path('/tmp/sif_viewer_extract.js').write_text(m.group(1),encoding='utf-8')"
node --check /tmp/sif_viewer_extract.js

# 4) 新增文件哈希复核
sha256sum -c DELIVERABLES_T15.sha256

# 5) 人工验收
#    双击 viewer/sif_viewer.html（file://），依次点击两个内置示例按钮，
#    勾选/取消 bbox，切换六意图问题，展开并复制原始 JSON。
```
