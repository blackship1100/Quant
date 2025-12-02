#!/usr/bin/env python3
"""
MarketPl因子 - 市场盈利因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MarketPlFactor(BaseFactor):
    """
    MarketPl因子
    
    原始公式:
    quote_volume_ema = EWM(quote_volume, n)
    volume_ema = EWM(volume, n)
    avg_cost = quote_volume_ema / volume_ema
    factor = close / avg_cost - 1
    
    实现说明:
    计算收盘价相对平均持仓成本的偏离度，使用EWM平滑
    """
    
    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        close = market_data.close
        quote_volume = market_data.quote_volume
        volume = market_data.volume
        
        if symbol not in self._states:
            self._states[symbol] = {
                'quote_volume_ema': None,
                'volume_ema': None
            }
        
        state = self._states[symbol]
        
        # EWM平滑
        if state['quote_volume_ema'] is None:
            state['quote_volume_ema'] = quote_volume
            state['volume_ema'] = volume
        else:
            state['quote_volume_ema'] = self.alpha * quote_volume + (1 - self.alpha) * state['quote_volume_ema']
            state['volume_ema'] = self.alpha * volume + (1 - self.alpha) * state['volume_ema']
        
        # 避免除零
        if state['volume_ema'] == 0 or state['volume_ema'] is None:
            return None
        
        # 计算平均持仓成本
        avg_cost = state['quote_volume_ema'] / state['volume_ema']
        
        if avg_cost == 0:
            return None
        
        # 计算因子值
        factor = close / avg_cost - 1
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
