#!/usr/bin/env python3
"""
ZhenZhangRatio因子 - 振幅涨幅比率
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class ZhenZhangRatioFactor(BaseFactor):
    """
    ZhenZhangRatio因子 - 振幅与涨幅的比率

    原始公式:
    Zhang = close.pct_change()
    Zhen = high/low - 1
    ZhenZhangRatio = Zhen / (Zhang + eps)
    
    振幅（high/low - 1）除以涨跌幅的比率

    实现说明:
    - 保存上一个收盘价计算涨跌幅
    - 使用当前high和low计算振幅
    - 返回振幅与涨跌幅的比率
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算ZhenZhangRatio因子"""
        high = market_data.high
        low = market_data.low
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'last_close': close
            }
            return None

        state = self._states[symbol]
        
        # 计算涨跌幅
        zhang = (close - state['last_close']) / (state['last_close'] + 1e-10)
        state['last_close'] = close

        # 计算振幅
        zhen = high / (low + 1e-10) - 1

        # 计算比率
        if abs(zhang) < 1e-10:
            zhang = 1e-10  # 避免除零
            
        result = zhen / (zhang + 1e-10)
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
