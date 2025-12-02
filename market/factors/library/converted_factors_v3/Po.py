#!/usr/bin/env python3
"""
Po因子 - Price Oscillator价格振荡器
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class PoFactor(BaseFactor):
    """
    Po因子
    
    原始公式:
    ema_short = EWM(close, span=n)
    ema_long = EWM(close, span=3*n)
    Po = (ema_short - ema_long) / ema_long * 100
    
    实现说明:
    短期和长期EMA的变化率, 乘以100
    关键特征: 长期窗口是短期的3倍
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha_short = 2.0 / (period + 1)
        self.alpha_long = 2.0 / (3 * period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Po因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'ema_short': None,
                'ema_long': None
            }
        
        state = self._states[symbol]
        close = market_data.close
        
        # 计算短期EMA
        if state['ema_short'] is None:
            state['ema_short'] = close
        else:
            state['ema_short'] = self.alpha_short * close + (1 - self.alpha_short) * state['ema_short']
        
        # 计算长期EMA (3*n)
        if state['ema_long'] is None:
            state['ema_long'] = close
        else:
            state['ema_long'] = self.alpha_long * close + (1 - self.alpha_long) * state['ema_long']
        
        # 避免除零
        if abs(state['ema_long']) < 1e-10:
            return 0.0
        
        result = (state['ema_short'] - state['ema_long']) / state['ema_long'] * 100
        return float(result)
    
    def reset(self):
        """重置状态"""
        self._states.clear()
