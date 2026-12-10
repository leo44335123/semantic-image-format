//! SIF 图操作性能和效率基准（零依赖，独立可执行文件）。
//!
//! 用法：
//!   cargo run --release --manifest-path rust/sif-core/Cargo.toml \
//!     --example bench_ops -- "$(date -Iseconds)" > demo/_ops_perf/lib.json
//!
//! 纪律：不修改任何既有函数/测试/断言；只调用公开 API；时间由外部 `date -Iseconds` 传入，
//! 程序内不自行造时间戳。输出 JSON 到 stdout，便于独立复跑与逐字段比对。

use sif_core::json::{dumps, Value};
use sif_core::{
    compose_sifs, crop_image_bytes_with_history, decode_bytes, encode_bytes,
    flip_image_bytes_with_history, image_dimensions, rescale_image_bytes_with_history,
    rotate_image_bytes_with_history, sha256_hex, update_semantic_bytes_with_history,
    HistoryPolicy, TRAILER_OVERHEAD,
};
use std::hint::black_box;
use std::time::Instant;

static BASE64_PNG: &[u8] = include_bytes!("../../../demo/base.png");
static BASE512_PNG: &[u8] = include_bytes!("../../../demo/base512.png");
static SAMPLE_SIF: &[u8] = include_bytes!("../../../demo/sample.sif");
static MECH_SIF: &[u8] = include_bytes!("../../../demo/sample_mech.sif");
static HD_SIF: &[u8] = include_bytes!("../../../demo/sample_hd.sif");

fn num(v: usize) -> Value {
    Value::Number(v.to_string())
}
fn fnum(f: f64) -> Value {
    Value::Number(format!("{:.3}", f))
}
fn strv(s: &str) -> Value {
    Value::String(s.to_string())
}
fn obj(pairs: Vec<(&str, Value)>) -> Value {
    Value::Object(pairs.into_iter().map(|(k, v)| (k.to_string(), v)).collect())
}

struct BenchRec {
    name: String,
    reps: usize,
    total_ms: f64,
    us_per_op: f64,
    sink: usize,
}

fn bench<F: FnMut() -> usize>(name: &str, reps: usize, mut f: F) -> BenchRec {
    for _ in 0..(reps / 10).max(1) {
        black_box(f());
    }
    let t = Instant::now();
    let mut sink = 0usize;
    for _ in 0..reps {
        sink = sink.wrapping_add(black_box(f()));
    }
    let total_ms = t.elapsed().as_secs_f64() * 1000.0;
    BenchRec {
        name: name.to_string(),
        reps,
        total_ms,
        us_per_op: total_ms * 1000.0 / reps as f64,
        sink,
    }
}

fn bench_value(r: &BenchRec) -> Value {
    obj(vec![
        ("name", strv(&r.name)),
        ("reps", num(r.reps)),
        ("total_ms", fnum(r.total_ms)),
        ("us_per_op", fnum(r.us_per_op)),
        ("sink", num(r.sink)),
    ])
}

fn payload_len(sif: &[u8], base_len: usize) -> usize {
    sif.len() - base_len - TRAILER_OVERHEAD
}

fn ops_count(sif: &[u8]) -> usize {
    let (_, sem) = decode_bytes(sif).expect("链上输出必须可解码");
    sem.get("extensions")
        .and_then(|e| e.get("x_image_ops"))
        .and_then(Value::as_array)
        .map_or(0, |a| a.len())
}

struct ChainCp {
    step: usize,
    payload: usize,
    file: usize,
    ops: usize,
    cum_ms: f64,
    us_per_op: f64,
}

fn chain(policy: HistoryPolicy, steps: usize) -> (f64, Vec<ChainCp>) {
    let (base_img, semantic) = decode_bytes(SAMPLE_SIF).expect("夹具合法");
    let mut cur = encode_bytes(base_img, &semantic).expect("重编码成功");
    let t = Instant::now();
    let mut cps = Vec::new();
    for step in 1..=steps {
        let (nb, side) = if step % 2 == 0 {
            (BASE512_PNG, 512u32)
        } else {
            (BASE64_PNG, 64u32)
        };
        cur = rescale_image_bytes_with_history(&cur, nb, side, side, None, policy)
            .expect("链上 rescale 成功");
        if matches!(step, 1 | 10 | 50 | 100 | 200) && step <= steps {
            let cum_ms = t.elapsed().as_secs_f64() * 1000.0;
            cps.push(ChainCp {
                step,
                payload: payload_len(&cur, nb.len()),
                file: cur.len(),
                ops: ops_count(&cur),
                cum_ms,
                us_per_op: cum_ms * 1000.0 / step as f64,
            });
        }
    }
    (t.elapsed().as_secs_f64() * 1000.0, cps)
}

fn policy_value(name: &str, total_ms: f64, steps: usize, cps: &[ChainCp]) -> Value {
    obj(vec![
        ("policy", strv(name)),
        ("steps", num(steps)),
        ("total_ms", fnum(total_ms)),
        ("avg_us_per_op", fnum(total_ms * 1000.0 / steps as f64)),
        (
            "checkpoints",
            Value::Array(
                cps.iter()
                    .map(|c| {
                        obj(vec![
                            ("step", num(c.step)),
                            ("payload_bytes", num(c.payload)),
                            ("file_bytes", num(c.file)),
                            ("x_image_ops", num(c.ops)),
                            ("cum_ms", fnum(c.cum_ms)),
                            ("cum_avg_us", fnum(c.us_per_op)),
                        ])
                    })
                    .collect(),
            ),
        ),
    ])
}

fn main() {
    let generated_at = std::env::args()
        .nth(1)
        .unwrap_or_else(|| "unknown".to_string());
    let (_, semantic) = decode_bytes(SAMPLE_SIF).expect("夹具合法");
    let patch = sif_core::json::parse(
        r#"{"caption":{"short":"bench","detailed":"bench detailed","tags":["x"],"confidence":0.5}}"#,
    )
    .expect("patch 合法");

    // ---- 原语级 ----
    let primitives = vec![
        bench_value(&bench("sha256_hex(base64 369B)", 20000, || {
            sha256_hex(BASE64_PNG).len()
        })),
        bench_value(&bench("sha256_hex(base512 2901B)", 10000, || {
            sha256_hex(BASE512_PNG).len()
        })),
        bench_value(&bench("image_dimensions(png header only)", 20000, || {
            let (w, h, _) = image_dimensions(BASE512_PNG).expect("尺寸解析成功");
            (w + h) as usize
        })),
        bench_value(&bench("decode_bytes(sample.sif 3498B)", 10000, || {
            let (_, sem) = decode_bytes(SAMPLE_SIF).expect("解码成功");
            dumps(&sem).len()
        })),
        bench_value(&bench("encode_bytes(base64 + semantic)", 10000, || {
            encode_bytes(BASE64_PNG, &semantic).expect("编码成功").len()
        })),
    ];

    // ---- 图操作（默认 Last 策略，CLI 实际路径）----
    let image_ops = vec![
        bench_value(&bench("rescale 64->512 (history=last)", 5000, || {
            rescale_image_bytes_with_history(
                SAMPLE_SIF, BASE512_PNG, 512, 512, None, HistoryPolicy::Last,
            )
            .expect("rescale 成功")
            .len()
        })),
        bench_value(&bench("crop window[0,0,.5,.5]->256 (last)", 5000, || {
            crop_image_bytes_with_history(
                SAMPLE_SIF, BASE64_PNG, [0.0, 0.0, 0.5, 0.5], 256, 256, None, HistoryPolicy::Last,
            )
            .expect("crop 成功")
            .len()
        })),
        bench_value(&bench("rotate 90 (history=last)", 5000, || {
            rotate_image_bytes_with_history(SAMPLE_SIF, BASE64_PNG, 90, None, HistoryPolicy::Last)
                .expect("rotate 成功")
                .len()
        })),
        bench_value(&bench("flip h (history=last)", 5000, || {
            flip_image_bytes_with_history(SAMPLE_SIF, BASE64_PNG, "h", None, HistoryPolicy::Last)
                .expect("flip 成功")
                .len()
        })),
        bench_value(&bench("update caption (history=last)", 5000, || {
            update_semantic_bytes_with_history(SAMPLE_SIF, &patch, None, HistoryPolicy::Last)
                .expect("update 成功")
                .len()
        })),
    ];

    // ---- 三策略链（200 次连续 rescale）----
    let steps = 200usize;
    let (last_ms, last_cp) = chain(HistoryPolicy::Last, steps);
    let (full_ms, full_cp) = chain(HistoryPolicy::Full, steps);
    let (none_ms, none_cp) = chain(HistoryPolicy::None, steps);

    // ---- 合成 ----
    let compose = vec![
        bench_value(&bench("compose 2 sif (no overlap)", 2000, || {
            compose_sifs(&[SAMPLE_SIF, MECH_SIF]).expect("2 图合成成功").len()
        })),
        bench_value(&bench("compose 3 sif (no overlap)", 1000, || {
            compose_sifs(&[SAMPLE_SIF, MECH_SIF, HD_SIF])
                .expect("3 图合成成功")
                .len()
        })),
    ];

    let out = obj(vec![
        ("generated_at", strv(&generated_at)),
        ("toolchain", strv("rustc 1.100.1 / release+lto+codegen-units=1")),
        (
            "fixtures",
            obj(vec![
                ("base.png", num(BASE64_PNG.len())),
                ("base512.png", num(BASE512_PNG.len())),
                ("sample.sif", num(SAMPLE_SIF.len())),
                ("sample_mech.sif", num(MECH_SIF.len())),
                ("sample_hd.sif", num(HD_SIF.len())),
            ]),
        ),
        ("primitives", Value::Array(primitives)),
        ("image_ops", Value::Array(image_ops)),
        (
            "history_chain",
            obj(vec![
                ("steps", num(steps)),
                ("last", policy_value("last", last_ms, steps, &last_cp)),
                ("full", policy_value("full", full_ms, steps, &full_cp)),
                ("none", policy_value("none", none_ms, steps, &none_cp)),
            ]),
        ),
        ("compose", Value::Array(compose)),
    ]);
    println!("{}", dumps(&out));
}
