#!/usr/bin/env python3
"""
Tema因子 - Triple Exponential Moving Average
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class TemaFactor(BaseFactor):
    """
    Tema因子
    
    原始公式:
    ema = EWM(close, span=n)
    ema_ema = EWM(ema, span=n)
    ema_ema_ema = EWM(ema_ema, span=n)
    TEMA = 3 * ema - 3 * ema_ema + ema_ema_ema
    factor = ema / (TEMA + eps) - 1
    
    实现说明:
    三重指数移动平均, 延迟性更低
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Tema因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'ema': None,
                'ema_ema': None,
                'ema_ema_ema': None
            }
        
        state = self._states[symbol]
        close = market_data.close
        
        # 第一重EMA
        if state['ema'] is None:
            state['ema'] = close
        else:
            state['ema'] = self.alpha * close + (1 - self.alpha) * state['ema']
        
        # 第二重EMA
        if state['ema_ema'] is None:
            state['ema_ema'] = state['ema']
        else:
            state['ema_ema'] = self.alpha * state['ema'] + (1 - self.alpha) * state['ema_ema']
        
        # 第三重EMA
        if state['ema_ema_ema'] is None:
            state['ema_ema_ema'] = state['ema_ema']
        else:
            state['ema_ema_ema'] = self.alpha * state['ema_ema'] + (1 - self.alpha) * state['ema_ema_ema']
        
        # 计算TEMA
        tema = 3 * state['ema'] - 3 * state['ema_ema'] + state['ema_ema_ema']
        
        # 避免除零
        if abs(tema + self.eps) < 1e-10:
            return 0.0
        
        result = state['ema'] / (tema + self.eps) - 1
        return float(result)
    
    def reset(self):
        """重置状态"""
        self._states.clear()
