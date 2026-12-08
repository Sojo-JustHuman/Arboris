"""Dal yaşam döngüsü (tasarım belgesi, bölüm 9, 10, 13).

Durumlar kanıttan türetilir. Geçişlerde histerezis vardır: bir dalın kararlı
olması için gereken eşik, kararlılıktan düşmesi için gereken eşikten yüksektir.
Böylece tek bir şanssız deneme kanıtlanmış bir dalı düşürmez ve dallar iki
durum arasında gidip gelmez (SkillForge'daki bulgu).

Kullanıcının önerdiği kural korunur: ilk kötü sonuç nötrdür ("şüpheli"), kötü
sonuç tekrarlanır ve başarılardan fazla olursa dal yasaklanır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.evidence
    Kullananlar: dal (kök), arayuz.dallar, core.birikim, core.branch, core.store, dil.sohbet,
        internet.kavram, invent.engine, katki, kod.kesif, kod.kollu, learn.transfer, math.seeds,
        pipeline.discovery, pipeline.learner, pipeline.merger, pipeline.pipeline
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from dal.core.evidence import Evidence


class State(StrEnum):
    ADAY = "aday"  # üretildi, yeterli kanıt yok
    ETKIN = "etkin"  # kullanımda
    KARARLI = "kararli"  # güçlü kanıt; tek hata düşürmez
    YASAK = "yasak"  # kanıtla güvenilmez; silinmez, kullanılmaz
    SOYUTLANDI = "soyutlandi"  # bir kalıp tarafından kapsanıyor
    ARSIV = "arsiv"  # bölündü ya da yerine başkası geçti


#: Kanıtla değişmeyen, yalnızca açık işlemle girilen durumlar.
MANUAL_STATES = frozenset({State.SOYUTLANDI, State.ARSIV})
#: Çözüm hattında kullanılabilecek durumlar.
USABLE_STATES = frozenset({State.ETKIN, State.KARARLI})


@dataclass(frozen=True, slots=True)
class LifecycleConfig:
    """Eşikler. Varsayılanlar belgenin başlangıç değerleridir, bölgeye göre ayarlanabilir."""

    z: float = 1.96
    min_uses_promote: int = 3
    promote_lower: float = 0.40  # 3/3 başarı Wilson alt sınırı ≈ 0.44
    min_uses_stable: int = 16
    stable_lower: float = 0.80  # 16/16 başarı ≈ 0.81
    demote_lower: float = 0.70  # histerezis: kararlılıktan düşme eşiği daha düşük
    min_wrong_ban: int = 2
    min_uses_utility: int = 20  # net fayda kararı için en az kullanım

    def __post_init__(self) -> None:
        if not 0 <= self.demote_lower < self.stable_lower <= 1:
            raise ValueError("histerezis için 0 ≤ demote_lower < stable_lower ≤ 1 olmalı")
        if not 0 <= self.promote_lower <= self.stable_lower:
            raise ValueError("promote_lower, stable_lower'dan büyük olamaz")


DEFAULT_CONFIG = LifecycleConfig()


def _step(state: State, ev: Evidence, cfg: LifecycleConfig, symbolic: bool) -> State:
    if state in MANUAL_STATES:
        return state
    if ev.wrong >= cfg.min_wrong_ban and ev.wrong > ev.successes:
        return State.YASAK
    lower, _ = ev.interval(cfg.z)
    promotable = ev.n >= cfg.min_uses_promote and lower >= cfg.promote_lower
    if state in (State.ADAY, State.YASAK):
        return State.ETKIN if promotable else state
    if state is State.ETKIN:
        # Yalnızca vektör temsilli dallar kararlı olamaz (belge, bölüm 5).
        if symbolic and ev.n >= cfg.min_uses_stable and lower >= cfg.stable_lower:
            return State.KARARLI
        return State.ETKIN
    # KARARLI
    return State.ETKIN if lower < cfg.demote_lower else State.KARARLI


def next_state(
    state: State, ev: Evidence, cfg: LifecycleConfig = DEFAULT_CONFIG, *, symbolic: bool = True
) -> State:
    """Kanıta göre yeni durumu döndürür. Birden çok geçiş tek çağrıda uygulanır."""
    for _ in range(4):  # en uzun zincir: yasak → etkin → kararlı
        new = _step(state, ev, cfg, symbolic)
        if new is state:
            return state
        state = new
    return state


def label(state: State, ev: Evidence) -> str:
    """İnsan okuması için etiket: ilk kötü sonucu alan aday 'şüpheli' görünür."""
    if state is State.ADAY and ev.wrong == 1 and ev.successes == 0:
        return "şüpheli"
    return state.value


def should_cool(ev: Evidence, cfg: LifecycleConfig = DEFAULT_CONFIG) -> bool:
    """Fayda problemi önlemi: yeterince kullanılmış ve net faydası negatif dal sıcak katmandan iner."""
    return ev.uses >= cfg.min_uses_utility and ev.net_utility_ns < 0
