//! T45 SVG 双向转换接口自包含测试（零新增依赖）。
//! 覆盖：往返逐字段等价、底图字节一致、软降级、非法输入拒绝、无臆造字段、
//!       显式底图往返、禁止内嵌提取、数字 lexeme 与 XML 实体往返。

use sif_core::json::{dumps, parse, Value};
use sif_core::{
    decode_bytes, encode_bytes, export_svg_bytes, import_svg_bytes, sha256_hex,
    validate_semantic, SifError, SvgExportOptions, SvgImportOptions,
};
use std::fs;
use std::path::PathBuf;

const EXPORT_AT: &str = "2026-12-12T05:00:00+08:00";
const IMPORT_AT: &str = "2026-12-12T05:10:00+08:00";

fn demo(name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../demo")
        .join(name)
}

fn image_bytes() -> Vec<u8> {
    fs::read(demo("base.png")).expect("demo/base.png 必须存在")
}

fn semantic_json(image: &[u8]) -> String {
    format!(
        r#"{{
  "schema_version":"1.0.0",
  "provenance":{{
    "pipeline_name":"svg-bridge-test","pipeline_version":"1.0.0",
    "recognition_time":"2026-12-12T05:00:00+08:00",
    "models":[
      {{"name":"det","version":"3.1","task":"detection","confidence_threshold":0.5}},
      {{"name":"ocr","version":"2.0","task":"ocr","confidence_threshold":0.6}}
    ]
  }},
  "image_ref":{{"width":64,"height":64,"format":"png","sha256":"{}"}},
  "caption":{{"short":"街景行人与车辆","detailed":"一名行人与一辆汽车，背景为建筑。","tags":["street","outdoor"],"confidence":0.92}},
  "objects":[
    {{"id":"o1","category":"person","confidence":0.94,
      "bbox_2d":{{"coords_norm":[0.12,0.18,0.34,0.82],"format":"xyxy"}},
      "attributes":["head","body","hands","feet"]}},
    {{"id":"o2","category":"vehicle","confidence":0.89,
      "bbox_2d":{{"coords_norm":[0.45,0.4,0.78,0.7],"format":"xyxy"}},
      "attributes":["body","wheels"]}}
  ],
  "faces":[
    {{"id":"f1","confidence":0.91,
      "bbox_2d":{{"coords_norm":[0.15,0.19,0.24,0.3],"format":"xyxy"}},
      "attributes":["glasses","mouth"]}}
  ],
  "ocr":{{"texts":[
    {{"id":"t1","content":"STOP","language":"en","confidence":0.97,
      "bbox_2d":{{"coords_norm":[0.6,0.1,0.7,0.15],"format":"xyxy"}}}},
    {{"id":"t2","content":"主街","language":"zh-CN","confidence":0.88,
      "bbox_2d":{{"coords_norm":[0.17,0.8,0.5,0.95],"format":"xyxy"}}}}
  ]}},
  "extensions":{{"x_object_parts":{{
    "_dict_version":"1.0.0",
    "o1":{{"category":"person","parts":{{"head":"present","body":"present","hands":"present","feet":"present"}}}}
  }}}}
}}"#,
        sha256_hex(image)
    )
}

fn base_sif() -> (Vec<u8>, Vec<u8>, Value) {
    let image = image_bytes();
    let semantic = parse(&semantic_json(&image)).expect("fixture semantic 必须合法");
    assert!(validate_semantic(&semantic).is_empty(), "fixture 自身必须通过 schema");
    let sif = encode_bytes(&image, &semantic).expect("encode fixture");
    (sif, image, semantic)
}

fn export_opts(embed: bool) -> SvgExportOptions<'static> {
    SvgExportOptions { embed_image: embed, exported_at: Some(EXPORT_AT) }
}

fn import_opts(embed: bool) -> SvgImportOptions<'static> {
    SvgImportOptions {
        embed_image: embed,
        imported_at: Some(IMPORT_AT),
        verify_image_sha256: false,
    }
}

fn num(value: &Value) -> f64 {
    value.as_f64().expect("数字字段必须是 JSON number")
}

fn nearly(a: f64, b: f64) -> bool {
    (a - b).abs() < 1e-9
}

fn assert_bbox_eq(expected: &Value, actual: &Value, label: &str) {
    let e = expected.get("bbox_2d").and_then(|v| v.get("coords_norm")).and_then(Value::as_array)
        .unwrap_or_else(|| panic!("{label} 原 bbox 缺失"));
    let a = actual.get("bbox_2d").and_then(|v| v.get("coords_norm")).and_then(Value::as_array)
        .unwrap_or_else(|| panic!("{label} 往返 bbox 缺失"));
    assert_eq!(e.len(), a.len(), "{label} bbox 长度不一致");
    for index in 0..4 {
        assert!(nearly(num(&e[index]), num(&a[index])), "{label} bbox[{index}] 不一致");
    }
}

fn assert_core_eq(original: &Value, result: &Value) {
    let cap_o = original.get("caption").unwrap();
    let cap_r = result.get("caption").unwrap();
    assert_eq!(cap_o.get("short").and_then(Value::as_str), cap_r.get("short").and_then(Value::as_str));
    assert_eq!(cap_o.get("detailed").and_then(Value::as_str), cap_r.get("detailed").and_then(Value::as_str));
    assert_eq!(cap_o.get("tags").and_then(Value::as_array), cap_r.get("tags").and_then(Value::as_array));
    assert!(nearly(num(cap_o.get("confidence").unwrap()), num(cap_r.get("confidence").unwrap())));

    let objects_o = original.get("objects").and_then(Value::as_array).unwrap();
    let objects_r = result.get("objects").and_then(Value::as_array).unwrap();
    assert_eq!(objects_o.len(), objects_r.len());
    for (index, (before, after)) in objects_o.iter().zip(objects_r.iter()).enumerate() {
        let label = format!("objects[{index}]");
        assert_eq!(before.get("id").and_then(Value::as_str), after.get("id").and_then(Value::as_str), "{label}.id");
        assert_eq!(before.get("category").and_then(Value::as_str), after.get("category").and_then(Value::as_str), "{label}.category");
        assert!(nearly(num(before.get("confidence").unwrap()), num(after.get("confidence").unwrap())), "{label}.confidence");
        assert_bbox_eq(before, after, &label);
        assert_eq!(before.get("attributes").and_then(Value::as_array), after.get("attributes").and_then(Value::as_array), "{label}.attributes");
    }

    let faces_o = original.get("faces").and_then(Value::as_array).unwrap();
    let faces_r = result.get("faces").and_then(Value::as_array).unwrap();
    assert_eq!(faces_o.len(), faces_r.len());
    for (index, (before, after)) in faces_o.iter().zip(faces_r.iter()).enumerate() {
        let label = format!("faces[{index}]");
        assert_eq!(before.get("id").and_then(Value::as_str), after.get("id").and_then(Value::as_str), "{label}.id");
        assert!(nearly(num(before.get("confidence").unwrap()), num(after.get("confidence").unwrap())), "{label}.confidence");
        assert_bbox_eq(before, after, &label);
        assert_eq!(before.get("attributes").and_then(Value::as_array), after.get("attributes").and_then(Value::as_array), "{label}.attributes");
        assert!(after.get("category").is_none(), "faces 不应被臆造 category 字段");
    }

    let texts_o = original.get("ocr").and_then(|v| v.get("texts")).and_then(Value::as_array).unwrap();
    let texts_r = result.get("ocr").and_then(|v| v.get("texts")).and_then(Value::as_array).unwrap();
    assert_eq!(texts_o.len(), texts_r.len());
    for (index, (before, after)) in texts_o.iter().zip(texts_r.iter()).enumerate() {
        let label = format!("ocr.texts[{index}]");
        assert_eq!(before.get("id").and_then(Value::as_str), after.get("id").and_then(Value::as_str), "{label}.id");
        assert_eq!(before.get("content").and_then(Value::as_str), after.get("content").and_then(Value::as_str), "{label}.content");
        assert_eq!(before.get("language").and_then(Value::as_str), after.get("language").and_then(Value::as_str), "{label}.language");
        assert!(nearly(num(before.get("confidence").unwrap()), num(after.get("confidence").unwrap())), "{label}.confidence");
        assert_bbox_eq(before, after, &label);
    }
    assert!(validate_semantic(result).is_empty(), "往返语义必须通过 validate_semantic");
}

#[test]
fn roundtrip_embedded_image_preserves_core_fields() {
    let (sif, image, original) = base_sif();
    let svg = export_svg_bytes(&sif, &export_opts(true)).expect("export with embed");
    let back = import_svg_bytes(&svg, None, &import_opts(true)).expect("import from embedded SVG");
    let (base, result) = decode_bytes(&back).expect("decode roundtrip SIF");

    assert_eq!(base, image.as_slice(), "底图字节必须逐字节一致");
    assert_core_eq(&original, &result);

    let ext = result.get("extensions").unwrap().get("x_svg_roundtrip").unwrap();
    assert_eq!(ext.get("schema").unwrap().as_str(), Some("sif-svg-v1"));
    assert_eq!(ext.get("direction").unwrap().as_str(), Some("import"));
    assert_eq!(ext.get("imported_at").unwrap().as_str(), Some(IMPORT_AT));
    let svg_sha = sha256_hex(&svg);
    assert_eq!(ext.get("source_svg_sha256").unwrap().as_str(), Some(svg_sha.as_str()));
    assert_eq!(ext.get("embed_image").unwrap(), &Value::Bool(true));
}

#[test]
fn export_contract_elements_and_root_attributes() {
    let (sif, _, original) = base_sif();
    let svg = export_svg_bytes(&sif, &export_opts(false)).expect("export without embed");
    let text = String::from_utf8(svg).expect("SVG must be UTF-8");

    for expected in [
        "data-sif-schema=\"1\"",
        "data-schema-version=\"1.0.0\"",
        "data-direction=\"export\"",
        "data-exported-at=\"2026-12-12T05:00:00+08:00\"",
        "data-embed-image=\"false\"",
        "<title>街景行人与车辆</title>",
        "<desc data-confidence=\"0.92\" data-tags=\"street outdoor\">一名行人与一辆汽车，背景为建筑。</desc>",
        "data-models=\"det@3.1:detection:0.5;ocr@2.0:ocr:0.6\"",
        "<rect id=\"image_ref\"",
        "<rect id=\"o1\" data-category=\"person\" data-attributes=\"head body hands feet\"",
        "<rect id=\"f1\" data-category=\"face\"",
        "<text id=\"ocr0\" data-language=\"en\" data-id=\"t1\"",
        "<metadata id=\"parts-o1\"",
        "data-parts=\"head=present body=present hands=present feet=present\"",
    ] {
        assert!(text.contains(expected), "SVG 缺少契约元素：{expected}");
    }
    assert!(!text.contains("sif_base"), "未开 --embed-image 时不得内嵌底图");

    let source_sha = sha256_hex(dumps(&original).as_bytes());
    assert!(text.contains(&format!("data-source-sha256=\"{source_sha}\"")));

    let embedded = export_svg_bytes(&sif, &export_opts(true)).expect("export with embed");
    let embedded_text = String::from_utf8(embedded).unwrap();
    assert!(embedded_text.contains("<image id=\"sif_base\" href=\"data:image/png;base64,"));
    assert!(embedded_text.contains("data-embed-image=\"true\""));
}

#[test]
fn explicit_image_roundtrip_without_embed() {
    let (sif, image, original) = base_sif();
    let svg = export_svg_bytes(&sif, &export_opts(false)).unwrap();
    let back = import_svg_bytes(&svg, Some(&image), &import_opts(true)).unwrap();
    let (base, result) = decode_bytes(&back).unwrap();
    assert_eq!(base, image.as_slice());
    assert_core_eq(&original, &result);
    let ext = result.get("extensions").unwrap().get("x_svg_roundtrip").unwrap();
    assert_eq!(ext.get("embed_image").unwrap(), &Value::Bool(false));
}

#[test]
fn missing_image_or_disabled_embed_is_rejected() {
    let (sif, image, _) = base_sif();
    let plain = export_svg_bytes(&sif, &export_opts(false)).unwrap();
    let err = import_svg_bytes(&plain, None, &import_opts(true)).unwrap_err();
    assert!(matches!(err, SifError::Schema(_)), "无底图必须 Schema 错误：{err:?}");

    let embedded = export_svg_bytes(&sif, &export_opts(true)).unwrap();
    let disabled = SvgImportOptions { embed_image: false, imported_at: Some(IMPORT_AT), verify_image_sha256: false };
    let err = import_svg_bytes(&embedded, None, &disabled).unwrap_err();
    assert!(matches!(err, SifError::Schema(_)), "--no-embed 且无 --image 必须拒绝：{err:?}");

    // 显式 --image 与内嵌图同时存在时以显式底图为准，仍可正常产出。
    let ok = import_svg_bytes(&embedded, Some(&image), &import_opts(true)).expect("explicit image wins");
    let (base, _) = decode_bytes(&ok).unwrap();
    assert_eq!(base, image.as_slice());
}

#[test]
fn malformed_svg_rejected() {
    let (sif, _, _) = base_sif();
    let svg = export_svg_bytes(&sif, &export_opts(false)).unwrap();
    let text = String::from_utf8(svg).unwrap();

    let cases = [
        ("非 svg 根", "<html><body>x</body></html>".to_string()),
        ("缺 title", text.replace("<title>街景行人与车辆</title>", "").to_string()),
        ("缺 desc", text.replace("<desc data-confidence=\"0.92\" data-tags=\"street outdoor\">一名行人与一辆汽车，背景为建筑。</desc>", "").to_string()),
        ("缺 provenance", text.replace("<metadata id=\"provenance\"", "<metadata id=\"gone\"").to_string()),
        ("缺 image_ref", text.replace("<rect id=\"image_ref\"", "<rect id=\"gone\"").to_string()),
        ("bbox 非数字", text.replace("x=\"0.12\"", "x=\"abc\"").to_string()),
        ("confidence NaN", text.replace("data-confidence=\"0.94\"", "data-confidence=\"NaN\"").to_string()),
        ("confidence inf", text.replace("data-confidence=\"0.94\"", "data-confidence=\"inf\"").to_string()),
        ("标签未闭合", text.replace("</svg>", "").to_string()),
    ];
    for (label, input) in cases {
        let err = import_svg_bytes(input.as_bytes(), Some(&image_bytes()), &import_opts(true)).unwrap_err();
        assert!(matches!(err, SifError::Schema(_)), "{label} 应被 Schema 拒绝，实际 {err:?}");
    }
}

#[test]
fn soft_degradation_does_not_fabricate_optional_fields() {
    let image = image_bytes();
    let minimal = format!(
        r#"{{"schema_version":"1.0.0","provenance":{{"pipeline_name":"soft","pipeline_version":"1.0.0","recognition_time":"2026-12-12T05:00:00+08:00","models":[{{"name":"soft","version":"1.0.0","task":"detection","confidence_threshold":0.5}}]}},"image_ref":{{"width":64,"height":64,"format":"png","sha256":"{}"}},"caption":{{"short":"极简","confidence":0.7}},"objects":[{{"id":"only","category":"cup","confidence":0.8,"bbox_2d":{{"coords_norm":[0.1,0.2,0.6,0.7],"format":"xyxy"}}}}]}}"#,
        sha256_hex(&image)
    );
    let semantic = parse(&minimal).unwrap();
    let sif = encode_bytes(&image, &semantic).unwrap();
    let svg = export_svg_bytes(&sif, &export_opts(false)).unwrap();
    let back = import_svg_bytes(&svg, Some(&image), &import_opts(true)).unwrap();
    let (base, result) = decode_bytes(&back).unwrap();

    assert_eq!(base, image.as_slice());
    assert!(validate_semantic(&result).is_empty());
    assert_eq!(result.get("caption").unwrap().get("detailed").is_none(), true, "detailed 不得臆造");
    assert_eq!(result.get("caption").unwrap().get("tags").is_none(), true, "tags 不得臆造");
    assert!(result.get("provenance").unwrap().get("models").is_some(), "有来源的 models 必须保留");
    assert!(result.get("faces").is_none(), "faces 不得臆造");
    assert!(result.get("ocr").is_none(), "ocr 不得臆造");
    let object = &result.get("objects").unwrap().as_array().unwrap()[0];
    assert!(object.get("attributes").is_none(), "attributes 不得臆造");
    let ext = result.get("extensions").unwrap().as_object().unwrap();
    assert_eq!(ext.len(), 1, "只有 x_svg_roundtrip；x_object_parts 取不到即软降级");
    assert!(ext[0].0 == "x_svg_roundtrip");
    for fabricated in ["visual_style", "depth", "spatial_relations", "semantic_id"] {
        assert!(result.get(fabricated).is_none(), "{fabricated} 不得臆造");
    }
}

#[test]
fn missing_required_semantic_fields_are_never_fabricated() {
    let (sif, image, _) = base_sif();
    let svg = export_svg_bytes(&sif, &export_opts(false)).unwrap();
    let text = String::from_utf8(svg).unwrap();

    let cases = [
        ("缺 OCR language", text.replace(" data-language=\"en\"", "")),
        ("缺 object confidence", text.replace("data-confidence=\"0.94\"", "data-xyz=\"0.94\"")),
        ("缺 desc confidence", text.replace("data-confidence=\"0.92\"", "data-xyz=\"0.92\"")),
        ("缺 schema_version", text.replace("data-schema-version=\"1.0.0\"", "")),
        ("未知部件归属", text.replace("</svg>", "<metadata id=\"parts-ghost\" data-category=\"person\" data-parts=\"head=present\"/></svg>")),
    ];
    for (label, input) in cases {
        let err = import_svg_bytes(input.as_bytes(), Some(&image), &import_opts(true)).unwrap_err();
        assert!(matches!(err, SifError::Schema(_)), "{label} 应被拒绝，实际 {err:?}");
    }
}

#[test]
fn numeric_lexeme_and_xml_entities_roundtrip() {
    let image = image_bytes();
    let special = format!(
        r#"{{"schema_version":"1.0.0","provenance":{{"pipeline_name":"A & B <管道>","pipeline_version":"1.0.0","recognition_time":"2026-12-12T05:00:00+08:00","models":[{{"name":"m","version":"1","task":"caption","confidence_threshold":0.5}}]}},"image_ref":{{"width":64,"height":64,"format":"png","sha256":"{}"}},"caption":{{"short":"A & B <C> \"q\"","detailed":"a &amp; b","tags":["x&y"],"confidence":0.93}},"objects":[{{"id":"o\"1","category":"person","confidence":0.9,"bbox_2d":{{"coords_norm":[0.17,0.8,0.5,0.95],"format":"xyxy"}}}}]}}"#,
        sha256_hex(&image)
    );
    let semantic = parse(&special).expect("special semantic must be valid JSON");
    assert!(validate_semantic(&semantic).is_empty());
    let sif = encode_bytes(&image, &semantic).unwrap();
    let svg = export_svg_bytes(&sif, &export_opts(true)).unwrap();
    let back = import_svg_bytes(&svg, None, &import_opts(true)).unwrap();
    let (base, result) = decode_bytes(&back).unwrap();

    assert_eq!(base, image.as_slice());
    assert_eq!(
        result.get("caption").unwrap().get("short").and_then(Value::as_str),
        Some("A & B <C> \"q\"")
    );
    assert_eq!(
        result.get("provenance").unwrap().get("pipeline_name").and_then(Value::as_str),
        Some("A & B <管道>")
    );
    assert_eq!(
        result.get("caption").unwrap().get("tags").and_then(Value::as_array).unwrap()[0].as_str(),
        Some("x&y")
    );
    let object = &result.get("objects").unwrap().as_array().unwrap()[0];
    assert_eq!(object.get("id").and_then(Value::as_str), Some("o\"1"));
    assert_bbox_eq(&semantic.get("objects").unwrap().as_array().unwrap()[0], object, "special object");
}
