use sif_core::json::{dumps, parse};
use sif_core::{
    all_categories_prompt, apply_object_parts, check_object_parts, object_parts_prompt,
    crc32, crop_image_bytes_with_history, decode_any_bytes, decode_bytes, decode_video_bytes,
    ai_refill_prompt, ai_semantic_prompt, encode_ai_generated_bytes, encode_ai_semantic,
    encode_bytes, encode_json, encode_video_bytes, export_svg_bytes,
    flip_image_bytes_with_history, has_video_semantics, image_dimensions, import_svg_bytes,
    inspect_bytes, rescale_image_bytes_with_history, rotate_image_bytes_with_history, sha256_hex,
    sync_check, sync_update, update_semantic_bytes_with_history, validate_semantic,
    AiGenerationOptions, AiSemanticEncodingOptions, AiSemanticPromptOptions, HistoryPolicy,
    SifMagic, SvgExportOptions, SvgImportOptions, SyncUpdateOptions, MAGIC, OBJECT_PART_ALIASES,
    OBJECT_PART_DICT, OBJECT_PARTS_DICT_VERSION, VIDEO_MAGIC,
};
use std::fs;
use std::hint::black_box;
use std::path::PathBuf;
use std::process::Command;
use std::time::Instant;

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.is_empty() || matches!(args[0].as_str(), "help" | "--help" | "-h") {
        print_help();
        return;
    }
    let command = args[0].as_str();
    let result = match command {
        "encode" => cmd_encode(&args),
        "edit" => cmd_edit(&args),
        "compose" => cmd_compose(&args),
        "ai-gen" => cmd_ai_gen(&args),
        "ai-prompt" => cmd_ai_prompt(&args),
        "ai-semantic" => cmd_ai_semantic(&args),
        "ai-refill" => cmd_ai_refill(&args),
        "parts" => cmd_parts(&args),
        "export-svg" => cmd_export_svg(&args),
        "import-svg" => cmd_import_svg(&args),
        "sync-check" => cmd_sync_check(&args),
        "sync-update" => cmd_sync_update(&args),
        "hash" => cmd_hash(&args),
        "video2sifv" => cmd_encode_video(&args),
        "decode" => cmd_decode(&args),
        "sifv2video" => cmd_decode_video(&args),
        "validate" => cmd_validate(&args),
        "info" => cmd_info(&args),
        "recognize" => cmd_recognize(&args),
        "bench" => cmd_bench(&args),
        "selftest" => cmd_selftest(),
        other => Err(format!("未知命令：{other}（用 help 查看用法）")),
    };
    if let Err(message) = result {
        eprintln!("错误：{message}");
        std::process::exit(1);
    }
}

fn print_help() {
    println!(
        "sif-core 0.1.0 — SIF / SIFv 零依赖 Rust 库/CLI\n\n\
用法：\n\
  sif encode      --input <图片> --semantic <语义.json> --output <输出.sif>\n\
  sif decode      --sif <输入.sif> [--image-out <文件>] [--semantic-out <文件>]\n\
  sif edit        <操作> --sif <输入.sif> [--image <新底图>] --output <输出.sif> [--history last|full|none] [选项]\n\
                  操作: rescale (--width --height) | crop (--window x0,y0,x1,y1 [--width --height])\n\
                        | rotate (--deg 90|180|270) | flip (--axis h|v)\n\
                        | update (--patch <补丁.json>)   [--note <说明>]\n\
  sif compose     --inputs <a.sif,b.sif,...> --output <合成.sif>
                  [--image <已拼贴底图> --layout <列x行>] [--history last|full|none] [--note <说明>]\n\
  sif ai-gen      把任意大模型生成的图片 + 生成意图封装成 .sif（库不生成图片、不接 API）\n\
                  --image <图片> | --image-base64 <base64>  --prompt <提示词> --model <名字> --model-version <版本>\n\
                  --output <输出.sif> [--negative-prompt <文本>] [--seed <整数>] [--sampler <名>]\n\
                  [--steps <整数>] [--cfg-scale <数>] [--data-status real|example] [--source-uri <标识>]\n\
                  [--generation-time <ISO8601>]   缺省时 shell date -Iseconds 实取\n\
  sif ai-prompt    输出给生图模型的完整语义自报提示词 [--prompt <生成意图>] [--category <类别约束>] [--out <文件>]\n\
  sif ai-semantic  生图模型自报语义 → .sif（库不生图、不识别图，模型字段原样保留）\n\
                  --image <图片> --semantic <模型语义.json> --output <输出.sif> --data-status real|example\n\
                  [--prompt <生成意图> --model <名> --model-version <版本>] [--source-uri <标识>]\n\
                  [--negative-prompt <文本>] [--seed <整数>] [--sampler <名>] [--steps <整数>]\n\
                  [--cfg-scale <数>] [--generation-time <ISO8601>]\n\
  sif ai-refill    读软校验报告生成部件补填提示词 --semantic <语义.json> [--out <文件>] [--report <报告.json>]\n\
  sif parts list                    列出对象分类部件字典（必需/可选/别名）\n\
  sif parts check --sif <输入> [--out <报告.json>]   独立软校验：只警告、不拒绝编码\n\
  sif parts prompt [--category <类别>]   输出部件标注提示词（缺省输出全表）\n\
  sif parts apply --sif <输入> --object-id <id> --part <部位>=<值> [--part ...] --output <输出.sif>\n\
  sif export-svg  --sif <输入.sif> --out <输出.svg> [--embed-image] [--exported-at <ISO8601>]\n\
  sif import-svg  --svg <输入.svg> --out <输出.sif> [--image <底图>] [--no-embed] [--imported-at <ISO8601>]\n\
                  内嵌底图时 --image 可省；--no-embed 表示忽略 SVG 内嵌底图，必须给 --image。\n\
  sif sync-check  --sif <输入.sif> --image <改后图> [--out <报告.json>]  （只读 sha256 + 尺寸双比对）\n\
  sif sync-update --sif <输入.sif> --image <改后图> --semantic <新语义.json> --output <输出.sif>\n\
                  [--note <说明>] [--history last|full|none] [--data-status real|example]\n\
                  [--model <名>] [--model-version <版本>] [--time <ISO8601>]\n\
  sif hash        --input <文件>            \n\
  sif validate    --semantic <语义.json>\n\
  sif info        --sif <输入.sif|--sifv 输入.sifv>\n\
  sif recognize   --sifv <输入.sifv> [--at <秒> | --frame <帧号>] [--out <文件.json>]\n\
  sif bench       --sif <输入.sif> [--iterations 1000]\n\
  sif selftest\n\n\
视频（SIFv，推荐 .sifv）：\n\
  sif video2sifv  --video <视频> --semantic <语义.json> --output <输出.sifv> [--frames <帧索引.json> [--frame-sampling <采样说明.json>]]\n\
  sif sifv2video  --sifv <输入.sifv> --output <视频文件>\n\n\
说明：\n\
  - 图片 magic = 895349460D0A1A0A (.sif)；视频 magic = 895349560D0A1A0A (.sifv)。\n\
  - decode 只认 SIF，天然拒绝 .sifv；库层双 magic，CLI 对外只认 .sifv。\n\
  - sifv2video 走视频语义校验：缺 x_video_semantics 即拒绝、不落盘。\n\
  - --output 可显式指定任意文件名；推荐图片用 .sif、视频用 .sifv。\n\
  - edit --history：last=只留当前画面同步记录（默认，体积恒定）；full=保留全部（旧行为）；none=不写历史。\n\
  - compose：多张 .sif 合成一张，采用不重叠独立槽位；不给 --image 时只合并语义、沿用首图底图，不做像素覆盖。\n\
  - compose --layout 列x行 必须与 --image 同给；库只重算 bbox 坐标，不解码/拼贴像素。\n\
  - export-svg/import-svg：SVG 仅作可视化交换层，语义层仍是 .sif trailer JSON，不做替换。\n\
  - sync-check：只读三态 match/mismatch/unknown；库不推断内容语义，几何改动走既有图操作。\n\
  - sync-update：data_status/model/model-version 必填，不许占位冒充；--time 缺省 date -Iseconds 实取。\n\
  - ai-semantic：objects/bbox 为生图模型自报估计，非视觉检测结果；data_status 必须显式声明。\n"
    );
}

fn arg(args: &[String], key: &str) -> Result<String, String> {
    args.iter()
        .position(|a| a == key)
        .and_then(|i| args.get(i + 1))
        .cloned()
        .filter(|v| !v.starts_with("--"))
        .ok_or_else(|| format!("缺少参数 {key}"))
}

fn optional_arg(args: &[String], key: &str) -> Option<String> {
    args.iter()
        .position(|a| a == key)
        .and_then(|i| args.get(i + 1))
        .cloned()
        .filter(|v| !v.starts_with("--"))
}

/// 收集可重复出现的参数（如 --part），按出现顺序返回。
fn arg_values(args: &[String], key: &str) -> Vec<String> {
    let mut values = Vec::new();
    let mut index = 0;
    while index < args.len() {
        if args[index] == key {
            if let Some(value) = args.get(index + 1) {
                if !value.starts_with("--") {
                    values.push(value.clone());
                    index += 2;
                    continue;
                }
            }
        }
        index += 1;
    }
    values
}

fn read_bytes(path: &str) -> Result<Vec<u8>, String> {
    fs::read(path).map_err(|e| format!("读取 {path} 失败：{e}"))
}

fn write_bytes(path: &str, data: &[u8]) -> Result<(), String> {
    if let Some(parent) = PathBuf::from(path).parent() {
        if !parent.as_os_str().is_empty() && !parent.exists() {
            fs::create_dir_all(parent).map_err(|e| format!("创建目录失败：{e}"))?;
        }
    }
    fs::write(path, data).map_err(|e| format!("写入 {path} 失败：{e}"))
}

/// CLI 层共用护栏：旧 .sif 视频（SIF magic + 视频语义）对所有 CLI 入口一律拒绝。
/// 库层双 magic 解码能力不受影响；纯图片 .sif、正常 .sifv、非 SIF 文件均不拦。
fn reject_legacy_video_input(bytes: &[u8], label: &str) -> Result<(), String> {
    if let Ok((_, semantic, kind)) = decode_any_bytes(bytes) {
        if kind == SifMagic::Image && has_video_semantics(&semantic) {
            return Err(format!(
                "{label} 是旧 .sif 视频（magic {}，含视频语义），旧视频命令已移除；请使用 .sifv 视频（magic {}）",
                SifMagic::Image.hex(),
                SifMagic::Video.hex()
            ));
        }
    }
    Ok(())
}

fn cmd_encode(args: &[String]) -> Result<(), String> {
    let input = arg(args, "--input")?;
    let semantic_path = arg(args, "--semantic")?;
    let output = arg(args, "--output")?;
    let base = read_bytes(&input)?;
    let semantic_text = fs::read_to_string(&semantic_path)
        .map_err(|e| format!("读取 {semantic_path} 失败：{e}"))?;
    let encoded = encode_json(&base, &semantic_text).map_err(|e| e.to_string())?;
    write_bytes(&output, &encoded)?;
    println!(
        "ENCODE OK  base={}B payload={}B total={}B -> {}",
        base.len(),
        encoded.len() - base.len() - sif_core::TRAILER_OVERHEAD,
        encoded.len(),
        output
    );
    Ok(())
}

fn cmd_edit(args: &[String]) -> Result<(), String> {
    let op = args.get(1).ok_or_else(|| "edit 缺少操作名（rescale/crop/rotate/flip/update）".to_string())?;
    let input = arg(args, "--sif")?;
    let output = arg(args, "--output")?;
    let note = optional_arg(args, "--note");
    // 历史策略：默认 last（只保留与当前画面同步的一条记录）；full/none 可选
    let policy = match optional_arg(args, "--history") {
        Some(h) => HistoryPolicy::parse(&h).map_err(|e| e.to_string())?,
        None => HistoryPolicy::Last,
    };
    let old = read_bytes(&input)?;
    reject_legacy_video_input(&old, &input)?;

    let encoded = match op.as_str() {
        "update" => {
            let patch_path = arg(args, "--patch")?;
            let patch_text = fs::read_to_string(&patch_path)
                .map_err(|e| format!("读取 {patch_path} 失败：{e}"))?;
            let patch = parse(&patch_text).map_err(|e| format!("补丁 JSON 非法：{e}"))?;
            update_semantic_bytes_with_history(&old, &patch, note.as_deref(), policy)
                .map_err(|e| e.to_string())?
        }
        "rescale" | "crop" | "rotate" | "flip" => {
            let image_path = arg(args, "--image")?;
            let new_base = read_bytes(&image_path)?;
            let note_ref = note.as_deref();
            match op.as_str() {
                "rescale" => {
                    let w: u32 = arg(args, "--width")?.parse().map_err(|_| "--width 必须是正整数".to_string())?;
                    let h: u32 = arg(args, "--height")?.parse().map_err(|_| "--height 必须是正整数".to_string())?;
                    rescale_image_bytes_with_history(&old, &new_base, w, h, note_ref, policy)
                        .map_err(|e| e.to_string())?
                }
                "crop" => {
                    let win = arg(args, "--window")?;
                    let parts: Vec<&str> = win.split(',').map(|s| s.trim()).collect();
                    if parts.len() != 4 {
                        return Err("--window 必须是 x0,y0,x1,y1 四个归一化数字".to_string());
                    }
                    let mut nums = [0.0f64; 4];
                    for (i, p) in parts.iter().enumerate() {
                        nums[i] = p.parse().map_err(|_| format!("--window 第 {} 个值非法", i + 1))?;
                    }
                    let (dw, dh, _) = image_dimensions(&new_base).map_err(|e| e.to_string())?;
                    let w: u32 = optional_arg(args, "--width")
                        .map(|v| v.parse().map_err(|_| "--width 必须是正整数".to_string()))
                        .transpose()?
                        .unwrap_or(dw);
                    let h: u32 = optional_arg(args, "--height")
                        .map(|v| v.parse().map_err(|_| "--height 必须是正整数".to_string()))
                        .transpose()?
                        .unwrap_or(dh);
                    crop_image_bytes_with_history(&old, &new_base, nums, w, h, note_ref, policy)
                        .map_err(|e| e.to_string())?
                }
                "rotate" => {
                    let deg: i64 = arg(args, "--deg")?.parse().map_err(|_| "--deg 必须是 90/180/270".to_string())?;
                    if !matches!(deg, 90 | 180 | 270) {
                        return Err("--deg 只支持 90/180/270".to_string());
                    }
                    rotate_image_bytes_with_history(&old, &new_base, deg, note_ref, policy)
                        .map_err(|e| e.to_string())?
                }
                "flip" => {
                    let axis = arg(args, "--axis")?;
                    if axis != "h" && axis != "v" {
                        return Err("--axis 只支持 h 或 v".to_string());
                    }
                    flip_image_bytes_with_history(&old, &new_base, &axis, note_ref, policy)
                        .map_err(|e| e.to_string())?
                }
                _ => unreachable!(),
            }
        }
        other => return Err(format!("未知 edit 操作：{other}")),
    };
    write_bytes(&output, &encoded)?;
    println!(
        "EDIT {op} OK  total={}B history={} -> {}",
        encoded.len(),
        match policy {
            HistoryPolicy::Last => "last",
            HistoryPolicy::Full => "full",
            HistoryPolicy::None => "none",
        },
        output
    );
    Ok(())
}

/// 多张 .sif 合成一张：不重叠、按独立槽位排布；库层不解码/覆盖像素。
fn cmd_compose(args: &[String]) -> Result<(), String> {
    let list = arg(args, "--inputs")?;
    let paths: Vec<&str> = list
        .split(|c: char| c == ',' || c.is_whitespace())
        .filter(|s| !s.is_empty())
        .collect();
    if paths.is_empty() {
        return Err("--inputs 至少需要一个 .sif 路径".to_string());
    }
    let output = arg(args, "--output")?;
    let policy = match optional_arg(args, "--history") {
        Some(h) => HistoryPolicy::parse(&h).map_err(|e| e.to_string())?,
        None => HistoryPolicy::Last,
    };
    let composed_base = match optional_arg(args, "--image") {
        Some(path) => Some(read_bytes(&path)?),
        None => None,
    };
    let (columns, rows) = match optional_arg(args, "--layout") {
        Some(layout) => {
            let parts: Vec<&str> = layout.split(['x', 'X']).collect();
            if parts.len() != 2 {
                return Err("--layout 格式必须是 列x行，例如 2x1".to_string());
            }
            let cols: usize = parts[0].trim().parse().map_err(|_| "--layout 列非法".to_string())?;
            let r: usize = parts[1].trim().parse().map_err(|_| "--layout 行非法".to_string())?;
            if cols == 0 || r == 0 {
                return Err("--layout 列和行必须是正整数".to_string());
            }
            if composed_base.is_none() {
                return Err("--layout 必须与 --image 同给：没有拼贴底图时不能改写 bbox 坐标".to_string());
            }
            (cols, r)
        }
        None => (0, 0),
    };

    let mut buffers: Vec<Vec<u8>> = Vec::with_capacity(paths.len());
    for path in &paths {
        let bytes = read_bytes(path)?;
        reject_legacy_video_input(&bytes, path)?;
        buffers.push(bytes);
    }
    let refs: Vec<&[u8]> = buffers.iter().map(|b| b.as_slice()).collect();
    let note = optional_arg(args, "--note");
    let options = sif_core::ComposeOptions {
        composed_base: composed_base.as_deref(),
        columns,
        rows,
        note: note.as_deref(),
        history: policy,
    };
    let encoded = sif_core::compose_image_bytes(&refs, &options).map_err(|e| e.to_string())?;
    write_bytes(&output, &encoded)?;
    println!(
        "COMPOSE OK inputs={} base={} layout={} total={}B history={} -> {}",
        paths.len(),
        if composed_base.is_some() { "provided" } else { "first" },
        if columns > 0 { format!("{columns}x{rows}") } else { "none".to_string() },
        encoded.len(),
        match policy {
            HistoryPolicy::Last => "last",
            HistoryPolicy::Full => "full",
            HistoryPolicy::None => "none",
        },
        output
    );
    Ok(())
}

/// 零依赖 base64 解码（标准字母表，允许空白与末尾 = padding）。用于接收大模型 API 常见的 base64 图片返回。
fn base64_decode(input: &str) -> Result<Vec<u8>, String> {
    fn val(b: u8) -> Option<u8> {
        match b {
            b'A'..=b'Z' => Some(b - b'A'),
            b'a'..=b'z' => Some(b - b'a' + 26),
            b'0'..=b'9' => Some(b - b'0' + 52),
            b'+' => Some(62),
            b'/' => Some(63),
            _ => None,
        }
    }
    let bytes: Vec<u8> = input.bytes().filter(|b| !b.is_ascii_whitespace()).collect();
    if !bytes.iter().all(|&b| val(b).is_some() || b == b'=') {
        return Err("base64 含非法字符".to_string());
    }
    let body: Vec<u8> = bytes.iter().copied().filter(|&b| b != b'=').collect();
    if body.len() % 4 == 1 {
        return Err("base64 长度非法".to_string());
    }
    let mut out = Vec::with_capacity(body.len() * 3 / 4);
    let mut buf = 0u32;
    let mut bits = 0u32;
    for b in body {
        buf = (buf << 6) | val(b).unwrap() as u32;
        bits += 6;
        if bits >= 8 {
            bits -= 8;
            out.push((buf >> bits) as u8);
            buf &= (1u32 << bits) - 1;
        }
    }
    Ok(out)
}

/// ISO8601 带时区：优先用调用方显式传入，缺省走 shell `date -Iseconds` 实取。
fn generation_time_or_now(args: &[String]) -> Result<String, String> {
    if let Some(t) = optional_arg(args, "--generation-time") {
        return Ok(t);
    }
    let out = Command::new("date")
        .arg("-Iseconds")
        .output()
        .map_err(|e| format!("无法实取系统时间（{e}），请显式传 --generation-time <ISO8601>"))?;
    if !out.status.success() {
        return Err("date -Iseconds 执行失败，请显式传 --generation-time <ISO8601>".to_string());
    }
    let text = String::from_utf8_lossy(&out.stdout).trim().to_string();
    if text.is_empty() {
        return Err("date -Iseconds 返回空，请显式传 --generation-time <ISO8601>".to_string());
    }
    Ok(text)
}

fn cmd_ai_gen(args: &[String]) -> Result<(), String> {
    let prompt = arg(args, "--prompt")?;
    let model_name = arg(args, "--model")?;
    let model_version = arg(args, "--model-version")?;
    let output = arg(args, "--output")?;
    let generation_time = generation_time_or_now(args)?;
    let data_status = optional_arg(args, "--data-status").unwrap_or_else(|| "real".to_string());

    // 图片二选一：本地文件或 base64（覆盖 API 常见返回形态）；都给时以 --image 优先。
    let image_bytes = if let Some(path) = optional_arg(args, "--image") {
        read_bytes(&path)?
    } else if let Some(b64) = optional_arg(args, "--image-base64") {
        base64_decode(&b64)?
    } else {
        return Err("缺少 --image <图片> 或 --image-base64 <base64>".to_string());
    };

    let seed = optional_arg(args, "--seed").map(|v| {
        v.parse::<i64>().map_err(|e| format!("--seed 必须是整数：{e}"))
    }).transpose()?;
    let steps = optional_arg(args, "--steps").map(|v| {
        v.parse::<i64>().map_err(|e| format!("--steps 必须是整数：{e}"))
    }).transpose()?;
    let cfg_scale = optional_arg(args, "--cfg-scale").map(|v| {
        v.parse::<f64>().map_err(|e| format!("--cfg-scale 必须是数字：{e}"))
    }).transpose()?;

    let negative_prompt = optional_arg(args, "--negative-prompt");
    let sampler = optional_arg(args, "--sampler");
    let source_uri = optional_arg(args, "--source-uri");
    let options = AiGenerationOptions {
        image_bytes: &image_bytes,
        prompt: &prompt,
        negative_prompt: negative_prompt.as_deref(),
        seed,
        model_name: &model_name,
        model_version: &model_version,
        sampler: sampler.as_deref(),
        steps,
        cfg_scale,
        generation_time: &generation_time,
        data_status: &data_status,
        source_uri: source_uri.as_deref(),
    };
    let encoded = encode_ai_generated_bytes(&options).map_err(|e| e.to_string())?;
    write_bytes(&output, &encoded)?;
    let payload = encoded.len() - image_bytes.len() - sif_core::TRAILER_OVERHEAD;
    println!(
        "AI-GEN OK  model={model_name}/{model_version}  data_status={data_status}  image={}B payload={}B total={}B  time={generation_time} -> {output}",
        image_bytes.len(),
        payload,
        encoded.len()
    );
    Ok(())
}

fn cmd_hash(args: &[String]) -> Result<(), String> {
    let input = arg(args, "--input")?;
    let data = read_bytes(&input)?;
    println!("{}  {}  {}B", sha256_hex(&data), input, data.len());
    Ok(())
}

fn cmd_encode_video(args: &[String]) -> Result<(), String> {
    let input = arg(args, "--video").or_else(|_| arg(args, "--input"))?;
    let semantic_path = arg(args, "--semantic")?;
    let output = arg(args, "--output")?;
    let base = read_bytes(&input)?;
    reject_legacy_video_input(&base, "video2sifv 输入")?;
    let semantic_text = fs::read_to_string(&semantic_path)
        .map_err(|e| format!("读取 {semantic_path} 失败：{e}"))?;
    let mut semantic = parse(&semantic_text)?;
    // 可选：叠加逐帧/抽帧信息（视频转 sifv 接口同时支持帧级语义）。
    // 不传 --frames 时行为与旧版完全一致，既有调用不受影响。
    let mut frame_count = 0usize;
    if let Some(frames_path) = optional_arg(args, "--frames") {
        let frames_text = fs::read_to_string(&frames_path)
            .map_err(|e| format!("读取 {frames_path} 失败：{e}"))?;
        let frames = parse(&frames_text)?;
        let sampling = match optional_arg(args, "--frame-sampling") {
            Some(sampling_path) => {
                let t = fs::read_to_string(&sampling_path)
                    .map_err(|e| format!("读取 {sampling_path} 失败：{e}"))?;
                parse(&t)?
            }
            None => sif_core::json::Value::Object(vec![
                ("mode".to_string(), sif_core::json::Value::String("sampled".to_string())),
                (
                    "notice".to_string(),
                    sif_core::json::Value::String("逐帧信息由调用方提供，库不执行视觉识别".to_string()),
                ),
            ]),
        };
        frame_count = frames.as_array().map_or(0, |a| a.len());
        sif_core::attach_frame_index(&mut semantic, sampling, frames).map_err(|e| e.to_string())?;
    }
    let encoded = encode_video_bytes(&base, &semantic).map_err(|e| e.to_string())?;
    write_bytes(&output, &encoded)?;
    println!(
        "ENCODE VIDEO OK  video={}B payload={}B total={}B magic={} frames={} -> {}",
        base.len(),
        encoded.len() - base.len() - sif_core::TRAILER_OVERHEAD,
        encoded.len(),
        SifMagic::Video.hex(),
        frame_count,
        output
    );
    Ok(())
}

fn cmd_decode(args: &[String]) -> Result<(), String> {
    let sif_path = arg(args, "--sif")?;
    let sif = read_bytes(&sif_path)?;
    reject_legacy_video_input(&sif, "decode 输入")?;
    let (image, semantic) = match decode_bytes(&sif) {
        Ok(decoded) => decoded,
        Err(err) => {
            // O2 诊断：确认是完整可解码的 SIV 文件后，给出明确指引；类型保护仍为 exit≠0。
            if let Ok((_, _, kind)) = decode_any_bytes(&sif) {
                if kind == SifMagic::Video {
                    return Err(format!(
                        "检测到 SIV magic（{}）的视频文件 .sifv，请用 sifv2video 解码；当前 decode 只接受 SIF 图片（原错误：{err}）",
                        SifMagic::Video.hex()
                    ));
                }
            }
            return Err(err.to_string());
        }
    };
    let image_out = optional_arg(args, "--image-out");
    let semantic_out = optional_arg(args, "--semantic-out");
    let image_target = image_out;

    if let Some(path) = &image_target {
        write_bytes(path, image)?;
    }
    if let Some(path) = &semantic_out {
        write_bytes(path, dumps(&semantic).as_bytes())?;
    }
    if image_target.is_none() && semantic_out.is_none() {
        println!("{}", dumps(&semantic));
    } else {
        println!(
            "DECODE OK  sif={}B image={}B payload={}B semantic_valid=PASS",
            sif.len(),
            image.len(),
            sif.len() - image.len() - sif_core::TRAILER_OVERHEAD
        );
    }
    Ok(())
}

fn cmd_decode_video(args: &[String]) -> Result<(), String> {
    let sifv_path = arg(args, "--sifv").or_else(|_| arg(args, "--sif"))?;
    let bytes = read_bytes(&sifv_path)?;
    let (video, semantic, magic) = decode_video_bytes(&bytes).map_err(|e| e.to_string())?;
    // CLI 层 magic gate：对外只认 .sifv（SIV），旧 .sif 视频即便有视频语义也拒绝导出。
    // 必须前置于 write_bytes，失败时绝对不落盘。库层双 magic 解码能力保持不变。
    if magic != SifMagic::Video {
        return Err(format!(
            "检测到旧 .sif 视频（magic {}），旧视频命令已移除；请使用 .sifv 视频（magic {}）",
            magic.hex(),
            SifMagic::Video.hex()
        ));
    }
    let output = arg(args, "--output").or_else(|_| arg(args, "--video-out"))?;
    let scene_count = semantic
        .get("extensions")
        .and_then(|e| e.get("x_video_semantics"))
        .and_then(|v| v.get("scenes"))
        .and_then(|s| s.as_array())
        .map_or(0, |a| a.len());
    write_bytes(&output, video)?;
    println!(
        "DECODE VIDEO OK  file={}B video={}B magic={} payload={}B scenes={} semantic_valid=PASS -> {}",
        bytes.len(),
        video.len(),
        magic.hex(),
        bytes.len() - video.len() - sif_core::TRAILER_OVERHEAD,
        scene_count,
        output
    );
    Ok(())
}

fn cmd_validate(args: &[String]) -> Result<(), String> {
    let path = arg(args, "--semantic")?;
    let text = fs::read_to_string(&path).map_err(|e| format!("读取 {path} 失败：{e}"))?;
    let value = parse(&text)?;
    let errors = validate_semantic(&value);
    if errors.is_empty() {
        println!("VALIDATE PASS  {path}");
        Ok(())
    } else {
        Err(format!("VALIDATE FAIL  {}\n  - {}", path, errors.join("\n  - ")))
    }
}

fn cmd_info(args: &[String]) -> Result<(), String> {
    let path = arg(args, "--sif").or_else(|_| arg(args, "--sifv"))?;
    let bytes = read_bytes(&path)?;
    let info = inspect_bytes(&bytes).map_err(|e| e.to_string())?;
    println!("文件        : {path}");
    println!("magic 类型  : {} ({})", info.magic.hex(), info.magic.label());
    println!("推荐扩展名  : {}", info.magic.extension());
    println!("总长度      : {} B", info.total_len);
    println!("底图/视频   : {} B", info.image_len);
    println!("语义 payload: {} B", info.payload_len);
    println!("固定开销    : {} B", sif_core::TRAILER_OVERHEAD);
    println!("CRC32       : {:08x} / {:08x}（一致）", info.stored_crc, info.computed_crc);
    println!("schema      : {}", info.schema_version);
    println!("caption     : {}", info.caption_short);
    Ok(())
}

/// 识别接口：只读 .sifv trailer 直接返回 AI 语义 JSON，不解码视频、不抽帧。
fn cmd_recognize(args: &[String]) -> Result<(), String> {
    let path = arg(args, "--sifv").or_else(|_| arg(args, "--input"))?;
    let bytes = read_bytes(&path)?;
    reject_legacy_video_input(&bytes, "recognize 输入")?;
    let value = match optional_arg(args, "--frame") {
        Some(frame) => {
            let frame_idx: usize = frame
                .parse()
                .map_err(|_| "--frame 必须是非负整数帧号".to_string())?;
            sif_core::recognize_video_frame(&bytes, Some(frame_idx), None).map_err(|e| e.to_string())?
        }
        None => match optional_arg(args, "--at") {
            Some(at) => {
                let t_s: f64 = at
                    .parse()
                    .map_err(|_| "--at 必须是非负秒数（例如 100 或 100.5）".to_string())?;
                sif_core::recognize_video_at(&bytes, t_s).map_err(|e| e.to_string())?
            }
            None => sif_core::recognize_video_bytes(&bytes).map_err(|e| e.to_string())?,
        },
    };
    let text = dumps(&value);
    match optional_arg(args, "--out") {
        Some(out) => {
            write_bytes(&out, text.as_bytes())?;
            println!("RECOGNIZE OK  file={}B payload={}B scenes={} -> {}", bytes.len(), text.len(), value.get("scenes").and_then(|s| s.as_array()).map_or(0, |a| a.len()), out);
        }
        None => println!("{text}"),
    }
    Ok(())
}

fn cmd_bench(args: &[String]) -> Result<(), String> {
    let path = arg(args, "--sif")?;
    let iterations: usize = match optional_arg(args, "--iterations") {
        Some(v) => v.parse().map_err(|_| "--iterations 必须是正整数".to_string())?,
        None => 1000,
    };
    if iterations == 0 {
        return Err("--iterations 必须大于 0".to_string());
    }
    let sif = read_bytes(&path)?;
    let (image, semantic) = decode_bytes(&sif).map_err(|e| e.to_string())?;
    let payload = dumps(&semantic);
    let payload = payload.as_bytes();

    for _ in 0..64 {
        black_box(encode_bytes(black_box(image), black_box(&semantic))).unwrap();
        black_box(decode_bytes(black_box(&sif))).unwrap();
        black_box(crc32(black_box(payload)));
    }

    let start = Instant::now();
    for _ in 0..iterations {
        let out = encode_bytes(black_box(image), black_box(&semantic)).unwrap();
        black_box(out.len());
    }
    let encode_time = start.elapsed();

    let start = Instant::now();
    for _ in 0..iterations {
        let (base, _) = decode_bytes(black_box(&sif)).unwrap();
        black_box(base.len());
    }
    let decode_time = start.elapsed();

    let start = Instant::now();
    for _ in 0..iterations {
        black_box(crc32(black_box(payload)));
    }
    let crc_time = start.elapsed();

    let semantic_text = std::str::from_utf8(payload).map_err(|e| e.to_string())?;
    let start = Instant::now();
    for _ in 0..iterations {
        black_box(parse(black_box(semantic_text))).unwrap();
    }
    let json_time = start.elapsed();

    let value = parse(semantic_text)?;
    let start = Instant::now();
    for _ in 0..iterations {
        black_box(validate_semantic(black_box(&value)));
    }
    let validate_time = start.elapsed();

    let report = |name: &str, elapsed: std::time::Duration| {
        let ns = elapsed.as_secs_f64() * 1e9 / iterations as f64;
        let mops = iterations as f64 / elapsed.as_secs_f64() / 1e6;
        println!("{name:<8} {ns:>12.3} ns/op   {mops:>10.3} Mops/s");
    };
    println!("样本        : {path}（{} B，{} 次，预热 64 次）", sif.len(), iterations);
    report("encode", encode_time);
    report("decode", decode_time);
    report("crc32", crc_time);
    report("json", json_time);
    report("validate", validate_time);
    Ok(())
}

/// T43：对象分类部件字典 / 独立软校验 / 提示词 / extensions.x_object_parts 写入。
fn cmd_parts(args: &[String]) -> Result<(), String> {
    match args.get(1).map(String::as_str).unwrap_or("") {
        "list" => {
            println!(
                "对象部件字典 v{}（{} 类，{} 条别名）",
                OBJECT_PARTS_DICT_VERSION,
                OBJECT_PART_DICT.len(),
                OBJECT_PART_ALIASES.len()
            );
            println!(
                "{:<12} {:<40} {:<32} {}",
                "类别", "必需部件", "可选部件", "别名"
            );
            for (category, required, optional) in OBJECT_PART_DICT {
                let aliases: Vec<&str> = OBJECT_PART_ALIASES
                    .iter()
                    .filter(|(_, target)| *target == *category)
                    .map(|(alias, _)| *alias)
                    .collect();
                println!(
                    "{:<12} {:<40} {:<32} {}",
                    category,
                    required.join(","),
                    optional.join(","),
                    aliases.join(",")
                );
            }
            Ok(())
        }
        "check" => {
            let path = arg(args, "--sif")?;
            let bytes = read_bytes(&path)?;
            let (_, semantic, magic) = decode_any_bytes(&bytes).map_err(|e| e.to_string())?;
            let report = check_object_parts(&semantic);
            let text = format!("{}\n", dumps(&report));
            match optional_arg(args, "--out") {
                Some(out) => {
                    write_bytes(&out, text.as_bytes())?;
                    println!(
                        "PARTS CHECK OK  sif={path} magic={} -> {out}  {}",
                        magic.hex(),
                        text.trim_end()
                    );
                }
                None => print!("{text}"),
            }
            Ok(())
        }
        "prompt" => {
            match optional_arg(args, "--category") {
                Some(category) => println!("{}", object_parts_prompt(&category)),
                None => println!("{}", all_categories_prompt()),
            }
            Ok(())
        }
        "apply" => {
            let path = arg(args, "--sif")?;
            let object_id = arg(args, "--object-id")?;
            let output = arg(args, "--output")?;
            let raw_parts = arg_values(args, "--part");
            if raw_parts.is_empty() {
                return Err("至少需要一组 --part <部位>=<值>；缺失部位请显式写 null".to_string());
            }
            let mut parts: Vec<(String, String)> = Vec::new();
            for raw in raw_parts {
                let (name, value) = raw.split_once('=').ok_or_else(|| {
                    format!("--part 必须是 <部位>=<值>：{raw}")
                })?;
                let name = name.trim();
                let value = value.trim();
                if name.is_empty() {
                    return Err("--part 部位名不能为空".to_string());
                }
                if value.is_empty() {
                    return Err(format!("--part {name} 的值不能为空；未知/缺失请显式写 null"));
                }
                parts.push((name.to_string(), value.to_string()));
            }

            let sif = read_bytes(&path)?;
            reject_legacy_video_input(&sif, "parts apply 输入")?;
            let (image, semantic) = decode_bytes(&sif).map_err(|e| e.to_string())?;
            let updated = apply_object_parts(&semantic, &object_id, &parts)
                .map_err(|e| e.to_string())?;
            let encoded = encode_bytes(image, &updated).map_err(|e| e.to_string())?;
            write_bytes(&output, &encoded)?;
            println!(
                "PARTS APPLY OK  object_id={object_id} parts={} -> {output}",
                parts.len()
            );
            Ok(())
        }
        other => Err(format!(
            "parts 子命令未知：{other}（可用 list / check / prompt / apply）"
        )),
    }
}

/// T46：输出给生图模型的完整语义自报提示词契约。
fn cmd_ai_prompt(args: &[String]) -> Result<(), String> {
    let intent = optional_arg(args, "--prompt");
    let category = optional_arg(args, "--category");
    let options = AiSemanticPromptOptions {
        generation_intent: intent.as_deref(),
        category_hint: category.as_deref(),
    };
    let text = ai_semantic_prompt(&options);
    match optional_arg(args, "--out").or_else(|| optional_arg(args, "--output")) {
        Some(path) => {
            write_bytes(&path, text.as_bytes())?;
            println!("AI PROMPT OK  bytes={} -> {path}", text.len());
        }
        None => print!("{text}"),
    }
    Ok(())
}

/// T46：把生图模型自报语义经硬校验后封装为 `.sif`，模型字段原样保留。
fn cmd_ai_semantic(args: &[String]) -> Result<(), String> {
    let image_path = arg(args, "--image")?;
    let semantic_path = arg(args, "--semantic")?;
    let output = arg(args, "--output").or_else(|_| arg(args, "--out"))?;
    let image = read_bytes(&image_path)?;
    let semantic_text = fs::read_to_string(&semantic_path)
        .map_err(|e| format!("读取 {semantic_path} 失败：{e}"))?;

    let prompt = optional_arg(args, "--prompt");
    let model_name = optional_arg(args, "--model");
    let model_version = optional_arg(args, "--model-version");
    let data_status = optional_arg(args, "--data-status");
    let source_uri = optional_arg(args, "--source-uri");
    let negative_prompt = optional_arg(args, "--negative-prompt");
    let sampler = optional_arg(args, "--sampler");
    let generation_time = generation_time_or_now(args)?;
    let seed = optional_arg(args, "--seed")
        .map(|v| v.parse::<i64>().map_err(|e| format!("--seed 必须是整数：{e}"))).transpose()?;
    let steps = optional_arg(args, "--steps")
        .map(|v| v.parse::<i64>().map_err(|e| format!("--steps 必须是整数：{e}"))).transpose()?;
    let cfg_scale = optional_arg(args, "--cfg-scale")
        .map(|v| v.parse::<f64>().map_err(|e| format!("--cfg-scale 必须是数字：{e}"))).transpose()?;

    let options = AiSemanticEncodingOptions {
        prompt: prompt.as_deref().unwrap_or(""),
        model_name: model_name.as_deref().unwrap_or(""),
        model_version: model_version.as_deref().unwrap_or(""),
        data_status: data_status.as_deref().unwrap_or(""),
        generation_time: &generation_time,
        negative_prompt: negative_prompt.as_deref(),
        seed,
        sampler: sampler.as_deref(),
        steps,
        cfg_scale,
        source_uri: source_uri.as_deref(),
    };
    let encoded = encode_ai_semantic(&image, &semantic_text, &options).map_err(|e| e.to_string())?;
    let payload = encoded.len() - image.len() - sif_core::TRAILER_OVERHEAD;
    write_bytes(&output, &encoded)?;
    println!(
        "AI SEMANTIC OK  image={}B payload={}B total={}B magic={} status={} time={} -> {}",
        image.len(), payload, encoded.len(), SifMagic::Image.hex(),
        data_status.as_deref().unwrap_or("(未声明)"), generation_time, output
    );
    Ok(())
}

/// T46：由 check_object_parts 报告生成回喂提示词；--report 可选落盘报告原文。
fn cmd_ai_refill(args: &[String]) -> Result<(), String> {
    let path = arg(args, "--semantic")?;
    let text = fs::read_to_string(&path)
        .map_err(|e| format!("读取 {path} 失败：{e}"))?;
    let semantic = parse(&text)?;
    let report = check_object_parts(&semantic);
    let prompt = ai_refill_prompt(&semantic, &report);
    if let Some(report_path) = optional_arg(args, "--report") {
        write_bytes(&report_path, format!("{}\n", dumps(&report)).as_bytes())?;
    }
    match optional_arg(args, "--out").or_else(|| optional_arg(args, "--output")) {
        Some(out) => {
            write_bytes(&out, prompt.as_bytes())?;
            println!(
                "AI REFILL OK  status={} bytes={} -> {out}",
                report.get("status").and_then(|v| v.as_str()).unwrap_or("unknown"),
                prompt.len()
            );
        }
        None => print!("{prompt}"),
    }
    Ok(())
}

/// SVG 桥接时间戳：与 generation_time_or_now 同一口径，用 shell `date -Iseconds` 实取。
fn timestamp_now() -> Result<String, String> {
    let out = Command::new("date")
        .arg("-Iseconds")
        .output()
        .map_err(|e| format!("无法实取系统时间（{e}），请显式传 --exported-at / --imported-at"))?;
    if !out.status.success() {
        return Err("date -Iseconds 执行失败，请显式传时间戳".to_string());
    }
    let text = String::from_utf8_lossy(&out.stdout).trim().to_string();
    if text.is_empty() || !text.contains('T') {
        return Err("date -Iseconds 返回空或非 ISO8601，请显式传时间戳".to_string());
    }
    Ok(text)
}

/// SIF → 可视化 SVG：语义层仍是 trailer JSON，SVG 只做展示交换。
fn cmd_export_svg(args: &[String]) -> Result<(), String> {
    let input = arg(args, "--sif")?;
    let output = arg(args, "--out").or_else(|_| arg(args, "--output"))?;
    let bytes = read_bytes(&input)?;
    reject_legacy_video_input(&bytes, &input)?;
    let exported_at = match optional_arg(args, "--exported-at") {
        Some(value) => value,
        None => timestamp_now()?,
    };
    let embed = args.iter().any(|a| a == "--embed-image");
    let options = SvgExportOptions { embed_image: embed, exported_at: Some(&exported_at) };
    let svg = export_svg_bytes(&bytes, &options).map_err(|e| e.to_string())?;
    write_bytes(&output, &svg)?;
    println!(
        "EXPORT SVG OK  sif={}B svg={}B embed={} time={} -> {}",
        bytes.len(), svg.len(), embed, exported_at, output
    );
    Ok(())
}

/// SVG → SIF：从 data-* 反解语义并 encode_bytes；缺底图或必备字段则报错、不落盘。
fn cmd_import_svg(args: &[String]) -> Result<(), String> {
    let svg_path = arg(args, "--svg")?;
    let output = arg(args, "--out").or_else(|_| arg(args, "--output"))?;
    let svg = read_bytes(&svg_path)?;
    let image = match optional_arg(args, "--image") {
        Some(path) => Some(read_bytes(&path)?),
        None => None,
    };
    let no_embed = args.iter().any(|a| a == "--no-embed");
    let imported_at = match optional_arg(args, "--imported-at") {
        Some(value) => value,
        None => timestamp_now()?,
    };
    let options = SvgImportOptions {
        embed_image: !no_embed,
        imported_at: Some(&imported_at),
        verify_image_sha256: false,
    };
    let encoded = import_svg_bytes(&svg, image.as_deref(), &options).map_err(|e| e.to_string())?;
    let info = inspect_bytes(&encoded).map_err(|e| e.to_string())?;
    write_bytes(&output, &encoded)?;
    println!(
        "IMPORT SVG OK  svg={}B sif={}B image={}B magic={} validate=PASS time={} -> {}",
        svg.len(), encoded.len(), info.image_len, SifMagic::Image.hex(), imported_at, output
    );
    Ok(())
}

/// T48：--time 缺省实取系统时间，与 generation_time_or_now / timestamp_now 同口径（date -Iseconds，带 T 与时区）。
fn sync_time_or_now(args: &[String]) -> Result<String, String> {
    if let Some(time) = optional_arg(args, "--time") {
        return Ok(time);
    }
    timestamp_now().map_err(|_| "无法实取系统时间，请显式传 --time <ISO8601>".to_string())
}

/// T48-T1：改图同步检查。报告 JSON 打印到 stdout，--out 可选落盘（UTF-8）；只读不重封装。
fn cmd_sync_check(args: &[String]) -> Result<(), String> {
    let sif_path = arg(args, "--sif")?;
    let image_path = arg(args, "--image")?;
    let sif = read_bytes(&sif_path)?;
    reject_legacy_video_input(&sif, "--sif")?;
    let image = read_bytes(&image_path)?;

    let report = sync_check(&sif, &image).map_err(|e| e.to_string())?;
    let text = format!("{}\n", dumps(&report));
    if let Some(out) = optional_arg(args, "--out") {
        write_bytes(&out, text.as_bytes())?;
    }
    print!("{text}");
    Ok(())
}

/// T48-T2：内容改动重封装。库成功返回后才写 --output；失败 exit 1 不落盘。
fn cmd_sync_update(args: &[String]) -> Result<(), String> {
    let sif_path = arg(args, "--sif")?;
    let image_path = arg(args, "--image")?;
    let semantic_path = arg(args, "--semantic")?;
    let output = arg(args, "--output")?;

    let sif = read_bytes(&sif_path)?;
    reject_legacy_video_input(&sif, "--sif")?;
    let image = read_bytes(&image_path)?;
    let semantic_text = fs::read_to_string(&semantic_path)
        .map_err(|e| format!("读取 {semantic_path} 失败：{e}"))?;

    let data_status = optional_arg(args, "--data-status");
    let model_name = optional_arg(args, "--model");
    let model_version = optional_arg(args, "--model-version");
    let history = optional_arg(args, "--history").unwrap_or_else(|| "last".to_string());
    let generation_time = sync_time_or_now(args)?;
    let note = optional_arg(args, "--note");
    let source_uri = optional_arg(args, "--source-uri");

    let options = SyncUpdateOptions {
        note: note.as_deref(),
        history: &history,
        data_status: data_status.as_deref().unwrap_or(""),
        generation_time: &generation_time,
        model_name: model_name.as_deref().unwrap_or(""),
        model_version: model_version.as_deref().unwrap_or(""),
        source_uri: source_uri.as_deref(),
    };
    let encoded = sync_update(&sif, &image, &semantic_text, &options).map_err(|e| e.to_string())?;
    let payload = encoded.len() - image.len() - sif_core::TRAILER_OVERHEAD;

    // 摘要取自真实产物：status 用同口径 sync_check 复核；synced_image_ref 读 x_sync。
    let status = sync_check(&encoded, &image)
        .ok()
        .and_then(|report| {
            report
                .get("status")
                .and_then(|value| value.as_str())
                .map(str::to_string)
        })
        .unwrap_or_else(|| "unknown".to_string());
    let synced_ref = decode_bytes(&encoded)
        .ok()
        .and_then(|(_, semantic)| {
            semantic
                .get("extensions")
                .and_then(|ext| ext.get("x_sync"))
                .and_then(|value| value.get("synced_image_ref"))
                .map(dumps)
        })
        .unwrap_or_else(|| "{}".to_string());

    write_bytes(&output, &encoded)?;
    println!(
        "SYNC UPDATE OK  status={} synced_image_ref={} image={}B payload={}B total={}B magic={} history={} data_status={} time={} -> {}",
        status, synced_ref, image.len(), payload, encoded.len(), SifMagic::Image.hex(),
        history, data_status.as_deref().unwrap_or("(未声明)"), generation_time, output
    );
    Ok(())
}

fn demo_path(name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../demo")
        .join(name)
}

fn cmd_selftest() -> Result<(), String> {
    assert_eq!(crc32(b"123456789"), 0xCBF4_3926);
    println!("PASS  CRC32 标准向量 123456789 = cbf43926");

    for name in ["sample.sif", "sample_video.sif"] {
        let path = demo_path(name);
        let bytes = read_bytes(path.to_str().unwrap())?;
        let (image, semantic) = decode_bytes(&bytes).map_err(|e| e.to_string())?;
        let rebuilt = encode_bytes(image, &semantic).map_err(|e| e.to_string())?;
        if rebuilt != bytes {
            return Err(format!("{name} 往返字节不一致：{} != {}", rebuilt.len(), bytes.len()));
        }
        println!(
            "PASS  {name} decode->encode 字节完全一致（{} B，payload {} B）",
            bytes.len(),
            bytes.len() - image.len() - sif_core::TRAILER_OVERHEAD
        );
    }

    let semantic_text = fs::read_to_string(demo_path("semantic.json"))
        .map_err(|e| format!("读取 demo/semantic.json 失败：{e}"))?;
    let value = parse(&semantic_text)?;
    let errors = validate_semantic(&value);
    if !errors.is_empty() {
        return Err(format!("demo/semantic.json 校验失败：{}", errors.join("；")));
    }
    println!("PASS  demo/semantic.json schema 校验通过");

    // ===== SIFv 新增断言（仅追加，不改动上面的任何既有断言） =====
    let vpath = demo_path("sample_video.sifv");
    let vbytes = read_bytes(vpath.to_str().unwrap())?;
    let (video, semantic, magic) = decode_any_bytes(&vbytes).map_err(|e| e.to_string())?;
    if magic != SifMagic::Video {
        return Err(format!("sample_video.sifv magic 应为 SIV，实际 {magic}"));
    }
    let rebuilt = encode_video_bytes(video, &semantic).map_err(|e| e.to_string())?;
    if rebuilt != vbytes {
        return Err(format!(
            "sample_video.sifv 往返字节不一致：{} != {}",
            rebuilt.len(),
            vbytes.len()
        ));
    }
    println!(
        "PASS  sample_video.sifv decode->encode 字节完全一致（{} B，magic {}）",
        vbytes.len(),
        magic.hex()
    );

    let old_path = demo_path("sample_video.sif");
    let old_bytes = read_bytes(old_path.to_str().unwrap())?;
    if old_bytes.len() != vbytes.len() {
        return Err(format!(
            "SIF -> SIFv 长度应不变：{} != {}",
            vbytes.len(),
            old_bytes.len()
        ));
    }
    let (magic_at, old_kind) = sif_core::magic_offset(&old_bytes)
        .ok_or_else(|| "sample_video.sif 未找到 trailer magic".to_string())?;
    if old_kind != SifMagic::Image {
        return Err("sample_video.sif 的 magic 不是 SIF 图片 magic".to_string());
    }
    let mut expected = old_bytes.clone();
    for (i, (a, b)) in MAGIC.iter().zip(VIDEO_MAGIC.iter()).enumerate() {
        if a != b {
            expected[magic_at + i] = *b;
        }
    }
    if expected != vbytes {
        return Err("sample_video.sifv 与 sample_video.sif 除 magic 外存在字节差异".to_string());
    }
    println!("PASS  sample_video.sif 与 sample_video.sifv 仅 magic 不同（视频+语义逐字节相同）");

    if decode_bytes(&vbytes).is_ok() {
        return Err("类型保护失败：只认 SIF 的 decode_bytes 不应接受 SIV magic 的 .sifv".to_string());
    }
    println!("PASS  类型保护：decode_bytes 明确拒绝 SIV magic 的 .sifv");

    let pbytes = read_bytes(demo_path("sample.sif").to_str().unwrap())?;
    let (_, sem_image, pmagic) = decode_any_bytes(&pbytes).map_err(|e| e.to_string())?;
    if pmagic != SifMagic::Image || sif_core::has_video_semantics(&sem_image) {
        return Err("sample.sif 应识别为 SIF 图片且不含视频扩展".to_string());
    }
    println!("PASS  sample.sif 仍识别为 SIF 图片（magic {}）", pmagic.hex());
    Ok(())
}
