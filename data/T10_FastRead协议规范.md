# T10 · FastRead v1.0 读取端「AI 快速消费协议」规范

> 规范定稿时间戳：`2026-12-10T05:41:05+08:00`（shell `date -Iseconds` 实取，禁止手算或硬编码）
> P2 口语路由补充时间戳：`2026-12-10T05:48:38+08:00`（shell `date -Iseconds` 实取；只加不删，原定稿时间戳保留）
> 责任：柯万象（fastread-impl）｜任务：T10
> 本文为**纯叠加**文档：sif_core.py / build_prompt.py / SPEC.md / T1–T9 历史报告一字未改；新能力全部落在新增文件与增量块中。

---

## 一、已记住的要求（原文，不可改写）

| 要求（原文） | 本轮如何满足 |
|---|---|
| 叠加不覆盖基线：新能力挂新增文件 + selftest 新增增量块；核心校验零改动；原 T3 断言（V1–V8 全部标记）逐字节不动；历史报告/快照只加注不删。 | 新增 `src/fast_read.py`、`src/make_fastread_demo.py`、`data/T10_FastRead协议规范.md`；selftest 仅新增 `T2-FR` 增量块；`sif_core.py` / `build_prompt.py` / `SPEC.md` SHA256 与基线逐字一致；V1–V8 标记字符串仍在 |
| 所有时间戳必须用 shell `date -Iseconds` 实取，禁止硬编码；结论绑定文件 mtime + SHA256，不用任务快照代替磁盘实测。 | 本文件时间戳 shell 实取；demo 脚本复用 `make_demo.shell_now()`；交付物哈希用 shell `sha256sum` 对最终磁盘实测 |
| 简体中文输出；关键结论表格化；需求—实现一一映射。 | 全文简体中文；动机/映射/字段/校验/交付均表格化 |
| 成员禁止写云端记忆（知识库/腾讯文档），写入权仅主理人；禁止改专家包定义；禁止建定时任务。 | 本轮未写任何云端记忆、未改专家包、未建定时任务 |
| 语义层所有识别字段保持「示例/虚构」声明，不得伪造为真实识别结果；本轮不接任何真实大模型 API。 | CLI `ask` 输出首行即 `【数据声明】…「示例/虚构」…不代表任何真实 AI 识别结果`；零 API 调用 |
| 叠加类需求先按用户拍板路线做：本轮拍板「格式内快速消费协议」，不动语义来源、不推倒 v1 字节布局。 | 只读 `.sif` trailer 中已有语义 dict；不改 magic / payload_len / CRC32 / schema v1.0.0 |

无冲突项，无需向用户确认。

---

## 二、协议动机：从「全量塞入」到「按问题取切片」

v1 的 `prompt` 命令把整个语义层拼成一段中文文本（本 demo 为 1246 字符、估算 877 token）。无论用户问「图里写了什么字」还是「谁生成的」，都塞同一份全量文本，浪费上下文且混入无关字段。

FastRead v1.0 的解法：**先判意图，再取字段，最后诚实标注不可信边界**。

| 痛点 | v1 `prompt` | FastRead v1.0 |
|---|---|---|
| 上下文开销 | 每次全量 | 只给该意图相关字段（见第六节 bench 实测） |
| 问题适配 | 无 | 6 类意图 + `all` 兜底 |
| 低置信度字段 | 混在全量里照常呈现 | 裁掉并列入 `needs_pixel_fallback`，明说需回看像素 |
| token 预算 | 无控制 | `--max-tokens` 按优先级裁剪，标 `truncated_by_budget` |
| 数据声明 | 有 | 有，且置于输出**首行** |

**不承诺**：不承诺"完全免像素"。当问题依赖被裁掉的低置信度或超预算字段时，协议明确要求回看像素——这是「免像素」的诚实边界。

---

## 三、意图分类与字段映射（需求—实现一一对应）

### 3.1 意图枚举

`classify_intent(question) -> str` 返回以下 7 个值之一，无法判定时**软降级为 `all`**，永不抛异常：

`describe` / `objects` / `ocr` / `spatial` / `provenance` / `confidence` / `all`

关键词规则中英文均覆盖，按优先级 `confidence > provenance > spatial > ocr > objects > describe` 匹配以消歧（例如"写了什么文字"同时含"什么"与"文字"，先命中 `ocr`）。

### 3.2 意图→字段映射表

| 意图 | `fields` 内容 | 典型问题 |
|---|---|---|
| `describe` | `caption`（short + detailed + tags + confidence）+ `visual_style` | 请描述这张图片的内容 |
| `objects` | `objects`（category / confidence / bbox_2d / attributes） | 图中有哪些物体？ |
| `ocr` | `ocr.texts` | 图片里写了什么文字？ |
| `spatial` | `spatial_relations` + `objects` 的 id / category / bbox_2d | 杯子相对碟子的位置关系是什么？ |
| `provenance` | `provenance` + `extensions.x_ai_encoding`（若有） | 这些信息来自哪个模型和管线？ |
| `confidence` | 各字段 confidence 汇总表 + `needs_pixel_fallback` 全量 | 这些识别结果的置信度如何？ |
| `all` | 全字段（等同现有全量，兜底） | 无法判定时的软降级 |

> 补充：`all` 虽为「全字段兜底」，但**同样执行置信度门控**——低于 `min_confidence` 的条目会被裁掉并写入 `needs_pixel_fallback`；字段种类齐全，不等于低置信度内容原样照搬。

### 3.3 `slice_semantic` 返回结构（键固定）

| 键 | 类型 | 含义 |
|---|---|---|
| `intent` | str | 实际采用的意图（非法输入归一为 `all`） |
| `data_status` | str | 取 `extensions.x_demo_notice.data_status`，缺省 `"未声明"` |
| `fields` | dict | 只含该意图相关字段的紧凑切片 |
| `needs_pixel_fallback` | list[str] | 因低置信度或预算被裁掉的字段路径，如 `objects[1].confidence=0.62（category=table）` |
| `token_estimate` | int | **估算** token 数，非真实 tokenizer |
| `truncated_by_budget` | bool | 是否因 `max_tokens` 裁剪过 |

---

## 四、token 估算口径（**估算，非真实 tokenizer**）

`estimate_tokens(value)` 的口径明确写定，便于复现：

1. 把 `value` 序列化为紧凑 JSON（`ensure_ascii=False, separators=(",", ":")`）；
2. 逐字符累加：**CJK 字符按 1.5、其余字符按 0.3**；
3. 结果向上取整。

> 🔴 这是**估算值**，不是任何真实模型的 tokenizer 输出。只能用于切片之间的相对比较与预算裁剪，不能当作真实 token 计费/上下文占用。代码注释、CLI 输出、本文三处均已标注。

---

## 五、置信度门控与「免像素」的诚实边界

### 5.1 门控规则

| 分组 | 低置信度判定 | 被裁后进入 `needs_pixel_fallback` 的路径示例 |
|---|---|---|
| `caption` | `caption.confidence < min_confidence` | `caption.confidence=0.55`（同时删除 detailed / tags，保留 short） |
| `visual_style` | 置信度低于阈值 | `visual_style.confidence=0.62`（整组裁掉） |
| `objects` | 单个对象置信度低于阈值 | `objects[1].confidence=0.62（category=table）` |
| `ocr.texts` | 单条文字置信度低于阈值 | `ocr.texts[0].confidence=0.55` |
| `spatial_relations` | 单条关系置信度低于阈值 | `spatial_relations[0].confidence=0.60` |
| `confidence` 意图 | 不裁剪，汇总全部并标 `below_threshold` | 全量低置信度路径 |

默认 `min_confidence = 0.7`，可用 `--min-confidence` 调整。索引均为**原始数组下标**，便于回看像素时定位。

### 5.2 token 预算裁剪

当 `max_tokens` 给定且估算超限时，按优先级**从低到高**逐块裁剪，直至达标或无块可裁：

`caption.detailed` → `visual_style` → `spatial_relations` → `ocr` → `objects` → `caption.short` → `caption.tags` → `caption.confidence` → `other_fields`

- 每裁一块，置 `truncated_by_budget = True`，并把路径以 `（token预算裁剪）` 后缀追加进 `needs_pixel_fallback`；
- 只删键、不改类型，裁完 `fields` 仍是合法 dict（可 JSON 序列化）；
- 若全部可裁项裁完仍超限，追加「全部可裁字段已裁剪仍超预算（token预算裁剪，估算值）」，不伪装成已达标。

### 5.3 边界声明

`render_fast_prompt()` 在 `needs_pixel_fallback` 非空时输出两类提示之一（或两类都输出）：

- 「以下字段置信度不足，若问题依赖它们请回看像素」
- 「以下字段因 token 预算被裁剪（估算），若问题依赖它们请回看像素或提高 --max-tokens」

**结论**：FastRead 承诺的是"语义可信时免像素"，不是"任何情况都免像素"。

---

## 六、CLI 用法与效率对比（demo 实测）

### 6.1 命令

```bash
python src/sif_cli.py ask      --sif demo/sample.sif --question "图中有哪些物体？" \
    [--min-confidence 0.7] [--max-tokens 200]
python src/sif_cli.py fastread --sif demo/sample.sif --question "图片里写了什么文字？" \
    [--min-confidence 0.7] [--max-tokens 200]
python src/sif_cli.py bench    --sif demo/sample.sif
python src/make_fastread_demo.py   # 复现 demo/fastread_输出示例.txt 与 demo/fastread_bench.txt
```

| 命令 | stdout | 用途 |
|---|---|---|
| `ask` | `render_fast_prompt()` 的极简中文文本，首行数据声明 | 直接注入大模型 |
| `fastread` | 切片 JSON（`ensure_ascii=False, indent=2`） | 程序化消费 / 调试 |
| `bench` | 全量 vs 六意图的对比表，标注「token 为估算值」 | 上下文效率评估 |

### 6.2 `bench` 实测（`demo/sample.sif`，token 均为**估算**）

| 口径 | 意图 | 字符数 | 估算 token | 压缩比（全量字符/切片字符） |
|---|---|---:|---:|---:|
| 全量 | v1 prompt | 1246 | 877 | 1.00x |
| 切片 | describe | 608 | 301 | 2.05x |
| 切片 | objects | 438 | 132 | 2.84x |
| 切片 | ocr | 370 | 114 | 3.37x |
| 切片 | spatial | 602 | 181 | 2.07x |
| 切片 | provenance | 496 | 169 | 2.51x |
| 切片 | confidence | 877 | 266 | 1.42x |

> 切片字符数按其 `fields` 紧凑 JSON 统计（与 token 估算同一份文本）；全量按 `build_prompt` 完整文本统计。`confidence` 意图本身要汇总所有置信度，压缩比最低属预期行为，不美化。

### 6.3 与 v1 `prompt` 命令的兼容关系

| 项 | 说明 |
|---|---|
| `prompt` 命令 | 调用形式、代码、输出**一字未改**；仍在 `build_prompt.py` 全量拼装 |
| `fast_read.py` | 不 import、不修改 `build_prompt.py`；仅借用解码后的 semantic dict |
| 共享底座 | 同一个 `sif_core.decode_bytes()`，同一份 v1 字节布局（magic / payload_len / CRC32） |
| 选择权 | 需要全量场景继续用 `prompt`；需要精确切片用 `ask` / `fastread`；两者可并存 |

selftest F7 用 `demo/sample.sif`、`demo/sample_ai.sif` 实测证明：`prompt` / `encode` / `decode` / `ai_decode` 四条原命令输出与 T9 基线逐字一致（不硬编码全量文本）。

---

## 七、诚实局限

| 局限 | 如实说明 |
|---|---|
| token 是估算 | CJK 1.5 / 其余 0.3 的近似，非真实 tokenizer；不得当作真实模型计费或上下文占用 |
| 示例语义非真实识别 | demo 全部识别字段均为「示例/虚构」，由 `extensions.x_demo_notice.data_status` 显式声明；输出首行即写明，不得引用为真实 AI 识别结果 |
| 不接任何真实 API | 全链路纯字符串拼装 + 标准库；无网络请求、无凭据读取、无模型调用 |
| 关键词规则非语义理解 | `classify_intent` 是关键词匹配，不是 NLP 模型；歧义问句可能误判，无法判定才回退 `all`；用户可用 `all` 或多个意图交叉验证 |
| 口语覆盖有限（已量化） | 关键词规则对口语问法覆盖有限，本轮已按 QA-FR-001 补入中英文口语同义词（如「几个」「谁画的」「写的啥字」「上面吗」「可信吗」「讲讲」等），并实测 10 条口语问句全命中；仍未覆盖的问法安全降级 `all`——返回全量、**不答错、仅多耗 token**，不会误切成错误的小切片 |
| 预算裁剪有下限 | 全部可裁项裁完仍超预算时会如实标注，不伪造达标 |
| 信任边界不变 | SIF v1 trailer 只有 CRC32，无签名；FastRead 不增加密码学保证，语义可被伪造的局限沿用 SPEC 第七节 |

---

## 八、叠加纪律与可逆性验证

| 验证项 | 方法 | 实测结果 |
|---|---|---|
| 移除 T2-FR 块后 selftest 还原 | 定位 `T2-FR BEGIN/END` marker 切片后 sha256 | `7e89d4b3e5c445fbab874e44bc78cca467c5740ad2319c3a2f91ea603e3e77b7`（改动前基线） |
| 移除 T2-WM 块后 selftest 不变 | 同上（历史断言） | `e14b311c949e2d729a9a1a8a42b390dbf562ee4b05c15655ca6fadd0ebc18066` |
| 移除 T2-AI 块后 selftest 不变 | 同上（历史断言） | `7efb52f77405111ccbf65e9941031988c28ad3100393f464e7372d752128ab80` |
| 移除 T2-WM-CLI 区后 CLI 不变 | 逐行剔除 `T2-WM-CLI BEGIN/END` 区后 sha256 | `39b250c41585302931f3f27646202205bb2ef02b5eb7364d725a306cbcdeea6b` |
| 核心文件零改动 | shell sha256sum | `sif_core.py` = `e7d8962f…9eed`；`build_prompt.py` = `0d1cf56c…3788c`；`SPEC.md` = `f8a5260c…c61e` |

> 实现说明：为保持上表两条历史 CLI/selftest 哈希断言成立，新增的 `T2-FR` 与 `T2-FR-CLI` 块**内嵌在既有 `T2-WM` / `T2-WM-CLI` 增量区内部**（T2-WM 又嵌在 T2-AI 内）。这样历史重建逻辑剔除大区时新块一并剔除，哈希不变；单独剔除本块则回到改动前基线。这是「叠加不覆盖」的可逆性代价，未修改任何历史断言字节。

---

## 九、子会话台账

本轮未开子会话（主通道直接实现，无降级、无 spawn）。
