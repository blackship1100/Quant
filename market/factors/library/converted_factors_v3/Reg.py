#!/usr/bin/env python3
"""
Reg因子 - 线性回归偏离度
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class RegFactor(BaseFactor):
    """
    Reg因子 - 价格相对于线性回归值的偏离

    原始公式:
    reg_close = LINEARREG(close, timeperiod=n)
    Reg = close / reg_close - 1

    计算当前价格相对于线性回归预测值的偏离程度

    实现说明:
    - 使用滚动窗口计算线性回归预测值
    - 计算当前价格与预测值的偏离
    - 返回归一化的偏离度
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Reg因子"""
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['closes'].append(close)

        if len(state['closes']) < self.period:
            return None

        # 计算线性回归预测值
        n = len(state['closes'])
        closes_list = list(state['closes'])
        
        # x = 0, 1, 2, ..., n-1
        sum_x = n * (n - 1) / 2
        sum_xx = n * (n - 1) * (2 * n - 1) / 6
        sum_y = sum(closes_list)
        sum_xy = sum(i * y for i, y in enumerate(closes_list))
        
        # 计算斜率和截距
        denominator = n * sum_xx - sum_x * sum_x
        if abs(denominator) < 1e-10:
            return 0.0
            
        slope = (n * sum_xy - sum_x * sum_y) / denominator
        intercept = (sum_y - slope * sum_x) / n
        
        # 计算当前点（x = n-1）的线性回归预测值
        reg_close = slope * (n - 1) + intercept
        
        if abs(reg_close) < 1e-10:
            return 0.0
        
        result = close / reg_close - 1
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
