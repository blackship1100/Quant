#!/usr/bin/env python3
"""
RetBoll_fancy因子 - Bollinger类因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class RetBoll_fancyFactor(BaseFactor):
    """
    RetBoll_fancy因子 - 波动性类因子

    原理:
    

    实现说明:
    - 类型: Bollinger类因子
    - 计算方式: MA ± k*STD
    - ⚠️  需要验证: 请对照原始公式检查参数k的值
    """

    def __init__(self, name: str, period: int = 14, std_multiplier: float = 1.0, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.std_multiplier = std_multiplier
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算

        ⚠️  警告: 此代码为自动生成的模板，需要人工验证！
        """
        current_close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=self.period),
            }
            return None

        state = self._states[symbol]
        state['closes'].append(current_close)

        if len(state['closes']) < self.period:
            return None

        # 计算MA和STD
        closes_list = list(state['closes'])
        ma = sum(closes_list) / len(closes_list)
        variance = sum((x - ma) ** 2 for x in closes_list) / len(closes_list)
        std = variance ** 0.5

        # TODO: 根据原始公式调整计算逻辑
        upper = ma + self.std_multiplier * std
        lower = ma - self.std_multiplier * std

        if current_close > upper:
            distance = current_close - upper
        elif current_close < lower:
            distance = current_close - lower
        else:
            distance = 0.0

        if abs(std) < 1e-8:
            return 0.0

        result = distance / std
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
