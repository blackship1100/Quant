#!/usr/bin/env python3
"""
Hullma因子 - Hull移动平均比率
"""

from typing import Optional, Dict, Any
import math
from market.factors.base import BaseFactor
from events import KlineEvent


class HullmaFactor(BaseFactor):
    """
    Hullma因子
    
    原始公式:
    ema1 = EWM(close, span=n)
    ema2 = EWM(close, span=2*n)
    X = 2 * ema1 - ema2
    HULLMA = EWM(X, span=sqrt(2*n))
    factor = X / HULLMA
    
    实现说明:
    使用两个EMA计算X, 然后对X做平滑得到HULLMA
    关键特征: HULLMA的span是sqrt(2*n)
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha1 = 2.0 / (period + 1)
        self.alpha2 = 2.0 / (2 * period + 1)
        self.alpha_hull = 2.0 / (int(math.sqrt(2 * period)) + 1)
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Hullma因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'ema1': None,
                'ema2': None,
                'hullma': None
            }
        
        state = self._states[symbol]
        close = market_data.close
        
        # 计算EMA1 (n)
        if state['ema1'] is None:
            state['ema1'] = close
        else:
            state['ema1'] = self.alpha1 * close + (1 - self.alpha1) * state['ema1']
        
        # 计算EMA2 (2*n)
        if state['ema2'] is None:
            state['ema2'] = close
        else:
            state['ema2'] = self.alpha2 * close + (1 - self.alpha2) * state['ema2']
        
        # 计算X
        X = 2 * state['ema1'] - state['ema2']
        
        # 计算HULLMA
        if state['hullma'] is None:
            state['hullma'] = X
        else:
            state['hullma'] = self.alpha_hull * X + (1 - self.alpha_hull) * state['hullma']
        
        # 避免除零
        if abs(state['hullma']) < 1e-10:
            return 1.0
        
        result = X / state['hullma']
        return float(result)
    
    def reset(self):
        """重置状态"""
        self._states.clear()
