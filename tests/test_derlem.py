"""Derlem hattı: Vikipedi temizleyici, akışla okuma, tekrar ayıklama, kaynak kaydı, rapor."""

from __future__ import annotations

import bz2
import gzip
import hashlib
import json
from pathlib import Path
from xml.sax.saxutils import escape

import pytest

from dal.derlem.hat import hazirla, sayfalar, site_bilgisi
from dal.derlem.viki import iyi_paragraf, temizle


@pytest.mark.parametrize(("wiki", "want"), [
    ("'''Ankara''', [[Türkiye]]'nin [[başkent]]i.", "Ankara, Türkiye'nin başkenti."),
    ("[[İç Anadolu Bölgesi|İç Anadolu]]'da", "İç Anadolu'da"),
    ("A{{bilgi kutusu|x={{iç|y}}|z=w}}B", "AB"),
    ("Şehir.<ref>{{web kaynağı|url=http://x}}</ref> Sonra.<ref name=\"a\"/>", "Şehir. Sonra."),
    ("Bak: [https://x.org resmî site] ve https://y.org adresi.", "Bak: resmî site ve adresi."),
    ("Antik adı ''Ankyra''dır ([[Yunanca]]: {{dil|el|Ἄγκυρα}}).", "Antik adı Ankyradır."),
    ("Önce<!-- gizli --> sonra &nbsp;boşluk.", "Önce sonra boşluk."),
    ("x <math>a^2</math> y", "x y"),
])
def test_cleaner(wiki: str, want: str) -> None:
    assert temizle(wiki) == [want]


def test_cleaner_drops_files_categories_tables_and_tail_sections() -> None:
    w = """Giriş paragrafı burada yer alır.
[[Dosya:A.jpg|küçükresim|[[Anıtkabir]] açıklaması]]
{| class="wikitable"
| a || b
|}
== Tarih ==
Tarih paragrafı.
== Kaynakça ==
Bu kaynakçadır.
[[Kategori:Şehirler]]
[[en:Ankara]]"""
    assert temizle(w) == ["Giriş paragrafı burada yer alır.", "Tarih paragrafı."]


def test_good_paragraph_filter() -> None:
    assert iyi_paragraf("Ankara, Türkiye'nin başkenti ve en kalabalık ikinci şehridir.")
    assert not iyi_paragraf("Kısa cümle.")
    assert not iyi_paragraf("1923 1924 1925 1926 1927 1928 1929 1930")
    assert not iyi_paragraf("Bu paragrafta artık {{şablon}} işaretleme kalmış durumda.")


def dokum(path: Path, pages: list[tuple[str, int, str | None, str]]) -> Path:
    x = ['<mediawiki xmlns="http://www.mediawiki.org/xml/export-0.11/" version="0.11" xml:lang="tr">',
         "<siteinfo><sitename>Vikipedi</sitename><dbname>trwiki</dbname>"
         "<base>https://tr.wikipedia.org/wiki/Anasayfa</base><generator>MediaWiki 1.45</generator></siteinfo>"]
    for i, (t, ns, red, text) in enumerate(pages, 1):
        x.append(f"<page><title>{escape(t)}</title><ns>{ns}</ns><id>{i}</id>"
                 + (f'<redirect title="{escape(red)}" />' if red else "")
                 + f"<revision><id>{100 + i}</id><parentid>{50 + i}</parentid><timestamp>2026-11-01T00:00:00Z</timestamp>"
                 f'<text bytes="{len(text)}" xml:space="preserve">{escape(text)}</text></revision></page>')
    x.append("</mediawiki>")
    path.write_bytes(bz2.compress("\n".join(x).encode()))
    return path


LONG = "Bu paragraf yeterince uzun bir Türkçe düzyazı örneğidir ve derleme girmelidir."


def test_reads_only_articles_without_redirects(tmp_path: Path) -> None:
    p = dokum(tmp_path / "d.xml.bz2", [
        ("Ankara", 0, None, LONG), ("Başkent", 0, "Ankara", "#YÖNLENDİRME [[Ankara]]"),
        ("Kullanıcı:X", 2, None, LONG), ("Eski", 0, None, "#REDIRECT [[Ankara]]"), ("İzmir", 0, None, LONG + " İzmir."),
    ])
    assert [(pid, t) for pid, t, _ in sayfalar(p)] == [("1", "Ankara"), ("5", "İzmir")]
    assert site_bilgisi(p)["dbname"] == "trwiki"


@pytest.mark.parametrize("isci", [1, 2])
def test_pipeline_dedupes_records_source_and_reports(tmp_path: Path, isci: int) -> None:
    p = dokum(tmp_path / "trwiki-x-pages-articles.xml.bz2", [
        ("Ankara", 0, None, f"{LONG}\n\nAnkara, Türkiye'nin başkentidir ve en kalabalık ikinci şehridir.\n== Kaynakça ==\nx"),
        ("Kopya", 0, None, LONG),  # aynı paragraf: tekrar
        ("Boş", 0, None, "{{sadece şablon}}"),
    ])
    sha = hashlib.sha1(p.read_bytes()).hexdigest()
    sums = tmp_path / "sha1sums.txt"
    sums.write_text(f"{sha}  trwiki-x-pages-articles.xml.bz2\n")
    out = tmp_path / "derlem"
    s = hazirla(p, out, sha1=str(sums), isci=isci, sessiz=True)
    assert (s.makale, s.paragraf, s.tekrar_paragraf, s.bos_makale) == (3, 2, 1, 2)
    with gzip.open(out / "parca-00000.jsonl.gz", "rt", encoding="utf-8") as f:
        rows = [json.loads(x) for x in f]
    assert [r["baslik"] for r in rows] == ["Ankara"] and len(rows[0]["paragraflar"]) == 2
    meta = json.loads((out / "kaynak.json").read_text(encoding="utf-8"))
    assert meta["kaynak_sha1"] == sha and "CC BY-SA" in meta["lisans"] and meta["sayilar"]["paragraf"] == 2
    report = (out / "rapor.md").read_text(encoding="utf-8")
    assert "Derlem raporu" in report and "Ankara" in report


def test_corrupt_download_is_refused(tmp_path: Path) -> None:
    p = dokum(tmp_path / "d.xml.bz2", [("A", 0, None, LONG)])
    with pytest.raises(SystemExit):
        hazirla(p, tmp_path / "o", sha1="0" * 40, isci=1, sessiz=True)


def test_gorunmez_karakterler_atilir() -> None:
    from dal.derlem.viki import temizle

    ps = temizle("Ankara­lı bir yazar​ olan Ahmet&nbsp;Bey burada uzun süre yaşamıştır.")
    assert ps == ["Ankaralı bir yazar olan Ahmet Bey burada uzun süre yaşamıştır."]


def test_incele_ornek_bulur(tmp_path: Path) -> None:
    import gzip
    import json

    from dal.derlem.hat import incele

    with gzip.open(tmp_path / "parca-00000.jsonl.gz", "wt", encoding="utf-8") as f:
        f.write(json.dumps({"id": "1", "baslik": "A", "paragraflar": ["bir [[kalıntı]] var", "temiz"]}) + "\n")
    out = incele(tmp_path, "[|")
    assert "1 paragrafta" in out and "⟦[⟧" in out and "## `|` (U+007C): 0 paragrafta" in out


def test_duz_metin_dipnotlar_ve_artiklar() -> None:
    from dal.derlem.viki import iyi_paragraf, temizle

    [p] = temizle("Shell Enerji arasında ilk kontrat devri anlaşması imzalandı[cite: 11]. Puglia'da [3] ve Cilento'da yaşadılar.[7]")
    assert p == "Shell Enerji arasında ilk kontrat devri anlaşması imzalandı. Puglia'da ve Cilento'da yaşadılar."
    [p] = temizle("Ağ gecikmesini azaltmayı amaçlamaktadır.:contentReference[oaicite:5]{index=5} Yeni bir cümle daha burada.")
    assert "oaicite" not in p and "index" not in p
    # dizi yazımı ve köşeli ayraçlı açıklamalar korunur
    [p] = temizle("Döngü dizinin diğer elemanlarına değer atar: a[1] = 70 olur ve böyle devam eder.")
    assert "a[1] = 70" in p
    [p] = temizle("Altı haftalık kısa bir süre içinde [aslında yaklaşık 9 hafta] tüm donanmayı yendi.")
    assert "[aslında yaklaşık 9 hafta]" in p
    assert not iyi_paragraf("Her koordinat çerçevesi için \\dot{f}(t) nin bir komşuluğunda denklemler elde edilir.")
    assert iyi_paragraf("MS-DOS'ta örnek komut C:\\> REN LATS.TXT TUFAN.DOC biçiminde yazılır ve çalışır.")


def test_eski_parcalar_silinir(tmp_path: Path) -> None:
    out = tmp_path / "o"
    out.mkdir()
    (out / "parca-00099.jsonl.gz").write_bytes(b"eski")
    p = dokum(tmp_path / "d.xml.bz2", [("A", 0, None, "Bu makale yeterince uzun bir paragraf içeriyor ve testte işe yarıyor.")])
    hazirla(p, out, isci=1, sessiz=True)
    assert not (out / "parca-00099.jsonl.gz").exists() and (out / "parca-00000.jsonl.gz").exists()
