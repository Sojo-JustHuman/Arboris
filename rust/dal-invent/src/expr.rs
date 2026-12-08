//! Adım ifadeleri: `x`, `c`, `lo(e)`, `hi(e)`, `T op (e1, e2)`.
//!
//! Python referansı: `src/dal/invent/dsl.py`. Metin biçimi (`expr_text`) ve ayrıştırma
//! (`parse_expr`) birebir aynıdır; programlar iki dil arasında bu metinle taşınır.

use std::fmt;
use std::rc::Rc;

/// Tablodaki işlemler, Python'daki `TABLE_OPS = ("+", "-", "*")` sırasıyla.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Op {
    Add,
    Sub,
    Mul,
}

pub const TABLE_OPS: [Op; 3] = [Op::Add, Op::Sub, Op::Mul];

impl Op {
    pub fn symbol(self) -> char {
        match self {
            Op::Add => '+',
            Op::Sub => '-',
            Op::Mul => '*',
        }
    }

    pub fn from_symbol(c: char) -> Option<Op> {
        match c {
            '+' => Some(Op::Add),
            '-' => Some(Op::Sub),
            '*' => Some(Op::Mul),
            _ => None,
        }
    }

    pub fn index(self) -> usize {
        match self {
            Op::Add => 0,
            Op::Sub => 1,
            Op::Mul => 2,
        }
    }
}

/// Program bu girdide tanımsız (Python'daki `Invalid`).
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Invalid(pub String);

impl fmt::Display for Invalid {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

pub type R<T> = Result<T, Invalid>;

pub fn invalid<T>(msg: &str) -> R<T> {
    Err(Invalid(msg.to_string()))
}

/// İşaretli tek basamaklı olgular: her işlem için `(2·taban − 1)²` hücre.
/// Yalnızca hafızada (dallarda) bulunan olgular doludur; gerisi boştur.
#[derive(Clone, Debug)]
pub struct Table {
    pub base: i64,
    width: i64,
    cells: [Vec<Option<i64>>; 3],
}

impl Table {
    pub fn new(base: i64) -> Table {
        let width = 2 * base - 1;
        let n = (width * width) as usize;
        Table {
            base,
            width,
            cells: [vec![None; n], vec![None; n], vec![None; n]],
        }
    }

    fn slot(&self, x: i64, y: i64) -> Option<usize> {
        let off = self.base - 1;
        if x < -off || x > off || y < -off || y > off {
            return None;
        }
        Some(((x + off) * self.width + (y + off)) as usize)
    }

    pub fn set(&mut self, op: Op, x: i64, y: i64, v: i64) -> bool {
        match self.slot(x, y) {
            Some(i) => {
                self.cells[op.index()][i] = Some(v);
                true
            }
            None => false,
        }
    }

    #[inline]
    pub fn get(&self, op: Op, x: i64, y: i64) -> Option<i64> {
        self.slot(x, y).and_then(|i| self.cells[op.index()][i])
    }

    /// Tablonun içeriği (kararlı sırayla): önbellek anahtarı için.
    pub fn entries(&self) -> Vec<(char, i64, i64, i64)> {
        let off = self.base - 1;
        let mut out = Vec::new();
        for op in TABLE_OPS {
            for x in -off..=off {
                for y in -off..=off {
                    if let Some(v) = self.get(op, x, y) {
                        out.push((op.symbol(), x, y, v));
                    }
                }
            }
        }
        out
    }
}

#[derive(Debug, PartialEq, Eq, Hash)]
pub enum Expr {
    X,
    C,
    Lo(Rc<Expr>),
    Hi(Rc<Expr>),
    T(Op, Rc<Expr>, Rc<Expr>),
}

impl Expr {
    pub fn size(&self) -> usize {
        match self {
            Expr::X | Expr::C => 1,
            Expr::Lo(e) | Expr::Hi(e) => 1 + e.size(),
            Expr::T(_, a, b) => 1 + a.size() + b.size(),
        }
    }

    pub fn text(&self) -> String {
        let mut s = String::new();
        self.write(&mut s);
        s
    }

    fn write(&self, s: &mut String) {
        match self {
            Expr::X => s.push('x'),
            Expr::C => s.push('c'),
            Expr::Lo(e) => {
                s.push_str("lo(");
                e.write(s);
                s.push(')');
            }
            Expr::Hi(e) => {
                s.push_str("hi(");
                e.write(s);
                s.push(')');
            }
            Expr::T(op, a, b) => {
                s.push('T');
                s.push(op.symbol());
                s.push('(');
                a.write(s);
                s.push_str(", ");
                b.write(s);
                s.push(')');
            }
        }
    }

    /// Değerlendirme. Tabloda olmayan bir olgu `Invalid` verir.
    #[inline]
    pub fn eval(&self, x: i64, c: i64, table: &Table) -> R<i64> {
        match self {
            Expr::X => Ok(x),
            Expr::C => Ok(c),
            Expr::Lo(e) => Ok(e.eval(x, c, table)?.rem_euclid(table.base)),
            Expr::Hi(e) => Ok(e.eval(x, c, table)?.div_euclid(table.base)),
            Expr::T(op, a, b) => {
                let u = a.eval(x, c, table)?;
                let v = b.eval(x, c, table)?;
                match table.get(*op, u, v) {
                    Some(r) => Ok(r),
                    None => invalid("tabloda yok"),
                }
            }
        }
    }
}

/// `Expr::text`'in tersi; Python'daki `parse_expr` ile aynı dilbilgisi.
pub fn parse_expr(text: &str) -> Result<Rc<Expr>, String> {
    let s: Vec<char> = text.chars().filter(|c| *c != ' ').collect();
    let mut pos = 0usize;
    let e = walk(&s, &mut pos, text)?;
    if pos != s.len() {
        return Err(format!("adım ifadesi okunamadı: {text:?} (fazla karakter)"));
    }
    Ok(e)
}

fn starts(s: &[char], pos: usize, pat: &str) -> bool {
    let p: Vec<char> = pat.chars().collect();
    pos + p.len() <= s.len() && s[pos..pos + p.len()] == p[..]
}

fn expect(s: &[char], pos: &mut usize, ch: char, text: &str) -> Result<(), String> {
    if *pos < s.len() && s[*pos] == ch {
        *pos += 1;
        Ok(())
    } else {
        Err(format!(
            "adım ifadesi okunamadı: {text:?} ({ch:?} bekleniyordu)"
        ))
    }
}

fn walk(s: &[char], pos: &mut usize, text: &str) -> Result<Rc<Expr>, String> {
    if starts(s, *pos, "x") && !starts(s, *pos, "x(") {
        *pos += 1;
        return Ok(Rc::new(Expr::X));
    }
    if starts(s, *pos, "c") {
        *pos += 1;
        return Ok(Rc::new(Expr::C));
    }
    for tag in ["lo", "hi"] {
        if starts(s, *pos, &format!("{tag}(")) {
            *pos += 3;
            let inner = walk(s, pos, text)?;
            expect(s, pos, ')', text)?;
            return Ok(Rc::new(if tag == "lo" {
                Expr::Lo(inner)
            } else {
                Expr::Hi(inner)
            }));
        }
    }
    if starts(s, *pos, "T") && *pos + 2 < s.len() && s[*pos + 2] == '(' {
        if let Some(op) = Op::from_symbol(s[*pos + 1]) {
            *pos += 3;
            let a = walk(s, pos, text)?;
            expect(s, pos, ',', text)?;
            let b = walk(s, pos, text)?;
            expect(s, pos, ')', text)?;
            return Ok(Rc::new(Expr::T(op, a, b)));
        }
    }
    Err(format!("adım ifadesi okunamadı: {text:?} (konum {})", *pos))
}

/// `scan`'ın adım kuralı.
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
pub struct Step {
    pub out: Rc<Expr>,
    pub carry: Rc<Expr>,
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn roundtrip() {
        for t in [
            "x",
            "c",
            "lo(T+(c, lo(x)))",
            "T+(hi(x), hi(T+(c, lo(x))))",
            "T*(x, c)",
            "hi(hi(x))",
        ] {
            assert_eq!(parse_expr(t).unwrap().text(), t);
        }
        assert!(parse_expr("x + c").is_err());
        assert!(parse_expr("lo(x").is_err());
    }

    #[test]
    fn floor_representation() {
        let mut t = Table::new(10);
        t.set(Op::Add, -4, 0, -4);
        let e = parse_expr("lo(T+(x, c))").unwrap();
        assert_eq!(e.eval(-4, 0, &t).unwrap(), 6);
        let h = parse_expr("hi(T+(x, c))").unwrap();
        assert_eq!(h.eval(-4, 0, &t).unwrap(), -1);
        assert!(e.eval(18, 0, &t).is_err());
    }
}
