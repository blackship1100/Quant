#!/usr/bin/env python3
"""
Osc因子 - 振荡指标

原始公式:
ma = close.rolling(2*n).mean()
OSC = close - ma
factor = OSC / OSC.rolling(n).mean()

特征:
- 反映收盘价与长期均线的偏离程度
- OSC相对于OSC均值的比率
- 振荡指标，衡量价格偏离
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class OscFactor(BaseFactor):
    """
    Osc因子 - 振荡指标

    计算逻辑:
    1. 计算2n期收盘价均线 ma
    2. 计算 OSC = close - ma
    3. 计算 OSC的n期均值
    4. factor = OSC / OSC_mean

    参数:
    - period: 滚动窗口周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Osc因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue_long': deque(maxlen=2 * self.period),
                'osc_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 更新队列
        state['close_queue_long'].append(close)

        # 需要足够的数据计算长期均线
        if len(state['close_queue_long']) < 2 * self.period:
            return None

        # 计算2n期均线
        ma = sum(state['close_queue_long']) / len(state['close_queue_long'])

        # 计算OSC
        osc = close - ma
        state['osc_queue'].append(osc)

        # 需要足够的OSC数据
        if len(state['osc_queue']) < self.period:
            return None

        # 计算OSC均值
        osc_mean = sum(state['osc_queue']) / len(state['osc_queue'])

        # 计算因子值
        result = osc / (osc_mean + self.eps)

        return result

    def __str__(self) -> str:
        return f"Osc({self.period})"
