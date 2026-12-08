"""Anlama modelini eğitir ve ``.dalm`` dosyasına yazar.

    python -m dal.dil.model.egit --veri veri/anlama --cikti modeller/anlama.dalm --dakika 30

Ekran kartı varsa kendiliğinden kullanılır (``--cihaz cuda``). Süre sınırı (``--dakika``) dolunca ya
da ``--adim`` sayısına ulaşınca durur; geliştirme setinde en iyi olan ağırlıklar saklanır.

**Güven eşiği.** Eğitimden sonra geliştirme setinde her tahminin güveni ölçülür. Eşik, bu sette
*hiç yanlış bırakmayacak* en düşük değere ayarlanır: eşiğin altındaki tahminler "bilinmiyor" olur.
Böylece model, kural anlayıcının ilkesini (emin değilsen tahmin etme) ölçülmüş bir sayıyla taşır.
Elle yazılmış değerlendirme seti bu ayarlamada **kullanılmaz**.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.degerlendir, dil.model.ag, dil.model.anlayici, dil.model.dosya,
        dil.model.onisleme, dil.sema
    Kullananlar: —
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import math
import os
import random
import time
from pathlib import Path
from typing import Any

from dal.dil.degerlendir import oku
from dal.dil.model.onisleme import BOS, CIKTI_SOZLUK, EOS, PAD, Uyusmaz, dogrusal, girdi
from dal.dil.sema import kanonik

UNK = "<?>"

#: Anlamı değiştirmeyen dolgu sözcükleri (Türkçe karaktersiz biçimde, girdi metni gibi).
DOLGU = ("lutfen", "acaba", "peki", "simdi", "hadi", "bakalim", "bir", "tamam", "su", "hemen", "bana",
         "soyle", "yani", "sence", "hocam", "ya", "da", "bi", "sunu", "bir de")
_HARF = "abcdefghijklmnoprstuvyz"


def artir(metin: str, rng: random.Random) -> str:
    """Eğitim cümlesini anlamını değiştirmeden bozar: dolgu sözcüğü, yazım hatası, noktalama.

    Yer tutuculara (§1, §2…) ve onlara bitişik eklere dokunulmaz; sözcük silinmez (silinen sözcük
    "çıkar" olabilir ve etiket yanlış olur). Amaç, modelin kalıbın şeklini değil anlamını öğrenmesi.
    """
    words = metin.split()
    if rng.random() < 0.5:
        for _ in range(rng.randint(1, 2)):
            words.insert(rng.randint(0, len(words)), rng.choice(DOLGU))
    out = []
    for w in words:
        if "§" not in w and len(w) > 3 and rng.random() < 0.08:
            i = rng.randrange(1, len(w) - 1)
            op = rng.random()
            if op < 0.33:
                w = w[:i] + w[i + 1:]  # harf düşmesi
            elif op < 0.66:
                w = w[:i] + w[i] + w[i:]  # harf tekrarı
            else:
                w = w[:i] + rng.choice(_HARF) + w[i + 1:]  # harf değişmesi
        out.append(w)
    text = " ".join(out)
    r = rng.random()
    if r < 0.15:
        text = text.rstrip("?.!") + rng.choice(["?", "??", "!", "."])
    elif r < 0.25:
        text = text.rstrip("?.!")
    return text


def hazirla(rows: list[dict[str, Any]]) -> tuple[list[tuple[str, list[str], tuple[Any, ...], dict[str, Any]]], int]:
    out = []
    dropped = 0
    for r in rows:
        g = girdi(r["metin"])
        hedef = kanonik(r["hedef"])
        try:
            toks = dogrusal(hedef, g.sayilar)
        except Uyusmaz:
            dropped += 1
            continue
        out.append((g.metin, toks, g.sayilar, hedef))
    return out, dropped


def main(argv: list[str] | None = None) -> int:
    import torch

    from dal.dil.model.ag import AnlamaModeli, Ayar
    from dal.dil.model.anlayici import coz, kodla_girdi
    from dal.dil.model.dosya import yaz
    from dal.dil.model.onisleme import geri

    ap = argparse.ArgumentParser(prog="python -m dal.dil.model.egit")
    ap.add_argument("--veri", default="veri/anlama")
    ap.add_argument("--cikti", default="modeller/anlama.dalm")
    ap.add_argument("--dakika", type=float, default=30.0)
    ap.add_argument("--adim", type=int, default=0, help="en çok bu kadar adım (0: yalnızca süre sınırı)")
    ap.add_argument("--d", type=int, default=128)
    ap.add_argument("--kodlayici", type=int, default=3)
    ap.add_argument("--cozucu", type=int, default=2)
    ap.add_argument("--baslik", type=int, default=4)
    ap.add_argument("--yigin", type=int, default=64)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--tohum", type=int, default=0)
    ap.add_argument("--cihaz", default="auto")
    ap.add_argument("--olcum_aralik", type=int, default=400, help="kaç adımda bir geliştirme setinde ölçülsün")
    ap.add_argument("--artirma", type=float, default=0.0, help="cümlelerin bu oranı her turda bozulur (0: kapalı)")
    ap.add_argument("--birakma", type=float, default=0.1)
    ap.add_argument("--yumusatma", type=float, default=0.0, help="etiket yumuşatma (güveni bozar; varsayılan 0)")
    args = ap.parse_args(argv)

    random.seed(args.tohum)
    torch.manual_seed(args.tohum)
    torch.set_num_threads(os.cpu_count() or 1)
    dev_name = ("cuda" if torch.cuda.is_available() else "cpu") if args.cihaz == "auto" else args.cihaz
    device = torch.device(dev_name)

    veri = Path(args.veri)
    train, d1 = hazirla(oku(veri / "egitim.jsonl"))
    dev, d2 = hazirla(oku(veri / "gelistirme.jsonl"))
    print(f"eğitim {len(train)} (eşlenemeyen {d1}), geliştirme {len(dev)} (eşlenemeyen {d2}), cihaz {dev_name}")

    chars = sorted({ch for m, *_ in train for ch in m})
    girdi_sozluk = [PAD, UNK, *chars]
    harfler = {ch: i for i, ch in enumerate(girdi_sozluk)}
    simgeler = list(CIKTI_SOZLUK)
    sidx = {s: i for i, s in enumerate(simgeler)}
    ayar = Ayar(len(girdi_sozluk), len(simgeler), d=args.d, baslik=args.baslik, kodlayici=args.kodlayici,
                cozucu=args.cozucu, ileri=3 * args.d, birakma=args.birakma)
    model = AnlamaModeli(ayar).to(device)
    print(f"model: {model.parametre_sayisi():,} parametre".replace(",", "."))

    def batch(items: list[Any], aug: float = 0.0) -> tuple[Any, Any, Any, Any]:
        xs = [kodla_girdi(artir(m, rng) if aug and rng.random() < aug else m, harfler, ayar.max_girdi)
              for m, *_ in items]
        ys = [[sidx[BOS], *[sidx[t] for t in toks], sidx[EOS]][: ayar.max_cikti] for _, toks, *_ in items]
        x = torch.full((len(xs), max(map(len, xs))), harfler[PAD], dtype=torch.long)
        y = torch.full((len(ys), max(map(len, ys))), sidx[PAD], dtype=torch.long)
        for i, (a, b) in enumerate(zip(xs, ys, strict=True)):
            x[i, : len(a)] = torch.tensor(a)
            y[i, : len(b)] = torch.tensor(b)
        return x.to(device), (x == harfler[PAD]).to(device), y[:, :-1].to(device), y[:, 1:].to(device)

    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01, betas=(0.9, 0.98))
    # Etiket yumuşatma yok: güven (seçilen simgenin olasılığı) anlamlı kalsın; yumuşatma onu ~%95'te tavanlıyordu.
    loss_fn = torch.nn.CrossEntropyLoss(ignore_index=sidx[PAD], label_smoothing=args.yumusatma)
    rng = random.Random(args.tohum)
    dev_probe = rng.sample(dev, min(600, len(dev)))
    warm = 300
    budget = args.dakika * 60
    est_total = args.adim or 10_000

    def lr_at(step: int) -> float:
        if step < warm:
            return args.lr * (step + 1) / warm
        frac = min(1.0, (step - warm) / max(1, est_total - warm))
        return args.lr * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * frac)))

    def exact(items: list[Any]) -> float:
        model.eval()
        ok = 0
        for i in range(0, len(items), 128):
            chunk = items[i:i + 128]
            preds = coz(model, [m for m, *_ in chunk], [s for _, _, s, _ in chunk], harfler, simgeler)
            for (_, _toks, s, hedef), (p, _) in zip(chunk, preds, strict=True):
                with contextlib.suppress(Exception):  # ölçümde bozuk tahmin yanlış sayılır
                    ok += kanonik(geri(p, s)) == hedef if p else 0
        model.train()
        return ok / len(items)

    # benzer uzunlukları bir araya koy: dolgu az olsun
    order = sorted(range(len(train)), key=lambda i: len(train[i][0]))
    batches = [order[i:i + args.yigin] for i in range(0, len(order), args.yigin)]
    t0 = time.perf_counter()
    step = 0
    best: tuple[float, dict[str, Any] | None] = (-1.0, None)
    model.train()
    stop = False
    epoch = 0
    while not stop:
        epoch += 1
        rng.shuffle(batches)
        for b in batches:
            x, pad, yin, yout = batch([train[i] for i in b], args.artirma)
            for g in opt.param_groups:
                g["lr"] = lr_at(step)
            logits = model(x, pad, yin)
            loss = loss_fn(logits.reshape(-1, logits.shape[-1]), yout.reshape(-1))
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            step += 1
            elapsed = time.perf_counter() - t0
            if step == 1 and args.adim == 0:
                pass
            if step % args.olcum_aralik == 0:
                acc = exact(dev_probe)
                print(f"adım {step} (tur {epoch}) kayıp {loss.item():.4f} geliştirme doğruluğu %{acc * 100:.1f} "
                      f"[{elapsed / 60:.1f} dk]", flush=True)
                if acc > best[0]:
                    best = (acc, {k: v.detach().clone() for k, v in model.state_dict().items()})
            if (args.adim and step >= args.adim) or elapsed > budget:
                stop = True
                break
    acc = exact(dev_probe)
    if acc > best[0] or best[1] is None:
        best = (acc, {k: v.detach().clone() for k, v in model.state_dict().items()})
    model.load_state_dict(best[1])
    model.eval()
    print(f"en iyi geliştirme doğruluğu %{best[0] * 100:.1f}; {step} adım, {(time.perf_counter() - t0) / 60:.1f} dk")

    # ---------------- güven eşiği: geliştirme setinde hiç yanlış bırakmayan en düşük eşik
    calib = rng.sample(dev, min(4000, len(dev)))
    wrong_conf: list[float] = []
    right_conf: list[float] = []
    for i in range(0, len(calib), 128):
        chunk = calib[i:i + 128]
        preds = coz(model, [m for m, *_ in chunk], [s for _, _, s, _ in chunk], harfler, simgeler)
        for (_, _, s, hedef), (p, cf) in zip(chunk, preds, strict=True):
            try:
                got = kanonik(geri(p, s)) if p else {"niyet": "?"}
            except Exception:
                got = {"niyet": "?"}
            if got == hedef:
                right_conf.append(cf)
            elif got.get("niyet") != "bilinmiyor":
                wrong_conf.append(cf)
    esik = (max(wrong_conf) + 1e-6) if wrong_conf else 0.0
    kept = sum(1 for c in right_conf if c >= esik) / max(1, len(right_conf) + len(wrong_conf))
    print(f"güven eşiği {esik:.4f}: geliştirme setinde {len(wrong_conf)} yanlış tahmin eşiğin altında kalıyor; "
          f"doğruların korunan oranı %{kept * 100:.1f}")

    out = Path(args.cikti)
    out.parent.mkdir(parents=True, exist_ok=True)
    data_hash = hashlib.blake2b((veri / "egitim.jsonl").read_bytes(), digest_size=8).hexdigest()
    meta = {"surum": 1, "ayar": ayar.sozluk(), "girdi_sozluk": girdi_sozluk, "cikti_sozluk": simgeler,
            "esik": esik, "egitim": {"adim": step, "ornek": len(train), "gelistirme_dogrulugu": best[0],
                                    "artirma": args.artirma, "birakma": args.birakma,
                                    "veri_ozeti": data_hash, "tohum": args.tohum, "cihaz": dev_name,
                                    "zaman": time.strftime("%Y-%m-%dT%H:%M:%S")}}
    tensors = []
    for k, v in model.state_dict().items():
        t = v.detach().to("cpu", torch.float32).contiguous()
        tensors.append((k, list(t.shape), t.numpy().astype("<f4").tobytes()))
    yaz(out, meta, tensors)
    print(f"yazıldı: {out} ({out.stat().st_size / 1e6:.1f} MB)")
    print(json.dumps(meta["egitim"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
