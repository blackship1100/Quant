#!/usr/bin/env python3
"""
Atr_count因子 - ATR通道突破计数
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Atr_countFactor(BaseFactor):
    """
    Atr_count因子
    
    原始公式:
    TR = max(high-low, abs(high-close.shift(1)), abs(low-close.shift(1)))
    ATR = MA(TR, n)
    middle = MA(close, n)
    upper = middle + 2 * ATR
    lower = middle - 2 * ATR
    count = 1 if close > upper else (-1 if close < lower else 0)
    factor = SUM(count, n)
    
    实现说明:
    统计价格突破ATR通道的次数
    """
    
    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        high = market_data.high
        low = market_data.low
        close = market_data.close
        
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': None,
                'tr_buffer': deque(maxlen=self.period),
                'close_buffer': deque(maxlen=self.period),
                'count_buffer': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        if state['prev_close'] is None:
            state['prev_close'] = close
            return None
        
        # 计算TR
        c1 = high - low
        c2 = abs(high - state['prev_close'])
        c3 = abs(low - state['prev_close'])
        tr = max(c1, c2, c3)
        
        state['tr_buffer'].append(tr)
        state['close_buffer'].append(close)
        
        state['prev_close'] = close
        
        if len(state['tr_buffer']) < self.period:
            return None
        
        # 计算ATR和middle
        atr = sum(state['tr_buffer']) / self.period
        middle = sum(state['close_buffer']) / self.period
        
        # 计算上下轨
        upper = middle + 2 * atr
        lower = middle - 2 * atr
        
        # 计算count
        if close > upper:
            count = 1
        elif close < lower:
            count = -1
        else:
            count = 0
        
        state['count_buffer'].append(count)
        
        if len(state['count_buffer']) < self.period:
            factor = sum(state['count_buffer'])
        else:
            factor = sum(state['count_buffer'])
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
