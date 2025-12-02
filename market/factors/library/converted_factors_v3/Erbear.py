#!/usr/bin/env python3
"""
Erbear因子 - 熊市力量指标（仅BearPower）
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class ErbearFactor(BaseFactor):
    """
    Erbear因子
    
    原始公式:
    ema = EWM(close, span=n)
    bear_power = low - ema
    Erbear = bear_power / (ema + eps)
    
    实现说明:
    只计算BearPower, 越低表示下降越厉害（熊市）
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Erbear因子"""
        if symbol not in self._states:
            self._states[symbol] = {'ema': None}
        
        state = self._states[symbol]
        
        # 计算EMA
        if state['ema'] is None:
            state['ema'] = market_data.close
        else:
            state['ema'] = self.alpha * market_data.close + (1 - self.alpha) * state['ema']
        
        # 计算BearPower
        bear_power = market_data.low - state['ema']
        result = bear_power / (state['ema'] + self.eps)
        
        return float(result)
    
    def reset(self):
        """重置状态"""
        self._states.clear()
