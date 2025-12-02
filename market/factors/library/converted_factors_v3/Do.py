#!/usr/bin/env python3
"""
Do因子 - Double Smoothed RSI
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class DoFactor(BaseFactor):
    """
    Do因子
    
    原始公式:
    diff = close.diff()
    up = IF(diff > 0, diff, 0)
    down = IF(diff < 0, abs(diff), 0)
    A = SUM(up, n)
    B = SUM(down, n)
    rsi = A / (A + B)
    ema_rsi = EWM(rsi, span=n)
    Do = EWM(ema_rsi, span=n)
    
    实现说明:
    双重EMA平滑的RSI指标
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Do因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': None,
                'up_queue': deque(maxlen=self.period),
                'down_queue': deque(maxlen=self.period),
                'ema_rsi': None,
                'ema_ema_rsi': None
            }
        
        state = self._states[symbol]
        close = market_data.close
        
        if state['prev_close'] is None:
            state['prev_close'] = close
            return None
        
        # 计算diff
        diff = close - state['prev_close']
        
        # 计算up和down
        up = diff if diff > 0 else 0
        down = abs(diff) if diff < 0 else 0
        
        state['up_queue'].append(up)
        state['down_queue'].append(down)
        state['prev_close'] = close
        
        if len(state['up_queue']) < self.period:
            return None
        
        # 计算RSI
        a = sum(state['up_queue'])
        b = sum(state['down_queue'])
        
        if a + b < 1e-10:
            rsi = 0.5
        else:
            rsi = a / (a + b)
        
        # 第一重EMA
        if state['ema_rsi'] is None:
            state['ema_rsi'] = rsi
        else:
            state['ema_rsi'] = self.alpha * rsi + (1 - self.alpha) * state['ema_rsi']
        
        # 第二重EMA
        if state['ema_ema_rsi'] is None:
            state['ema_ema_rsi'] = state['ema_rsi']
        else:
            state['ema_ema_rsi'] = self.alpha * state['ema_rsi'] + (1 - self.alpha) * state['ema_ema_rsi']
        
        return float(state['ema_ema_rsi'])
    
    def reset(self):
        """重置状态"""
        self._states.clear()
