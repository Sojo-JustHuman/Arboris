//! Program araması: genel liste işlemleri ve kütüphane parçalarından, boyut sırasıyla.
//!
//! Python referansı: `search_program` (`src/dal/invent/search.py`). Aday sırası, gözlemsel
//! denklik budaması, `scan` deliği ve sayaçlar (`tried`, `scan_holes`) birebir aynıdır.
//!
//! Python'dan farkı yalnızca **bütçe**: boyut sınırına ek olarak aday bütçesi (`max_tried`) ve
//! süre sınırı vardır; arama hangisinde durduğunu söyler.

use std::collections::{HashMap, HashSet};
use std::rc::Rc;
use std::time::Instant;

use crate::expr::Table;
use crate::expr::TABLE_OPS;
use crate::program::{evaluate, is_answer, to_digits, Ctx, Env, Leaf, Library, Prog, Value};
use crate::space::StepSpace;

/// Bir örnek: iki girdinin ve cevabın rakamları (en düşük basamak önce). Rakam listesi olarak
/// taşınır ki sayıların büyüklüğü 64 bitle sınırlı olmasın.
#[derive(Clone, Debug)]
pub struct Example {
    pub a: Vec<i64>,
    pub b: Vec<i64>,
    pub target: Vec<i64>,
}

impl Example {
    pub fn from_numbers(a: i64, b: i64, target: i64, base: i64) -> Example {
        Example {
            a: to_digits(a, base),
            b: to_digits(b, base),
            target: to_digits(target, base),
        }
    }
}

#[derive(Clone, Debug)]
pub struct Limits {
    pub max_size: usize,
    pub max_scan_arg: usize,
    pub max_tried: usize,
    pub deadline_s: f64,
    pub eval_budget: usize,
}

impl Default for Limits {
    fn default() -> Self {
        Limits {
            max_size: 7,
            max_scan_arg: 5,
            max_tried: usize::MAX,
            deadline_s: 60.0,
            eval_budget: 20_000,
        }
    }
}

/// Aramanın neden durduğu.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Stop {
    Found,
    /// Boyut sınırına kadar her şey denendi.
    SizeLimit(usize),
    /// Aday bütçesi doldu (o anki boyut).
    Budget(usize),
    /// Süre doldu (o anki boyut).
    Deadline(usize),
}

pub struct SearchResult {
    pub program: Option<Rc<Prog>>,
    pub tried: usize,
    pub scan_holes: usize,
    pub seconds: f64,
    pub stop: Stop,
    pub reached_size: usize,
    /// Boyut başına yeni (gözlemsel olarak farklı) program sayısı: L, LL.
    pub new_per_size: Vec<(usize, usize, usize)>,
}

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
enum Kind {
    L,
    LL,
}

struct Searcher<'a> {
    table: &'a Table,
    space: &'a StepSpace,
    lib: &'a Library,
    envs: Vec<(Value, Value)>,
    targets: Vec<Vec<i64>>,
    limits: Limits,
    by_size: HashMap<(Kind, usize), Vec<Rc<Prog>>>,
    seen: HashSet<(Kind, Vec<Value>)>,
    tried: usize,
    scan_holes: usize,
}

impl<'a> Searcher<'a> {
    fn run(&self, p: &Prog) -> Option<Vec<Value>> {
        let mut out = Vec::with_capacity(self.envs.len());
        for (a, b) in &self.envs {
            let env: Env = [Some(a), Some(b), None, None];
            let mut ctx = Ctx::new(self.table, self.lib, self.limits.eval_budget);
            match evaluate(p, &env, &mut ctx) {
                Ok(v) => out.push(v),
                Err(_) => return None,
            }
        }
        Some(out)
    }

    fn add(&mut self, kind: Kind, p: Rc<Prog>) -> Option<Rc<Prog>> {
        let vals = self.run(&p);
        self.tried += 1;
        let vals = vals?;
        let key = (kind, vals);
        if self.seen.contains(&key) {
            return None;
        }
        let vals = key.1.clone();
        self.seen.insert(key);
        self.by_size
            .entry((kind, p.size()))
            .or_default()
            .push(p.clone());
        if kind == Kind::L {
            return self.check(p, &vals);
        }
        None
    }

    fn check(&mut self, p: Rc<Prog>, vals: &[Value]) -> Option<Rc<Prog>> {
        let base = self.table.base;
        if vals
            .iter()
            .zip(&self.targets)
            .all(|(v, t)| is_answer(v, t, base))
        {
            return Some(p);
        }
        let flat: Option<Vec<Vec<i64>>> = vals
            .iter()
            .map(|v| match v {
                Value::L(x) => Some(x.clone()),
                Value::LL(_) => None,
            })
            .collect();
        if p.size() <= self.limits.max_scan_arg {
            if let Some(cols) = flat {
                self.scan_holes += 1;
                if let Some(step) = self.space.solve_scan(&cols, &self.targets, 6) {
                    return Some(Rc::new(Prog::Scan(step, p)));
                }
            }
        }
        None
    }

    fn level(&self, kind: Kind, size: usize) -> Vec<Rc<Prog>> {
        self.by_size.get(&(kind, size)).cloned().unwrap_or_default()
    }
}

pub fn search_program(
    examples: &[Example],
    table: &Table,
    space: &StepSpace,
    lib: &Library,
    limits: Limits,
) -> SearchResult {
    let t0 = Instant::now();
    let mut s = Searcher {
        table,
        space,
        lib,
        envs: examples
            .iter()
            .map(|e| (Value::L(e.a.clone()), Value::L(e.b.clone())))
            .collect(),
        targets: examples.iter().map(|e| e.target.clone()).collect(),
        limits: limits.clone(),
        by_size: HashMap::new(),
        seen: HashSet::new(),
        tried: 0,
        scan_holes: 0,
    };
    let unary: Vec<usize> = (0..lib.fns.len())
        .filter(|&i| lib.fns[i].params.len() == 1)
        .collect();
    let binary: Vec<usize> = (0..lib.fns.len())
        .filter(|&i| lib.fns[i].params.len() == 2)
        .collect();
    let mut program = None;
    let mut stop = Stop::SizeLimit(limits.max_size);
    let mut new_per_size = Vec::new();

    for leaf in [Leaf::A, Leaf::B] {
        if let Some(found) = s.add(Kind::L, Rc::new(Prog::Leaf(leaf))) {
            program = Some(found);
            break;
        }
    }
    let mut size = 2;
    'sizes: while program.is_none() && size <= limits.max_size {
        if t0.elapsed().as_secs_f64() > limits.deadline_s {
            stop = Stop::Deadline(size);
            break;
        }
        let mut cand: Vec<(Kind, Prog)> = Vec::new();
        for p in s.level(Kind::L, size - 1) {
            for &f in &unary {
                cand.push((Kind::L, Prog::Call(f, vec![p.clone()])));
            }
        }
        for p in s.level(Kind::LL, size - 1) {
            cand.push((Kind::LL, Prog::Shift(p.clone())));
            for &f in &unary {
                cand.push((Kind::LL, Prog::Map(f, p.clone())));
            }
            for &f in &binary {
                cand.push((Kind::L, Prog::Fold(f, p.clone())));
            }
        }
        for ls in 1..size.saturating_sub(1) {
            let rs = size - 1 - ls;
            let left = s.level(Kind::L, ls);
            let right = s.level(Kind::L, rs);
            for p in &left {
                for q in &right {
                    for op in TABLE_OPS {
                        cand.push((Kind::L, Prog::Zip(op, p.clone(), q.clone())));
                        cand.push((Kind::LL, Prog::Outer(op, p.clone(), q.clone())));
                    }
                    for &f in &binary {
                        cand.push((Kind::L, Prog::Call(f, vec![p.clone(), q.clone()])));
                    }
                }
            }
        }
        let before = (s.level(Kind::L, size).len(), s.level(Kind::LL, size).len());
        let mut exhausted = false;
        for (kind, p) in cand {
            if s.tried >= limits.max_tried {
                stop = Stop::Budget(size);
                exhausted = true;
                break;
            }
            if let Some(found) = s.add(kind, Rc::new(p)) {
                program = Some(found);
                break;
            }
        }
        new_per_size.push((
            size,
            s.level(Kind::L, size).len() - before.0,
            s.level(Kind::LL, size).len() - before.1,
        ));
        if exhausted {
            break 'sizes;
        }
        size += 1;
    }
    if program.is_some() {
        stop = Stop::Found;
    }
    SearchResult {
        program,
        tried: s.tried,
        scan_holes: s.scan_holes,
        seconds: t0.elapsed().as_secs_f64(),
        stop,
        reached_size: size.min(limits.max_size),
        new_per_size,
    }
}
