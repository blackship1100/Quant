#!/usr/bin/env python3
"""
Ppo_v1因子 - 百分比价格振荡器变体
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Ppo_v1Factor(BaseFactor):
    """
    Ppo_v1因子
    
    原始公式:
    N1 = n
    N2 = 2 * n
    ema_1 = EWM(close, N1)
    ema_2 = EWM(close, N2)
    PPO = (ema_1 / ema_1.shift(N1) - 1) * abs(ema_2 / ema_2.shift(N2) - 1)
    factor = EWM(PPO, N1)
    
    实现说明:
    使用双EWM结合动量计算
    """
    
    def __init__(self, name: str, period: int = 12, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.period2 = 2 * period
        self.alpha1 = 2.0 / (period + 1)
        self.alpha2 = 2.0 / (self.period2 + 1)
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        close = market_data.close
        
        if symbol not in self._states:
            self._states[symbol] = {
                'ema_1': None,
                'ema_2': None,
                'ema_1_history': deque(maxlen=self.period),
                'ema_2_history': deque(maxlen=self.period2),
                'ppo_ema': None
            }
        
        state = self._states[symbol]
        
        # EWM平滑
        if state['ema_1'] is None:
            state['ema_1'] = close
            state['ema_2'] = close
        else:
            state['ema_1'] = self.alpha1 * close + (1 - self.alpha1) * state['ema_1']
            state['ema_2'] = self.alpha2 * close + (1 - self.alpha2) * state['ema_2']
        
        state['ema_1_history'].append(state['ema_1'])
        state['ema_2_history'].append(state['ema_2'])
        
        # 需要足够的历史数据
        if len(state['ema_1_history']) < self.period or len(state['ema_2_history']) < self.period2:
            return None
        
        # 计算PPO
        old_ema_1 = state['ema_1_history'][0]
        old_ema_2 = state['ema_2_history'][0]
        
        if old_ema_1 == 0 or old_ema_2 == 0:
            return None
        
        ppo = (state['ema_1'] / old_ema_1 - 1) * abs(state['ema_2'] / old_ema_2 - 1)
        
        # EWM平滑PPO
        if state['ppo_ema'] is None:
            state['ppo_ema'] = ppo
        else:
            state['ppo_ema'] = self.alpha1 * ppo + (1 - self.alpha1) * state['ppo_ema']
        
        return state['ppo_ema']
    
    def reset(self):
        """重置状态"""
        self._states.clear()
