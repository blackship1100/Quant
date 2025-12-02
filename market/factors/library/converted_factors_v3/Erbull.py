#!/usr/bin/env python3
"""
Erbull因子 - 牛市力量指标（仅BullPower）
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class ErbullFactor(BaseFactor):
    """
    Erbull因子
    
    原始公式:
    ema = EWM(close, span=n)
    bull_power = high - ema
    Erbull = bull_power / (ema + eps)
    
    实现说明:
    只计算BullPower, 越高表示上涨力量越强（牛市）
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Erbull因子"""
        if symbol not in self._states:
            self._states[symbol] = {'ema': None}
        
        state = self._states[symbol]
        
        # 计算EMA
        if state['ema'] is None:
            state['ema'] = market_data.close
        else:
            state['ema'] = self.alpha * market_data.close + (1 - self.alpha) * state['ema']
        
        # 计算BullPower
        bull_power = market_data.high - state['ema']
        result = bull_power / (state['ema'] + self.eps)
        
        return float(result)
    
    def reset(self):
        """重置状态"""
        self._states.clear()
