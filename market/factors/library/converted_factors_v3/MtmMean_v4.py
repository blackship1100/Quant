#!/usr/bin/env python3
"""
MtmMean_v4因子 - 动量均值线性回归
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MtmMean_v4Factor(BaseFactor):
    """
    MtmMean_v4因子 - 动量的线性回归值

    原始公式:
    mtm = close / close.shift(n) - 1
    MtmMean_v4 = LINEARREG(mtm, timeperiod=n)

    计算动量指标的线性回归趋势值

    实现说明:
    - 计算n周期动量指标
    - 对动量指标进行线性回归
    - 返回当前的线性回归预测值
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算MtmMean_v4因子"""
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=2 * self.period),
                'mtm_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['closes'].append(close)

        # 需要至少n+1个收盘价才能计算mtm
        if len(state['closes']) < self.period + 1:
            return None

        # 计算mtm
        closes_list = list(state['closes'])
        old_close = closes_list[-(self.period + 1)]
        
        if abs(old_close) < 1e-10:
            mtm = 0.0
        else:
            mtm = close / old_close - 1
        
        state['mtm_queue'].append(mtm)

        if len(state['mtm_queue']) < self.period:
            return None

        # 对mtm进行线性回归
        n = len(state['mtm_queue'])
        mtm_list = list(state['mtm_queue'])
        
        # x = 0, 1, 2, ..., n-1
        sum_x = n * (n - 1) / 2
        sum_xx = n * (n - 1) * (2 * n - 1) / 6
        sum_y = sum(mtm_list)
        sum_xy = sum(i * y for i, y in enumerate(mtm_list))
        
        # 计算斜率和截距
        denominator = n * sum_xx - sum_x * sum_x
        if abs(denominator) < 1e-10:
            return float(sum_y / n)  # 返回平均值
            
        slope = (n * sum_xy - sum_x * sum_y) / denominator
        intercept = (sum_y - slope * sum_x) / n
        
        # 计算当前点（x = n-1）的线性回归预测值
        result = slope * (n - 1) + intercept
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
