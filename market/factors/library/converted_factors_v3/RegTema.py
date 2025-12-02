#!/usr/bin/env python3
"""
RegTema因子 - Regression TEMA (线性回归三重指数移动平均)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class RegTemaFactor(BaseFactor):
    """
    RegTema因子

    原始公式:
    ema = EMA(close, n)
    ema2 = EMA(ema, n)
    ema3 = EMA(ema2, n)
    tema = 3 * ema - 3 * ema2 + ema3
    reg_tema = LINEARREG(tema, n)
    RegTema = tema / reg_tema - 1

    实现说明:
    三重EMA平滑，然后线性回归
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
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
                'ema1': close,
                'ema2': close,
                'ema3': close,
                'tema_history': deque(maxlen=self.period)
            }
            return None

        state = self._states[symbol]

        # 计算三重EMA
        ema1 = self.alpha * close + (1 - self.alpha) * state['ema1']
        ema2 = self.alpha * ema1 + (1 - self.alpha) * state['ema2']
        ema3 = self.alpha * ema2 + (1 - self.alpha) * state['ema3']

        # 计算TEMA
        tema = 3 * ema1 - 3 * ema2 + ema3

        state['ema1'] = ema1
        state['ema2'] = ema2
        state['ema3'] = ema3

        # 添加到历史记录
        state['tema_history'].append(tema)

        if len(state['tema_history']) < self.period:
            return None

        # 计算线性回归
        n = len(state['tema_history'])
        sum_x = n * (n - 1) // 2
        sum_y = sum(state['tema_history'])
        sum_xy = sum(i * y for i, y in enumerate(state['tema_history']))
        sum_x2 = n * (n - 1) * (2 * n - 1) // 6

        denominator = n * sum_x2 - sum_x * sum_x
        if denominator == 0:
            return None

        b = (n * sum_xy - sum_x * sum_y) / denominator
        a = (sum_y - b * sum_x) / n

        reg_tema = a + b * (n - 1)

        if reg_tema == 0:
            return None

        result = tema / reg_tema - 1

        return result

    def reset(self):
        """重置状态"""
        self._states.clear()
