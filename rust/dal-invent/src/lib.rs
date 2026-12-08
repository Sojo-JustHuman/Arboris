//! Dal yapı taşı icadı — Rust çekirdeği.
//!
//! Python referans uygulaması `src/dal/invent/` altındadır. Bu sandık onunla **birebir aynı**
//! sonuçları üretir (aynı ifadeler aynı sırada, aynı adım kuralları, aynı programlar); farkı hızdır.
//! Uyum, `tests/test_invent_rust.py` ile her iki uygulama yan yana çalıştırılarak sınanır.

pub mod expr;
pub mod program;
pub mod search;
pub mod space;

pub use expr::{parse_expr, Expr, Invalid, Op, Step, Table};
pub use program::{Library, Prog, Value};
pub use search::{search_program, Example, Limits, SearchResult, Stop};
pub use space::StepSpace;
