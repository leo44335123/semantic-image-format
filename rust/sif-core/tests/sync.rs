//! T48 改图语义同步接口自包含测试（零新增依赖）。
//! 覆盖：三态判定（match/mismatch/unknown）、sha+尺寸双比对、只读不重封装、
//!       data_status 如实透传、sync_update 往返与实测覆盖、非法选项拒绝、
//!       history 三态、扩展共存不覆盖、四处保护哈希零改。

use sif_core::json::{dumps, parse, Value};
use sif_core::{
    decode_bytes, encode_bytes, sha256_hex, sync_check, sync_update, validate_semantic,
    SyncUpdateOptions, SifError,
};
use std::fs;
use std::path::PathBuf;

const GEN_TIME: &str = "2026-12-12T07:30:00+08:00";

/// 合法最小语义：image_ref 只有 width/height，故意不带 sha256，用于 unknown 夹具。
const MINIMAL_SEMANTIC: &str = r#"{
  "schema_version":"1.0.0",
  "provenance":{"pipeline_name":"t","pipeline_version":"1","recognition_time":"2026-12-12T00:00:00+08:00","models":[{"name":"t","version":"1","task":"detection","confidence_threshold":0.5}]},
  "image_ref":{"width":64,"height":64},
  "caption":{"short":"基线场景","confidence":0.9}
}"#;

/// 模型重新识别后的新语义：库负责的四个顶层字段全部故意写错，验证实测覆盖；
/// 另带三类扩展与顶层未知字段，验证共存不覆盖。
const NEW_SEMANTIC: &str = r#"{
  "schema_version":"0.0.0",
  "provenance":{"pipeline_name":"fake","pipeline_version":"0","recognition_time":"nope","models":[]},
  "image_ref":{"width":1,"height":1,"format":"jpeg","sha256":"deadbeef","uri":"model-claimed"},
  "caption":{"short":"改图后重新识别：铜色机械齿轮徽章","detailed":"细节","confidence":0.93},
  "objects":[{"id":"o1","category":"machine","confidence":0.88,"bbox_2d":{"coords_norm":[0.1,0.2,0.7,0.8],"format":"xyxy"}}],
  "extensions":{
    "x_keep_me":{"keep":"yes"},
    "x_ai_encoding":{"data_status":"example","custom":"stay"},
    "x_object_parts":{"o1":{"category":"machine","parts":{"gear":"present"}}}
  },
  "semantic_id":"keep-verbatim"
}"#;

fn demo(name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../demo")
        .join(name)
}

fn image() -> Vec<u8> {
    fs::read(demo("base.png")).expect("demo/base.png 必须存在")
}

fn changed_image() -> Vec<u8> {
    fs::read(demo("base512.png")).expect("demo/base512.png 必须存在")
}

fn old_sif() -> Vec<u8> {
    fs::read(demo("sample.sif")).expect("demo/sample.sif 必须存在")
}

fn old_sha() -> String {
    let (_, semantic) = decode_bytes(&old_sif()).unwrap();
    semantic
        .get("image_ref")
        .unwrap()
        .get("sha256")
        .unwrap()
        .as_str()
        .unwrap()
        .to_string()
}

/// 合法 SIF 但 image_ref.sha256 缺失：sync_check 应判 unknown。
fn sif_without_sha() -> Vec<u8> {
    encode_bytes(&image(), &parse(MINIMAL_SEMANTIC).unwrap()).unwrap()
}

/// 合法 SIF 且 extensions.x_ai_encoding.data_status 显式声明。
fn sif_with_data_status(status: &str) -> Vec<u8> {
    let mut semantic = parse(MINIMAL_SEMANTIC).unwrap();
    if let Value::Object(root) = &mut semantic {
        root.push((
            "extensions".to_string(),
            Value::Object(vec![(
                "x_ai_encoding".to_string(),
                Value::Object(vec![("data_status".to_string(), Value::String(status.to_string()))]),
            )]),
        ));
    }
    encode_bytes(&image(), &semantic).unwrap()
}

fn opts<'a>(status: &'a str, history: &'a str) -> SyncUpdateOptions<'a> {
    SyncUpdateOptions {
        note: Some("模型重新识别"),
        history,
        data_status: status,
        generation_time: GEN_TIME,
        model_name: "SyncModel",
        model_version: "3.1",
        source_uri: Some("demo/base512.png"),
    }
}

fn get_text<'a>(value: &'a Value, key: &str) -> &'a str {
    value
        .get(key)
        .and_then(Value::as_str)
        .unwrap_or_else(|| panic!("缺少 {key}"))
}

fn hash_stripped(text: &str) -> String {
    sha256_hex(text.trim_end_matches('\n').as_bytes())
}

fn source_file(name: &str) -> String {
    fs::read_to_string(PathBuf::from(env!("CARGO_MANIFEST_DIR")).join(name))
        .unwrap_or_else(|e| panic!("读取 {name} 失败：{e}"))
}

#[test]
fn sync_check_reports_match_on_unchanged_image() {
    let report = sync_check(&old_sif(), &image()).unwrap();
    assert_eq!(get_text(&report, "status"), "match");

    let checks = report.get("checks").unwrap();
    assert_eq!(checks.get("sha256_match").unwrap(), &Value::Bool(true));
    assert_eq!(checks.get("dimension_match").unwrap(), &Value::Bool(true));
    assert!(checks.get("size_match").unwrap().is_null(), "schema 无旧 size_bytes，不得伪造");

    let new = report.get("new").unwrap();
    let expected_sha = sha256_hex(&image());
    assert_eq!(get_text(new, "sha256"), expected_sha);
    assert_eq!(new.get("width").unwrap().as_i64(), Some(64));
    assert_eq!(new.get("height").unwrap().as_i64(), Some(64));
    assert_eq!(get_text(new, "format"), "png");
    assert_eq!(new.get("size_bytes").unwrap().as_i64(), Some(image().len() as i64));

    let old = report.get("old").unwrap();
    assert_eq!(get_text(old, "sha256"), old_sha());
    assert_eq!(get_text(old, "format"), "png");
    assert!(get_text(&report, "notice").contains("不推断图片内容语义"));
}

#[test]
fn sync_check_reports_mismatch_on_changed_image_and_on_declared_dimension_drift() {
    // 字节变化 -> mismatch。
    let report = sync_check(&old_sif(), &changed_image()).unwrap();
    assert_eq!(get_text(&report, "status"), "mismatch");
    let checks = report.get("checks").unwrap();
    assert_eq!(checks.get("sha256_match").unwrap(), &Value::Bool(false));
    assert_eq!(checks.get("dimension_match").unwrap(), &Value::Bool(false));

    // sha 声明相等但尺寸声明被改坏 -> 仍判 mismatch（sha 与尺寸双比对）。
    let (_, mut semantic) = decode_bytes(&old_sif()).unwrap();
    if let Value::Object(root) = &mut semantic {
        if let Some((_, Value::Object(ir))) = root.iter_mut().find(|(k, _)| k == "image_ref") {
            if let Some((_, width)) = ir.iter_mut().find(|(k, _)| k == "width") {
                *width = Value::Number("999".to_string());
            }
        }
    }
    let drifted = encode_bytes(&image(), &semantic).unwrap();
    let drift_report = sync_check(&drifted, &image()).unwrap();
    assert_eq!(get_text(&drift_report, "status"), "mismatch");
    let drift_checks = drift_report.get("checks").unwrap();
    assert_eq!(drift_checks.get("sha256_match").unwrap(), &Value::Bool(true));
    assert_eq!(drift_checks.get("dimension_match").unwrap(), &Value::Bool(false));
}

#[test]
fn sync_check_reports_unknown_when_old_sha_missing() {
    let report = sync_check(&sif_without_sha(), &image()).unwrap();
    assert_eq!(get_text(&report, "status"), "unknown");
    assert!(report.get("old").unwrap().get("sha256").unwrap().is_null(), "旧 sha 缺失写 Null，不伪造");
    assert!(report.get("checks").unwrap().get("sha256_match").unwrap().is_null());
    // 尺寸可比时仍给出客观比对结果，但不抬升为 match。
    assert_eq!(
        report.get("checks").unwrap().get("dimension_match").unwrap(),
        &Value::Bool(true)
    );
}

#[test]
fn sync_check_rejects_non_image_and_non_sif_without_writing() {
    assert!(matches!(
        sync_check(&old_sif(), b"not-an-image"),
        Err(SifError::Schema(_))
    ), "非图片字节按 encode_ai_semantic 口径 Schema 拒绝");
    assert!(matches!(
        sync_check(&sif_without_sha(), &[0u8; 12]),
        Err(SifError::Schema(_))
    ));
    assert!(matches!(
        sync_check(b"not-a-sif", &image()),
        Err(SifError::NotSif(_)) | Err(SifError::Corrupt(_))
    ));
}

#[test]
fn sync_check_is_read_only_and_passes_through_data_status() {
    let report = sync_check(&sif_with_data_status("example"), &image()).unwrap();
    for key in ["status", "old", "new", "checks", "notice", "data_status"] {
        assert!(report.get(key).is_some(), "报告缺字段 {key}");
    }
    assert_eq!(get_text(&report, "data_status"), "example", "如实透传，不伪造 real");
    assert!(report.get("extensions").is_none(), "报告不得写回扩展");
    assert!(report.get("x_sync").is_none(), "报告不得返回新 SIF 或同步扩展");

    // 旧语义中根本没有 data_status 时写 unknown，不冒充 real/example。
    let unknown = sync_check(&old_sif(), &image()).unwrap();
    assert_eq!(get_text(&unknown, "data_status"), "unknown");
}

#[test]
fn sync_update_roundtrip_covers_measured_image_ref_and_full_x_sync() {
    let encoded = sync_update(&old_sif(), &changed_image(), NEW_SEMANTIC, &opts("real", "last"))
        .expect("合法同步应成功");
    let (base, semantic) = decode_bytes(&encoded).unwrap();
    assert_eq!(base, changed_image(), "底图字节必须逐字节一致");
    assert!(validate_semantic(&semantic).is_empty());

    // 库实测覆盖模型编造的四个顶层元数据。
    let ir = semantic.get("image_ref").unwrap();
    assert_eq!(ir.get("width").unwrap().as_i64(), Some(512));
    assert_eq!(ir.get("height").unwrap().as_i64(), Some(512));
    assert_eq!(get_text(ir, "format"), "png");
    let expected_sha = sha256_hex(&changed_image());
    assert_eq!(get_text(ir, "sha256"), expected_sha);
    assert_eq!(get_text(ir, "uri"), "demo/base512.png");

    // 模型识别结果逐字段保留，库不推断语义。
    let model = parse(NEW_SEMANTIC).unwrap();
    assert_eq!(
        dumps(semantic.get("caption").unwrap()),
        dumps(model.get("caption").unwrap())
    );
    assert_eq!(
        dumps(semantic.get("objects").unwrap()),
        dumps(model.get("objects").unwrap())
    );
    assert_eq!(get_text(&semantic, "semantic_id"), "keep-verbatim");
    assert_eq!(get_text(&semantic, "schema_version"), "1.0.0");
    let provenance = semantic.get("provenance").unwrap();
    assert_eq!(get_text(provenance, "pipeline_name"), "sif-sync");
    assert_eq!(get_text(provenance, "recognition_time"), GEN_TIME);
    assert_eq!(
        get_text(
            provenance.get("models").unwrap().as_array().unwrap().first().unwrap(),
            "task"
        ),
        "classification"
    );

    // x_sync 十字段齐全，取值如实。
    let xsync = semantic.get("extensions").unwrap().get("x_sync").unwrap();
    for key in [
        "version", "sync_type", "old_sha256", "new_sha256", "synced_image_ref",
        "model_redetect_required", "semantic_source", "data_status", "note", "generator",
    ] {
        assert!(xsync.get(key).is_some(), "x_sync 缺字段 {key}");
    }
    assert_eq!(get_text(xsync, "version"), "1.0.0");
    assert_eq!(get_text(xsync, "sync_type"), "content_change");
    assert_eq!(get_text(xsync, "old_sha256"), old_sha());
    assert_eq!(get_text(xsync, "new_sha256"), expected_sha);
    assert_eq!(xsync.get("model_redetect_required").unwrap(), &Value::Bool(true));
    assert_eq!(get_text(xsync, "semantic_source"), "model_self_report");
    assert_eq!(get_text(xsync, "data_status"), "real");
    assert_eq!(get_text(xsync, "note"), "模型重新识别");
    assert_eq!(get_text(xsync, "generator"), "sif-core::sync_update");
    let synced = xsync.get("synced_image_ref").unwrap();
    for key in ["width", "height", "format", "sha256", "uri"] {
        assert!(synced.get(key).is_some(), "synced_image_ref 缺 {key}");
    }

    // 同步后复核：新 SIF + 新底图应为 match。
    let check = sync_check(&encoded, &changed_image()).unwrap();
    assert_eq!(get_text(&check, "status"), "match");
}

#[test]
fn sync_update_rejects_invalid_options_and_inputs() {
    let bad = [
        SyncUpdateOptions { data_status: "", ..opts("real", "last") },
        SyncUpdateOptions { data_status: "bogus", ..opts("real", "last") },
        SyncUpdateOptions { model_name: "", ..opts("real", "last") },
        SyncUpdateOptions { model_version: "  ", ..opts("real", "last") },
        SyncUpdateOptions { generation_time: "2026-12-12 07:30:00", ..opts("real", "last") },
        SyncUpdateOptions { history: "bogus", ..opts("real", "last") },
    ];
    for (index, option) in bad.iter().enumerate() {
        assert!(
            matches!(
                sync_update(&old_sif(), &changed_image(), NEW_SEMANTIC, option),
                Err(SifError::Schema(_))
            ),
            "case[{index}] 非法选项应 Schema 拒绝"
        );
    }
    assert!(matches!(
        sync_update(&old_sif(), b"not-an-image", NEW_SEMANTIC, &opts("real", "last")),
        Err(SifError::Schema(_))
    ));
    for bad_semantic in ["{", "{}", r#"{"caption":{"short":"x"}}"#] {
        assert!(matches!(
            sync_update(&old_sif(), &changed_image(), bad_semantic, &opts("real", "last")),
            Err(SifError::Schema(_))
        ), "非法语义必须拒绝：{bad_semantic}");
    }
    // 模型编造的 sha256 非法时，库实测覆盖后仍能通过；但语义本身缺 caption 必须拒绝。
    assert!(matches!(
        sync_update(&old_sif(), &changed_image(), MINIMAL_SEMANTIC, &opts("real", "last")),
        Ok(_)
    ));
}

#[test]
fn sync_update_history_last_full_none() {
    // last：单条记录，op/params/synced_image_ref/generator 齐全。
    let last = sync_update(&old_sif(), &changed_image(), NEW_SEMANTIC, &opts("real", "last")).unwrap();
    let (_, semantic) = decode_bytes(&last).unwrap();
    let ops = semantic
        .get("extensions")
        .unwrap()
        .get("x_image_ops")
        .unwrap()
        .as_array()
        .unwrap();
    assert_eq!(ops.len(), 1);
    assert_eq!(get_text(&ops[0], "op"), "content_change");
    assert_eq!(get_text(&ops[0], "generator"), "sif-core::sync_update");
    assert!(ops[0].get("params").unwrap().get("model_name").is_some());
    assert_eq!(get_text(ops[0].get("params").unwrap(), "data_status"), "real");
    assert!(ops[0].get("synced_image_ref").is_some());
    assert_eq!(get_text(&ops[0], "old_sha256"), old_sha());

    // full：在 last 之上追加，记录数为 2。
    let full = sync_update(&last, &image(), NEW_SEMANTIC, &opts("real", "full")).unwrap();
    let (_, semantic_full) = decode_bytes(&full).unwrap();
    assert_eq!(
        semantic_full
            .get("extensions")
            .unwrap()
            .get("x_image_ops")
            .unwrap()
            .as_array()
            .unwrap()
            .len(),
        2
    );

    // none：删除 x_image_ops 键，其余扩展仍在。
    let none = sync_update(&full, &changed_image(), NEW_SEMANTIC, &opts("real", "none")).unwrap();
    let (_, semantic_none) = decode_bytes(&none).unwrap();
    let ext = semantic_none.get("extensions").unwrap();
    assert!(ext.get("x_image_ops").is_none(), "none 应移除 x_image_ops");
    assert!(ext.get("x_sync").is_some(), "none 只删历史，不动 x_sync");
}

#[test]
fn sync_update_keeps_other_extensions_and_never_fabricates_x_ai_encoding() {
    let encoded = sync_update(&old_sif(), &changed_image(), NEW_SEMANTIC, &opts("real", "last")).unwrap();
    let (_, semantic) = decode_bytes(&encoded).unwrap();
    let ext = semantic.get("extensions").unwrap();

    // 其余扩展键逐条共存，一个都不覆盖。
    assert_eq!(get_text(ext.get("x_keep_me").unwrap(), "keep"), "yes");
    assert_eq!(
        get_text(
            ext.get("x_object_parts").unwrap().get("o1").unwrap().get("parts").unwrap(),
            "gear"
        ),
        "present"
    );

    // 既有 x_ai_encoding：自定义键保留，只叠加 semantic_source_notice。
    let ai = ext.get("x_ai_encoding").unwrap();
    assert_eq!(get_text(ai, "custom"), "stay");
    let notice = get_text(ai, "semantic_source_notice");
    assert!(notice.contains("模型重新识别自报"));
    assert!(notice.contains("非视觉检测结果"));
    assert!(notice.contains("不得作识别证据"));

    // 新语义不带 x_ai_encoding 时绝不新建，只写库负责的 x_sync / x_image_ops。
    let lean = sync_update(&old_sif(), &changed_image(), MINIMAL_SEMANTIC, &opts("real", "last")).unwrap();
    let (_, lean_semantic) = decode_bytes(&lean).unwrap();
    let lean_ext = lean_semantic.get("extensions").unwrap();
    assert!(lean_ext.get("x_ai_encoding").is_none(), "不得伪造 x_ai_encoding");
    assert!(lean_ext.get("x_sync").is_some());

    // 可选字段 None 即真正缺席，不用空串或 0 冒充。
    let no_source = SyncUpdateOptions { note: None, source_uri: None, ..opts("real", "last") };
    let lean2 = sync_update(&old_sif(), &changed_image(), MINIMAL_SEMANTIC, &no_source).unwrap();
    let (_, semantic2) = decode_bytes(&lean2).unwrap();
    let xsync = semantic2.get("extensions").unwrap().get("x_sync").unwrap();
    assert!(xsync.get("note").unwrap().is_null());
    assert!(semantic2.get("image_ref").unwrap().get("uri").is_none());
}

#[test]
fn protected_assertions_are_byte_identical() {
    // 口径：切片按行拼接 \n 后去掉尾部换行（与 team-lead 给的基线哈希一致）。
    let lib = source_file("src/lib.rs");
    let lib_lines: Vec<&str> = lib.lines().collect();
    let fn_line = lib_lines
        .iter()
        .position(|line| line.starts_with("pub fn validate_semantic"))
        .unwrap();
    let start = fn_line - 1; // 基线口径含函数上一行的 doc comment（L301-426）
    let end = (fn_line..lib_lines.len())
        .find(|i| lib_lines[*i].starts_with('}'))
        .unwrap();
    assert_eq!(
        hash_stripped(&lib_lines[start..=end].join("\n")),
        "7f044a5d18a9f96f487a71c5cece3db8c23b75354e2d41b3d375fb88b9bbbfb1",
        "validate_semantic 函数体零改"
    );
    let cfg_start = lib_lines
        .iter()
        .position(|line| line.starts_with("#[cfg(test)]"))
        .unwrap();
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
    let selftest = main_lines
        .iter()
        .position(|line| line.starts_with("fn cmd_selftest"))
        .unwrap();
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
