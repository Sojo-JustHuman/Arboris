//! `dal_kod_rs`: kod çözücünün adayları toplu denemesi için Python köprüsü.
//! Veri JSON metni olarak geçer (Python'daki ağaçlar listeler ve demetlerdir; JSON'a bire bir çevrilir).

use dal_kod::{degere, dene, eslesenler, govde_kur, Durum, Ornek, Parca};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use serde_json::Value as J;
use std::collections::HashMap;

fn oku(s: &str) -> PyResult<J> {
    serde_json::from_str(s).map_err(|e| PyValueError::new_err(e.to_string()))
}

type Hazirlik = (HashMap<String, String>, Vec<Ornek>, HashMap<String, Parca>);

fn hazirla(anlam: &str, ornekler: &str, parcalar: &str) -> PyResult<Hazirlik> {
    let anlam: HashMap<String, String> =
        serde_json::from_str(anlam).map_err(|e| PyValueError::new_err(e.to_string()))?;
    let mut ornek_listesi = Vec::new();
    for o in oku(ornekler)?
        .as_array()
        .ok_or_else(|| PyValueError::new_err("ornekler"))?
    {
        let a = o.as_array().ok_or_else(|| PyValueError::new_err("ornek"))?;
        let mut girdi = HashMap::new();
        for (k, v) in a[0]
            .as_object()
            .ok_or_else(|| PyValueError::new_err("girdi"))?
        {
            girdi.insert(
                k.clone(),
                degere(v).map_err(|_| PyValueError::new_err("geri"))?,
            );
        }
        ornek_listesi.push(Ornek {
            girdi,
            beklenen: a[1].as_str().unwrap_or("").to_string(),
        });
    }
    let mut parca_haritasi = HashMap::new();
    for (ad, p) in oku(parcalar)?
        .as_object()
        .ok_or_else(|| PyValueError::new_err("parcalar"))?
    {
        let a = p.as_array().ok_or_else(|| PyValueError::new_err("parca"))?;
        let parametreler = a[0]
            .as_array()
            .map(|v| {
                v.iter()
                    .filter_map(|x| x.as_str().map(String::from))
                    .collect()
            })
            .unwrap_or_default();
        parca_haritasi.insert(
            ad.clone(),
            Parca {
                parametreler,
                govde: govde_kur(&a[1], &anlam),
            },
        );
    }
    Ok((anlam, ornek_listesi, parca_haritasi))
}

/// Adayları sırayla dener. Girdiler (JSON metinleri):
/// - `adaylar`: [gövde, …] (gövde: deyim listesi)
/// - `anlam`: {eylem kimliği: kavram adı}
/// - `ornekler`: [[{parametre: değer}, beklenen JSON metni], …]
/// - `parcalar`: {ad: [parametreler, gövde]} (Python'un hazır yapıları hariç)
/// Dönüş: (bulunan sıra ya da -1, Python'a geri verilenler, yakınlar listesi).
#[pyfunction]
#[pyo3(signature = (adaylar, anlam, ornekler, parcalar, adim, yakin_gerek))]
#[allow(clippy::type_complexity)]
fn dene_toplu(
    adaylar: &str,
    anlam: &str,
    ornekler: &str,
    parcalar: &str,
    adim: i64,
    yakin_gerek: bool,
) -> PyResult<(
    i64,
    Vec<usize>,
    Vec<(usize, usize, Vec<String>, usize, Option<String>)>,
)> {
    let (anlam, ornek_listesi, parca_haritasi) = hazirla(anlam, ornekler, parcalar)?;
    let aday_listesi: Vec<Result<_, Durum>> = oku(adaylar)?
        .as_array()
        .ok_or_else(|| PyValueError::new_err("adaylar"))?
        .iter()
        .map(|g| govde_kur(g, &anlam))
        .collect();
    let s = dene(
        &aday_listesi,
        &ornek_listesi,
        &parca_haritasi,
        adim,
        yakin_gerek,
    );
    Ok((s.bulunan.map_or(-1, |i| i as i64), s.geri, s.yakinlar))
}

/// Belirsizlik denetimi: boyutu `sinir`'ı aşmayan ve bütün örnekleri tutturan adaylar; geri verilenler ayrıca.
#[pyfunction]
#[pyo3(signature = (adaylar, anlam, ornekler, parcalar, adim, sinir))]
fn eslesen_adaylar(
    adaylar: &str,
    anlam: &str,
    ornekler: &str,
    parcalar: &str,
    adim: i64,
    sinir: usize,
) -> PyResult<(Vec<usize>, Vec<usize>)> {
    let (anlam, ornek_listesi, parca_haritasi) = hazirla(anlam, ornekler, parcalar)?;
    let liste = oku(adaylar)?;
    let a = liste
        .as_array()
        .ok_or_else(|| PyValueError::new_err("adaylar"))?;
    Ok(eslesenler(
        a,
        &anlam,
        &ornek_listesi,
        &parca_haritasi,
        adim,
        sinir,
    ))
}

#[pymodule]
fn dal_kod_rs(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(dene_toplu, m)?)?;
    m.add_function(wrap_pyfunction!(eslesen_adaylar, m)?)?;
    Ok(())
}
