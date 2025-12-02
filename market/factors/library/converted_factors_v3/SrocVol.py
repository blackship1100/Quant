#!/usr/bin/env python3
"""
SrocVol因子 - Smoothed Rate of Change for Volume (平滑成交量变化率)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class SrocVolFactor(BaseFactor):
    """
    SrocVol因子

    原始公式:
    EMAP = EMA(VOLUME, 2*N)
    SROCVOL = (EMAP - REF(EMAP, N)) / REF(EMAP, N)

    实现说明:
    对成交量计算EMA(周期2N)，然后计算N期前的变化率
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.ema_period = 2 * period
        self.alpha = 2.0 / (self.ema_period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        volume = market_data.volume

        if volume is None or volume <= 0:
            return None

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'ema': volume,
                'ema_history': deque(maxlen=self.period)
            }
            return None

        state = self._states[symbol]

        # 更新EMA (周期为2N)
        ema = self.alpha * volume + (1 - self.alpha) * state['ema']
        state['ema'] = ema

        # 添加到历史记录
        state['ema_history'].append(ema)

        if len(state['ema_history']) < self.period:
            return None

        # 获取N前的EMA
        ref_ema = state['ema_history'][0]

        if ref_ema == 0:
            return None

        # 计算变化率
        sroc_vol = (ema - ref_ema) / ref_ema

        return sroc_vol

    def reset(self):
        """重置状态"""
        self._states.clear()
