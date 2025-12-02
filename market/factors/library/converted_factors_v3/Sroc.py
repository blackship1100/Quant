#!/usr/bin/env python3
"""
Sroc因子 - Smoothed Rate of Change (平滑变化率)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class SrocFactor(BaseFactor):
    """
    Sroc因子

    原始公式:
    EMAP = EMA(CLOSE, N)
    SROC = (EMAP - REF(EMAP, M)) / REF(EMAP, M)
    
    其中 M = 2*N

    实现说明:
    先对收盘价计算EMA，然后计算EMA的变化率
    """

    def __init__(self, name: str, period: int = 13, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.ref_period = 2 * period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        close = market_data.close

        if close is None or close <= 0:
            return None

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'ema': close,
                'ema_history': deque(maxlen=self.ref_period)
            }
            return None

        state = self._states[symbol]

        # 更新EMA
        ema = self.alpha * close + (1 - self.alpha) * state['ema']
        state['ema'] = ema

        # 添加到历史记录
        state['ema_history'].append(ema)

        if len(state['ema_history']) < self.ref_period:
            return None

        # 获取2*N前的EMA
        ref_ema = state['ema_history'][0]

        if ref_ema == 0:
            return None

        # 计算变化率
        sroc = (ema - ref_ema) / ref_ema

        return sroc

    def reset(self):
        """重置状态"""
        self._states.clear()
