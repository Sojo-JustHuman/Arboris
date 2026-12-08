//! Adım ifadelerinin evreni ve adım kuralı araması.
//!
//! Python referansı: `StepSpace` ve `solve_scan` (`src/dal/invent/search.py`). Numaralandırma
//! sırası, gözlemsel denklik budaması ve bütçe davranışı birebir aynıdır; bu yüzden iki uygulama
//! aynı ifadeleri aynı sırayla üretir ve aynı adım kuralını bulur (uyum testleri bunu sınar).
//!
//! Değerler `i16` olarak, ızgara boyunca düz bir dizide tutulur (`NONE` = tanımsız).
//! Onluk tabanda ~13.700 ifade × 1.100 nokta ≈ 30 MB.

use std::collections::HashMap;
use std::hash::{DefaultHasher, Hash, Hasher};
use std::io::{self, Read, Write};
use std::rc::Rc;
use std::time::Instant;

use crate::expr::{parse_expr, Expr, Step, Table, TABLE_OPS};

pub const NONE: i16 = i16::MIN;

pub struct StepSpace {
    pub base: i64,
    pub grid: Vec<(i64, i64)>,
    index: HashMap<(i64, i64), usize>,
    pub exprs: Vec<Rc<Expr>>,
    pub sizes: Vec<u8>,
    vals: Vec<i16>,
    pub seconds: f64,
}

fn grid_for(base: i64) -> Vec<(i64, i64)> {
    let lo = -2 * (base - 1);
    let hi = ((base - 1) * (base - 1)).max(2 * (base - 1));
    let mut g = Vec::new();
    for x in lo..=hi {
        for c in -1..base {
            g.push((x, c));
        }
    }
    g
}

#[inline]
fn opt(v: i16) -> Option<i64> {
    if v == NONE {
        None
    } else {
        Some(v as i64)
    }
}

fn pack(v: Option<i64>) -> i16 {
    match v {
        Some(x) if x > i16::MIN as i64 && x <= i16::MAX as i64 => x as i16,
        // Izgara değerleri küçüktür; sığmayan bir değer tanımsız sayılır (yalnızca çok büyük
        // tabanlarda olabilir ve orada da ızgara dışı olurdu).
        _ => NONE,
    }
}

impl StepSpace {
    pub fn build(table: &Table, max_size: usize, budget: usize) -> StepSpace {
        let t0 = Instant::now();
        let base = table.base;
        let grid = grid_for(base);
        let g = grid.len();
        let index = grid.iter().enumerate().map(|(i, p)| (*p, i)).collect();
        let mut sp = StepSpace {
            base,
            grid,
            index,
            exprs: Vec::new(),
            sizes: Vec::new(),
            vals: Vec::new(),
            seconds: 0.0,
        };
        let mut seen: HashMap<u64, Vec<usize>> = HashMap::new();
        let mut by_size: Vec<Vec<usize>> = vec![Vec::new(); max_size + 2];

        let mut buf: Vec<i16> = vec![0; g];
        // add: tamamen tanımsız ya da önceden görülmüş değerleri atla
        macro_rules! add {
            ($e:expr, $size:expr) => {{
                if buf.iter().all(|v| *v == NONE) {
                    false
                } else {
                    let mut h = DefaultHasher::new();
                    buf.hash(&mut h);
                    let key = h.finish();
                    let dup = seen
                        .get(&key)
                        .map(|ids| ids.iter().any(|&i| sp.vals[i * g..(i + 1) * g] == buf[..]))
                        .unwrap_or(false);
                    if dup {
                        false
                    } else {
                        let id = sp.exprs.len();
                        seen.entry(key).or_default().push(id);
                        sp.exprs.push($e);
                        sp.sizes.push($size as u8);
                        sp.vals.extend_from_slice(&buf);
                        by_size[$size].push(id);
                        true
                    }
                }
            }};
        }

        for (i, (x, _)) in sp.grid.iter().enumerate() {
            buf[i] = pack(Some(*x));
        }
        add!(Rc::new(Expr::X), 1);
        for (i, (_, c)) in sp.grid.iter().enumerate() {
            buf[i] = pack(Some(*c));
        }
        add!(Rc::new(Expr::C), 1);

        'outer: for size in 2..=max_size {
            let prev = by_size[size - 1].clone();
            for &id in &prev {
                for hi in [false, true] {
                    let src = &sp.vals[id * g..(id + 1) * g];
                    for (dst, &v) in buf.iter_mut().zip(src) {
                        *dst = match opt(v) {
                            None => NONE,
                            Some(v) => pack(Some(if hi {
                                v.div_euclid(base)
                            } else {
                                v.rem_euclid(base)
                            })),
                        };
                    }
                    let e = sp.exprs[id].clone();
                    add!(Rc::new(if hi { Expr::Hi(e) } else { Expr::Lo(e) }), size);
                }
            }
            for ls in 1..size.saturating_sub(1) {
                let rs = size - 1 - ls;
                let left = by_size[ls].clone();
                let right = by_size[rs].clone();
                for op in TABLE_OPS {
                    for &a in &left {
                        for &b in &right {
                            let ua = &sp.vals[a * g..(a + 1) * g];
                            let vb = &sp.vals[b * g..(b + 1) * g];
                            for ((dst, &u), &v) in buf.iter_mut().zip(ua).zip(vb) {
                                *dst = match (opt(u), opt(v)) {
                                    (Some(u), Some(v)) => pack(table.get(op, u, v)),
                                    _ => NONE,
                                };
                            }
                            let e = Rc::new(Expr::T(op, sp.exprs[a].clone(), sp.exprs[b].clone()));
                            add!(e, size);
                            if sp.exprs.len() >= budget {
                                break 'outer;
                            }
                        }
                    }
                }
            }
        }
        sp.seconds = t0.elapsed().as_secs_f64();
        sp
    }

    pub fn len(&self) -> usize {
        self.exprs.len()
    }

    pub fn is_empty(&self) -> bool {
        self.exprs.is_empty()
    }

    #[inline]
    fn val(&self, e: usize, p: usize) -> i16 {
        self.vals[e * self.grid.len() + p]
    }

    pub fn pos(&self, x: i64, c: i64) -> Option<usize> {
        self.index.get(&(x, c)).copied()
    }

    /// Her örnekte `scan[adım](sütunlar) == hedef rakamlar` olacak ilk (en küçük) adım kuralı.
    pub fn solve_scan(
        &self,
        columns: &[Vec<i64>],
        targets: &[Vec<i64>],
        max_out: usize,
    ) -> Option<Step> {
        let mut cases: Vec<(Vec<i64>, Vec<i64>)> = Vec::new();
        for (xs, ds) in columns.iter().zip(targets) {
            let n = xs.len().max(ds.len());
            let mut xs = xs.clone();
            xs.resize(n, 0);
            let mut ds = ds.clone();
            ds.resize(n, 0);
            if xs.iter().any(|x| self.pos(*x, 0).is_none()) {
                return None;
            }
            cases.push((xs, ds));
        }
        if cases.is_empty() {
            return None;
        }
        let firsts: Vec<(usize, i64)> = cases
            .iter()
            .map(|(xs, ds)| (self.pos(xs[0], 0).unwrap(), ds[0]))
            .collect();
        let outs: Vec<usize> = (0..self.len())
            .filter(|&e| {
                (self.sizes[e] as usize) <= max_out
                    && firsts.iter().all(|&(p, d)| opt(self.val(e, p)) == Some(d))
            })
            .collect();
        let (xs0, ds0) = &cases[0];
        let all: Vec<usize> = (0..self.len()).collect();
        for &out in &outs {
            let carries: Vec<usize> = if xs0.len() > 1 {
                let need: Vec<i64> = (-1..self.base)
                    .filter(|&c| match self.pos(xs0[1], c) {
                        Some(p) => opt(self.val(out, p)) == Some(ds0[1]),
                        None => false,
                    })
                    .collect();
                let p0 = self.pos(xs0[0], 0).unwrap();
                (0..self.len())
                    .filter(|&e| match opt(self.val(e, p0)) {
                        Some(v) => need.contains(&v),
                        None => false,
                    })
                    .collect()
            } else {
                all.clone()
            };
            for &carry in &carries {
                if self.fits(out, carry, &cases) {
                    return Some(Step {
                        out: self.exprs[out].clone(),
                        carry: self.exprs[carry].clone(),
                    });
                }
            }
        }
        None
    }

    fn fits(&self, out: usize, carry: usize, cases: &[(Vec<i64>, Vec<i64>)]) -> bool {
        for (xs, ds) in cases {
            let mut c: i64 = 0;
            for (x, d) in xs.iter().zip(ds) {
                let p = match self.pos(*x, c) {
                    Some(p) => p,
                    None => return false,
                };
                if opt(self.val(out, p)) != Some(*d) {
                    return false;
                }
                match opt(self.val(carry, p)) {
                    Some(v) => c = v,
                    None => return false,
                }
            }
            if c != 0 {
                return false;
            }
        }
        true
    }

    // ------------------------------------------------------------ kalıcılık
    const MAGIC: &'static [u8; 8] = b"DALSS\x00\x01\x00";

    /// Evreni diske yazar. `key` çağıranın verdiği önbellek anahtarıdır (tablo + ayarlar).
    pub fn save(&self, w: &mut impl Write, key: &str) -> io::Result<()> {
        w.write_all(Self::MAGIC)?;
        write_str(w, key)?;
        w.write_all(&self.base.to_le_bytes())?;
        w.write_all(&(self.grid.len() as u64).to_le_bytes())?;
        w.write_all(&(self.exprs.len() as u64).to_le_bytes())?;
        for (e, s) in self.exprs.iter().zip(&self.sizes) {
            w.write_all(&[*s])?;
            write_str(w, &e.text())?;
        }
        let mut bytes = Vec::with_capacity(self.vals.len() * 2);
        for v in &self.vals {
            bytes.extend_from_slice(&v.to_le_bytes());
        }
        w.write_all(&bytes)?;
        w.write_all(&self.seconds.to_le_bytes())
    }

    /// Diskteki evreni okur. Anahtar tutmazsa `Ok(None)`: çağıran yeniden kurmalı.
    pub fn load(r: &mut impl Read, key: &str) -> io::Result<Option<StepSpace>> {
        let mut magic = [0u8; 8];
        r.read_exact(&mut magic)?;
        if &magic != Self::MAGIC || read_str(r)? != key {
            return Ok(None);
        }
        let base = read_i64(r)?;
        let g = read_u64(r)? as usize;
        let n = read_u64(r)? as usize;
        let grid = grid_for(base);
        if grid.len() != g {
            return Ok(None);
        }
        let mut exprs = Vec::with_capacity(n);
        let mut sizes = Vec::with_capacity(n);
        for _ in 0..n {
            let mut s = [0u8; 1];
            r.read_exact(&mut s)?;
            sizes.push(s[0]);
            let text = read_str(r)?;
            exprs.push(
                parse_expr(&text).map_err(|e| io::Error::new(io::ErrorKind::InvalidData, e))?,
            );
        }
        let mut bytes = vec![0u8; n * g * 2];
        r.read_exact(&mut bytes)?;
        let vals = bytes
            .chunks_exact(2)
            .map(|b| i16::from_le_bytes([b[0], b[1]]))
            .collect();
        let mut f = [0u8; 8];
        r.read_exact(&mut f)?;
        let index = grid.iter().enumerate().map(|(i, p)| (*p, i)).collect();
        Ok(Some(StepSpace {
            base,
            grid,
            index,
            exprs,
            sizes,
            vals,
            seconds: f64::from_le_bytes(f),
        }))
    }
}

fn write_str(w: &mut impl Write, s: &str) -> io::Result<()> {
    w.write_all(&(s.len() as u32).to_le_bytes())?;
    w.write_all(s.as_bytes())
}

fn read_str(r: &mut impl Read) -> io::Result<String> {
    let mut n = [0u8; 4];
    r.read_exact(&mut n)?;
    let mut b = vec![0u8; u32::from_le_bytes(n) as usize];
    r.read_exact(&mut b)?;
    String::from_utf8(b).map_err(|e| io::Error::new(io::ErrorKind::InvalidData, e))
}

fn read_i64(r: &mut impl Read) -> io::Result<i64> {
    let mut b = [0u8; 8];
    r.read_exact(&mut b)?;
    Ok(i64::from_le_bytes(b))
}

fn read_u64(r: &mut impl Read) -> io::Result<u64> {
    let mut b = [0u8; 8];
    r.read_exact(&mut b)?;
    Ok(u64::from_le_bytes(b))
}
