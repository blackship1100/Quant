#!/usr/bin/env python3
"""
Expma因子 - 双EMA差值的标准化
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class ExpmaFactor(BaseFactor):
    """
    Expma因子
    
    原始公式:
    ema1 = EWM(close, span=n)
    ema2 = EWM(close, span=4*n)
    signal = ema1 - ema2
    factor = scale_01(signal, n)
    
    实现说明:
    使用两个EMA(n和4*n)的差值, 然后进行滚动窗口标准化
    关键特征: 长期窗口是短期的4倍
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha1 = 2.0 / (period + 1)
        self.alpha2 = 2.0 / (4 * period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Expma因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'ema1': None,
                'ema2': None,
                'signal_history': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        close = market_data.close
        
        # 计算EMA1 (n)
        if state['ema1'] is None:
            state['ema1'] = close
        else:
            state['ema1'] = self.alpha1 * close + (1 - self.alpha1) * state['ema1']
        
        # 计算EMA2 (4*n)
        if state['ema2'] is None:
            state['ema2'] = close
        else:
            state['ema2'] = self.alpha2 * close + (1 - self.alpha2) * state['ema2']
        
        # 计算差值
        signal = state['ema1'] - state['ema2']
        state['signal_history'].append(signal)
        
        # 标准化 scale_01
        if len(state['signal_history']) < 2:
            return 0.0
        
        history = list(state['signal_history'])
        min_val = min(history)
        max_val = max(history)
        
        if abs(max_val - min_val) < 1e-10:
            return 0.0
        
        result = (signal - min_val) / (max_val - min_val + 1e-9)
        return float(result)
    
    def reset(self):
        """重置状态"""
        self._states.clear()
