#!/usr/bin/env python3
"""Nvi因子 - Negative Volume Index负成交量指标"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class NviFactor(BaseFactor):
    """
    Nvi因子 - 负成交量指标

    原理：
    NVI_INC = IF(VOLUME < VOLUME[1], 1 + (CLOSE - CLOSE[1]) / CLOSE, 1)
    NVI_INC[0] = 100
    NVI = CUM_PROD(NVI_INC)
    NVI_MA = MA(NVI, N)
    Signal = NVI - NVI_MA

    识别价涨量缩的市场（大户主导）
    """

    def __init__(self, name: str, period: int = 144, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close
        volume = market_data.volume

        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': close,
                'prev_volume': volume,
                'nvi': 100.0,
                'nvi_window': deque(maxlen=self.period),
                'signal_window': deque(maxlen=self.period)
            }
            return None

        state = self._states[symbol]

        # 计算NVI_INC
        if volume < state['prev_volume']:
            nvi_inc = 1.0 + (close - state['prev_close']) / (close + 1e-9)
        else:
            nvi_inc = 1.0

        # NVI累积乘积
        nvi = state['nvi'] * nvi_inc
        state['nvi'] = nvi
        state['nvi_window'].append(nvi)

        state['prev_close'] = close
        state['prev_volume'] = volume

        if len(state['nvi_window']) < self.period:
            return None

        # NVI_MA
        nvi_ma = sum(state['nvi_window']) / len(state['nvi_window'])

        # Signal = NVI - NVI_MA
        signal = nvi - nvi_ma
        state['signal_window'].append(signal)

        if len(state['signal_window']) < self.period:
            return None

        # 归一化
        min_val = min(state['signal_window'])
        max_val = max(state['signal_window'])

        if max_val - min_val < 1e-9:
            return 0.5

        return (signal - min_val) / (max_val - min_val + 1e-9)

    def reset(self):
        self._states.clear()
