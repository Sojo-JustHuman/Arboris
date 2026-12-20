"""Yayın kopyası: yerel kalan bölümler çıkar, kişisel veri ve gizli anahtar yayını durdurur."""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path
from types import ModuleType

import pytest

KOK = Path(__file__).resolve().parents[1]
AC, KAPA = "# yalniz-yerel " + ">>>\n", "# <<< " + "yalniz-yerel\n"


@pytest.fixture(scope="module")
def y() -> ModuleType:
    s = importlib.util.spec_from_file_location("yayin", KOK / "tools" / "yayin.py")
    assert s is not None and s.loader is not None
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def _git(kok: Path, *a: str) -> str:
    return subprocess.run(["git", "-C", str(kok), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                          check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


@pytest.fixture
def proje(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for k in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{k}_NAME", "t")
        monkeypatch.setenv(f"GIT_{k}_EMAIL", "t@t")
    kok = tmp_path / "proje"
    for ad, metin in {"src/a.py": f"bir = 1\n{AC}gizli = 2\n{KAPA}uc = 3\n", "src/alet/b.py": "x = 1\n",
                      "README.md": "merhaba\n", "tools/yerel_kalanlar.txt":
                      "# not\ntools/yerel_kalanlar.txt\nsrc/alet/*\n!gizli\n"}.items():
        (kok / ad).parent.mkdir(parents=True, exist_ok=True)
        (kok / ad).write_text(metin, encoding="utf-8", newline="\n")
    _git(kok, "init", "-q")
    _git(kok, "add", "-A")
    _git(kok, "commit", "-qm", "yerel: alet eklendi")
    return kok


def test_isaretli_bolum_cikar_bozuk_isaret_durdurur(y: ModuleType) -> None:
    assert y.ayikla(f"a\n{AC}b\n{KAPA}c\n") == "a\nc\n"
    for bozuk in (f"a\n{AC}b\n", f"a\n{KAPA}b\n", f"{AC}{AC}{KAPA}"):
        with pytest.raises(y.YayinHatasi):
            y.ayikla(bozuk)


def test_kopyada_yerel_kalan_yok_proje_degismez(y: ModuleType, proje: Path, tmp_path: Path) -> None:
    hedef = tmp_path / "kopya"
    hedef.mkdir()
    assert y.hazirla(proje, hedef) == ["README.md", "src/a.py"]
    kayit = y.kaydet(proje, hedef, "dal-proje-v1.2")
    assert _git(proje, "ls-tree", "-r", "--name-only", kayit).split() == ["README.md", "src/a.py"]
    assert _git(proje, "show", f"{kayit}:src/a.py") == "bir = 1\nuc = 3"
    assert _git(proje, "log", "--format=%s", kayit) == "dal-proje-v1.2"  # yerel kayıtlar yok
    assert _git(proje, "log", "-1", "--format=%an %ae %cn %ce", kayit) == "Akif akif@yerel Akif akif@yerel"
    assert _git(proje, "status", "--porcelain") == "" and (proje / "src/alet/b.py").is_file()


@pytest.mark.parametrize("ad, metin", [
    ("hafiza.jsonl", "{}"), ("veri/degerlendirme/hafiza.jsonl", "{}"), ("docs/kullanici.json", "{}"),
    ("docs/konusmalar/1.json", "{}"), ("src/belgeler.sqlite", "x"), ("notlarim/a.txt", "x"),
    ("src/b.py", "a = 'ghp_" + "a" * 36 + "'"), ("docs/not.md", "gizli bölüm")])
def test_sorunlu_dosya_yayini_durdurur(y: ModuleType, proje: Path, tmp_path: Path, ad: str,
                                       metin: str) -> None:
    (proje / ad).parent.mkdir(parents=True, exist_ok=True)
    (proje / ad).write_text(metin, encoding="utf-8")
    with pytest.raises(y.YayinHatasi, match=Path(ad).name):
        y.hazirla(proje, tmp_path / "kopya")


def test_bu_projenin_yayin_kopyasi_temiz(y: ModuleType, tmp_path: Path) -> None:
    if subprocess.run(["git", "-C", str(KOK), "rev-parse"], capture_output=True).returncode != 0:
        pytest.skip("git deposu değil")
    giden = y.hazirla(KOK, tmp_path / "kopya")
    assert "src/dal/arayuz/sunucu.py" in giden and len(giden) > 200
