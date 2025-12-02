#!/usr/bin/env python3
"""
Rvi因子 - 相对波动率指标
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class RviFactor(BaseFactor):
    """
    Rvi因子 - 相对波动率指标（Relative Volatility Index）

    原理：
    - 类似RSI，但用标准差替代价格变化
    - USTD = SUM(上涨时的STD, 2*n)
    - DSTD = SUM(下跌时的STD, 2*n)
    - RVI = 100 * USTD / (USTD + DSTD)

    因子特征：
    - 衡量上涨波动率与下跌波动率的比例
    - >70为超买，<30为超卖
    - 反映波动率的方向性
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.window_2n = 2 * period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Rvi增量计算

        维护价格窗口计算STD，维护USTD/DSTD窗口
        """
        current_price = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'last_price': current_price,
                'price_window': deque(maxlen=self.period),
                'ustd_window': deque(maxlen=self.window_2n),
                'dstd_window': deque(maxlen=self.window_2n)
            }
            self._states[symbol]['price_window'].append(current_price)
            return None

        state = self._states[symbol]

        # 添加价格到窗口
        state['price_window'].append(current_price)

        # 计算STD
        if len(state['price_window']) < self.period:
            state['last_price'] = current_price
            return None

        prices = np.array(state['price_window'])
        std = np.std(prices, ddof=0)

        # 判断上涨还是下跌
        if current_price > state['last_price']:
            # 上涨，记录STD到USTD
            state['ustd_window'].append(std)
            state['dstd_window'].append(0.0)
        elif current_price < state['last_price']:
            # 下跌，记录STD到DSTD
            state['ustd_window'].append(0.0)
            state['dstd_window'].append(std)
        else:
            # 不变
            state['ustd_window'].append(0.0)
            state['dstd_window'].append(0.0)

        state['last_price'] = current_price

        # 需要足够的USTD/DSTD数据
        if len(state['ustd_window']) < self.window_2n:
            return None

        # 计算SUM(USTD)和SUM(DSTD)
        sum_ustd = sum(state['ustd_window'])
        sum_dstd = sum(state['dstd_window'])

        # 计算RVI
        total = sum_ustd + sum_dstd
        if total == 0:
            result = 50.0
        else:
            result = 100.0 * sum_ustd / total

        return result
