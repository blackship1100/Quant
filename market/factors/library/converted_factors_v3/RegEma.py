#!/usr/bin/env python3
"""
RegEma因子 - Regression EMA (线性回归平滑移动平均)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class RegEmaFactor(BaseFactor):
    """
    RegEma因子

    原始公式:
    ema = EMA(close, n)
    reg_close = LINEARREG(ema, n)
    RegEma = close / reg_close - 1

    实现说明:
    先对收盘价计算EMA，然后对EMA进行线性回归，最后计算当前价格相对于回归值的偏离度
    使用滑动窗口实现线性回归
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
                'ema': close,
                'ema_history': deque(maxlen=self.period)
            }
            return None

        state = self._states[symbol]

        # 更新EMA
        ema = self.alpha * close + (1 - self.alpha) * state['ema']
        state['ema'] = ema

        # 添加到历史记录
        state['ema_history'].append(ema)

        if len(state['ema_history']) < self.period:
            return None

        # 计算线性回归
        n = len(state['ema_history'])
        sum_x = n * (n - 1) // 2
        sum_y = sum(state['ema_history'])
        sum_xy = sum(i * y for i, y in enumerate(state['ema_history']))
        sum_x2 = n * (n - 1) * (2 * n - 1) // 6

        denominator = n * sum_x2 - sum_x * sum_x
        if denominator == 0:
            return None

        # 线性回归: y = a + b*x
        b = (n * sum_xy - sum_x * sum_y) / denominator
        a = (sum_y - b * sum_x) / n

        # 预测当前值（最后一个点）
        reg_close = a + b * (n - 1)

        if reg_close <= 0:
            return None

        result = close / reg_close - 1

        return result

    def reset(self):
        """重置状态"""
        self._states.clear()
