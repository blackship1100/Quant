#!/usr/bin/env python3
"""
RetBoll_fancy因子 - 布林线应用到收益率
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class RetBollFancyFactor(BaseFactor):
    """
    RetBoll_fancy因子 - 收益率标准化指标

    原理：
    - 计算收益率偏离其移动平均的标准化距离
    - 公式: (ret - MA(ret, n)) / STD(ret, n)
    - 衡量当前收益率相对于历史的极端程度

    因子特征：
    - 类似布林带的Z-score
    - 正值表示收益率高于平均
    - 负值表示收益率低于平均
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        RetBoll_fancy增量计算

        公式: (ret - MA(ret, n)) / STD(ret, n)
        使用deque维护收益率窗口，实时计算均值和标准差
        """
        current_price = market_data.close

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

        # 计算均值和标准差
        returns_array = np.array(state['returns'])
        mean_ret = np.mean(returns_array)
        std_ret = np.std(returns_array, ddof=0)

        if std_ret == 0:
            return 0.0

        result = (ret - mean_ret) / std_ret

        return result
