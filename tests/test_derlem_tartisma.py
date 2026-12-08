from __future__ import annotations

import gzip
import json
from pathlib import Path

from dal.derlem.tartisma import ZAMAN, dizi_isle, dizilere_bol, hazirla, mesaj_temizle
from tests.test_derlem import dokum

KONUSMA = """{{Vikiproje|Türkiye}}
== Nüfus bilgisi ==
Nüfus rakamı eski görünüyor, 2020 verisiyle güncellenebilir mi? [[Kullanıcı:Ahmet_Yılmaz|Ahmet]] ([[Kullanıcı mesaj:Ahmet Yılmaz|mesaj]]) 12.34, 5 Mart 2020 (UTC)
:Haklısın [[Kullanıcı:Ahmet Yılmaz|Ahmet]], TÜİK verisine baktım ve '''güncelledim'''. {{yapıldı}} --[[Kullanıcı:Zeynep|Zeynep]] · [[Kullanıcı mesaj:Zeynep|💬]] 14:02, 5 Mart 2020 (UTC)
::Teşekkürler, kaynak da ekler misin? <small>[[Kullanıcı:Ahmet Yılmaz|Ahmet]] 15.10, 5 Mart 2020 (UTC)</small>
:::@Zeynep kaynak eklendi ama <s>yanlış</s> sayfa numarası duruyor. [[Özel:Katkılar/88.230.1.5|88.230.1.5]] 16.00, 5 Mart 2020 (UTC)
:Ayrıca bir not daha ekleyeyim buraya. [[Kullanıcı:Zeynep|Zeynep]] 16.30, 5 Mart 2020 (UTC)
İmzasız kalan bir satır
== Tek kişi ==
Burada yalnızca ben varım. [[Kullanıcı:Ali|Ali]] 10.00, 1 Ocak 2021 (UTC)
:Ve yine ben yazıyorum. [[Kullanıcı:Ali|Ali]] 10.05, 1 Ocak 2021 (UTC)
== Bot ==
Sayfa arşivlendi. [[Kullanıcı:ArşivBot|ArşivBot]] 10.00, 1 Ocak 2021 (UTC)
:Tamam teşekkürler bot. [[Kullanıcı:Ali|Ali]] 10.05, 1 Ocak 2021 (UTC)
"""


def test_zaman_damgasi() -> None:
    for z in ("12.34, 5 Mart 2020 (UTC)", "09:05, 17 Ağustos 2015 (UTC)", "5 Mart 2020 12.34 (UTC)",
              "14:02, 5 March 2008 (UTC)"):
        assert ZAMAN.search(f"metin [[Kullanıcı:X|X]] {z}"), z
    assert not ZAMAN.search("5 Mart 2020'de toplandık")


def test_dizi_mesaj_kisi_ve_cevap_yapisi() -> None:
    diziler = dizilere_bol(KONUSMA)
    konular = [k for k, _ in diziler]
    assert konular == ["", "Nüfus bilgisi", "Tek kişi", "Bot"]
    m = dizi_isle(*diziler[1])
    assert m is not None
    assert [(x.kisi, x.girinti, x.ust) for x in m] == [("1", 0, None), ("2", 1, 0), ("1", 2, 1), ("3", 3, 2),
                                                         ("2", 1, 0)]
    metinler = [x.metin for x in m]
    assert metinler[0] == "Nüfus rakamı eski görünüyor, 2020 verisiyle güncellenebilir mi?"
    assert metinler[1] == "Haklısın Kişi 1, TÜİK verisine baktım ve güncelledim."  # ad ve şablon gitti
    assert metinler[3] == "Kişi 2 kaynak eklendi ama sayfa numarası duruyor."  # üstü çizili söz ve IP gitti
    assert all("Ahmet" not in t and "Zeynep" not in t and "88.230" not in t for t in metinler)
    assert dizi_isle(*diziler[2]) is None  # tek kişi konuşmaz
    assert dizi_isle(*diziler[3]) is None  # botun mesajı atılır, tek kişi kalır


def test_temizlik() -> None:
    assert mesaj_temizle(":: Şuna bak: [https://ornek.org kaynak] <ref>x</ref>{{yapıldı}}") == "Şuna bak: kaynak"


def test_ping_ve_oksuz_noktalama() -> None:
    # Eskiden seslenme şablonları silinip geride ",,,," kalıyordu; model de ",,, ve,,...,," yazmayı öğrendi.
    assert mesaj_temizle("{{ping|Ali}}, {{ping|Veli}}, Yetkililere yazıyorum") == "Ali, Veli, Yetkililere yazıyorum"
    assert mesaj_temizle(",,,, Yetkililere, o yüzden") == "Yetkililere, o yüzden"
    assert mesaj_temizle("Örneğin...,, ne dersiniz?") == "Örneğin..., ne dersiniz?"
    dizi = ("{{ping|Bürokrat_Bey|Hizmetli Hanım}} Sayfa vandal saldırısına uğruyor. [[Kullanıcı:Ali|Ali]] 10.00, 1 Ocak 2021 (UTC)\n"
            ":Takip edeceğim. [[Kullanıcı:Zeynep|Zeynep]] 10.05, 1 Ocak 2021 (UTC)\n")
    m = dizi_isle("Koruma", dizi.split("\n"))
    assert m is not None
    assert m[0].metin == "Kişi 3, Kişi 4 Sayfa vandal saldırısına uğruyor."  # seslenilenler de anonim
    assert all("Bürokrat" not in x.metin and "Hizmetli" not in x.metin for x in m)


def test_hazirla_uctan_uca(tmp_path: Path) -> None:
    sayfalar = [("Ankara", 0, None, "Makale metni burada yer alır ve konuşma değildir."),
                ("Tartışma:Ankara", 1, None, KONUSMA),
                ("Vikipedi:Köy çeşmesi", 4, None, KONUSMA.replace("Nüfus", "Kural")),
                ("Vikipedi:Hakkında", 4, None, KONUSMA.replace("Nüfus", "Hakkında")),
                ("Kullanıcı mesaj:Ali", 3, None, KONUSMA.replace("Nüfus", "Özel")),
                ("Tartışma:Ankara2", 1, None, KONUSMA)]  # aynı dizi: tekrar sayılır
    yol = dokum(tmp_path / "d.xml.bz2", sayfalar)
    s = hazirla(yol, tmp_path / "k", isci=1, sessiz=True)
    assert s.sayfa == 3 and s.dizi == 2 and s.tekrar_dizi == 1
    satirlar = []
    for p in sorted((tmp_path / "k").glob("parca-*.jsonl.gz")):
        with gzip.open(p, "rt", encoding="utf-8") as f:
            satirlar += [json.loads(x) for x in f]
    assert {r["sayfa"] for r in satirlar} == {"Tartışma:Ankara", "Vikipedi:Köy çeşmesi"}
    assert all(len(r["mesajlar"]) == 5 for r in satirlar)
    rapor = (tmp_path / "k" / "rapor.md").read_text(encoding="utf-8")
    assert "Örnek diziler" in rapor and "Kişi 1" in rapor
    meta = json.loads((tmp_path / "k" / "kaynak.json").read_text(encoding="utf-8"))
    assert meta["sayilar"]["dizi"] == 2


GERCEK = """== Fotoğraf ==
Daha kaliteli bir fotoğraf kullanılamaz mıydı? — Bu imzasız yazı [[Özel:Katkılar/85.100.1.2|85.100.1.2]] ([[Kullanıcı mesaj:85.100.1.2|mesaj]] • [[Özel:Katkılar/85.100.1.2|katkılar]]) tarafından eklenmiştir.
:Sayın anonim kullanıcı, telif hakları nedeniyle yalnızca serbest lisanslı fotoğraflar kullanabiliyoruz.--[[Kullanıcı:Vito Genovese|<span style="color:navy">Vito</span>]]<sup>[[Kullanıcı mesaj:Vito Genovese|💬]]</sup> 10.00, 1 Ocak 2015 (UTC)
::Dediğiniz doğru Vito, ama [[:Kullanıcı:Ilgarod|ILGAROD]] başka şey söylemişti.Bence de öyle. [[Kullanıcı:Ilgarod|ILGAROD]] 11.00, 1 Ocak 2015 (UTC)
:::I would invite those who have opinions on this topic to share them in the article. [[Kullanıcı:Zed|Zed]] 12.00, 1 Ocak 2015 (UTC)
:::SİZ NE ANLARSINIZ BU İŞTEN HEPİNİZ YANLIŞ YAZIYORSUNUZ BURADA [[Kullanıcı:Zed|Zed]] 12.05, 1 Ocak 2015 (UTC)
:::Bunu yazan salak herhalde, okumamış. [[Kullanıcı:Zed|Zed]] 12.10, 1 Ocak 2015 (UTC)
"""


def test_gercek_verideki_bicimler() -> None:
    from collections import Counter

    say: Counter[str] = Counter()
    m = dizi_isle(*dizilere_bol(GERCEK)[0], say)
    assert m is not None
    metinler = [(x.kisi, x.metin) for x in m]
    # imzasız notu metinden atıldı ve sınır sayıldı: ilk iki mesaj birleşmedi
    assert metinler[0] == ("1", "Daha kaliteli bir fotoğraf kullanılamaz mıydı?")
    assert metinler[1] == ("2", "Sayın anonim kullanıcı, telif hakları nedeniyle yalnızca serbest lisanslı fotoğraflar kullanabiliyoruz.")
    # takma ad (ILGAROD) ve ":Kullanıcı:" bağlantısı gizlendi; eksik boşluk eklendi
    assert metinler[2] == ("3", "Dediğiniz doğru Kişi 2, ama Kişi 3 başka şey söylemişti. Bence de öyle.")
    assert len(m) == 3 and say == Counter({"İngilizce": 1, "bağırma (büyük harf)": 1, "kaba dil": 1})
    assert all("ILGAROD" not in t and "Vito" not in t and "85.100" not in t for _, t in metinler)


def test_sondaki_tire_artigi() -> None:
    assert mesaj_temizle("nasıl getirebilmiştir? — {{imzasız|1.2.3.4}}") == "nasıl getirebilmiştir?"
    assert mesaj_temizle("söz edilmiyor. —") == "söz edilmiyor."


def test_kisisel_saldiri_ve_sert_dizi() -> None:
    from collections import Counter

    sert = """== Konu ==
Bu bilgi yanlış, düzeltilmeli bence. [[Kullanıcı:A|A]] 10.00, 1 Ocak 2015 (UTC)
:Bacak kadar çocuk karar veremez buna. [[Kullanıcı:B|B]] 10.05, 1 Ocak 2015 (UTC)
::Seviyeni belli ettin, başka bir şey demiyorum. [[Kullanıcı:A|A]] 10.10, 1 Ocak 2015 (UTC)
:::Kaynak ekledim, bakabilirsiniz. [[Kullanıcı:C|C]] 10.15, 1 Ocak 2015 (UTC)
"""
    say: Counter[str] = Counter()
    assert dizi_isle(*dizilere_bol(sert)[0], say) is None
    assert say["kişisel saldırı"] == 2 and say["sert dizi (bütünüyle atıldı)"] == 1
