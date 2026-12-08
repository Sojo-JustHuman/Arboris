//! Kod çözücünün kafada çalıştırma yorumlayıcısı: `dal.kod.kesif.yorumla` ve `dal.kod.cozucu._dene`'nin
//! birebir karşılığı. Python sürümü referanstır; bu sandık onunla aynı sonucu verir (uyum testleri:
//! `tests/test_kod_rust.py`).
//!
//! Python'a özgü olup burada birebir yapılamayan durumlarda (Python'un sınırsız tam sayıları `i64`'ü aşınca,
//! Python'un hazır yapıları `py|…` çağrılınca) aday **geri verilir**: Python onu kendisi değerlendirir.
//! Böylece sonuç her durumda Python'unkiyle aynıdır.

use serde_json::Value as J;
use std::collections::HashMap;

/// Kafadaki değerler (Python karşılıkları: int, bool, str, list, None).
#[derive(Clone, Debug)]
pub enum V {
    Int(i64),
    Bool(bool),
    Str(String),
    List(Vec<V>),
    None,
}

/// Değerlendirme sonucu hata olmadan bitmediyse: `Hata` Python'da da hata; `Geri` Python'a bırak.
#[derive(Debug, PartialEq)]
pub enum Durum {
    Hata,
    Geri,
}

type R<T> = Result<T, Durum>;

#[derive(Clone, Debug)]
pub enum Ifade {
    Sayi(V),
    Ad(String),
    Liste(Vec<V>),
    Parca(String, Vec<Ifade>),
    Islem(String, Vec<Ifade>), // kavram adı (topla, esit…) ya da bilinmeyen eylem
}

#[derive(Clone, Debug)]
pub enum Deyim {
    Yazdir(Ifade),
    Dondur(Ifade),
    Ata(String, Ifade),
    Eger(Ifade, Vec<Deyim>),
    Dongu(String, Ifade, Vec<Deyim>),
    Bilinmeyen,
}

pub struct Parca {
    pub parametreler: Vec<String>,
    pub govde: Result<Vec<Deyim>, Durum>,
}

pub struct Baglam<'a> {
    pub parcalar: &'a HashMap<String, Parca>,
    pub kalan: i64,
    pub derinlik: u32,
}

// ------------------------------------------------------------------ JSON → değer, ağaç
pub fn degere(j: &J) -> R<V> {
    Ok(match j {
        J::Null => V::None,
        J::Bool(b) => V::Bool(*b),
        J::Number(n) => V::Int(n.as_i64().ok_or(Durum::Geri)?),
        J::String(s) => V::Str(s.clone()),
        J::Array(a) => V::List(a.iter().map(degere).collect::<R<Vec<V>>>()?),
        J::Object(_) => return Err(Durum::Geri),
    })
}

fn ifade_kur(j: &J, anlam: &HashMap<String, String>) -> R<Ifade> {
    let a = j.as_array().ok_or(Durum::Hata)?;
    let bas = a.first().and_then(|x| x.as_str()).ok_or(Durum::Hata)?;
    Ok(match bas {
        "sayi" | "metin" => Ifade::Sayi(degere(a.get(1).ok_or(Durum::Hata)?)?),
        "liste" => match degere(a.get(1).ok_or(Durum::Hata)?)? {
            V::List(v) => Ifade::Liste(v),
            _ => return Err(Durum::Geri),
        },
        "ad" => Ifade::Ad(
            a.get(1)
                .and_then(|x| x.as_str())
                .ok_or(Durum::Hata)?
                .to_string(),
        ),
        "parca" => {
            let ad = a
                .get(1)
                .and_then(|x| x.as_str())
                .ok_or(Durum::Hata)?
                .to_string();
            let args = a[2..]
                .iter()
                .map(|x| ifade_kur(x, anlam))
                .collect::<R<Vec<_>>>()?;
            Ifade::Parca(ad, args)
        }
        eid => {
            let kavram = anlam.get(eid).cloned().unwrap_or_default();
            let args = a[1..]
                .iter()
                .map(|x| ifade_kur(x, anlam))
                .collect::<R<Vec<_>>>()?;
            Ifade::Islem(kavram, args)
        }
    })
}

pub fn govde_kur(j: &J, anlam: &HashMap<String, String>) -> R<Vec<Deyim>> {
    let a = j.as_array().ok_or(Durum::Hata)?;
    a.iter().map(|d| deyim_kur(d, anlam)).collect()
}

fn ad_al(j: Option<&J>) -> R<String> {
    // ("ad", "t")
    let a = j.and_then(|x| x.as_array()).ok_or(Durum::Hata)?;
    Ok(a.get(1)
        .and_then(|x| x.as_str())
        .ok_or(Durum::Hata)?
        .to_string())
}

fn deyim_kur(j: &J, anlam: &HashMap<String, String>) -> R<Deyim> {
    let a = j.as_array().ok_or(Durum::Hata)?;
    let eid = a.first().and_then(|x| x.as_str()).ok_or(Durum::Hata)?;
    let k = anlam.get(eid).map(String::as_str).unwrap_or("");
    let ifd = |i: usize| -> R<Ifade> { ifade_kur(a.get(i).ok_or(Durum::Hata)?, anlam) };
    Ok(match k {
        "yazdir" => Deyim::Yazdir(ifd(1)?),
        "dondur" => Deyim::Dondur(ifd(1)?),
        "ata" => Deyim::Ata(ad_al(a.get(1))?, ifd(2)?),
        "eger" => Deyim::Eger(ifd(1)?, govde_kur(a.get(2).ok_or(Durum::Hata)?, anlam)?),
        "dongu" => Deyim::Dongu(
            ad_al(a.get(1))?,
            ifd(2)?,
            govde_kur(a.get(3).ok_or(Durum::Hata)?, anlam)?,
        ),
        _ => Deyim::Bilinmeyen,
    })
}

// ------------------------------------------------------------------ Python anlamları
fn tam(a: &V) -> R<i64> {
    // _tam: yalnızca tam sayı (doğru/yanlış sayı değildir)
    match a {
        V::Int(i) => Ok(*i),
        _ => Err(Durum::Hata),
    }
}

fn py_esit(a: &V, b: &V) -> bool {
    match (a, b) {
        (V::Int(x), V::Int(y)) => x == y,
        (V::Bool(x), V::Bool(y)) => x == y,
        (V::Int(x), V::Bool(y)) | (V::Bool(y), V::Int(x)) => *x == *y as i64,
        (V::Str(x), V::Str(y)) => x == y,
        (V::List(x), V::List(y)) => {
            x.len() == y.len() && x.iter().zip(y).all(|(p, q)| py_esit(p, q))
        }
        (V::None, V::None) => true,
        _ => false,
    }
}

fn dogru_mu(a: &V) -> bool {
    match a {
        V::Int(i) => *i != 0,
        V::Bool(b) => *b,
        V::Str(s) => !s.is_empty(),
        V::List(l) => !l.is_empty(),
        V::None => false,
    }
}

fn taban_bolme(a: i64, b: i64) -> R<i64> {
    if b == 0 {
        return Err(Durum::Hata);
    }
    let q = a.checked_div(b).ok_or(Durum::Geri)?;
    Ok(if (a % b != 0) && ((a < 0) != (b < 0)) {
        q - 1
    } else {
        q
    })
}

fn kalan_al(a: i64, b: i64) -> R<i64> {
    if b == 0 {
        return Err(Durum::Hata);
    }
    let r = a.checked_rem(b).ok_or(Durum::Geri)?;
    Ok(if r != 0 && ((r < 0) != (b < 0)) {
        r + b
    } else {
        r
    })
}

fn islem(k: &str, args: Vec<V>) -> R<V> {
    let ikili = |args: &Vec<V>| -> R<(V, V)> {
        if args.len() != 2 {
            return Err(Durum::Hata);
        }
        Ok((args[0].clone(), args[1].clone()))
    };
    Ok(match k {
        "topla" => match ikili(&args)? {
            (V::List(mut x), V::List(y)) => {
                x.extend(y);
                V::List(x)
            }
            (V::Str(x), V::Str(y)) => V::Str(x + &y),
            (a, b) => V::Int(tam(&a)?.checked_add(tam(&b)?).ok_or(Durum::Geri)?),
        },
        "cikar" => {
            let (a, b) = ikili(&args)?;
            V::Int(tam(&a)?.checked_sub(tam(&b)?).ok_or(Durum::Geri)?)
        }
        "carp" => {
            let (a, b) = ikili(&args)?;
            V::Int(tam(&a)?.checked_mul(tam(&b)?).ok_or(Durum::Geri)?)
        }
        "bol_tam" => {
            let (a, b) = ikili(&args)?;
            V::Int(taban_bolme(tam(&a)?, tam(&b)?)?)
        }
        "kalan" => {
            let (a, b) = ikili(&args)?;
            V::Int(kalan_al(tam(&a)?, tam(&b)?)?)
        }
        "esit" => {
            let (a, b) = ikili(&args)?;
            V::Bool(py_esit(&a, &b))
        }
        "kucuk" => match ikili(&args)? {
            (V::Str(x), V::Str(y)) => V::Bool(x < y), // UTF-8 bayt sırası = kod noktası sırası
            (a, b) => V::Bool(tam(&a)? < tam(&b)?),
        },
        "uzunluk" => {
            if args.len() != 1 {
                return Err(Durum::Hata);
            }
            match &args[0] {
                V::List(l) => V::Int(l.len() as i64),
                V::Str(s) => V::Int(s.chars().count() as i64),
                _ => return Err(Durum::Hata),
            }
        }
        "indeks" => {
            let (a, b) = ikili(&args)?;
            let i = tam(&b)?;
            match a {
                V::List(l) => {
                    if i < 0 || i as usize >= l.len() {
                        return Err(Durum::Hata);
                    }
                    l[i as usize].clone()
                }
                V::Str(s) => {
                    let c = s
                        .chars()
                        .nth(usize::try_from(i).map_err(|_| Durum::Hata)?)
                        .ok_or(Durum::Hata)?;
                    V::Str(c.to_string())
                }
                _ => return Err(Durum::Hata),
            }
        }
        _ => return Err(Durum::Hata), // bilinmeyen kavram ya da bir deyim ifade yerinde: Python'da da hata
    })
}

// ------------------------------------------------------------------ yorumlayıcı
fn ifade(e: &Ifade, ortam: &HashMap<String, V>, b: &mut Baglam) -> R<V> {
    match e {
        Ifade::Sayi(v) => Ok(v.clone()),
        Ifade::Liste(v) => Ok(V::List(v.clone())),
        Ifade::Ad(a) => ortam.get(a).cloned().ok_or(Durum::Hata),
        Ifade::Islem(k, args) => {
            let vs = args
                .iter()
                .map(|x| ifade(x, ortam, b))
                .collect::<R<Vec<V>>>()?;
            islem(k, vs)
        }
        Ifade::Parca(ad, args) => {
            if ad.starts_with("py|") {
                return Err(Durum::Geri); // Python'un hazır yapısı: Python değerlendirir
            }
            let p = b.parcalar.get(ad).ok_or(Durum::Hata)?;
            let vs = args
                .iter()
                .map(|x| ifade(x, ortam, b))
                .collect::<R<Vec<V>>>()?;
            if vs.len() != p.parametreler.len() {
                return Err(Durum::Hata);
            }
            let govde = match &p.govde {
                Ok(g) => g,
                Err(Durum::Geri) => return Err(Durum::Geri),
                Err(Durum::Hata) => return Err(Durum::Hata),
            };
            if b.derinlik > 64 {
                return Err(Durum::Hata);
            }
            let mut ic: HashMap<String, V> = p.parametreler.iter().cloned().zip(vs).collect();
            b.derinlik += 1;
            let r = blok(govde, &mut ic, b);
            b.derinlik -= 1;
            // Python: iç sonuç JSON'a yazılıp geri okunur; sonuç döndürmeyen parça None verir (hata değil)
            Ok(r?.unwrap_or(V::None))
        }
    }
}

fn blok(g: &[Deyim], ortam: &mut HashMap<String, V>, b: &mut Baglam) -> R<Option<V>> {
    for d in g {
        match d {
            Deyim::Yazdir(e) => {
                ifade(e, ortam, b)?;
            }
            Deyim::Dondur(e) => return Ok(Some(ifade(e, ortam, b)?)),
            Deyim::Ata(ad, e) => {
                let v = ifade(e, ortam, b)?;
                ortam.insert(ad.clone(), v);
            }
            Deyim::Eger(k, ic) => {
                if dogru_mu(&ifade(k, ortam, b)?) {
                    if let Some(v) = blok(ic, ortam, b)? {
                        return Ok(Some(v));
                    }
                }
            }
            Deyim::Dongu(sayac, n, ic) => {
                let n = match ifade(n, ortam, b)? {
                    V::Int(i) => i,
                    V::Bool(x) => x as i64,
                    _ => return Err(Durum::Hata),
                };
                if n > b.kalan {
                    return Err(Durum::Hata); // adım sınırı
                }
                b.kalan -= n.max(0);
                for i in 0..n.max(0) {
                    ortam.insert(sayac.clone(), V::Int(i));
                    if let Some(v) = blok(ic, ortam, b)? {
                        return Ok(Some(v));
                    }
                }
            }
            Deyim::Bilinmeyen => return Err(Durum::Hata),
        }
    }
    Ok(None)
}

/// `yorumla`: (değer JSON'u, hata mı). `Err(Geri)`: Python'a bırak.
pub fn yorumla(g: &[Deyim], girdiler: &HashMap<String, V>, b: &mut Baglam) -> R<(String, bool)> {
    let mut ortam = girdiler.clone();
    match blok(g, &mut ortam, b) {
        Ok(Some(v)) => Ok((json_yaz(&v), false)),
        Ok(None) => Ok(("null".to_string(), false)),
        Err(Durum::Hata) => Ok((String::new(), true)),
        Err(Durum::Geri) => Err(Durum::Geri),
    }
}

// ------------------------------------------------------------------ Python json.dumps(ensure_ascii=False)
pub fn json_yaz(v: &V) -> String {
    let mut s = String::new();
    yaz(v, &mut s);
    s
}

fn yaz(v: &V, s: &mut String) {
    match v {
        V::Int(i) => s.push_str(&i.to_string()),
        V::Bool(b) => s.push_str(if *b { "true" } else { "false" }),
        V::None => s.push_str("null"),
        V::Str(t) => {
            s.push('"');
            for c in t.chars() {
                match c {
                    '"' => s.push_str("\\\""),
                    '\\' => s.push_str("\\\\"),
                    '\n' => s.push_str("\\n"),
                    '\r' => s.push_str("\\r"),
                    '\t' => s.push_str("\\t"),
                    '\u{08}' => s.push_str("\\b"),
                    '\u{0c}' => s.push_str("\\f"),
                    c if (c as u32) < 0x20 => s.push_str(&format!("\\u{:04x}", c as u32)),
                    c => s.push(c),
                }
            }
            s.push('"');
        }
        V::List(l) => {
            s.push('[');
            for (i, x) in l.iter().enumerate() {
                if i > 0 {
                    s.push_str(", ");
                }
                yaz(x, s);
            }
            s.push(']');
        }
    }
}

// ------------------------------------------------------------------ adayları toplu denemek (_dene)
pub struct Ornek {
    pub girdi: HashMap<String, V>,
    pub beklenen: String,
}

/// Yakın aday kaydı: (adayın sırası, tutan örnek, imza, ilk yanlış örneğin sırası, o örnekteki değer JSON'u ya da None).
pub type Yakin = (usize, usize, Vec<String>, usize, Option<String>);

pub struct Sonuc {
    pub bulunan: Option<usize>,
    /// Python'a geri verilen adaylar (çözümden önce olanlar); Python bunları sırasıyla kendisi dener
    pub geri: Vec<usize>,
    pub yakinlar: Vec<Yakin>,
}

/// Adayları sırayla dener (`_dene` ile aynı kurallar). İlk çözümde durur. Birebir yapılamayan adayları
/// atlayıp `geri` listesine yazar; Python onları, kayıtlarla birlikte sıra sırasına göre kendisi dener (geri
/// verilen bir aday çözümse ondan sonraki kayıtlar yok sayılır). `yakin_gerek`: yakın aday kaydı tutulsun mu.
pub fn dene(
    adaylar: &[Result<Vec<Deyim>, Durum>],
    ornekler: &[Ornek],
    parcalar: &HashMap<String, Parca>,
    adim: i64,
    yakin_gerek: bool,
) -> Sonuc {
    let n = ornekler.len();
    let mut yakinlar = Vec::new();
    let mut geriler = Vec::new();
    for (i, aday) in adaylar.iter().enumerate() {
        let g = match aday {
            Ok(g) => g,
            Err(Durum::Geri) => {
                geriler.push(i);
                continue;
            }
            Err(Durum::Hata) => {
                // kurulamayan aday Python'da her örnekte hata verirdi
                continue;
            }
        };
        let mut tutan = 0usize;
        let mut yanlis = 0usize;
        let mut imza: Vec<String> = Vec::with_capacity(n);
        let mut ilk: Option<(usize, Option<String>)> = None;
        let mut geri = false;
        let mut erken = false;
        for (j, o) in ornekler.iter().enumerate() {
            let mut b = Baglam {
                parcalar,
                kalan: adim,
                derinlik: 0,
            };
            match yorumla(g, &o.girdi, &mut b) {
                Err(_) => {
                    geri = true;
                    break;
                }
                Ok((deger, hata)) => {
                    imza.push(if hata {
                        "hata".to_string()
                    } else {
                        deger.clone()
                    });
                    if !hata && deger == o.beklenen {
                        tutan += 1;
                    } else {
                        yanlis += 1;
                        if ilk.is_none() {
                            ilk = Some((j, if hata { None } else { Some(deger) }));
                        }
                        if yanlis * 2 > n {
                            erken = true;
                            break;
                        }
                    }
                }
            }
        }
        if geri {
            geriler.push(i);
            continue;
        }
        if tutan == n {
            return Sonuc {
                bulunan: Some(i),
                geri: geriler,
                yakinlar,
            };
        }
        if yakin_gerek && !erken && tutan >= 1 && tutan * 2 >= n {
            if let Some((j, d)) = ilk {
                yakinlar.push((i, tutan, imza, j, d));
            }
        }
    }
    Sonuc {
        bulunan: None,
        geri: geriler,
        yakinlar,
    }
}

/// `boyut`: programın düğüm sayısı (Python'daki ``cozucu.boyut`` ile aynı tanım).
pub fn boyut(j: &J) -> usize {
    match j {
        J::Array(a) => {
            if matches!(a.first(), Some(J::String(_))) {
                1 + a[1..]
                    .iter()
                    .filter(|y| y.is_array())
                    .map(boyut)
                    .sum::<usize>()
            } else {
                a.iter().map(boyut).sum()
            }
        }
        _ => 0,
    }
}

/// Belirsizlik denetimi için: boyutu `sinir`'ı aşmayan ve bütün örnekleri tutturan adayların sırası.
/// Birebir yapılamayanlar (`geri`) ayrıca döner; Python onları kendisi dener. Sıra korunur.
pub fn eslesenler(
    adaylar: &[J],
    anlam: &HashMap<String, String>,
    ornekler: &[Ornek],
    parcalar: &HashMap<String, Parca>,
    adim: i64,
    sinir: usize,
) -> (Vec<usize>, Vec<usize>) {
    let mut tutan_adaylar = Vec::new();
    let mut geriler = Vec::new();
    'aday: for (i, j) in adaylar.iter().enumerate() {
        if boyut(j) > sinir {
            continue;
        }
        let g = match govde_kur(j, anlam) {
            Ok(g) => g,
            Err(Durum::Geri) => {
                geriler.push(i);
                continue;
            }
            Err(Durum::Hata) => continue,
        };
        for o in ornekler {
            let mut b = Baglam {
                parcalar,
                kalan: adim,
                derinlik: 0,
            };
            match yorumla(&g, &o.girdi, &mut b) {
                Err(_) => {
                    geriler.push(i);
                    continue 'aday;
                }
                Ok((deger, hata)) => {
                    if hata || deger != o.beklenen {
                        continue 'aday;
                    }
                }
            }
        }
        tutan_adaylar.push(i);
    }
    (tutan_adaylar, geriler)
}

#[cfg(test)]
mod testler {
    use super::*;

    #[test]
    fn python_bolme_ve_kalan() {
        // Python: -7 // 2 == -4, -7 % 2 == 1, 7 // -2 == -4, 7 % -2 == -1
        assert_eq!(taban_bolme(-7, 2), Ok(-4));
        assert_eq!(kalan_al(-7, 2), Ok(1));
        assert_eq!(taban_bolme(7, -2), Ok(-4));
        assert_eq!(kalan_al(7, -2), Ok(-1));
        assert_eq!(taban_bolme(1, 0), Err(Durum::Hata));
        assert_eq!(taban_bolme(i64::MIN, -1), Err(Durum::Geri)); // Python'da büyük sayı: Python'a bırak
    }

    #[test]
    fn python_esitlik_ve_dogruluk() {
        assert!(py_esit(&V::Int(1), &V::Bool(true))); // Python: 1 == True
        assert!(py_esit(&V::List(vec![V::Int(0)]), &V::List(vec![V::Bool(false)])));
        assert!(!py_esit(&V::Str("1".into()), &V::Int(1)));
        assert!(!dogru_mu(&V::Str(String::new())) && dogru_mu(&V::List(vec![V::None])));
    }

    #[test]
    fn json_python_gibi() {
        let v = V::List(vec![V::Str("Dü\"n\nya".into()), V::Bool(true), V::None, V::Int(-3)]);
        assert_eq!(json_yaz(&v), r#"["Dü\"n\nya", true, null, -3]"#);
        assert_eq!(json_yaz(&V::Str("\u{01}".into())), r#""\u0001""#);
    }

    #[test]
    fn tasma_python_a_kalir() {
        assert_eq!(islem("carp", vec![V::Int(i64::MAX), V::Int(2)]).unwrap_err(), Durum::Geri);
        assert_eq!(islem("topla", vec![V::Bool(true), V::Int(1)]).unwrap_err(), Durum::Hata); // _tam
    }
}
