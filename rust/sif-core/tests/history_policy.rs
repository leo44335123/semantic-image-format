//! 图操作历史策略自包含测试：Last（默认）/Full/None + 当前画面同步信息。
//! 不依赖任何大文件，用 demo 里已入库的小样本现场构造。

use sif_core::json::parse;
use sif_core::{
    decode_bytes, encode_bytes, rescale_image_bytes_with_history,
    update_semantic_bytes_with_history, HistoryPolicy,
};
use std::path::PathBuf;

fn fixture(name: &str) -> Vec<u8> {
    std::fs::read(
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../demo")
            .join(name),
    )
    .unwrap()
}

fn sample_sif() -> Vec<u8> {
    // 用真实 small.sif 底图 + 合法语义现场构造，确保自包含且 schema 合法
    let base = fixture("base.png");
    let sem_text = std::fs::read_to_string(
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../demo/semantic.json"),
    )
    .unwrap();
    let sem = parse(&sem_text).unwrap();
    encode_bytes(&base, &sem).unwrap()
}

fn ops_count(sif: &[u8]) -> usize {
    let (_, sem) = decode_bytes(sif).unwrap();
    sem.get("extensions")
        .and_then(|e| e.get("x_image_ops"))
        .and_then(|v| v.as_array())
        .map(|a| a.len())
        .unwrap_or(0)
}

#[test]
fn policy_last_keeps_single_record_with_sync_info() {
    let mut cur = sample_sif();
    let big = fixture("base512.png");
    for _ in 0..30 {
        cur = rescale_image_bytes_with_history(
            &cur, &big, 512, 512, None, HistoryPolicy::Last,
        )
        .unwrap();
    }
    assert_eq!(ops_count(&cur), 1, "last 策略下 30 次操作后仍只有 1 条记录");

    let (base, sem) = decode_bytes(&cur).unwrap();
    assert_eq!(base, big.as_slice(), "底图必须是最后一次的新字节");
    let ops = sem
        .get("extensions")
        .unwrap()
        .get("x_image_ops")
        .unwrap()
        .as_array()
        .unwrap();
    let rec = &ops[0];
    let sync = rec.get("synced_image_ref").unwrap();
    let ir = sem.get("image_ref").unwrap();
    assert_eq!(sync.get("sha256").unwrap().as_str(), ir.get("sha256").unwrap().as_str());
    assert_eq!(sync.get("width").unwrap().as_i64(), ir.get("width").unwrap().as_i64());
    assert_eq!(sync.get("height").unwrap().as_i64(), ir.get("height").unwrap().as_i64());
    assert_eq!(rec.get("op").unwrap().as_str(), Some("rescale"));
}

#[test]
fn policy_full_accumulates_all_records() {
    let mut cur = sample_sif();
    let big = fixture("base512.png");
    for _ in 0..3 {
        cur = rescale_image_bytes_with_history(
            &cur, &big, 512, 512, None, HistoryPolicy::Full,
        )
        .unwrap();
    }
    assert_eq!(ops_count(&cur), 3, "full 策略按序累积，不覆盖");
}

#[test]
fn policy_none_removes_history_field() {
    let big = fixture("base512.png");
    let cur = rescale_image_bytes_with_history(
        &sample_sif(), &big, 512, 512, None, HistoryPolicy::None,
    )
    .unwrap();
    let (_, sem) = decode_bytes(&cur).unwrap();
    let has = sem.get("extensions")
        .and_then(|e| e.get("x_image_ops"))
        .is_some();
    assert!(!has, "none 策略下不得存在 x_image_ops 字段");
}

#[test]
fn policy_parse_accepts_aliases_and_rejects_unknown() {
    assert_eq!(HistoryPolicy::parse("last").unwrap(), HistoryPolicy::Last);
    assert!(HistoryPolicy::parse("full").is_ok());
    assert!(HistoryPolicy::parse("none").is_ok());
    assert!(HistoryPolicy::parse("bogus").is_err());
}

#[test]
fn update_last_keeps_sync_with_unchanged_base() {
    let base = fixture("base.png");
    let cur = sample_sif();
    let patch = parse(r#"{"caption":{"short":"新标题","detailed":"d","tags":[],"confidence":0.9}}"#).unwrap();
    let out = update_semantic_bytes_with_history(&cur, &patch, None, HistoryPolicy::Last).unwrap();
    let (out_base, sem) = decode_bytes(&out).unwrap();
    assert_eq!(base, out_base, "update 底图零改动");
    assert_eq!(ops_count(&out), 1);
    let ops = sem
        .get("extensions")
        .unwrap()
        .get("x_image_ops")
        .unwrap()
        .as_array()
        .unwrap();
    let sync = ops[0].get("synced_image_ref").unwrap();
    let ir = sem.get("image_ref").unwrap();
    assert_eq!(sync.get("sha256").unwrap().as_str(), ir.get("sha256").unwrap().as_str());
}
