import subprocess
import sys
from pathlib import Path

import pytest

from dal.arb import komut
from dal.arb.cozumleyici import cozumle
from dal.arb.hata import DilHatasi

KOK = Path(__file__).resolve().parents[2]
BOZUK = sorted((KOK / "tests" / "arb" / "hata").glob("*.arb")) + sorted(
    y.with_suffix(".arb") for y in (KOK / "tests" / "arb" / "kelime").glob("*.hata"))
# Her bozuk programda hatanın olduğu satır, elle yazılmıştır.
SATIRLAR = {
    "baslik": 1, "bos_blok": 2, "don_disarida": 2, "dongu_disinda": 4, "eksik_deger": 2,
    "girinti": 3, "hazir_ad": 2, "iki_nokta": 2, "karisik_her": 2, "metin_ici": 2,
    "noktali_virgul": 2, "parantez": 3, "tek_esittir": 3, "tirnak": 2, "yalniz_degilse": 2,
    "zincir": 2,
}


def test_en_az_on_bozuk_program_ve_dogru_satir():
    assert len(SATIRLAR) >= 10
    assert {y.stem for y in (KOK / "tests" / "arb" / "hata").glob("*.arb")} == set(SATIRLAR)
    for ad, satir in SATIRLAR.items():
        with pytest.raises(DilHatasi) as bilgi:
            cozumle((KOK / "tests" / "arb" / "hata" / f"{ad}.arb").read_text(encoding="utf-8"))
        assert bilgi.value.satir == satir, ad


@pytest.mark.parametrize("arb", BOZUK, ids=lambda y: y.stem)
def test_butun_hata_alanlari_dolu(arb):
    kaynak = arb.read_text(encoding="utf-8")
    with pytest.raises(DilHatasi) as bilgi:
        cozumle(kaynak)
    alanlar = bilgi.value.alanlar()
    assert all(deger not in (None, "") for deger in alanlar.values()), alanlar


def motor(*argumanlar):
    return subprocess.run([sys.executable, "-m", "dal.arb", *map(str, argumanlar)],
                          cwd=KOK / "src", capture_output=True, encoding="utf-8", timeout=60)


@pytest.mark.parametrize("icerik", [
    b"\xff\xfe\x00", b"\x00", ("yaz " + "(" * 100000).encode(), ("yaz " + "1+" * 100000).encode(),
    ("x" + "[0]" * 100000 + " = 1").encode(), b"yaz 1\n" * 3 + b"}", b'yaz "{' + b"(" * 5000 + b'}"',
], ids=["utf8 değil", "boş bayt", "parantez", "toplam", "sıra", "süslü", "metin içi"])
def test_python_hata_dokumu_gorunmez(tmp_path, icerik):
    yol = tmp_path / "a.arb"
    yol.write_bytes(icerik)
    for secenek in ([], ["--ağaç"], ["--kelimeler"]):
        sonuc = motor(yol, *secenek)
        assert "Traceback" not in sonuc.stderr, sonuc.stderr
        assert sonuc.returncode in (0, 1)
        assert sonuc.returncode == 0 or sonuc.stderr.startswith("Hata")


def test_olmayan_dosya_ve_klasor(tmp_path):
    for yol in (tmp_path / "yok.arb", tmp_path):
        sonuc = motor(yol)
        assert sonuc.returncode == 1 and sonuc.stderr.startswith("Hata"), sonuc.stderr
        assert "Traceback" not in sonuc.stderr


@pytest.mark.parametrize("beklenmeyen", [ZeroDivisionError(), RecursionError(), MemoryError()])
def test_motor_ici_hata_da_dokum_gostermez(monkeypatch, capsys, tmp_path, beklenmeyen):
    def patla(kaynak):
        raise beklenmeyen

    monkeypatch.setattr(komut, "calistir", patla)
    monkeypatch.setattr(sys.stdout, "reconfigure", lambda **_: None, raising=False)
    monkeypatch.setattr(sys.stderr, "reconfigure", lambda **_: None, raising=False)
    (tmp_path / "a.arb").write_text("", encoding="utf-8")
    assert komut.ana([str(tmp_path / "a.arb")]) == 1
    cikti = capsys.readouterr().err
    assert cikti.startswith("Hata") and type(beklenmeyen).__name__ in cikti
    assert "Traceback" not in cikti
