//! T42 验收：任意大模型生成图片 → SIF 封装接口（库零依赖、不生成图片、不接 API）。
//! 全部自包含：用 demo/base.png 作"已生成图片"夹具，不依赖任何生图模型。
use sif_core::json::{dumps, parse, Value};
use sif_core::{
    decode_bytes, encode_ai_generated_bytes, image_dimensions, sha256_hex, validate_semantic,
    AiGenerationOptions,
};
use std::path::PathBuf;

const TIME: &str = "2026-12-11T01:16:00+08:00";

fn fixture(name: &str) -> Vec<u8> {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../demo").join(name);
    std::fs::read(&path).unwrap_or_else(|e| panic!("读取夹具 {name} 失败：{e}"))
}

fn base_opts<'a>(img: &'a [u8], status: &'a str) -> AiGenerationOptions<'a> {
    AiGenerationOptions {
        image_bytes: img,
        prompt: "一只橘猫坐在窗边，午后斜光，胶片质感",
        negative_prompt: None,
        seed: None,
        model_name: "AnyModel-XL",
        model_version: "v7.2",
        sampler: None,
        steps: None,
        cfg_scale: None,
        generation_time: TIME,
        data_status: status,
        source_uri: None,
    }
}

fn decoded_semantic(sif: &[u8]) -> Value {
    decode_bytes(sif).unwrap().1
}

fn x_ai(semantic: &Value) -> &Value {
    semantic.get("extensions").unwrap().get("x_ai_encoding").unwrap()
}

#[test]
fn real_record_roundtrip_schema_ok() {
    let img = fixture("base.png");
    let sif = encode_ai_generated_bytes(&base_opts(&img, "real")).unwrap();
    assert!(validate_semantic(&decoded_semantic(&sif)).is_empty());

    let (image, semantic) = decode_bytes(&sif).unwrap();
    assert_eq!(image, img.as_slice(), "底图字节必须零改动");
    let x = x_ai(&semantic);
    assert_eq!(x.get("intent_type").unwrap().as_str(), Some("generation_intent"));
    assert_eq!(x.get("data_status").unwrap().as_str(), Some("real"));
    let gi = x.get("generation_intent").unwrap();
    assert_eq!(gi.get("prompt").unwrap().as_str(), Some("一只橘猫坐在窗边，午后斜光，胶片质感"));
    assert_eq!(gi.get("generation_time").unwrap().as_str(), Some(TIME));
    assert_eq!(gi.get("model").unwrap().get("name").unwrap().as_str(), Some("AnyModel-XL"));
}

#[test]
fn image_ref_is_measured_not_faked() {
    let img = fixture("base.png");
    let sif = encode_ai_generated_bytes(&base_opts(&img, "real")).unwrap();
    let semantic = decoded_semantic(&sif);
    let ir = semantic.get("image_ref").unwrap();
    let (w, h, fmt) = image_dimensions(&img).unwrap();
    assert_eq!(ir.get("width").unwrap().as_i64(), Some(w as i64));
    assert_eq!(ir.get("height").unwrap().as_i64(), Some(h as i64));
    assert_eq!(ir.get("format").unwrap().as_str(), Some(fmt.as_str()));
    assert_eq!(ir.get("sha256").unwrap().as_str(), Some(sha256_hex(&img).as_str()));
}

#[test]
fn optional_fields_truly_absent_not_placeholder() {
    let img = fixture("base.png");
    let sif = encode_ai_generated_bytes(&base_opts(&img, "real")).unwrap();
    let semantic = decoded_semantic(&sif);
    let gi = x_ai(&semantic).get("generation_intent").unwrap();
    for key in ["negative_prompt", "seed", "sampler", "steps", "cfg_scale"] {
        assert!(gi.get(key).is_none(), "可选字段 {key} 缺席应真正缺席，不得用假值占位");
    }
}

#[test]
fn full_optional_fields_written_when_given() {
    let img = fixture("base.png");
    let mut opts = base_opts(&img, "real");
    opts.negative_prompt = Some("模糊，水印");
    opts.seed = Some(123456789);
    opts.sampler = Some("DPM++ 2M Karras");
    opts.steps = Some(30);
    opts.cfg_scale = Some(7.5);
    opts.source_uri = Some("mem://gen/abc");
    let sif = encode_ai_generated_bytes(&opts).unwrap();
    let semantic = decoded_semantic(&sif);
    assert!(validate_semantic(&semantic).is_empty());
    let gi = x_ai(&semantic).get("generation_intent").unwrap();
    assert_eq!(gi.get("negative_prompt").unwrap().as_str(), Some("模糊，水印"));
    assert_eq!(gi.get("seed").unwrap().as_i64(), Some(123456789));
    assert_eq!(gi.get("sampler").unwrap().as_str(), Some("DPM++ 2M Karras"));
    assert_eq!(gi.get("steps").unwrap().as_i64(), Some(30));
    assert_eq!(gi.get("cfg_scale").unwrap().as_f64(), Some(7.5));
    assert_eq!(
        semantic.get("image_ref").unwrap().get("uri").unwrap().as_str(),
        Some("mem://gen/abc")
    );
}

#[test]
fn example_status_forces_notice() {
    let img = fixture("base.png");
    let sif = encode_ai_generated_bytes(&base_opts(&img, "example")).unwrap();
    let semantic = decoded_semantic(&sif);
    let x = x_ai(&semantic);
    assert_eq!(x.get("data_status").unwrap().as_str(), Some("example"));
    let notice = x.get("example_notice").unwrap().as_str().unwrap();
    assert!(notice.contains("示例") && notice.contains("虚构"), "example 必须含示例/虚构字样");
}

#[test]
fn real_status_has_null_notice() {
    let img = fixture("base.png");
    let sif = encode_ai_generated_bytes(&base_opts(&img, "real")).unwrap();
    assert!(matches!(
        x_ai(&decoded_semantic(&sif)).get("example_notice"),
        Some(Value::Null)
    ));
}

#[test]
fn rejects_fake_or_missing_values() {
    let img = fixture("base.png");
    let cases: Vec<Box<dyn Fn(&mut AiGenerationOptions)>> = vec![
        Box::new(|o| o.prompt = ""),
        Box::new(|o| o.prompt = "   "),
        Box::new(|o| o.model_name = ""),
        Box::new(|o| o.model_version = ""),
        Box::new(|o| o.generation_time = "2026-12-11 01:16:00+08:00"),
        Box::new(|o| o.data_status = "unknown"),
        Box::new(|o| o.seed = Some(-1)),
        Box::new(|o| o.steps = Some(0)),
        Box::new(|o| o.cfg_scale = Some(-0.5)),
        Box::new(|o| o.cfg_scale = Some(f64::NAN)),
        Box::new(|o| o.negative_prompt = Some("")),
        Box::new(|o| o.sampler = Some("  ")),
    ];
    for (i, mutate) in cases.iter().enumerate() {
        let mut opts = base_opts(&img, "real");
        mutate(&mut opts);
        assert!(encode_ai_generated_bytes(&opts).is_err(), "第 {i} 个非法输入必须被拒绝");
    }
}

#[test]
fn rejects_non_image_bytes() {
    let not_image = b"this is definitely not a png";
    let opts = AiGenerationOptions {
        image_bytes: not_image,
        ..base_opts(not_image, "real")
    };
    assert!(encode_ai_generated_bytes(&opts).is_err(), "非图片字节必须拒绝");
}

#[test]
fn caption_derived_from_prompt_not_vision() {
    let img = fixture("base.png");
    let sif = encode_ai_generated_bytes(&base_opts(&img, "real")).unwrap();
    let semantic = decoded_semantic(&sif);
    let caption = semantic.get("caption").unwrap();
    assert_eq!(
        caption.get("short").unwrap().as_str(),
        Some("一只橘猫坐在窗边，午后斜光，胶片质感")
    );
    let detailed = caption.get("detailed").unwrap().as_str().unwrap();
    assert!(detailed.contains("未做视觉识别"), "必须声明未做视觉识别");
    // 不臆造识别字段。
    for key in ["objects", "ocr", "persons", "faces"] {
        assert!(semantic.get(key).is_none(), "识别字段 {key} 不应被写入");
    }
}

#[test]
fn history_record_is_single_synced_snapshot() {
    let img = fixture("base.png");
    let sif = encode_ai_generated_bytes(&base_opts(&img, "real")).unwrap();
    let semantic = decoded_semantic(&sif);
    let ops = semantic.get("extensions").unwrap().get("x_image_ops").unwrap().as_array().unwrap();
    assert_eq!(ops.len(), 1, "默认只写一条同步记录");
    let record = &ops[0];
    assert_eq!(record.get("op").unwrap().as_str(), Some("ai_generate"));
    let sync = record.get("synced_image_ref").unwrap();
    let ir = semantic.get("image_ref").unwrap();
    for key in ["width", "height", "sha256", "format"] {
        assert_eq!(dumps(sync.get(key).unwrap()), dumps(ir.get(key).unwrap()), "{key} 必须逐字段同步");
    }
}

#[test]
fn decode_profile_is_pure_text_no_api() {
    let img = fixture("base.png");
    let sif = encode_ai_generated_bytes(&base_opts(&img, "real")).unwrap();
    let payload = dumps(&decoded_semantic(&sif)).to_lowercase();
    for banned in ["http://", "https://", "api_key", "endpoint", "callback"] {
        assert!(!payload.contains(banned), "decode_profile 不得含 {banned}");
    }
    let semantic = decoded_semantic(&sif);
    let dp = x_ai(&semantic).get("decode_profile").unwrap();
    for key in ["decode_instruction", "target_model_prompt", "output_expectation"] {
        assert!(dp.get(key).is_some(), "decode_profile 缺 {key}");
    }
}

#[test]
fn payload_is_valid_utf8_json_and_parseable() {
    let img = fixture("base.png");
    let sif = encode_ai_generated_bytes(&base_opts(&img, "real")).unwrap();
    let semantic = decoded_semantic(&sif);
    let json = dumps(&semantic);
    assert!(parse(&json).is_ok(), "序列化的语义必须可再次解析");
    assert_eq!(
        semantic.get("schema_version").unwrap().as_str(),
        Some("1.0.0")
    );
}
