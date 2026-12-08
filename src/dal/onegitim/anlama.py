"""Ön eğitimli dil modelinin üzerine anlama: cümle → niyet.

    python -m dal.onegitim anlama --taban model.dalm --bolucu bolucu.json --veri veri/anlama --cikti anlama.dalm

Dizi biçimi (tek bir yalnız çözücülü model)::

    <bos> [cümlenin parçaları] <ayir> [niyet simgeleri] <son>

- **Girdi.** Sayılar kurallarla bulunur (``dal.dil.anlama.tokenize``). Her sayı metinde tek bir
  rakama ("0") indirgenir, eki korunur ("1000'den" → "0'den"). Rakamlar bölücüde hiç birleşmediği
  için her sayı tam bir parça olur. O parça modele, çıktıdaki ``s1, s2…`` simgesinin **aynısı**
  olarak verilir: model sayıyı görmez, yalnızca hangi sayının hangi rolde olduğunu söyler; çıktıda
  bir sayıya başvurmak, girdideki parçayı kopyalamaktır. Metnin geri kalanı Türkçe karakterleriyle,
  ön eğitimde gördüğü biçimde kalır.
- **Çıktı simgeleri** (``hesap``, ``iddia``, ``+``, ``s1``…) sözlüğe eklenen yeni parçalardır.
  Başlangıç değerleri, aynı anlamdaki Türkçe sözcüğün ön eğitimde öğrenilmiş gömmelerinin
  ortalamasıdır ("tesekkur" ← "teşekkür"). Model böylece bildiği anlamlardan başlar.
- **Kayıp** yalnızca çıktı kısmında hesaplanır.
- **Güvenlik** eski anlayıcıyla aynıdır: kısıtlı çözme (``Dilbilgisi``), güven = seçilen simgelerin
  en düşük olasılığı, eşik geliştirme setinde *hiç yanlış bırakmayacak* şekilde ayarlanır, sonuç
  şema denetiminden geçer. Elle yazılmış set eşik ayarında **kullanılmaz**.
- **Kontrol deneyi.** ``--rastgele``: aynı mimari, ön eğitimsiz (rastgele) ağırlıklarla. Kazancın
  ön eğitimden mi yoksa yalnızca model boyundan mı geldiğini ayırmak için.

Çıktı ``.dalm`` dosyası bölücüyü de içinde taşır: kullanmak için başka dosya gerekmez.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: bolucu.bpe, dil.anlama, dil.degerlendir, dil.metin, dil.model.dosya,
        dil.model.onisleme, dil.sema, dil.uretec, onegitim.model
    Kullananlar: dil.anlama_karsilastir, dil.anlayicilar, onegitim.__main__, onegitim.deney
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import math
import random
import time
from pathlib import Path
from typing import Any

from dal.bolucu.bpe import Bolucu
from dal.dil.anlama import Anlamadim, Durum, Niyet, ayir, islem_tutarli_mi, sozel_problem_mi, tokenize
from dal.dil.metin import fold
from dal.dil.model.onisleme import BOS as O_BOS
from dal.dil.model.onisleme import (
    CIKTI_SOZLUK,
    EOS,
    PAD,
    SLOT_MAX,
    SLOTS,
    Dilbilgisi,
    Uyusmaz,
    _suffix,
    dogrusal,
    geri,
)
from dal.dil.sema import SemaHatasi, json_niyet, kanonik

TUR = "anlama-onegitimli"
SURUM = 1
BOS_ID = 1  # bölücünün <bos>'u
AYIR = "<ayir>"
#: Sözlüğe eklenen simgeler: ayırıcı + niyet dilinin simgeleri (<bos>/<bas> ve dolgu hariç; <son> = bitiş)
EK_SIMGELER: tuple[str, ...] = (AYIR, *(s for s in CIKTI_SOZLUK if s not in (PAD, O_BOS)))

#: Simgelerin başlangıç gömmesi için Türkçe karşılıkları
_KARSILIK = {
    "hesap": "hesapla", "ifade": "ifade", "iddia": "iddia", "duzeltme": "düzeltme", "onay": "evet doğru",
    "aciklama": "açıkla nasıl", "guven": "emin misin", "koken": "nereden öğrendin", "yetenek": "neler yapabilirsin",
    "kimsin": "sen kimsin", "selam": "merhaba", "tesekkur": "teşekkür ederim", "veda": "görüşürüz",
    "kip": "hesap modu", "icat": "icat et", "genelle": "genelle kural", "unut": "unut", "bilinmiyor": "bilinmiyor",
    "onceki": "önceki sonuç", "k2": "iki", "k3": "üç", "true": "açık", "false": "kapalı",
    "+": "+ artı", "-": "- eksi", "*": "* çarpı", "/": "/ bölü", "^": "^ üssü", "(": "(", ")": ")",
    EOS: ".", AYIR: ":",
}


# --------------------------------------------------------------------------------------- girdi


def girdi_dogal(metin: str) -> tuple[str, tuple[Any, ...]]:
    """Sayıları "0"a indirger (ek korunur); metin küçük harfli, Türkçe karakterli kalır."""
    low = ayir(metin)
    nums = [t for t in tokenize(metin) if t.kind == "num" and t.start >= 0][:SLOT_MAX]
    out: list[str] = []
    pos = 0
    for t in nums:
        out.append(low[pos:t.start])
        span = low[t.start:t.end]
        ek = _suffix(fold(span))  # fold harf sayısını korur: eki özgün yazımıyla geri al
        ek = span[len(span) - len(ek):] if ek else ""
        out.append("0" + (f"'{ek}" if ek else ""))
        pos = t.end
    out.append(low[pos:])
    return " ".join("".join(out).split()), tuple(t.value for t in nums)


class Kodlayici:
    """Cümle ve niyet simgelerini model kimliklerine çevirir."""

    def __init__(self, bolucu: Bolucu) -> None:
        self.b = bolucu
        self.taban = bolucu.boyut
        self.simge_id = {s: self.taban + i for i, s in enumerate(EK_SIMGELER)}
        self.id_simge = {v: k for k, v in self.simge_id.items()}
        self.sifir = bolucu.kimlik["0"]
        self.boyut = self.taban + len(EK_SIMGELER)

    def girdi(self, metin: str) -> tuple[list[int], tuple[Any, ...]] | None:
        """Cümlenin kimlikleri (sayılar ``s1…`` simgesi olarak) ve sayıların değerleri.

        Metinde sayı yer tutucusu dışında "0" kalırsa (8'den çok sayı) eşleme belirsizdir: None.
        """
        yazi, sayilar = girdi_dogal(metin)
        ids = _yazi_kodla(self, yazi, len(sayilar))
        return None if ids is None else (ids, sayilar)

    def dizi(self, girdi_ids: list[int], simgeler: list[str] | None = None) -> list[int]:
        bas = [BOS_ID, *girdi_ids, self.simge_id[AYIR]]
        if simgeler is None:
            return bas
        return bas + [self.simge_id[s] for s in simgeler] + [self.simge_id[EOS]]


# --------------------------------------------------------------------------------------- model


def genislet(model: Any, kod: Kodlayici, *, anlamli: bool = True) -> Any:
    """Taban modelin sözlüğünü niyet simgeleriyle genişletir (bağlı gömme tek tabloda)."""
    import torch

    from dal.onegitim.model import DilAyar, DilModeli

    eski = model.gomme.weight.data
    yeni_ayar = DilAyar(**{**model.ayar.sozlukten(), "sozluk": kod.boyut})
    yeni = DilModeli(yeni_ayar)
    durum = model.state_dict()
    g = torch.empty(kod.boyut, eski.shape[1])
    g[: eski.shape[0]] = eski
    gen = torch.Generator().manual_seed(0)
    for s, i in kod.simge_id.items():
        if anlamli:
            if s in SLOTS:
                # sayı yer tutucusu: rakamların ortalaması + her yuvaya ayrı küçük sapma
                rakam = torch.stack([eski[kod.b.kimlik[str(d)]] for d in range(10)]).mean(0)
                g[i] = rakam + 0.02 * torch.randn(eski.shape[1], generator=gen)
                continue
            parca = kod.b.kodla(_KARSILIK.get(s, s))
            parca = [p for p in parca if p < eski.shape[0]] or [kod.sifir]
            g[i] = eski[parca].mean(0)
        else:
            g[i] = 0.02 * torch.randn(eski.shape[1], generator=gen)
    durum["gomme.weight"] = g
    yeni.load_state_dict(durum)
    return yeni


@contextlib.contextmanager
def _degerlendirme(model: Any) -> Any:
    was = model.training
    model.eval()
    try:
        yield
    finally:
        model.train(was)


def coz(model: Any, kod: Kodlayici, girdiler: list[tuple[list[int], tuple[Any, ...]]],
        en_cok: int = 40) -> list[tuple[list[str], float]]:
    """Kısıtlı açgözlü çözme (toplu). Her cümle için (simge dizisi, güven)."""
    import torch

    if not girdiler:
        return []
    cihaz = model.gomme.weight.device
    cikti_ids = torch.tensor([kod.simge_id[s] for s in EK_SIMGELER if s != AYIR], device=cihaz)
    cikti_simge = [s for s in EK_SIMGELER if s != AYIR]
    sira = {s: j for j, s in enumerate(cikti_simge)}
    diziler = [kod.dizi(g) for g, _ in girdiler]
    dilb = [Dilbilgisi(len(s)) for _, s in girdiler]
    out: list[list[str]] = [[] for _ in girdiler]
    guven = [1.0] * len(girdiler)
    bitti = [False] * len(girdiler)
    with _degerlendirme(model), torch.no_grad():
        for _ in range(en_cok):
            n = max(len(d) for d in diziler)
            x = torch.zeros((len(diziler), n), dtype=torch.long)
            son = []
            for i, d in enumerate(diziler):
                x[i, : len(d)] = torch.tensor(d)  # sağa dolgu: nedensel model dolguya bakmaz
                son.append(len(d) - 1)
            logit, _ = model(x.to(cihaz))
            secili = logit[torch.arange(len(diziler), device=cihaz), torch.tensor(son, device=cihaz)]
            secili = secili[:, cikti_ids].float()
            olas = torch.softmax(secili, -1).cpu()
            secili = secili.cpu()
            for i in range(len(diziler)):
                if bitti[i]:
                    continue
                izin = dilb[i].izinli(out[i])
                maske = torch.full((len(cikti_simge),), float("-inf"))
                maske[[sira[a] for a in izin]] = 0.0
                j = int(torch.argmax(secili[i] + maske))
                guven[i] = min(guven[i], float(olas[i, j]))
                s = cikti_simge[j]
                diziler[i].append(kod.simge_id[s])
                if s == EOS:
                    bitti[i] = True
                else:
                    out[i].append(s)
            if all(bitti):
                break
    return [(o, g if b else 0.0) for o, g, b in zip(out, guven, bitti, strict=True)]


# --------------------------------------------------------------------------------------- dosya


def kaydet(model: Any, kod: Kodlayici, yol: str | Path, ustbilgi: dict[str, Any]) -> None:
    from dal.onegitim.model import dalm_yaz

    dalm_yaz(model, yol, {
        "tur": TUR, "surum": SURUM, "ek_simgeler": list(EK_SIMGELER),
        "bolucu": {"alfabe": kod.b.alfabe, "birlestirmeler": [[s, g] for s, g in kod.b.birlestirmeler],
                   "boyut": kod.b.boyut, "bilgi": kod.b.bilgi},
        **ustbilgi,
    })


def yukle(yol: str | Path) -> tuple[Any, Kodlayici, dict[str, Any]]:
    import torch

    from dal.dil.model.dosya import oku
    from dal.onegitim.model import DilAyar, DilModeli

    meta, tens = oku(yol)
    if meta.get("tur") != TUR:
        raise ValueError(f"{yol}: ön eğitimli anlama modeli değil")
    if tuple(meta["ek_simgeler"]) != EK_SIMGELER:
        raise ValueError(f"{yol}: simge listesi bu sürümle uyuşmuyor")
    bb = meta["bolucu"]
    bolucu = Bolucu(bb["alfabe"], [(s, g) for s, g in bb["birlestirmeler"]], bb.get("bilgi"), bb["boyut"])
    kod = Kodlayici(bolucu)
    model = DilModeli(DilAyar(**meta["ayar"]))
    model.load_state_dict({ad: torch.frombuffer(v, dtype=torch.float32).clone().view(sekil)
                           for ad, (sekil, v) in tens.items()})
    model.eval()
    return model, kod, meta


def dosya_turu(yol: str | Path) -> str | None:
    """``.dalm`` dosyasının türü (yalnızca üstbilgi okunur)."""
    import struct

    from dal.dil.model.dosya import SIHIR

    with Path(yol).open("rb") as f:
        if f.read(len(SIHIR)) != SIHIR:
            return None
        n = struct.unpack("<I", f.read(4))[0]
        meta = json.loads(f.read(n).decode("utf-8"))
    tur = meta.get("tur")
    return tur if isinstance(tur, str) else None


# --------------------------------------------------------------------------------------- anlayıcı


def hesap_iceriyor(d: dict[str, Any] | None) -> bool:
    """Niyet bir hesap, iddia ya da hesap sorusu taşıyor mu?"""
    return d is not None and (d.get("niyet") in ("hesap", "iddia") or isinstance(d.get("soru"), dict))


def bekci_nedeni(d: dict[str, Any] | None, metin: str) -> str | None:
    """Modelin hesabı neden kabul edilmez? (kabul edilirse None)

    1. Sözel problem: "4 kişiye 3 pizza" gibi sayılarla anlatılmış gerçek dünya durumu.
    2. İşlem tutarsızlığı: modelin yazdığı işlemler cümledeki işlem sözcükleriyle uyuşmuyor
       ("önce 8 ile 2'yi çarp, sonra 5 çıkar" → "8*2*5"). Modelin cevabı, cümlenin kendisinden
       çıkan bağımsız kanıtla çapraz denetlenir.
    """
    if not hesap_iceriyor(d):
        return None
    assert d is not None
    if sozel_problem_mi(metin):
        return "bu sayılarla anlatılmış bir gerçek dünya durumu gibi; alanım dışında"
    if not islem_tutarli_mi(metin, d):
        return "çıkardığım işlemler cümledeki işlem sözcükleriyle uyuşmuyor; tahmin etmiyorum"
    return None


def bekci(d: dict[str, Any] | None, metin: str) -> dict[str, Any] | None:
    """Bekçiden geçmeyen hesap niyeti "alan dışı"na çevrilir (bkz. ``bekci_nedeni``)."""
    return {"niyet": "bilinmiyor"} if bekci_nedeni(d, metin) else d


class OnEgitimliAnlayici:
    """Ön eğitimli modelle anlayan anlayıcı (``Anlayici`` protokolü).

    Model çıktısı sözel problem bekçisinden geçer (``bekci``): "4 kişiye 3 pizza" gibi gerçek dünya
    durumları hesap sayılmaz.
    """

    ad = "ön eğitimli model"

    def __init__(self, yol: str | Path, esik: float | None = None, cihaz: str = "auto") -> None:
        import torch

        self.model, self.kod, self.meta = yukle(yol)
        if cihaz == "auto":
            cihaz = "cuda" if torch.cuda.is_available() else "cpu"
        self.model.to(cihaz)
        if self.meta.get("egitim", {}).get("rastgele_baslangic"):
            self.ad = "ön eğitimsiz model (kontrol)"
        self.esik = float(self.meta.get("esik", 0.5)) if esik is None else esik

    def tahmin(self, metinler: list[str], parca: int = 128) -> list[tuple[dict[str, Any] | None, float, Any]]:
        """Toplu tahmin (belleği aşmamak için ``parca``'lık gruplar halinde)."""
        hazir = [self.kod.girdi(m) for m in metinler]
        gecerli = [(i, h) for i, h in enumerate(hazir) if h is not None]
        sonuc: list[tuple[dict[str, Any] | None, float, Any]] = [(None, 0.0, None) for _ in metinler]
        cozum: list[tuple[list[str], float]] = []
        for j in range(0, len(gecerli), parca):
            cozum += coz(self.model, self.kod, [h for _, h in gecerli[j:j + parca]])
        for (i, h), (toks, cf) in zip(gecerli, cozum, strict=True):
            try:
                d = geri(toks, h[1]) if toks else None
            except (ValueError, IndexError):
                d = None
            sonuc[i] = (bekci(d, metinler[i]), cf, h)
        return sonuc

    def anla(self, metin: str, durum: Durum) -> Niyet:
        (d, cf, h), = self.tahmin([metin])
        if h is None:
            return Anlamadim(metin, "cümledeki sayılar modele güvenle verilemedi")
        if d is None:
            return Anlamadim(metin, "model geçerli bir niyet üretemedi")
        if cf < self.esik:
            return Anlamadim(metin, f"modelin güveni eşiğin altında (%{cf * 100:.1f} < %{self.esik * 100:.1f})")
        try:
            got = json_niyet(d, onceki=durum.son_deger)
        except SemaHatasi as e:
            return Anlamadim(metin, f"modelin niyeti geçersiz: {e}")
        if isinstance(got, Anlamadim):
            ham = self._ham(metin)
            return Anlamadim(metin, bekci_nedeni(ham, metin) or "model bunun alan dışı olduğunu söylüyor")
        return got

    def _ham(self, metin: str) -> dict[str, Any] | None:
        """Bekçiden önceki ham tahmin (yalnızca açıklama mesajı için)."""
        h = self.kod.girdi(metin)
        if h is None:
            return None
        (toks, _), = coz(self.model, self.kod, [h])
        try:
            return geri(toks, h[1]) if toks else None
        except (ValueError, IndexError):
            return None


class UzlasmaAnlayici:
    """Birkaç modelin uzlaşması: hepsi aynı niyette birleşmezse cevap "anlamadım"dır.

    Tek bir model yanlışına da %99 güvenebilir. Farklı başlangıçlardan eğitilmiş modellerin aynı
    yanlışta birleşmesi çok daha nadirdir; anlaşmazlık, belirsizliğin işaretidir. ``esikli`` ise
    ayrıca her modelin kendi güven eşiğini de geçmesi istenir.
    """

    def __init__(self, yollar: list[str | Path], esikli: bool = False, cihaz: str = "auto") -> None:
        if len(yollar) < 2:
            raise ValueError("uzlaşma için en az iki model gerekir")
        self.modeller = [OnEgitimliAnlayici(y, cihaz=cihaz) for y in yollar]
        self.esikli = esikli
        self.ad = f"{len(self.modeller)} modelin uzlaşması" + (" (eşikli)" if esikli else "")

    def tahmin(self, metinler: list[str]) -> list[dict[str, Any] | None]:
        """Her cümle için uzlaşılan niyet sözlüğü; uzlaşma yoksa None."""
        from dal.dil.sema import _SENTINEL

        hepsi = [m.tahmin(metinler) for m in self.modeller]
        out: list[dict[str, Any] | None] = []
        for i in range(len(metinler)):
            kanon: list[str] = []
            for m, t in zip(self.modeller, hepsi, strict=True):
                d, cf, _ = t[i]
                if d is None or (self.esikli and cf < m.esik):
                    kanon = []
                    break
                try:
                    kanon.append(json.dumps(kanonik(d, _SENTINEL), sort_keys=True, ensure_ascii=False))
                except Exception:
                    kanon = []
                    break
            out.append(hepsi[0][i][0] if kanon and len(set(kanon)) == 1 else None)
        return out

    def anla(self, metin: str, durum: Durum) -> Niyet:
        d, = self.tahmin([metin])
        if d is None:
            return Anlamadim(metin, "modeller aynı anlamda birleşmedi")
        try:
            got = json_niyet(d, onceki=durum.son_deger)
        except SemaHatasi as e:
            return Anlamadim(metin, f"uzlaşılan niyet geçersiz: {e}")
        if isinstance(got, Anlamadim):
            ham = self.modeller[0]._ham(metin)
            return Anlamadim(metin, bekci_nedeni(ham, metin) or "modeller bunun alan dışı olduğunda birleşti")
        return got


# --------------------------------------------------------------------------------------- eğitim

DOLGU = ("lütfen", "acaba", "peki", "şimdi", "hadi", "bakalım", "bir", "tamam", "şu", "hemen", "bana",
         "söyle", "yani", "sence", "hocam", "ya", "da", "bi", "şunu", "bir de")
_HARF = "abcçdefgğhıijklmnoöprsştuüvyz"


def artir(yazi: str, rng: random.Random) -> str:
    """Anlamı değiştirmeden bozma: dolgu sözcüğü, yazım hatası, noktalama. Rakam içeren
    sözcüklere (sayı yer tutucuları ve ekleri) dokunulmaz; sözcük silinmez."""
    words = yazi.split()
    if rng.random() < 0.5:
        for _ in range(rng.randint(1, 2)):
            words.insert(rng.randint(0, len(words)), rng.choice(DOLGU))
    out = []
    for w in words:
        if not any(c.isdigit() for c in w) and len(w) > 3 and rng.random() < 0.08:
            i = rng.randrange(1, len(w) - 1)
            r = rng.random()
            w = (w[:i] + w[i + 1:]) if r < 0.33 else (w[:i] + w[i] + w[i:]) if r < 0.66 else \
                (w[:i] + rng.choice(_HARF) + w[i + 1:])
        out.append(w)
    text = " ".join(out)
    r = rng.random()
    if r < 0.15:
        text = text.rstrip("?.!") + rng.choice(["?", "??", "!", "."])
    elif r < 0.25:
        text = text.rstrip("?.!")
    return text


def hazirla(rows: list[dict[str, Any]], kod: Kodlayici) -> tuple[list[tuple[str, list[str], tuple[Any, ...], dict[str, Any]]], int]:
    """(sayısız yazı, hedef simgeler, sayılar, kanonik hedef). Eşlenemeyenler atılır."""
    out, atilan = [], 0
    for r in rows:
        yazi, sayilar = girdi_dogal(r["metin"])
        hedef = kanonik(r["hedef"])
        try:
            toks = dogrusal(hedef, sayilar)
        except Uyusmaz:
            atilan += 1
            continue
        if kod.girdi(r["metin"]) is None:
            atilan += 1
            continue
        out.append((yazi, toks, sayilar, hedef))
    return out, atilan


def _yazi_kodla(kod: Kodlayici, yazi: str, n_sayi: int) -> list[int] | None:
    ids = kod.b.kodla(yazi)
    k, out = 0, []
    for i in ids:
        if i == kod.sifir:
            if k >= n_sayi:
                return None
            out.append(kod.simge_id[SLOTS[k]])
            k += 1
        else:
            out.append(i)
    return out if k == n_sayi else None


def main(argv: list[str] | None = None) -> int:
    import torch

    from dal.dil.degerlendir import oku
    from dal.onegitim.model import DilAyar, DilModeli, dalm_oku

    ap = argparse.ArgumentParser(prog="python -m dal.onegitim anlama")
    ap.add_argument("--taban", required=True, help="ön eğitilmiş model.dalm")
    ap.add_argument("--bolucu", required=True)
    ap.add_argument("--veri", required=True, help="egitim.jsonl ve gelistirme.jsonl klasörü (yoksa üretilir)")
    ap.add_argument("--cikti", required=True)
    ap.add_argument("--dakika", type=float, default=25.0)
    ap.add_argument("--adim", type=int, default=3000, help="en çok adım (öğrenme oranı buna göre iner)")
    ap.add_argument("--yigin", type=int, default=64)
    ap.add_argument("--lr", type=float, default=None,
                    help="öğrenme oranı (varsayılan: ince ayarda 1e-4, --rastgele kontrolde 6e-4)")
    ap.add_argument("--artirma", type=float, default=0.3)
    ap.add_argument("--olcum-araligi", type=int, default=250)
    ap.add_argument("--cihaz", default="auto")
    ap.add_argument("--tohum", type=int, default=0)
    ap.add_argument("--rastgele", action="store_true", help="kontrol: ön eğitimsiz, rastgele ağırlıklarla aynı eğitim")
    a = ap.parse_args(argv)
    if a.lr is None:
        # rastgele başlayan model, ön eğitimdeki orana ihtiyaç duyar: kontrol haksız yere yavaş kalmasın
        a.lr = 6e-4 if a.rastgele else 1e-4

    random.seed(a.tohum)
    torch.manual_seed(a.tohum)
    cihaz = torch.device(("cuda" if torch.cuda.is_available() else "cpu") if a.cihaz == "auto" else a.cihaz)

    veri = Path(a.veri)
    if not (veri / "egitim.jsonl").exists():
        from dal.dil.uretec import main as uret

        print(f"{veri} içinde veri yok; şablonlardan üretiliyor…", flush=True)
        uret(["--cikti", str(veri)])

    taban, taban_meta = dalm_oku(a.taban)
    bolucu = Bolucu.yukle(a.bolucu, taban.ayar.sozluk)
    if bolucu.boyut != taban.ayar.sozluk:
        raise SystemExit("bölücü sözlük boyu taban modelle uyuşmuyor")
    kod = Kodlayici(bolucu)
    if a.rastgele:
        taban = DilModeli(DilAyar(**taban.ayar.sozlukten()))
    model = genislet(taban, kod, anlamli=not a.rastgele).to(cihaz)
    del taban

    egitim, d1 = hazirla(oku(veri / "egitim.jsonl"), kod)
    gelistirme, d2 = hazirla(oku(veri / "gelistirme.jsonl"), kod)
    print(f"{'KONTROL (ön eğitimsiz) ' if a.rastgele else ''}model {model.parametre_sayisi() / 1e6:.1f}M parametre, "
          f"cihaz {cihaz}; eğitim {len(egitim)} (atılan {d1}), geliştirme {len(gelistirme)} (atılan {d2})", flush=True)

    rng = random.Random(a.tohum)
    bf16 = cihaz.type == "cuda" and torch.cuda.is_bf16_supported()
    oto = torch.autocast("cuda", dtype=torch.bfloat16) if bf16 else contextlib.nullcontext()
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=0.01, betas=(0.9, 0.98))
    isinma = 100

    def lr_at(s: int) -> float:
        if s < isinma:
            return a.lr * (s + 1) / isinma
        f = min(1.0, (s - isinma) / max(1, a.adim - isinma))
        return a.lr * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * f)))

    def yigin(items: list[Any]) -> tuple[Any, Any]:
        seqs, starts = [], []
        for yazi, toks, sayilar, _ in items:
            y = artir(yazi, rng) if a.artirma and rng.random() < a.artirma else yazi
            g = _yazi_kodla(kod, y, len(sayilar)) or _yazi_kodla(kod, yazi, len(sayilar))
            assert g is not None
            d = kod.dizi(g, toks)
            seqs.append(d)
            starts.append(len(g) + 2)  # <bos> + girdi + <ayir> → ilk çıktı konumu
        n = min(max(len(s) for s in seqs), model.ayar.baglam + 1)
        x = torch.zeros((len(seqs), n - 1), dtype=torch.long)
        y = torch.full((len(seqs), n - 1), -100, dtype=torch.long)
        for i, (s, st) in enumerate(zip(seqs, starts, strict=True)):
            s = s[:n]
            x[i, : len(s) - 1] = torch.tensor(s[:-1])
            hedef = torch.tensor(s[1:])
            m = torch.arange(len(s) - 1) >= st - 1  # yalnızca çıktı simgelerinde kayıp
            y[i, : len(s) - 1] = torch.where(m, hedef, torch.full_like(hedef, -100))
        return x.to(cihaz), y.to(cihaz)

    def dogruluk(items: list[Any]) -> float:
        ok = 0
        for i in range(0, len(items), 128):
            parca = items[i:i + 128]
            girdiler = []
            for yazi, _, sayilar, _ in parca:
                g = _yazi_kodla(kod, yazi, len(sayilar))
                assert g is not None
                girdiler.append((g, sayilar))
            for (_, _, sayilar, hedef), (p, _) in zip(parca, coz(model, kod, girdiler), strict=True):
                with contextlib.suppress(Exception):
                    ok += kanonik(geri(p, sayilar)) == hedef if p else 0
        return ok / max(1, len(items))

    yoklama = rng.sample(gelistirme, min(600, len(gelistirme)))
    t0 = time.perf_counter()
    adim = 0
    en_iyi: tuple[float, dict[str, Any] | None] = (-1.0, None)
    model.train()
    while adim < a.adim and time.perf_counter() - t0 < a.dakika * 60:
        rng.shuffle(egitim)
        for i in range(0, len(egitim), a.yigin):
            x, y = yigin(egitim[i:i + a.yigin])
            for g in opt.param_groups:
                g["lr"] = lr_at(adim)
            with oto:
                logit, _ = model(x)
            kayip = torch.nn.functional.cross_entropy(logit.float().reshape(-1, logit.size(-1)), y.reshape(-1),
                                                      ignore_index=-100)
            opt.zero_grad(set_to_none=True)
            kayip.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            adim += 1
            if adim % a.olcum_araligi == 0 or adim == a.adim:
                acc = dogruluk(yoklama)
                yildiz = ""
                if acc > en_iyi[0]:
                    en_iyi = (acc, {k: v.detach().to("cpu", copy=True) for k, v in model.state_dict().items()})
                    yildiz = " (en iyi)"
                print(f"adım {adim}/{a.adim}  kayıp {float(kayip.detach()):.4f}  geliştirme doğruluğu %{acc * 100:.1f}{yildiz}  "
                      f"[{(time.perf_counter() - t0) / 60:.1f} dk]", flush=True)
            if adim >= a.adim or time.perf_counter() - t0 > a.dakika * 60:
                break
    if en_iyi[1] is None:
        en_iyi = (dogruluk(yoklama), {k: v.detach().to("cpu", copy=True) for k, v in model.state_dict().items()})
    model.load_state_dict(en_iyi[1])
    print(f"en iyi geliştirme doğruluğu %{en_iyi[0] * 100:.1f}; {adim} adım, "
          f"{(time.perf_counter() - t0) / 60:.1f} dk", flush=True)

    # güven eşiği: geliştirme setinde hiç yanlış bırakmayan en düşük eşik (elle yazılmış set kullanılmaz)
    ayar_seti = rng.sample(gelistirme, min(4000, len(gelistirme)))
    dogru_g: list[float] = []
    yanlis_g: list[float] = []
    for i in range(0, len(ayar_seti), 128):
        parca = ayar_seti[i:i + 128]
        girdiler = [(_yazi_kodla(kod, yazi, len(s)) or [], s) for yazi, _, s, _ in parca]
        for (_, _, s, hedef), (p, cf) in zip(parca, coz(model, kod, girdiler), strict=True):
            try:
                got = kanonik(geri(p, s)) if p else {"niyet": "?"}
            except Exception:
                got = {"niyet": "?"}
            if got == hedef:
                dogru_g.append(cf)
            elif got.get("niyet") != "bilinmiyor":
                yanlis_g.append(cf)
    esik = (max(yanlis_g) + 1e-6) if yanlis_g else 0.0
    korunan = sum(1 for c in dogru_g if c >= esik) / max(1, len(dogru_g) + len(yanlis_g))
    print(f"güven eşiği {esik:.4f}: geliştirme setindeki {len(yanlis_g)} yanlışın hepsi eşiğin altında; "
          f"doğruların korunan oranı %{korunan * 100:.1f}", flush=True)

    cikti = Path(a.cikti)
    cikti.parent.mkdir(parents=True, exist_ok=True)
    kaydet(model.cpu(), kod, cikti, {
        "esik": esik,
        "egitim": {"adim": adim, "ornek": len(egitim), "gelistirme_dogrulugu": en_iyi[0],
                   "dogrularin_korunan_orani": korunan, "artirma": a.artirma, "lr": a.lr, "tohum": a.tohum,
                   "cihaz": str(cihaz), "rastgele_baslangic": a.rastgele,
                   "veri_ozeti": hashlib.blake2b((veri / "egitim.jsonl").read_bytes(), digest_size=8).hexdigest(),
                   "zaman": time.strftime("%Y-%m-%dT%H:%M:%S")},
        "taban": None if a.rastgele else {k: taban_meta.get(k) for k in ("adim", "dogrulama_kaybi", "bpc")},
    })
    print(f"yazıldı: {cikti} ({cikti.stat().st_size / 1e6:.0f} MB)", flush=True)
    return 0
