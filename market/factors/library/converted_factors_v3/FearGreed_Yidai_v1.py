#!/usr/bin/env python3
"""
FearGreed_Yidai_v1因子 - Fear & Greed Indicator
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class FearGreed_Yidai_v1Factor(BaseFactor):
    """
    FearGreed_Yidai_v1因子
    
    原始公式:
    1. 计算TR并标准化: STR = TR / SMA(close, n)
    2. 多空振幅分离: trUp/trDn
    3. 快慢WMA: wmatrUp1/2, wmatrDn1/2
    4. 一阶导: fastDiff, slowDiff
    5. 二阶导: FastMinusSlow
    6. 最终WMA平滑
    
    实现说明:
    使用WMA加权移动平均, 计算二阶导数表示加速度
    关键特征: 多层次的平滑和差分
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _wma(self, queue):
        """计算加权移动平均"""
        n = len(queue)
        if n == 0:
            return 0.0
        weights = list(range(1, n + 1))
        weighted_sum = sum(val * w for val, w in zip(queue, weights))
        return weighted_sum / sum(weights)
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算FearGreed_Yidai_v1因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': None,
                'close_queue': deque(maxlen=self.period),
                'str_up_queue': deque(maxlen=2 * self.period),
                'str_dn_queue': deque(maxlen=2 * self.period),
                'fast_diff_queue': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        # 计算TR
        c1 = market_data.high - market_data.low
        c2 = abs(market_data.high - market_data.close)
        c3 = abs(market_data.low - market_data.close)
        tr = max(c1, c2, c3)
        
        state['close_queue'].append(market_data.close)
        
        if len(state['close_queue']) < self.period:
            return None
        
        # 计算SMA(close)
        sma_close = sum(state['close_queue']) / len(state['close_queue'])
        
        if abs(sma_close) < 1e-10:
            return None
        
        # 标准化TR
        str_val = tr / sma_close
        
        # 多空振幅分离
        if state['prev_close'] is not None:
            if market_data.close > state['prev_close']:
                tr_up = str_val
                tr_dn = 0.0
            elif market_data.close < state['prev_close']:
                tr_up = 0.0
                tr_dn = str_val
            else:
                tr_up = 0.0
                tr_dn = 0.0
        else:
            tr_up = 0.0
            tr_dn = 0.0
        
        state['str_up_queue'].append(tr_up)
        state['str_dn_queue'].append(tr_dn)
        state['prev_close'] = market_data.close
        
        if len(state['str_up_queue']) < 2 * self.period:
            return None
        
        # 计算快慢WMA
        wma_tr_up1 = self._wma(list(state['str_up_queue'])[-self.period:])
        wma_tr_dn1 = self._wma(list(state['str_dn_queue'])[-self.period:])
        wma_tr_up2 = self._wma(list(state['str_up_queue']))
        wma_tr_dn2 = self._wma(list(state['str_dn_queue']))
        
        # 一阶导
        fast_diff = wma_tr_up1 - wma_tr_dn1
        slow_diff = wma_tr_up2 - wma_tr_dn2
        
        # 二阶导
        fast_minus_slow = fast_diff - slow_diff
        state['fast_diff_queue'].append(fast_minus_slow)
        
        if len(state['fast_diff_queue']) < self.period:
            return None
        
        # 最终WMA平滑
        result = self._wma(list(state['fast_diff_queue']))
        return float(result)
    
    def reset(self):
        """重置状态"""
        self._states.clear()
