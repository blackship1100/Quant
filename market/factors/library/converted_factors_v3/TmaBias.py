#!/usr/bin/env python3
"""
TmaBias因子 - 简单均线类因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class TmaBiasFactor(BaseFactor):
    """
    TmaBias因子

    原理:
    N=20
        CLOSE_MA=MA(CLOSE,N)
        TMA=MA(CLOSE_MA,N)
        TMA 均线与其他的均线类似，不同的是，像 EMA 这类的均线会赋予
        越靠近当天的价格越高的权重，而 TMA 则赋予考虑的时间段内时间
        靠中间的价格更高的权重。如果收盘价上穿/下穿 TMA 则产生买入/
        卖出信号。

    实现说明:
    - 类型: 简单均线类因子
    - 计算方式: 基于滚动窗口的统计
    - ⚠️  需要验证: 请对照原始公式检查计算逻辑
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算

        ⚠️  警告: 此代码为自动生成的模板，需要人工验证！
        """
        current_close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=self.period),
            }
            return None

        state = self._states[symbol]
        state['closes'].append(current_close)

        if len(state['closes']) < self.period:
            return None

        # TODO: 根据原始公式调整计算逻辑
        ma = sum(state['closes']) / len(state['closes'])

        if abs(ma) < 1e-8:
            return 0.0

        result = current_close / ma - 1.0
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
