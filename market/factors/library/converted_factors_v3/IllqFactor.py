#!/usr/bin/env python3
"""
ILLQ因子 - 流动性溢价因子
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class IllqFactor(BaseFactor):
    """
    ILLQ因子 - 流动性溢价因子

    原理：
    - ROUTE_1 = 2*(HIGH-LOW) + (OPEN-CLOSE)
    - ROUTE_2 = 2*(HIGH-LOW) + (CLOSE-OPEN)
    - 盘中最短路径 = MIN(ROUTE_1, ROUTE_2)
    - 最短路径_标准化 = 盘中最短路径 / OPEN
    - 流动溢价 = QUOTE_VOLUME / 最短路径_标准化
    - Signal = MA(流动溢价, N)

    因子特征：
    - 测量流动性
    - 基于价格路径和成交量
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        ILLQ实时计算
        """
        high = market_data.high
        low = market_data.low
        open_price = market_data.open
        close = market_data.close
        quote_volume = market_data.quote_volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'liquidity_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 计算ROUTE_1和ROUTE_2
        route_1 = 2 * (high - low) + (open_price - close)
        route_2 = 2 * (high - low) + (close - open_price)

        # 盘中最短路径
        shortest_route = min(route_1, route_2)

        # 最短路径_标准化
        eps = 1e-9
        normalized_route = shortest_route / (open_price + eps)

        # 流动溢价
        liquidity_premium = quote_volume / (normalized_route + eps)

        # 添加到队列
        state['liquidity_queue'].append(liquidity_premium)

        # 需要至少2个数据点
        if len(state['liquidity_queue']) < 2:
            return None

        # 计算移动平均
        signal = np.mean(state['liquidity_queue'])

        return signal

    def __str__(self) -> str:
        return f"Illq({self.period})"
