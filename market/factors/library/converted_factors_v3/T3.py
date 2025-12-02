#!/usr/bin/env python3
"""
T3因子 - 三重指数平滑移动平均
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class T3Factor(BaseFactor):
    """
    T3因子
    
    原始公式:
    va = 0.5
    ema = EWM(close, n)
    ema_ema = EWM(ema, n)
    T1 = ema * (1 + va) - ema_ema * va
    T1_ema = EWM(T1, n)
    T1_ema_ema = EWM(T1_ema, n)
    T2 = T1_ema * (1 + va) - T1_ema_ema * va
    T2_ema = EWM(T2, n)
    T2_ema_ema = EWM(T2_ema, n)
    T3 = T2_ema * (1 + va) - T2_ema_ema * va
    factor = close / T3 - 1
    
    实现说明:
    三重平滑的Tillson T3指标，va=0.5为默认系数
    """
    
    def __init__(self, name: str, period: int = 5, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self.va = 0.5
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        close = market_data.close
        
        if symbol not in self._states:
            self._states[symbol] = {
                'ema': None,
                'ema_ema': None,
                't1_ema': None,
                't1_ema_ema': None,
                't2_ema': None,
                't2_ema_ema': None
            }
        
        state = self._states[symbol]
        
        # First level EMA
        if state['ema'] is None:
            state['ema'] = close
            state['ema_ema'] = close
            state['t1_ema'] = close
            state['t1_ema_ema'] = close
            state['t2_ema'] = close
            state['t2_ema_ema'] = close
        else:
            # EMA of close
            state['ema'] = self.alpha * close + (1 - self.alpha) * state['ema']
            state['ema_ema'] = self.alpha * state['ema'] + (1 - self.alpha) * state['ema_ema']
            
            # T1 calculation
            t1 = state['ema'] * (1 + self.va) - state['ema_ema'] * self.va
            state['t1_ema'] = self.alpha * t1 + (1 - self.alpha) * state['t1_ema']
            state['t1_ema_ema'] = self.alpha * state['t1_ema'] + (1 - self.alpha) * state['t1_ema_ema']
            
            # T2 calculation
            t2 = state['t1_ema'] * (1 + self.va) - state['t1_ema_ema'] * self.va
            state['t2_ema'] = self.alpha * t2 + (1 - self.alpha) * state['t2_ema']
            state['t2_ema_ema'] = self.alpha * state['t2_ema'] + (1 - self.alpha) * state['t2_ema_ema']
        
        # T3 calculation
        t3 = state['t2_ema'] * (1 + self.va) - state['t2_ema_ema'] * self.va
        
        if t3 == 0:
            return None
        
        # 计算因子值
        factor = close / t3 - 1
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
