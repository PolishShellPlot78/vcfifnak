"""结果聚合器：把多个模型的回答融合成交给客户端的最终结果。

省词元原则：默认用便宜模型把多份长回答压缩成一段短结论（summarize 模式），
避免把多份全文原样塞回编程平台 AI 的上下文。
"""

from __future__ import annotations

from gateway.config.schema import AggregatorConfig
from gateway.logging_utils import get_logger
from gateway.models import ChatRequest, ChatResponse
from gateway.providers.base import BaseProvider

logger = get_logger("router.aggregator")

_SUMMARY_SYSTEM = (
    "你是一个答案融合助手。下面是多个 AI 对同一问题的回答。"
    "请综合它们，输出一个简洁、准确、无重复的最终答案；"
    "若有分歧请指出关键差异。只输出最终答案，不要复述各模型原文。"
)


class AnswerAggregator:
    def __init__(
        self,
        config: AggregatorConfig,
        summarizer: BaseProvider | None = None,
    ) -> None:
        self._config = config
        self._summarizer = summarizer

    async def aggregate(
        self, prompt: str, responses: list[ChatResponse]
    ) -> str:
        """融合多份回答。无可用回答时返回提示语。"""
        valid = [r for r in responses if r.text.strip()]
        if not valid:
            return "（没有任何模型返回有效结果）"
        if len(valid) == 1:
            return valid[0].text

        if self._config.mode == "summarize" and self._summarizer is not None:
            try:
                return await self._summarize(prompt, valid)
            except Exception as exc:  # noqa: BLE001 —— 融合失败则退化为拼接
                logger.warning("融合总结失败，退化为拼接：%s", exc)

        return self._concat(valid)

    @staticmethod
    def _concat(responses: list[ChatResponse]) -> str:
        parts = [f"【{r.provider}】\n{r.text}" for r in responses]
        return "\n\n".join(parts)

    async def _summarize(
        self, prompt: str, responses: list[ChatResponse]
    ) -> str:
        assert self._summarizer is not None
        body = "\n\n".join(f"【{r.provider} 的回答】\n{r.text}" for r in responses)
        user = f"原始问题：\n{prompt}\n\n各模型回答：\n{body}"
        req = ChatRequest.from_prompt(user, system=_SUMMARY_SYSTEM, temperature=0.3)
        result = await self._summarizer.ask(req)
        return result.text
