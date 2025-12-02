#!/usr/bin/env python3
"""
BbiBias因子 - BBI Bias（乖离率）
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class BbiBiasFactor(BaseFactor):
    """
    BbiBias因子
    
    原始公式:
    ma1 = MA(close, n)
    ma2 = MA(close, 2*n)
    ma3 = MA(close, 4*n)
    ma4 = MA(close, 8*n)
    bbi = (ma1 + ma2 + ma3 + ma4) / 4
    BbiBias = close / (bbi + eps) - 1
    
    实现说明:
    与Bbi的区别: close在分子, 且减1
    关键特征: 计算close相对于BBI的偏离程度
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算BbiBias因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'queue1': deque(maxlen=self.period),
                'queue2': deque(maxlen=2 * self.period),
                'queue3': deque(maxlen=4 * self.period),
                'queue4': deque(maxlen=8 * self.period)
            }
        
        state = self._states[symbol]
        close = market_data.close
        
        state['queue1'].append(close)
        state['queue2'].append(close)
        state['queue3'].append(close)
        state['queue4'].append(close)
        
        if len(state['queue1']) < self.period:
            return None
        
        # 计算4个MA
        ma1 = sum(state['queue1']) / len(state['queue1'])
        ma2 = sum(state['queue2']) / len(state['queue2'])
        ma3 = sum(state['queue3']) / len(state['queue3'])
        ma4 = sum(state['queue4']) / len(state['queue4'])
        
        # 计算BBI
        bbi = (ma1 + ma2 + ma3 + ma4) / 4
        
        # 避免除零
        if abs(bbi) < self.eps:
            return 0.0
        
        result = close / (bbi + self.eps) - 1
        return float(result)
    
    def reset(self):
        """重置状态"""
        self._states.clear()
