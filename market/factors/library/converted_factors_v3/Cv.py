#!/usr/bin/env python3
"""
Cv因子 - 波动率变化率
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class CvFactor(BaseFactor):
    """
    Cv因子 - 价格波动变化率指标

    原始公式:
    N=10
    H_L_EMA = EMA(HIGH-LOW, N)
    CV = (H_L_EMA - REF(H_L_EMA, N)) / REF(H_L_EMA, N) * 100

    CV 指标用来衡量股价的波动，反映一段时间内最高价与最低价之差
    （价格变化幅度）的变化率。如果 CV 的绝对值下穿 30，买入；
    如果 CV 的绝对值上穿 70，卖出。

    实现说明:
    - 使用EMA计算HIGH-LOW的平滑值
    - 使用deque保存历史EMA值
    - 计算EMA的n周期变化率
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Cv因子"""
        high = market_data.high
        low = market_data.low

        if symbol not in self._states:
            self._states[symbol] = {
                'ema_hl': None,
                'ema_history': deque(maxlen=self.period + 1)
            }
            return None

        state = self._states[symbol]
        hl = high - low

        # 计算EMA(HIGH-LOW, N)
        if state['ema_hl'] is None:
            state['ema_hl'] = hl
        else:
            state['ema_hl'] = self.alpha * hl + (1 - self.alpha) * state['ema_hl']

        state['ema_history'].append(state['ema_hl'])

        if len(state['ema_history']) < self.period + 1:
            return None

        old_ema = state['ema_history'][0]
        if abs(old_ema) < 1e-10:
            return 0.0

        result = (state['ema_hl'] - old_ema) / (old_ema + 1e-10) * 100
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
