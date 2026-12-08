//! Python referans sürümüyle uyum testi.
//!
//! `vectors.json`, `tools/export_conformance.py` ile Python'dan üretilir.
//! Her vektörde derleme hatası, değerlendirme hatası, değer ve kanonik gösterim
//! Python ile aynı olmalı. Test, geçen/kalan sayısını yazar ve hepsi geçince başarılı olur.

use dal_expr::{compile, Value};
use serde_json::Value as J;

fn expected_value(v: &J) -> Value {
    match v {
        J::Bool(b) => Value::Bool(*b),
        J::String(s) => Value::Str(s.clone()),
        J::Number(n) if n.is_i64() => Value::Int(n.as_i64().unwrap()),
        J::Number(n) => Value::Float(n.as_f64().unwrap()),
        other => panic!("beklenmeyen değer: {other}"),
    }
}

fn same(a: &Value, b: &Value) -> bool {
    match (a, b) {
        (Value::Float(x), Value::Float(y)) => x == y || (x - y).abs() <= 1e-12 * y.abs().max(1.0),
        _ => a == b,
    }
}

#[test]
fn matches_python_reference() {
    let data: J = serde_json::from_str(include_str!("vectors.json")).unwrap();
    let vectors = data["vectors"].as_array().unwrap();
    let mut failures = Vec::new();
    for v in vectors {
        let src = v["source"].as_str().unwrap();
        let exp = &v["expect"];
        let got = compile(src);
        let ok = if exp["compile_error"].as_bool().unwrap() {
            got.is_err()
        } else {
            match got {
                Err(_) => false,
                Ok(e) => {
                    let canon_ok = e.canonical() == exp["canonical"].as_str().unwrap();
                    let res = e.evaluate(&v["context"]);
                    let val_ok = if exp["eval_error"].as_bool().unwrap() {
                        res.is_err()
                    } else {
                        matches!(res, Ok(ref x) if same(x, &expected_value(&exp["value"])))
                    };
                    canon_ok && val_ok
                }
            }
        };
        if !ok {
            failures.push(src.chars().take(60).collect::<String>());
        }
    }
    let passed = vectors.len() - failures.len();
    println!("uyum: {passed}/{} vektör geçti", vectors.len());
    for f in failures.iter().take(10) {
        println!("  kalan: {f}");
    }
    assert!(
        failures.is_empty(),
        "{} vektör henüz geçmiyor",
        failures.len()
    );
}
