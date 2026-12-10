//! T39 多图合成验收：不重叠槽位、语义合并、无像素覆盖、历史同步。
//! 全部自包含：不依赖 demo 大文件，不修改任何既有断言。

use sif_core::json::{parse, Value};
use sif_core::{
    compose_image_bytes, compose_sifs, decode_bytes, encode_bytes, sha256_hex, ComposeOptions,
    HistoryPolicy, SifError,
};

fn png_header(w: u32, h: u32) -> Vec<u8> {
    let mut bytes = vec![0x89, b'P', b'N', b'G', 0x0d, 0x0a, 0x1a, 0x0a];
    bytes.extend_from_slice(&13u32.to_be_bytes());
    bytes.extend_from_slice(b"IHDR");
    bytes.extend_from_slice(&w.to_be_bytes());
    bytes.extend_from_slice(&h.to_be_bytes());
    bytes.extend_from_slice(&[8, 2, 0, 0, 0]);
    bytes.extend_from_slice(&[0, 0, 0, 0]);
    bytes
}

fn semantic(short: &str, w: i64, h: i64, bbox: [f64; 4], extra: &str) -> Value {
    let [x0, y0, x1, y1] = bbox;
    let text = format!(
        r#"{{
      "schema_version":"1.0.0",
      "provenance":{{
        "pipeline_name":"compose-test","pipeline_version":"1.0",
        "recognition_time":"2026-12-11T00:00:00+08:00",
        "models":[{{"name":"test-model","version":"1","task":"caption","confidence_threshold":0.5}}]
      }},
      "image_ref":{{"width":{w},"height":{h},"sha256":null,"format":"png","uri":"demo/base.png"}},
      "caption":{{"short":"{short}","confidence":0.9,"tags":["tag-a"]}},
      "objects":[{{"category":"object","confidence":0.8,"bbox_2d":{{"format":"xyxy","coords_norm":[{x0},{y0},{x1},{y1}]}}}}],
      "ocr":{{"texts":[{{"content":"TXT","language":"en","confidence":0.7,"bbox_2d":{{"format":"xyxy","coords_norm":[{x0},{y0},{x1},{y1}]}}}}]}}
      {extra}
    }}"#
    );
    parse(&text).expect("测试语义 JSON 必须合法")
}

fn sif(short: &str, w: i64, h: i64, bbox: [f64; 4], extra: &str) -> Vec<u8> {
    let base = png_header(w as u32, h as u32);
    encode_bytes(&base, &semantic(short, w, h, bbox, extra)).expect("编码测试 SIF 必须成功")
}

fn num(v: Option<&Value>) -> f64 {
    v.and_then(Value::as_f64).unwrap_or(-1.0)
}

#[test]
fn compose_two_merges_semantics_without_pixel_overlay() {
    let a = sif("一只橘猫", 64, 64, [0.1, 0.2, 0.6, 0.7], "");
    let b = sif("一个杯子", 64, 64, [0.2, 0.3, 0.8, 0.9], "");
    let out = compose_sifs(&[&a, &b]).expect("两图合成必须成功");
    let (base, root) = decode_bytes(&out).expect("输出必须可解码");

    let (first_base, _) = decode_bytes(&a).unwrap();
    assert_eq!(base, first_base, "语义模式必须字节沿用首图底图，不做像素覆盖");

    let short = root.get("caption").unwrap().get("short").unwrap().as_str().unwrap();
    assert!(short.contains("一只橘猫") && short.contains("一个杯子"));
    let objects = root.get("objects").unwrap().as_array().unwrap();
    assert_eq!(objects.len(), 2);
    assert_eq!(objects[0].get("source_sif_index").unwrap().as_i64(), Some(0));
    assert_eq!(objects[1].get("source_sif_index").unwrap().as_i64(), Some(1));
    assert_eq!(
        root.get("caption").unwrap().get("tags").unwrap().as_array().unwrap().len(),
        1,
        "重复 tags 应去重"
    );
    assert_eq!(
        root.get("ocr").unwrap().get("texts").unwrap().as_array().unwrap().len(),
        2
    );
    assert_eq!(
        root.get("image_ref").unwrap().get("sha256").unwrap().as_str().unwrap(),
        sha256_hex(first_base)
    );

    let ext = root.get("extensions").unwrap();
    let x = ext.get("x_compose").unwrap();
    assert_eq!(x.get("input_count").unwrap().as_i64(), Some(2));
    assert_eq!(x.get("base_source").unwrap().as_str(), Some("first"));
    assert!(x.get("layout").unwrap().is_null());
    assert_eq!(x.get("bbox_count").unwrap().as_i64(), Some(0), "无 layout 不改写坐标");

    let ops = ext.get("x_image_ops").unwrap().as_array().unwrap();
    assert_eq!(ops.len(), 1, "默认 last 只留一条");
    assert_eq!(ops[0].get("op").unwrap().as_str(), Some("compose"));
    let synced = ops[0].get("synced_image_ref").unwrap();
    let ir = root.get("image_ref").unwrap();
    for key in ["width", "height", "sha256", "format"] {
        assert_eq!(synced.get(key), ir.get(key), "同步快照必须逐字段对齐当前 image_ref");
    }
}

#[test]
fn compose_layout_remaps_bboxes_to_non_overlapping_slots() {
    let a = sif("A", 100, 100, [0.0, 0.0, 0.5, 0.5], "");
    let b = sif("B", 100, 100, [0.0, 0.0, 0.5, 0.5], "");
    let stitched = png_header(400, 200);
    let options = ComposeOptions {
        composed_base: Some(&stitched),
        columns: 2,
        rows: 1,
        note: Some("不重叠横向拼接"),
        history: HistoryPolicy::Last,
    };
    let out = compose_image_bytes(&[&a, &b], &options).expect("槽位合成必须成功");
    let (base, root) = decode_bytes(&out).unwrap();
    assert_eq!(base, stitched, "provided 底图必须原样透传");

    let ir = root.get("image_ref").unwrap();
    assert_eq!(ir.get("width").unwrap().as_i64(), Some(400));
    assert_eq!(ir.get("height").unwrap().as_i64(), Some(200));
    assert_eq!(ir.get("uri").unwrap().as_str(), Some("sif://compose"));
    assert_eq!(ir.get("sha256").unwrap().as_str().unwrap(), sha256_hex(&stitched));

    let objects = root.get("objects").unwrap().as_array().unwrap();
    let c0 = objects[0].get("bbox_2d").unwrap().get("coords_norm").unwrap().as_array().unwrap();
    let c1 = objects[1].get("bbox_2d").unwrap().get("coords_norm").unwrap().as_array().unwrap();
    let band0 = [num(c0.get(0)), num(c0.get(1)), num(c0.get(2)), num(c0.get(3))];
    let band1 = [num(c1.get(0)), num(c1.get(1)), num(c1.get(2)), num(c1.get(3))];
    assert_eq!(band0, [0.0, 0.0, 0.25, 0.5]);
    assert_eq!(band1, [0.5, 0.0, 0.75, 0.5]);
    assert!(band0[2] <= band1[0], "两个槽位的框不得重叠");

    let texts = root.get("ocr").unwrap().get("texts").unwrap().as_array().unwrap();
    let t0 = texts[0].get("bbox_2d").unwrap().get("coords_norm").unwrap().as_array().unwrap();
    assert_eq!(num(t0.get(2)), 0.25, "OCR 框也要按槽位重映射");

    let x = root.get("extensions").unwrap().get("x_compose").unwrap();
    assert_eq!(x.get("bbox_count").unwrap().as_i64(), Some(4), "2 objects + 2 OCR");
    assert_eq!(x.get("bbox_policy").unwrap().as_str(), Some("coords_norm_slot_remap"));
    assert_eq!(x.get("layout").unwrap().get("policy").unwrap().as_str(), Some("non_overlapping_row_major"));
}

#[test]
fn compose_2x2_grid_places_four_inputs_in_distinct_cells() {
    let inputs: Vec<Vec<u8>> = (0..4)
        .map(|i| sif(&format!("输入{i}"), 50, 50, [0.25, 0.25, 0.75, 0.75], ""))
        .collect();
    let refs: Vec<&[u8]> = inputs.iter().map(|v| v.as_slice()).collect();
    let stitched = png_header(200, 200);
    let out = compose_image_bytes(
        &refs,
        &ComposeOptions {
            composed_base: Some(&stitched),
            columns: 2,
            rows: 2,
            note: None,
            history: HistoryPolicy::Last,
        },
    )
    .expect("2x2 合成必须成功");
    let (_, root) = decode_bytes(&out).unwrap();
    let objects = root.get("objects").unwrap().as_array().unwrap();
    let expected = [
        [0.125, 0.125, 0.375, 0.375],
        [0.625, 0.125, 0.875, 0.375],
        [0.125, 0.625, 0.375, 0.875],
        [0.625, 0.625, 0.875, 0.875],
    ];
    for (index, item) in objects.iter().enumerate() {
        let arr = item.get("bbox_2d").unwrap().get("coords_norm").unwrap().as_array().unwrap();
        let got = [num(arr.get(0)), num(arr.get(1)), num(arr.get(2)), num(arr.get(3))];
        assert_eq!(got, expected[index], "槽位 {index} 坐标应落在独立格子");
    }
}

#[test]
fn compose_rejects_video_semantics_and_dual_magic() {
    let normal = sif("普通图", 32, 32, [0.1, 0.1, 0.9, 0.9], "");
    let video = sif(
        "伪视频",
        32,
        32,
        [0.1, 0.1, 0.9, 0.9],
        r#","extensions":{"x_video_semantics":{"scenes":[]}}"#,
    );
    match compose_sifs(&[&video, &normal]) {
        Err(SifError::Schema(_)) => {}
        other => panic!("含视频语义的输入必须被拒绝，实际：{other:?}"),
    }
    let (_, _, magic) = sif_core::decode_any_bytes(&video).unwrap();
    assert_eq!(magic, sif_core::SifMagic::Image);
}

#[test]
fn compose_rejects_empty_bad_layout_and_slot_overflow() {
    assert!(compose_sifs(&[]).is_err());
    let a = sif("A", 32, 32, [0.1, 0.1, 0.9, 0.9], "");
    let b = sif("B", 32, 32, [0.1, 0.1, 0.9, 0.9], "");
    let bad = ComposeOptions {
        composed_base: None,
        columns: 2,
        rows: 0,
        note: None,
        history: HistoryPolicy::Last,
    };
    assert!(compose_image_bytes(&[&a], &bad).is_err(), "columns/rows 必须同时给");
    let overflow = ComposeOptions {
        composed_base: None,
        columns: 1,
        rows: 1,
        note: None,
        history: HistoryPolicy::Last,
    };
    assert!(compose_image_bytes(&[&a, &b], &overflow).is_err(), "超过槽位数必须拒绝");
}

#[test]
fn compose_history_none_strips_ops_and_full_keeps_record() {
    let a = sif("A", 32, 32, [0.1, 0.1, 0.9, 0.9], "");
    let b = sif("B", 32, 32, [0.1, 0.1, 0.9, 0.9], "");
    let none = ComposeOptions {
        history: HistoryPolicy::None,
        ..ComposeOptions::default()
    };
    let out = compose_image_bytes(&[&a, &b], &none).unwrap();
    let (_, root) = decode_bytes(&out).unwrap();
    assert!(root.get("extensions").unwrap().get("x_image_ops").is_none());
    assert!(root.get("extensions").unwrap().get("x_compose").is_some());

    let full = ComposeOptions {
        history: HistoryPolicy::Full,
        ..ComposeOptions::default()
    };
    let out = compose_image_bytes(&[&a, &b], &full).unwrap();
    let (_, root) = decode_bytes(&out).unwrap();
    assert_eq!(root.get("extensions").unwrap().get("x_image_ops").unwrap().as_array().unwrap().len(), 1);
}
