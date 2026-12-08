"""Salt okunur görünüm: düşünen katmanın dallara bakışı (mimari ilke, 3 Aralık).

Dal dallarını görür ama iradesiyle değiştiremez. Düşünen katman (söz modeli, anlayıcı, icat
araması) depoya yalnızca bu görünümle erişir: dalları okuyabilir, benzerliklerine bakabilir, ama
dal yaratamaz, silemez, bağlayamaz ya da değiştiremez. Görünümün verdiği dallar kopyadır;
üzerlerinde yapılan bir değişiklik depoya geçmez.

Dalları yalnızca öğrenen katman yazar (öğrenici, icat makinesinin kayıt adımı, dal yaşam
döngüsü) ve yalnızca kanıtla: bir aday doğrulayıcıdan geçtiğinde.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.branch, core.store
    Kullananlar: invent.engine
"""

from __future__ import annotations

import copy
from collections.abc import Iterator
from typing import Any

from dal.core.branch import Branch, BranchKind
from dal.core.store import BranchStore, Tier


class SaltOkunur:
    """``BranchStore`` üzerinde yalnızca okuma işlemleri; dönen dallar kopyadır."""

    __slots__ = ("_depo",)

    def __init__(self, depo: BranchStore) -> None:
        self._depo = depo

    def __len__(self) -> int:
        return len(self._depo)

    def __contains__(self, bid: object) -> bool:
        return bid in self._depo

    def get(self, bid: str) -> Branch:
        return copy.deepcopy(self._depo.get(bid))

    def region(self, prefix: str, **kw: Any) -> Iterator[Branch]:
        for b in self._depo.region(prefix, **kw):
            yield copy.deepcopy(b)

    def of_kind(self, region: str, kind: BranchKind, *, include_cold: bool = False) -> list[Branch]:
        return [copy.deepcopy(b) for b in self._depo.of_kind(region, kind, include_cold=include_cold)]

    def fact(self, region: str, op: str, args: tuple[Any, ...] | list[Any]) -> Branch | None:
        b = self._depo.fact(region, op, args)
        return None if b is None else copy.deepcopy(b)

    def tier_of(self, bid: str) -> Tier:
        return self._depo.tier_of(bid)

    def is_suspect(self, bid: str) -> bool:
        return self._depo.is_suspect(bid)
