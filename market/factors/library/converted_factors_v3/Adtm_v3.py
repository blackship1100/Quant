#!/usr/bin/env python3
"""
Adtm_v3因子 - 动态买卖气指标v3
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Adtm_v3Factor(BaseFactor):
    """
    Adtm_v3因子
    
    原始公式:
    DTM = IF(OPEN>REF(OPEN,1), MAX(HIGH-OPEN, OPEN-REF(OPEN,1)), 0)
    DBM = IF(OPEN<REF(OPEN,1), MAX(OPEN-LOW, REF(OPEN,1)-OPEN), 0)
    STM = SUM(DTM, N)
    SBM = SUM(DBM, N)
    Adtm = (STM - SBM) / MAX(STM, SBM)
    signal = close - Adtm
    factor = scale_01(signal, n)
    
    实现说明:
    通过开盘价涨跌幅度衡量人气, 最后与close结合并标准化
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Adtm_v3因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_open': None,
                'dtm_queue': deque(maxlen=self.period),
                'dbm_queue': deque(maxlen=self.period),
                'signal_history': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        if state['prev_open'] is None:
            state['prev_open'] = market_data.open
            return None
        
        # 计算DTM
        if market_data.open > state['prev_open']:
            dtm = max(market_data.high - market_data.open, 
                     market_data.open - state['prev_open'])
        else:
            dtm = 0.0
        
        # 计算DBM
        if market_data.open < state['prev_open']:
            dbm = max(market_data.open - market_data.low,
                     state['prev_open'] - market_data.open)
        else:
            dbm = 0.0
        
        state['dtm_queue'].append(dtm)
        state['dbm_queue'].append(dbm)
        state['prev_open'] = market_data.open
        
        if len(state['dtm_queue']) < self.period:
            return None
        
        # 计算STM和SBM
        stm = sum(state['dtm_queue'])
        sbm = sum(state['dbm_queue'])
        
        # 计算Adtm
        max_val = max(stm, sbm)
        if max_val < 1e-10:
            adtm = 0.0
        else:
            adtm = (stm - sbm) / (max_val + 1e-9)
        
        # signal = close - adtm
        signal = market_data.close - adtm
        state['signal_history'].append(signal)
        
        # scale_01标准化
        if len(state['signal_history']) < 2:
            return 0.0
        
        history = list(state['signal_history'])
        min_s = min(history)
        max_s = max(history)
        
        if abs(max_s - min_s) < 1e-10:
            return 0.0
        
        result = (signal - min_s) / (max_s - min_s + 1e-9)
        return float(result)
    
    def reset(self):
        """重置状态"""
        self._states.clear()
