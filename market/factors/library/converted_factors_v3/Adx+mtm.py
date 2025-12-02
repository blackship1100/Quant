#!/usr/bin/env python3
"""
Adx+mtm因子 - ADX正向指标与动量的乘积
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class AdxPlusMtmFactor(BaseFactor):
    """
    Adx+mtm因子
    
    原始公式:
    max_high = max(high - high.shift(1), 0)
    max_low = max(low.shift(1) - low, 0)
    XPDM = max_high if max_high > max_low else 0
    PDM = SUM(XPDM, n)
    TR = max(abs(high - low), abs(high - close.shift(1)), abs(low - close.shift(1)))
    TR_sum = SUM(TR, n)
    DI+ = PDM / TR_sum
    mtm = MEAN((close / close.shift(n) - 1), n)
    factor = DI+ * mtm
    
    实现说明:
    结合ADX的DI+指标和价格动量
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        high = market_data.high
        low = market_data.low
        close = market_data.close
        
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_high': None,
                'prev_low': None,
                'prev_close': None,
                'pdm_buffer': deque(maxlen=self.period),
                'tr_buffer': deque(maxlen=self.period),
                'close_buffer': deque(maxlen=self.period),
                'mtm_buffer': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        # 需要前一个值
        if state['prev_high'] is None:
            state['prev_high'] = high
            state['prev_low'] = low
            state['prev_close'] = close
            return None
        
        # 计算max_high和max_low
        max_high = max(high - state['prev_high'], 0)
        max_low = max(state['prev_low'] - low, 0)
        
        # 计算XPDM
        xpdm = max_high if max_high > max_low else 0
        
        # 计算TR
        c1 = abs(high - low)
        c2 = abs(high - state['prev_close'])
        c3 = abs(low - state['prev_close'])
        tr = max(c1, c2, c3)
        
        # 添加到buffer
        state['pdm_buffer'].append(xpdm)
        state['tr_buffer'].append(tr)
        state['close_buffer'].append(close)
        
        # 需要足够数据
        if len(state['pdm_buffer']) < self.period:
            state['prev_high'] = high
            state['prev_low'] = low
            state['prev_close'] = close
            return None
        
        # 计算PDM和TR_sum
        pdm = sum(state['pdm_buffer'])
        tr_sum = sum(state['tr_buffer'])
        
        if tr_sum == 0:
            state['prev_high'] = high
            state['prev_low'] = low
            state['prev_close'] = close
            return None
        
        # 计算DI+
        di_plus = pdm / tr_sum
        
        # 计算mtm
        old_close = state['close_buffer'][0]
        if old_close == 0:
            state['prev_high'] = high
            state['prev_low'] = low
            state['prev_close'] = close
            return None
        
        mtm_val = close / old_close - 1
        state['mtm_buffer'].append(mtm_val)
        
        if len(state['mtm_buffer']) < self.period:
            mtm = sum(state['mtm_buffer']) / len(state['mtm_buffer'])
        else:
            mtm = sum(state['mtm_buffer']) / self.period
        
        # 更新状态
        state['prev_high'] = high
        state['prev_low'] = low
        state['prev_close'] = close
        
        # 计算因子值
        factor = di_plus * mtm
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
