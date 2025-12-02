#!/usr/bin/env python3
"""
Sroc_v2因子 - 平滑变化率KAMA版本
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Sroc_v2Factor(BaseFactor):
    """
    Sroc_v2因子 - 使用KAMA的平滑变化率

    原始公式:
    ema = KAMA(close, n)
    ref = ema.shift(2*n)
    Sroc_v2 = (ema - ref) / (ref + eps)

    注：由于KAMA计算复杂且需要大量历史数据，这里使用EMA作为简化替代

    实现说明:
    - 使用EMA计算价格的平滑值
    - 保存历史EMA用于计算变化率
    - 返回2*n周期的平滑变化率
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Sroc_v2因子"""
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'ema': None,
                'ema_history': deque(maxlen=2 * self.period + 1)
            }
            return None

        state = self._states[symbol]

        # 计算EMA (作为KAMA的简化替代)
        if state['ema'] is None:
            state['ema'] = close
        else:
            state['ema'] = self.alpha * close + (1 - self.alpha) * state['ema']

        state['ema_history'].append(state['ema'])

        if len(state['ema_history']) < 2 * self.period + 1:
            return None

        # 获取2*n周期前的EMA
        ref_ema = state['ema_history'][0]

        if abs(ref_ema) < 1e-10:
            return 0.0

        result = (state['ema'] - ref_ema) / (ref_ema + 1e-10)
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
