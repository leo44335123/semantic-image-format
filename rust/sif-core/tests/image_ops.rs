use sif_core::json::{dumps, parse, Value};
use sif_core::{
    crop_image_bytes, decode_bytes, flip_image_bytes, image_dimensions, rescale_image_bytes,
    rotate_image_bytes, sha256_hex, update_semantic_bytes,
};
use std::path::PathBuf;

fn fixture(name: &str) -> Vec<u8> {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../demo").join(name);
    std::fs::read(&path).unwrap_or_else(|e| panic!("读取夹具 {name} 失败：{e}"))
}

fn semantic_with_box() -> Value {
    parse(
        r#"{
        "schema_version":"1.0.0",
        "provenance":{"pipeline_name":"test","pipeline_version":"1.0","recognition_time":"2026-12-11T00:00:00+08:00",
          "models":[{"name":"test-model","version":"1.0","task":"caption","confidence_threshold":0.5}]},
        "image_ref":{"width":64,"height":64,"format":"png","uri":"demo/base.png"},
        "caption":{"short":"测试图","detailed":"测试图详细","tags":["test"],"confidence":0.9},
        "objects":[{"category":"杯","confidence":0.9,"bbox_2d":{"coords_norm":[0.25,0.25,0.75,0.75],"format":"xyxy"}}]
    }"#,
    )
    .unwrap()
}

fn obj(v: &Value) -> &Value {
    v.get("objects").unwrap().as_array().unwrap().first().unwrap()
}

fn coords(v: &Value) -> Vec<f64> {
    obj(v)
        .get("bbox_2d")
        .unwrap()
        .get("coords_norm")
        .unwrap()
        .as_array()
        .unwrap()
        .iter()
        .map(|x| x.as_f64().unwrap())
        .collect()
}

#[test]
fn sha256_known_vector() {
    assert_eq!(
        sha256_hex(b"abc"),
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    );
    assert_eq!(
        sha256_hex(b""),
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    );
}

#[test]
fn image_dimensions_png() {
    let base = fixture("base.png");
    let (w, h, fmt) = image_dimensions(&base).unwrap();
    assert_eq!((w, h), (64, 64));
    assert_eq!(fmt, "png");
    let big = fixture("base512.png");
    let (w, h, _) = image_dimensions(&big).unwrap();
    assert_eq!((w, h), (512, 512));
}

#[test]
fn rescale_recomputes_image_ref_and_keeps_semantics() {
    let old = sif_core::encode_bytes(&fixture("base.png"), &semantic_with_box()).unwrap();
    let big = fixture("base512.png");
    let new = rescale_image_bytes(&old, &big, 512, 512, Some("2x 放大")).unwrap();
    let (base, sem) = decode_bytes(&new).unwrap();

    assert_eq!(base, big.as_slice(), "底图必须是新字节");
    let ir = sem.get("image_ref").unwrap();
    assert_eq!(ir.get("width").unwrap().as_i64(), Some(512));
    assert_eq!(ir.get("height").unwrap().as_i64(), Some(512));
    assert_eq!(ir.get("sha256").unwrap().as_str().unwrap(), sha256_hex(&big));
    assert_eq!(sem.get("caption").unwrap().get("short").unwrap().as_str().unwrap(), "测试图");
    assert_eq!(coords(&sem), vec![0.25, 0.25, 0.75, 0.75], "等比缩放归一化框原样");

    let ops = sem.get("extensions").unwrap().get("x_image_ops").unwrap().as_array().unwrap();
    assert_eq!(ops.len(), 1);
    assert_eq!(ops[0].get("op").unwrap().as_str().unwrap(), "rescale");
    assert_eq!(ops[0].get("old_width").unwrap().as_i64(), Some(64));
    assert_eq!(ops[0].get("new_width").unwrap().as_i64(), Some(512));
}

#[test]
fn crop_remaps_bbox() {
    let old = sif_core::encode_bytes(&fixture("base.png"), &semantic_with_box()).unwrap();
    let big = fixture("base512.png");
    let new = crop_image_bytes(&old, &big, [0.0, 0.0, 0.5, 0.5], 256, 256, None).unwrap();
    let (_, sem) = decode_bytes(&new).unwrap();
    assert_eq!(coords(&sem), vec![0.5, 0.5, 1.0, 1.0], "左上半区裁剪后框放大 2 倍");
    let ops = sem.get("extensions").unwrap().get("x_image_ops").unwrap().as_array().unwrap();
    assert_eq!(ops[0].get("op").unwrap().as_str().unwrap(), "crop");
}

#[test]
fn rotate_and_flip_transform_bbox() {
    let old = sif_core::encode_bytes(&fixture("base.png"), &semantic_with_box()).unwrap();
    let base = fixture("base.png");

    let rot = rotate_image_bytes(&old, &base, 180, None).unwrap();
    let (_, sem) = decode_bytes(&rot).unwrap();
    assert_eq!(coords(&sem), vec![0.25, 0.25, 0.75, 0.75], "中心对称框 180 度后不变");

    let flip = flip_image_bytes(&old, &base, "h", None).unwrap();
    let (_, sem) = decode_bytes(&flip).unwrap();
    assert_eq!(coords(&sem), vec![0.25, 0.25, 0.75, 0.75], "水平翻转中心对称框不变");
}

#[test]
fn rotate_90_moves_bbox() {
    let mut sem = semantic_with_box();
    if let Value::Object(root) = &mut sem {
        if let Some(Value::Array(objs)) = root.iter_mut().find(|(k, _)| k == "objects").map(|(_, v)| v) {
            if let Value::Object(o) = &mut objs[0] {
                if let Some(Value::Object(b)) = o.iter_mut().find(|(k, _)| k == "bbox_2d").map(|(_, v)| v) {
                    if let Some((_, Value::Array(c))) = b.iter_mut().find(|(k, _)| k == "coords_norm") {
                        *c = vec![
                            Value::Number("0.1".into()), Value::Number("0.2".into()),
                            Value::Number("0.3".into()), Value::Number("0.6".into()),
                        ];
                    }
                }
            }
        }
    }
    let old = sif_core::encode_bytes(&fixture("base.png"), &sem).unwrap();
    let rot = rotate_image_bytes(&old, &fixture("base.png"), 90, None).unwrap();
    let (_, out) = decode_bytes(&rot).unwrap();
    assert_eq!(coords(&out), vec![0.4, 0.1, 0.8, 0.3], "90 度: x'=1-y, y'=x");
}

#[test]
fn update_keeps_base_and_merges_fields() {
    let old = sif_core::encode_bytes(&fixture("base.png"), &semantic_with_box()).unwrap();
    let patch = parse(
        r#"{"caption":{"short":"新标题","detailed":"新详细","tags":["a","b"],"confidence":0.8}}"#,
    )
    .unwrap();
    let new = update_semantic_bytes(&old, &patch, None).unwrap();
    let (base, sem) = decode_bytes(&new).unwrap();
    assert_eq!(base, fixture("base.png").as_slice(), "update 底图零改动");
    assert_eq!(sem.get("caption").unwrap().get("short").unwrap().as_str().unwrap(), "新标题");
    assert!(sem.get("caption").unwrap().get("tags").unwrap().as_array().unwrap().len() == 2);
    assert_eq!(coords(&sem), vec![0.25, 0.25, 0.75, 0.75], "objects 未被覆盖");
    let ops = sem.get("extensions").unwrap().get("x_image_ops").unwrap().as_array().unwrap();
    assert_eq!(ops[0].get("op").unwrap().as_str().unwrap(), "update");
}

#[test]
fn rebase_rejects_sifv() {
    let sifv = fixture("sample_video.sifv");
    let err = rescale_image_bytes(&sifv, &fixture("base.png"), 64, 64, None);
    assert!(err.is_err(), "图操作必须拒绝 .sifv");
}

#[test]
fn image_ops_chain_is_traceable() {
    let old = sif_core::encode_bytes(&fixture("base.png"), &semantic_with_box()).unwrap();
    let resized = rescale_image_bytes(&old, &fixture("base512.png"), 512, 512, None).unwrap();
    let flipped = flip_image_bytes(&resized, &fixture("base512.png"), "v", None).unwrap();
    let (_, sem) = decode_bytes(&flipped).unwrap();
    let ops = sem.get("extensions").unwrap().get("x_image_ops").unwrap().as_array().unwrap();
    assert_eq!(ops.len(), 2, "多次操作按序追加，不覆盖历史");
    assert_eq!(ops[0].get("op").unwrap().as_str().unwrap(), "rescale");
    assert_eq!(ops[1].get("op").unwrap().as_str().unwrap(), "flip");
    let _ = dumps(&sem);
}
