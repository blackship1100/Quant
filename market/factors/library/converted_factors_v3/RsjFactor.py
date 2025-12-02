#!/usr/bin/env python3
"""
Rsj因子 - 已实现波动率偏度
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class RsjFactor(BaseFactor):
    """
    Rsj因子 - 已实现波动率偏度（Realized Volatility Skewness）

    原理：
    - 分别计算正负收益率的平方和
    - 公式: RSJ = (RV+ - RV-) / RV
    - RV+ = SUM(正收益率^2, n)
    - RV- = SUM(负收益率^2, n)
    - RV = SUM(收益率^2, n)

    因子特征：
    - 衡量上涨波动与下跌波动的不对称性
    - 正值表示上涨波动大于下跌波动
    - 负值表示下跌波动大于上涨波动
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Rsj增量计算

        使用deque维护收益率窗口，实时计算正负波动率差异
        """
        current_price = market_data.close
        eps = 1e-9

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'last_price': current_price,
                'returns': deque(maxlen=self.period)
            }
            return None

        state = self._states[symbol]

        # 计算收益率
        ret = current_price / state['last_price'] - 1
        state['last_price'] = current_price

        # 添加到窗口
        state['returns'].append(ret)

        # 需要足够数据
        if len(state['returns']) < self.period:
            return None

        # 计算RV+, RV-, RV
        rv_pos = 0.0
        rv_neg = 0.0
        rv = 0.0

        for r in state['returns']:
            rv += r ** 2
            if r > 0:
                rv_pos += r ** 2
            elif r < 0:
                rv_neg += r ** 2

        # 计算RSJ
        if rv < eps:
            result = 0.0
        else:
            result = (rv_pos - rv_neg) / (rv + eps)

        return result
