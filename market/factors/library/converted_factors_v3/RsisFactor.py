#!/usr/bin/env python3
"""
Rsis因子 - RSI的随机指标化
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class RsisFactor(BaseFactor):
    """
    Rsis因子 - RSI的随机振荡器

    原理：
    - 先计算RSI指标
    - 然后将RSI标准化到0-100区间
    - 公式: RSIS = 100 * (RSI - MIN(RSI, 4*n)) / (MAX(RSI, 4*n) - MIN(RSI, 4*n))

    因子特征：
    - 类似KDJ对价格的处理
    - 衡量RSI在其历史区间的位置
    - 值域0-100，更稳定的超买超卖信号
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.window_size = int(4 * period)
        self.alpha = 1.0 / (4 * period)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Rsis增量计算

        使用EWM计算RSI，然后用rolling window计算min/max
        """
        current_price = market_data.close
        eps = 1e-9

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'last_price': current_price,
                'rsi_a': 0.0,
                'rsi_b': 0.0,
                'rsi_history': deque(maxlen=self.window_size),
                'initialized': False
            }
            return None

        state = self._states[symbol]

        # 计算价格变化
        close_diff = current_price - state['last_price']
        close_diff_pos = max(0, close_diff)
        abs_diff = abs(close_diff)

        # 更新EWM
        if not state['initialized']:
            state['rsi_a'] = close_diff_pos
            state['rsi_b'] = abs_diff
            state['initialized'] = True
        else:
            state['rsi_a'] = self.alpha * close_diff_pos + (1 - self.alpha) * state['rsi_a']
            state['rsi_b'] = self.alpha * abs_diff + (1 - self.alpha) * state['rsi_b']

        state['last_price'] = current_price

        # 计算RSI
        rsi = 100.0 * state['rsi_a'] / (eps + state['rsi_b'])

        # 添加到历史
        state['rsi_history'].append(rsi)

        # 需要足够数据
        if len(state['rsi_history']) < self.window_size:
            return None

        # 计算min/max
        rsi_array = np.array(state['rsi_history'])
        rsi_min = np.min(rsi_array)
        rsi_max = np.max(rsi_array)

        # 计算RSIS
        if rsi_max - rsi_min < eps:
            result = 50.0
        else:
            result = 100.0 * (rsi - rsi_min) / (eps + rsi_max - rsi_min)

        return result
