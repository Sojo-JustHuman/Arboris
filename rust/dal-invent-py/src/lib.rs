//! `dal_invent_rs`: Python için ince köprü. Bütün mantık `dal-invent` sandığındadır.

use std::collections::HashMap;
use std::fs::File;
use std::io::{BufReader, BufWriter};

use dal_invent::expr::{Op, Table};
use dal_invent::program::Library;
use dal_invent::search::{search_program as rs_search, Example, Limits, Stop};
use dal_invent::space::StepSpace;
use pyo3::exceptions::{PyIOError, PyValueError};
use pyo3::prelude::*;

fn table_from(base: i64, cells: HashMap<(String, i64, i64), i64>) -> PyResult<Table> {
    let mut t = Table::new(base);
    for ((op, x, y), v) in cells {
        let op = op
            .chars()
            .next()
            .and_then(Op::from_symbol)
            .ok_or_else(|| PyValueError::new_err(format!("işlem: {op}")))?;
        t.set(op, x, y, v); // aralık dışı olgular sessizce atlanır (Python'daki table.get gibi)
    }
    Ok(t)
}

/// Adım ifadelerinin evreni.
#[pyclass(unsendable)]
struct RustStepSpace {
    inner: StepSpace,
    table: Table,
}

#[pymethods]
impl RustStepSpace {
    #[new]
    #[pyo3(signature = (table, base=10, max_size=8, budget=40_000))]
    fn new(
        table: HashMap<(String, i64, i64), i64>,
        base: i64,
        max_size: usize,
        budget: usize,
    ) -> PyResult<Self> {
        let t = table_from(base, table)?;
        let inner = StepSpace::build(&t, max_size, budget);
        Ok(RustStepSpace { inner, table: t })
    }

    /// Diskten okur; anahtar ya da biçim tutmazsa None.
    #[staticmethod]
    #[pyo3(signature = (path, key, table, base=10))]
    fn load(
        path: &str,
        key: &str,
        table: HashMap<(String, i64, i64), i64>,
        base: i64,
    ) -> PyResult<Option<Self>> {
        let f = match File::open(path) {
            Ok(f) => f,
            Err(_) => return Ok(None),
        };
        let t = table_from(base, table)?;
        match StepSpace::load(&mut BufReader::new(f), key) {
            Ok(Some(inner)) if inner.base == base => Ok(Some(RustStepSpace { inner, table: t })),
            _ => Ok(None),
        }
    }

    fn save(&self, path: &str, key: &str) -> PyResult<()> {
        let f = File::create(path).map_err(|e| PyIOError::new_err(e.to_string()))?;
        self.inner
            .save(&mut BufWriter::new(f), key)
            .map_err(|e| PyIOError::new_err(e.to_string()))
    }

    fn __len__(&self) -> usize {
        self.inner.len()
    }

    #[getter]
    fn count(&self) -> usize {
        self.inner.len()
    }

    #[getter]
    fn seconds(&self) -> f64 {
        self.inner.seconds
    }

    #[getter]
    fn base(&self) -> i64 {
        self.inner.base
    }

    /// İlk `limit` ifadenin metni ve boyutu (uyum testleri için).
    #[pyo3(signature = (limit=None))]
    fn texts(&self, limit: Option<usize>) -> Vec<(String, u8)> {
        let n = limit.unwrap_or(self.inner.len()).min(self.inner.len());
        (0..n)
            .map(|i| (self.inner.exprs[i].text(), self.inner.sizes[i]))
            .collect()
    }

    #[pyo3(signature = (columns, targets, max_out=6))]
    fn solve_scan(
        &self,
        columns: Vec<Vec<i64>>,
        targets: Vec<Vec<i64>>,
        max_out: usize,
    ) -> Option<(String, String)> {
        self.inner
            .solve_scan(&columns, &targets, max_out)
            .map(|s| (s.out.text(), s.carry.text()))
    }
}

/// Program araması. Dönüş: (program_json | None, tried, scan_holes, seconds, durma nedeni,
/// ulaşılan boyut, boyut başına yeni program sayıları).
#[pyfunction]
#[pyo3(signature = (examples, space, lib_json, max_size=7, max_scan_arg=5, max_tried=None, deadline_s=60.0))]
#[allow(clippy::type_complexity, clippy::too_many_arguments)]
fn search_program(
    examples: Vec<(Vec<i64>, Vec<i64>, Vec<i64>)>,
    space: &RustStepSpace,
    lib_json: &str,
    max_size: usize,
    max_scan_arg: usize,
    max_tried: Option<usize>,
    deadline_s: f64,
) -> PyResult<(
    Option<String>,
    usize,
    usize,
    f64,
    (String, usize),
    usize,
    Vec<(usize, usize, usize)>,
)> {
    let v: serde_json::Value =
        serde_json::from_str(lib_json).map_err(|e| PyValueError::new_err(e.to_string()))?;
    let lib = Library::from_json(&v).map_err(PyValueError::new_err)?;
    let exs: Vec<Example> = examples
        .into_iter()
        .map(|(a, b, target)| Example { a, b, target })
        .collect();
    let limits = Limits {
        max_size,
        max_scan_arg,
        max_tried: max_tried.unwrap_or(usize::MAX),
        deadline_s,
        ..Limits::default()
    };
    let r = rs_search(&exs, &space.table, &space.inner, &lib, limits);
    let program = r.program.map(|p| p.to_json(&lib).to_string());
    let stop = match r.stop {
        Stop::Found => ("bulundu".to_string(), 0),
        Stop::SizeLimit(k) => ("boyut sınırı".to_string(), k),
        Stop::Budget(k) => ("aday bütçesi".to_string(), k),
        Stop::Deadline(k) => ("süre".to_string(), k),
    };
    Ok((
        program,
        r.tried,
        r.scan_holes,
        r.seconds,
        stop,
        r.reached_size,
        r.new_per_size,
    ))
}

#[pymodule]
fn dal_invent_rs(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<RustStepSpace>()?;
    m.add_function(wrap_pyfunction!(search_program, m)?)?;
    m.add("FORMAT_VERSION", 1)?;
    Ok(())
}
