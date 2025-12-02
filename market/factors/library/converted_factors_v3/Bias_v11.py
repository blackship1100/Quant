#!/usr/bin/env python3
"""
Bias_v11因子 - 乖离率成交量加权版本
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Bias_v11Factor(BaseFactor):
    """
    Bias_v11因子 - 乖离率的成交量加权版本

    原始公式:
    ma = close.rolling(n, min_periods=1).mean()
    mtm = (close / ma - 1) * quote_volume / quote_volume.rolling(n, min_periods=1).mean()
    bias_v11 = mtm.ewm(n, adjust=False).mean()

    实现说明:
    - 计算价格乖离率
    - 使用相对成交量加权
    - 对加权后的乖离率进行EMA平滑
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Bias_v11因子"""
        close = market_data.close
        volume = market_data.volume  # 使用volume代替quote_volume

        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=self.period),
                'volumes': deque(maxlen=self.period),
                'mtm_ema': None
            }

        state = self._states[symbol]
        state['closes'].append(close)
        state['volumes'].append(volume)

        if len(state['closes']) < self.period:
            return None

        # 计算移动平均
        ma = sum(state['closes']) / len(state['closes'])
        avg_vol = sum(state['volumes']) / len(state['volumes'])

        if abs(ma) < 1e-10 or abs(avg_vol) < 1e-10:
            mtm = 0.0
        else:
            # 计算乖离率并用成交量加权
            bias = close / ma - 1
            vol_ratio = volume / avg_vol
            mtm = bias * vol_ratio

        # 计算mtm的EMA
        if state['mtm_ema'] is None:
            state['mtm_ema'] = mtm
        else:
            state['mtm_ema'] = self.alpha * mtm + (1 - self.alpha) * state['mtm_ema']

        return float(state['mtm_ema'])

    def reset(self):
        """重置状态"""
        self._states.clear()
