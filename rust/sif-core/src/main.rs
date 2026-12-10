use sif_core::json::{dumps, parse};
use sif_core::{crc32, decode_bytes, encode_bytes, encode_json, inspect_bytes, validate_semantic};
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
        "decode" | "sif2video" => cmd_decode(&args),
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
        "sif-core 0.1.0 — SIF v1 零依赖 Rust 库/CLI\n\n\
用法：\n\
  sif encode      --input <图片或视频> --semantic <语义.json> --output <输出.sif>\n\
  sif video2sif   --video <视频> --semantic <语义.json> --output <输出.sif>\n\
  sif decode      --sif <输入.sif> [--image-out <文件>] [--semantic-out <文件>]\n\
  sif sif2video   --sif <输入.sif> --output <视频文件>\n\
  sif validate    --semantic <语义.json>\n\
  sif info        --sif <输入.sif>\n\
  sif bench       --sif <输入.sif> [--iterations 1000]\n\
  sif selftest\n\n\
说明：\n\
  - 底层库常量与 src/sif_core.py 逐字一致，底图/视频字节原样保留。\n\
  - video2sif / sif2video 是 encode / decode 的别名，视频没有二次转码。\n"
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

fn cmd_decode(args: &[String]) -> Result<(), String> {
    let sif_path = arg(args, "--sif")?;
    let sif = read_bytes(&sif_path)?;
    let (image, semantic) = decode_bytes(&sif).map_err(|e| e.to_string())?;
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
    let path = arg(args, "--sif")?;
    let bytes = read_bytes(&path)?;
    let info = inspect_bytes(&bytes).map_err(|e| e.to_string())?;
    println!("文件        : {path}");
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
    Ok(())
}
