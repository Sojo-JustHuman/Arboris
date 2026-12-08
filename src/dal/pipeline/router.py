"""Tablo tabanlı yönlendirici (bölüm 7).

Aritmetikte işlem simgesi bölgeyi kesin belirler; bu yüzden kapı bir arama değil
tek bir sözlük okumasıdır. Belirsiz alanlarda (doğal dil) aynı arayüzü uygulayan
puanlayıcı bir yönlendirici k > 1 bölgeyi açık tutacak.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: interfaces
    Kullananlar: pipeline, pipeline.pipeline
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from dal.interfaces import Question


class TableRouter:
    def __init__(self, table: Mapping[str, str]) -> None:
        self.table = dict(table)

    def select(self, question: Question, k: int = 2) -> Sequence[str]:
        if question.region:
            return [question.region]
        region = self.table.get(question.op)
        return [region] if region else []
