use sif_core::{decode_bytes, encode_bytes, SifError};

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
