#!/usr/bin/env python3
"""
AtrPct因子 - ATR变化率
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class AtrPctFactor(BaseFactor):
    """
    AtrPct因子
    
    原始公式:
    tr = max(high, low, close.shift(1)) - min(high, low, close.shift(1))
    atr = MA(tr, n)
    factor = atr.pct_change(n)
    
    实现说明:
    计算ATR的n期变化率
    """
    
    def __init__(self, name: str, period: int = 14, **params):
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
                'atr_history': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        if state['prev_close'] is None:
            state['prev_close'] = close
            return None
        
        # 计算TR
        max_val = max(high, low, state['prev_close'])
        min_val = min(high, low, state['prev_close'])
        tr = max_val - min_val
        
        state['tr_buffer'].append(tr)
        state['prev_close'] = close
        
        if len(state['tr_buffer']) < self.period:
            return None
        
        # 计算ATR
        atr = sum(state['tr_buffer']) / self.period
        state['atr_history'].append(atr)
        
        if len(state['atr_history']) < self.period:
            return None
        
        # 计算ATR变化率
        old_atr = state['atr_history'][0]
        
        if old_atr == 0:
            return None
        
        factor = (atr - old_atr) / old_atr
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
