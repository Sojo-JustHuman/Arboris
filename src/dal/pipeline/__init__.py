"""Çözüm hattı (tasarım belgesi, bölüm 8): yönlendirici, birleştirici, öğrenici ve 7 adım.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: pipeline.discovery, pipeline.learner, pipeline.merger, pipeline.pipeline,
        pipeline.router
    Kullananlar: dil.sohbet, dunya
"""

from dal.pipeline.discovery import DiscoveryReport, discover, plan_branch
from dal.pipeline.learner import EvidenceLearner
from dal.pipeline.merger import LinearMerger, merge_rule
from dal.pipeline.pipeline import ExpressionAnswer, Pipeline, PipelineConfig
from dal.pipeline.router import TableRouter

__all__ = [
    "DiscoveryReport",
    "EvidenceLearner",
    "ExpressionAnswer",
    "LinearMerger",
    "Pipeline",
    "PipelineConfig",
    "TableRouter",
    "discover",
    "merge_rule",
    "plan_branch",
]
