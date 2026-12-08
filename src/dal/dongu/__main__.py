"""python -m dal.dongu <komut>  —  Arboris döngüsü (ayrıntı: ``dal.dongu.kuyruk``).

    plan a5             kendi anlama modeli (SURUM_1, A5): İngilizce derlem, romanlar, iki dilli bölücü,
                        kodlama, ~125M ön eğitim (evde ~1–3 gün), anlama eğitimi, kurallarla karşılaştırma
    plan b1             350 milyonluk dil modeli (SURUM_1, B1): aynı veriyle, evdeki kartta ayar + ön eğitim
                        (haftalar sürer; kesintiye dayanıklı), üstüne anlama eğitimi ve karşılaştırma
    plan p3             söz modeli (alıntı yuvalı) + kod modeli hazırlığı, ayarı, eğitimi ve sınavını
                        kuyruğa ekler (aynı iş iki kez eklenmez). Yollar kendiliğinden bulunur; --modeller,
                        --veri, --taban, --bolucu ile değiştirilebilir.
    basla               döngüyü başlatır (bu pencere açık kaldıkça çalışır; Ctrl+C ya da "dur")
    durum               raporu gösterir
    dur [--bekle]       çalışan işleri durdurur, yenisini başlatmaz (eğitimler durumlarını kaydeder);
                        --bekle: döngü kapanana kadar bekler (bilgisayarı kapatmadan önce)
    yeniden AD          başarısız bir işi yeniden kuyruğa alır
    baslangica-ekle     Windows'a girince döngü kendiliğinden başlasın (Başlangıç klasörü; yönetici izni gerekmez)

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: ayarlar, dongu.kuyruk
    Kullananlar: arayuz.sunucu
"""

from __future__ import annotations

import argparse
import contextlib
import os
import sys
import time
from pathlib import Path

from dal.dongu.kuyruk import BEKLIYOR, Calistirici, Is, Kuyruk, rapor

VARSAYILAN_KLASOR = Path.home() / ".dal" / "dongu"
KILIT_SURESI = 90  # saniye: kilit dosyası bundan eskiyse sahibi ölmüş sayılır


def _g(s: str) -> None:
    print(time.strftime("%H:%M:%S"), s, flush=True)


def _proje() -> Path:
    return Path(__file__).resolve().parents[3]


def _bul(kok: Path, ad: str) -> Path | None:
    adaylar = sorted(kok.rglob(ad), key=lambda p: p.stat().st_mtime, reverse=True) if kok.exists() else []
    return adaylar[0] if adaylar else None


def plan_p3(modeller: Path, veri: Path, taban: Path | None, bolucu: Path | None) -> tuple[list[Is], list[str]]:
    notlar: list[str] = []
    taban = taban or _bul(modeller / "onegitim", "model.dalm")
    bolucu = bolucu or (modeller / "bolucu" / "bolucu.json" if (modeller / "bolucu" / "bolucu.json").exists()
                        else _bul(modeller / "bolucu", "bolucu.json"))
    kod_derlem, kod_m = veri / "kod", modeller / "kod"
    kimlik, kbolucu = kod_derlem / "kimlikler", kod_m / "bolucu.json"
    isler: list[Is] = []
    if taban and bolucu:
        komut = ["dal.onegitim", "soz", "--taban", str(taban), "--bolucu", str(bolucu), "--veri", str(veri / "sohbet"),
                 "--cikti", str(modeller / "soz" / "soz-v2.dalm"), "--adim", "30000", "--dakika", "180"]
        if (veri / "konusma").exists():
            komut += ["--diyalog", str(veri / "konusma")]
        isler.append(Is("soz_egitimi", "alıntı yuvalı söz modeli (ölçütü geçerse kendiliğinden kurulur)", komut,
                        "gpu", devam="--devam", atla_eger_var=str(modeller / "soz" / "soz-v2.dalm")))
    else:
        notlar.append(f"söz eğitimi eklenmedi: ön eğitimli model ({taban}) ya da bölücü ({bolucu}) bulunamadı; "
                      "--taban ve --bolucu ile ver.")
    if not (kod_derlem / "parca-00000.jsonl").exists():
        notlar.append(f"kod derlemi yok ({kod_derlem}); önce: python -m dal.kodderlem hepsi …")
    isler += [
        Is("kod_bolucu", "kod bölücüsü (işlemci)", ["dal.kodmodel", "bolucu", "--derlem", str(kod_derlem),
                                                    "--cikti", str(kbolucu)], "cpu", atla_eger_var=str(kbolucu)),
        Is("kod_kodla", "kod derlemini kodlama (işlemci)", ["dal.kodmodel", "kodla", "--derlem", str(kod_derlem),
                                                            "--bolucu", str(kbolucu), "--cikti", str(kimlik)], "cpu",
           ["kod_bolucu"], atla_eger_var=str(kimlik / "kimlikler.json")),
        Is("kod_ayar", "ekran kartına sığan en hızlı ayar", ["dal.kodmodel", "ayar", "--veri", str(kimlik), "--bolucu",
                                                            str(kbolucu), "--cikti", str(kod_m)], "gpu", ["kod_kodla"],
           atla_eger_var=str(kod_m / "ayar.json")),
        Is("kod_egitimi", "kod modeli eğitimi (1 tur)", ["dal.kodmodel", "egit-ayarli", "--veri", str(kimlik),
                                                        "--bolucu", str(kbolucu), "--cikti", str(kod_m)], "gpu",
           ["kod_ayar"], devam="--devam", atla_eger_var=str(kod_m / "model.dalm")),
        Is("kod_sinavi", "kod modeli sınavı (109 görev)", ["dal.kodmodel", "sinav", "--model", str(kod_m / "en_iyi.pt"),
                                                          "--bolucu", str(kbolucu), "--rapor", str(kod_m / "sinav-rapor.md")],
           "gpu", ["kod_egitimi"], atla_eger_var=str(kod_m / "sinav-rapor.md")),
        Is("denetim", "sağlık kontrolü", ["dal.denetim", "--testsiz"], "cpu", ["kod_sinavi"]),
    ]
    return isler, notlar


def plan_ingilizce(veri: Path) -> tuple[list[Is], list[str]]:
    """İngilizce derlem: Vikipedi (Mart 2022) ve Project Gutenberg; indir → hazırla. İnternet ve disk ister:
    ham dosyalar ~45 GB, hazır derlem daha küçük."""
    ham, isler = veri / "ham" / "en", []
    for kaynak in ("vikipedi", "gutenberg"):
        cikti = veri / f"derlem-en-{kaynak}"
        isler += [
            Is(f"en_{kaynak}_indir", f"İngilizce {kaynak} indirme (internet)",
               ["dal.derlem.ingilizce", "indir", "--kaynak", kaynak, "--hedef", str(ham)], "cpu",
               atla_eger_var=str(ham / kaynak / "kaynak.json")),
            Is(f"en_{kaynak}_hazirla", f"İngilizce {kaynak} temizleme ve derleme",
               ["dal.derlem.ingilizce", "hazirla", "--kaynak", kaynak, "--ham", str(ham), "--cikti", str(cikti)], "cpu",
               [f"en_{kaynak}_indir"], atla_eger_var=str(cikti / "kaynak.json")),
        ]
    return isler, [f"İngilizce ham dosyalar {ham} altına iner (~45 GB boş yer gerekir)."]


#: Ön eğitim kaynakları: (kodlanmış klasör adı, derlem klasörü, ağırlık). Ağırlıklar istenen paydır; hiçbir
#: kaynak 4 kereden fazla okunmasın diye eğitim küçük kaynakların fazlasını öbürlerine dağıtır.
ONEGITIM_KAYNAKLARI = [
    ("tr-viki", "derlem", 0.40), ("tr-konusma", "konusma", 0.15), ("tr-romanlar", "derlem-romanlar", 0.05),
    ("en-viki", "derlem-en-vikipedi", 0.25), ("en-gutenberg", "derlem-en-gutenberg", 0.15),
]
#: İki dilli bölücü her kaynaktan en çok bu kadar parça sayar (İngilizce Türkçeyi ezmesin; None = hepsi).
BOLUCU_PARCA = {"derlem-en-vikipedi": 12, "derlem-en-gutenberg": 3}
IKI_DILLI_SOZLUK = 32_000


def kimlik_klasoru(veri: Path, secim: Path | None = None) -> tuple[Path, str]:
    """Kodlanmış eğitim verisinin yeri. Eğitim bu dosyalardan **rastgele** okur: dönen diskte (HDD) yavaştır,
    SSD'de hızlı. Yer arayüzde seçilir (Arka plan → Depolama: "hızlı veri"); seçilmemişse veri klasöründedir."""
    if secim is not None:
        return secim, f"Kodlanmış veri (hızlı okunan): {secim}."
    return veri / "kimlik-2dil", f"Kodlanmış veri: {veri / 'kimlik-2dil'}."


#: Hangi depolama yeri hangi işler başladıktan sonra değiştirilemez (dosyalar eski yerde kalır).
DEPOLAMA_BAGLI_ISLER = {
    "veri": ("en_", "romanlar_derlem", "iki_dilli_bolucu", "kodla_", "a5_", "b1_"),
    "hizli": ("kodla_", "a5_onegitim", "b1_"),
    "modeller": ("iki_dilli_bolucu", "a5_", "b1_"),
}


def degistirilemeyen(isler: list[Is]) -> dict[str, list[str]]:
    """Depolama yeri → o yeri kullanan ve başlamış (ya da bitmiş) işler. Boş liste: değiştirilebilir."""
    out: dict[str, list[str]] = {}
    for anahtar, onekler in DEPOLAMA_BAGLI_ISLER.items():
        out[anahtar] = [i.ad for i in isler if i.ad.startswith(onekler) and (i.durum != BEKLIYOR or i.deneme > 0)]
    return out


def planlari_yenile(k: Kuyruk, ayar_yolu: Path) -> list[str]:
    """Kuyrukta A5/B1 varsa, henüz başlamamış işlerini ayarlardaki depolama yerlerine göre günceller."""
    from dal.ayarlar import depolama

    adlar = {i.ad for i in k.oku()}
    d = depolama(ayar_yolu)
    guncellenen: list[str] = []
    for ad, plan in (("a5_onegitim", plan_a5), ("b1_onegitim", plan_b1)):
        if ad in adlar:
            isler, _ = plan(d["modeller"], d["veri"], d["hizli"])
            guncellenen += k.ekle_ve_guncelle([i for i in isler if i.ad in adlar])[1]
    return sorted(set(guncellenen))


def _ortak(modeller: Path, veri: Path, kimlik: Path | None = None) -> tuple[list[Is], list[str], Path, list[str]]:
    """A5 ve B1'in ortak hazırlığı: İngilizce derlem, romanlar, iki dilli bölücü, kaynak başına kodlama.
    Dönüş: işler, notlar, bölücü yolu, ``egit --veri`` için ``klasör=ağırlık`` listesi."""
    isler, notlar = plan_ingilizce(veri)
    kimlik_kok, kimlik_notu = kimlik_klasoru(veri, kimlik)
    notlar.append(kimlik_notu)
    romanlar = veri / "romanlar"
    isler.append(Is("romanlar_derlem", "romanları derlem biçimine çevirme",
                    ["dal.derlem.duzmetin", str(romanlar), "--cikti", str(veri / "derlem-romanlar")], "cpu",
                    atla_eger_var=str(veri / "derlem-romanlar" / "kaynak.json")))
    bolucu_k = modeller / "bolucu-2dil"
    bolucu = bolucu_k / "bolucu.json"
    tanimlar = []
    for _, derlem, _ in ONEGITIM_KAYNAKLARI:
        n = BOLUCU_PARCA.get(derlem)
        tanimlar.append(str(veri / derlem) + (f"@{n}" if n else ""))
    isler.append(Is("iki_dilli_bolucu", "Türkçe + İngilizce sözcük bölücü (işlemci, birkaç saat)",
                    ["dal.bolucu", "egit", *tanimlar, "--cikti", str(bolucu_k)], "cpu",
                    ["romanlar_derlem", "en_vikipedi_hazirla", "en_gutenberg_hazirla"], atla_eger_var=str(bolucu)))
    veri_arg = []
    for ad, derlem, w in ONEGITIM_KAYNAKLARI:
        hedef = kimlik_kok / ad
        on = {"derlem-romanlar": ["romanlar_derlem"], "derlem-en-vikipedi": ["en_vikipedi_hazirla"],
              "derlem-en-gutenberg": ["en_gutenberg_hazirla"]}.get(derlem, [])
        isler.append(Is(f"kodla_{ad}", f"{ad} derlemini kodlama (işlemci; yarıda kalırsa biten parçalar korunur)",
                        ["dal.onegitim", "kodla", str(veri / derlem), "--bolucu", str(bolucu), "--boyut",
                         str(IKI_DILLI_SOZLUK), "--cikti", str(hedef)], "cpu", ["iki_dilli_bolucu", *on],
                        atla_eger_var=str(hedef / "kimlikler.json")))
        veri_arg.append(f"{hedef}={w}")
    for _, derlem, _ in ONEGITIM_KAYNAKLARI[:2]:
        if not (veri / derlem).exists():
            notlar.append(f"{veri / derlem} bulunamadı; Türkçe derlem orada olmalı (önceki aşamalarda kurulmuştu).")
    if not romanlar.exists():
        notlar.append(f"{romanlar} yok; önce 9-Romanlari-Indir.cmd.")
    return isler, notlar, bolucu, veri_arg


def _anlama_isleri(onek: str, taban: Path, bolucu: Path, modeller: Path, veri: Path, bagimli: str,
                   aciklama: str) -> list[Is]:
    cikti = modeller / f"{onek}-anlama"
    return [
        Is(f"{onek}_anlama", f"{aciklama} üstüne anlama eğitimi (cümle → niyet)",
           ["dal.onegitim", "anlama", "--taban", str(taban), "--bolucu", str(bolucu), "--veri", str(veri / "anlama"),
            "--cikti", str(cikti / "anlama.dalm"), "--dakika", "180", "--adim", "8000"], "gpu", [bagimli],
           atla_eger_var=str(cikti / "anlama.dalm")),
        Is(f"{onek}_karsilastir", "anlama sınavında kurallarla karşılaştırma (yalnızca okur)",
           ["dal.dil.anlama_karsilastir", "--model", str(cikti / "anlama.dalm"), "--rapor",
            str(cikti / "karsilastirma.md"), "--olcum", str(_proje() / "docs" / "olcumler")], "cpu",
           [f"{onek}_anlama"], atla_eger_var=str(cikti / "karsilastirma.md")),
    ]


def plan_a5(modeller: Path, veri: Path, kimlik: Path | None = None) -> tuple[list[Is], list[str]]:
    isler, notlar, bolucu, veri_arg = _ortak(modeller, veri, kimlik)
    cikti = modeller / "a5-onegitim"
    kodlar = [f"kodla_{ad}" for ad, _, _ in ONEGITIM_KAYNAKLARI]
    isler.append(Is("a5_onegitim", "~125M iki dilli ön eğitim, 2,5 milyar kimlik (ekran kartı, ~1–3 gün)",
                    ["dal.onegitim", "egit", "--veri", *veri_arg, "--bolucu", str(bolucu), "--cikti", str(cikti),
                     "--boy", "buyuk", "--baglam", "1024", "--yigin", "8", "--birikim", "32", "--hedef-jeton", "2.5e9",
                     "--isinma", "1000", "--dogrulama-araligi", "500", "--kaydet-dakika", "20"], "gpu", kodlar,
                    devam="--devam", atla_eger_var=str(cikti / "model.dalm")))
    isler += _anlama_isleri("a5", cikti / "model.dalm", bolucu, modeller, veri, "a5_onegitim", "~125M model")
    notlar.append("Toplam disk: İngilizce ham ~45 GB + derlemler ve kodlanmış veri ~25 GB (D: sürücüsünde).")
    return isler, notlar


def plan_b1(modeller: Path, veri: Path, kimlik: Path | None = None) -> tuple[list[Is], list[str]]:
    isler, notlar, bolucu, veri_arg = _ortak(modeller, veri, kimlik)
    cikti = modeller / "b1-350m"
    kodlar = [f"kodla_{ad}" for ad, _, _ in ONEGITIM_KAYNAKLARI]
    # A5 bitmeden B1 başlamaz: ikisi aynı kartı paylaşır ve önce küçük modelin sonucu görülsün.
    on = ["a5_onegitim"]
    isler += [
        Is("b1_ayar", "350M model için karta sığan en hızlı ayar (birkaç kısa deneme)",
           ["dal.onegitim", "ayar", "--veri", *veri_arg, "--bolucu", str(bolucu), "--cikti", str(cikti),
            "--boy", "b350", "--baglam", "1024", "--pencere", "256"], "gpu", [*kodlar, *on],
           atla_eger_var=str(cikti / "ayar.json")),
        Is("b1_onegitim", "350M iki dilli ön eğitim, 7 milyar kimlik (ekran kartı, haftalar; kesintiye dayanıklı)",
           ["dal.onegitim", "egit-ayarli", "--cikti", str(cikti), "--veri", *veri_arg, "--bolucu", str(bolucu),
            "--hedef-jeton", "7e9", "--lr", "3e-4", "--en-az-lr", "3e-5", "--isinma", "2000",
            "--dogrulama-araligi", "500", "--kaydet-dakika", "30"], "gpu", ["b1_ayar"],
           devam="--devam", atla_eger_var=str(cikti / "model.dalm")),
    ]
    isler += _anlama_isleri("b1", cikti / "model.dalm", bolucu, modeller, veri, "b1_onegitim", "350M model")
    notlar.append("350M eğitimi büyük kayıt dosyası yazar (~5 GB, 30 dakikada bir); D: sürücüsünde ~15 GB boş yer gerekir.")
    return isler, notlar


def _kilitle(k: Kuyruk) -> bool:
    kilit = k.klasor / "kilit"
    if kilit.exists() and time.time() - kilit.stat().st_mtime < KILIT_SURESI:
        return False
    kilit.write_text(str(os.getpid()), encoding="utf-8")
    return True


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(prog="python -m dal.dongu", description="Arboris döngüsü")
    ap.add_argument("komut", choices=["plan", "basla", "durum", "dur", "yeniden", "baslangica-ekle"])
    ap.add_argument("ad", nargs="?", help="plan adı (a5, b1, p3, ingilizce) ya da yeniden denenecek iş")
    ap.add_argument("--klasor", type=Path, default=VARSAYILAN_KLASOR)
    ap.add_argument("--modeller", type=Path, default=None, help="varsayılan: arayüzde seçilen yer (Arka plan → Depolama)")
    ap.add_argument("--veri", type=Path, default=None, help="varsayılan: arayüzde seçilen yer (Arka plan → Depolama)")
    ap.add_argument("--taban", type=Path, default=None)
    ap.add_argument("--kimlik", type=Path, default=None, help="a5/b1: kodlanmış verinin klasörü (varsayılan: arayüzde seçilen hızlı yer)")
    ap.add_argument("--bolucu", type=Path, default=None)
    ap.add_argument("--bekleme", type=float, default=10.0, help=argparse.SUPPRESS)
    ap.add_argument("--bir-kez", action="store_true", help=argparse.SUPPRESS)  # test: kuyruk bitince çık
    ap.add_argument("--bekle", action="store_true", help="dur: döngü kapanana kadar bekle")
    a = ap.parse_args(argv)
    k = Kuyruk(a.klasor)
    from dal.ayarlar import depolama, depolama_secildi_mi

    ayar_yolu = a.klasor.parent / "ayarlar.json"
    yerler = depolama(ayar_yolu)
    a.veri = a.veri or yerler["veri"]
    a.modeller = a.modeller or yerler["modeller"]
    a.kimlik = a.kimlik or yerler["hizli"]

    if a.komut == "plan":
        planlar = {"p3": lambda: plan_p3(a.modeller, a.veri, a.taban, a.bolucu),
                   "ingilizce": lambda: plan_ingilizce(a.veri), "a5": lambda: plan_a5(a.modeller, a.veri, a.kimlik),
                   "b1": lambda: plan_b1(a.modeller, a.veri, a.kimlik)}
        if a.ad not in planlar:
            ap.error("planlar: " + ", ".join(planlar))
        isler, notlar = planlar[a.ad]()
        if a.ad in ("a5", "b1"):
            notlar.insert(0, f"Depolama: veri {a.veri}, hızlı veri {a.kimlik}, modeller {a.modeller}" +
                          ("" if depolama_secildi_mi(ayar_yolu) else
                           " (varsayılan; değiştirmek için Arboris ekranında Arka plan → Depolama)"))
        eklenen, guncellenen = k.ekle_ve_guncelle(isler)
        for n in notlar:
            _g("NOT: " + n)
        _g(f"Kuyruğa eklenen: {', '.join(eklenen) if eklenen else 'yok (hepsi zaten kuyrukta)'}")
        if guncellenen:
            _g(f"Henüz başlamamış olup yeni plana göre güncellenen: {', '.join(guncellenen)}")
        _g(f"Başlatmak için: python -m dal.dongu basla   (rapor: {k.klasor / 'rapor.md'})")
        return 0
    if a.komut == "durum":
        print(rapor(k, k.oku()))
        return 0
    if a.komut == "dur":
        k.dur_dosyasi.write_text("dur", encoding="utf-8")
        _g("Döngüye durma işareti verildi; çalışan işler durumlarını kaydedip duracak.")
        if a.bekle:
            kilit = k.klasor / "kilit"
            son = time.time() + 420
            while kilit.exists() and time.time() - kilit.stat().st_mtime < KILIT_SURESI and time.time() < son:
                _g("kaydediliyor, bekle…")
                time.sleep(10)
            _g("Döngü durdu, her şey kaydedildi. Bilgisayarı kapatabilirsin." if not kilit.exists() else
               "Döngü hâlâ kapanmadı; yine de kapatırsan en çok son kayıttan bu yana geçen süre kaybolur.")
        return 0
    if a.komut == "yeniden":
        from dal.dongu.kuyruk import yeniden_dene

        if yeniden_dene(a.klasor, a.ad or ""):
            _g(f"{a.ad} yeniden kuyrukta.")
            return 0
        _g(f"Başarısız durumda '{a.ad}' adlı iş yok.")
        return 1
    if a.komut == "baslangica-ekle":
        if os.name != "nt":
            print("Bu komut Windows içindir. Linux'ta: crontab -e → @reboot cd <proje> && python -m dal.dongu basla")
            return 1
        cmd = k.klasor / "baslat.cmd"
        cmd.write_text(f'@echo off\r\nchcp 65001 >nul\r\nset PYTHONIOENCODING=utf-8\r\n'
                       f'title Arboris arka plan - bu pencereyi kapatma (simge durumuna kucultebilirsin)\r\n'
                       f'cd /d "{_proje()}"\r\n"{sys.executable}" -m dal.dongu basla\r\n', encoding="utf-8")
        baslangic = Path(os.environ.get("APPDATA", str(Path.home()))) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
        baslangic.mkdir(parents=True, exist_ok=True)
        kisayol = baslangic / "Arboris-Arka-Plan.cmd"
        kisayol.write_text(f'@echo off\r\nstart "Arboris arka plan" /min cmd /c "{cmd}"\r\n', encoding="utf-8")
        print(f"Tamam: Windows'a her girişte döngü küçültülmüş bir pencerede kendiliğinden başlar.\n  {kisayol}\n"
              f"Kaldırmak için o dosyayı sil.")
        return 0
    # basla
    if k.dur_dosyasi.exists():
        k.dur_dosyasi.unlink()
    if not _kilitle(k):
        _g("Döngü zaten çalışıyor (başka bir pencerede). Durumu görmek için: python -m dal.dongu durum")
        return 1
    gunluk_dosyasi = k.klasor / "dongu.log"

    def yaz(s: str) -> None:  # ekran + günlük dosyası
        _g(s)
        with contextlib.suppress(OSError), gunluk_dosyasi.open("a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + s + "\n")

    yaz(f"Arboris döngüsü başladı. Rapor: {k.klasor / 'rapor.md'}. Durdurmak: python -m dal.dongu dur")
    c = Calistirici(k, _proje(), yaz, a.bekleme)

    orijinal_tur = c.tur

    def tur() -> bool:
        (k.klasor / "kilit").write_text(str(os.getpid()), encoding="utf-8")  # canlılık işareti
        return orijinal_tur()

    c.tur = tur  # type: ignore[method-assign]
    c.nabiz = lambda: (k.klasor / "kilit").write_text(str(os.getpid()), encoding="utf-8")
    try:
        c.calistir(sonsuz=not a.bir_kez)
    except KeyboardInterrupt:
        yaz("Ctrl+C: döngü durdu; çalışan işler durduruldu, bir sonraki başlatmada kaldığı yerden sürecek.")
    finally:
        (k.klasor / "kilit").unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
