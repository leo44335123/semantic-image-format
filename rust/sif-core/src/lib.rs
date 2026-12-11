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

// ---------------- SVG bridge (T45, additive) ----------------
// 定位：SVG 只是 SIF 语义的「可视化交换层」，绝不替换 trailer JSON。
// 零外部依赖：手写最小 XML 扫描 + 手写 base64 + 既有 json::Value。
// 叠加纪律：不改 validate_semantic、不改核心 codec；取不到可选扩展走软降级，
// 必备字段缺失 / 数字非法一律 SifError::Schema，不臆造 seed:0 / 空串 / 默认值。

/// SVG 导出选项。`exported_at` 由调用方用 `date -Iseconds` 实取；None 时库内实取。
#[derive(Clone, Copy, Debug)]
pub struct SvgExportOptions<'a> {
    /// 是否把底图以 `data:image/...;base64,...` 内嵌为 `<image id="sif_base">`。
    pub embed_image: bool,
    /// ISO8601 带时区时间戳；None = 库内调用 `date -Iseconds` 实取（禁止硬编码）。
    pub exported_at: Option<&'a str>,
}

impl<'a> Default for SvgExportOptions<'a> {
    fn default() -> Self {
        Self { embed_image: false, exported_at: None }
    }
}

/// SVG 导入选项。`imported_at` 由调用方用 `date -Iseconds` 实取；None 时库内实取。
#[derive(Clone, Copy, Debug)]
pub struct SvgImportOptions<'a> {
    /// 无显式底图时，是否允许从 `<image id="sif_base">` 的 data URI 提取底图。
    /// CLI 的 `--no-embed` 即把本字段置 false。
    pub embed_image: bool,
    /// ISO8601 带时区时间戳；None = 库内调用 `date -Iseconds` 实取。
    pub imported_at: Option<&'a str>,
    /// 是否核对 `image_ref.data-sha256` 与实际底图 SHA256（默认 false，按语义原值写回）。
    pub verify_image_sha256: bool,
}

impl<'a> Default for SvgImportOptions<'a> {
    fn default() -> Self {
        Self { embed_image: true, imported_at: None, verify_image_sha256: false }
    }
}

fn svg_now() -> Result<String, SifError> {
    let out = std::process::Command::new("date")
        .arg("-Iseconds")
        .output()
        .map_err(|e| SifError::Schema(format!("无法实取系统时间（{e}）；请显式传入时间戳")))?;
    if !out.status.success() {
        return Err(SifError::Schema("date -Iseconds 执行失败；请显式传入时间戳".to_string()));
    }
    let text = String::from_utf8_lossy(&out.stdout).trim().to_string();
    if text.is_empty() || !text.contains('T') {
        return Err(SifError::Schema("date -Iseconds 返回值不是 ISO8601；请显式传入时间戳".to_string()));
    }
    Ok(text)
}

fn svg_xml_escape(input: &str) -> String {
    let mut out = String::with_capacity(input.len());
    for ch in input.chars() {
        match ch {
            '&' => out.push_str("&amp;"),
            '<' => out.push_str("&lt;"),
            '>' => out.push_str("&gt;"),
            '"' => out.push_str("&quot;"),
            '\'' => out.push_str("&apos;"),
            _ => out.push(ch),
        }
    }
    out
}

fn svg_decode_entities(input: &str) -> String {
    let mut out = String::with_capacity(input.len());
    let mut pos = 0usize;
    while pos < input.len() {
        if input.as_bytes()[pos] == b'&' {
            if let Some(rel) = input[pos + 1..].find(';') {
                let end = pos + 1 + rel;
                let entity = &input[pos + 1..end];
                let decoded = match entity {
                    "amp" => Some('&'),
                    "lt" => Some('<'),
                    "gt" => Some('>'),
                    "quot" => Some('"'),
                    "apos" => Some('\''),
                    other => {
                        if let Some(hex) = other.strip_prefix("#x").or_else(|| other.strip_prefix("#X")) {
                            u32::from_str_radix(hex, 16).ok().and_then(char::from_u32)
                        } else if let Some(dec) = other.strip_prefix('#') {
                            dec.parse::<u32>().ok().and_then(char::from_u32)
                        } else {
                            None
                        }
                    }
                };
                if let Some(ch) = decoded {
                    out.push(ch);
                    pos = end + 1;
                    continue;
                }
            }
        }
        let ch = input[pos..].chars().next().unwrap();
        out.push(ch);
        pos += ch.len_utf8();
    }
    out
}

/// 最短十进制（12 位小数封顶，去尾零）：坐标差 x1-x0 的规范化写法。
/// 保证 0.17/0.8 这类常见坐标在 x1 = x + width 反解后仍得到原 lexeme。
fn svg_canon_num(value: f64) -> String {
    if value == 0.0 {
        return "0".to_string();
    }
    let mut text = format!("{value:.12}");
    while text.ends_with('0') {
        text.pop();
    }
    if text.ends_with('.') {
        text.pop();
    }
    if text == "-0" {
        text = "0".to_string();
    }
    text
}

/// 校验数字字符串并保留 lexeme：NaN/Inf/非数字全部拒绝。
fn svg_num(lexeme: &str, path: &str) -> Result<(f64, String), SifError> {
    let text = lexeme.trim();
    let value = text.parse::<f64>().map_err(|_| {
        SifError::Schema(format!("{path} 不是合法数字：{lexeme}"))
    })?;
    if !value.is_finite() {
        return Err(SifError::Schema(format!("{path} 不能是 NaN/Inf：{lexeme}")));
    }
    Ok((value, text.to_string()))
}

fn svg_value_lexeme(value: &Value) -> Option<&str> {
    match value {
        Value::Number(text) => Some(text.as_str()),
        _ => None,
    }
}

fn svg_num_from_value(value: Option<&Value>, path: &str) -> Result<(f64, String), SifError> {
    let lexeme = value.and_then(svg_value_lexeme).ok_or_else(|| {
        SifError::Schema(format!("{path} 必须是 JSON number（保留原始 lexeme）"))
    })?;
    svg_num(lexeme, path)
}

#[derive(Debug, Clone)]
struct SvgElement {
    tag: String,
    attrs: Vec<(String, String)>,
    text: String,
}

impl SvgElement {
    /// 先按原名取，再按 `data-{key}` 取：SVG 桥接内部既读几何属性 x/y/width/height，
    /// 也读 data-* 语义属性；这样两类都能用同一短名访问，且几何属性优先。
    fn attr(&self, key: &str) -> Option<&str> {
        if let Some(value) = self.attrs.iter().find(|(k, _)| k == key) {
            return Some(value.1.as_str());
        }
        if key.starts_with("data-") {
            return None;
        }
        let data_key = format!("data-{key}");
        self.attrs.iter().find(|(k, _)| k == &data_key).map(|(_, v)| v.as_str())
    }

    fn attr_req<'a>(&'a self, key: &str, path: &str) -> Result<&'a str, SifError> {
        self.attr(key).filter(|v| !v.trim().is_empty()).ok_or_else(|| {
            SifError::Schema(format!("{path} 缺少 data-{key} 属性"))
        })
    }
}

fn svg_local_name(raw: &str) -> String {
    raw.trim().rsplit(':').next().unwrap_or("").to_string()
}

fn svg_read_quoted(input: &str, pos: &mut usize) -> Result<String, SifError> {
    let bytes = input.as_bytes();
    let quote = *bytes.get(*pos).ok_or_else(|| SifError::Schema("属性值缺少起始引号".to_string()))?;
    if quote != b'\'' && quote != b'"' {
        return Err(SifError::Schema("属性值必须用单引号或双引号包裹".to_string()));
    }
    *pos += 1;
    let start = *pos;
    while *pos < bytes.len() && bytes[*pos] != quote {
        *pos += 1;
    }
    if *pos >= bytes.len() {
        return Err(SifError::Schema("属性值引号未闭合".to_string()));
    }
    let raw = &input[start..*pos];
    *pos += 1;
    Ok(svg_decode_entities(raw))
}

fn svg_parse_start_tag(input: &str, pos: &mut usize) -> Result<(SvgElement, bool), SifError> {
    let bytes = input.as_bytes();
    let start = *pos;
    while *pos < bytes.len()
        && !matches!(bytes[*pos], b' ' | b'\t' | b'\r' | b'\n' | b'/' | b'>')
    {
        *pos += 1;
    }
    if *pos == start {
        return Err(SifError::Schema("SVG 标签名为空".to_string()));
    }
    let tag = svg_local_name(&input[start..*pos]);
    let mut attrs: Vec<(String, String)> = Vec::new();
    let mut self_closing = false;
    loop {
        while *pos < bytes.len() && bytes[*pos].is_ascii_whitespace() {
            *pos += 1;
        }
        if *pos >= bytes.len() {
            return Err(SifError::Schema(format!("标签 <{tag}> 未闭合")));
        }
        match bytes[*pos] {
            b'>' => {
                *pos += 1;
                break;
            }
            b'/' => {
                self_closing = true;
                *pos += 1;
                while *pos < bytes.len() && bytes[*pos].is_ascii_whitespace() {
                    *pos += 1;
                }
                if *pos >= bytes.len() || bytes[*pos] != b'>' {
                    return Err(SifError::Schema(format!("自闭合标签 <{tag}> 缺少 '>'")));
                }
                *pos += 1;
                break;
            }
            _ => {
                let attr_start = *pos;
                while *pos < bytes.len()
                    && !matches!(bytes[*pos], b'=' | b' ' | b'\t' | b'\r' | b'\n' | b'>' | b'/')
                {
                    *pos += 1;
                }
                if attr_start == *pos {
                    *pos += 1;
                    continue;
                }
                let key = svg_local_name(&input[attr_start..*pos]);
                while *pos < bytes.len() && bytes[*pos].is_ascii_whitespace() {
                    *pos += 1;
                }
                let value = if *pos < bytes.len() && bytes[*pos] == b'=' {
                    *pos += 1;
                    while *pos < bytes.len() && bytes[*pos].is_ascii_whitespace() {
                        *pos += 1;
                    }
                    svg_read_quoted(input, pos)?
                } else {
                    String::new()
                };
                attrs.push((key, value));
            }
        }
    }
    Ok((SvgElement { tag, attrs, text: String::new() }, self_closing))
}

/// 最小 XML 扫描：跳过声明/注释/DOCTYPE/CDATA，提取标签、属性与文本；
/// 检查标签闭合与配对。返回（元素列表, 首个开始标签名）。不做通用 XML 校验。
fn svg_parse_elements(input: &str) -> Result<(Vec<SvgElement>, String), SifError> {
    let bytes = input.as_bytes();
    let mut out: Vec<SvgElement> = Vec::new();
    let mut stack: Vec<SvgElement> = Vec::new();
    let mut root: Option<String> = None;
    let mut pos = 0usize;
    while pos < bytes.len() {
        if bytes[pos] != b'<' {
            let start = pos;
            while pos < bytes.len() && bytes[pos] != b'<' {
                pos += 1;
            }
            if let Some(top) = stack.last_mut() {
                top.text.push_str(&svg_decode_entities(&input[start..pos]));
            }
            continue;
        }
        if input[pos..].starts_with("<!--") {
            let rel = input[pos + 4..].find("-->")
                .ok_or_else(|| SifError::Schema("XML 注释未闭合".to_string()))?;
            pos += 4 + rel + 3;
            continue;
        }
        if input[pos..].starts_with("<![CDATA[") {
            let rel = input[pos + 9..].find("]]>")
                .ok_or_else(|| SifError::Schema("CDATA 未闭合".to_string()))?;
            let raw = &input[pos + 9..pos + 9 + rel];
            if let Some(top) = stack.last_mut() {
                top.text.push_str(raw);
            }
            pos += 9 + rel + 3;
            continue;
        }
        if input[pos..].starts_with("<?") {
            let rel = input[pos + 2..].find("?>")
                .ok_or_else(|| SifError::Schema("XML 声明未闭合".to_string()))?;
            pos += 2 + rel + 2;
            continue;
        }
        if input[pos..].starts_with("<!") {
            let rel = input[pos + 2..].find('>')
                .ok_or_else(|| SifError::Schema("XML 指令未闭合".to_string()))?;
            pos += 2 + rel + 1;
            continue;
        }
        if input[pos..].starts_with("</") {
            pos += 2;
            let start = pos;
            while pos < bytes.len() && bytes[pos] != b'>' {
                pos += 1;
            }
            if pos >= bytes.len() {
                return Err(SifError::Schema("结束标签缺少 '>'".to_string()));
            }
            let name = svg_local_name(input[start..pos].trim());
            pos += 1;
            let closed = stack.pop()
                .ok_or_else(|| SifError::Schema(format!("多余的结束标签 </{name}>")))?;
            if closed.tag != name {
                return Err(SifError::Schema(format!(
                    "标签不匹配：<{}> 对 </{name}>", closed.tag
                )));
            }
            out.push(closed);
            continue;
        }
        pos += 1;
        let (element, self_closing) = svg_parse_start_tag(input, &mut pos)?;
        if root.is_none() {
            root = Some(element.tag.clone());
        }
        if self_closing {
            out.push(element);
        } else {
            stack.push(element);
        }
    }
    if let Some(top) = stack.last() {
        return Err(SifError::Schema(format!("SVG 存在未闭合标签 <{}>", top.tag)));
    }
    let root = root.ok_or_else(|| SifError::Schema("SVG 文档没有任何元素".to_string()))?;
    Ok((out, root))
}

fn svg_base64_encode(data: &[u8]) -> String {
    const ALPHABET: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut out = String::with_capacity((data.len() + 2) / 3 * 4);
    let mut i = 0usize;
    while i + 3 <= data.len() {
        let n = ((data[i] as u32) << 16) | ((data[i + 1] as u32) << 8) | (data[i + 2] as u32);
        out.push(ALPHABET[((n >> 18) & 63) as usize] as char);
        out.push(ALPHABET[((n >> 12) & 63) as usize] as char);
        out.push(ALPHABET[((n >> 6) & 63) as usize] as char);
        out.push(ALPHABET[(n & 63) as usize] as char);
        i += 3;
    }
    let rest = data.len() - i;
    if rest == 1 {
        let n = (data[i] as u32) << 16;
        out.push(ALPHABET[((n >> 18) & 63) as usize] as char);
        out.push(ALPHABET[((n >> 12) & 63) as usize] as char);
        out.push_str("==");
    } else if rest == 2 {
        let n = ((data[i] as u32) << 16) | ((data[i + 1] as u32) << 8);
        out.push(ALPHABET[((n >> 18) & 63) as usize] as char);
        out.push(ALPHABET[((n >> 12) & 63) as usize] as char);
        out.push(ALPHABET[((n >> 6) & 63) as usize] as char);
        out.push('=');
    }
    out
}

fn svg_base64_decode(input: &str) -> Result<Vec<u8>, SifError> {
    fn val(byte: u8) -> Option<u8> {
        match byte {
            b'A'..=b'Z' => Some(byte - b'A'),
            b'a'..=b'z' => Some(byte - b'a' + 26),
            b'0'..=b'9' => Some(byte - b'0' + 52),
            b'+' => Some(62),
            b'/' => Some(63),
            _ => None,
        }
    }
    let bytes: Vec<u8> = input.bytes().filter(|b| !b.is_ascii_whitespace()).collect();
    if bytes.iter().any(|&b| val(b).is_none() && b != b'=') {
        return Err(SifError::Schema("内嵌底图的 base64 含非法字符".to_string()));
    }
    let body: Vec<u8> = bytes.iter().copied().filter(|&b| b != b'=').collect();
    if body.len() % 4 == 1 {
        return Err(SifError::Schema("内嵌底图的 base64 长度非法".to_string()));
    }
    let mut out = Vec::with_capacity(body.len() * 3 / 4);
    let (mut buffer, mut bits) = (0u32, 0u32);
    for byte in body {
        buffer = (buffer << 6) | val(byte).unwrap() as u32;
        bits += 6;
        if bits >= 8 {
            bits -= 8;
            out.push((buffer >> bits) as u8);
            buffer &= (1u32 << bits) - 1;
        }
    }
    Ok(out)
}

fn svg_attr_string(element: &SvgElement, key: &str) -> Option<String> {
    element.attr(key).map(|v| v.trim().to_string()).filter(|v| !v.is_empty())
}

fn svg_array_of_strings(value: Option<&Value>) -> String {
    value
        .and_then(Value::as_array)
        .map(|items| {
            items
                .iter()
                .filter_map(Value::as_str)
                .map(|s| s.trim())
                .filter(|s| !s.is_empty() && !s.contains(char::is_whitespace))
                .collect::<Vec<_>>()
                .join(" ")
        })
        .unwrap_or_default()
}

/// 把 bbox_2d.coords_norm 写成 SVG 的 x/y/width/height（0..1 原值，不乘像素）。
fn svg_append_bbox(out: &mut String, value: Option<&Value>, path: &str) -> Result<(), SifError> {
    let arr = value
        .and_then(|v| v.get("coords_norm"))
        .and_then(Value::as_array)
        .ok_or_else(|| SifError::Schema(format!("{path}.coords_norm 必须是 4 个数字的数组")))?;
    if arr.len() != 4 {
        return Err(SifError::Schema(format!("{path}.coords_norm 必须恰好 4 个数字")));
    }
    let mut nums = [0f64; 4];
    let mut lexemes = [String::new(), String::new(), String::new(), String::new()];
    for (index, item) in arr.iter().enumerate() {
        let (number, lexeme) = svg_num_from_value(Some(item), &format!("{path}.coords_norm[{index}]"))?;
        if !(0.0..=1.0).contains(&number) {
            return Err(SifError::Schema(format!("{path}.coords_norm[{index}] 越界（需 0..1）")));
        }
        nums[index] = number;
        lexemes[index] = lexeme;
    }
    if !(nums[0] <= nums[2] && nums[1] <= nums[3]) {
        return Err(SifError::Schema(format!("{path}.coords_norm 顺序非法")));
    }
    out.push_str(&format!(
        " x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\"",
        lexemes[0], lexemes[1],
        svg_canon_num(nums[2] - nums[0]),
        svg_canon_num(nums[3] - nums[1])
    ));
    Ok(())
}

fn svg_append_confidence(out: &mut String, value: Option<&Value>, path: &str) -> Result<(), SifError> {
    let (number, lexeme) = svg_num_from_value(value, path)?;
    if !(0.0..=1.0).contains(&number) {
        return Err(SifError::Schema(format!("{path} 越界（需 0..1）")));
    }
    out.push_str(&format!(" data-confidence=\"{}\"", svg_xml_escape(&lexeme)));
    Ok(())
}

/// SIF → 可视化 SVG。语义层仍是 trailer JSON；SVG 只承载契约字段，不替换 JSON。
pub fn export_svg_bytes(sif_bytes: &[u8], options: &SvgExportOptions<'_>) -> Result<Vec<u8>, SifError> {
    let (image, semantic) = decode_bytes(sif_bytes)?;
    if has_video_semantics(&semantic) {
        return Err(SifError::Schema("SVG 导出只接受图片 .sif，拒绝视频语义".to_string()));
    }
    let schema_version = semantic.get("schema_version").and_then(Value::as_str)
        .filter(|v| !v.is_empty())
        .ok_or_else(|| SifError::Schema("缺少 schema_version，拒绝导出空值 SVG".to_string()))?;
    let caption = semantic.get("caption").ok_or_else(|| SifError::Schema("缺少 caption".to_string()))?;
    let short = caption.get("short").and_then(Value::as_str).filter(|v| !v.trim().is_empty())
        .ok_or_else(|| SifError::Schema("caption.short 必须是非空字符串".to_string()))?;
    let detailed = caption.get("detailed").and_then(Value::as_str).unwrap_or("");
    let provenance = semantic.get("provenance").ok_or_else(|| SifError::Schema("缺少 provenance".to_string()))?;
    let image_ref = semantic.get("image_ref").ok_or_else(|| SifError::Schema("缺少 image_ref".to_string()))?;

    let exported_at = match options.exported_at {
        Some(value) if !value.is_empty() => value.to_string(),
        _ => svg_now()?,
    };
    let payload_sha = sha256_hex(json::dumps(&semantic).as_bytes());
    let embed = options.embed_image;

    let mut out = String::new();
    out.push_str(&format!(
        "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 1 1\" data-sif-schema=\"1\" data-schema-version=\"{}\" data-direction=\"export\" data-exported-at=\"{}\" data-source-sha256=\"{}\" data-embed-image=\"{}\">",
        svg_xml_escape(schema_version),
        svg_xml_escape(&exported_at),
        payload_sha,
        if embed { "true" } else { "false" }
    ));
    out.push_str(&format!("<title>{}</title>", svg_xml_escape(short)));
    out.push_str(&format!(
        "<desc data-confidence=\"{}\" data-tags=\"{}\">{}</desc>",
        svg_xml_escape(
            svg_value_lexeme(caption.get("confidence")
                .ok_or_else(|| SifError::Schema("caption.confidence 必须是 JSON number".to_string()))?)
                .ok_or_else(|| SifError::Schema("caption.confidence 必须是 JSON number".to_string()))?
        ),
        svg_xml_escape(&svg_array_of_strings(caption.get("tags"))),
        svg_xml_escape(detailed)
    ));

    let models = provenance.get("models").and_then(Value::as_array).unwrap_or(&[]);
    let mut model_parts: Vec<String> = Vec::new();
    for (index, model) in models.iter().enumerate() {
        let name = model.get("name").and_then(Value::as_str).unwrap_or("");
        let version = model.get("version").and_then(Value::as_str).unwrap_or("");
        let task = model.get("task").and_then(Value::as_str).unwrap_or("");
        let threshold = model.get("confidence_threshold").and_then(svg_value_lexeme).unwrap_or("0");
        if name.is_empty() || version.is_empty() || task.is_empty() {
            return Err(SifError::Schema(format!(
                "provenance.models[{index}] 的 name/version/task 必须是非空字符串"
            )));
        }
        let _ = svg_num(threshold, &format!("provenance.models[{index}].confidence_threshold"))?;
        model_parts.push(format!("{name}@{version}:{task}:{threshold}"));
    }
    let pipeline = provenance.get("pipeline_name").and_then(Value::as_str).unwrap_or("");
    let pversion = provenance.get("pipeline_version").and_then(Value::as_str).unwrap_or("");
    let ptime = provenance.get("recognition_time").and_then(Value::as_str).unwrap_or("");
    if pipeline.is_empty() || pversion.is_empty() || ptime.is_empty() {
        return Err(SifError::Schema(
            "provenance.pipeline_name / pipeline_version / recognition_time 必须是非空字符串".to_string()
        ));
    }
    out.push_str(&format!(
        "<metadata id=\"provenance\" data-pipeline=\"{}\" data-version=\"{}\" data-time=\"{}\" data-models=\"{}\"/>",
        svg_xml_escape(pipeline),
        svg_xml_escape(pversion),
        svg_xml_escape(ptime),
        svg_xml_escape(&model_parts.join(";"))
    ));

    let ir_format = image_ref.get("format").and_then(Value::as_str).unwrap_or("");
    let ir_width = image_ref.get("width").and_then(Value::as_i64)
        .ok_or_else(|| SifError::Schema("image_ref.width 必须是正整数".to_string()))?;
    let ir_height = image_ref.get("height").and_then(Value::as_i64)
        .ok_or_else(|| SifError::Schema("image_ref.height 必须是正整数".to_string()))?;
    let ir_sha = image_ref.get("sha256").and_then(Value::as_str).unwrap_or("");
    out.push_str(&format!(
        "<rect id=\"image_ref\" x=\"0\" y=\"0\" width=\"1\" height=\"1\" data-format=\"{}\" data-width=\"{}\" data-height=\"{}\" data-sha256=\"{}\"/>",
        svg_xml_escape(ir_format), ir_width, ir_height, svg_xml_escape(ir_sha)
    ));

    if let Some(objects) = semantic.get("objects").and_then(Value::as_array) {
        for (index, object) in objects.iter().enumerate() {
            let id = object.get("id").and_then(Value::as_str).filter(|s| !s.is_empty())
                .ok_or_else(|| SifError::Schema(format!("objects[{index}].id 必须是非空字符串")))?;
            let category = object.get("category").and_then(Value::as_str).filter(|s| !s.is_empty())
                .ok_or_else(|| SifError::Schema(format!("objects[{index}].category 必须是非空字符串")))?;
            if category == "face" {
                return Err(SifError::Schema(format!(
                    "objects[{index}].category=face 与 faces 组导出歧义；请放入 faces 数组"
                )));
            }
            out.push_str(&format!(
                "<rect id=\"{}\" data-category=\"{}\" data-attributes=\"{}\"",
                svg_xml_escape(id),
                svg_xml_escape(category),
                svg_xml_escape(&svg_array_of_strings(object.get("attributes")))
            ));
            svg_append_confidence(&mut out, object.get("confidence"), &format!("objects[{index}].confidence"))?;
            svg_append_bbox(&mut out, object.get("bbox_2d"), &format!("objects[{index}].bbox_2d"))?;
            out.push_str("/>");
        }
    }

    if let Some(faces) = semantic.get("faces").and_then(Value::as_array) {
        for (index, face) in faces.iter().enumerate() {
            let id = face.get("id").and_then(Value::as_str).filter(|s| !s.is_empty())
                .ok_or_else(|| SifError::Schema(format!("faces[{index}].id 必须是非空字符串")))?;
            out.push_str(&format!(
                "<rect id=\"{}\" data-category=\"face\" data-attributes=\"{}\"",
                svg_xml_escape(id),
                svg_xml_escape(&svg_array_of_strings(face.get("attributes")))
            ));
            svg_append_confidence(&mut out, face.get("confidence"), &format!("faces[{index}].confidence"))?;
            svg_append_bbox(&mut out, face.get("bbox_2d"), &format!("faces[{index}].bbox_2d"))?;
            out.push_str("/>");
        }
    }

    if let Some(texts) = semantic.get("ocr").and_then(|v| v.get("texts")).and_then(Value::as_array) {
        for (index, text) in texts.iter().enumerate() {
            let content = text.get("content").and_then(Value::as_str).filter(|s| !s.is_empty())
                .ok_or_else(|| SifError::Schema(format!("ocr.texts[{index}].content 必须是非空字符串")))?;
            let language = text.get("language").and_then(Value::as_str).filter(|s| !s.is_empty())
                .ok_or_else(|| SifError::Schema(format!("ocr.texts[{index}].language 必须是非空字符串")))?;
            let original_id = text.get("id").and_then(Value::as_str).filter(|s| !s.is_empty());
            let arr = text.get("bbox_2d").and_then(|v| v.get("coords_norm")).and_then(Value::as_array)
                .ok_or_else(|| SifError::Schema(format!("ocr.texts[{index}].bbox_2d.coords_norm 必须是 4 数数组")))?;
            if arr.len() != 4 {
                return Err(SifError::Schema(format!("ocr.texts[{index}].bbox_2d.coords_norm 必须恰好 4 数")));
            }
            let (x0, _) = svg_num_from_value(Some(&arr[0]), &format!("ocr.texts[{index}].x"))?;
            let (y0, _) = svg_num_from_value(Some(&arr[1]), &format!("ocr.texts[{index}].y"))?;
            let (x1, _) = svg_num_from_value(Some(&arr[2]), &format!("ocr.texts[{index}].x1"))?;
            let (y1, _) = svg_num_from_value(Some(&arr[3]), &format!("ocr.texts[{index}].y1"))?;
            if !(0.0..=1.0).contains(&x0) || !(0.0..=1.0).contains(&y0)
                || !(0.0..=1.0).contains(&x1) || !(0.0..=1.0).contains(&y1)
                || x1 < x0 || y1 < y0
            {
                return Err(SifError::Schema(format!("ocr.texts[{index}].bbox_2d 越界或顺序非法")));
            }
            out.push_str(&format!(
                "<text id=\"ocr{index}\" data-language=\"{}\"",
                svg_xml_escape(language)
            ));
            if let Some(id) = original_id {
                out.push_str(&format!(" data-id=\"{}\"", svg_xml_escape(id)));
            }
            svg_append_confidence(&mut out, text.get("confidence"), &format!("ocr.texts[{index}].confidence"))?;
            out.push_str(&format!(
                " x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\">{}</text>",
                svg_value_lexeme(&arr[0]).unwrap(),
                svg_value_lexeme(&arr[1]).unwrap(),
                svg_canon_num(x1 - x0),
                svg_canon_num(y1 - y0),
                svg_xml_escape(content)
            ));
        }
    }

    if let Some(parts) = semantic.get("extensions").and_then(|e| e.get("x_object_parts")) {
        if let Value::Object(entries) = parts {
            for (object_id, entry) in entries {
                if object_id == "_dict_version" {
                    continue;
                }
                let category = entry.get("category").and_then(Value::as_str).unwrap_or("");
                let mut pairs: Vec<String> = Vec::new();
                if let Some(Value::Object(part_entries)) = entry.get("parts") {
                    for (name, value) in part_entries {
                        let value = match value {
                            Value::String(text) => text.as_str(),
                            Value::Null => "null",
                            _ => "",
                        };
                        if name.is_empty() || value.is_empty() {
                            continue;
                        }
                        pairs.push(format!("{name}={value}"));
                    }
                }
                if pairs.is_empty() {
                    continue;
                }
                out.push_str(&format!(
                    "<metadata id=\"parts-{}\" data-category=\"{}\" data-parts=\"{}\"/>",
                    svg_xml_escape(object_id),
                    svg_xml_escape(category),
                    svg_xml_escape(&pairs.join(" "))
                ));
            }
        }
    }

    if embed {
        let format = if ir_format.is_empty() { "png" } else { ir_format };
        out.push_str(&format!(
            "<image id=\"sif_base\" href=\"data:image/{format};base64,{}\"/>",
            svg_base64_encode(image)
        ));
    }
    out.push_str("</svg>");
    Ok(out.into_bytes())
}

fn svg_parse_bbox(element: &SvgElement, path: &str) -> Result<Value, SifError> {
    let x0_raw = element.attr_req("x", path)?;
    let y0_raw = element.attr_req("y", path)?;
    let w_raw = element.attr_req("width", path)?;
    let h_raw = element.attr_req("height", path)?;
    let (x0, x0_lex) = svg_num(x0_raw, &format!("{path}.x"))?;
    let (y0, y0_lex) = svg_num(y0_raw, &format!("{path}.y"))?;
    let (width, _) = svg_num(w_raw, &format!("{path}.width"))?;
    let (height, _) = svg_num(h_raw, &format!("{path}.height"))?;
    if width < 0.0 || height < 0.0 {
        return Err(SifError::Schema(format!("{path} width/height 不能为负")));
    }
    let x1_text = svg_canon_num(x0 + width);
    let y1_text = svg_canon_num(y0 + height);
    let (x1, _) = svg_num(&x1_text, &format!("{path}.x1"))?;
    let (y1, _) = svg_num(&y1_text, &format!("{path}.y1"))?;
    if [x0, y0, x1, y1].iter().any(|v| !(0.0..=1.0).contains(v)) || x1 < x0 || y1 < y0 {
        return Err(SifError::Schema(format!("{path} 解码后 bbox 越界或顺序非法")));
    }
    Ok(Value::Object(vec![
        ("coords_norm".to_string(), Value::Array(vec![
            Value::Number(x0_lex), Value::Number(y0_lex),
            Value::Number(x1_text), Value::Number(y1_text),
        ])),
        ("format".to_string(), jstr("xyxy")),
    ]))
}

fn svg_parse_attributes(element: &SvgElement) -> Option<Value> {
    let raw = element.attr("data-attributes").unwrap_or("").trim();
    if raw.is_empty() {
        return None;
    }
    let items: Vec<Value> = raw.split_whitespace()
        .filter(|part| !part.is_empty())
        .map(|part| jstr(part))
        .collect();
    if items.is_empty() { None } else { Some(Value::Array(items)) }
}

fn svg_parse_models(raw: &str) -> Result<Value, SifError> {
    let mut models = Vec::new();
    for part in raw.split(';') {
        let part = part.trim();
        if part.is_empty() {
            continue;
        }
        let (left, threshold) = part.rsplit_once(':')
            .ok_or_else(|| SifError::Schema(format!("data-models 项格式非法：{part}")))?;
        let (name_version, task) = left.rsplit_once(':')
            .ok_or_else(|| SifError::Schema(format!("data-models 项格式非法：{part}")))?;
        let (name, version) = name_version.split_once('@')
            .ok_or_else(|| SifError::Schema(format!("data-models 项格式非法：{part}")))?;
        if name.is_empty() || version.is_empty() || task.is_empty() || !VALID_MODEL_TASKS.contains(&task) {
            return Err(SifError::Schema(format!("data-models 项字段非法：{part}")));
        }
        let (threshold_value, _) = svg_num(threshold, "data-models.confidence_threshold")?;
        if !(0.0..=1.0).contains(&threshold_value) {
            return Err(SifError::Schema("data-models.confidence_threshold 越界（需 0..1）".to_string()));
        }
        models.push(Value::Object(vec![
            ("name".to_string(), jstr(name)),
            ("version".to_string(), jstr(version)),
            ("task".to_string(), jstr(task)),
            ("confidence_threshold".to_string(), Value::Number(threshold.to_string())),
        ]));
    }
    Ok(Value::Array(models))
}

fn svg_embedded_image(elements: &[SvgElement]) -> Result<Option<Vec<u8>>, SifError> {
    let Some(element) = elements.iter()
        .find(|e| e.tag == "image" && e.attr("id") == Some("sif_base"))
    else {
        return Ok(None);
    };
    let href = element.attr_req("href", "sif_base.href")?;
    let marker = "base64,";
    let at = href.find(marker).ok_or_else(|| {
        SifError::Schema("sif_base.href 必须是 data:image/...;base64,...".to_string())
    })?;
    if !href[..at].starts_with("data:image/") {
        return Err(SifError::Schema("sif_base.href 的 data URI 必须是图片".to_string()));
    }
    Ok(Some(svg_base64_decode(&href[at + marker.len()..])?))
}

/// SVG → SIF。必备字段缺失、数字非法、bbox 非 4 数均明确报错；可选字段缺失走软降级。
pub fn import_svg_bytes(
    svg_bytes: &[u8],
    image_bytes: Option<&[u8]>,
    options: &SvgImportOptions<'_>,
) -> Result<Vec<u8>, SifError> {
    let text = std::str::from_utf8(svg_bytes)
        .map_err(|e| SifError::Schema(format!("SVG 不是合法 UTF-8：{e}")))?;
    let (elements, root) = svg_parse_elements(text)?;
    if root != "svg" {
        return Err(SifError::Schema(format!("SVG 根节点必须是 <svg>，实际为 <{root}>")));
    }
    let svg_root = elements.iter().find(|e| e.tag == "svg")
        .ok_or_else(|| SifError::Schema("缺少 <svg> 根元素".to_string()))?;
    let svg_schema = svg_root.attr("data-sif-schema").filter(|v| *v == "1")
        .ok_or_else(|| SifError::Schema("data-sif-schema 缺失或不是 1（非本接口 SVG）".to_string()))?;
    let _ = svg_schema;
    if svg_root.attr("data-direction") != Some("export") {
        return Err(SifError::Schema("data-direction 必须是 export（导入端只接受导出的 SVG）".to_string()));
    }
    let schema_version = svg_root.attr_req("data-schema-version", "svg.data-schema-version")?;
    if !is_semver(schema_version) {
        return Err(SifError::Schema("data-schema-version 必须是 MAJOR.MINOR.PATCH".to_string()));
    }

    let title = elements.iter().find(|e| e.tag == "title")
        .ok_or_else(|| SifError::Schema("缺少 <title>，无法还原 caption.short".to_string()))?;
    let short = title.text.trim();
    if short.is_empty() {
        return Err(SifError::Schema("<title> 为空，无法还原 caption.short".to_string()));
    }
    let desc = elements.iter().find(|e| e.tag == "desc")
        .ok_or_else(|| SifError::Schema("缺少 <desc>，无法还原 caption".to_string()))?;
    let (_, confidence_lex) = svg_num(
        desc.attr_req("confidence", "desc.data-confidence")?,
        "desc.data-confidence",
    )?;
    let caption_confidence = confidence_lex.parse::<f64>().unwrap();
    if !(0.0..=1.0).contains(&caption_confidence) {
        return Err(SifError::Schema("desc.data-confidence 越界（需 0..1）".to_string()));
    }
    let mut caption_entries = vec![("short".to_string(), jstr(short))];
    let detailed = desc.text.trim();
    if !detailed.is_empty() {
        caption_entries.push(("detailed".to_string(), jstr(detailed)));
    }
    let tags_raw = desc.attr("data-tags").unwrap_or("").trim();
    if !tags_raw.is_empty() {
        caption_entries.push((
            "tags".to_string(),
            Value::Array(tags_raw.split_whitespace().map(|part| jstr(part)).collect()),
        ));
    }
    caption_entries.push(("confidence".to_string(), Value::Number(confidence_lex)));
    let caption = Value::Object(caption_entries);

    let prov = elements.iter().find(|e| e.tag == "metadata" && e.attr("id") == Some("provenance"))
        .ok_or_else(|| SifError::Schema("缺少 <metadata id=\"provenance\">".to_string()))?;
    let pipeline = prov.attr_req("pipeline", "provenance.data-pipeline")?;
    let pversion = prov.attr_req("version", "provenance.data-version")?;
    let ptime = prov.attr_req("time", "provenance.data-time")?;
    if !ptime.contains('T') {
        return Err(SifError::Schema("provenance.data-time 必须是 ISO8601 带时区字符串".to_string()));
    }
    let mut prov_entries = vec![
        ("pipeline_name".to_string(), jstr(pipeline)),
        ("pipeline_version".to_string(), jstr(pversion)),
        ("recognition_time".to_string(), jstr(ptime)),
    ];
    if let Some(models_raw) = prov.attr("data-models").filter(|v| !v.trim().is_empty()) {
        let models = svg_parse_models(models_raw.trim())?;
        if let Value::Array(items) = &models {
            if !items.is_empty() {
                prov_entries.push(("models".to_string(), models));
            }
        }
    }
    let provenance = Value::Object(prov_entries);

    let image_ref_el = elements.iter()
        .find(|e| e.tag == "rect" && e.attr("id") == Some("image_ref"))
        .ok_or_else(|| SifError::Schema("缺少 <rect id=\"image_ref\">".to_string()))?;
    // image_ref 同时带几何 width="1" 与语义 data-width="640"，必须显式取后者。
    let width_raw = image_ref_el.attr_req("data-width", "image_ref.data-width")?;
    let height_raw = image_ref_el.attr_req("data-height", "image_ref.data-height")?;
    let (width_value, width_lex) = svg_num(width_raw, "image_ref.data-width")?;
    let (height_value, height_lex) = svg_num(height_raw, "image_ref.data-height")?;
    if width_value <= 0.0 || height_value <= 0.0
        || width_value.fract() != 0.0 || height_value.fract() != 0.0
    {
        return Err(SifError::Schema("image_ref.data-width/height 必须是正整数".to_string()));
    }
    let mut ir_entries = vec![
        ("width".to_string(), Value::Number(width_lex)),
        ("height".to_string(), Value::Number(height_lex)),
    ];
    if let Some(format) = svg_attr_string(image_ref_el, "data-format") {
        ir_entries.push(("format".to_string(), jstr(&format)));
    }
    if let Some(sha) = svg_attr_string(image_ref_el, "data-sha256") {
        if !is_sha256(&sha) {
            return Err(SifError::Schema("image_ref.data-sha256 必须是 64 位小写十六进制".to_string()));
        }
        ir_entries.push(("sha256".to_string(), jstr(&sha)));
    }
    let image_ref = Value::Object(ir_entries);

    let embedded = svg_embedded_image(&elements)?;
    let (base, used_embedded) = match image_bytes {
        Some(bytes) if !bytes.is_empty() => (bytes.to_vec(), false),
        Some(_) => return Err(SifError::Schema("显式传入的底图字节为空".to_string())),
        None if options.embed_image && embedded.is_some() => (embedded.unwrap(), true),
        None => return Err(SifError::Schema(
            "缺少底图：请传 --image <底图>，或保留 SVG 内嵌 <image id=\"sif_base\">".to_string()
        )),
    };
    if options.verify_image_sha256 {
        if let Some(expected) = image_ref.get("sha256").and_then(Value::as_str) {
            let actual = sha256_hex(&base);
            if actual != expected {
                return Err(SifError::Schema(format!(
                    "底图 SHA256 不符：SVG={expected} 实际={actual}"
                )));
            }
        }
    }

    let mut objects = Vec::new();
    let mut faces = Vec::new();
    for element in &elements {
        if element.tag != "rect" || element.attr("id") == Some("image_ref") {
            continue;
        }
        let Some(category) = element.attr("data-category").filter(|v| !v.is_empty()) else {
            continue;
        };
        let id = element.attr_req("id", "rect.id")?;
        let (_, confidence_lex) = svg_num(
            element.attr_req("confidence", "rect.data-confidence")?,
            "rect.data-confidence",
        )?;
        let confidence = confidence_lex.parse::<f64>().unwrap();
        if !(0.0..=1.0).contains(&confidence) {
            return Err(SifError::Schema("rect.data-confidence 越界（需 0..1）".to_string()));
        }
        let bbox = svg_parse_bbox(element, &format!("rect#{id}"))?;
        let mut entries = vec![
            ("id".to_string(), jstr(id)),
            ("confidence".to_string(), Value::Number(confidence_lex)),
            ("bbox_2d".to_string(), bbox),
        ];
        if category == "face" {
            if let Some(attrs) = svg_parse_attributes(element) {
                entries.push(("attributes".to_string(), attrs));
            }
            faces.push(Value::Object(entries));
        } else {
            entries.insert(1, ("category".to_string(), jstr(category)));
            if let Some(attrs) = svg_parse_attributes(element) {
                entries.push(("attributes".to_string(), attrs));
            }
            objects.push(Value::Object(entries));
        }
    }

    let mut texts = Vec::new();
    for (index, element) in elements.iter().filter(|e| e.tag == "text").enumerate() {
        let content = element.text.trim();
        if content.is_empty() {
            return Err(SifError::Schema(format!("ocr.texts[{index}] 的 <text> 内容为空")));
        }
        let language = element.attr_req("language", "text.data-language")?;
        let (_, confidence_lex) = svg_num(
            element.attr_req("confidence", "text.data-confidence")?,
            "text.data-confidence",
        )?;
        let confidence = confidence_lex.parse::<f64>().unwrap();
        if !(0.0..=1.0).contains(&confidence) {
            return Err(SifError::Schema("text.data-confidence 越界（需 0..1）".to_string()));
        }
        let bbox = svg_parse_bbox(element, &format!("text[{index}]"))?;
        let mut entries = vec![
            ("content".to_string(), jstr(content)),
            ("language".to_string(), jstr(language)),
            ("confidence".to_string(), Value::Number(confidence_lex)),
            ("bbox_2d".to_string(), bbox),
        ];
        if let Some(original_id) = element.attr("data-id").filter(|v| !v.is_empty()) {
            entries.insert(0, ("id".to_string(), jstr(original_id)));
        }
        texts.push(Value::Object(entries));
    }

    let declared_ids: std::collections::HashSet<&str> = objects.iter().chain(faces.iter())
        .filter_map(|item| item.get("id").and_then(Value::as_str))
        .collect();
    let mut parts_entries: Vec<(String, Value)> = Vec::new();
    for element in elements.iter().filter(|e| e.tag == "metadata") {
        let Some(id_value) = element.attr("id") else { continue };
        let Some(object_id) = id_value.strip_prefix("parts-") else { continue };
        if object_id.is_empty() {
            continue;
        }
        if !declared_ids.contains(object_id) {
            return Err(SifError::Schema(format!(
                "parts-{object_id} 引用不存在的对象，拒绝臆造部件归属"
            )));
        }
        let raw = element.attr("data-parts").unwrap_or("").trim();
        if raw.is_empty() {
            continue;
        }
        let mut part_entries: Vec<(String, Value)> = Vec::new();
        for pair in raw.split_whitespace() {
            if let Some((name, value)) = pair.split_once('=') {
                if !name.is_empty() && !value.is_empty() {
                    upsert_entry(&mut part_entries, name, jstr(value));
                }
            }
        }
        if part_entries.is_empty() {
            continue;
        }
        let mut entry: Vec<(String, Value)> = Vec::new();
        if let Some(category) = element.attr("data-category").filter(|v| !v.is_empty()) {
            entry.push(("category".to_string(), jstr(category)));
        }
        entry.push(("parts".to_string(), Value::Object(part_entries)));
        parts_entries.push((object_id.to_string(), Value::Object(entry)));
    }

    let imported_at = match options.imported_at {
        Some(value) if !value.is_empty() => value.to_string(),
        _ => svg_now()?,
    };
    let mut ext_entries: Vec<(String, Value)> = Vec::new();
    if !parts_entries.is_empty() {
        ext_entries.push(("x_object_parts".to_string(), Value::Object(parts_entries)));
    }
    ext_entries.push((
        "x_svg_roundtrip".to_string(),
        Value::Object(vec![
            ("schema".to_string(), jstr("sif-svg-v1")),
            ("direction".to_string(), jstr("import")),
            ("imported_at".to_string(), jstr(&imported_at)),
            ("source_svg_sha256".to_string(), jstr(&sha256_hex(svg_bytes))),
            ("embed_image".to_string(), Value::Bool(used_embedded)),
        ]),
    ));

    let mut semantic_entries = vec![
        ("schema_version".to_string(), jstr(schema_version)),
        ("provenance".to_string(), provenance),
        ("image_ref".to_string(), image_ref),
        ("caption".to_string(), caption),
    ];
    if !objects.is_empty() {
        semantic_entries.push(("objects".to_string(), Value::Array(objects)));
    }
    if !faces.is_empty() {
        semantic_entries.push(("faces".to_string(), Value::Array(faces)));
    }
    if !texts.is_empty() {
        semantic_entries.push((
            "ocr".to_string(),
            Value::Object(vec![("texts".to_string(), Value::Array(texts))]),
        ));
    }
    semantic_entries.push(("extensions".to_string(), Value::Object(ext_entries)));
    let semantic = Value::Object(semantic_entries);
    encode_bytes(&base, &semantic)
}

// ---------------- 生图模型完整语义三项接口（T46, additive） ----------------
// 定位：模型无关封装层，库不生图、不接 API、不枚举模型。
// 本层只补「生成者自报语义」的提示词契约、封装入口与软校验回喂；
// objects/bbox 是模型自报估计，非视觉检测结果，必须带 data_status。
// T42 的 x_ai_encoding 字段口径保持不变，新增键为叠加，不覆盖既有键。

/// 合法模型自报语义示例（取自 tests 中已通过 validate_semantic 的夹具字段）。
/// 只含模型应填写的字段；schema_version / provenance / image_ref 由库填。
pub const AI_SEMANTIC_EXAMPLE_JSON: &str = r#"{
  "caption": {
    "short": "街景行人与车辆",
    "detailed": "一名行人与一辆汽车位于街道上，背景为建筑与天空，自然光照明。",
    "tags": ["street", "outdoor", "person", "vehicle"],
    "confidence": 0.92
  },
  "objects": [
    {"id": "o1", "category": "person", "confidence": 0.94,
     "bbox_2d": {"coords_norm": [0.12, 0.18, 0.34, 0.82], "format": "xyxy"},
     "attributes": ["head", "body", "hands", "feet"]},
    {"id": "o2", "category": "vehicle", "confidence": 0.89,
     "bbox_2d": {"coords_norm": [0.45, 0.4, 0.78, 0.7], "format": "xyxy"},
     "attributes": ["body", "wheels"]}
  ],
  "faces": [
    {"id": "f1", "confidence": 0.91,
     "bbox_2d": {"coords_norm": [0.15, 0.19, 0.24, 0.3], "format": "xyxy"},
     "attributes": ["glasses", "mouth"]}
  ],
  "ocr": {"texts": [
    {"id": "t1", "content": "STOP", "language": "en", "confidence": 0.97,
     "bbox_2d": {"coords_norm": [0.6, 0.1, 0.7, 0.15], "format": "xyxy"}},
    {"id": "t2", "content": "主街", "language": "zh-CN", "confidence": 0.88,
     "bbox_2d": {"coords_norm": [0.17, 0.8, 0.5, 0.95], "format": "xyxy"}}
  ]},
  "extensions": {"x_object_parts": {
    "o1": {"category": "person", "parts": {"head": "present", "body": "present", "hands": "present", "feet": "present"}}
  }}
}"#;

/// 提示词契约选项。`generation_intent` 为本轮生成意图；`category_hint` 为可选类别约束。
#[derive(Clone, Copy, Debug, Default)]
pub struct AiSemanticPromptOptions<'a> {
    pub generation_intent: Option<&'a str>,
    pub category_hint: Option<&'a str>,
}

/// 产出可复制给任意大模型的「完整 SIF 语义自报」提示词。
/// 内含 9 类部件字典、字段契约、合法夹具示例与自报声明。
pub fn ai_semantic_prompt(options: &AiSemanticPromptOptions<'_>) -> String {
    let intent = options.generation_intent.filter(|v| !v.trim().is_empty())
        .unwrap_or("（未提供生成意图；请仅依据你实际生成的图像自报）");
    let hint = options.category_hint.filter(|v| !v.trim().is_empty())
        .unwrap_or("不限定类别，按图中实际生成内容选择");

    let mut out = String::new();
    out.push_str("你是该图的生成者，请按生成意图自报完整 SIF 语义。\n");
    out.push_str("重要：bbox/category/confidence 是你的自报估计，不是视觉检测结果，不得当作 AI 识别证据；\n");
    out.push_str("不得臆造未生成的内容；缺失字段显式写 null 或省略数组项，禁止用 0 / 空串冒充未知。\n");
    out.push_str("下游会用 validate_semantic 严格校验，不合规的 JSON 会被直接拒绝。\n\n");
    out.push_str("【库负责填写，你不要编造】schema_version、provenance、image_ref。\n");
    out.push_str("【你只需输出一个 JSON 对象（不要 markdown 代码块），包含以下字段】\n");
    out.push_str("- caption: {short: 非空 string, detailed: string|null, tags: string[]|null, confidence: 0..1 number}\n");
    out.push_str("- objects: [{id: string, category: 英语小写蛇形 string, confidence: 0..1 number,\n");
    out.push_str("               bbox_2d: {coords_norm: [x0,y0,x1,y1], format: \"xyxy\"}, attributes: string[]|null}]\n");
    out.push_str("- faces: [{id: string, confidence: 0..1, bbox_2d: 同上, attributes: string[]|null}]；无脸时输出 []\n");
    out.push_str("- ocr: {texts: [{id: string, content: 非空 string, language: BCP-47 string（如 zh-CN / en）,\n");
    out.push_str("                   confidence: 0..1, bbox_2d: 同上}]}；图中无文字时请省略 ocr 字段（不要写空 texts）\n");
    out.push_str("- extensions.x_object_parts: {object_id: {category: string, parts: {部位: \"present\"|null}}}；仅显式标注可观察部件\n");
    out.push_str("- coords_norm 四个值均为归一化坐标，范围 0..1，格式固定 xyxy（左上 x0,y0，右下 x1,y1，且 x1>=x0、y1>=y0）。\n");
    out.push_str("- confidence 一律 0..1 的 JSON number，不要用字符串；language 必须是 BCP-47 非空字符串。\n");
    out.push_str("- data_status 由调用方在封装时自报 real|example，你不必写；但自报内容必须如实。\n\n");
    out.push_str(&format!("【生成意图】{intent}\n【类别约束】{hint}\n\n"));
    out.push_str("【对象部件字典（9 类；未知类别按通用提示，不得臆造必需部位）】\n");
    out.push_str(&all_categories_prompt());
    out.push_str("\n\n【合法 JSON 示例（真实夹具，来自 tests/svg_bridge.rs；仅展示你应填的字段）】\n");
    out.push_str(AI_SEMANTIC_EXAMPLE_JSON);
    out.push_str("\n\n请严格输出与示例同形态的 JSON 对象。");
    out
}

/// 封装选项：生成意图与模型身份由调用方提供，库不猜测、不接 API。
#[derive(Clone, Copy, Debug)]
pub struct AiSemanticEncodingOptions<'a> {
    pub prompt: &'a str,
    pub model_name: &'a str,
    pub model_version: &'a str,
    pub data_status: &'a str,
    pub generation_time: &'a str,
    pub negative_prompt: Option<&'a str>,
    pub seed: Option<i64>,
    pub sampler: Option<&'a str>,
    pub steps: Option<i64>,
    pub cfg_scale: Option<f64>,
    pub source_uri: Option<&'a str>,
}

fn ai_semantic_generation_intent(options: &AiSemanticEncodingOptions<'_>) -> Result<Value, SifError> {
    if options.prompt.trim().is_empty() {
        return Err(SifError::Schema("prompt 必须是非空字符串（生成意图自报）".to_string()));
    }
    if options.model_name.trim().is_empty() || options.model_version.trim().is_empty() {
        return Err(SifError::Schema("model_name / model_version 必须是非空字符串".to_string()));
    }
    if options.data_status != "real" && options.data_status != "example" {
        return Err(SifError::Schema("data_status 缺失或非法；只能显式填 real 或 example".to_string()));
    }
    if !options.generation_time.contains('T') {
        return Err(SifError::Schema("generation_time 必须是 ISO8601 带时区字符串（含 T）".to_string()));
    }
    if let Some(seed) = options.seed {
        if seed < 0 {
            return Err(SifError::Schema("seed 必须 >= 0".to_string()));
        }
    }
    if let Some(steps) = options.steps {
        if steps <= 0 {
            return Err(SifError::Schema("steps 必须 > 0".to_string()));
        }
    }
    if let Some(cfg) = options.cfg_scale {
        if !cfg.is_finite() || cfg < 0.0 {
            return Err(SifError::Schema("cfg_scale 必须是有限 number 且 >= 0".to_string()));
        }
    }
    if let Some(negative) = options.negative_prompt {
        if negative.trim().is_empty() {
            return Err(SifError::Schema("negative_prompt 非空；无值请传 None".to_string()));
        }
    }
    if let Some(sampler) = options.sampler {
        if sampler.trim().is_empty() {
            return Err(SifError::Schema("sampler 非空；无值请传 None".to_string()));
        }
    }

    let mut intent = vec![("prompt".to_string(), jstr(options.prompt))];
    if let Some(negative) = options.negative_prompt {
        intent.push(("negative_prompt".to_string(), jstr(negative)));
    }
    if let Some(seed) = options.seed {
        intent.push(("seed".to_string(), Value::Number(seed.to_string())));
    }
    intent.push((
        "model".to_string(),
        Value::Object(vec![
            ("name".to_string(), jstr(options.model_name)),
            ("version".to_string(), jstr(options.model_version)),
        ]),
    ));
    if let Some(sampler) = options.sampler {
        intent.push(("sampler".to_string(), jstr(sampler)));
    }
    if let Some(steps) = options.steps {
        intent.push(("steps".to_string(), Value::Number(steps.to_string())));
    }
    if let Some(cfg) = options.cfg_scale {
        intent.push(("cfg_scale".to_string(), Value::Number(format!("{cfg}"))));
    }
    intent.push(("generation_time".to_string(), jstr(options.generation_time)));
    Ok(Value::Object(intent))
}

/// 生图模型自报语义 → `.sif`：解析模型 JSON、由库补必备元数据、硬校验后封装。
/// 模型填的 caption / objects / faces / ocr 逐字段原样保留，一个字段都不改。
pub fn encode_ai_semantic(
    image_bytes: &[u8],
    semantic_json: &str,
    options: &AiSemanticEncodingOptions<'_>,
) -> Result<Vec<u8>, SifError> {
    let intent = ai_semantic_generation_intent(options)?;
    let (width, height, format) = image_dimensions(image_bytes)
        .map_err(|e| SifError::Schema(format!("底图不是可解析图片：{e}")))?;
    let sha = sha256_hex(image_bytes);

    let mut semantic = json::parse(semantic_json)
        .map_err(|e| SifError::Schema(format!("模型自报语义不是合法 JSON：{e}")))?;
    if semantic.as_object().is_none() {
        return Err(SifError::Schema("模型自报语义顶层必须是 JSON object".to_string()));
    }

    // 库负责的四个必备顶层字段：按真实图片字节实测，不用模型编造值。
    let mut ir = vec![
        ("width".to_string(), Value::Number(width.to_string())),
        ("height".to_string(), Value::Number(height.to_string())),
        ("format".to_string(), jstr(&format)),
        ("sha256".to_string(), jstr(&sha)),
    ];
    if let Some(uri) = options.source_uri.filter(|v| !v.trim().is_empty()) {
        ir.push(("uri".to_string(), jstr(uri)));
    }
    let provenance = Value::Object(vec![
        ("pipeline_name".to_string(), jstr("sif-ai-semantic")),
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
    ]);
    {
        let root = match &mut semantic {
            Value::Object(entries) => entries,
            _ => unreachable!(),
        };
        upsert_field(root, "schema_version", jstr(SCHEMA_VERSION_SUPPORTED));
        upsert_field(root, "provenance", provenance);
        upsert_field(root, "image_ref", Value::Object(ir));
    }

    let errors = validate_semantic(&semantic);
    if !errors.is_empty() {
        return Err(SifError::Schema(format!("模型自报语义未通过校验：{}", errors.join("；"))));
    }

    // 只动 extensions.x_ai_encoding；模型已有的其他扩展键逐条保留（共存不覆盖）。
    let root = match &mut semantic {
        Value::Object(entries) => entries,
        _ => unreachable!(),
    };
    let extensions = ensure_object_entries(root, "extensions");
    let existing = extensions.iter().find(|(key, _)| key == "x_ai_encoding")
        .and_then(|(_, value)| value.as_object())
        .map(|entries| entries.to_vec())
        .unwrap_or_default();
    let mut ai_encoding = existing;
    let notice = "objects/bbox 由生图模型自报估计，非视觉检测结果，不得作识别证据";
    let decode_instruction = format!(
        "读取 caption.short 与生成意图，按 T5 口径输出场景说明；本记录的 objects/faces/ocr/bbox 由生图模型自报估计，非视觉检测结果，不得作识别证据。"
    );
    let encoding_fields = vec![
        ("version".to_string(), jstr("1.0.0")),
        ("intent_type".to_string(), jstr("generation_intent")),
        ("generation_intent".to_string(), intent),
        (
            "decode_profile".to_string(),
            Value::Object(vec![
                ("decode_instruction".to_string(), jstr(&decode_instruction)),
                (
                    "target_model_prompt".to_string(),
                    jstr("仅依据语义层字段输出连贯说明，不编造字段中不存在的细节。输入：{{caption.short}}；{{generation_intent.prompt}}"),
                ),
                (
                    "output_expectation".to_string(),
                    Value::Object(vec![
                        ("description".to_string(), jstr("输出一段 200 字以内的中文场景说明，不添加未标注内容")),
                        ("format".to_string(), jstr("plain_text")),
                        ("language".to_string(), jstr("zh-CN")),
                        ("max_length".to_string(), Value::Number("200".to_string())),
                    ]),
                ),
            ]),
        ),
        ("data_status".to_string(), jstr(options.data_status)),
        (
            "example_notice".to_string(),
            if options.data_status == "example" {
                jstr("示例/虚构：本记录仅演示字段结构，不代表真实识别结果")
            } else {
                Value::Null
            },
        ),
        ("semantic_source_notice".to_string(), jstr(notice)),
    ];
    for (key, value) in encoding_fields {
        upsert_entry(&mut ai_encoding, &key, value);
    }
    upsert_entry(extensions, "x_ai_encoding", Value::Object(ai_encoding));

    encode_bytes(image_bytes, &semantic)
}

/// 读取 check_object_parts 报告，生成给模型回喂的部件补填提示词。
/// 只读报告、不改语义；缺部件逐条列全，未知类别走软提示，不臆造必需部位。
pub fn ai_refill_prompt(semantic: &Value, report: &Value) -> String {
    let status = report.get("status").and_then(Value::as_str).unwrap_or("");
    let data_status = semantic.get("extensions")
        .and_then(|e| e.get("x_ai_encoding"))
        .and_then(|v| v.get("data_status"))
        .and_then(Value::as_str)
        .unwrap_or("调用方未声明");
    let mut lines = vec![format!(
        "请按 SIF x_object_parts 格式补充部件声明；库不生成识别结果，data_status 由调用方自报（当前：{data_status}）；缺失部位显式 null。"
    )];
    if status == "ok" {
        return format!("无需补填：所有已声明对象的必需部件齐全。\n{}", lines[0]);
    }
    let items = report.get("items").and_then(Value::as_array);
    if let Some(items) = items {
        for item in items {
            let item_status = item.get("status").and_then(Value::as_str).unwrap_or("");
            let object_id = item.get("object_id").and_then(Value::as_str).unwrap_or("未知对象");
            let category = item.get("category").and_then(Value::as_str).unwrap_or("未知类别");
            match item_status {
                "needs_attention" => {
                    let missing: Vec<&str> = item.get("missing_required")
                        .and_then(Value::as_array)
                        .map(|arr| arr.iter().filter_map(Value::as_str).collect())
                        .unwrap_or_default();
                    lines.push(format!(
                        "对象 {object_id}(category={category}) 缺必需部件 {}，请按 SIF x_object_parts 格式补充声明，缺失显式 null。",
                        missing.join("/")
                    ));
                }
                "unknown_category" => {
                    lines.push(format!(
                        "对象 {object_id}(category={category}) 无内置部件字典；请只按可观察结构逐项标注，不得臆造必需部位，缺失显式 null。"
                    ));
                }
                _ => {}
            }
        }
    }
    if lines.len() == 1 {
        lines.push("无需补填：软校验未发现 needs_attention / unknown_category 项。".to_string());
    }
    lines.join("\n")
}

// ---------------- T48: 改图语义同步接口（叠加层，核心校验与既有测试零改） ----------------

/// T48 固定声明：库只做字节级失配检测，不推断图片内容语义是否变化。
const SYNC_NOTICE: &str = "库只做字节级失配检测，不推断图片内容语义是否变化；内容改动需模型重新识别后重封装";
/// T48 语义来源声明：只写进新语义已有的 x_ai_encoding，绝不新建该扩展。
const SYNC_SEMANTIC_SOURCE_NOTICE: &str =
    "本次语义由内容改动后模型重新识别自报，非视觉检测结果、不得作识别证据";

/// T48-T1：只读失配检测。比较旧 SIF 的 image_ref 声明与新底图实测字节，返回三态报告。
/// 纯只读：不写扩展、不重封装、不返回新 SIF；判定口径与 viewer renderSyncCheck 一致。
pub fn sync_check(old_sif: &[u8], new_image: &[u8]) -> Result<Value, SifError> {
    let (_, old_semantic) = decode_bytes(old_sif)?;

    // 新底图必须可解析；口径与 encode_ai_semantic「底图不是可解析图片」一致，统一Schema。
    let (width, height, format) = image_dimensions(new_image)
        .map_err(|e| SifError::Schema(format!("new_image 不是可解析图片：{e}")))?;
    let new_sha = sha256_hex(new_image);
    let size_bytes = new_image.len();

    let old_ref = old_semantic.get("image_ref");
    let declared = |key: &str| -> Value {
        old_ref.and_then(|v| v.get(key)).cloned().unwrap_or(Value::Null)
    };

    // viewer 口径：sha 必须是 64 位小写十六进制才算有效声明；缺失/非法 -> 该项 Null。
    let declared_sha = old_ref
        .and_then(|v| v.get("sha256"))
        .and_then(Value::as_str)
        .filter(|s| is_sha256(s))
        .map(str::to_string);
    let old_w = old_ref
        .and_then(|v| v.get("width"))
        .and_then(Value::as_i64)
        .filter(|v| *v > 0);
    let old_h = old_ref
        .and_then(|v| v.get("height"))
        .and_then(Value::as_i64)
        .filter(|v| *v > 0);

    let sha256_match = declared_sha.as_deref().map(|s| s.eq_ignore_ascii_case(&new_sha));
    let dimension_match = match (old_w, old_h) {
        (Some(w), Some(h)) => Some(w == width as i64 && h == height as i64),
        _ => None,
    };
    let size_match = old_ref
        .and_then(|v| v.get("size_bytes"))
        .and_then(Value::as_i64)
        .filter(|v| *v >= 0)
        .map(|v| v == size_bytes as i64);

    // 判定优先级：旧 sha 缺失 -> unknown；sha 不等或尺寸不等 -> mismatch；
    // sha 与尺寸均可比且相等 -> match；sha 相等但尺寸不可比 -> unknown（软降级，不算失配）。
    let status = match (sha256_match, dimension_match) {
        (None, _) => "unknown",
        (Some(false), _) => "mismatch",
        (Some(true), Some(false)) => "mismatch",
        (Some(true), Some(true)) => "match",
        (Some(true), None) => "unknown",
    };

    let data_status = old_semantic
        .get("extensions")
        .and_then(|e| e.get("x_ai_encoding"))
        .and_then(|v| v.get("data_status"))
        .and_then(Value::as_str)
        .filter(|s| !s.is_empty())
        .unwrap_or("unknown")
        .to_string();

    let opt_bool = |value: Option<bool>| match value {
        Some(flag) => Value::Bool(flag),
        None => Value::Null,
    };

    Ok(Value::Object(vec![
        ("status".to_string(), jstr(status)),
        (
            "old".to_string(),
            Value::Object(vec![
                ("sha256".to_string(), declared("sha256")),
                ("width".to_string(), declared("width")),
                ("height".to_string(), declared("height")),
                ("format".to_string(), declared("format")),
            ]),
        ),
        (
            "new".to_string(),
            Value::Object(vec![
                ("sha256".to_string(), jstr(&new_sha)),
                ("width".to_string(), Value::Number(width.to_string())),
                ("height".to_string(), Value::Number(height.to_string())),
                ("format".to_string(), jstr(&format)),
                ("size_bytes".to_string(), Value::Number(size_bytes.to_string())),
            ]),
        ),
        (
            "checks".to_string(),
            Value::Object(vec![
                ("sha256_match".to_string(), opt_bool(sha256_match)),
                ("dimension_match".to_string(), opt_bool(dimension_match)),
                ("size_match".to_string(), opt_bool(size_match)),
            ]),
        ),
        ("notice".to_string(), jstr(SYNC_NOTICE)),
        ("data_status".to_string(), jstr(&data_status)),
    ]))
}

/// T48-T2 选项：署名、时间、data_status 必须显式，库不替调用方伪造来源。
pub struct SyncUpdateOptions<'a> {
    pub note: Option<&'a str>,
    pub history: &'a str, // "last"(默认) | "full" | "none"；非法值 Schema 拒绝
    pub data_status: &'a str, // "real" | "example"，必须显式
    pub generation_time: &'a str, // ISO8601 含 T；CLI 缺省 date -Iseconds 实取
    pub model_name: &'a str,
    pub model_version: &'a str,
    pub source_uri: Option<&'a str>,
}

/// T48-T2：内容改动后的语义同步重封装。以模型重新识别的 new_semantic 为基底，
/// 库实测覆盖 image_ref、补必备字段、复用 validate_semantic 硬校验，只写 x_sync /
/// 既有 x_ai_encoding.semantic_source_notice / x_image_ops；其余扩展键逐条共存。
/// 库绝不根据像素差自动生成 objects/caption。
pub fn sync_update(
    old_sif: &[u8],
    new_image: &[u8],
    new_semantic: &str,
    options: &SyncUpdateOptions<'_>,
) -> Result<Vec<u8>, SifError> {
    // 1. 选项硬校验：来源与署名必须显式，缺一律 Schema 拒绝，不用 unknown/占位冒充。
    if options.data_status != "real" && options.data_status != "example" {
        return Err(SifError::Schema(
            "data_status 缺失或非法；只能显式填 real 或 example".to_string(),
        ));
    }
    if options.model_name.trim().is_empty() || options.model_version.trim().is_empty() {
        return Err(SifError::Schema(
            "model_name / model_version 必须是非空字符串".to_string(),
        ));
    }
    if !options.generation_time.contains('T') {
        return Err(SifError::Schema(
            "generation_time 必须是 ISO8601 带时区字符串（含 T）".to_string(),
        ));
    }
    let policy = HistoryPolicy::parse(options.history)?;

    // 2. 实测新底图，不采信模型填写的尺寸/格式/sha256。
    let (width, height, format) = image_dimensions(new_image)
        .map_err(|e| SifError::Schema(format!("new_image 不是可解析图片：{e}")))?;
    let sha = sha256_hex(new_image);
    let source_uri = options.source_uri.filter(|v| !v.trim().is_empty());

    // 3. 旧语义只读：取旧 image_ref 作为变更前景像；缺失写 Null，不伪造。
    let (_, old_semantic) = decode_bytes(old_sif)?;
    let old_ref = old_semantic.get("image_ref");
    let old_sha = old_ref
        .and_then(|v| v.get("sha256"))
        .and_then(Value::as_str)
        .map(jstr)
        .unwrap_or(Value::Null);
    let old_w = old_ref.and_then(|v| v.get("width")).cloned().unwrap_or(Value::Null);
    let old_h = old_ref.and_then(|v| v.get("height")).cloned().unwrap_or(Value::Null);

    // 4. 以新语义为基底：库只覆盖客观元数据与必备字段，模型识别结果逐字段保留。
    let mut next = json::parse(new_semantic)
        .map_err(|e| SifError::Schema(format!("新语义不是合法 JSON：{e}")))?;
    if next.as_object().is_none() {
        return Err(SifError::Schema("新语义顶层必须是 JSON object".to_string()));
    }
    let mut ir = vec![
        ("width".to_string(), Value::Number(width.to_string())),
        ("height".to_string(), Value::Number(height.to_string())),
        ("format".to_string(), jstr(&format)),
        ("sha256".to_string(), jstr(&sha)),
    ];
    if let Some(uri) = source_uri {
        ir.push(("uri".to_string(), jstr(uri)));
    }
    let provenance = Value::Object(vec![
        ("pipeline_name".to_string(), jstr("sif-sync")),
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
    ]);
    {
        let root = match &mut next {
            Value::Object(entries) => entries,
            _ => unreachable!(),
        };
        upsert_field(root, "schema_version", jstr(SCHEMA_VERSION_SUPPORTED));
        upsert_field(root, "provenance", provenance);
        upsert_field(root, "image_ref", Value::Object(ir));
    }

    // 5. 复用硬校验；caption 由模型给出并经校验，库不按像素差推断内容语义。
    let errors = validate_semantic(&next);
    if !errors.is_empty() {
        return Err(SifError::Schema(format!(
            "新语义未通过校验：{}",
            errors.join("；")
        )));
    }

    // 6. 同步后 image_ref 快照，x_sync 与历史 record 共用同一凭据。
    let mut synced_entries = vec![
        ("width".to_string(), Value::Number(width.to_string())),
        ("height".to_string(), Value::Number(height.to_string())),
        ("format".to_string(), jstr(&format)),
        ("sha256".to_string(), jstr(&sha)),
    ];
    if let Some(uri) = source_uri {
        synced_entries.push(("uri".to_string(), jstr(uri)));
    }
    let synced_image_ref = Value::Object(synced_entries);

    let note = options.note.filter(|v| !v.trim().is_empty());
    let sync_value = Value::Object(vec![
        ("version".to_string(), jstr("1.0.0")),
        ("sync_type".to_string(), jstr("content_change")),
        ("old_sha256".to_string(), old_sha.clone()),
        ("new_sha256".to_string(), jstr(&sha)),
        ("synced_image_ref".to_string(), synced_image_ref.clone()),
        ("model_redetect_required".to_string(), Value::Bool(true)),
        ("semantic_source".to_string(), jstr("model_self_report")),
        ("data_status".to_string(), jstr(options.data_status)),
        ("note".to_string(), note.map(jstr).unwrap_or(Value::Null)),
        ("generator".to_string(), jstr("sif-core::sync_update")),
    ]);

    // 7. 历史记录：op=content_change，params 记本次同步的客观调用参数，不臆造几何操作。
    let record_params = Value::Object(vec![
        ("data_status".to_string(), jstr(options.data_status)),
        ("model_name".to_string(), jstr(options.model_name)),
        ("model_version".to_string(), jstr(options.model_version)),
        ("source_uri".to_string(), source_uri.map(jstr).unwrap_or(Value::Null)),
    ]);
    let record = Value::Object(vec![
        ("op".to_string(), jstr("content_change")),
        ("params".to_string(), record_params),
        ("old_width".to_string(), old_w),
        ("old_height".to_string(), old_h),
        ("old_sha256".to_string(), old_sha),
        ("new_width".to_string(), Value::Number(width.to_string())),
        ("new_height".to_string(), Value::Number(height.to_string())),
        ("new_sha256".to_string(), jstr(&sha)),
        ("synced_image_ref".to_string(), synced_image_ref),
        ("note".to_string(), note.map(jstr).unwrap_or(Value::Null)),
        ("generator".to_string(), jstr("sif-core::sync_update")),
    ]);

    // 8. 只动 x_sync、既有 x_ai_encoding 的 notice、x_image_ops；其余扩展键共存不覆盖。
    {
        let root = match &mut next {
            Value::Object(entries) => entries,
            _ => unreachable!(),
        };
        let extensions = ensure_object_entries(root, "extensions");

        // 内容改动延续旧 SIF 的操作历史链：新语义自带 x_image_ops 时以其为准（共存不覆盖），
        // 否则继承旧值再按 history 策略写入，这样 full 能真正追加、none 能真正删除。
        if !extensions.iter().any(|(key, _)| key == "x_image_ops") {
            if let Some(old_ops) = old_semantic
                .get("extensions")
                .and_then(|ext| ext.get("x_image_ops"))
                .cloned()
            {
                extensions.push(("x_image_ops".to_string(), old_ops));
            }
        }

        // 新语义本来就带 x_ai_encoding 才叠加声明；不带则不新建，不伪造该扩展。
        if let Some((_, ai_value)) = extensions.iter_mut().find(|(key, _)| key == "x_ai_encoding") {
            if ai_value.as_object().is_none() {
                *ai_value = Value::Object(Vec::new());
            }
            if let Value::Object(ai_entries) = ai_value {
                upsert_entry(
                    ai_entries,
                    "semantic_source_notice",
                    jstr(SYNC_SEMANTIC_SOURCE_NOTICE),
                );
            }
        }

        upsert_entry(extensions, "x_sync", sync_value);
        write_history(extensions, record, policy);
    }

    encode_bytes(new_image, &next)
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
