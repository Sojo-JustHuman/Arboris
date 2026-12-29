"""Kullanıcının tarifinden kurulan, soru soran programlar."""

from __future__ import annotations

from pathlib import Path

import pytest

from dal.dil.sohbet import Dal
from dal.kod.etkilesim import Calisan
from dal.kod.etkilesim_oku import tariften

TAHMIN = ('1 ile 10 arasında bir sayı tut. Bana tahminimi sor. '
          'Tahminim büyükse "daha küçük" de, küçükse "daha büyük" de. '
          'Bilene kadar sürsün.')


@pytest.mark.parametrize(("tarif", "parcalar"), [
    (TAHMIN, ["random.randint(1, 10)", "while True:", "if tahmin == tutulan:"]),
    ('Adımı sor, "Selam" ve adımı yaz.', ['input("Adın: ")', 'print("Selam", ad)']),
    ("Bana iki sayı sor ve toplamlarını söyle, \"bitir\" yazana kadar tekrar et.",
     ["sayi + sayi2", '"bitir"']),
    ('1-10 arası bir sayı tut, tahminimi sor. Bilirsem "bildin" de.', ["random.randint(1, 10)"]),
    ("1'den 100'e kadar rastgele bir sayı seç. Tahminimi sor. 7 hakkım olsun. "
     "Bilirsem \"oldu\" de. Hakkım biterse sayıyı söyle.",
     ["randint(1, 100)", "range(1, 8)", 'print("Tuttuğum sayı:", tutulan)']),
    ('Şifremi sor. Şifre 1234 ise "açıldı" de, değilse "hatalı" de. Doğru girene kadar tekrar et.',
     ["sifre == 1234", "break"]),
    ("Sayı iste, 0 girilene kadar topla, sonra toplamı yaz.", ["if sayi == 0:", "girilenler.append(sayi)"]),
    ('Rengimi sor, mavi dersem "deniz" de, başka bir renk dersem "güzel" de.', ['== "mavi"', "else:"]),
    ('"kırmızı", "mavi" ve "yeşil" renklerinden birini tut. Rengi sor. Doğruysa "bildin" yaz. 3 hakkım var. '
     "Hakkım bitince rengi söyle.", ['["kırmızı", "mavi", "yeşil"]', "secilen)"]),
    ("Bir sayı sor, asalsa \"asal\" de, değilse \"değil\" de, "
     "sonra başka sayı ister misin diye sor, hayır dersem bitir.",
     ['"Başka sayı ister misin? "', '== "hayır"']),
])
def test_tariften_program(tarif: str, parcalar: list[str]) -> None:
    s = tariften(tarif)
    assert s.program is not None, (s.neden, s.bilinmeyen)
    for p in parcalar:
        assert p in s.kod, s.kod
    assert s.sinama is not None and not s.sinama.hata


@pytest.mark.parametrize("tarif", [
    "Ekrana yılan çiz, ok tuşlarıyla hareket etsin.",
    "Bir kelime sor ve harflerini tersten yaz.",
    '1 ile 100 arasında sayı seç. Tahminimi sor. Uzaksa "soğuk", yakınsa "sıcak" de. Bilene kadar sürsün.',
    "Fiyatı sor, yüzde 20 indirimlisini söyle.",
    "Bir kelime tut, harflerini sor, bilene kadar devam et.",
])
def test_anlamadigi_soz_varsa_program_yazmaz(tarif: str) -> None:
    s = tariften(tarif)
    assert s.program is None and not s.kod and (s.neden or s.bilinmeyen)


@pytest.fixture
def dal() -> Dal:
    return Dal()


def test_tarif_yoksa_oyunu_bilmez_sorar(dal: Dal) -> None:
    y = dal.soyle("sayı tahmin oyunu yap").metin
    assert "“sayı tahmin oyunu” nasıl bir şey bilmiyorum" in y and "```" not in y
    assert "1.692" in dal.soyle("47 çarpı 36 kaç").metin  # araya giren söz olağan yolundan gider
    assert "```python" in dal.soyle(TAHMIN).metin


@pytest.mark.parametrize("soz", [
    "sayı tahmin oyunu yapabilirmisin", "sayı tahmin oyunu yapabilir misin?",
    "bana sayı tahmin oyunu yazar mısın lütfen",
    "sayı tahmin oyunu yapabiliyor musun", "sayı tahmin oyunu kodlar mısın",
    "sayı tahmin oyunu yapmanı istiyorum",
    "benim için sayı tahmin oyunu oluşturur musun", "sayı tahmin oyunu istiyorum",
    "sayı tahmin oyunu yapıversene", "sayı tahmin oyunu yapmaya ne dersin",
    "yapar mısın bana sayı tahmin oyunu"])
def test_istek_nasil_soylenirse_soylensin(dal: Dal, soz: str) -> None:
    assert dal.soyle(soz).metin.startswith("“sayı tahmin oyunu” nasıl bir şey bilmiyorum")
    assert "```python" in dal.soyle(TAHMIN).metin


@pytest.mark.parametrize("soz", ["dün oyun yaptım", "oyun yapmayı seviyorum", "oyun yapma", "oyun nedir",
                                 "oyun oynayalım", "bu oyunu yapmışlar", "oyunu yapamadım",
                                 "oyun yapabilir miyim", "oyunu bitirdim"])
def test_oyundan_soz_etmek_istek_degildir(dal: Dal, soz: str) -> None:
    dal.soyle(soz)
    assert dal.etkilesim is None


def test_bilinmeyen_fiil_sorulur_ve_ogrenilir(dal: Dal) -> None:
    y = dal.soyle("zar oyunu tasarlar mısın").metin
    assert "“tasarlar” sözünü bilmiyorum" in y and dal.etkilesim is None
    assert "“zar oyunu” nasıl bir şey bilmiyorum" in dal.soyle("evet").metin
    dal.soyle("boşver")
    # öğrenilen kök, hiç söylenmemiş eklerle de tanınır
    assert "“kart oyunu” nasıl bir şey bilmiyorum" in dal.soyle("bana kart oyunu tasarlasana").metin


def test_ogrenilen_fiil_kalicidir_silinince_unutulur(tmp_path: Path) -> None:
    from dal.arayuz.dallar import anlam, sil

    d = Dal(tmp_path / "h")
    d.soyle("zar oyunu tasarlar mısın")
    d.soyle("evet")
    d = Dal(tmp_path / "h")
    assert d._ogrenilen_fiiller() == {"tasarla": "yap"}
    (b,) = d.store.region("birikim/fiil")
    assert "Sen öğrettin" in anlam(d.store, b)["cumle"]
    sil(d.store, b.id, onay=True)
    assert d._ogrenilen_fiiller() == {}
    d.soyle("zar oyunu tasarlar mısın")
    d.soyle("evet")
    assert d._ogrenilen_fiiller() == {"tasarla": "yap"}


def test_reddedilen_fiil_ogrenilmez(dal: Dal) -> None:
    dal.soyle("zar oyunu patlat")
    assert "yapmıyorum" in dal.soyle("hayır").metin
    assert "“patlat” sözünü bilmiyorum" in dal.soyle("zar oyunu patlat").metin


def test_duzelt_oyna_sakla(dal: Dal) -> None:
    dal.soyle("sayı tahmin oyunu yap")
    dal.soyle(TAHMIN)
    y = dal.soyle('şunu da ekle: bilince "tebrikler" de ve kaç denemede bildiğimi söyle').metin
    assert 'print("tebrikler")' in y and "deneme += 1" in y
    assert "random.randint(1, 3)" in dal.soyle("10 yerine 3 olsun").metin
    assert "geçmiyor" in dal.soyle("kırk yerine elli olsun").metin
    assert "**Tahminin:**" in dal.soyle("oyna").metin
    assert "Bir sayı yaz." in dal.soyle("abc").metin
    cevaplar = [dal.soyle(str(n)).metin for n in (1, 2, 3) if dal.etkilesim.calisan is not None]
    assert "tebrikler" in cevaplar[-1] and f"Deneme sayısı: {len(cevaplar)}" in cevaplar[-1]
    assert "Sakladım: “sayı tahmin oyunu”" in dal.soyle("doğru").metin
    dal.soyle("47 çarpı 36 kaç")
    assert "sen tarif etmiştin" in dal.soyle("sayı tahmin oyunu yap").metin
    assert "**Tahminin:**" in dal.soyle("sayı tahmin oyununu oynayalım").metin
    assert "Bıraktım" in dal.soyle("bırak").metin


@pytest.mark.parametrize("soz", ["bana bir fıkra anlat", "dün kasiyer bana kart sordu", "oyna",
                                 "arkadaşıma ne sormalıyım", "iki sayının toplamını bulan program yaz"])
def test_baska_sozlere_karismaz(dal: Dal, soz: str) -> None:
    y = dal.soyle(soz)
    assert not (y.bilgi or {}).get("etkilesim") and dal.etkilesim is None


TAS_KAGIT = (
    "başta kullanıcıdan 3 kelimeden birini iste taş,kağıt yada makas seçilen değere karşı yine "
    "aynı 3 değerden "
    "(taş,kağıt,makas) rastgele bir tanesini seç ve kullanıcının verdiği değerle karşılaştır "
    "eğer kullanıcı taş dediyse sistem taş çıkardıysa başa dön ve soruyu tekrar sor "
    "eğer kullanıcı taş dediyse sistem makas verdiyse oyuncu kazandı yaz ve oyunu bitir "
    "eğer kullanıcı taş dediyse sistem kağıt verdiyse oyuncu kaybetti yaz ve bitir "
    "kullanıcı kağıt verdiyse sistem kağıt verdiyse başa dön ve soruyu tekrar sor "
    "eğer kullanıcı kağıt verdiyse sistem taş verdiyse oyuncu kazandı yaz ve oyunu bitir "
    "eğer kullanıcı kağıt verdiyse sistem makas verdiyse oyunu kaybettin yaz ve bitir "
    "eğer kullanıcı maka s verdiyse sistem makas verdiyse başa dön ve soruyu tekrar sor "
    "eğer kullanıcı makas veridyse sistem kağıt verdiyse oyuncu kazandı de ve oyunu bitir ")
SON = "eğer kullanıcı makas verdiyse sistem taş verdiyse oyuncu kaybetti de ve oyunu bitir"


def test_noktasiz_yazilmis_tarif() -> None:
    """Kullanıcının gerçek tarifi, yazım yanlışlarıyla: dokuz durumun her biri söylediği gibi."""
    s = tariften(TAS_KAGIT + SON)
    assert s.program is not None, s
    assert s.yazim == [("maka s", "makas"), ("veridyse", "verdiyse")] and not s.eksik
    yener = {("taş", "makas"), ("kağıt", "taş"), ("makas", "kağıt")}
    for ben in ("taş", "kağıt", "makas"):
        for sen in ("taş", "kağıt", "makas"):
            c = Calisan(s.program)
            c.r.choice = lambda _, sen=sen: sen  # type: ignore[method-assign,misc]
            c.baslat()
            cikti = " ".join(c.devam(ben))
            assert c.bitti == (ben != sen)
            assert ("kazandı" in cikti) == ((ben, sen) in yener)
            assert ("kaybetti" in cikti) == (ben != sen and (ben, sen) not in yener)


@pytest.mark.parametrize("tarif", [
    TAS_KAGIT + SON,
    "bir sayı tut 1 ile 20 arasında kullanıcıya tahminini sor "
    "eğer tahmin sayıdan küçükse yukarı yaz ve tekrar sor "
    "eğer tahmin sayıdan büyükse aşağı yaz ve tekrar sor eğer eşitse kazandın yaz ve oyunu bitir",
    "kullanıcıdan parola iste parola \"elma\" ise \"girdin\" yaz ve bitir "
    "değilse \"olmadı\" yaz ve tekrar sor",
    "benden bir sayı al sayı 10'dan büyükse ve çiftse \"büyük çift\" yaz değilse \"başka\" yaz"])
def test_sohbet_tarifi_kisaltmadan_okur(dal: Dal, tarif: str) -> None:
    """Sohbete yazılan tarif, okuyucunun kurduğu programı vermeli: ilk mesajda da, istekten sonra da."""
    kod = tariften(tarif).kod
    assert kod and kod in dal.soyle(tarif).metin
    dal.soyle("zar oyunu yap")
    assert kod in dal.soyle(tarif).metin


def test_soylenmeyen_durum_bildirilir() -> None:
    assert tariften(TAS_KAGIT).eksik == ["sen “makas”, ben “taş”"]


@pytest.mark.parametrize(("tarif", "olan", "olmayan"), [
    ("kullanıcıdan bir renk iste eğer kırmızı dediyse dur yaz "
     "başka bir renk dediyse bekle yaz ve başa dön", "else:", '"renk":'),
    ("evet mi hayır mı diye sor evet dersem harika yaz hayır dersem üzüldüm yaz "
     "ikisi de değilse anlamadım yaz ve soruyu tekrar sor", "continue", '"ikisi"'),
    ("oyuncudan taş, kağıt, makas kelimelerinden birini iste. "
     "Bilgisayar da aynı kelimelerden rastgele birini seçsin. "
     "İkisi aynıysa başa dön, değilse bitti yaz ve bitir.", "continue", "kelimelerin"),
    ("bir sayı tut 1 ile 20 arasında kullanıcıya tahminini sor tahmin sayıdan "
     "küçükse yukarı yaz ve tekrar sor büyükse aşağı yaz ve tekrar sor "
     "eşitse kazandın yaz ve oyunu bitir", "random.randint(1, 20)", "else:"),
])
def test_tirnaksiz_ve_basa_donen_tarifler(tarif: str, olan: str, olmayan: str) -> None:
    s = tariften(tarif)
    assert s.program is not None, s
    assert olan in s.kod and olmayan not in s.kod


@pytest.mark.parametrize("tarif", [
    "kullanıcıdan 1 ile 3 arasında bir sayı iste aynıysa kazandın yaz",
    "bir zar at eğer 6 gelirse kazandın yaz",
    "kullanıcıdan bir kelime iste uzunluğu 5'ten büyükse uzun yaz değilse kısa yaz sonra başa dön",
    "kullanıcıdan 3 kelimeden birini iste: taş, kağıt. taş derse sert yaz",
    "kullanıcıdan bir sayı iste sayı 5'ten büyükse logaritmasını yaz"])
def test_emin_olmadigini_yazmaz(tarif: str) -> None:
    s = tariften(tarif)
    assert s.program is None and (s.neden or s.bilinmeyen)


# ------------------------------------------------ yarım kalan tarif: yalnız takıldığım yer sorulur

ZAR = 'bir zar at eğer 6 gelirse kazandın yaz ve bitir değilse "olmadı" yaz ve başa dön'


def test_yalniz_takildigi_yer_sorulur_ve_ogrenilir(tmp_path: Path) -> None:
    from dal.arayuz.dallar import anlam, sil

    d = Dal(tmp_path / "d")
    d.soyle("zar oyunu yap")
    y = d.soyle(ZAR)
    assert "**bir zar at**" in y.metin and "```python" not in y.metin
    y = d.soyle("1 ile 6 arasında bir sayı tut")
    assert "random.randint(1, 6)" in y.metin and 'print("olmadı")' in y.metin
    assert d._ogrenilen_sozler() == {}  # onaylanmadan öğrenilmez
    assert "“bir zar at” = “1 ile 6 arasında bir sayı tut”" in d.soyle("doğru").metin
    d = Dal(tmp_path / "d")  # kalıcı
    d.soyle("başka bir oyun yap")
    y = d.soyle('bir zar at eğer 3 gelirse "üç" yaz değilse "başka" yaz')
    assert "random.randint(1, 6)" in y.metin and "Öğrettiğin sözler" in y.metin
    (b,) = d.store.region("birikim/soz")
    assert "Sen öğrettin" in anlam(d.store, b)["cumle"]
    sil(d.store, b.id, onay=True)
    assert d._ogrenilen_sozler() == {}


def test_kosul_dusmez(dal: Dal) -> None:
    """Takıldığım kısımda bir koşul da varsa, kullanıcı yalnız işi yeniden söylese de koşul yerinde kalır."""
    y = dal.soyle('oyun yap: 1 ile 3 arasında sayı tut. Tahminimi sor. '
                  'bilirsem süper diye bağırsın değilse "olmadı" yaz.')
    assert "süper diye bağırsın" in y.metin
    y = dal.soyle("süper yaz")
    assert "else:" in y.metin and 'print("süper")' in y.metin and 'print("olmadı")' in y.metin


def test_anlasilmayan_cevap_tarifi_bozmaz(dal: Dal) -> None:
    dal.soyle("bir oyun yap")
    dal.soyle("Bir kelime sor ve harflerini tersten yaz.")
    y = dal.soyle("vırt zırt yaz")
    assert "tarifin duruyor" in y.metin and "**harflerini tersten yaz**" in y.metin
    assert "tersi(kelime)" in dal.soyle("kelimenin tersini yaz").metin


def test_eksik_cumle_eklenir_ilgisiz_soz_eklenmez(dal: Dal) -> None:
    dal.soyle("bir oyun yap")
    y = dal.soyle("kullanıcı taş kağıt makastan birini seçsin bilgisayar da seçsin "
                  "aynıysa berabere yaz ve başa dön")
    assert "```python" not in y.metin
    assert "tarif" not in dal.soyle("5 çarpı 3 kaç?").metin.lower()
    assert 'print("bitti")' in dal.soyle("değilse bitti yaz ve bitir").metin


def test_bir_baskasi_demek(dal: Dal) -> None:
    dal.soyle("bir oyun yap")
    dal.soyle("Bir kelime sor ve harflerini tersten yaz.")
    assert "tersi(kelime)" in dal.soyle("harflerini tersten demek kelimenin tersini demek").metin


def test_olmayan_parca_basta_soylenir(dal: Dal) -> None:
    """Bende olmayan bir şey isteniyorsa başka sözlerle yazdırılmaz; uzun tarif cevapta geri basılmaz."""
    t = ('Bir oyun olsun. Başlangıçta oyuncunun sağlığı 100, enerjisi 100. '
         'Oyuncuya "dinlen" ya da "savaş" seçeneklerini sor. '
         'Oyuncu "dinlen" derse enerjisini 40 artır. '
         'Oyuncu "savaş" derse yüzde 50 ihtimalle kurt sağlığını 15 azaltsın ve '
         '"canın yandı" yaz. Ana menüden "çık" seçilirse ayarlar menüsüne dönsün. '
         'Sağlık 0 olursa programı bitir.')
    y = dal.soyle(t).metin
    assert "enerjisini" not in y.split("**")[0] and "**olasılık" not in y and "menüden" in y
    assert "**çanta" not in y
    assert t[:60] not in y and "```python" not in y
    assert len(y) < 1200


def test_uzun_anlatim_cevapta_tekrarlanmaz() -> None:
    from dal.kod.cumle import CumleSonucu
    from dal.kod.cumle_cevap import anlamadim

    uzun = "kelime " * 50
    y = anlamadim(CumleSonucu(bilinmeyen=["kelime"]), uzun.strip())
    assert "kelime kelime" not in y


@pytest.mark.parametrize(("kosul", "isaret", "anlatim"), [
    ("yaşım 18 ve üstüyse", ">= 18", "≥ 18"), ("en az 18 ise", ">= 18", "≥ 18"),
    ("yaşım 18 veya altına düşerse", "<= 18", "≤ 18"),
    ("yaşım 18'i geçerse", "> 18", "> 18"), ("yaşım 18'in altına düşerse", "< 18", "< 18")])
def test_sinir_kosullari_dogru_okunur_ve_dogru_anlatilir(kosul: str, isaret: str, anlatim: str) -> None:
    from dal.kod.etkilesim_cevap import acikla

    s = tariften(f'yaşımı sor {kosul} "gir" yaz')
    assert s.program is not None, s.neden
    assert isaret in s.kod and f"cevabın {anlatim} ise" in acikla(s.program)


def test_obur_turlu_degilse_demektir() -> None:
    assert "else:" in tariften("benden bir kelime al kelime palindromsa evet yaz öbür türlü hayır yaz").kod


# ------------------------------------------------ istenen şeyin adı değil, ne olduğu önemli

@pytest.mark.parametrize("istek", [
    "bilgi yarışması yap", "yapılacaklar listesi yapsana", "bana bir quiz hazırla", "bilet "
    "uygulaması yapabilir misin",
    "kahve siparişi alan bir şey yap"])
def test_adinda_oyun_gecmeyen_istek(dal: Dal, istek: str) -> None:
    y = dal.soyle(istek)
    assert "nasıl bir şey bilmiyorum" in y.metin and "kendi cümlelerinle" in y.metin
    assert "input(" in dal.soyle('adımı sor, "Merhaba" ve adımı yaz').metin


def test_adsiz_tarif_yapisindan_taninir(dal: Dal) -> None:
    y = dal.soyle("müşteriye kahve mi çay mı istediğini danış kahve derse 50 lira yaz çay derse 20 lira yaz")
    assert "Yalnız o kısmı" in y.metin


@pytest.mark.parametrize("soz", [
    "Öğretmen soru sorar, bilmezsem kızar, bilirsem aferin der, ben de sevinirim.",
    "Bugün markete git, süt al, eğer süt yoksa ayran al, sonra bana haber ver.",
    "Patronum her gün rapor ister, geç kalırsam kızar, bana hep aynı şeyi söyler.",
    "Eğer yağmur yağarsa ne yapmalıyım, bana söyle.", "bunu yap", "ödevimi yap"])
def test_anlati_tarif_sanilmaz(dal: Dal, soz: str) -> None:
    dal.soyle(soz)
    assert dal.etkilesim is None
