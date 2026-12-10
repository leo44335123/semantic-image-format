use sif_core::{
    decode_any_bytes, decode_bytes, decode_video_bytes, encode_bytes, encode_video_bytes, SifError,
    SifMagic, MAGIC, MAGIC_LEN, VIDEO_MAGIC,
};

fn demo(name: &str) -> std::path::PathBuf {
    std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../demo")
        .join(name)
}

#[test]
fn python_samples_roundtrip_byte_exact() {
    for name in ["sample.sif", "sample_video.sif", "sample_ai.sif", "sample_mech.sif"] {
        let path = demo(name);
        let bytes = std::fs::read(&path).expect("read sample");
        let (image, semantic) = decode_bytes(&bytes).expect("decode sample");
        let rebuilt = encode_bytes(image, &semantic).expect("re-encode sample");
        assert_eq!(rebuilt, bytes, "{name} should roundtrip byte-exact");
    }
}

#[test]
fn error_taxonomy_matches_python() {
    let bytes = std::fs::read(demo("sample.sif")).expect("read sample");
    let plain = b"not a sif file at all";
    assert!(matches!(decode_bytes(plain), Err(SifError::NotSif(_))));

    let mut corrupt = bytes.clone();
    let last = corrupt.len() - 1;
    corrupt[last] ^= 0x01;
    assert!(matches!(decode_bytes(&corrupt), Err(SifError::Corrupt(_))));

    let truncated = &bytes[..bytes.len() - 3];
    assert!(matches!(decode_bytes(truncated), Err(SifError::Corrupt(_))));
}

#[test]
fn video_payload_is_untouched() {
    let bytes = std::fs::read(demo("sample_video.sif")).expect("read video sif");
    let (video, semantic) = decode_bytes(&bytes).expect("decode video sif");
    assert_eq!(&video[4..8], b"ftyp");
    assert!(semantic.get("extensions").is_some());
}

// ===== SIFv 新增用例（仅追加，上面的既有断言一个字节未改） =====

#[test]
fn magic_constants_are_exact() {
    assert_eq!(MAGIC, b"\x89SIF\r\n\x1a\n");
    assert_eq!(VIDEO_MAGIC, b"\x89SIV\r\n\x1a\n");
    assert_eq!(MAGIC.len(), MAGIC_LEN);
    assert_eq!(VIDEO_MAGIC.len(), MAGIC_LEN);
}

#[test]
fn sifv_sample_is_video_magic_and_roundtrips() {
    let path = demo("sample_video.sifv");
    let bytes = std::fs::read(&path).expect("read sample_video.sifv");
    let (video, semantic, kind) = decode_any_bytes(&bytes).expect("decode any");
    assert_eq!(kind, SifMagic::Video);
    assert_eq!(&video[4..8], b"ftyp");
    assert!(semantic.get("extensions").unwrap().get("x_video_semantics").is_some());
    let rebuilt = encode_video_bytes(video, &semantic).expect("encode video");
    assert_eq!(rebuilt, bytes, "sifv should roundtrip byte-exact");
}

#[test]
fn sifv_differs_from_legacy_sif_only_by_magic() {
    let old = std::fs::read(demo("sample_video.sif")).expect("read legacy");
    let new = std::fs::read(demo("sample_video.sifv")).expect("read sifv");
    assert_eq!(old.len(), new.len());
    let (magic_at, old_kind) = sif_core::magic_offset(&old).expect("legacy magic offset");
    assert_eq!(old_kind, SifMagic::Image);
    assert_eq!(&old[magic_at..magic_at + MAGIC_LEN], MAGIC);
    assert_eq!(&new[magic_at..magic_at + MAGIC_LEN], VIDEO_MAGIC);
    let mut expected = old.clone();
    for (i, (a, b)) in MAGIC.iter().zip(VIDEO_MAGIC.iter()).enumerate() {
        if a != b {
            expected[magic_at + i] = *b;
        }
    }
    assert_eq!(expected, new, "only the magic byte may differ");
}

#[test]
fn sif_only_decoder_rejects_siv_magic() {
    let bytes = std::fs::read(demo("sample_video.sifv")).expect("read sifv");
    assert!(matches!(decode_bytes(&bytes), Err(SifError::NotSif(_))));
    assert!(decode_video_bytes(&bytes).is_ok());
}

#[test]
fn image_samples_still_decode_as_image() {
    for name in ["sample.sif", "sample_ai.sif", "sample_mech.sif"] {
        let bytes = std::fs::read(demo(name)).expect("read image sample");
        let (_, _, kind) = decode_any_bytes(&bytes).expect("decode any");
        assert_eq!(kind, SifMagic::Image, "{name} must stay SIF image");
        assert!(decode_bytes(&bytes).is_ok(), "{name} must still decode via SIF path");
        assert!(decode_video_bytes(&bytes).is_err(), "{name} must be rejected by video decoder");
    }
}

#[test]
fn siv_requires_video_semantics_extension() {
    let semantic = sif_core::json::parse(
        r#"{"schema_version":"1.0.0","provenance":{"pipeline_name":"t","pipeline_version":"1","recognition_time":"2026-12-10T00:00:00+08:00","models":[{"name":"t","version":"1","task":"caption","confidence_threshold":0.0}]},"image_ref":{"width":1,"height":1},"caption":{"short":"t","confidence":0.0}}"#,
    )
    .expect("parse minimal semantic");
    let encoded = encode_video_bytes(b"fake-video-bytes", &semantic).expect("encode video");
    assert!(matches!(decode_any_bytes(&encoded), Err(SifError::Schema(_))));
    assert!(decode_bytes(&encoded).is_err());
}

// ===== P1 返工追加用例（既有断言一字未改） =====

#[test]
fn sif2video_rejects_pure_image_sif() {
    // 纯图片 .sif 必须被视频语义校验拒绝；图片 decode 本身仍正常。
    let bytes = std::fs::read(demo("sample.sif")).expect("read sample.sif");
    let (base, semantic) = decode_bytes(&bytes).expect("image decode unchanged");
    assert_eq!(&base[1..4], b"PNG");
    assert!(!sif_core::has_video_semantics(&semantic));
    assert!(sif_core::require_video_semantic(&semantic).is_err());
    assert!(decode_video_bytes(&bytes).is_err(), "sif2video path must reject pure image");
}

#[test]
fn sif2video_legacy_video_still_works() {
    // 旧 SIF magic 的视频继续工作，且与 .sifv 提取的视频字节逐字节相同。
    let legacy_bytes = std::fs::read(demo("sample_video.sif")).expect("read legacy video sif");
    let (legacy_video, legacy_semantic) = decode_bytes(&legacy_bytes).expect("decode legacy");
    assert!(sif_core::require_video_semantic(&legacy_semantic).is_ok());
    let (via_sif, _, _) = decode_video_bytes(&legacy_bytes).expect("sif2video legacy");

    let sifv_bytes = std::fs::read(demo("sample_video.sifv")).expect("read sample_video.sifv");
    let (via_sifv, _, _) = decode_video_bytes(&sifv_bytes).expect("sifv2video");
    assert_eq!(via_sif, via_sifv, "legacy .sif and .sifv must yield byte-identical video");
    assert_eq!(via_sif, legacy_video);
}
