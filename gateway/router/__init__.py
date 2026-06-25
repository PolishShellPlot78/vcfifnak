"""Router 层：系统大脑。负责选 Provider、查缓存、容错切换、并发与聚合。"""

from gateway.router.aggregator import AnswerAggregator
from gateway.router.concurrency import ExecutionMode, run_many
from gateway.router.router import Router

__all__ = ["Router", "AnswerAggregator", "ExecutionMode", "run_many"]
