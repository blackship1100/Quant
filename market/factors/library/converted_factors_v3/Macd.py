#!/usr/bin/env python3
"""
Macd因子 - MACD类因子
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class MacdFactor(BaseFactor):
    """
    Macd因子 - 趋势类因子

    原理:
    

    实现说明:
    - 类型: MACD类因子
    - 计算方式: 双EMA或三EMA
    - ⚠️  需要验证: 请对照原始公式检查参数和计算逻辑
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.short_period = period
        self.long_period = 3 * period  # TODO: 根据原始公式调整
        self.signal_period = int(1.618 * period)  # TODO: 根据原始公式调整

        self.alpha_short = 2.0 / (self.short_period + 1)
        self.alpha_long = 2.0 / (self.long_period + 1)
        self.alpha_signal = 2.0 / (self.signal_period + 1)

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算

        ⚠️  警告: 此代码为自动生成的模板，需要人工验证！
        """
        current_price = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'ema_short': None,
                'ema_long': None,
                'dea': None,
                'count': 0
            }
            return None

        state = self._states[symbol]

        # 更新短期EMA
        if state['ema_short'] is None:
            state['ema_short'] = current_price
        else:
            state['ema_short'] = self.alpha_short * current_price + (1 - self.alpha_short) * state['ema_short']

        # 更新长期EMA
        if state['ema_long'] is None:
            state['ema_long'] = current_price
        else:
            state['ema_long'] = self.alpha_long * current_price + (1 - self.alpha_long) * state['ema_long']

        state['count'] += 1

        if state['count'] < self.long_period:
            return None

        # TODO: 根据原始公式调整计算逻辑
        dif = state['ema_short'] - state['ema_long']

        # 更新DEA
        if state['dea'] is None:
            state['dea'] = dif
        else:
            state['dea'] = self.alpha_signal * dif + (1 - self.alpha_signal) * state['dea']

        if state['count'] < self.long_period + self.signal_period:
            return None

        result = dif - state['dea']  # TODO: 根据原始公式调整
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
