#!/usr/bin/env python3
"""
RegV3因子 - 线性回归偏离度

原始公式:
使用sklearn线性回归对最近n个收盘价拟合
y_pred = model.coef * x + model.intercept
reg_close = y_pred[-1]  # 预测的当前价格
factor = close / reg_close - 1

特征:
- 当前价格相对于线性回归预测值的偏离
- 正值表示高于趋势，负值表示低于趋势
- 衡量价格对趋势的偏离程度
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class RegV3Factor(BaseFactor):
    """
    RegV3因子 - 线性回归偏离度

    计算逻辑:
    1. 收集最近n个收盘价
    2. 使用简单线性回归拟合: y = a*x + b
    3. 计算系数: a = cov(x,y) / var(x), b = mean(y) - a*mean(x)
    4. 预测当前值: y_pred = a*n + b
    5. factor = close / y_pred - 1

    参数:
    - period: 滚动窗口周期，默认14
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算RegV3因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 更新队列
        state['close_queue'].append(close)

        # 需要足够的数据
        if len(state['close_queue']) < self.period:
            return None

        # 准备数据
        y_data = list(state['close_queue'])
        x_data = list(range(1, self.period + 1))

        # 计算均值
        x_mean = sum(x_data) / len(x_data)
        y_mean = sum(y_data) / len(y_data)

        # 计算协方差和方差
        cov_xy = sum((x_data[i] - x_mean) * (y_data[i] - y_mean)
                     for i in range(len(x_data))) / len(x_data)
        var_x = sum((x - x_mean) ** 2 for x in x_data) / len(x_data)

        # 计算回归系数
        if var_x < self.eps:
            return None

        a = cov_xy / var_x  # 斜率
        b = y_mean - a * x_mean  # 截距

        # 预测当前值
        reg_close = a * self.period + b

        # 计算因子值
        result = close / (reg_close + self.eps) - 1.0

        return result

    def __str__(self) -> str:
        return f"RegV3({self.period})"
