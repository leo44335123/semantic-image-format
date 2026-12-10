use sif_core::json::{dumps, parse, Value};
use sif_core::{
    attach_frame_index, decode_any_bytes, encode_video_bytes, recognize_video_at,
    recognize_video_bytes, SifMagic,
};
use std::path::PathBuf;

fn demo(name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../demo")
        .join(name)
}

/// 自包含：从已入库的小样本现场构造带帧索引的 .sifv，
/// 避免测试依赖不入库的 46.9 MB 演示成品。
fn sample_sifv() -> Vec<u8> {
    let base = std::fs::read(demo("sample_video.sifv")).unwrap();
    let (video, mut semantic, magic) = decode_any_bytes(&base).unwrap();
    assert_eq!(magic, SifMagic::Video);
    let caption = semantic.get("caption").unwrap().clone();
    assert!(caption.get("short").unwrap().as_str().is_some());
    let sampling = parse(r#"{"mode":"sampled","fps":30.0}"#).unwrap();
    let frames = parse(
        r#"[{"frame_idx":0,"t_s":0.0,"source":"scene_axis_projection","scene_id":"intro"}]"#,
    )
    .unwrap();
    attach_frame_index(&mut semantic, sampling, frames).unwrap();
    encode_video_bytes(video, &semantic).unwrap()
}

#[test]
fn recognize_returns_ai_info_from_trailer_only() {
    let bytes = sample_sifv();
    let result = recognize_video_bytes(&bytes).unwrap();

    assert_eq!(result.get("api").unwrap().as_str(), Some("sif-recognize/1"));
    assert_eq!(result.get("magic").unwrap().as_str(), Some("895349560D0A1A0A"));
    assert_eq!(result.get("frame_decode").unwrap().as_str(), Some("none"));
    assert!(result.get("caption").unwrap().get("short").unwrap().as_str().is_some());
    assert_eq!(result.get("scenes").unwrap().as_array().unwrap().len(), 5);
    assert_eq!(result.get("frames").unwrap().as_array().unwrap().len(), 1);

    let text = dumps(&result);
    parse(&text).unwrap();
}

#[test]
fn recognize_at_returns_matching_scene_from_trailer() {
    let bytes = sample_sifv();
    let result = recognize_video_at(&bytes, 5.0).unwrap();
    assert_eq!(
        result.get("query").unwrap().get("scene").unwrap().get("id").unwrap().as_str(),
        Some("structure")
    );

    let miss = recognize_video_at(&bytes, 999.0).unwrap();
    assert!(miss.get("query").unwrap().get("scene").unwrap().is_null());

    assert!(recognize_video_at(&bytes, -1.0).is_err());
}

#[test]
fn recognize_rejects_legacy_video_and_image() {
    let old = std::fs::read(demo("sample_video.sif")).unwrap();
    assert!(recognize_video_bytes(&old).is_err());

    let image = std::fs::read(demo("sample.sif")).unwrap();
    assert!(recognize_video_bytes(&image).is_err());
}
