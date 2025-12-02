#!/usr/bin/env python3
"""
Mreg因子 - 线性回归偏离率的均值

原始公式:
reg_close = LINEARREG(close, n)  # 线性回归拟合值
mreg = close / reg_close - 1
Mreg = mreg.rolling(n).mean()

特征:
- 计算价格相对线性回归线的偏离
- 对偏离率求均值
- 衡量趋势偏离程度

增量实现:
- 使用滚动窗口的最小二乘法
- y = a + b*x, 求解a和b
- 使用累积和方法O(1)更新
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MregFactor(BaseFactor):
    """
    Mreg因子 - 线性回归偏离平滑指标

    计算逻辑：
    1. 对收盘价进行线性回归拟合
    2. 计算偏离率 = close / reg_close - 1
    3. 对偏离率求均值

    参数：
    - period: 滚动窗口周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9

        # 预计算x坐标的统计量
        # x = [0, 1, 2, ..., n-1]
        self.x_mean = (period - 1) / 2.0
        self.x_sum = sum(range(period))
        self.x_sq_sum = sum([i**2 for i in range(period)])

        # 每个symbol的状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Mreg因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'close_sum': 0.0,
                'mreg_queue': deque(maxlen=self.period),
                'mreg_sum': 0.0
            }

        state = self._states[symbol]

        # 更新close队列和累计和
        if len(state['close_queue']) == self.period:
            state['close_sum'] -= state['close_queue'][0]

        state['close_queue'].append(close)
        state['close_sum'] += close

        # 需要足够数据进行线性回归
        if len(state['close_queue']) < self.period:
            return None

        # 计算线性回归
        # y = a + b*x
        # b = (Σxy - n*x_mean*y_mean) / (Σx² - n*x_mean²)
        # a = y_mean - b*x_mean

        y_mean = state['close_sum'] / self.period

        # 计算Σxy
        xy_sum = sum([i * state['close_queue'][i] for i in range(self.period)])

        # 计算斜率b
        numerator = xy_sum - self.period * self.x_mean * y_mean
        denominator = self.x_sq_sum - self.period * (self.x_mean ** 2)

        if abs(denominator) < self.eps:
            b = 0.0
        else:
            b = numerator / denominator

        # 计算截距a
        a = y_mean - b * self.x_mean

        # 当前点的回归值 (x = period - 1)
        reg_close = a + b * (self.period - 1)

        # 计算偏离率
        mreg = (close / (reg_close + self.eps)) - 1.0

        # 更新mreg队列
        if len(state['mreg_queue']) == self.period:
            state['mreg_sum'] -= state['mreg_queue'][0]

        state['mreg_queue'].append(mreg)
        state['mreg_sum'] += mreg

        # 需要足够的mreg数据
        if len(state['mreg_queue']) < self.period:
            return None

        # 计算mreg均值
        result = state['mreg_sum'] / self.period

        return result

    def __str__(self) -> str:
        return f"Mreg({self.period})"
