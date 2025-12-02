#!/usr/bin/env python3
"""
MtmVolMean因子 - 动量与成交量变化的复合因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MtmVolMeanFactor(BaseFactor):
    """
    MtmVolMean因子
    
    原始公式:
    close_change = EWM((close / close.shift(n) - 1), n) * 100
    vol_change = EWM((quote_volume / quote_volume.shift(n) - 1), n) * 100
    factor = close_change * vol_change
    
    实现说明:
    结合价格动量和成交量动量的复合指标
    """
    
    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        close = market_data.close
        quote_volume = market_data.quote_volume
        
        if symbol not in self._states:
            self._states[symbol] = {
                'close_history': deque(maxlen=self.period),
                'volume_history': deque(maxlen=self.period),
                'close_change_ema': None,
                'vol_change_ema': None
            }
        
        state = self._states[symbol]
        state['close_history'].append(close)
        state['volume_history'].append(quote_volume)
        
        # 需要足够的历史数据
        if len(state['close_history']) < self.period:
            return None
        
        # 计算动量变化
        old_close = state['close_history'][0]
        old_volume = state['volume_history'][0]
        
        if old_close == 0 or old_volume == 0:
            return None
        
        close_change = (close / old_close - 1)
        vol_change = (quote_volume / old_volume - 1)
        
        # EWM平滑
        if state['close_change_ema'] is None:
            state['close_change_ema'] = close_change
            state['vol_change_ema'] = vol_change
        else:
            state['close_change_ema'] = self.alpha * close_change + (1 - self.alpha) * state['close_change_ema']
            state['vol_change_ema'] = self.alpha * vol_change + (1 - self.alpha) * state['vol_change_ema']
        
        # 计算因子值
        factor = state['close_change_ema'] * state['vol_change_ema'] * 10000
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
