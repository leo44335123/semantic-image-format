use sif_core::json::{dumps, parse};
use sif_core::{
    crc32, decode_any_bytes, decode_bytes, decode_video_bytes, encode_bytes, encode_json,
    encode_video_bytes, inspect_bytes, require_video_semantic, validate_semantic, SifMagic, MAGIC,
    MAGIC_LEN, VIDEO_MAGIC,
};
use std::fs;
use std::hint::black_box;
use std::path::PathBuf;
use std::time::Instant;

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.is_empty() || matches!(args[0].as_str(), "help" | "--help" | "-h") {
        print_help();
        return;
    }
    let command = args[0].as_str();
    let result = match command {
        "encode" | "video2sif" => cmd_encode(&args),
        "video2sifv" => cmd_encode_video(&args),
        "decode" | "sif2video" => cmd_decode(&args),
        "sifv2video" => cmd_decode_video(&args),
        "sif2sifv" => cmd_sif2sifv(&args),
        "validate" => cmd_validate(&args),
        "info" => cmd_info(&args),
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
  sif validate    --semantic <语义.json>\n\
  sif info        --sif <输入.sif|--sifv 输入.sifv>\n\
  sif bench       --sif <输入.sif> [--iterations 1000]\n\
  sif selftest\n\n\
视频（SIFv，推荐 .sifv）：\n\
  sif video2sifv  --video <视频> --semantic <语义.json> --output <输出.sifv>\n\
  sif sifv2video  --sifv <输入.sifv> --output <视频文件>\n\
  sif sif2sifv    --sif <旧视频.sif> --output <新.sifv>\n\n\
旧别名（继续可用，兼容既有 .sif 视频）：\n\
  sif video2sif   --video <视频> --semantic <语义.json> --output <输出.sif>\n\
  sif sif2video   --sif <输入.sif> --output <视频文件>\n\n\
说明：\n\
  - 图片 magic = 895349460D0A1A0A (.sif)；视频 magic = 895349560D0A1A0A (.sifv)。\n\
  - decode / sif2video 只认 SIF，天然拒绝 .sifv；sifv2video 走双 magic 解码。\n\
  - sif2video 与 sifv2video 共用视频语义校验：缺 x_video_semantics 即拒绝、不落盘。\n\
  - sif2sifv 只换 magic：视频字节与语义 JSON 逐字节不变。\n\
  - --output 可显式指定任意文件名；推荐图片用 .sif、视频用 .sifv。\n"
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

fn cmd_encode(args: &[String]) -> Result<(), String> {
    let input_key = if args[0] == "video2sif" {
        "--video"
    } else {
        "--input"
    };
    let input = arg(args, input_key)?;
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

fn cmd_encode_video(args: &[String]) -> Result<(), String> {
    let input = arg(args, "--video").or_else(|_| arg(args, "--input"))?;
    let semantic_path = arg(args, "--semantic")?;
    let output = arg(args, "--output")?;
    let base = read_bytes(&input)?;
    let semantic_text = fs::read_to_string(&semantic_path)
        .map_err(|e| format!("读取 {semantic_path} 失败：{e}"))?;
    let semantic = parse(&semantic_text)?;
    let encoded = encode_video_bytes(&base, &semantic).map_err(|e| e.to_string())?;
    write_bytes(&output, &encoded)?;
    println!(
        "ENCODE VIDEO OK  video={}B payload={}B total={}B magic={} -> {}",
        base.len(),
        encoded.len() - base.len() - sif_core::TRAILER_OVERHEAD,
        encoded.len(),
        SifMagic::Video.hex(),
        output
    );
    Ok(())
}

/// 旧 .sif 视频 -> 新 .sifv：解出 video+semantic 后用 SIV magic 重编码。
/// 强校验：除 magic 那一个字节外，输出必须与输入逐字节一致。
fn cmd_sif2sifv(args: &[String]) -> Result<(), String> {
    let sif_path = arg(args, "--sif")?;
    let output = arg(args, "--output")?;
    let bytes = read_bytes(&sif_path)?;
    let (video, semantic) = decode_bytes(&bytes).map_err(|e| e.to_string())?;
    let migrated = encode_video_bytes(video, &semantic).map_err(|e| e.to_string())?;
    if migrated.len() != bytes.len() {
        return Err(format!(
            "迁移长度变化：{} != {}（magic 等长，长度必须不变）",
            migrated.len(),
            bytes.len()
        ));
    }
    let (magic_at, found_kind) = sif_core::magic_offset(&bytes)
        .ok_or_else(|| "输入中未找到 SIF trailer magic".to_string())?;
    if found_kind != SifMagic::Image || &bytes[magic_at..magic_at + MAGIC_LEN] != MAGIC {
        return Err(format!(
            "输入不是 SIF 图片 magic：实际位于偏移 {magic_at} 的 8 字节不是 {}",
            SifMagic::Image.hex()
        ));
    }
    let mut expected = bytes.clone();
    for (i, (old, new)) in MAGIC.iter().zip(VIDEO_MAGIC.iter()).enumerate() {
        if old != new {
            expected[magic_at + i] = *new;
        }
    }
    if migrated != expected {
        return Err("迁移后除 magic 外出现字节差异（语义 JSON 未逐字节保留）".to_string());
    }
    write_bytes(&output, &migrated)?;
    println!(
        "MIGRATE OK  {} -> {}  magic {} -> {}  total={}B（视频字节与语义 JSON 逐字节不变）",
        sif_path,
        output,
        SifMagic::Image.hex(),
        SifMagic::Video.hex(),
        migrated.len()
    );
    Ok(())
}

fn cmd_decode(args: &[String]) -> Result<(), String> {
    let sif_path = arg(args, "--sif")?;
    let sif = read_bytes(&sif_path)?;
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
    // sif2video 旧别名与 sifv2video 共用同一视频语义校验，且必须在任何写文件之前。
    // 纯图片 .sif 在这里被拒绝，旧 .sif 视频（有视频语义）继续放行。
    if args[0] == "sif2video" {
        require_video_semantic(&semantic).map_err(|e| e.to_string())?;
    }
    let image_out = optional_arg(args, "--image-out");
    let semantic_out = optional_arg(args, "--semantic-out");
    let output_alias = if args[0] == "sif2video" {
        arg(args, "--output").ok()
    } else {
        None
    };
    let image_target = image_out.or(output_alias);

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
