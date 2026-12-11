//! T46 生图模型完整语义接口自包含测试（零新增依赖）。
//! 覆盖：提示词契约、合法封装往返、非法拒绝、data_status、T42 字段保留、
//!       refill 三态、不臆造/不接 API、三处保护哈希零改。

use sif_core::json::{dumps, parse, Value};
use sif_core::{
    ai_refill_prompt, ai_semantic_prompt, check_object_parts, decode_bytes, encode_ai_semantic,
    sha256_hex, validate_semantic, AiSemanticEncodingOptions, AiSemanticPromptOptions, SifError,
    AI_SEMANTIC_EXAMPLE_JSON, OBJECT_PART_DICT,
};
use std::fs;
use std::path::PathBuf;

const GEN_TIME: &str = "2026-12-12T06:10:00+08:00";

fn demo(name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../demo")
        .join(name)
}

fn image() -> Vec<u8> {
    fs::read(demo("base.png")).expect("demo/base.png 必须存在")
}

fn options(status: &'static str) -> AiSemanticEncodingOptions<'static> {
    AiSemanticEncodingOptions {
        prompt: "机械齿轮徽章，铜色",
        model_name: "AnyVendorGen",
        model_version: "2.0",
        data_status: status,
        generation_time: GEN_TIME,
        negative_prompt: None,
        seed: None,
        sampler: None,
        steps: None,
        cfg_scale: None,
        source_uri: None,
    }
}

fn get_text<'a>(value: &'a Value, key: &str) -> &'a str {
    value.get(key).and_then(Value::as_str).unwrap_or_else(|| panic!("缺少 {key}"))
}

fn hash_stripped(text: &str) -> String {
    sha256_hex(text.trim_end_matches('\n').as_bytes())
}

fn source_file(name: &str) -> String {
    fs::read_to_string(PathBuf::from(env!("CARGO_MANIFEST_DIR")).join(name))
        .unwrap_or_else(|e| panic!("读取 {name} 失败：{e}"))
}

#[test]
fn prompt_contains_all_fields_and_nine_category_dictionary() {
    let prompt = ai_semantic_prompt(&AiSemanticPromptOptions {
        generation_intent: Some("机械齿轮徽章"),
        category_hint: Some("electronic"),
    });
    for token in [
        "你是该图的生成者", "自报估计", "不得臆造", "null", "validate_semantic",
        "schema_version", "provenance", "image_ref",
        "caption", "short", "detailed", "tags", "confidence",
        "objects", "id", "category", "bbox_2d", "coords_norm", "format", "xyxy", "attributes",
        "faces", "ocr", "texts", "content", "language", "BCP-47",
        "extensions", "x_object_parts", "0..1", "data_status", "机械齿轮徽章", "electronic",
    ] {
        assert!(prompt.contains(token), "提示词缺少契约片段：{token}");
    }
    for (category, _, _) in OBJECT_PART_DICT {
        assert!(prompt.contains(category), "提示词缺少部件字典类别：{category}");
    }
    assert_eq!(OBJECT_PART_DICT.len(), 9);
    assert!(prompt.contains(AI_SEMANTIC_EXAMPLE_JSON), "提示词未内嵌合法夹具示例");
}

#[test]
fn embedded_example_is_parseable_and_schema_valid_after_library_fields() {
    let example = parse(AI_SEMANTIC_EXAMPLE_JSON).expect("示例必须是合法 JSON");
    for key in ["caption", "objects", "faces", "ocr", "extensions"] {
        assert!(example.get(key).is_some(), "示例缺少模型字段 {key}");
    }
    let encoded = encode_ai_semantic(&image(), AI_SEMANTIC_EXAMPLE_JSON, &options("real"))
        .expect("示例封装成功");
    let (_, semantic) = decode_bytes(&encoded).expect("解码");
    assert!(validate_semantic(&semantic).is_empty(), "示例经库补全后必须通过校验");
}

#[test]
fn valid_semantic_roundtrip_keeps_model_fields_byte_for_byte() {
    let original = parse(AI_SEMANTIC_EXAMPLE_JSON).unwrap();
    let encoded = encode_ai_semantic(&image(), AI_SEMANTIC_EXAMPLE_JSON, &options("real")).unwrap();
    let magic_at = image().len();
    assert_eq!(&encoded[magic_at..magic_at + 8], b"\x89SIF\r\n\x1a\n", "trailer magic 必须是图片 SIF");
    let (base, semantic) = decode_bytes(&encoded).unwrap();
    assert_eq!(base, image(), "底图字节必须一致");
    assert!(validate_semantic(&semantic).is_empty());
    for key in ["caption", "objects", "faces", "ocr"] {
        assert_eq!(
            dumps(original.get(key).unwrap()),
            dumps(semantic.get(key).unwrap()),
            "模型字段 {key} 不得被改动一个字段"
        );
    }
    assert_eq!(
        dumps(original.get("extensions").unwrap().get("x_object_parts").unwrap()),
        dumps(semantic.get("extensions").unwrap().get("x_object_parts").unwrap()),
        "x_object_parts 必须共存不覆盖"
    );
    assert_eq!(semantic.get("schema_version").unwrap().as_str(), Some("1.0.0"));
}

#[test]
fn invalid_json_and_invalid_schema_are_rejected() {
    let bad_inputs: Vec<String> = [
        "{".to_string(),
        "[]".to_string(),
        "{}".to_string(),
        r#"{"caption":{"short":"x"}}"#.to_string(),
        AI_SEMANTIC_EXAMPLE_JSON.replace("\"confidence\": 0.94", "\"confidence\": 2"),
        AI_SEMANTIC_EXAMPLE_JSON.replace("[0.12, 0.18, 0.34, 0.82]", "[0.12, 0.18, 0.34]"),
        AI_SEMANTIC_EXAMPLE_JSON.replace("\"language\": \"en\", ", ""),
        r#"{"caption":{"short":"x","confidence":0.5},"ocr":{"texts":[]}}"#.to_string(),
    ].to_vec();
    for (index, input) in bad_inputs.iter().enumerate() {
        let err = encode_ai_semantic(&image(), input, &options("real")).unwrap_err();
        assert!(matches!(err, SifError::Schema(_)), "case[{index}] 应 Schema 拒绝：{err:?}");
    }
    assert!(matches!(
        encode_ai_semantic(b"not-an-image", AI_SEMANTIC_EXAMPLE_JSON, &options("real")),
        Err(SifError::Schema(_))
    ), "非图片字节必须拒绝");
}

#[test]
fn data_status_is_required_and_example_status_forces_notice() {
    let empty = options("");
    let err = encode_ai_semantic(&image(), AI_SEMANTIC_EXAMPLE_JSON, &empty).unwrap_err();
    assert!(matches!(err, SifError::Schema(_)), "缺 data_status 必须拒绝：{err:?}");
    let bogus = options("unknown");
    assert!(matches!(
        encode_ai_semantic(&image(), AI_SEMANTIC_EXAMPLE_JSON, &bogus),
        Err(SifError::Schema(_))
    ));

    for status in ["real", "example"] {
        let encoded = encode_ai_semantic(&image(), AI_SEMANTIC_EXAMPLE_JSON, &options(status)).unwrap();
        let (_, semantic) = decode_bytes(&encoded).unwrap();
        let ai = semantic.get("extensions").unwrap().get("x_ai_encoding").unwrap();
        assert_eq!(get_text(ai, "data_status"), status);
        let notice = ai.get("example_notice").unwrap();
        if status == "example" {
            assert!(notice.as_str().unwrap_or("").contains("示例"), "example 必须带示例声明");
        } else {
            assert!(notice.is_null(), "real 的 example_notice 必须是 null，不能空串冒充");
        }
    }
}

#[test]
fn x_ai_encoding_keeps_t42_contract_and_self_report_notice() {
    let mut opts = options("real");
    opts.seed = Some(42);
    opts.steps = Some(20);
    opts.cfg_scale = Some(3.5);
    opts.negative_prompt = Some("blurry");
    opts.sampler = Some("euler");
    opts.source_uri = Some("demo/base.png");
    let encoded = encode_ai_semantic(&image(), AI_SEMANTIC_EXAMPLE_JSON, &opts).unwrap();
    let (_, semantic) = decode_bytes(&encoded).unwrap();
    let ai = semantic.get("extensions").unwrap().get("x_ai_encoding").unwrap();

    assert_eq!(get_text(ai, "version"), "1.0.0");
    assert_eq!(get_text(ai, "intent_type"), "generation_intent");
    let intent = ai.get("generation_intent").unwrap();
    assert_eq!(get_text(intent, "prompt"), "机械齿轮徽章，铜色");
    assert_eq!(get_text(intent, "negative_prompt"), "blurry");
    assert_eq!(intent.get("seed").unwrap().as_i64(), Some(42));
    assert_eq!(intent.get("steps").unwrap().as_i64(), Some(20));
    assert_eq!(intent.get("cfg_scale").unwrap().as_f64(), Some(3.5));
    let model = intent.get("model").unwrap();
    assert_eq!(get_text(model, "name"), "AnyVendorGen");
    assert_eq!(get_text(model, "version"), "2.0");
    assert_eq!(get_text(intent, "generation_time"), GEN_TIME);
    let profile = ai.get("decode_profile").unwrap();
    for key in ["decode_instruction", "target_model_prompt", "output_expectation"] {
        assert!(profile.get(key).is_some(), "decode_profile 缺 {key}");
    }
    assert!(get_text(ai, "semantic_source_notice").contains("非视觉检测结果"));
    assert!(get_text(profile, "decode_instruction").contains("不得作识别证据"));
    assert_eq!(get_text(semantic.get("image_ref").unwrap(), "uri"), "demo/base.png");

    // 可选字段 None 即真正缺席，不用 0 / 空串冒充。
    let lean = encode_ai_semantic(&image(), AI_SEMANTIC_EXAMPLE_JSON, &options("real")).unwrap();
    let (_, lean_semantic) = decode_bytes(&lean).unwrap();
    let lean_intent = lean_semantic.get("extensions").unwrap()
        .get("x_ai_encoding").unwrap().get("generation_intent").unwrap();
    for key in ["seed", "steps", "cfg_scale", "negative_prompt", "sampler"] {
        assert!(lean_intent.get(key).is_none(), "{key} 未传时不得伪造");
    }
}

#[test]
fn refill_prompt_lists_missing_parts_and_keeps_data_status_source() {
    let semantic = parse(
        r#"{
          "schema_version":"1.0.0",
          "provenance":{"pipeline_name":"t","pipeline_version":"1","recognition_time":"2026-12-12T06:10:00+08:00","models":[{"name":"t","version":"1","task":"detection","confidence_threshold":0.5}]},
          "image_ref":{"width":64,"height":64},
          "caption":{"short":"x","confidence":0.9},
          "objects":[{"id":"o1","category":"person","confidence":0.9,"bbox_2d":{"coords_norm":[0.1,0.1,0.5,0.5],"format":"xyxy"}}],
          "extensions":{"x_ai_encoding":{"data_status":"real"},"x_object_parts":{"o1":{"category":"person","parts":{"head":"present","body":"present","hands":null,"feet":null}}}}
        }"#,
    )
    .unwrap();
    let report = check_object_parts(&semantic);
    assert_eq!(get_text(&report, "status"), "needs_attention");
    let prompt = ai_refill_prompt(&semantic, &report);
    assert!(prompt.contains("o1"), "必须点名对象 id");
    assert!(prompt.contains("person"), "必须带 category");
    for part in ["hands", "feet"] {
        assert!(prompt.contains(part), "必须列出缺失部件 {part}");
    }
    assert!(prompt.contains("x_object_parts") && prompt.contains("null"));
    assert!(prompt.contains("real"), "必须写明 data_status 由调用方自报");
}

#[test]
fn refill_prompt_handles_ok_and_unknown_category_without_fabrication() {
    let complete = parse(
        r#"{
          "schema_version":"1.0.0",
          "provenance":{"pipeline_name":"t","pipeline_version":"1","recognition_time":"2026-12-12T06:10:00+08:00","models":[{"name":"t","version":"1","task":"detection","confidence_threshold":0.5}]},
          "image_ref":{"width":64,"height":64},
          "caption":{"short":"x","confidence":0.9},
          "objects":[{"id":"o1","category":"person","confidence":0.9,"attributes":["head","body","hands","feet"],"bbox_2d":{"coords_norm":[0.1,0.1,0.5,0.5],"format":"xyxy"}}]
        }"#,
    )
    .unwrap();
    let prompt_ok = ai_refill_prompt(&complete, &check_object_parts(&complete));
    assert!(prompt_ok.contains("无需补填"), "齐全时应明确无需补填");

    let unknown = parse(
        r#"{
          "schema_version":"1.0.0",
          "provenance":{"pipeline_name":"t","pipeline_version":"1","recognition_time":"2026-12-12T06:10:00+08:00","models":[{"name":"t","version":"1","task":"detection","confidence_threshold":0.5}]},
          "image_ref":{"width":64,"height":64},
          "caption":{"short":"x","confidence":0.9},
          "objects":[{"id":"u1","category":"quantum_widget","confidence":0.8,"bbox_2d":{"coords_norm":[0.1,0.1,0.5,0.5],"format":"xyxy"}}]
        }"#,
    )
    .unwrap();
    let prompt_unknown = ai_refill_prompt(&unknown, &check_object_parts(&unknown));
    assert!(prompt_unknown.contains("u1") && prompt_unknown.contains("quantum_widget"));
    assert!(prompt_unknown.contains("无内置部件字典"), "未知类别应软提示");
    assert!(prompt_unknown.contains("不得臆造"), "未知类别不得臆造必需部位");
    assert!(!prompt_unknown.contains("head"), "不得替未知类别编造 head");
}

#[test]
fn prompt_and_payload_contain_no_api_or_fabricated_extra_fields() {
    let prompt = ai_semantic_prompt(&AiSemanticPromptOptions::default());
    let trimmed = AI_SEMANTIC_EXAMPLE_JSON.trim_end();
    let json_with_extra = format!(
        "{},\n\"semantic_id\":\"keep-me\"}}",
        &trimmed[..trimmed.len() - 1]
    );
    let encoded = encode_ai_semantic(&image(), &json_with_extra, &options("real")).unwrap();
    let (_, semantic) = decode_bytes(&encoded).unwrap();
    let payload = dumps(&semantic);
    for forbidden in ["http://", "https://", "api_key", "endpoint", "callback"] {
        assert!(!prompt.contains(forbidden), "提示词不得含 {forbidden}");
        assert!(!payload.contains(forbidden), "payload 不得含 {forbidden}");
    }
    assert_eq!(get_text(&semantic, "semantic_id"), "keep-me", "模型未知字段应共存保留");
    assert!(semantic.get("visual_style").is_none(), "不得臆造视觉风格");
    assert!(semantic.get("depth").is_none(), "不得臆造深度");
}

#[test]
fn protected_assertions_are_byte_identical() {
    // 口径：切片按行拼接 \n 后去掉尾部换行（与 team-lead 给的 cmd_selftest=c2b682e6… 一致）。
    let lib = source_file("src/lib.rs");
    let lib_lines: Vec<&str> = lib.lines().collect();
    // 基线口径含函数上一行的 doc comment（L301-426），与改动前 SHA256 一致。
    let fn_line = lib_lines.iter().position(|l| l.starts_with("pub fn validate_semantic")).unwrap();
    let start = fn_line - 1;
    let end = (fn_line..lib_lines.len()).find(|i| lib_lines[*i].starts_with('}')).unwrap();
    assert_eq!(
        hash_stripped(&lib_lines[start..=end].join("\n")),
        "7f044a5d18a9f96f487a71c5cece3db8c23b75354e2d41b3d375fb88b9bbbfb1",
        "validate_semantic 函数体零改"
    );
    let cfg_start = lib_lines.iter().position(|l| l.starts_with("#[cfg(test)]")).unwrap();
    assert_eq!(
        hash_stripped(&lib_lines[cfg_start..].join("\n")),
        "911315aeae2d96dcb33d7b0d3b64280e83fbac3e29c347811e93f0a1b086bb6e",
        "lib.rs #[cfg(test)] 块零改"
    );
    assert_eq!(
        hash_stripped(&source_file("tests/compat.rs")),
        "09c909f78034975111e63a0becc310e191cf3a222a382326b2b7722b4ab4bd3a",
        "compat.rs 零改"
    );
    let main = source_file("src/main.rs");
    let main_lines: Vec<&str> = main.lines().collect();
    let selftest = main_lines.iter().position(|l| l.starts_with("fn cmd_selftest")).unwrap();
    assert_eq!(
        hash_stripped(&main_lines[selftest..].join("\n")),
        "c2b682e6352090b11adb8f30cbf7e3787844c2299fba9cd2f1aa6de12d9ebf64",
        "cmd_selftest 零改"
    );
    let cargo = source_file("Cargo.toml");
    let cargo_lines: Vec<&str> = cargo.lines().collect();
    assert_eq!(
        hash_stripped(&cargo_lines[14..16].join("\n")),
        "bfc0269bd956904891c7b2d32c23728905b2be7060b67a1432b252aada40f9cf",
        "[dependencies] 保持空"
    );
}
