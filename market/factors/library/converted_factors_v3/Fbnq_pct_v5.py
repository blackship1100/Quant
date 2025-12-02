#!/usr/bin/env python3
"""
Fbnq_pct_v5因子 - Fibonacci Momentum * Volatility
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Fbnq_pct_v5Factor(BaseFactor):
    """
    Fbnq_pct_v5因子
    
    原始公式:
    params = [5, 8, 13, 21, 34, 55, 89]
    Fbnq_mean = sum(EWM(close, span=p) for p in params) / len(params)
    Fbnq_mean = Fbnq_mean.pct_change(n)
    BbwOri = sum(STD(close, n) / MA(close, n) for p in params) / len(params)
    factor = Fbnq_mean * BbwOri
    
    实现说明:
    使用斐波那契数列[5,8,13,21,34,55,89]作为周期
    动量 * 波动率
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.fib_params = [5, 8, 13, 21, 34, 55, 89]
        self.alphas = [2.0 / (p + 1) for p in self.fib_params]
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Fbnq_pct_v5因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'emas': [None] * len(self.fib_params),
                'fbnq_history': deque(maxlen=self.period),
                'close_queue': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        close = market_data.close
        
        state['close_queue'].append(close)
        
        # 计算各个EMA
        fbnq_sum = 0.0
        for i, alpha in enumerate(self.alphas):
            if state['emas'][i] is None:
                state['emas'][i] = close
            else:
                state['emas'][i] = alpha * close + (1 - alpha) * state['emas'][i]
            fbnq_sum += state['emas'][i]
        
        # 计算Fbnq_mean
        fbnq_mean = fbnq_sum / len(self.fib_params)
        state['fbnq_history'].append(fbnq_mean)
        
        if len(state['fbnq_history']) < self.period or len(state['close_queue']) < self.period:
            return None
        
        # 计算pct_change
        fbnq_old = state['fbnq_history'][0]
        if abs(fbnq_old) < 1e-10:
            momentum = 0.0
        else:
            momentum = (fbnq_mean - fbnq_old) / fbnq_old
        
        # 计算BbwOri (波动率)
        close_list = list(state['close_queue'])
        mean_close = sum(close_list) / len(close_list)
        
        if len(close_list) < 2:
            return None
        
        # 计算标准差
        variance = sum((x - mean_close) ** 2 for x in close_list) / len(close_list)
        std = variance ** 0.5
        
        if abs(mean_close) < 1e-10:
            bbw = 0.0
        else:
            bbw = std / mean_close
        
        # 动量 * 波动率
        result = momentum * bbw
        return float(result)
    
    def reset(self):
        """重置状态"""
        self._states.clear()
