//! T43 验收：对象分类部件字典 + 独立软校验 + extensions.x_object_parts 写入。
//! 全部自包含：语义用内联夹具，底图复用 demo/base.png，不依赖 demo 大语义文件。
use sif_core::json::{dumps, parse, Value};
use sif_core::{
    all_categories_prompt, apply_object_parts, canonical_object_category, check_object_parts,
    decode_bytes, encode_bytes, object_parts_prompt, parts_for_category, validate_semantic,
    OBJECT_PART_ALIASES, OBJECT_PART_DICT, OBJECT_PARTS_DICT_VERSION,
};
use std::path::PathBuf;

fn fixture(name: &str) -> Vec<u8> {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../demo")
        .join(name);
    std::fs::read(&path).unwrap_or_else(|e| panic!("读取夹具 {name} 失败：{e}"))
}

/// 内联最小合法语义；extra 为追加的顶层字段片段（如 "objects":[...]）。
fn base_semantic(extra: &str) -> Value {
    let text = format!(
        r#"{{
  "schema_version":"1.0.0",
  "provenance":{{
    "pipeline_name":"t43-fixture",
    "pipeline_version":"1.0.0",
    "recognition_time":"2026-12-11T01:00:00+08:00",
    "models":[{{"name":"fixture","version":"1","task":"detection","confidence_threshold":0}}]
  }},
  "image_ref":{{"width":64,"height":64,"format":"png","sha256":"622cbd8de1dc523f1285206e616f9694824fd3beea570a777c8c11c9ebfc708e"}},
  "caption":{{"short":"对象部件测试夹具","detailed":"自包含测试语义，不代表真实识别","tags":["t43"],"confidence":1}},
  {extra}
}}"#
    );
    parse(&text).unwrap_or_else(|e| panic!("夹具 JSON 非法：{e}\n{text}"))
}

fn report_items(report: &Value) -> &[Value] {
    report.get("items").unwrap().as_array().unwrap()
}

fn str_field<'a>(value: &'a Value, key: &str) -> &'a str {
    value.get(key).unwrap().as_str().unwrap()
}

fn strings(value: Option<&Value>) -> Vec<&str> {
    value
        .unwrap()
        .as_array()
        .unwrap()
        .iter()
        .map(|item| item.as_str().unwrap())
        .collect()
}

#[test]
fn person_required_parts_all_hit() {
    let semantic = base_semantic(
        r#""objects":[{"id":"o1","category":"person","confidence":0.9,"bbox_2d":{"coords_norm":[0,0,1,1],"format":"xyxy"},"attributes":["head","body","hands","feet","sitting"]}]"#,
    );
    assert!(validate_semantic(&semantic).is_empty());
    let report = check_object_parts(&semantic);
    assert_eq!(str_field(&report, "status"), "ok");
    assert_eq!(report.get("checked").unwrap().as_i64(), Some(1));
    assert_eq!(report.get("objects_with_gaps").unwrap().as_i64(), Some(0));
    let item = &report_items(&report)[0];
    assert_eq!(str_field(item, "object_id"), "o1");
    assert_eq!(str_field(item, "category"), "person");
    assert_eq!(item.get("dict_hit"), Some(&Value::Bool(true)));
    assert!(strings(item.get("missing_required")).is_empty());
    for part in ["head", "body", "hands", "feet"] {
        assert!(strings(item.get("present")).contains(&part), "缺命中部件 {part}");
    }
}

#[test]
fn face_required_parts_all_hit() {
    let semantic = base_semantic(
        r#""faces":[{"id":"f1","confidence":0.95,"bbox_2d":{"coords_norm":[0,0,1,1],"format":"xyxy"},"attributes":["glasses","mouth","ears","hairstyle"]}]"#,
    );
    assert!(validate_semantic(&semantic).is_empty());
    let report = check_object_parts(&semantic);
    assert_eq!(str_field(&report, "status"), "ok");
    let item = &report_items(&report)[0];
    assert_eq!(str_field(item, "object_id"), "f1");
    assert_eq!(str_field(item, "category"), "face");
    assert_eq!(str_field(item, "category_source"), "faces_group");
    assert_eq!(item.get("dict_hit"), Some(&Value::Bool(true)));
    assert!(strings(item.get("missing_required")).is_empty());
    for part in ["glasses", "mouth", "ears", "hairstyle"] {
        assert!(strings(item.get("present")).contains(&part), "缺命中部件 {part}");
    }
}

#[test]
fn missing_parts_are_soft_warning_only() {
    let semantic = base_semantic(
        r#""objects":[{"id":"o2","category":"person","confidence":0.8,"bbox_2d":{"coords_norm":[0,0,1,1],"format":"xyxy"},"attributes":["head"]}]"#,
    );
    let report = check_object_parts(&semantic);
    assert_eq!(str_field(&report, "status"), "needs_attention");
    assert_eq!(report.get("objects_with_gaps").unwrap().as_i64(), Some(1));
    assert_eq!(
        strings(report_items(&report)[0].get("missing_required")),
        vec!["body", "hands", "feet"]
    );
    // 核心校验零改：缺部件仍合法，编码不被拒绝。
    assert!(validate_semantic(&semantic).is_empty());
    let image = fixture("base.png");
    assert!(encode_bytes(&image, &semantic).is_ok(), "软校验不得拒绝编码");
}

#[test]
fn alias_human_maps_to_person() {
    assert_eq!(parts_for_category("human"), parts_for_category("person"));
    assert_eq!(canonical_object_category("HUMAN"), Some("person"));
    assert_eq!(canonical_object_category("human-face"), Some("face"));
    assert_eq!(canonical_object_category("person_closeup"), Some("person"));
    let semantic = base_semantic(
        r#""objects":[{"id":"o3","category":"human","confidence":0.9,"bbox_2d":{"coords_norm":[0,0,1,1],"format":"xyxy"},"attributes":["head","body","hands","feet"]}]"#,
    );
    let report = check_object_parts(&semantic);
    let item = &report_items(&report)[0];
    assert_eq!(str_field(item, "category"), "human");
    assert_eq!(item.get("dict_hit"), Some(&Value::Bool(true)));
    assert_eq!(str_field(item, "status"), "ok");
}

#[test]
fn unknown_category_soft_downgrade() {
    assert!(parts_for_category("ufo_object").is_none());
    assert!(canonical_object_category("").is_none());
    let semantic = base_semantic(
        r#""objects":[{"id":"o4","category":"ufo_object","confidence":0.5,"bbox_2d":{"coords_norm":[0,0,1,1],"format":"xyxy"},"attributes":["weird_part"]}]"#,
    );
    let report = check_object_parts(&semantic);
    assert_eq!(str_field(&report, "status"), "unknown_category");
    assert_eq!(report.get("objects_with_gaps").unwrap().as_i64(), Some(0));
    let item = &report_items(&report)[0];
    assert_eq!(item.get("dict_hit"), Some(&Value::Bool(false)));
    assert!(strings(item.get("missing_required")).is_empty());
}

#[test]
fn apply_writes_extension_and_check_reads_it() {
    let semantic = base_semantic(
        r#""objects":[{"id":"o5","category":"person","confidence":0.9,"bbox_2d":{"coords_norm":[0,0,1,1],"format":"xyxy"}}]"#,
    );
    let parts = vec![
        ("head".to_string(), "present".to_string()),
        ("body".to_string(), "jacket".to_string()),
        ("hands".to_string(), "null".to_string()),
        ("feet".to_string(), "present".to_string()),
    ];
    let updated = apply_object_parts(&semantic, "o5", &parts).unwrap();
    assert!(validate_semantic(&updated).is_empty());
    let x = updated.get("extensions").unwrap().get("x_object_parts").unwrap();
    assert_eq!(
        x.get("_dict_version").unwrap().as_str(),
        Some(OBJECT_PARTS_DICT_VERSION)
    );
    let entry = x.get("o5").unwrap();
    assert_eq!(entry.get("category").unwrap().as_str(), Some("person"));
    assert_eq!(
        entry.get("parts").unwrap().get("head").unwrap().as_str(),
        Some("present")
    );

    let report = check_object_parts(&updated);
    let item = &report_items(&report)[0];
    let present = strings(item.get("present"));
    for part in ["head", "body", "feet"] {
        assert!(present.contains(&part), "扩展声明的 {part} 未被软校验读到");
    }
    assert!(!present.contains(&"hands"), "显式 null 不得冒充 present");
    assert_eq!(strings(item.get("missing_required")), vec!["hands"]);
    // 叠加不覆盖：输入 semantic 零改，核心 objects 也未变。
    assert!(semantic.get("extensions").is_none());
    assert_eq!(
        dumps(updated.get("objects").unwrap()),
        dumps(semantic.get("objects").unwrap())
    );
}

#[test]
fn apply_rejects_unknown_object_id() {
    let semantic = base_semantic(
        r#""objects":[{"id":"real","category":"person","confidence":0.9,"bbox_2d":{"coords_norm":[0,0,1,1],"format":"xyxy"}}]"#,
    );
    let err = apply_object_parts(&semantic, "missing", &[("head".into(), "present".into())])
        .unwrap_err();
    assert!(matches!(err, sif_core::SifError::Schema(_)));
    assert!(err.to_string().contains("拒绝臆造"), "错误信息：{err}");
}

#[test]
fn absent_x_object_parts_soft_degrades_without_error() {
    let semantic = base_semantic(
        r#""objects":[{"id":"o6","category":"person","confidence":0.9,"bbox_2d":{"coords_norm":[0,0,1,1],"format":"xyxy"},"attributes":["head"]}]"#,
    );
    assert!(semantic.get("extensions").is_none());
    let report = check_object_parts(&semantic);
    assert_eq!(report.get("checked").unwrap().as_i64(), Some(1));
    assert_eq!(str_field(&report, "status"), "needs_attention");
    assert_eq!(
        strings(report_items(&report)[0].get("missing_required")),
        vec!["body", "hands", "feet"]
    );

    let empty = base_semantic(r#""note":"no objects""#);
    let empty_report = check_object_parts(&empty);
    assert_eq!(empty_report.get("checked").unwrap().as_i64(), Some(0));
    assert_eq!(str_field(&empty_report, "status"), "ok");
    assert!(report_items(&empty_report).is_empty());
}

#[test]
fn dictionary_full_table_is_nonempty_and_consistent() {
    assert_eq!(OBJECT_PART_DICT.len(), 9);
    for (category, required, optional) in OBJECT_PART_DICT {
        assert!(!category.is_empty());
        assert_eq!(*category, category.to_ascii_lowercase().as_str());
        assert!(category.chars().all(|c| c.is_ascii_alphanumeric() || c == '_'));
        assert!(!required.is_empty(), "{category} 必需部件不可为空");
        assert!(!optional.is_empty(), "{category} 可选部件不可为空");
        assert!(parts_for_category(category).is_some());
    }
    for (alias, canonical) in OBJECT_PART_ALIASES {
        assert!(parts_for_category(canonical).is_some(), "别名 {alias} 指向未知规范类别");
        assert!(parts_for_category(alias).is_some(), "别名 {alias} 未命中");
    }
}

#[test]
fn prompts_cover_required_labels_and_unknown_fallback() {
    let person = object_parts_prompt("person");
    for label in [
        "人形(person)",
        "头部",
        "身体",
        "手",
        "脚",
        "手臂",
        "腿",
        "脖子",
        "缺失部位请显式标 null，不要臆造",
    ] {
        assert!(person.contains(label), "person 提示词缺 {label}：{person}");
    }
    assert_eq!(person, object_parts_prompt("human"));
    let face = object_parts_prompt("face");
    for label in ["脸部(face)", "眼镜", "嘴巴", "耳朵", "发型"] {
        assert!(face.contains(label), "face 提示词缺 {label}：{face}");
    }
    let unknown = object_parts_prompt("alien_thing");
    assert!(unknown.contains("无内置字典") && unknown.contains("不要臆造"));
    let all = all_categories_prompt();
    for (category, _, _) in OBJECT_PART_DICT {
        assert!(all.contains(category), "汇总提示词缺类别 {category}");
    }
}

#[test]
fn encode_decode_roundtrip_keeps_base_and_parts() {
    let image = fixture("base.png");
    let semantic = base_semantic(
        r#""objects":[{"id":"o7","category":"person","confidence":0.9,"bbox_2d":{"coords_norm":[0,0,1,1],"format":"xyxy"}}]"#,
    );
    let updated = apply_object_parts(
        &semantic,
        "o7",
        &[("head".to_string(), "present".to_string())],
    )
    .unwrap();
    let sif = encode_bytes(&image, &updated).unwrap();
    let (decoded_image, decoded_semantic) = decode_bytes(&sif).unwrap();
    assert_eq!(decoded_image, image.as_slice(), "底图字节必须零改动");
    assert_eq!(dumps(&decoded_semantic), dumps(&updated));
    assert_eq!(report_items(&check_object_parts(&decoded_semantic)).len(), 1);
}

#[test]
fn apply_preserves_existing_extension_entries() {
    let semantic = base_semantic(
        r#""objects":[{"id":"p1","category":"person","confidence":0.9,"bbox_2d":{"coords_norm":[0,0,1,1],"format":"xyxy"}}],"extensions":{"x_object_parts":{"_dict_version":"1.0.0"},"x_vendor":{"note":"keep"}}"#,
    );
    let updated = apply_object_parts(&semantic, "p1", &[("head".into(), "present".into())])
        .unwrap();
    let ext = updated.get("extensions").unwrap();
    assert_eq!(
        ext.get("x_vendor").unwrap().get("note").unwrap().as_str(),
        Some("keep")
    );
    let x = ext.get("x_object_parts").unwrap();
    assert_eq!(
        x.get("_dict_version").unwrap().as_str(),
        Some(OBJECT_PARTS_DICT_VERSION)
    );
    assert!(x.get("p1").is_some());
}

#[test]
fn malformed_object_entries_are_skipped_without_panic() {
    let semantic = base_semantic(
        r#""objects":[null,{"category":"person","confidence":0.9,"bbox_2d":{"coords_norm":[0,0,1,1],"format":"xyxy"}},"bad"]"#,
    );
    let report = check_object_parts(&semantic);
    assert_eq!(report.get("checked").unwrap().as_i64(), Some(1));
    let item = &report_items(&report)[0];
    assert_eq!(str_field(item, "object_id"), "objects[1]");
    assert_eq!(str_field(item, "id_from"), "index");
    assert_eq!(
        strings(item.get("missing_required")),
        vec!["head", "body", "hands", "feet"]
    );
}

// ---- 背景/场景类别（增量：字典 8 类 → 9 类，纯追加，核心零改） ----

#[test]
fn background_required_parts_all_hit() {
    let semantic = base_semantic(
        r#""objects":[{"id":"bg1","category":"background","confidence":0.9,"bbox_2d":{"coords_norm":[0,0,1,1],"format":"xyxy"},"attributes":["scene_type","background_elements","lighting","color_tone","indoor"]}]"#,
    );
    assert!(validate_semantic(&semantic).is_empty());
    let report = check_object_parts(&semantic);
    assert_eq!(str_field(&report, "status"), "ok");
    assert_eq!(report.get("checked").unwrap().as_i64(), Some(1));
    let item = &report_items(&report)[0];
    assert_eq!(str_field(item, "object_id"), "bg1");
    assert_eq!(str_field(item, "category"), "background");
    assert_eq!(item.get("dict_hit"), Some(&Value::Bool(true)));
    assert!(strings(item.get("missing_required")).is_empty());
    for part in ["scene_type", "background_elements", "lighting", "color_tone"] {
        assert!(strings(item.get("present")).contains(&part), "缺命中部件 {part}");
    }
    assert_eq!(strings(item.get("optional")), vec!["weather", "time_of_day", "depth"]);
}

#[test]
fn background_aliases_and_prompt() {
    for alias in ["scene", "scenery", "environment", "backdrop", "setting", "background_scene"] {
        assert_eq!(
            parts_for_category(alias),
            parts_for_category("background"),
            "别名 {alias} 未归一到 background"
        );
        assert_eq!(canonical_object_category(alias), Some("background"));
    }
    assert_eq!(canonical_object_category("SCENE"), Some("background"));
    let prompt = object_parts_prompt("scene");
    for label in [
        "背景场景(background)", "场景类型", "背景元素", "光照", "色调氛围",
        "天气", "时段", "空间层次", "缺失部位请显式标 null，不要臆造",
    ] {
        assert!(prompt.contains(label), "background 提示词缺 {label}：{prompt}");
    }
    assert_eq!(prompt, object_parts_prompt("background"));
}

#[test]
fn background_apply_check_roundtrip() {
    let semantic = base_semantic(
        r#""objects":[{"id":"bg2","category":"scenery","confidence":0.85,"bbox_2d":{"coords_norm":[0,0,1,1],"format":"xyxy"}}]"#,
    );
    let parts = vec![
        ("scene_type".to_string(), "outdoor".to_string()),
        ("background_elements".to_string(), "sky,ground".to_string()),
        ("lighting".to_string(), "null".to_string()),
        ("color_tone".to_string(), "warm".to_string()),
    ];
    let updated = apply_object_parts(&semantic, "bg2", &parts).unwrap();
    assert!(validate_semantic(&updated).is_empty());
    let x = updated.get("extensions").unwrap().get("x_object_parts").unwrap();
    let entry = x.get("bg2").unwrap();
    assert_eq!(
        entry.get("category").unwrap().as_str(),
        Some("background"),
        "别名 scenery 应归一写入 background"
    );
    let report = check_object_parts(&updated);
    let item = &report_items(&report)[0];
    assert_eq!(str_field(item, "status"), "needs_attention");
    assert_eq!(strings(item.get("missing_required")), vec!["lighting"]);
    let present = strings(item.get("present"));
    for part in ["scene_type", "background_elements", "color_tone"] {
        assert!(present.contains(&part), "扩展声明的 {part} 未被软校验读到");
    }
    assert!(!present.contains(&"lighting"), "显式 null 不得冒充 present");
    assert!(semantic.get("extensions").is_none(), "叠加不覆盖：输入零改");
}
