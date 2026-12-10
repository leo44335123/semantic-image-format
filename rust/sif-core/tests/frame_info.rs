use sif_core::json::{dumps, parse, Value};
use sif_core::{
    attach_frame_index, decode_any_bytes, encode_video_bytes, recognize_video_bytes,
    recognize_video_frame, SifMagic, TRAILER_OVERHEAD,
};
use std::path::PathBuf;

fn demo(name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../demo")
        .join(name)
}

/// 自包含：用已入库的 sample_video.sifv 现场构造带帧索引的样本，
/// 避免测试依赖 46.9 MB 的演示成品（大文件不入库）。
fn framed_sifv() -> Vec<u8> {
    let base = std::fs::read(demo("sample_video.sifv")).unwrap();
    let (video, mut semantic, _) = decode_any_bytes(&base).unwrap();
    let sampling = parse(
        r#"{"mode":"sampled","interval_s":15.0,"fps":30.0,"total_frames":5400,"frame_idx_source":"t_s * fps"}"#,
    )
    .unwrap();
    let frames = parse(
        r#"[
          {"frame_idx":0,"t_s":0.0,"sha256":"aabb","scene_id":"spring_rain","source":"scene_axis_projection","caption":{"short":"开场"}},
          {"frame_idx":900,"t_s":30.0,"sha256":"ccdd","scene_id":"spring_rain","source":"model_vision_recognition","caption":{"short":"雨季镜头拉远"}},
          {"frame_idx":4500,"t_s":150.0,"sha256":"eeff","scene_id":"summer_day","source":"model_vision_recognition","caption":{"short":"夏季湖畔"}}
        ]"#,
    )
    .unwrap();
    attach_frame_index(&mut semantic, sampling, frames).unwrap();
    encode_video_bytes(video, &semantic).unwrap()
}

#[test]
fn framed_sifv_exposes_frames_and_sampling() {
    let bytes = framed_sifv();
    let result = recognize_video_bytes(&bytes).unwrap();
    let frames = result.get("frames").unwrap().as_array().unwrap();
    assert_eq!(frames.len(), 3);
    let sampling = result.get("frame_sampling").unwrap();
    assert_eq!(sampling.get("mode").unwrap().as_str(), Some("sampled"));
    assert_eq!(sampling.get("fps").unwrap().as_f64(), Some(30.0));
    assert_eq!(sampling.get("total_frames").unwrap().as_f64(), Some(5400.0));
    assert_eq!(result.get("frame_decode").unwrap().as_str(), Some("none"));
}

#[test]
fn recognize_frame_exact_and_nearest() {
    let bytes = framed_sifv();
    let exact = recognize_video_frame(&bytes, Some(900), None).unwrap();
    let q = exact.get("query").unwrap();
    assert_eq!(q.get("match").unwrap().as_str(), Some("exact"));
    assert_eq!(q.get("frame").unwrap().get("frame_idx").unwrap().as_f64(), Some(900.0));
    assert_eq!(q.get("frame").unwrap().get("scene_id").unwrap().as_str(), Some("spring_rain"));

    let nearest = recognize_video_frame(&bytes, Some(905), None).unwrap();
    let q = nearest.get("query").unwrap();
    assert_eq!(q.get("match").unwrap().as_str(), Some("nearest"));
    assert_eq!(q.get("index_delta").unwrap().as_f64(), Some(5.0));
    assert_eq!(q.get("frame").unwrap().get("frame_idx").unwrap().as_f64(), Some(900.0));
}

#[test]
fn recognize_frame_supports_time_query_and_rejects_missing() {
    let bytes = framed_sifv();
    let by_time = recognize_video_frame(&bytes, None, Some(30.0)).unwrap();
    let frame = by_time.get("query").unwrap().get("frame").unwrap();
    assert_eq!(frame.get("frame_idx").unwrap().as_f64(), Some(900.0));

    let old = std::fs::read(demo("sample_video.sifv")).unwrap();
    assert!(recognize_video_frame(&old, Some(0), None).is_err());
    assert!(recognize_video_frame(&bytes, None, None).is_err());
}

#[test]
fn attach_frame_index_roundtrips_without_touching_video_bytes() {
    let base = std::fs::read(demo("sample_video.sifv")).unwrap();
    let (video, mut semantic, magic) = decode_any_bytes(&base).unwrap();
    assert_eq!(magic, SifMagic::Video);

    let sampling = parse(r#"{"mode":"sampled","interval_s":1.0}"#).unwrap();
    let frames = parse(
        r#"[{"frame_idx":0,"t_s":0.0,"source":"test","caption":{"short":"x"}}]"#,
    )
    .unwrap();
    attach_frame_index(&mut semantic, sampling, frames).unwrap();
    let rebuilt = encode_video_bytes(video, &semantic).unwrap();
    assert!(rebuilt.len() > base.len());

    let (video2, sem2, kind2) = decode_any_bytes(&rebuilt).unwrap();
    assert_eq!(kind2, SifMagic::Video);
    assert_eq!(video2, video, "视频主体字节必须零改动");
    let frames_in_sem = sem2
        .get("extensions")
        .unwrap()
        .get("x_video_semantics")
        .unwrap()
        .get("frames")
        .unwrap()
        .as_array()
        .unwrap();
    assert_eq!(frames_in_sem.len(), 1);
    assert_eq!(TRAILER_OVERHEAD, 16);
    parse(&dumps(&sem2)).unwrap();
}

#[test]
fn attach_frame_index_rejects_malformed_frames() {
    let mut semantic = parse(r#"{"schema_version":"1.0.0"}"#).unwrap();
    let sampling = Value::Object(vec![]);
    let bad = parse(r#"[{"t_s":0.0,"source":"x"}]"#).unwrap();
    assert!(attach_frame_index(&mut semantic, sampling, bad).is_err());

    let empty = parse("[]").unwrap();
    assert!(attach_frame_index(&mut semantic, Value::Object(vec![]), empty).is_err());
}
