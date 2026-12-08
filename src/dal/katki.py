"""Katkı paketleri: kullanıcılar Arboris'e öğrettiklerini isterlerse geliştiriciyle paylaşır.

**Gönderen tarafı.** Kullanıcı neyi paylaşacağını tek tek seçer: öğrettiği dallar, anlama düzeltmeleri
("anladıklarım" listesinde düzelttikleri), anlama sınavı işaretleri. Konuşmalar, belgeler ve hafızanın
geri kalanı pakete **hiç girmez**. Paket düz bir JSON metnidir (``arboris-katki-….txt``; GitHub'a ek
olarak yüklenebilsin diye .txt); içinde ne varsa kullanıcı göndermeden önce görür. Bir onay cümlesi ve
lisans (CC0: kamu malı, şartsız) taşır: "bunları ben öğrettim/yazdım, başka bir yapay zekânın ürettiği
metin değil".

**Alan tarafı.** Paket yalnızca **veri** olarak okunur; içindeki hiçbir şey çalıştırılmaz. Biçimi, boyutu
ve her alanı denetlenir; uymayan paket bütünüyle reddedilir. Gelen dallar ana hafızaya karışmaz:
``katki/<paket>`` bölgesine, "paketten geldi" kökeniyle ve *aday* olarak girer. Doğrulanabilenler
(dört işlem, üs) Arboris'in kendi hesabıyla yeniden sınanır ve sonuç dalın üstüne yazılır; yanlış
çıkanlar *yasak* işaretlenir. Anlama verileri ``~/.dal/anlama/katkilar/<paket>.json`` dosyasına yazılır
(anlama modelinin eğitim verisi olabilir). Bir paketin tamamı tek işlemle geri alınabilir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: arayuz.dallar, core.branch, core.lifecycle, core.store, internet.pybelge,
        math.verifier
    Kullananlar: arayuz.sunucu
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import time
from pathlib import Path
from typing import Any

from dal.core.branch import Branch, BranchKind, Provenance
from dal.core.lifecycle import State
from dal.core.store import BranchStore

TUR = "arboris-katki"
SURUM = 1
LISANS = "CC0-1.0"
ONAY = (
    "Bu paketteki bilgileri ben öğrettim ya da yazdım; başka bir yapay zekânın ürettiği metin içermez. "
    "Bunları CC0 1.0 ile kamu malı olarak, hiçbir şart koymadan paylaşıyorum."
)
PAYLASILAN_KOKEN = {Provenance.KULLANICI, Provenance.SOYUTLANDI, Provenance.KESFEDILDI}
EN_BUYUK = 5 * 1024 * 1024
EN_COK_OGE = 5000
EN_UZUN_METIN = 5000
BOLGE = "katki"
BOLGE_ON = BOLGE + "/"


class KatkiHatasi(ValueError):
    """Paket reddedildi; mesaj kullanıcıya olduğu gibi gösterilir."""


# --------------------------------------------------------------------------- gönderen tarafı
def _oku_jsonl(yol: Path) -> list[dict[str, Any]]:
    if not yol.exists():
        return []
    out = []
    for s in yol.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(s))
        except json.JSONDecodeError:
            continue
    return out


def adaylar(
    store: BranchStore, anlama_klasoru: Path | None, dil: str = "tr", web: list[dict[str, Any]] | None = None
) -> dict[str, list[dict[str, Any]]]:
    """Paylaşılabilecek her şey, kullanıcıya gösterilecek kısa metinleriyle. Hiçbiri seçili gelmez."""
    from dal.arayuz.dallar import anlam

    dallar = []
    for bid in store.ids():
        b = store.get(bid)
        if b.provenance in PAYLASILAN_KOKEN and b.state is not State.ARSIV and not b.region.startswith(BOLGE):
            dallar.append({"id": b.id, "metin": anlam(store, b, dil)["baslik"], "tur": str(b.kind)})
    duzeltmeler, sinav = [], []
    if anlama_klasoru is not None:
        for i, k in enumerate(_oku_jsonl(anlama_klasoru / "istekler.jsonl")):
            if k.get("duzeltmeler"):
                duzeltmeler.append(
                    {
                        "id": f"istek-{i}",
                        "metin": str(k.get("metin", ""))[:300],
                        "ayrinti": f"{len(k['duzeltmeler'])} "
                        + ("corrections" if dil == "en" else "düzeltme"),
                    }
                )
        yol = anlama_klasoru / "sinav.json"
        if yol.exists():
            for s in json.loads(yol.read_text(encoding="utf-8")).get("sorular", []):
                if s.get("etiket"):
                    e = s["etiket"]
                    sinav.append(
                        {
                            "id": f"sinav-{s['id']}",
                            "metin": str(s["metin"])[:300],
                            "ayrinti": (
                                ("understands correctly" if e.get("dogru") else "misunderstands")
                                + (f"; what you meant: {e['kastettigim']}" if e.get("kastettigim") else "")
                            )
                            if dil == "en"
                            else ("doğru" if e.get("dogru") else "yanlış")
                            + " anlıyor"
                            + (f"; ne demek istedin: {e['kastettigim']}" if e.get("kastettigim") else ""),
                        }
                    )
    internet = [
        {
            "id": w["id"],
            "metin": w["imza"],
            "ayrinti": (
                f"{w['tutan']} examples run and matched"
                if dil == "en"
                else f"{w['tutan']} örnek çalıştırıldı, tuttu"
            ),
        }
        for w in web or []
    ]
    return {"dallar": dallar, "duzeltmeler": duzeltmeler, "sinav": sinav, "internet": internet}


def paket_olustur(
    store: BranchStore,
    anlama_klasoru: Path | None,
    secilen: list[str],
    *,
    onay: bool,
    takma_ad: str = "",
    web: list[dict[str, Any]] | None = None,
) -> tuple[str, str]:
    """(dosya adı, içerik). Yalnızca ``secilen`` kimlikler girer; onay verilmeden paket oluşmaz."""
    if not onay:
        raise KatkiHatasi("Paylaşmadan önce onay kutusunu işaretlemelisin.")
    secim = set(secilen)
    dallar = []
    for bid in store.ids():
        if bid in secim:
            b = store.get(bid)
            if b.provenance in PAYLASILAN_KOKEN:
                dallar.append(
                    {
                        "kind": b.kind.value,
                        "region": b.region,
                        "knowledge": b.knowledge,
                        "koken": b.provenance.value,
                    }
                )
    duzeltmeler, sinav = [], []
    if anlama_klasoru is not None:
        for i, k in enumerate(_oku_jsonl(anlama_klasoru / "istekler.jsonl")):
            if f"istek-{i}" in secim:
                duzeltmeler.append({a: k.get(a) for a in ("metin", "ilk", "son", "duzeltmeler", "sonuc")})
        yol = anlama_klasoru / "sinav.json"
        if yol.exists():
            for s in json.loads(yol.read_text(encoding="utf-8")).get("sorular", []):
                if f"sinav-{s['id']}" in secim and s.get("etiket"):
                    e = s["etiket"]
                    sinav.append(
                        {
                            "metin": s["metin"],
                            "anlama": e.get("anlama"),
                            "dogru": bool(e.get("dogru")),
                            "kastettigim": e.get("kastettigim", ""),
                        }
                    )
    # internetten sınanarak öğrenilenler: alıcı örnekleri kendi kum havuzunda yeniden çalıştırır
    internet = [
        {a: w[a] for a in ("ad", "imza", "adres", "lisans")} | {"ornekler": w["ornekler"][:5]}
        for w in web or []
        if w["id"] in secim
    ]
    if not (dallar or duzeltmeler or sinav or internet):
        raise KatkiHatasi("Hiçbir şey seçmedin.")
    govde: dict[str, Any] = {"dallar": dallar, "anlama_duzeltmeleri": duzeltmeler, "sinav": sinav}
    if internet:  # eski paketlerin özeti değişmesin diye yalnızca varsa
        govde["internet"] = internet
    ozet = hashlib.sha256(json.dumps(govde, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    paket = {
        "tur": TUR,
        "surum": SURUM,
        "olusturma": time.strftime("%Y-%m-%d"),
        "lisans": LISANS,
        "onay": ONAY,
        "gonderen": takma_ad.strip()[:60],
        "ozet": ozet,
        "sayilar": {"dal": len(dallar), "duzeltme": len(duzeltmeler), "sinav": len(sinav)}
        | ({"internet": len(internet)} if internet else {}),
        **govde,
    }
    ad = f"arboris-katki-{time.strftime('%Y%m%d')}-{ozet[:6]}.txt"
    return ad, json.dumps(paket, ensure_ascii=False, indent=1)


# --------------------------------------------------------------------------- alan tarafı
def _duz_mu(v: Any, derinlik: int = 0) -> bool:
    """Yalnızca JSON'un basit türleri, sınırlı derinlik ve uzunluk."""
    if derinlik > 6:
        return False
    if v is None or isinstance(v, bool | int):
        return True
    if isinstance(v, float):
        return math.isfinite(v)
    if isinstance(v, str):
        return len(v) <= EN_UZUN_METIN
    if isinstance(v, list):
        return len(v) <= 200 and all(_duz_mu(x, derinlik + 1) for x in v)
    if isinstance(v, dict):
        return len(v) <= 100 and all(
            isinstance(k, str) and len(k) <= 100 and _duz_mu(x, derinlik + 1) for k, x in v.items()
        )
    return False


def paket_oku(veri: bytes) -> dict[str, Any]:
    """Paketi denetleyerek okur; en küçük uyumsuzlukta bütün paket reddedilir."""
    if len(veri) > EN_BUYUK:
        raise KatkiHatasi("Paket çok büyük (en çok 5 MB).")
    try:
        p = json.loads(veri.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise KatkiHatasi("Bu bir Arboris katkı paketi değil (JSON okunamadı).") from e
    if not isinstance(p, dict) or p.get("tur") != TUR:
        raise KatkiHatasi("Bu bir Arboris katkı paketi değil.")
    if p.get("surum") != SURUM:
        raise KatkiHatasi(f"Paket sürümü ({p.get('surum')}) bu Arboris'le uyumlu değil.")
    if p.get("lisans") != LISANS or p.get("onay") != ONAY:
        raise KatkiHatasi("Paketin lisansı ya da onay cümlesi eksik; açık izin olmadan katkı alınmaz.")
    for alan in ("dallar", "anlama_duzeltmeleri", "sinav", "internet"):
        v = p.get(alan, [])
        if not isinstance(v, list) or len(v) > EN_COK_OGE or not _duz_mu(v):
            raise KatkiHatasi(f"Paketin “{alan}” bölümü bozuk ya da çok büyük.")
    gecerli_tur = {k.value for k in BranchKind}
    for d in p.get("dallar", []):
        if (
            not isinstance(d, dict)
            or d.get("kind") not in gecerli_tur
            or not isinstance(d.get("knowledge"), dict)
        ):
            raise KatkiHatasi("Pakette tanınmayan bir dal var.")
    for w in p.get("internet", []):
        if (
            not isinstance(w, dict)
            or not all(isinstance(w.get(a), str) for a in ("ad", "imza", "adres"))
            or not isinstance(w.get("ornekler"), list)
        ):
            raise KatkiHatasi("Pakette tanınmayan bir internet bilgisi var.")
    govde = {a: p.get(a, []) for a in ("dallar", "anlama_duzeltmeleri", "sinav")}
    if "internet" in p:
        govde["internet"] = p["internet"]
    ozet = hashlib.sha256(json.dumps(govde, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    if ozet != p.get("ozet"):
        raise KatkiHatasi("Paketin içeriği oluşturulduktan sonra değiştirilmiş (özet tutmuyor).")
    return p


def _sina(knowledge: dict[str, Any]) -> str:
    """Bilinen işlemlerdeki olguyu Arboris'in kendi hesabıyla sınar: 'dogru', 'yanlis' ya da 'sinanamaz'."""
    from dal.math.verifier import compute

    op, args, sonuc = knowledge.get("op"), knowledge.get("args"), knowledge.get("result")
    if op not in ("+", "-", "*", "/", "^") or not isinstance(args, list) or len(args) != 2:
        return "sinanamaz"
    if not all(isinstance(x, int | float) and not isinstance(x, bool) for x in [*args, sonuc]):
        return "sinanamaz"
    assert isinstance(sonuc, int | float)
    r = compute(str(op), float(args[0]), float(args[1]))
    if r is None:
        return "yanlis"
    return "dogru" if math.isclose(r, float(sonuc), rel_tol=1e-9, abs_tol=1e-12) else "yanlis"


def _internet_sina(w: dict[str, Any]) -> Any:
    """Paketteki internet bilgisinin örneklerini alıcının kendi kum havuzunda yeniden çalıştırır."""
    from dal.internet.pybelge import Ornek, Tanim, sina

    bloklar = []
    for o in w.get("ornekler", [])[:5]:
        if (
            not isinstance(o, dict)
            or not isinstance(o.get("kod"), str)
            or not isinstance(o.get("gorulen"), str)
        ):
            continue
        satirlar = o["kod"].split("\n")
        girdi = "\n".join((">>> " if i == 0 else "... ") + s for i, s in enumerate(satirlar))
        bloklar.append(Ornek(f"{girdi}\n{o['gorulen']}\n", "", "", False))
    return sina(Tanim(str(w["ad"]), str(w["imza"]), str(w["adres"]), bloklar))


def ice_al(store: BranchStore, anlama_klasoru: Path, p: dict[str, Any], web: Any = None) -> dict[str, Any]:
    pid = str(p["ozet"])[:12]
    bolge = f"{BOLGE_ON}k{pid}"  # bölge adının her parçası harfle başlamalı
    sayi = {
        "dal": 0,
        "dogru": 0,
        "yanlis": 0,
        "sinanamaz": 0,
        "zaten": 0,
        "internet": 0,
        "internet_tutmayan": 0,
    }
    for w in p.get("internet", []) if web is not None else []:
        t = _internet_sina(w)
        if t.sinandi and web.ekle([t]):
            sayi["internet"] += 1
        else:
            sayi["internet_tutmayan"] += 1
    for d in p.get("dallar", []):
        kind = BranchKind(d["kind"])
        k = dict(d["knowledge"])
        try:
            alt = str(d.get("region", ""))[:80]
            alt = alt if re.fullmatch(r"[^\W\d_][\w-]*(?:/[^\W\d_][\w-]*)*", alt) else "genel"
            b = Branch.create(f"{bolge}/{alt}", kind, k, provenance=Provenance.PAKET)
        except Exception:  # biçimi dal kurallarına uymuyor: alınmaz
            sayi["sinanamaz"] += 1
            continue
        if b.id in store:
            sayi["zaten"] += 1
            continue
        b.extra["katki"] = pid
        b.extra["katki_koken"] = str(d.get("koken", ""))[:30]
        sonuc = _sina(k) if kind is BranchKind.OLGU else "sinanamaz"
        b.extra["katki_sinama"] = sonuc
        store.put(b)
        if sonuc == "yanlis":
            store.set_state(b.id, State.YASAK)
        sayi["dal"] += 1
        sayi[sonuc] += 1
    klasor = anlama_klasoru / "katkilar"
    klasor.mkdir(parents=True, exist_ok=True)
    kayit = {
        "id": pid,
        "alindi": time.time(),
        "olusturma": p.get("olusturma"),
        "gonderen": p.get("gonderen", ""),
        "lisans": p["lisans"],
        "sayilar": sayi,
        "anlama_duzeltmeleri": p.get("anlama_duzeltmeleri", []),
        "sinav": p.get("sinav", []),
    }
    (klasor / f"{pid}.json").write_text(json.dumps(kayit, ensure_ascii=False, indent=1), encoding="utf-8")
    return {
        "id": pid,
        "gonderen": kayit["gonderen"],
        **sayi,
        "duzeltme": len(kayit["anlama_duzeltmeleri"]),
        "sinav": len(kayit["sinav"]),
    }


def katkilar(anlama_klasoru: Path) -> list[dict[str, Any]]:
    klasor = anlama_klasoru / "katkilar"
    out = []
    for f in sorted(klasor.glob("*.json")) if klasor.exists() else []:
        k = json.loads(f.read_text(encoding="utf-8"))
        out.append(
            {
                "id": k["id"],
                "gonderen": k.get("gonderen", ""),
                "olusturma": k.get("olusturma"),
                "alindi": k.get("alindi"),
                "sayilar": k.get("sayilar", {}),
                "duzeltme": len(k.get("anlama_duzeltmeleri", [])),
                "sinav": len(k.get("sinav", [])),
            }
        )
    return sorted(out, key=lambda x: -(x["alindi"] or 0))


def geri_al(store: BranchStore, anlama_klasoru: Path, pid: str) -> dict[str, Any]:
    """Bir paketin bütün dallarını arşive kaldırır ve anlama verisini siler."""
    n = 0
    for bid in store.ids():
        b = store.get(bid)
        if b.extra.get("katki") == pid and b.state is not State.ARSIV:
            store.set_state(bid, State.ARSIV)
            n += 1
    f = anlama_klasoru / "katkilar" / f"{pid}.json"
    var = f.exists()
    f.unlink(missing_ok=True)
    return {"geri_alindi": var or n > 0, "dal": n}
