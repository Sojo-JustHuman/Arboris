

def test_arborisin_yazdigi_her_dosya_bilinenler_listesinde() -> None:
    """Hafızanın yanına yeni bir dosya yazan kod eklenirse denetim onu "yabancı" saymamalı."""
    import re
    from pathlib import Path

    from dal.denetim import BILINEN

    kok = Path(__file__).resolve().parents[1] / "src" / "dal"
    adlar: set[str] = set()
    desen = re.compile(r"""(?:hafiza|hafıza)\)?\.parent\s*/\s*["']([\w.]+)["']""")
    for dosya in kok.rglob("*.py"):
        adlar |= set(desen.findall(dosya.read_text("utf-8")))
    assert adlar, "desen hiçbir şey bulmadı"
    assert adlar <= BILINEN, sorted(adlar - BILINEN)
