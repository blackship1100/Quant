#!/usr/bin/env python3
"""
Er因子 - Elder Ray动量指标（多空力量总和）
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class ErFactor(BaseFactor):
    """
    Er因子
    
    原始公式:
    a = 2 / (n + 1)
    ema = EWM(close, alpha=a)
    BullPower = (high - ema) / (ema + eps)
    BearPower = (low - ema) / (ema + eps)
    Er = BullPower + BearPower
    
    实现说明:
    同时计算BullPower和BearPower, 两者之和表示多空力量对比
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Er因子"""
        if symbol not in self._states:
            self._states[symbol] = {'ema': None}
        
        state = self._states[symbol]
        
        # 计算EMA
        if state['ema'] is None:
            state['ema'] = market_data.close
        else:
            state['ema'] = self.alpha * market_data.close + (1 - self.alpha) * state['ema']
        
        # 计算BullPower和BearPower
        bull_power = (market_data.high - state['ema']) / (state['ema'] + self.eps)
        bear_power = (market_data.low - state['ema']) / (state['ema'] + self.eps)
        
        result = bull_power + bear_power
        return float(result)
    
    def reset(self):
        """重置状态"""
        self._states.clear()
