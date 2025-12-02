#!/usr/bin/env python3
"""
Ko因子 - 成交量方向性动量标准化

原始公式:
price = (high + low + close) / 3
V = where(price > price.shift(1), volume, -volume)  # 带方向的成交量
V_ema1 = V.ewm(n).mean()
V_ema2 = V.ewm(int(n * 1.618)).mean()
KO = V_ema1 - V_ema2
Ko = (KO - KO.rolling(n).min()) / (KO.rolling(n).max() - KO.rolling(n).min())

特征:
- 使用典型价格判断方向
- 短期和长期EWM差值 (比率使用黄金分割1.618)
- Min-Max标准化到[0,1]区间
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class KoFactor(BaseFactor):
    """
    Ko因子 - 成交量方向性震荡指标

    计算逻辑：
    1. 计算典型价格 (H+L+C)/3
    2. 根据价格方向赋予成交量正负
    3. 计算短期和长期EWM，取差值KO
    4. 对KO进行Min-Max标准化

    参数：
    - period: 基础周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.long_period = int(period * 1.618)  # 黄金分割比率
        self.eps = 1e-9

        # EWM参数
        self.alpha1 = 2.0 / (period + 1)
        self.alpha2 = 2.0 / (self.long_period + 1)

        # 每个symbol的状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Ko因子"""
        close = market_data.close
        high = market_data.high
        low = market_data.low
        volume = market_data.volume

        # 计算典型价格
        price = (high + low + close) / 3.0

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'last_price': price,
                'v_ema1': None,
                'v_ema2': None,
                'ko_queue': deque(maxlen=self.period)
            }
            return None

        state = self._states[symbol]

        # 判断方向，赋予成交量正负
        if price > state['last_price']:
            v_directed = volume
        else:
            v_directed = -volume

        state['last_price'] = price

        # 计算短期EWM
        if state['v_ema1'] is None:
            state['v_ema1'] = v_directed
        else:
            state['v_ema1'] = self.alpha1 * v_directed + (1 - self.alpha1) * state['v_ema1']

        # 计算长期EWM
        if state['v_ema2'] is None:
            state['v_ema2'] = v_directed
        else:
            state['v_ema2'] = self.alpha2 * v_directed + (1 - self.alpha2) * state['v_ema2']

        # 计算KO差值
        ko = state['v_ema1'] - state['v_ema2']
        state['ko_queue'].append(ko)

        # 需要足够的数据进行标准化
        if len(state['ko_queue']) < self.period:
            return None

        # Min-Max标准化
        ko_min = min(state['ko_queue'])
        ko_max = max(state['ko_queue'])

        if ko_max - ko_min < self.eps:
            result = 0.5  # 无波动时返回中间值
        else:
            result = (ko - ko_min) / (ko_max - ko_min)

        return result

    def __str__(self) -> str:
        return f"Ko({self.period})"
