from __future__ import annotations

import atexit
import os
import shutil
import tempfile
from pathlib import Path

import pytest

# Testler her bilgisayarda aynı sonucu versin: geliştiricinin ~/.dal klasörü ne okunur ne yazılır; her
# koşu, Arboris'i yeni kurmuş birininki gibi boş bir kullanıcı klasöründe başlar. ``Path.home()`` modüller
# yüklenirken okunduğu için bu, dal içe aktarılmadan önce yapılır.
GERCEK_EV = Path.home()
for _ad, _klasor in (("CARGO_HOME", ".cargo"), ("RUSTUP_HOME", ".rustup")):  # Rust derleyicisi bulunsun
    if (GERCEK_EV / _klasor).is_dir():
        os.environ.setdefault(_ad, str(GERCEK_EV / _klasor))
TEST_EVI = Path(tempfile.mkdtemp(prefix="arboris-test-evi-"))
os.environ["HOME"] = os.environ["USERPROFILE"] = str(TEST_EVI)
atexit.register(shutil.rmtree, TEST_EVI, ignore_errors=True)


@pytest.fixture(scope="session")
def kurulu_atlas() -> Path:
    """Arboris ilk açılışta Python'un hazır yapılarını dener (atlas); bu sınavlar onun bitmiş hâlini ister."""
    from dal.kod import acikla
    from dal.kod.atlas import kaydet

    a = acikla.atlas()
    if not acikla.ATLAS_YOLU.exists():
        kaydet(a, acikla.ATLAS_YOLU)
    return acikla.ATLAS_YOLU


@pytest.fixture(autouse=True)
def _anlama_kurulumu_yalitilmis(tmp_path_factory: pytest.TempPathFactory,
                                monkeypatch: pytest.MonkeyPatch) -> Path:
    """Testler bilgisayarda kurulu anlama modellerini (~/.dal/anlama) asla görmesin."""
    k = tmp_path_factory.mktemp("anlama")
    monkeypatch.setenv("DAL_ANLAMA", str(k))
    # model ve derlem yerleri de: testler gerçek klasörlere (Windows'ta D:/dal) deneme dosyası yazmasın
    monkeypatch.setattr("dal.ayarlar.varsayilan_depolama",
                        lambda: {a: str(TEST_EVI / "depo" / a) for a in ("veri", "hizli", "modeller")})
    monkeypatch.setenv("DAL_SOZ", str(tmp_path_factory.mktemp("soz")))
    return k
