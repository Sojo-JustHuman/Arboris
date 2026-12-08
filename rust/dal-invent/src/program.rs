//! Liste programları: `zip`, `outer`, `shift`, `map`, `fold`, `scan`, `call`.
//!
//! Python referansı: `evaluate`, `scan`, `program_size` (`src/dal/invent/dsl.py`).
//! JSON biçimi Python'daki listelerle birebir aynıdır:
//! `["A"]`, `["zip", "+", P, Q]`, `["scan", {"out": .., "carry": ..}, P]`, `["call", fid, P, Q?]`,
//! `["fold", fid, PP]`, `["outer", op, P, Q]`, `["shift", PP]`, `["map", fid, PP]`.

use std::collections::HashMap;
use std::rc::Rc;

use serde_json::{json, Value as J};

use crate::expr::{invalid, parse_expr, Invalid, Op, Step, Table, R};

#[derive(Debug, PartialEq, Eq, Hash)]
pub enum Prog {
    Leaf(Leaf),
    Zip(Op, Rc<Prog>, Rc<Prog>),
    Scan(Step, Rc<Prog>),
    Call(usize, Vec<Rc<Prog>>),
    Fold(usize, Rc<Prog>),
    Outer(Op, Rc<Prog>, Rc<Prog>),
    Shift(Rc<Prog>),
    Map(usize, Rc<Prog>),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Leaf {
    A,
    B,
    X,
    Y,
}

impl Leaf {
    fn name(self) -> &'static str {
        match self {
            Leaf::A => "A",
            Leaf::B => "B",
            Leaf::X => "X",
            Leaf::Y => "Y",
        }
    }

    fn slot(self) -> usize {
        self as usize
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Hash)]
pub enum Value {
    L(Vec<i64>),
    LL(Vec<Vec<i64>>),
}

/// Kütüphane fonksiyonu. `fid` Python tarafındaki kimliktir (dal kimliği); program
/// içinde fonksiyonlar kütüphanedeki sıra numarasıyla tutulur.
#[derive(Debug)]
pub struct LibFn {
    pub fid: String,
    pub name: String,
    pub params: Vec<Leaf>,
    pub body: Rc<Prog>,
}

pub struct Library {
    pub fns: Vec<LibFn>,
    by_id: HashMap<String, usize>,
}

impl Library {
    pub fn empty() -> Library {
        Library {
            fns: Vec::new(),
            by_id: HashMap::new(),
        }
    }

    /// Python'dan gelen `[{fid, name, params, body}, ...]` listesi. Sıra korunur: bir parça
    /// yalnızca kendinden önce gelen parçalara başvurabilir.
    pub fn from_json(v: &J) -> Result<Library, String> {
        let mut lib = Library::empty();
        let items = v.as_array().ok_or("kütüphane bir liste olmalı")?;
        for item in items {
            let fid = item["fid"].as_str().ok_or("fid eksik")?.to_string();
            let name = item["name"].as_str().unwrap_or(&fid).to_string();
            let params = item["params"]
                .as_array()
                .ok_or("params eksik")?
                .iter()
                .map(|p| match p.as_str() {
                    Some("X") => Ok(Leaf::X),
                    Some("Y") => Ok(Leaf::Y),
                    _ => Err("parametre X ya da Y olmalı".to_string()),
                })
                .collect::<Result<Vec<_>, _>>()?;
            let body = parse_program(&item["body"], &lib)?;
            lib.by_id.insert(fid.clone(), lib.fns.len());
            lib.fns.push(LibFn {
                fid,
                name,
                params,
                body,
            });
        }
        Ok(lib)
    }

    pub fn index(&self, fid: &str) -> Option<usize> {
        self.by_id.get(fid).copied()
    }
}

fn op_of(v: &J) -> Result<Op, String> {
    v.as_str()
        .and_then(|s| s.chars().next())
        .and_then(Op::from_symbol)
        .ok_or_else(|| format!("işlem okunamadı: {v}"))
}

pub fn parse_program(v: &J, lib: &Library) -> Result<Rc<Prog>, String> {
    let a = v
        .as_array()
        .ok_or_else(|| format!("program bir liste olmalı: {v}"))?;
    let tag = a
        .first()
        .and_then(|t| t.as_str())
        .ok_or("program etiketi yok")?;
    let child = |i: usize| -> Result<Rc<Prog>, String> {
        parse_program(a.get(i).ok_or("eksik çocuk")?, lib)
    };
    let fid = |i: usize| -> Result<usize, String> {
        let s = a.get(i).and_then(|x| x.as_str()).ok_or("fid eksik")?;
        lib.index(s).ok_or_else(|| format!("bilinmeyen parça: {s}"))
    };
    Ok(Rc::new(match tag {
        "A" => Prog::Leaf(Leaf::A),
        "B" => Prog::Leaf(Leaf::B),
        "X" => Prog::Leaf(Leaf::X),
        "Y" => Prog::Leaf(Leaf::Y),
        "zip" => Prog::Zip(op_of(&a[1])?, child(2)?, child(3)?),
        "outer" => Prog::Outer(op_of(&a[1])?, child(2)?, child(3)?),
        "scan" => {
            let s = &a[1];
            let out = parse_expr(s["out"].as_str().ok_or("out eksik")?)?;
            let carry = parse_expr(s["carry"].as_str().ok_or("carry eksik")?)?;
            Prog::Scan(Step { out, carry }, child(2)?)
        }
        "shift" => Prog::Shift(child(1)?),
        "map" => Prog::Map(fid(1)?, child(2)?),
        "fold" => Prog::Fold(fid(1)?, child(2)?),
        "call" => Prog::Call(fid(1)?, (2..a.len()).map(child).collect::<Result<_, _>>()?),
        other => return Err(format!("bilinmeyen düğüm: {other}")),
    }))
}

impl Prog {
    pub fn to_json(&self, lib: &Library) -> J {
        let f = |i: &usize| J::String(lib.fns[*i].fid.clone());
        match self {
            Prog::Leaf(l) => json!([l.name()]),
            Prog::Zip(op, p, q) => json!([
                "zip",
                op.symbol().to_string(),
                p.to_json(lib),
                q.to_json(lib)
            ]),
            Prog::Outer(op, p, q) => json!([
                "outer",
                op.symbol().to_string(),
                p.to_json(lib),
                q.to_json(lib)
            ]),
            Prog::Scan(s, p) => {
                json!(["scan", {"out": s.out.text(), "carry": s.carry.text()}, p.to_json(lib)])
            }
            Prog::Shift(p) => json!(["shift", p.to_json(lib)]),
            Prog::Map(i, p) => json!(["map", f(i), p.to_json(lib)]),
            Prog::Fold(i, p) => json!(["fold", f(i), p.to_json(lib)]),
            Prog::Call(i, args) => {
                let mut v = vec![json!("call"), f(i)];
                v.extend(args.iter().map(|a| a.to_json(lib)));
                J::Array(v)
            }
        }
    }

    pub fn size(&self) -> usize {
        match self {
            Prog::Leaf(_) => 1,
            Prog::Zip(_, p, q) | Prog::Outer(_, p, q) => 1 + p.size() + q.size(),
            Prog::Scan(_, p) | Prog::Map(_, p) | Prog::Fold(_, p) | Prog::Shift(p) => 1 + p.size(),
            Prog::Call(_, args) => 1 + args.iter().map(|a| a.size()).sum::<usize>(),
        }
    }
}

/// Değerlendirme bağlamı (Python'daki `Ctx`): tablo, kütüphane, uzunluk ve işlem bütçesi.
pub struct Ctx<'a> {
    pub table: &'a Table,
    pub lib: &'a Library,
    pub max_len: usize,
    pub budget: usize,
    pub steps: usize,
}

impl<'a> Ctx<'a> {
    pub fn new(table: &'a Table, lib: &'a Library, budget: usize) -> Ctx<'a> {
        Ctx {
            table,
            lib,
            max_len: 64,
            budget,
            steps: 0,
        }
    }

    #[inline]
    fn tick(&mut self, n: usize) -> R<()> {
        self.steps += n;
        if self.steps > self.budget {
            return invalid("işlem bütçesi aşıldı");
        }
        Ok(())
    }

    #[inline]
    fn fact(&self, op: Op, x: i64, y: i64) -> R<i64> {
        self.table
            .get(op, x, y)
            .ok_or_else(|| Invalid("tabloda yok".into()))
    }
}

pub type Env<'v> = [Option<&'v Value>; 4];

fn flat(v: Value) -> R<Vec<i64>> {
    match v {
        Value::L(x) => Ok(x),
        Value::LL(_) => invalid("liste bekleniyordu"),
    }
}

fn rows(v: Value) -> R<Vec<Vec<i64>>> {
    match v {
        Value::LL(x) => Ok(x),
        Value::L(_) => invalid("satır listesi bekleniyordu"),
    }
}

pub fn evaluate(p: &Prog, env: &Env, ctx: &mut Ctx) -> R<Value> {
    match p {
        Prog::Leaf(l) => env[l.slot()]
            .cloned()
            .ok_or_else(|| Invalid("tanımsız değişken".into())),
        Prog::Zip(op, a, b) => {
            let xs = flat(evaluate(a, env, ctx)?)?;
            let ys = flat(evaluate(b, env, ctx)?)?;
            let n = xs.len().max(ys.len());
            ctx.tick(n)?;
            let mut out = Vec::with_capacity(n);
            for i in 0..n {
                out.push(ctx.fact(*op, *xs.get(i).unwrap_or(&0), *ys.get(i).unwrap_or(&0))?);
            }
            Ok(Value::L(out))
        }
        Prog::Scan(step, a) => {
            let xs = flat(evaluate(a, env, ctx)?)?;
            Ok(Value::L(scan(step, &xs, ctx)?))
        }
        Prog::Outer(op, a, b) => {
            let xs = flat(evaluate(a, env, ctx)?)?;
            let ys = flat(evaluate(b, env, ctx)?)?;
            ctx.tick(xs.len() * ys.len())?;
            let mut out = Vec::with_capacity(ys.len());
            for y in &ys {
                let mut row = Vec::with_capacity(xs.len());
                for x in &xs {
                    row.push(ctx.fact(*op, *x, *y)?);
                }
                out.push(row);
            }
            Ok(Value::LL(out))
        }
        Prog::Shift(a) => {
            let rs = rows(evaluate(a, env, ctx)?)?;
            Ok(Value::LL(
                rs.into_iter()
                    .enumerate()
                    .map(|(j, r)| {
                        let mut v = vec![0; j];
                        v.extend(r);
                        v
                    })
                    .collect(),
            ))
        }
        Prog::Map(f, a) => {
            let rs = rows(evaluate(a, env, ctx)?)?;
            let mut out = Vec::with_capacity(rs.len());
            for r in rs {
                out.push(flat(call(*f, vec![Value::L(r)], ctx)?)?);
            }
            Ok(Value::LL(out))
        }
        Prog::Fold(f, a) => {
            let rs = rows(evaluate(a, env, ctx)?)?;
            let mut it = rs.into_iter();
            let mut acc = match it.next() {
                None => return Ok(Value::L(vec![0])),
                Some(r) => Value::L(r),
            };
            for r in it {
                acc = call(*f, vec![acc, Value::L(r)], ctx)?;
            }
            Ok(acc)
        }
        Prog::Call(f, args) => {
            let mut vals = Vec::with_capacity(args.len());
            for a in args {
                vals.push(evaluate(a, env, ctx)?);
            }
            call(*f, vals, ctx)
        }
    }
}

pub fn call(f: usize, args: Vec<Value>, ctx: &mut Ctx) -> R<Value> {
    let lib = ctx.lib;
    let func = &lib.fns[f];
    if args.len() != func.params.len() {
        return invalid("parça yanlış sayıda girdiyle çağrıldı");
    }
    let mut env: Env = [None; 4];
    for (p, v) in func.params.iter().zip(&args) {
        env[p.slot()] = Some(v);
    }
    evaluate(&func.body, &env, ctx)
}

pub fn scan(step: &Step, xs: &[i64], ctx: &mut Ctx) -> R<Vec<i64>> {
    let mut out = Vec::new();
    let mut c = 0i64;
    let mut i = 0usize;
    while i < xs.len() || c != 0 {
        if out.len() >= ctx.max_len {
            return invalid("tarama bitmiyor");
        }
        let x = *xs.get(i).unwrap_or(&0);
        ctx.tick(1)?;
        let o = step.out.eval(x, c, ctx.table)?;
        c = step.carry.eval(x, c, ctx.table)?;
        out.push(o);
        i += 1;
    }
    Ok(out)
}

pub fn to_digits(mut n: i64, base: i64) -> Vec<i64> {
    let mut out = Vec::new();
    loop {
        out.push(n.rem_euclid(base));
        n = n.div_euclid(base);
        if n == 0 {
            return out;
        }
    }
}

/// `v` geçerli bir sayı yazımı mı ve `target` ile aynı değeri mi gösteriyor
/// (Python'daki `_is_answer`: iki geçerli yazım, yüksek basamaktaki sıfırlar hariç eşitse eşittir).
pub fn is_answer(v: &Value, target: &[i64], base: i64) -> bool {
    let ds = match v {
        Value::L(ds) => ds,
        Value::LL(_) => return false,
    };
    if ds.is_empty() || ds.iter().any(|d| *d < 0 || *d >= base) {
        return false;
    }
    trim(ds) == trim(target)
}

fn trim(ds: &[i64]) -> &[i64] {
    let mut n = ds.len();
    while n > 1 && ds[n - 1] == 0 {
        n -= 1;
    }
    &ds[..n]
}
