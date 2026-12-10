# T17 — 512×512 高清 SIF 示例与查看器 HD 版规范

- 文档生成时间（shell `date -Iseconds` 实取）：`2026-12-10T08:08:30+08:00`
- 性质：**纯叠加增量**。本轮只新增独立 demo 文件与派生 HTML，未修改任何既有文件、未新增 SIF 块、未改动核心与历史断言。
- 时间戳口径：所有时间均来自 shell `date -Iseconds`；所有哈希均来自磁盘实测（`sha256sum` / `hashlib.sha256`），不使用任务快照代替。

## 1. 需求—实现映射表

| 编号 | 需求 | 实现 | 可复算证据 |
|---|---|---|---|
| R1 | 高清示例：512×512 底图 + 对应语义的 SIF | 新增 `demo/semantic_hd.json`、`demo/sample_hd.sif` | `python viewer/make_hd_sample.py` 输出 `写入 demo/semantic_hd.json = 5638 B`、`写入 demo/sample_hd.sif = 6394 B`；`decode_bytes` 反查 512×512、5 个 bbox |
| R2 | 派生规则：`coords_norm` 不变、`coords_px` ×8、`image_ref` 三项更新 | 由 `demo/semantic.json` 用 Python 读 JSON 后修改，追加 `x_hd_notice`，不改 `x_demo_notice` | 脚本逐项断言 5 个 bbox / 20 个 `coords_px`，`coords_norm` 深比较相等，`validate_semantic(...) == []`；PIL 验证 `base512.resize(64,64,NEAREST)` 与 `base.png` 逐像素相同 |
| R3 | HD 按钮：查看器新增第三个内置示例按钮 | 从面板版派生 `viewer/sif_viewer_hd.html`：新增 `#demoHdBtn`、`DEMOS.sample_hd`、`loadDemo` label 分支、init 监听 | `python viewer/make_hd_variant.py` 输出 `difflib 非相等 hunk 数 = 4`；反向重建逐字节等于面板版 |
| R4 | 面板通道保留：不得退化成原版 | HD 版从 `sif_viewer_panel.html` 派生，Base64 粘贴区与两个原按钮原样保留 | `b64Panel=1`、`b64Input=3`、`b64LoadBtn=2`（与面板版计数相同）；三错误态 / bbox 渲染 / 意图路由未触及 |
| R5 | 边界声明：示例虚构、非真实识别、无真实模型 API | `x_hd_notice.data_status="示例/虚构"`，`derived_from="demo/semantic.json"`；`x_demo_notice` 原样保留 | 见第 4 节；`DEMOS.sample_hd` 只是本地 base64 常量，无网络请求 |

## 2. 字节布局声明（未变）

SIF v1 布局保持不变，本轮**没有新增任何块、没有改动编解码器**：

```
image_bytes || magic(8B: 895349460D0A1A0A) || payload_len(4B 大端) || UTF-8 JSON || CRC32(4B 大端)
```

- 三类异常语义未变：`NotSIF` / `Corrupt` / `Schema`。
- `src/sif_core.py`、`src/sif_cli.py`、`src/selftest.py`、`SPEC.md` 等既有文件的 SHA256 逐字不变（见第 6 节）。
- `demo/sample.sif`、`demo/sample_ai.sif` 的历史哈希不变；历史重建哈希不失效。
- `DELIVERABLES_T15.sha256`、`DELIVERABLES_T16.sha256`、`data/T14`、`data/T15` 未碰；`demo/_qa_viewer/` 未碰。

## 3. 派生规则表

| 字段 | 基线值（demo/semantic.json） | HD 值（demo/semantic_hd.json） | 规则 |
|---|---|---|---|
| `image_ref.width` | 64 | 512 | 更新 |
| `image_ref.height` | 64 | 512 | 更新 |
| `image_ref.sha256` | `622cbd8d…c708e`（base.png） | `59ecdd0e9a6d35f5f2d5f5ec06bb0ea896e349f81174905553f40203af42584c`（base512.png） | 由磁盘 `sha256sum demo/base512.png` 实测写入 |
| `image_ref.uri` | `demo/base.png` | `demo/base512.png` | 更新 |
| `image_ref.format` | `png` | `png` | 原样 |
| 所有 `bbox_2d.coords_norm` | 例如 cup `[0.1,0.11,0.85,0.73]` | 完全相同 | **一个字节都不改**，深比较断言 |
| 所有 `bbox_2d.coords_px` | 例如 cup `[6,7,55,47]` | `[48,56,440,376]` | 每个数 `round(v*8)`，整数精确乘 |
| `caption` / 类别 / 置信度 / OCR 文本 / `visual_style` / `spatial_relations` / `depth` / `x_demo_notice` | 原值 | 原值 | 逐字段断言保留 |
| `extensions.x_hd_notice` | 不存在 | 新增（追加，不覆盖） | `data_status="示例/虚构"`、`derived_from="demo/semantic.json"` |

5 个 bbox 实测映射：

| id | coords_px 64×64 | coords_px 512×512 |
|---|---|---|
| obj-cup-01 | `[6,7,55,47]` | `[48,56,440,376]` |
| obj-table-01 | `[0,43,63,63]` | `[0,344,504,504]` |
| obj-saucer-01 | `[11,44,51,52]` | `[88,352,408,416]` |
| txt-01 | `[19,22,32,29]` | `[152,176,256,232]` |
| txt-02 | `[22,32,35,39]` | `[176,256,280,312]` |

## 4. 示例虚构与非真实识别声明

- 本轮所有语义字段（类别、坐标、置信度、OCR 文字、颜色、关系、风格）均为**示例/虚构**，仅用于演示 SIF v1 格式与读取流程，**不代表任何真实 AI 识别结果**。
- `demo/semantic_hd.json` 是 `demo/semantic.json` 的派生示例，不是新的识别输出；底图 `base512.png` 由 `base.png` 做 8× 最近邻放大得到，不含新增真实细节。
- token 压缩比为**估算口径**；本轮未接入、未调用任何真实大模型 API。
- 查看器中的 `DEMOS.sample_hd` 是本地 base64 字符串常量，解码后即磁盘上的 `demo/sample_hd.sif`，无网络请求、无上传。

## 5. 复现命令（在项目根目录执行）

```bash
# 1) 派生 HD 语义与 SIF（读磁盘注入，不手写 base64/哈希）
python viewer/make_hd_sample.py

# 2) 从面板版精确派生 HD 查看器（4 处锚点唯一断言 + 反向重建证明）
python viewer/make_hd_variant.py

# 3) 核心自测（预期 EXIT=0，[PASS]=47）
python src/selftest.py

# 4) 新增文件清单校验（预期全部 OK）
sha256sum -c DELIVERABLES_T17.sha256

# 5) 基线未变复核（10 个文件，结果应与任务书基线逐字相同）
sha256sum src/sif_core.py src/sif_cli.py src/selftest.py SPEC.md \
  demo/sample.sif demo/sample_ai.sif data/T13_验收报告.md \
  viewer/sif_viewer.html viewer/sif_viewer_panel.html
```

## 6. 新增文件清单（磁盘实测）

| 文件 | 字节（`wc -c`） | 行数（`wc -l`） | SHA256（实测） |
|---|---|---|---|
| `demo/semantic_hd.json` | 5638 | 235 | `b1aefd9303ded11ad03ef4a018e0027f9091a729947a340e1ed670e945c54e0e` |
| `demo/sample_hd.sif` | 6394 | 6（二进制，行数无语义） | `1051537774e7b5369d100659d6dc0df83fb4cb477269be144f66a4a7fe175363` |
| `viewer/sif_viewer_hd.html` | 77101 | 1008 | `6051ebe3f30203673255033995ab70b7bbfe46079757387770947c201fa655b0` |
| `viewer/make_hd_sample.py` | 6234 | 132 | `956b73da4514a6b674ac45c8cc1e23b69736c00cad7a7bf9050df23dd54cc5cb` |
| `viewer/make_hd_variant.py` | 5676 | 120 | `23f33a1311f34220863f12a08306e95f3c854fc3fce0f7a549f109e29dda4a0f` |
| `data/T17_HD示例规范.md` | 7552 | 101 | 见 `DELIVERABLES_T17.sha256`（避免文档自引用哈希的循环依赖） |

完整、可机读的哈希清单见 `DELIVERABLES_T17.sha256`（由 `sha256sum` 实测生成，禁止手写）。

## 7. 已知边界

1. **8× 像素放大不会增加真实细节**：`base512.png` 是 `base.png` 的最近邻放大，只是更大的演示画布；高清画布 **不等于** 更高的识别精度或更细的 bbox 定位能力。
2. `coords_px ×8` 是几何换算而非重新标注；`coords_norm` 复用意味着相对位置与基线完全一致。
3. WorkBuddy 预览面板 iframe 沙箱会拦截 `<input type=file>` 对话框，因此 HD 版保留 Base64 粘贴通道；如需加载本地文件，请在本地浏览器打开 HTML 或使用粘贴通道。
4. 本轮**未做**视觉审美评判与独立验收：查看器在预览面板中的实际渲染效果需由视觉/QA 角色确认；本文只声明文件与字节层面的事实。
5. 事实与推测分离：以上字节数、哈希、计数、断言输出均为磁盘实测事实；"在预览面板里显示效果更好"属于目标预期，不是本文件已验证的结论。
