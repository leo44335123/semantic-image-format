//! SIF v1 core library — zero dependencies.
//!
//! Byte layout is identical to `src/sif_core.py`:
//! `image_bytes + MAGIC(8) + payload_len(4, BE) + UTF-8 JSON + CRC32(4, BE)`.

pub mod json;

use json::Value;
use std::fmt;
use std::sync::OnceLock;

pub const MAGIC: &[u8; 8] = b"\x89SIF\r\n\x1a\n";
/// SIFv 视频专用 magic：SIV = Semantic Image Video。与 MAGIC 等长，trailer 布局完全复用。
pub const VIDEO_MAGIC: &[u8; 8] = b"\x89SIV\r\n\x1a\n";
pub const MAGIC_LEN: usize = 8;
pub const LEN_FIELD_LEN: usize = 4;
pub const CRC_FIELD_LEN: usize = 4;
pub const HEADER_OVERHEAD: usize = MAGIC_LEN + LEN_FIELD_LEN;
pub const TRAILER_OVERHEAD: usize = HEADER_OVERHEAD + CRC_FIELD_LEN;
pub const SCHEMA_VERSION_SUPPORTED: &str = "1.0.0";
pub const REQUIRED_TOP_LEVEL: [&str; 4] = ["schema_version", "provenance", "image_ref", "caption"];
pub const VALID_MODEL_TASKS: [&str; 10] = [
    "caption", "detection", "ocr", "face", "person", "segmentation", "depth", "style",
    "relation", "classification",
];

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum SifError {
    NotSif(String),
    Corrupt(String),
    Schema(String),
}

impl fmt::Display for SifError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            SifError::NotSif(detail) => write!(f, "非合法 .sif：{detail}"),
            SifError::Corrupt(detail) => write!(f, "SIF 已损坏：{detail}"),
            SifError::Schema(detail) => write!(f, "语义 schema 不合规：{detail}"),
        }
    }
}

impl std::error::Error for SifError {}

/// trailer magic 的种类：图片 SIF / 视频 SIFv（SIV）。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SifMagic {
    Image,
    Video,
}

impl SifMagic {
    pub fn bytes(self) -> &'static [u8; 8] {
        match self {
            SifMagic::Image => MAGIC,
            SifMagic::Video => VIDEO_MAGIC,
        }
    }

    /// 大写十六进制，便于 CLI / 验收比对。
    pub fn hex(self) -> &'static str {
        match self {
            SifMagic::Image => "895349460D0A1A0A",
            SifMagic::Video => "895349560D0A1A0A",
        }
    }

    pub fn label(self) -> &'static str {
        match self {
            SifMagic::Image => "SIF 图片",
            SifMagic::Video => "SIV 视频 (.sifv)",
        }
    }

    pub fn extension(self) -> &'static str {
        match self {
            SifMagic::Image => ".sif",
            SifMagic::Video => ".sifv",
        }
    }
}

impl fmt::Display for SifMagic {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{} / {}", self.hex(), self.label())
    }
}

// ---------------- CRC32 (IEEE, same as zlib.crc32) ----------------

/// Slicing-by-8 CRC32 table (reflected IEEE polynomial 0xEDB88320).
fn crc_table8() -> &'static [[u32; 256]; 8] {
    static TABLE: OnceLock<[[u32; 256]; 8]> = OnceLock::new();
    TABLE.get_or_init(|| {
        let mut table = [[0u32; 256]; 8];
        for (i, slot) in table[0].iter_mut().enumerate() {
            let mut value = i as u32;
            for _ in 0..8 {
                value = if value & 1 != 0 {
                    0xEDB8_8320 ^ (value >> 1)
                } else {
                    value >> 1
                };
            }
            *slot = value;
        }
        for n in 1..8 {
            for i in 0..256 {
                table[n][i] = (table[n - 1][i] >> 8) ^ table[0][(table[n - 1][i] & 0xFF) as usize];
            }
        }
        table
    })
}

pub fn crc32(data: &[u8]) -> u32 {
    let table = crc_table8();
    let mut crc = 0xFFFF_FFFFu32;
    let mut chunks = data.chunks_exact(8);
    for chunk in &mut chunks {
        crc ^= u32::from_le_bytes([chunk[0], chunk[1], chunk[2], chunk[3]]);
        crc = table[7][(crc & 0xFF) as usize]
            ^ table[6][((crc >> 8) & 0xFF) as usize]
            ^ table[5][((crc >> 16) & 0xFF) as usize]
            ^ table[4][((crc >> 24) & 0xFF) as usize]
            ^ table[3][chunk[4] as usize]
            ^ table[2][chunk[5] as usize]
            ^ table[1][chunk[6] as usize]
            ^ table[0][chunk[7] as usize];
    }
    for &byte in chunks.remainder() {
        crc = table[0][((crc ^ byte as u32) & 0xFF) as usize] ^ (crc >> 8);
    }
    !crc
}

// ---------------- Schema validation ----------------

fn is_number(value: &Value) -> bool {
    matches!(value, Value::Number(_)) && value.as_f64().is_some()
}

fn is_confidence(value: Option<&Value>) -> bool {
    match value {
        Some(v) => is_number(v) && (0.0..=1.0).contains(&v.as_f64().unwrap()),
        None => false,
    }
}

fn is_nonempty_str(value: Option<&Value>) -> bool {
    value.and_then(Value::as_str).map_or(false, |s| !s.trim().is_empty())
}

fn is_semver(value: &str) -> bool {
    let parts: Vec<&str> = value.split('.').collect();
    parts.len() == 3
        && parts
            .iter()
            .all(|p| !p.is_empty() && p.bytes().all(|b| b.is_ascii_digit()))
}

fn is_sha256(value: &str) -> bool {
    value.len() == 64 && value.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

fn is_hex_color(value: &str) -> bool {
    value.len() == 7
        && value.starts_with('#')
        && value[1..]
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'A'..=b'F').contains(&b))
}

fn validate_bbox(value: Option<&Value>, path: &str, errors: &mut Vec<String>) {
    let Some(bbox) = value else {
        errors.push(format!("{path} 必须是 object"));
        return;
    };
    if bbox.as_object().is_none() {
        errors.push(format!("{path} 必须是 object"));
        return;
    }
    let coords = bbox.get("coords_norm").and_then(Value::as_array);
    match coords {
        Some(arr) if arr.len() == 4 && arr.iter().all(is_number) => {
            let nums: Vec<f64> = arr.iter().map(|v| v.as_f64().unwrap()).collect();
            if nums.iter().any(|v| !(0.0..=1.0).contains(v)) {
                errors.push(format!("{path}.coords_norm 越界（必须 0.0~1.0）"));
            }
            if !(nums[0] <= nums[2] && nums[1] <= nums[3]) {
                errors.push(format!(
                    "{path}.coords_norm 顺序非法（需 x_min<=x_max 且 y_min<=y_max）"
                ));
            }
        }
        _ => errors.push(format!(
            "{path}.coords_norm 必须是 4 个数字的数组 [x_min,y_min,x_max,y_max]"
        )),
    }
    if let Some(format) = bbox.get("format") {
        if !format.is_null() && format.as_str() != Some("xyxy") {
            errors.push(format!("{path}.format 必须为 xyxy"));
        }
    }
}

fn validate_provenance(value: &Value, errors: &mut Vec<String>) {
    if value.as_object().is_none() {
        errors.push("provenance 必须是 object".to_string());
        return;
    }
    for key in ["pipeline_name", "pipeline_version", "recognition_time"] {
        if !is_nonempty_str(value.get(key)) {
            errors.push(format!("provenance.{key} 必须是非空字符串"));
        }
    }
    if let Some(time) = value.get("recognition_time").and_then(Value::as_str) {
        if !time.contains('T') {
            errors.push("provenance.recognition_time 必须是 ISO8601 带时区字符串".to_string());
        }
    }
    match value.get("models") {
        Some(Value::Array(models)) if !models.is_empty() => {
            for (index, model) in models.iter().enumerate() {
                let path = format!("provenance.models[{index}]");
                if model.as_object().is_none() {
                    errors.push(format!("{path} 必须是 object"));
                    continue;
                }
                for key in ["name", "version", "task"] {
                    if !is_nonempty_str(model.get(key)) {
                        errors.push(format!("{path}.{key} 必须是非空字符串"));
                    }
                }
                if let Some(task) = model.get("task").and_then(Value::as_str) {
                    if !VALID_MODEL_TASKS.contains(&task) {
                        errors.push(format!("{path}.task 不是合法枚举值: {task}"));
                    }
                }
                if !is_confidence(model.get("confidence_threshold")) {
                    errors.push(format!("{path}.confidence_threshold 必须是 0.0~1.0"));
                }
            }
        }
        _ => errors.push("provenance.models 必须是非空 array".to_string()),
    }
    if let Some(global) = value.get("global_confidence_threshold") {
        if !is_confidence(Some(global)) {
            errors.push("provenance.global_confidence_threshold 必须是 0.0~1.0".to_string());
        }
    }
}

fn validate_image_ref(value: &Value, errors: &mut Vec<String>) {
    if value.as_object().is_none() {
        errors.push("image_ref 必须是 object".to_string());
        return;
    }
    for key in ["width", "height"] {
        if value.get(key).and_then(Value::as_i64).unwrap_or(0) <= 0 {
            errors.push(format!("image_ref.{key} 必须是正整数"));
        }
    }
    if let Some(sha) = value.get("sha256") {
        if !sha.is_null() {
            match sha.as_str() {
                Some(s) if is_sha256(s) => {}
                _ => errors.push("image_ref.sha256 必须是 64 位小写十六进制".to_string()),
            }
        }
    }
}

fn validate_caption(value: &Value, errors: &mut Vec<String>) {
    if value.as_object().is_none() {
        errors.push("caption 必须是 object".to_string());
        return;
    }
    if !is_nonempty_str(value.get("short")) {
        errors.push("caption.short 必须是非空字符串".to_string());
    }
    if !is_confidence(value.get("confidence")) {
        errors.push("caption.confidence 必须是 0.0~1.0".to_string());
    }
    if let Some(detailed) = value.get("detailed") {
        if !detailed.is_null() && detailed.as_str().is_none() {
            errors.push("caption.detailed 必须是字符串".to_string());
        }
    }
    if let Some(tags) = value.get("tags") {
        if !tags.is_null() {
            match tags.as_array() {
                Some(arr) if arr.iter().all(|v| v.as_str().is_some()) => {}
                _ => errors.push("caption.tags 必须是字符串数组".to_string()),
            }
        }
    }
}

/// Return human-readable errors; empty means schema-valid.
pub fn validate_semantic(semantic: &Value) -> Vec<String> {
    let mut errors = Vec::new();
    if semantic.as_object().is_none() {
        return vec!["语义层顶层必须是 JSON object".to_string()];
    }
    for key in REQUIRED_TOP_LEVEL {
        if semantic.get(key).is_none() || semantic.get(key).unwrap().is_null() {
            errors.push(format!("缺少必填顶层字段: {key}"));
        }
    }
    if let Some(version) = semantic.get("schema_version") {
        match version.as_str() {
            Some(v) if is_semver(v) => {
                if v.split('.').next() != SCHEMA_VERSION_SUPPORTED.split('.').next() {
                    errors.push(format!("schema_version 主版本不受支持: {v}"));
                }
            }
            _ => errors.push("schema_version 必须是 MAJOR.MINOR.PATCH 字符串，如 1.0.0".to_string()),
        }
    }
    if let Some(v) = semantic.get("provenance") {
        validate_provenance(v, &mut errors);
    }
    if let Some(v) = semantic.get("image_ref") {
        validate_image_ref(v, &mut errors);
    }
    if let Some(v) = semantic.get("caption") {
        validate_caption(v, &mut errors);
    }
    if let Some(objects) = semantic.get("objects") {
        match objects.as_array() {
            Some(items) => {
                for (index, obj) in items.iter().enumerate() {
                    let path = format!("objects[{index}]");
                    if obj.as_object().is_none() {
                        errors.push(format!("{path} 必须是 object"));
                        continue;
                    }
                    if !is_nonempty_str(obj.get("category")) {
                        errors.push(format!("{path}.category 必须是非空字符串"));
                    }
                    if !is_confidence(obj.get("confidence")) {
                        errors.push(format!("{path}.confidence 必须是 0.0~1.0"));
                    }
                    validate_bbox(obj.get("bbox_2d"), &format!("{path}.bbox_2d"), &mut errors);
                }
            }
            None => errors.push("objects 必须是 array".to_string()),
        }
    }
    if let Some(ocr) = semantic.get("ocr") {
        if ocr.as_object().is_none() {
            errors.push("ocr 必须是 object".to_string());
        } else {
            match ocr.get("texts").and_then(Value::as_array) {
                Some(texts) if !texts.is_empty() => {
                    for (index, text) in texts.iter().enumerate() {
                        let path = format!("ocr.texts[{index}]");
                        if text.as_object().is_none() {
                            errors.push(format!("{path} 必须是 object"));
                            continue;
                        }
                        if !is_nonempty_str(text.get("content")) {
                            errors.push(format!("{path}.content 必须是非空字符串"));
                        }
                        if !is_nonempty_str(text.get("language")) {
                            errors.push(format!("{path}.language 必须是 BCP-47 字符串"));
                        }
                        if !is_confidence(text.get("confidence")) {
                            errors.push(format!("{path}.confidence 必须是 0.0~1.0"));
                        }
                        validate_bbox(text.get("bbox_2d"), &format!("{path}.bbox_2d"), &mut errors);
                    }
                }
                _ => errors.push("ocr.texts 必须是非空 array".to_string()),
            }
        }
    }
    for group in ["persons", "faces"] {
        if let Some(items) = semantic.get(group) {
            match items.as_array() {
                Some(arr) => {
                    for (index, item) in arr.iter().enumerate() {
                        let path = format!("{group}[{index}]");
                        if item.as_object().is_none() {
                            errors.push(format!("{path} 必须是 object"));
                            continue;
                        }
                        if !is_confidence(item.get("confidence")) {
                            errors.push(format!("{path}.confidence 必须是 0.0~1.0"));
                        }
                        validate_bbox(item.get("bbox_2d"), &format!("{path}.bbox_2d"), &mut errors);
                    }
                }
                None => errors.push(format!("{group} 必须是 array")),
            }
        }
    }
    if let Some(style) = semantic.get("visual_style") {
        if style.as_object().is_none() {
            errors.push("visual_style 必须是 object".to_string());
        } else if let Some(colors) = style.get("dominant_colors") {
            match colors.as_array() {
                Some(arr) => {
                    for (index, color) in arr.iter().enumerate() {
                        let path = format!("visual_style.dominant_colors[{index}]");
                        if color.as_object().is_none() {
                            errors.push(format!("{path} 必须是 object"));
                            continue;
                        }
                        match color.get("hex").and_then(Value::as_str) {
                            Some(h) if is_hex_color(h) => {}
                            _ => errors.push(format!("{path}.hex 必须是 #RRGGBB 大写十六进制")),
                        }
                        if !is_confidence(color.get("proportion")) {
                            errors.push(format!("{path}.proportion 必须是 0.0~1.0"));
                        }
                    }
                }
                None => errors.push("visual_style.dominant_colors 必须是 array".to_string()),
            }
        }
    }
    errors
}

// ---------------- Codec ----------------

pub fn encode_bytes(image_bytes: &[u8], semantic: &Value) -> Result<Vec<u8>, SifError> {
    let errors = validate_semantic(semantic);
    if !errors.is_empty() {
        return Err(SifError::Schema(errors.join("；")));
    }
    let payload = json::dumps(semantic);
    let payload = payload.as_bytes();
    if payload.len() > u32::MAX as usize {
        return Err(SifError::Corrupt("payload_len 超过 4 字节上限".to_string()));
    }
    let checksum = crc32(payload);
    let mut out = Vec::with_capacity(image_bytes.len() + TRAILER_OVERHEAD + payload.len());
    out.extend_from_slice(image_bytes);
    out.extend_from_slice(MAGIC);
    out.extend_from_slice(&(payload.len() as u32).to_be_bytes());
    out.extend_from_slice(payload);
    out.extend_from_slice(&checksum.to_be_bytes());
    Ok(out)
}

pub fn encode_json(image_bytes: &[u8], semantic_json: &str) -> Result<Vec<u8>, SifError> {
    let semantic = json::parse(semantic_json).map_err(SifError::Schema)?;
    encode_bytes(image_bytes, &semantic)
}

/// 视频专用编码：trailer 布局与 encode_bytes 完全一致，仅 magic 写 VIDEO_MAGIC。
/// 视频字节与语义 JSON 均原样保留，不二次转码、不改 schema。
pub fn encode_video_bytes(video_bytes: &[u8], semantic: &Value) -> Result<Vec<u8>, SifError> {
    let errors = validate_semantic(semantic);
    if !errors.is_empty() {
        return Err(SifError::Schema(errors.join("；")));
    }
    let payload = json::dumps(semantic);
    let payload = payload.as_bytes();
    if payload.len() > u32::MAX as usize {
        return Err(SifError::Corrupt("payload_len 超过 4 字节上限".to_string()));
    }
    let checksum = crc32(payload);
    let mut out = Vec::with_capacity(video_bytes.len() + TRAILER_OVERHEAD + payload.len());
    out.extend_from_slice(video_bytes);
    out.extend_from_slice(VIDEO_MAGIC);
    out.extend_from_slice(&(payload.len() as u32).to_be_bytes());
    out.extend_from_slice(payload);
    out.extend_from_slice(&checksum.to_be_bytes());
    Ok(out)
}

pub fn encode_video_json(video_bytes: &[u8], semantic_json: &str) -> Result<Vec<u8>, SifError> {
    let semantic = json::parse(semantic_json).map_err(SifError::Schema)?;
    encode_video_bytes(video_bytes, &semantic)
}

fn find_magic(data: &[u8]) -> Option<usize> {
    if data.len() < TRAILER_OVERHEAD {
        return None;
    }
    for at in (0..=data.len() - MAGIC_LEN).rev() {
        if &data[at..at + MAGIC_LEN] == MAGIC {
            return Some(at);
        }
    }
    None
}

/// 从尾部查找指定 magic 的最后一次出现位置（与 find_magic 同语义）。
fn find_magic_with(data: &[u8], magic: &[u8; 8]) -> Option<usize> {
    if data.len() < TRAILER_OVERHEAD {
        return None;
    }
    for at in (0..=data.len() - MAGIC_LEN).rev() {
        if &data[at..at + MAGIC_LEN] == magic {
            return Some(at);
        }
    }
    None
}

/// 同时找 SIF 与 SIV，取位置更靠后者（max index）作为真正 trailer。
fn find_any_magic(data: &[u8]) -> Option<(usize, SifMagic)> {
    let image_at = find_magic_with(data, MAGIC);
    let video_at = find_magic_with(data, VIDEO_MAGIC);
    match (image_at, video_at) {
        (Some(a), Some(b)) => {
            if a >= b {
                Some((a, SifMagic::Image))
            } else {
                Some((b, SifMagic::Video))
            }
        }
        (Some(a), None) => Some((a, SifMagic::Image)),
        (None, Some(b)) => Some((b, SifMagic::Video)),
        (None, None) => None,
    }
}

/// 返回 trailer magic 的起始偏移与种类；payload 长度可变，不能用固定尾偏移推算。
pub fn magic_offset(data: &[u8]) -> Option<(usize, SifMagic)> {
    find_any_magic(data)
}

/// 视频语义扩展键：新维度一律挂 extensions.x_*，核心校验零改动。
pub fn has_video_semantics(semantic: &Value) -> bool {
    semantic
        .get("extensions")
        .and_then(|e| e.get("x_video_semantics"))
        .map_or(false, |v| !v.is_null())
}

/// 所有视频解码入口共用的唯一语义校验：缺 extensions.x_video_semantics 即拒绝。
/// sif2video / sifv2video / decode_any_bytes(SIV) 全部调用此函数，禁止分叉出第二份判断。
pub fn require_video_semantic(semantic: &Value) -> Result<(), SifError> {
    if has_video_semantics(semantic) {
        Ok(())
    } else {
        Err(SifError::Schema(
            "视频解码要求 extensions.x_video_semantics 语义扩展（当前文件不是视频 SIF/SIFv）"
                .to_string(),
        ))
    }
}

/// Zero-copy decode: the returned image/video slice borrows from `sif_bytes`.
pub fn decode_bytes<'a>(sif_bytes: &'a [u8]) -> Result<(&'a [u8], Value), SifError> {
    let magic_at = find_magic(sif_bytes)
        .ok_or_else(|| SifError::NotSif("未找到 trailer magic（需在文件尾追加 SIF v1 trailer）".to_string()))?;
    let trailer = &sif_bytes[magic_at..];
    if trailer.len() < TRAILER_OVERHEAD {
        return Err(SifError::Corrupt(format!(
            "trailer 长度 {} 小于固定开销 {TRAILER_OVERHEAD} 字节",
            trailer.len()
        )));
    }
    let payload_len = u32::from_be_bytes(trailer[MAGIC_LEN..HEADER_OVERHEAD].try_into().unwrap()) as usize;
    let expected_len = TRAILER_OVERHEAD + payload_len;
    if trailer.len() != expected_len {
        return Err(SifError::Corrupt(format!(
            "payload_len={payload_len} 与 trailer 实际长度 {} 不符（应为 {expected_len}）",
            trailer.len()
        )));
    }
    let payload = &trailer[HEADER_OVERHEAD..HEADER_OVERHEAD + payload_len];
    let stored_crc =
        u32::from_be_bytes(trailer[HEADER_OVERHEAD + payload_len..expected_len].try_into().unwrap());
    let computed_crc = crc32(payload);
    if stored_crc != computed_crc {
        return Err(SifError::Corrupt(format!(
            "CRC32 不匹配（文件 {stored_crc:08x} / 计算 {computed_crc:08x}）"
        )));
    }
    let text = std::str::from_utf8(payload)
        .map_err(|e| SifError::Schema(format!("JSON UTF-8 解析失败：{e}")))?;
    let semantic = json::parse(text).map_err(SifError::Schema)?;
    if semantic.as_object().is_none() {
        return Err(SifError::Schema("语义层顶层必须是 JSON object".to_string()));
    }
    let errors = validate_semantic(&semantic);
    if !errors.is_empty() {
        return Err(SifError::Schema(errors.join("；")));
    }
    Ok((&sif_bytes[..magic_at], semantic))
}

/// Owned variant matching Python `decode_bytes`; copies the image/video bytes.
pub fn decode_bytes_owned(sif_bytes: &[u8]) -> Result<(Vec<u8>, Value), SifError> {
    let (image, semantic) = decode_bytes(sif_bytes)?;
    Ok((image.to_vec(), semantic))
}

/// 双 magic 解码：SIF 图片与 SIV 视频都认，返回实际 magic 种类。
/// trailer 布局完全相同，只有 magic 字节不同；SIV 必须带 x_video_semantics 扩展。
pub fn decode_any_bytes<'a>(sif_bytes: &'a [u8]) -> Result<(&'a [u8], Value, SifMagic), SifError> {
    let (magic_at, kind) = find_any_magic(sif_bytes).ok_or_else(|| {
        SifError::NotSif(
            "未找到 trailer magic（支持 SIF 图片 895349460D0A1A0A 与 SIV 视频 895349560D0A1A0A）"
                .to_string(),
        )
    })?;
    let trailer = &sif_bytes[magic_at..];
    if trailer.len() < TRAILER_OVERHEAD {
        return Err(SifError::Corrupt(format!(
            "trailer 长度 {} 小于固定开销 {TRAILER_OVERHEAD} 字节",
            trailer.len()
        )));
    }
    if &trailer[..MAGIC_LEN] != kind.bytes() {
        return Err(SifError::Corrupt("trailer magic 与识别结果不一致".to_string()));
    }
    let payload_len =
        u32::from_be_bytes(trailer[MAGIC_LEN..HEADER_OVERHEAD].try_into().unwrap()) as usize;
    let expected_len = TRAILER_OVERHEAD + payload_len;
    if trailer.len() != expected_len {
        return Err(SifError::Corrupt(format!(
            "payload_len={payload_len} 与 trailer 实际长度 {} 不符（应为 {expected_len}）",
            trailer.len()
        )));
    }
    let payload = &trailer[HEADER_OVERHEAD..HEADER_OVERHEAD + payload_len];
    let stored_crc =
        u32::from_be_bytes(trailer[HEADER_OVERHEAD + payload_len..expected_len].try_into().unwrap());
    let computed_crc = crc32(payload);
    if stored_crc != computed_crc {
        return Err(SifError::Corrupt(format!(
            "CRC32 不匹配（文件 {stored_crc:08x} / 计算 {computed_crc:08x}）"
        )));
    }
    let text = std::str::from_utf8(payload)
        .map_err(|e| SifError::Schema(format!("JSON UTF-8 解析失败：{e}")))?;
    let semantic = json::parse(text).map_err(SifError::Schema)?;
    if semantic.as_object().is_none() {
        return Err(SifError::Schema("语义层顶层必须是 JSON object".to_string()));
    }
    let errors = validate_semantic(&semantic);
    if !errors.is_empty() {
        return Err(SifError::Schema(errors.join("；")));
    }
    if kind == SifMagic::Video {
        require_video_semantic(&semantic)?;
    }
    Ok((&sif_bytes[..magic_at], semantic, kind))
}

/// 视频解码入口：走双 magic 解码，并强制校验视频语义扩展存在（类型保护）。
pub fn decode_video_bytes<'a>(
    sif_bytes: &'a [u8],
) -> Result<(&'a [u8], Value, SifMagic), SifError> {
    let (video, semantic, kind) = decode_any_bytes(sif_bytes)?;
    require_video_semantic(&semantic)?;
    Ok((video, semantic, kind))
}

#[derive(Debug, Clone)]
pub struct SifInfo {
    pub total_len: usize,
    pub image_len: usize,
    pub payload_len: usize,
    pub stored_crc: u32,
    pub computed_crc: u32,
    pub schema_version: String,
    pub caption_short: String,
    /// trailer magic 种类：图片 SIF / 视频 SIV(.sifv)。
    pub magic: SifMagic,
}

pub fn inspect_bytes(sif_bytes: &[u8]) -> Result<SifInfo, SifError> {
    let (image, semantic, magic) = decode_any_bytes(sif_bytes)?;
    let payload_len = sif_bytes.len() - image.len() - TRAILER_OVERHEAD;
    let crc_at = sif_bytes.len() - CRC_FIELD_LEN;
    let stored_crc =
        u32::from_be_bytes(sif_bytes[crc_at..crc_at + 4].try_into().unwrap());
    let payload_start = image.len() + HEADER_OVERHEAD;
    let computed_crc = crc32(&sif_bytes[payload_start..payload_start + payload_len]);
    Ok(SifInfo {
        total_len: sif_bytes.len(),
        image_len: image.len(),
        payload_len,
        stored_crc,
        computed_crc,
        schema_version: semantic
            .get("schema_version")
            .and_then(Value::as_str)
            .unwrap_or("")
            .to_string(),
        caption_short: semantic
            .get("caption")
            .and_then(|c| c.get("short"))
            .and_then(Value::as_str)
            .unwrap_or("")
            .to_string(),
        magic,
    })
}

// ---------------- Video recognition API (trailer only, no frame decoding) ----------------

fn jstr(value: &str) -> Value {
    Value::String(value.to_string())
}

fn jclone_or_null(value: Option<&Value>) -> Value {
    value.cloned().unwrap_or(Value::Null)
}

fn build_video_recognition(semantic: &Value, video_len: usize, payload_len: usize) -> Value {
    let x = semantic
        .get("extensions")
        .and_then(|e| e.get("x_video_semantics"));
    let scenes = x
        .and_then(|v| v.get("scenes"))
        .and_then(Value::as_array)
        .map(|a| a.to_vec())
        .unwrap_or_default();
    let number = |n: usize| Value::Number(n.to_string());
    Value::Object(vec![
        ("api".to_string(), jstr("sif-recognize/1")),
        ("magic".to_string(), jstr(SifMagic::Video.hex())),
        (
            "schema_version".to_string(),
            jclone_or_null(semantic.get("schema_version")),
        ),
        ("caption".to_string(), jclone_or_null(semantic.get("caption"))),
        ("objects".to_string(), jclone_or_null(semantic.get("objects"))),
        ("ocr".to_string(), jclone_or_null(semantic.get("ocr"))),
        ("scenes".to_string(), Value::Array(scenes)),
        ("provenance".to_string(), jclone_or_null(semantic.get("provenance"))),
        (
            "video_ref".to_string(),
            jclone_or_null(x.and_then(|v| v.get("video_ref"))),
        ),
        (
            "data_status".to_string(),
            jclone_or_null(x.and_then(|v| v.get("data_status"))),
        ),
        (
            "notice".to_string(),
            jclone_or_null(x.and_then(|v| v.get("notice"))),
        ),
        (
            "probe_tool".to_string(),
            jclone_or_null(x.and_then(|v| v.get("probe_tool"))),
        ),
        (
            "probed_at".to_string(),
            jclone_or_null(x.and_then(|v| v.get("probed_at"))),
        ),
        (
            "time_source".to_string(),
            jclone_or_null(x.and_then(|v| v.get("time_source"))),
        ),
        (
            "version".to_string(),
            jclone_or_null(x.and_then(|v| v.get("version"))),
        ),
        (
            "frames".to_string(),
            jclone_or_null(x.and_then(|v| v.get("frames"))),
        ),
        (
            "frame_sampling".to_string(),
            jclone_or_null(x.and_then(|v| v.get("frame_sampling"))),
        ),
        ("video_bytes".to_string(), number(video_len)),
        ("payload_bytes".to_string(), number(payload_len)),
        ("frame_decode".to_string(), jstr("none")),
        (
            "usage".to_string(),
            jstr("trailer_only; no frame extraction or visual inference at read time"),
        ),
    ])
}

/// 直接返回 .sifv 的 AI 语义信息。只读取 trailer，不解码视频、不抽帧、不做视觉推理。
/// 只接受 SIV magic 且带 x_video_semantics 的 .sifv；旧 .sif 视频与普通图片均拒绝。
pub fn recognize_video_bytes(sifv_bytes: &[u8]) -> Result<Value, SifError> {
    let (video, semantic, magic) = decode_any_bytes(sifv_bytes)?;
    if magic != SifMagic::Video {
        return Err(SifError::NotSif(format!(
            "识别接口只接受 .sifv（SIV magic {}），当前 magic 为 {}",
            SifMagic::Video.hex(),
            magic.hex()
        )));
    }
    require_video_semantic(&semantic)?;
    let payload_len = sifv_bytes.len() - video.len() - TRAILER_OVERHEAD;
    Ok(build_video_recognition(&semantic, video.len(), payload_len))
}

/// 在 recognize_video_bytes 基础上追加时间点查询：返回 t_s 所属 scene（无匹配为 null）。
/// scene 信息来自 trailer 内已写好的语义，不做任何逐帧读取。
pub fn recognize_video_at(sifv_bytes: &[u8], t_s: f64) -> Result<Value, SifError> {
    if !t_s.is_finite() || t_s < 0.0 {
        return Err(SifError::Schema("--at 必须是非负有限秒数".to_string()));
    }
    let mut result = recognize_video_bytes(sifv_bytes)?;
    let matched = result
        .get("scenes")
        .and_then(Value::as_array)
        .and_then(|scenes| {
            scenes
                .iter()
                .find(|scene| {
                    let start = scene
                        .get("start_s")
                        .and_then(Value::as_f64)
                        .unwrap_or(f64::NEG_INFINITY);
                    let end = scene
                        .get("end_s")
                        .and_then(Value::as_f64)
                        .unwrap_or(f64::INFINITY);
                    t_s >= start && t_s < end
                })
                .cloned()
        })
        .unwrap_or(Value::Null);
    if let Value::Object(entries) = &mut result {
        entries.push((
            "query".to_string(),
            Value::Object(vec![
                ("t_s".to_string(), Value::Number(t_s.to_string())),
                ("scene".to_string(), matched),
            ]),
        ));
    }
    Ok(result)
}

/// 在语义层挂上逐帧/抽帧索引（叠加字段，不改已有 scenes）。
/// frame_sampling 描述采样策略；frames 每项至少含 frame_idx / t_s / source，可带 caption / objects / sha256 / scene_id。
/// 本函数只做结构校验与挂载，不替调用方做视觉识别；AI 信息的真实性由写入方负责。
pub fn attach_frame_index(
    semantic: &mut Value,
    frame_sampling: Value,
    frames: Value,
) -> Result<(), SifError> {
    let items = frames
        .as_array()
        .ok_or_else(|| SifError::Schema("frames 必须是数组".to_string()))?;
    if items.is_empty() {
        return Err(SifError::Schema("frames 不能为空数组".to_string()));
    }
    for (i, item) in items.iter().enumerate() {
        if item.as_object().is_none() {
            return Err(SifError::Schema(format!("frames[{i}] 必须是 object")));
        }
        if item.get("frame_idx").and_then(Value::as_i64).unwrap_or(-1) < 0 {
            return Err(SifError::Schema(format!("frames[{i}].frame_idx 必须是非负整数")));
        }
        if !item
            .get("t_s")
            .and_then(Value::as_f64)
            .map_or(false, |t| t.is_finite() && t >= 0.0)
        {
            return Err(SifError::Schema(format!("frames[{i}].t_s 必须是非负有限数")));
        }
        if item.get("source").and_then(Value::as_str).is_none() {
            return Err(SifError::Schema(format!("frames[{i}].source 必须是非空字符串")));
        }
    }
    if semantic.as_object().is_none() {
        return Err(SifError::Schema("语义层顶层必须是 object".to_string()));
    }
    let extensions = semantic
        .get("extensions")
        .cloned()
        .unwrap_or_else(|| Value::Object(Vec::new()));
    if extensions.as_object().is_none() {
        return Err(SifError::Schema("extensions 必须是 object".to_string()));
    }
    let mut extensions = extensions;
    let mut video = extensions
        .get("x_video_semantics")
        .cloned()
        .unwrap_or_else(|| Value::Object(Vec::new()));
    if video.as_object().is_none() {
        return Err(SifError::Schema("x_video_semantics 必须是 object".to_string()));
    }
    set_object_field(&mut video, "frame_sampling", frame_sampling);
    set_object_field(&mut video, "frames", frames);
    set_object_field(&mut extensions, "x_video_semantics", video);
    set_object_field(semantic, "extensions", extensions);
    Ok(())
}

fn set_object_field(target: &mut Value, key: &str, value: Value) {
    if let Value::Object(entries) = target {
        if let Some((_, slot)) = entries.iter_mut().find(|(k, _)| k == key) {
            *slot = value;
        } else {
            entries.push((key.to_string(), value));
        }
    }
}

fn frame_similarity(frame: &Value, frame_idx: Option<usize>, t_s: Option<f64>) -> Option<(i64, f64)> {
    let idx_delta = match frame_idx {
        Some(want) => {
            let got = frame.get("frame_idx").and_then(Value::as_i64)?;
            (got - want as i64).abs()
        }
        None => 0,
    };
    let time_delta = match t_s {
        Some(want) => {
            let got = frame.get("t_s").and_then(Value::as_f64)?;
            (got - want).abs()
        }
        None => 0.0,
    };
    Some((idx_delta, time_delta))
}

/// 按帧号或时间点查询逐帧/抽帧语义。两者都不传时返回错误。
/// 精确命中返回 exact；否则返回时间/帧号距离最近的记录并标 nearest。
/// 帧信息来自 trailer 内预写的索引，不做任何抽帧或视觉推理。
pub fn recognize_video_frame(
    sifv_bytes: &[u8],
    frame_idx: Option<usize>,
    t_s: Option<f64>,
) -> Result<Value, SifError> {
    if frame_idx.is_none() && t_s.is_none() {
        return Err(SifError::Schema("需提供 frame_idx 或 t_s 之一".to_string()));
    }
    if let Some(t) = t_s {
        if !t.is_finite() || t < 0.0 {
            return Err(SifError::Schema("t_s 必须是非负有限数".to_string()));
        }
    }
    let mut result = recognize_video_bytes(sifv_bytes)?;
    let frames = result
        .get("frames")
        .and_then(Value::as_array)
        .ok_or_else(|| {
            SifError::Schema("当前 .sifv 没有逐帧信息（x_video_semantics.frames 缺失）".to_string())
        })?
        .to_vec();
    if frames.is_empty() {
        return Err(SifError::Schema("当前 .sifv 的 frames 为空".to_string()));
    }

    let mut best: Option<(usize, (i64, f64))> = None;
    for (i, frame) in frames.iter().enumerate() {
        let Some(score) = frame_similarity(frame, frame_idx, t_s) else {
            continue;
        };
        let better = match &best {
            None => true,
            Some((_, prev)) => {
                if frame_idx.is_some() && t_s.is_some() {
                    score.0 < prev.0 || (score.0 == prev.0 && score.1 < prev.1)
                } else if frame_idx.is_some() {
                    score.0 < prev.0
                } else {
                    score.1 < prev.1
                }
            }
        };
        if better {
            best = Some((i, score));
        }
    }
    let (pos, score) = best.ok_or_else(|| {
        SifError::Schema("frames 中没有可用于查询的记录（缺 frame_idx / t_s）".to_string())
    })?;
    let exact = score.0 == 0 && frame_idx.is_some() && score.1 == 0.0 && t_s.is_some();
    let exact_by_idx = frame_idx.is_some() && score.0 == 0 && t_s.is_none();
    let match_kind = if exact || exact_by_idx { "exact" } else { "nearest" };
    let query = Value::Object(vec![
        ("frame_idx".to_string(), frame_idx.map(|n| Value::Number(n.to_string())).unwrap_or(Value::Null)),
        ("t_s".to_string(), t_s.map(|t| Value::Number(t.to_string())).unwrap_or(Value::Null)),
        ("match".to_string(), jstr(match_kind)),
        (
            "index_delta".to_string(),
            Value::Number(score.0.to_string()),
        ),
        (
            "time_delta_s".to_string(),
            Value::Number(score.1.to_string()),
        ),
        ("frame".to_string(), frames[pos].clone()),
    ]);
    if let Value::Object(entries) = &mut result {
        entries.push(("query".to_string(), query));
    }
    Ok(result)
}

// ---------------- Image operations API (pure bytes + semantic, zero dependency) ----------------

/// 纯 Rust SHA-256，返回 64 位小写十六进制。零外部依赖。
pub fn sha256_hex(data: &[u8]) -> String {
    const K: [u32; 64] = [
        0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
        0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
        0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
        0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
        0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
        0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
        0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
        0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
    ];
    let mut h = [
        0x6a09e667u32, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
        0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
    ];
    let bit_len = (data.len() as u64).wrapping_mul(8);
    let mut msg = data.to_vec();
    msg.push(0x80);
    while msg.len() % 64 != 56 {
        msg.push(0);
    }
    msg.extend_from_slice(&bit_len.to_be_bytes());
    for chunk in msg.chunks_exact(64) {
        let mut w = [0u32; 64];
        for i in 0..16 {
            w[i] = u32::from_be_bytes([
                chunk[i * 4], chunk[i * 4 + 1], chunk[i * 4 + 2], chunk[i * 4 + 3],
            ]);
        }
        for i in 16..64 {
            let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
            let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16].wrapping_add(s0).wrapping_add(w[i - 7]).wrapping_add(s1);
        }
        let (mut a, mut b, mut c, mut d) = (h[0], h[1], h[2], h[3]);
        let (mut e, mut f, mut g, mut hh) = (h[4], h[5], h[6], h[7]);
        for i in 0..64 {
            let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
            let ch = (e & f) ^ ((!e) & g);
            let t1 = hh
                .wrapping_add(s1)
                .wrapping_add(ch)
                .wrapping_add(K[i])
                .wrapping_add(w[i]);
            let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
            let maj = (a & b) ^ (a & c) ^ (b & c);
            let t2 = s0.wrapping_add(maj);
            hh = g;
            g = f;
            f = e;
            e = d.wrapping_add(t1);
            d = c;
            c = b;
            b = a;
            a = t1.wrapping_add(t2);
        }
        h[0] = h[0].wrapping_add(a);
        h[1] = h[1].wrapping_add(b);
        h[2] = h[2].wrapping_add(c);
        h[3] = h[3].wrapping_add(d);
        h[4] = h[4].wrapping_add(e);
        h[5] = h[5].wrapping_add(f);
        h[6] = h[6].wrapping_add(g);
        h[7] = h[7].wrapping_add(hh);
    }
    let mut out = String::with_capacity(64);
    for v in h {
        out.push_str(&format!("{:08x}", v));
    }
    out
}

/// 从图片字节头解析尺寸与格式：PNG / GIF / JPEG / WebP。不解码像素。
pub fn image_dimensions(data: &[u8]) -> Result<(u32, u32, String), SifError> {
    if data.len() >= 24 && data[..8] == [0x89, b'P', b'N', b'G', 0x0d, 0x0a, 0x1a, 0x0a] {
        let w = u32::from_be_bytes([data[16], data[17], data[18], data[19]]);
        let h = u32::from_be_bytes([data[20], data[21], data[22], data[23]]);
        if w > 0 && h > 0 {
            return Ok((w, h, "png".to_string()));
        }
    }
    if data.len() >= 10 && (&data[..6] == b"GIF87a" || &data[..6] == b"GIF89a") {
        let w = u16::from_le_bytes([data[6], data[7]]) as u32;
        let h = u16::from_le_bytes([data[8], data[9]]) as u32;
        if w > 0 && h > 0 {
            return Ok((w, h, "gif".to_string()));
        }
    }
    if data.len() >= 4 && data[0] == 0xff && data[1] == 0xd8 {
        let mut i = 2usize;
        while i + 9 < data.len() {
            if data[i] != 0xff {
                i += 1;
                continue;
            }
            let marker = data[i + 1];
            if marker == 0xd9 || marker == 0xda {
                break;
            }
            if marker == 0x00 || marker == 0xff {
                i += 1;
                continue;
            }
            if i + 4 > data.len() {
                break;
            }
            let seg_len = u16::from_be_bytes([data[i + 2], data[i + 3]]) as usize;
            if seg_len < 2 || i + 2 + seg_len > data.len() {
                break;
            }
            if matches!(
                marker,
                0xc0 | 0xc1 | 0xc2 | 0xc3 | 0xc5 | 0xc6 | 0xc7 | 0xc9 | 0xca | 0xcb | 0xcd | 0xce | 0xcf
            ) {
                let h = u16::from_be_bytes([data[i + 5], data[i + 6]]) as u32;
                let w = u16::from_be_bytes([data[i + 7], data[i + 8]]) as u32;
                if w > 0 && h > 0 {
                    return Ok((w, h, "jpeg".to_string()));
                }
            }
            i += 2 + seg_len;
        }
    }
    if data.len() >= 30 && &data[..4] == b"RIFF" && &data[8..12] == b"WEBP" {
        if &data[12..16] == b"VP8X" {
            let w = 1 + data[24] as u32 + ((data[25] as u32) << 8) + ((data[26] as u32) << 16);
            let h = 1 + data[27] as u32 + ((data[28] as u32) << 8) + ((data[29] as u32) << 16);
            return Ok((w, h, "webp".to_string()));
        }
        if &data[12..16] == b"VP8 " {
            let end = (data.len()).min(48);
            for p in 20..end.saturating_sub(6) {
                if data[p] == 0x9d && data[p + 1] == 0x01 && data[p + 2] == 0x2a {
                    let w = u16::from_le_bytes([data[p + 3], data[p + 4]]) as u32 & 0x3fff;
                    let h = u16::from_le_bytes([data[p + 5], data[p + 6]]) as u32 & 0x3fff;
                    if w > 0 && h > 0 {
                        return Ok((w, h, "webp".to_string()));
                    }
                }
            }
        }
    }
    Err(SifError::Corrupt(
        "无法从图片头解析尺寸；请用显式 width/height 参数".to_string(),
    ))
}

fn coord_value(v: f64) -> Value {
    let rounded = (v * 1_000_000.0).round() / 1_000_000.0;
    Value::Number(format!("{}", rounded))
}

fn upsert_field(entries: &mut Vec<(String, Value)>, key: &str, value: Value) {
    if let Some((_, v)) = entries.iter_mut().find(|(k, _)| k == key) {
        *v = value;
    } else {
        entries.push((key.to_string(), value));
    }
}

fn transform_coords_norm(arr: &[Value], op: &str, params: &Value) -> Option<Vec<Value>> {
    let nums: Vec<f64> = arr.iter().map(|v| v.as_f64()).collect::<Option<Vec<f64>>>()?;
    if nums.len() != 4 {
        return None;
    }
    let (x0, y0, x1, y1) = (nums[0], nums[1], nums[2], nums[3]);
    let (nx0, ny0, nx1, ny1) = match op {
        "crop" => {
            let win = params.get("window")?.as_array()?;
            let a = win.get(0)?.as_f64()?;
            let b = win.get(1)?.as_f64()?;
            let c = win.get(2)?.as_f64()?;
            let d = win.get(3)?.as_f64()?;
            if !(c > a && d > b) {
                return None;
            }
            (
                ((x0 - a) / (c - a)).clamp(0.0, 1.0),
                ((y0 - b) / (d - b)).clamp(0.0, 1.0),
                ((x1 - a) / (c - a)).clamp(0.0, 1.0),
                ((y1 - b) / (d - b)).clamp(0.0, 1.0),
            )
        }
        "rotate" => {
            let deg = params.get("deg")?.as_i64()?;
            match deg {
                90 => (1.0 - y1, x0, 1.0 - y0, x1),
                180 => (1.0 - x1, 1.0 - y1, 1.0 - x0, 1.0 - y0),
                270 => (y0, 1.0 - x1, y1, 1.0 - x0),
                _ => return None,
            }
        }
        "flip" => {
            let axis = params.get("axis")?.as_str()?;
            match axis {
                "h" => (1.0 - x1, y0, 1.0 - x0, y1),
                "v" => (x0, 1.0 - y1, x1, 1.0 - y0),
                _ => return None,
            }
        }
        _ => (x0, y0, x1, y1),
    };
    Some(vec![
        coord_value(nx0),
        coord_value(ny0),
        coord_value(nx1),
        coord_value(ny1),
    ])
}

fn apply_bbox_ops(value: &mut Value, op: &str, params: &Value) -> usize {
    match value {
        Value::Object(entries) => {
            let mut count = 0;
            for (key, val) in entries.iter_mut() {
                if key == "bbox_2d" {
                    if let Value::Object(bentries) = val {
                        for (bk, bv) in bentries.iter_mut() {
                            if bk == "coords_norm" {
                                if let Value::Array(arr) = bv {
                                    if let Some(next) = transform_coords_norm(arr, op, params) {
                                        *arr = next;
                                        count += 1;
                                    }
                                }
                            }
                        }
                    }
                } else {
                    count += apply_bbox_ops(val, op, params);
                }
            }
            count
        }
        Value::Array(arr) => arr.iter_mut().map(|v| apply_bbox_ops(v, op, params)).sum(),
        _ => 0,
    }
}

/// 图操作历史策略。默认 Last：x_image_ops 只保留一条记录（与当前画面同步）。
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum HistoryPolicy {
    /// 只保留最后一次操作记录，且记录携带当前画面同步信息（默认，恒定体积）
    Last,
    /// 保留全部操作记录（旧行为，会随操作次数线性膨胀）
    Full,
    /// 不写操作历史，并移除已有的 x_image_ops
    None,
}

impl HistoryPolicy {
    pub fn parse(s: &str) -> Result<Self, SifError> {
        match s {
            "last" | "tail1" => Ok(HistoryPolicy::Last),
            "full" | "all" => Ok(HistoryPolicy::Full),
            "none" | "off" => Ok(HistoryPolicy::None),
            other => Err(SifError::Schema(format!(
                "未知 --history 策略：{other}（可用 last/full/none）"
            ))),
        }
    }
}

/// 取语义根节点 image_ref 的同步快照，作为「这段语义对应当前画面」的凭据。
fn current_sync_value(root: &Value) -> Value {
    let ir = root.get("image_ref");
    let get = |k: &str| -> Value {
        ir.and_then(|v| v.get(k)).cloned().unwrap_or(Value::Null)
    };
    Value::Object(vec![
        ("width".to_string(), get("width")),
        ("height".to_string(), get("height")),
        ("sha256".to_string(), get("sha256")),
        ("format".to_string(), get("format")),
    ])
}

/// 按策略把一条记录写入 extensions 的 x_image_ops 字段。
fn write_history(ext_entries: &mut Vec<(String, Value)>, record: Value, policy: HistoryPolicy) {
    match policy {
        HistoryPolicy::None => {
            if let Some(pos) = ext_entries.iter().position(|(k, _)| k == "x_image_ops") {
                ext_entries.remove(pos);
            }
        }
        HistoryPolicy::Last => {
            upsert_field(ext_entries, "x_image_ops", Value::Array(vec![record]));
        }
        HistoryPolicy::Full => {
            match ext_entries
                .iter_mut()
                .find(|(k, _)| k == "x_image_ops")
                .map(|(_, v)| v)
            {
                Some(Value::Array(arr)) => arr.push(record),
                _ => upsert_field(ext_entries, "x_image_ops", Value::Array(vec![record])),
            }
        }
    }
}

/// 图操作底层：读旧 .sif 语义，按 op 变换归一化 bbox，重算 image_ref 客观元数据，
/// 按 HistoryPolicy 写入可追溯记录（默认只留当前画面同步的一条），再用新底图重新封装。
/// params 可含 width/height/window/deg/axis；尺寸缺省时从新底图头解析。
/// 只接受图片 magic（内部走 decode_bytes），天然拒绝 .sifv。
fn rebase_image_bytes_impl(
    old_sif: &[u8],
    new_base: &[u8],
    op: &str,
    params: &Value,
    note: Option<&str>,
    policy: HistoryPolicy,
) -> Result<Vec<u8>, SifError> {
    let (_, semantic) = decode_bytes(old_sif)?;
    let (old_w, old_h, old_sha) = {
        let Value::Object(root) = &semantic else {
            return Err(SifError::Schema("语义根节点必须是 object".to_string()));
        };
        let ir = root.iter().find(|(k, _)| k == "image_ref").map(|(_, v)| v);
        (
            ir.and_then(|v| v.get("width")).and_then(Value::as_i64).unwrap_or(0),
            ir.and_then(|v| v.get("height")).and_then(Value::as_i64).unwrap_or(0),
            ir.and_then(|v| v.get("sha256")).and_then(Value::as_str).unwrap_or("").to_string(),
        )
    };
    let (dw, dh, dfmt) = image_dimensions(new_base)?;
    let w = params.get("width").and_then(Value::as_i64).filter(|v| *v > 0).unwrap_or(dw as i64);
    let h = params.get("height").and_then(Value::as_i64).filter(|v| *v > 0).unwrap_or(dh as i64);
    let sha = sha256_hex(new_base);

    let mut next = semantic.clone();
    {
        let Value::Object(root) = &mut next else {
            return Err(SifError::Schema("语义根节点必须是 object".to_string()));
        };
        let mut ir = root
            .iter()
            .find(|(k, _)| k == "image_ref")
            .map(|(_, v)| v.clone())
            .unwrap_or(Value::Object(Vec::new()));
        if let Value::Object(ref mut ire) = ir {
            upsert_field(ire, "width", Value::Number(w.to_string()));
            upsert_field(ire, "height", Value::Number(h.to_string()));
            upsert_field(ire, "sha256", jstr(&sha));
            upsert_field(ire, "format", jstr(&dfmt));
        }
        upsert_field(root, "image_ref", ir);
    }

    let bbox_count = apply_bbox_ops(&mut next, op, params);
    let synced = current_sync_value(&next);

    let record = Value::Object(vec![
        ("op".to_string(), jstr(op)),
        ("params".to_string(), params.clone()),
        ("old_width".to_string(), Value::Number(old_w.to_string())),
        ("old_height".to_string(), Value::Number(old_h.to_string())),
        ("old_sha256".to_string(), jstr(&old_sha)),
        ("new_width".to_string(), Value::Number(w.to_string())),
        ("new_height".to_string(), Value::Number(h.to_string())),
        ("new_sha256".to_string(), jstr(&sha)),
        (
            "bbox_policy".to_string(),
            jstr(if bbox_count > 0 { "coords_norm_remapped" } else { "coords_norm_passthrough" }),
        ),
        ("bbox_count".to_string(), Value::Number(bbox_count.to_string())),
        // 与当前画面同步的 image_ref 快照：width/height/sha256/format
        ("synced_image_ref".to_string(), synced),
        ("note".to_string(), note.map(jstr).unwrap_or(Value::Null)),
        ("generator".to_string(), jstr("sif_core::rebase_image_bytes")),
    ]);
    {
        let Value::Object(root) = &mut next else {
            return Err(SifError::Schema("语义根节点必须是 object".to_string()));
        };
        let mut ext = root
            .iter()
            .find(|(k, _)| k == "extensions")
            .map(|(_, v)| v.clone())
            .unwrap_or(Value::Object(Vec::new()));
        if let Value::Object(ref mut ext_entries) = ext {
            write_history(ext_entries, record, policy);
        }
        upsert_field(root, "extensions", ext);
    }

    encode_bytes(new_base, &next)
}

/// 图操作底层（旧签名）：历史策略为 Full，保持原无限追加行为不变。
pub fn rebase_image_bytes(
    old_sif: &[u8],
    new_base: &[u8],
    op: &str,
    params: &Value,
    note: Option<&str>,
) -> Result<Vec<u8>, SifError> {
    rebase_image_bytes_impl(old_sif, new_base, op, params, note, HistoryPolicy::Full)
}

/// 图操作底层（可指定历史策略）：CLI 默认用 Last 只保留当前画面同步记录。
pub fn rebase_image_bytes_with_history(
    old_sif: &[u8],
    new_base: &[u8],
    op: &str,
    params: &Value,
    note: Option<&str>,
    policy: HistoryPolicy,
) -> Result<Vec<u8>, SifError> {
    rebase_image_bytes_impl(old_sif, new_base, op, params, note, policy)
}

/// 缩放便捷接口（旧签名，历史 Full）：归一化 bbox 原样保留。
pub fn rescale_image_bytes(
    old_sif: &[u8],
    new_base: &[u8],
    width: u32,
    height: u32,
    note: Option<&str>,
) -> Result<Vec<u8>, SifError> {
    rescale_image_bytes_with_history(old_sif, new_base, width, height, note, HistoryPolicy::Full)
}

/// 缩放便捷接口（可指定历史策略）。
pub fn rescale_image_bytes_with_history(
    old_sif: &[u8],
    new_base: &[u8],
    width: u32,
    height: u32,
    note: Option<&str>,
    policy: HistoryPolicy,
) -> Result<Vec<u8>, SifError> {
    let params = Value::Object(vec![
        ("width".to_string(), Value::Number(width.to_string())),
        ("height".to_string(), Value::Number(height.to_string())),
    ]);
    rebase_image_bytes_with_history(old_sif, new_base, "rescale", &params, note, policy)
}

/// 裁剪便捷接口（旧签名，历史 Full）：window 为归一化裁剪窗口 [x0,y0,x1,y1]。
pub fn crop_image_bytes(
    old_sif: &[u8],
    new_base: &[u8],
    window: [f64; 4],
    width: u32,
    height: u32,
    note: Option<&str>,
) -> Result<Vec<u8>, SifError> {
    crop_image_bytes_with_history(old_sif, new_base, window, width, height, note, HistoryPolicy::Full)
}

/// 裁剪便捷接口（可指定历史策略）。
pub fn crop_image_bytes_with_history(
    old_sif: &[u8],
    new_base: &[u8],
    window: [f64; 4],
    width: u32,
    height: u32,
    note: Option<&str>,
    policy: HistoryPolicy,
) -> Result<Vec<u8>, SifError> {
    let params = Value::Object(vec![
        ("window".to_string(), Value::Array(window.iter().map(|v| coord_value(*v)).collect())),
        ("width".to_string(), Value::Number(width.to_string())),
        ("height".to_string(), Value::Number(height.to_string())),
    ]);
    rebase_image_bytes_with_history(old_sif, new_base, "crop", &params, note, policy)
}

/// 旋转便捷接口（旧签名，历史 Full）：deg ∈ {90,180,270}。
pub fn rotate_image_bytes(
    old_sif: &[u8],
    new_base: &[u8],
    deg: i64,
    note: Option<&str>,
) -> Result<Vec<u8>, SifError> {
    rotate_image_bytes_with_history(old_sif, new_base, deg, note, HistoryPolicy::Full)
}

/// 旋转便捷接口（可指定历史策略）。
pub fn rotate_image_bytes_with_history(
    old_sif: &[u8],
    new_base: &[u8],
    deg: i64,
    note: Option<&str>,
    policy: HistoryPolicy,
) -> Result<Vec<u8>, SifError> {
    let params = Value::Object(vec![("deg".to_string(), Value::Number(deg.to_string()))]);
    rebase_image_bytes_with_history(old_sif, new_base, "rotate", &params, note, policy)
}

/// 翻转便捷接口（旧签名，历史 Full）：axis ∈ {h,v}。
pub fn flip_image_bytes(
    old_sif: &[u8],
    new_base: &[u8],
    axis: &str,
    note: Option<&str>,
) -> Result<Vec<u8>, SifError> {
    flip_image_bytes_with_history(old_sif, new_base, axis, note, HistoryPolicy::Full)
}

/// 翻转便捷接口（可指定历史策略）。
pub fn flip_image_bytes_with_history(
    old_sif: &[u8],
    new_base: &[u8],
    axis: &str,
    note: Option<&str>,
    policy: HistoryPolicy,
) -> Result<Vec<u8>, SifError> {
    let params = Value::Object(vec![("axis".to_string(), jstr(axis))]);
    rebase_image_bytes_with_history(old_sif, new_base, "flip", &params, note, policy)
}

/// 语义更新底层（可指定历史策略）：底图零改动，合并 patch 顶层字段（不动 image_ref/extensions）。
fn update_semantic_bytes_impl(
    old_sif: &[u8],
    patch: &Value,
    note: Option<&str>,
    policy: HistoryPolicy,
) -> Result<Vec<u8>, SifError> {
    let (base, semantic) = decode_bytes(old_sif)?;
    let mut next = semantic.clone();
    if let (Value::Object(dst), Value::Object(src)) = (&mut next, patch) {
        for (k, v) in src {
            if k == "image_ref" || k == "extensions" {
                continue;
            }
            upsert_field(dst, k, v.clone());
        }
    }
    let synced = current_sync_value(&next);
    let record = Value::Object(vec![
        ("op".to_string(), jstr("update")),
        ("note".to_string(), note.map(jstr).unwrap_or(Value::Null)),
        ("base_unchanged".to_string(), Value::Bool(true)),
        ("synced_image_ref".to_string(), synced),
        ("generator".to_string(), jstr("sif_core::update_semantic_bytes")),
    ]);
    if let Value::Object(root) = &mut next {
        let mut ext = root
            .iter()
            .find(|(k, _)| k == "extensions")
            .map(|(_, v)| v.clone())
            .unwrap_or(Value::Object(Vec::new()));
        if let Value::Object(ref mut ext_entries) = ext {
            write_history(ext_entries, record, policy);
        }
        upsert_field(root, "extensions", ext);
    }
    encode_bytes(base, &next)
}

/// 语义更新（旧签名，历史 Full）：底图字节零改动。
pub fn update_semantic_bytes(old_sif: &[u8], patch: &Value, note: Option<&str>) -> Result<Vec<u8>, SifError> {
    update_semantic_bytes_impl(old_sif, patch, note, HistoryPolicy::Full)
}

/// 语义更新（可指定历史策略）。
pub fn update_semantic_bytes_with_history(
    old_sif: &[u8],
    patch: &Value,
    note: Option<&str>,
    policy: HistoryPolicy,
) -> Result<Vec<u8>, SifError> {
    update_semantic_bytes_impl(old_sif, patch, note, policy)
}

// ---------------- Multi-SIF composition (non-overlapping slots) ----------------

/// 多张 `.sif` 合成选项。**不重叠**：每张输入占独立槽位，不做图层叠加/覆盖。
#[derive(Clone, Copy, Debug)]
pub struct ComposeOptions<'a> {
    /// 合成后的底图字节；None = 沿用第一张输入的底图（只合并语义，不生成新像素）。
    pub composed_base: Option<&'a [u8]>,
    /// 槽位列数；0 = 不做坐标重映射（与 rows 必须同时为 0）。
    pub columns: usize,
    /// 槽位行数；0 = 不做坐标重映射（与 columns 必须同时为 0）。
    pub rows: usize,
    pub note: Option<&'a str>,
    /// 沿用 T38：默认 Last，只留与当前画面同步的一条操作记录。
    pub history: HistoryPolicy,
}

impl<'a> Default for ComposeOptions<'a> {
    fn default() -> Self {
        Self {
            composed_base: None,
            columns: 0,
            rows: 0,
            note: None,
            history: HistoryPolicy::Last,
        }
    }
}

/// 把某个 bbox 从单图归一化坐标映射到网格槽位坐标（行优先、不重叠）。
fn compose_remap_coords(arr: &[Value], columns: usize, rows: usize, slot: usize) -> Option<Vec<Value>> {
    let nums: Vec<f64> = arr.iter().map(|v| v.as_f64()).collect::<Option<Vec<f64>>>()?;
    if nums.len() != 4 {
        return None;
    }
    let (cx, cy) = (slot % columns, slot / columns);
    if cy >= rows {
        return None;
    }
    let (x0, y0, x1, y1) = (nums[0], nums[1], nums[2], nums[3]);
    let nx0 = ((cx as f64 + x0) / columns as f64).clamp(0.0, 1.0);
    let ny0 = ((cy as f64 + y0) / rows as f64).clamp(0.0, 1.0);
    let nx1 = ((cx as f64 + x1) / columns as f64).clamp(0.0, 1.0);
    let ny1 = ((cy as f64 + y1) / rows as f64).clamp(0.0, 1.0);
    let (nx0, nx1) = if nx0 <= nx1 { (nx0, nx1) } else { (nx1, nx0) };
    let (ny0, ny1) = if ny0 <= ny1 { (ny0, ny1) } else { (ny1, ny0) };
    Some(vec![
        coord_value(nx0),
        coord_value(ny0),
        coord_value(nx1),
        coord_value(ny1),
    ])
}

/// 递归改写 value 内所有 `bbox_2d.coords_norm`，返回改写数量。
fn compose_remap_bboxes(value: &mut Value, columns: usize, rows: usize, slot: usize) -> usize {
    match value {
        Value::Object(entries) => {
            let mut count = 0;
            for (key, val) in entries.iter_mut() {
                if key == "bbox_2d" {
                    if let Value::Object(bentries) = val {
                        for (bk, bv) in bentries.iter_mut() {
                            if bk == "coords_norm" {
                                if let Value::Array(arr) = bv {
                                    if let Some(next) = compose_remap_coords(arr, columns, rows, slot) {
                                        *arr = next;
                                        count += 1;
                                    }
                                }
                            }
                        }
                    }
                } else {
                    count += compose_remap_bboxes(val, columns, rows, slot);
                }
            }
            count
        }
        Value::Array(arr) => arr
            .iter_mut()
            .map(|v| compose_remap_bboxes(v, columns, rows, slot))
            .sum(),
        _ => 0,
    }
}

/// 取 image_ref 的当前画面同步快照（与 T38 current_sync_value 同字段）。
fn compose_sync_value(ir: &Value) -> Value {
    let get = |k: &str| -> Value { ir.get(k).cloned().unwrap_or(Value::Null) };
    Value::Object(vec![
        ("width".to_string(), get("width")),
        ("height".to_string(), get("height")),
        ("sha256".to_string(), get("sha256")),
        ("format".to_string(), get("format")),
    ])
}

/// 合并所有输入的 caption：short 拼接、detailed 逐张保留、tags 去重、置信度取最小值。
fn compose_merge_caption(sems: &[&Value]) -> Value {
    let mut shorts = Vec::new();
    let mut detailed = Vec::new();
    let mut tags: Vec<String> = Vec::new();
    let mut confidence = 1.0f64;
    let mut has_confidence = false;
    for (index, semantic) in sems.iter().enumerate() {
        let cap = semantic.get("caption");
        let short = cap
            .and_then(|v| v.get("short"))
            .and_then(Value::as_str)
            .map(str::trim)
            .filter(|s| !s.is_empty())
            .map(str::to_string)
            .unwrap_or_else(|| format!("输入[{index}]（无 short 标注）"));
        shorts.push(short.clone());
        let detail = cap
            .and_then(|v| v.get("detailed"))
            .and_then(Value::as_str)
            .map(str::trim)
            .filter(|s| !s.is_empty())
            .unwrap_or(&short);
        detailed.push(format!("[{index}] {detail}"));
        if let Some(items) = cap.and_then(|v| v.get("tags")).and_then(Value::as_array) {
            for tag in items.iter().filter_map(Value::as_str) {
                if !tags.iter().any(|t| t == tag) {
                    tags.push(tag.to_string());
                }
            }
        }
        if let Some(c) = cap.and_then(|v| v.get("confidence")).and_then(Value::as_f64) {
            confidence = confidence.min(c);
            has_confidence = true;
        }
    }
    Value::Object(vec![
        ("short".to_string(), jstr(&shorts.join("；"))),
        ("detailed".to_string(), jstr(&detailed.join("\n"))),
        (
            "tags".to_string(),
            Value::Array(tags.into_iter().map(|t| jstr(&t)).collect()),
        ),
        (
            "confidence".to_string(),
            Value::Number(format!("{}", if has_confidence { confidence } else { 0.0 })),
        ),
    ])
}

/// 收集 objects/persons/faces 并打来源索引；有 layout 时按槽位改写 bbox。
fn compose_collect_items(
    sems: &[&Value],
    key: &str,
    columns: usize,
    rows: usize,
    has_layout: bool,
) -> (Vec<Value>, usize) {
    let mut out = Vec::new();
    let mut remapped = 0;
    for (index, semantic) in sems.iter().enumerate() {
        let Some(items) = semantic.get(key).and_then(Value::as_array) else {
            continue;
        };
        for item in items {
            let mut item = item.clone();
            if has_layout {
                remapped += compose_remap_bboxes(&mut item, columns, rows, index);
            }
            if let Value::Object(entries) = &mut item {
                upsert_field(entries, "source_sif_index", Value::Number(index.to_string()));
            }
            out.push(item);
        }
    }
    (out, remapped)
}

/// 多张 `.sif` 合成一张：语义合并、独立槽位坐标重映射、重算 image_ref、
/// 写 `extensions.x_compose` 与 `x_image_ops`（沿用 T38 历史策略）。
///
/// - `composed_base = None`：底图沿用第一张输入，无像素覆盖。
/// - `composed_base = Some(bytes)`：使用调用方已拼好的**不重叠**底图；库不解码像素。
/// - `columns/rows` 均为 0：框原样保留；否则行优先槽位映射，输入数不得超过槽位数。
/// - 只接受图片 magic；`.sifv` 与旧 `.sif` 视频均拒绝。
pub fn compose_image_bytes(inputs: &[&[u8]], options: &ComposeOptions) -> Result<Vec<u8>, SifError> {
    if inputs.is_empty() {
        return Err(SifError::Schema("合成至少需要 1 张 .sif".to_string()));
    }
    if (options.columns == 0) != (options.rows == 0) {
        return Err(SifError::Schema(
            "columns/rows 必须同时为 0 或同时为正整数".to_string(),
        ));
    }
    let has_layout = options.columns > 0 && options.rows > 0;
    if has_layout {
        let slots = options
            .columns
            .checked_mul(options.rows)
            .ok_or_else(|| SifError::Schema("槽位数量溢出".to_string()))?;
        if inputs.len() > slots {
            return Err(SifError::Schema(format!(
                "输入 {} 张超过槽位 {}（{}x{}）",
                inputs.len(), slots, options.columns, options.rows
            )));
        }
    }

    let mut decoded: Vec<(&[u8], Value)> = Vec::with_capacity(inputs.len());
    for (index, bytes) in inputs.iter().enumerate() {
        let (base, semantic) =
            decode_bytes(bytes).map_err(|e| SifError::NotSif(format!("输入[{index}]：{e}")))?;
        if has_video_semantics(&semantic) {
            return Err(SifError::Schema(format!(
                "输入[{index}] 含视频语义，合成只接受图片 .sif"
            )));
        }
        decoded.push((base, semantic));
    }
    let sems: Vec<&Value> = decoded.iter().map(|(_, s)| s).collect();

    let first_base = decoded[0].0;
    let (output_base, base_source) = match options.composed_base {
        Some(bytes) => (bytes, "provided"),
        None => (first_base, "first"),
    };
    let (dw, dh, dfmt) = image_dimensions(output_base)?;
    let first_ir = sems[0].get("image_ref");
    let read_ir_num = |key: &str| -> i64 {
        first_ir
            .and_then(|v| v.get(key))
            .and_then(Value::as_i64)
            .unwrap_or(0)
    };
    let (w, h) = if base_source == "provided" || read_ir_num("width") <= 0 || read_ir_num("height") <= 0 {
        (dw as i64, dh as i64)
    } else {
        (read_ir_num("width"), read_ir_num("height"))
    };
    let out_sha = sha256_hex(output_base);

    let mut next = sems[0].clone();
    let Value::Object(root) = &mut next else {
        return Err(SifError::Schema("语义根节点必须是 object".to_string()));
    };

    // image_ref：重算客观元数据，保留 first 的其他字段。
    let mut image_ref = first_ir.cloned().unwrap_or(Value::Object(Vec::new()));
    if let Value::Object(entries) = &mut image_ref {
        upsert_field(entries, "width", Value::Number(w.to_string()));
        upsert_field(entries, "height", Value::Number(h.to_string()));
        upsert_field(entries, "sha256", jstr(&out_sha));
        upsert_field(entries, "format", jstr(&dfmt));
        if base_source == "provided" {
            upsert_field(entries, "uri", jstr("sif://compose"));
        }
    }
    let sync = compose_sync_value(&image_ref);
    upsert_field(root, "image_ref", image_ref);

    // provenance：沿用第一张；合成不是新识别，recognition_time 不伪造。
    if let Some(prov) = root.iter().find(|(k, _)| k == "provenance").map(|(_, v)| v.clone()) {
        let mut prov = prov;
        if let Value::Object(entries) = &mut prov {
            let name = entries
                .iter()
                .find(|(k, _)| k == "pipeline_name")
                .and_then(|(_, v)| v.as_str())
                .unwrap_or("sif");
            upsert_field(entries, "pipeline_name", jstr(&format!("{name} + sif-compose")));
        }
        upsert_field(root, "provenance", prov);
    }

    upsert_field(root, "caption", compose_merge_caption(&sems));

    let (objects, remap_objects) =
        compose_collect_items(&sems, "objects", options.columns, options.rows, has_layout);
    let (persons, remap_persons) =
        compose_collect_items(&sems, "persons", options.columns, options.rows, has_layout);
    let (faces, remap_faces) =
        compose_collect_items(&sems, "faces", options.columns, options.rows, has_layout);
    let mut bbox_count = remap_objects + remap_persons + remap_faces;

    // OCR：合并 texts 并改写其中 bbox。
    let mut ocr_texts: Vec<Value> = Vec::new();
    for (index, semantic) in sems.iter().enumerate() {
        let Some(texts) = semantic
            .get("ocr")
            .and_then(|v| v.get("texts"))
            .and_then(Value::as_array)
        else {
            continue;
        };
        for text in texts {
            let mut text = text.clone();
            if has_layout {
                bbox_count += compose_remap_bboxes(&mut text, options.columns, options.rows, index);
            }
            if let Value::Object(entries) = &mut text {
                upsert_field(entries, "source_sif_index", Value::Number(index.to_string()));
            }
            ocr_texts.push(text);
        }
    }
    if ocr_texts.is_empty() {
        if let Some(pos) = root.iter().position(|(k, _)| k == "ocr") {
            root.remove(pos);
        }
    } else {
        upsert_field(
            root,
            "ocr",
            Value::Object(vec![("texts".to_string(), Value::Array(ocr_texts))]),
        );
    }
    if !objects.is_empty() {
        upsert_field(root, "objects", Value::Array(objects));
    }
    if !persons.is_empty() {
        upsert_field(root, "persons", Value::Array(persons));
    }
    if !faces.is_empty() {
        upsert_field(root, "faces", Value::Array(faces));
    }

    // visual_style：第一张的字段保留，dominant_colors 全量合并。
    let mut colors: Vec<Value> = Vec::new();
    for semantic in &sems {
        if let Some(items) = semantic
            .get("visual_style")
            .and_then(|v| v.get("dominant_colors"))
            .and_then(Value::as_array)
        {
            colors.extend(items.iter().cloned());
        }
    }
    if !colors.is_empty() {
        let mut style = root
            .iter()
            .find(|(k, _)| k == "visual_style")
            .map(|(_, v)| v.clone())
            .unwrap_or(Value::Object(Vec::new()));
        if let Value::Object(entries) = &mut style {
            upsert_field(entries, "dominant_colors", Value::Array(colors));
        }
        upsert_field(root, "visual_style", style);
    }

    // extensions：按输入顺序收集，第一张优先；丢弃各自旧的 x_image_ops/x_compose。
    let mut ext_entries: Vec<(String, Value)> = Vec::new();
    for semantic in &sems {
        if let Some(Value::Object(entries)) = semantic.get("extensions") {
            for (key, value) in entries {
                if key == "x_image_ops" || key == "x_compose" {
                    continue;
                }
                if !ext_entries.iter().any(|(k, _)| k == key) {
                    ext_entries.push((key.clone(), value.clone()));
                }
            }
        }
    }

    let number = |n: usize| Value::Number(n.to_string());
    let mut sources = Vec::with_capacity(inputs.len());
    for (index, (_, semantic)) in decoded.iter().enumerate() {
        let ir = semantic.get("image_ref");
        let get = |k: &str| -> Value { ir.and_then(|v| v.get(k)).cloned().unwrap_or(Value::Null) };
        let obj_count = semantic
            .get("objects")
            .and_then(Value::as_array)
            .map_or(0, |items| items.len());
        let ocr_count = semantic
            .get("ocr")
            .and_then(|v| v.get("texts"))
            .and_then(Value::as_array)
            .map_or(0, |items| items.len());
        sources.push(Value::Object(vec![
            ("index".to_string(), number(index)),
            ("sif_sha256".to_string(), jstr(&sha256_hex(inputs[index]))),
            (
                "image_ref".to_string(),
                Value::Object(vec![
                    ("width".to_string(), get("width")),
                    ("height".to_string(), get("height")),
                    ("sha256".to_string(), get("sha256")),
                    ("format".to_string(), get("format")),
                ]),
            ),
            (
                "caption_short".to_string(),
                semantic
                    .get("caption")
                    .and_then(|v| v.get("short"))
                    .cloned()
                    .unwrap_or(Value::Null),
            ),
            ("objects".to_string(), number(obj_count)),
            ("ocr_texts".to_string(), number(ocr_count)),
        ]));
    }
    let layout = if has_layout {
        Value::Object(vec![
            ("columns".to_string(), number(options.columns)),
            ("rows".to_string(), number(options.rows)),
            ("policy".to_string(), jstr("non_overlapping_row_major")),
        ])
    } else {
        Value::Null
    };
    let bbox_policy = if bbox_count > 0 {
        "coords_norm_slot_remap"
    } else {
        "coords_norm_passthrough"
    };
    upsert_field(
        &mut ext_entries,
        "x_compose",
        Value::Object(vec![
            ("api".to_string(), jstr("sif-compose/1")),
            ("input_count".to_string(), number(inputs.len())),
            ("base_source".to_string(), jstr(base_source)),
            ("layout".to_string(), layout),
            ("sources".to_string(), Value::Array(sources)),
            ("bbox_policy".to_string(), jstr(bbox_policy)),
            ("bbox_count".to_string(), number(bbox_count)),
            ("generator".to_string(), jstr("sif_core::compose_image_bytes")),
        ]),
    );

    let old_ir = sems[0].get("image_ref");
    let old_get = |k: &str| -> Value { old_ir.and_then(|v| v.get(k)).cloned().unwrap_or(Value::Null) };
    let history_record = Value::Object(vec![
        ("op".to_string(), jstr("compose")),
        (
            "params".to_string(),
            Value::Object(vec![
                ("input_count".to_string(), number(inputs.len())),
                ("base_source".to_string(), jstr(base_source)),
                ("columns".to_string(), number(options.columns)),
                ("rows".to_string(), number(options.rows)),
            ]),
        ),
        ("old_width".to_string(), old_get("width")),
        ("old_height".to_string(), old_get("height")),
        ("old_sha256".to_string(), old_get("sha256")),
        ("new_width".to_string(), Value::Number(w.to_string())),
        ("new_height".to_string(), Value::Number(h.to_string())),
        ("new_sha256".to_string(), jstr(&out_sha)),
        ("bbox_policy".to_string(), jstr(bbox_policy)),
        ("bbox_count".to_string(), number(bbox_count)),
        ("synced_image_ref".to_string(), sync),
        ("note".to_string(), options.note.map(jstr).unwrap_or(Value::Null)),
        ("generator".to_string(), jstr("sif_core::compose_image_bytes")),
    ]);
    write_history(&mut ext_entries, history_record, options.history);
    upsert_field(root, "extensions", Value::Object(ext_entries));

    encode_bytes(output_base, &next)
}

/// 便捷入口：沿用首图底图、不做坐标重映射、历史策略 Last。
pub fn compose_sifs(inputs: &[&[u8]]) -> Result<Vec<u8>, SifError> {
    compose_image_bytes(inputs, &ComposeOptions::default())
}

// ---------------- AI-generated image → SIF (model-agnostic wrapper) ----------------

/// 大模型生成图片封装选项：**模型无关**——库不生成图片、不接任何生图 API。
/// 调用方把任意来源（本地生成/base64/网络响应落盘）的图片字节与生成意图交给本接口，
/// 库只负责构造 schema v1.0.0 语义并封装成 `.sif`。
#[derive(Clone, Debug)]
pub struct AiGenerationOptions<'a> {
    /// 已生成的图片字节（PNG/JPEG/GIF/WebP）；必须是图片（解析头失败即拒绝）。
    pub image_bytes: &'a [u8],
    /// 正向提示词，必填非空。AI 生成图的内容描述来源，不臆造识别结果。
    pub prompt: &'a str,
    /// 反向提示词；None = 不写该字段，禁止用空串冒充。
    pub negative_prompt: Option<&'a str>,
    /// 随机种子；None = 不写，禁止用 0 冒充未记录。
    pub seed: Option<i64>,
    /// 生成模型名，开放取值（任意大模型），非空；不可用填 "unknown"。
    pub model_name: &'a str,
    /// 生成模型版本/权重，开放取值，非空；不可用填 "unknown"。
    pub model_version: &'a str,
    /// 采样器名；None = 不写。
    pub sampler: Option<&'a str>,
    /// 采样步数；None = 不写（Some 需 > 0）。
    pub steps: Option<i64>,
    /// 提示词引导系数；None = 不写（Some 需有限且 >= 0）。
    pub cfg_scale: Option<f64>,
    /// 生成完成时间（ISO8601 带时区）；由调用方系统时间实取，库不硬编码、不生成。
    pub generation_time: &'a str,
    /// `"real"` = 真实生成记录；`"example"` = 示例/虚构演示（强制带 example_notice）。
    pub data_status: &'a str,
    /// 图片在调用方侧的相对来源标识（可选，如文件名/URL 摘要），写入 image_ref.uri。
    pub source_uri: Option<&'a str>,
}

fn jnum_i64(n: i64) -> Value {
    Value::Number(n.to_string())
}

fn jnum_f64(n: f64) -> Value {
    // 有限性由调用侧校验；这里用最短十进制表示，避免多余尾零。
    Value::Number(format!("{n}"))
}

/// 把已生成图片 + 生成意图封装为 `.sif`（图片 magic）。零依赖、不生成图片、不接 API。
///
/// 字段口径逐字对齐 `data/T5_AI编码扩展规范.md`：
/// `extensions.x_ai_encoding = { version, intent_type, generation_intent, decode_profile,
/// data_status, example_notice? }`；`generation_intent` 可选字段缺席即真正缺席，不用假值占位。
/// `caption.short` 取自调用方 prompt（AI 生成内容描述），并置 `data_status` 标注来源，
/// 不声称做过视觉识别；`objects/ocr` 等识别字段一律不臆造、不写入。
pub fn encode_ai_generated_bytes(options: &AiGenerationOptions) -> Result<Vec<u8>, SifError> {
    if options.prompt.trim().is_empty() {
        return Err(SifError::Schema("prompt 必须是非空字符串".to_string()));
    }
    if options.model_name.trim().is_empty() || options.model_version.trim().is_empty() {
        return Err(SifError::Schema(
            "model_name / model_version 必须是非空字符串（不可用填 unknown）".to_string(),
        ));
    }
    if !options.generation_time.contains('T') {
        return Err(SifError::Schema(
            "generation_time 必须是 ISO8601 带时区字符串（含 T）".to_string(),
        ));
    }
    if options.data_status != "real" && options.data_status != "example" {
        return Err(SifError::Schema(
            "data_status 只能是 real 或 example".to_string(),
        ));
    }
    if let Some(n) = options.seed {
        if n < 0 {
            return Err(SifError::Schema("seed 必须 >= 0".to_string()));
        }
    }
    if let Some(s) = options.steps {
        if s <= 0 {
            return Err(SifError::Schema("steps 必须 > 0".to_string()));
        }
    }
    if let Some(c) = options.cfg_scale {
        if !c.is_finite() || c < 0.0 {
            return Err(SifError::Schema("cfg_scale 必须是有限 number 且 >= 0".to_string()));
        }
    }
    if let Some(np) = options.negative_prompt {
        if np.trim().is_empty() {
            return Err(SifError::Schema("negative_prompt 非空；无值请传 None".to_string()));
        }
    }
    if let Some(sampler) = options.sampler {
        if sampler.trim().is_empty() {
            return Err(SifError::Schema("sampler 非空；无值请传 None".to_string()));
        }
    }

    // 客观元数据：从图片字节头实测，绝不伪造。
    let (width, height, format) = image_dimensions(options.image_bytes)?;
    let sha = sha256_hex(options.image_bytes);

    let mut gi = vec![
        ("prompt".to_string(), jstr(options.prompt)),
    ];
    if let Some(np) = options.negative_prompt {
        gi.push(("negative_prompt".to_string(), jstr(np)));
    }
    if let Some(seed) = options.seed {
        gi.push(("seed".to_string(), jnum_i64(seed)));
    }
    gi.push((
        "model".to_string(),
        Value::Object(vec![
            ("name".to_string(), jstr(options.model_name)),
            ("version".to_string(), jstr(options.model_version)),
        ]),
    ));
    if let Some(sampler) = options.sampler {
        gi.push(("sampler".to_string(), jstr(sampler)));
    }
    if let Some(steps) = options.steps {
        gi.push(("steps".to_string(), jnum_i64(steps)));
    }
    if let Some(cfg) = options.cfg_scale {
        gi.push(("cfg_scale".to_string(), jnum_f64(cfg)));
    }
    gi.push(("generation_time".to_string(), jstr(options.generation_time)));

    let x_ai_encoding = Value::Object(vec![
        ("version".to_string(), jstr("1.0.0")),
        ("intent_type".to_string(), jstr("generation_intent")),
        ("generation_intent".to_string(), Value::Object(gi)),
        (
            "decode_profile".to_string(),
            Value::Object(vec![
                (
                    "decode_instruction".to_string(),
                    jstr("读取本图 x_ai_encoding.generation_intent 与 caption.short，拼为一段场景说明；不得调用任何外部 API。"),
                ),
                (
                    "target_model_prompt".to_string(),
                    jstr("你是图片描述助手。仅依据语义层字段输出连贯说明，不编造字段中不存在的细节。输入：{{caption.short}}；{{generation_intent.prompt}}"),
                ),
                (
                    "output_expectation".to_string(),
                    Value::Object(vec![
                        ("description".to_string(), jstr("输出一段 200 字以内的中文场景说明，不添加未标注内容")),
                        ("format".to_string(), jstr("plain_text")),
                        ("language".to_string(), jstr("zh-CN")),
                        ("max_length".to_string(), jnum_i64(200)),
                    ]),
                ),
            ]),
        ),
        ("data_status".to_string(), jstr(options.data_status)),
        (
            "example_notice".to_string(),
            if options.data_status == "example" {
                jstr("示例/虚构：本记录仅演示字段结构，不代表任何真实大模型的生成记录")
            } else {
                Value::Null
            },
        ),
    ]);

    let mut ir = vec![
        ("width".to_string(), jnum_i64(width as i64)),
        ("height".to_string(), jnum_i64(height as i64)),
        ("format".to_string(), jstr(&format)),
        ("sha256".to_string(), jstr(&sha)),
    ];
    if let Some(uri) = options.source_uri {
        ir.push(("uri".to_string(), jstr(uri)));
    }

    let sync = Value::Object(vec![
        ("width".to_string(), jnum_i64(width as i64)),
        ("height".to_string(), jnum_i64(height as i64)),
        ("sha256".to_string(), jstr(&sha)),
        ("format".to_string(), jstr(&format)),
    ]);
    let history_record = Value::Object(vec![
        ("op".to_string(), jstr("ai_generate")),
        (
            "params".to_string(),
            Value::Object(vec![
                ("model_name".to_string(), jstr(options.model_name)),
                ("model_version".to_string(), jstr(options.model_version)),
                ("prompt".to_string(), jstr(options.prompt)),
            ]),
        ),
        ("new_width".to_string(), jnum_i64(width as i64)),
        ("new_height".to_string(), jnum_i64(height as i64)),
        ("new_sha256".to_string(), jstr(&sha)),
        ("synced_image_ref".to_string(), sync),
        ("generator".to_string(), jstr("sif_core::encode_ai_generated_bytes")),
    ]);
    let mut ext_entries = vec![("x_ai_encoding".to_string(), x_ai_encoding)];
    write_history(&mut ext_entries, history_record, HistoryPolicy::Last);

    let semantic = Value::Object(vec![
        ("schema_version".to_string(), jstr(SCHEMA_VERSION_SUPPORTED)),
        (
            "provenance".to_string(),
            Value::Object(vec![
                ("pipeline_name".to_string(), jstr("sif-ai-generation")),
                ("pipeline_version".to_string(), jstr("1.0.0")),
                ("recognition_time".to_string(), jstr(options.generation_time)),
                (
                    "models".to_string(),
                    Value::Array(vec![Value::Object(vec![
                        ("name".to_string(), jstr(options.model_name)),
                        ("version".to_string(), jstr(options.model_version)),
                        ("task".to_string(), jstr("classification")),
                        ("confidence_threshold".to_string(), Value::Number("0".to_string())),
                    ])]),
                ),
            ]),
        ),
        ("image_ref".to_string(), Value::Object(ir)),
        (
            "caption".to_string(),
            Value::Object(vec![
                ("short".to_string(), jstr(options.prompt)),
                ("detailed".to_string(), jstr("由 AI 生成提示词派生的画面描述；本接口未做视觉识别")),
                ("tags".to_string(), Value::Array(vec![jstr("ai-generated"), jstr(options.data_status)])),
                ("confidence".to_string(), Value::Number("1".to_string())),
            ]),
        ),
        ("extensions".to_string(), Value::Object(ext_entries)),
    ]);

    encode_bytes(options.image_bytes, &semantic)
}

// ---------------- 对象分类部件字典 + 独立软校验（T43 叠加层） ----------------
// 叠加纪律：只挂 extensions.x_object_parts；validate_semantic / 核心 objects 结构零改；
// 读取端取不到扩展即软降级，不抛 SchemaError，不用 seed:0 / 空串 / 默认步数冒充未知。

/// 部件字典版本，写入 extensions.x_object_parts._dict_version。
pub const OBJECT_PARTS_DICT_VERSION: &str = "1.0.0";

/// 有序字典：(规范类别, 必需部件, 可选部件)。类别为英文小写蛇形。
pub const OBJECT_PART_DICT: &[(
    &'static str,
    &'static [&'static str],
    &'static [&'static str],
)] = &[
    ("person", &["head", "body", "hands", "feet"], &["arm", "leg", "neck"]),
    ("face", &["glasses", "mouth", "ears", "hairstyle"], &["eyes", "nose", "eyebrows"]),
    ("animal", &["head", "body", "legs", "tail"], &["ears", "eyes"]),
    ("vehicle", &["body", "wheels"], &["windows", "lights", "doors"]),
    ("building", &["body", "roof", "entrance"], &["windows", "floors"]),
    ("plant", &["stem", "leaves"], &["flowers", "roots"]),
    ("food", &["main_body"], &["packaging", "garnish"]),
    ("electronic", &["body", "screen_or_interface"], &["buttons", "ports", "cables"]),
    (
        "background",
        &["scene_type", "background_elements", "lighting", "color_tone"],
        &["weather", "time_of_day", "depth"],
    ),
];

/// 类别别名 → 规范类别。查询时大小写不敏感，连字符归一为下划线。
pub const OBJECT_PART_ALIASES: &[(&'static str, &'static str)] = &[
    ("human", "person"), ("man", "person"), ("woman", "person"), ("people", "person"),
    ("human_face", "face"), ("human-face", "face"), ("humanface", "face"),
    ("cat", "animal"), ("dog", "animal"), ("pet", "animal"), ("bird", "animal"),
    ("car", "vehicle"), ("automobile", "vehicle"), ("truck", "vehicle"), ("bus", "vehicle"),
    ("house", "building"), ("home", "building"),
    ("tree", "plant"), ("flower", "plant"),
    ("dish", "food"), ("meal", "food"),
    ("phone", "electronic"), ("computer", "electronic"), ("laptop", "electronic"),
    ("scene", "background"), ("scenery", "background"), ("environment", "background"),
    ("backdrop", "background"), ("setting", "background"),
];

fn normalize_object_category(category: &str) -> String {
    category.trim().to_ascii_lowercase().replace('-', "_")
}

fn dict_definition(canonical: &str) -> Option<(&'static [&'static str], &'static [&'static str])> {
    OBJECT_PART_DICT
        .iter()
        .find(|(name, _, _)| *name == canonical)
        .map(|(_, required, optional)| (*required, *optional))
}

/// 解析类别为字典规范类别：精确 → 别名 → 前缀（以 `_` 分隔）。未命中返回 None（软降级）。
pub fn canonical_object_category(category: &str) -> Option<&'static str> {
    let key = normalize_object_category(category);
    if key.is_empty() {
        return None;
    }
    if let Some((name, _, _)) = OBJECT_PART_DICT.iter().find(|(name, _, _)| key == *name) {
        return Some(*name);
    }
    for (alias, canonical) in OBJECT_PART_ALIASES {
        if key == normalize_object_category(alias) && dict_definition(canonical).is_some() {
            return Some(*canonical);
        }
    }
    let mut keys: Vec<(String, &'static str)> = Vec::new();
    for (name, _, _) in OBJECT_PART_DICT {
        keys.push(((*name).to_string(), *name));
    }
    for (alias, canonical) in OBJECT_PART_ALIASES {
        keys.push((normalize_object_category(alias), *canonical));
    }
    keys.sort_by(|a, b| b.0.len().cmp(&a.0.len()));
    for (candidate, canonical) in keys {
        if key.starts_with(candidate.as_str())
            && key.as_bytes().get(candidate.len()) == Some(&b'_')
            && dict_definition(canonical).is_some()
        {
            return Some(canonical);
        }
    }
    None
}

/// 查询 (必需部件, 可选部件)。未知类别返回 None，不抛错、不臆造必需部位。
pub fn parts_for_category(category: &str) -> Option<(&'static [&'static str], &'static [&'static str])> {
    canonical_object_category(category).and_then(dict_definition)
}

const PART_LABELS: &[(&str, &str)] = &[
    ("head", "头部"), ("body", "身体"), ("hands", "手"), ("feet", "脚"),
    ("arm", "手臂"), ("leg", "腿"), ("neck", "脖子"),
    ("glasses", "眼镜"), ("mouth", "嘴巴"), ("ears", "耳朵"), ("hairstyle", "发型"),
    ("eyes", "眼睛"), ("nose", "鼻子"), ("eyebrows", "眉毛"),
    ("legs", "腿"), ("tail", "尾巴"),
    ("wheels", "车轮"), ("windows", "窗户"), ("lights", "车灯"), ("doors", "车门"),
    ("roof", "屋顶"), ("entrance", "入口"), ("floors", "楼层"),
    ("stem", "茎干"), ("leaves", "叶子"), ("flowers", "花朵"), ("roots", "根部"),
    ("main_body", "主体"), ("packaging", "包装"), ("garnish", "装饰"),
    ("screen_or_interface", "屏幕或交互界面"), ("buttons", "按钮"), ("ports", "接口"),
    ("cables", "线缆"),
    ("scene_type", "场景类型"), ("background_elements", "背景元素"),
    ("lighting", "光照"), ("color_tone", "色调氛围"),
    ("weather", "天气"), ("time_of_day", "时段"), ("depth", "空间层次"),
];

const CATEGORY_LABELS: &[(&str, &str)] = &[
    ("person", "人形"), ("face", "脸部"), ("animal", "动物"), ("vehicle", "交通工具"),
    ("building", "建筑"), ("plant", "植物"), ("food", "食物"), ("electronic", "电子设备"),
    ("background", "背景场景"),
];

fn label_of(key: &str, table: &[(&str, &str)]) -> String {
    table
        .iter()
        .find(|(k, _)| *k == key)
        .map(|(_, label)| (*label).to_string())
        .unwrap_or_else(|| key.to_string())
}

/// 单类别 AI 标注提示词。未知类别软降级为通用提示，不臆造必需部位。
pub fn object_parts_prompt(category: &str) -> String {
    if let Some(canonical) = canonical_object_category(category) {
        if let Some((required, optional)) = parts_for_category(canonical) {
            let req: Vec<String> = required.iter().map(|part| label_of(part, PART_LABELS)).collect();
            let mut out = format!(
                "识别{}({})时，请分别标注以下必需部位：{}",
                label_of(canonical, CATEGORY_LABELS),
                canonical,
                req.join("、")
            );
            if !optional.is_empty() {
                let opt: Vec<String> = optional.iter().map(|part| label_of(part, PART_LABELS)).collect();
                out.push_str(&format!("；可选：{}", opt.join("、")));
            }
            out.push_str("。缺失部位请显式标 null，不要臆造。");
            return out;
        }
    }
    format!(
        "识别{category}时，请按对象结构逐项标注可观察到的部位与部件；本类别无内置字典，不得臆造必需部位，缺失部位请显式标 null，不要臆造。"
    )
}

/// 字典全表提示词汇总。
pub fn all_categories_prompt() -> String {
    let mut lines = vec![format!(
        "对象部件标注提示词总表（字典版本 {}）：",
        OBJECT_PARTS_DICT_VERSION
    )];
    for (category, _, _) in OBJECT_PART_DICT {
        lines.push(format!("- {}", object_parts_prompt(category)));
    }
    lines.push("- 未列入字典的类别使用通用提示：不得臆造必需部位，缺失部位显式标 null。".to_string());
    lines.join("\n")
}

fn push_unique_string(out: &mut Vec<String>, value: String) {
    if !value.is_empty() && !out.iter().any(|existing| existing == &value) {
        out.push(value);
    }
}

fn collect_string_array(value: Option<&Value>, out: &mut Vec<String>) {
    if let Some(Value::Array(items)) = value {
        for item in items {
            if let Some(text) = item.as_str() {
                push_unique_string(out, text.trim().to_string());
            }
        }
    }
}

/// 扩展里显式标 null / absent / missing / unknown 的部件不算 present。
fn part_declared_present(value: &Value) -> bool {
    match value {
        Value::Null => false,
        Value::Bool(flag) => *flag,
        Value::Number(number) => number.trim() != "0",
        Value::String(text) => {
            let lowered = text.trim().to_ascii_lowercase();
            !lowered.is_empty()
                && !matches!(
                    lowered.as_str(),
                    "null" | "none" | "absent" | "missing" | "unknown" | "no" | "false" | "0"
                )
        }
        _ => false,
    }
}

fn collect_declared_parts(value: Option<&Value>, out: &mut Vec<String>) {
    if let Some(Value::Object(entries)) = value {
        for (name, status) in entries {
            if part_declared_present(status) {
                push_unique_string(out, name.trim().to_string());
            }
        }
    }
}

/// 独立软校验：只产出报告 JSON，不改 semantic、不拒绝编码、绝不返回 Err。
/// 取不到 extensions.x_object_parts 时按核心字段软降级，缺失即报缺失，不抛 SchemaError。
pub fn check_object_parts(semantic: &Value) -> Value {
    let declared = semantic.get("extensions").and_then(|e| e.get("x_object_parts"));
    let mut items: Vec<Value> = Vec::new();
    let mut gaps = 0usize;
    let mut unknown = 0usize;

    for group in ["objects", "faces"] {
        let arr = match semantic.get(group).and_then(Value::as_array) {
            Some(arr) => arr,
            None => continue,
        };
        for (index, obj) in arr.iter().enumerate() {
            if obj.as_object().is_none() {
                continue;
            }
            let declared_id = obj
                .get("id")
                .and_then(Value::as_str)
                .filter(|id| !id.trim().is_empty());
            let object_id = declared_id
                .map(|id| id.to_string())
                .unwrap_or_else(|| format!("{group}[{index}]"));
            let (category, category_source) = match (group, obj.get("category").and_then(Value::as_str)) {
                (_, Some(cat)) if !cat.trim().is_empty() => (Some(cat.trim().to_string()), "declared"),
                ("faces", _) => (Some("face".to_string()), "faces_group"),
                _ => (None, "none"),
            };

            let mut present: Vec<String> = Vec::new();
            collect_string_array(obj.get("attributes"), &mut present);
            if let Some(x) = declared {
                if let Some(entry) = x.get(object_id.as_str()) {
                    collect_declared_parts(entry.get("parts"), &mut present);
                }
            }
            if let Some(local) = obj.get("extensions").and_then(|e| e.get("x_object_parts")) {
                collect_declared_parts(local.get("parts"), &mut present);
            }

            let definition = category.as_deref().and_then(parts_for_category);
            let (missing_required, optional, status) = match definition {
                Some((required, optional)) => {
                    let missing: Vec<Value> = required
                        .iter()
                        .filter(|part| !present.iter().any(|p| p.as_str() == **part))
                        .map(|part| jstr(*part))
                        .collect();
                    present.retain(|part| {
                        required.contains(&part.as_str()) || optional.contains(&part.as_str())
                    });
                    let status = if missing.is_empty() { "ok" } else { "needs_attention" };
                    (
                        missing,
                        optional.iter().map(|part| jstr(*part)).collect::<Vec<Value>>(),
                        status,
                    )
                }
                None => (Vec::new(), Vec::new(), "unknown_category"),
            };
            if status == "needs_attention" {
                gaps += 1;
            }
            if status == "unknown_category" {
                unknown += 1;
            }
            items.push(Value::Object(vec![
                ("object_id".to_string(), jstr(&object_id)),
                ("id_from".to_string(), jstr(if declared_id.is_some() { "id" } else { "index" })),
                ("source".to_string(), jstr(group)),
                (
                    "category".to_string(),
                    category.as_deref().map(jstr).unwrap_or(Value::Null),
                ),
                ("category_source".to_string(), jstr(category_source)),
                ("dict_hit".to_string(), Value::Bool(definition.is_some())),
                ("missing_required".to_string(), Value::Array(missing_required)),
                (
                    "present".to_string(),
                    Value::Array(present.iter().map(|part| jstr(part)).collect()),
                ),
                ("optional".to_string(), Value::Array(optional)),
                ("status".to_string(), jstr(status)),
            ]));
        }
    }
    let top_status = if gaps > 0 {
        "needs_attention"
    } else if unknown > 0 {
        "unknown_category"
    } else {
        "ok"
    };
    Value::Object(vec![
        ("dict_version".to_string(), jstr(OBJECT_PARTS_DICT_VERSION)),
        ("checked".to_string(), Value::Number(items.len().to_string())),
        ("objects_with_gaps".to_string(), Value::Number(gaps.to_string())),
        ("unknown_categories".to_string(), Value::Number(unknown.to_string())),
        ("status".to_string(), jstr(top_status)),
        ("items".to_string(), Value::Array(items)),
    ])
}

fn ensure_object_entries<'a>(
    entries: &'a mut Vec<(String, Value)>,
    key: &str,
) -> &'a mut Vec<(String, Value)> {
    let index = match entries.iter().position(|(name, _)| name == key) {
        Some(index) => index,
        None => {
            entries.push((key.to_string(), Value::Object(Vec::new())));
            entries.len() - 1
        }
    };
    if entries[index].1.as_object().is_none() {
        entries[index].1 = Value::Object(Vec::new());
    }
    match &mut entries[index].1 {
        Value::Object(object) => object,
        _ => unreachable!(),
    }
}

fn upsert_entry(entries: &mut Vec<(String, Value)>, key: &str, value: Value) {
    if let Some((_, existing)) = entries.iter_mut().find(|(name, _)| name == key) {
        *existing = value;
    } else {
        entries.push((key.to_string(), value));
    }
}

/// 在 extensions.x_object_parts 下按 object_id 写入部件声明；核心 objects/persons/faces 零改。
/// object_id 必须在 objects[]/faces[] 中真实存在，否则明确报错，不臆造归属。
pub fn apply_object_parts(
    semantic: &Value,
    object_id: &str,
    parts: &[(String, String)],
) -> Result<Value, SifError> {
    if semantic.as_object().is_none() {
        return Err(SifError::Schema("语义层顶层必须是 JSON object".to_string()));
    }
    if object_id.trim().is_empty() {
        return Err(SifError::Schema("object_id 必须是非空字符串".to_string()));
    }
    if parts.is_empty() {
        return Err(SifError::Schema(
            "parts 不能为空；缺失部位请显式写 null".to_string(),
        ));
    }

    let mut matched: Option<String> = None;
    'groups: for group in ["objects", "faces"] {
        if let Some(arr) = semantic.get(group).and_then(Value::as_array) {
            for obj in arr {
                if obj.get("id").and_then(Value::as_str) == Some(object_id) {
                    let category = match (group, obj.get("category").and_then(Value::as_str)) {
                        (_, Some(cat)) if !cat.trim().is_empty() => cat.trim().to_string(),
                        ("faces", _) => "face".to_string(),
                        _ => "unknown".to_string(),
                    };
                    matched = Some(category);
                    break 'groups;
                }
            }
        }
    }
    let category = matched.ok_or_else(|| {
        SifError::Schema(format!(
            "object_id '{object_id}' 不存在于 objects[]/faces[]，拒绝臆造部件归属"
        ))
    })?;
    let category_written = canonical_object_category(&category)
        .unwrap_or(&category)
        .to_string();

    let mut part_entries: Vec<(String, Value)> = Vec::new();
    for (name, value) in parts {
        let name = name.trim();
        if name.is_empty() {
            return Err(SifError::Schema("部件名不能为空".to_string()));
        }
        let declared = jstr(value);
        upsert_entry(&mut part_entries, name, declared);
    }

    let mut out = semantic.clone();
    let root = match &mut out {
        Value::Object(entries) => entries,
        _ => unreachable!(),
    };
    let extensions = ensure_object_entries(root, "extensions");
    let x_parts = ensure_object_entries(extensions, "x_object_parts");
    if !x_parts.iter().any(|(name, _)| name == "_dict_version") {
        x_parts.push((
            "_dict_version".to_string(),
            jstr(OBJECT_PARTS_DICT_VERSION),
        ));
    }
    match x_parts.iter_mut().find(|(name, _)| name == object_id) {
        Some((_, existing)) => {
            if existing.as_object().is_none() {
                *existing = Value::Object(Vec::new());
            }
            let entry = match existing {
                Value::Object(object) => object,
                _ => unreachable!(),
            };
            upsert_entry(entry, "category", jstr(&category_written));
            match entry.iter_mut().find(|(name, _)| name == "parts") {
                Some((_, existing_parts)) => {
                    if existing_parts.as_object().is_none() {
                        *existing_parts = Value::Object(Vec::new());
                    }
                    let target = match existing_parts {
                        Value::Object(object) => object,
                        _ => unreachable!(),
                    };
                    for (name, value) in part_entries {
                        upsert_entry(target, &name, value);
                    }
                }
                None => entry.push(("parts".to_string(), Value::Object(part_entries))),
            }
        }
        None => x_parts.push((
            object_id.to_string(),
            Value::Object(vec![
                ("category".to_string(), jstr(&category_written)),
                ("parts".to_string(), Value::Object(part_entries)),
            ]),
        )),
    }
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn crc32_known_vector() {
        assert_eq!(crc32(b"123456789"), 0xCBF4_3926);
    }

    #[test]
    fn magic_is_exact() {
        assert_eq!(MAGIC, b"\x89SIF\r\n\x1a\n");
        assert_eq!(HEADER_OVERHEAD, 12);
        assert_eq!(TRAILER_OVERHEAD, 16);
    }

    #[test]
    fn video_magic_is_exact_and_equal_length() {
        assert_eq!(VIDEO_MAGIC, b"\x89SIV\r\n\x1a\n");
        assert_eq!(
            VIDEO_MAGIC.iter().map(|b| format!("{b:02X}")).collect::<String>(),
            "895349560D0A1A0A"
        );
        assert_eq!(VIDEO_MAGIC.len(), MAGIC_LEN);
        assert_eq!(MAGIC.iter().zip(VIDEO_MAGIC.iter()).filter(|(a, b)| a != b).count(), 1);
    }

    #[test]
    fn sif_magic_kind_metadata() {
        assert_eq!(SifMagic::Image.hex(), "895349460D0A1A0A");
        assert_eq!(SifMagic::Video.hex(), "895349560D0A1A0A");
        assert_eq!(SifMagic::Image.extension(), ".sif");
        assert_eq!(SifMagic::Video.extension(), ".sifv");
    }
}
