#!/usr/bin/env python3
"""
Ppo因子 - Percentage Price Oscillator
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class PpoFactor(BaseFactor):
    """
    Ppo因子
    
    原始公式:
    N1 = int(n * 1.382)
    N2 = 3 * n
    N3 = n
    ema_1 = EWM(close, span=N1)
    ema_2 = EWM(close, span=N2)
    PPO = (ema_1 - ema_2) / ema_2
    PPO_SIGNAL = EWM(PPO, span=N3)
    
    实现说明:
    使用黄金分割比1.382作为短期周期, 3*n作为长期周期
    关键特征: N1=1.382*n, N2=3*n, N3=n
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.n1 = int(period * 1.382)
        self.n2 = 3 * period
        self.n3 = period
        self.alpha1 = 2.0 / (self.n1 + 1)
        self.alpha2 = 2.0 / (self.n2 + 1)
        self.alpha3 = 2.0 / (self.n3 + 1)
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Ppo因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'ema1': None,
                'ema2': None,
                'ppo_signal': None
            }
        
        state = self._states[symbol]
        close = market_data.close
        
        # 计算EMA1 (1.382*n)
        if state['ema1'] is None:
            state['ema1'] = close
        else:
            state['ema1'] = self.alpha1 * close + (1 - self.alpha1) * state['ema1']
        
        # 计算EMA2 (3*n)
        if state['ema2'] is None:
            state['ema2'] = close
        else:
            state['ema2'] = self.alpha2 * close + (1 - self.alpha2) * state['ema2']
        
        # 计算PPO
        if abs(state['ema2']) < 1e-10:
            ppo = 0.0
        else:
            ppo = (state['ema1'] - state['ema2']) / state['ema2']
        
        # 计算PPO_SIGNAL
        if state['ppo_signal'] is None:
            state['ppo_signal'] = ppo
        else:
            state['ppo_signal'] = self.alpha3 * ppo + (1 - self.alpha3) * state['ppo_signal']
        
        return float(state['ppo_signal'])
    
    def reset(self):
        """重置状态"""
        self._states.clear()
