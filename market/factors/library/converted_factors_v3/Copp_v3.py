#!/usr/bin/env python3
"""
Copp_v3因子 - Coppock Curve v3
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Copp_v3Factor(BaseFactor):
    """
    Copp_v3因子
    
    原始公式:
    RC = 100 * ((close - close.shift(n)) / close.shift(n) + 
                (close - close.shift(int(1.618*n))) / close.shift(int(1.618*n)))
    Copp_v3 = MA(RC, n)
    
    实现说明:
    使用黄金分割比1.618作为第二个周期
    关键区别: 第二个周期是1.618*n而不是2*n
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.period2 = int(1.618 * period)
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Copp_v3因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'close_history': deque(maxlen=self.period2),
                'rc_queue': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        close = market_data.close
        
        state['close_history'].append(close)
        
        if len(state['close_history']) < self.period2:
            return None
        
        # 获取n期前和1.618*n期前的close
        close_n_idx = len(state['close_history']) - self.period - 1
        if close_n_idx < 0:
            return None
        
        close_n = state['close_history'][close_n_idx]
        close_phi_n = state['close_history'][0]
        
        # 避免除零
        if abs(close_n) < 1e-10 or abs(close_phi_n) < 1e-10:
            return None
        
        # 计算RC
        rc = 100 * ((close - close_n) / close_n + (close - close_phi_n) / close_phi_n)
        state['rc_queue'].append(rc)
        
        if len(state['rc_queue']) < self.period:
            return None
        
        # 计算MA(RC, n)
        result = sum(state['rc_queue']) / len(state['rc_queue'])
        return float(result)
    
    def reset(self):
        """重置状态"""
        self._states.clear()
