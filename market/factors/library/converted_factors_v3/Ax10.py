#!/usr/bin/env python3
"""
Ax10因子 - 综合动量、波动率和主动买入因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Ax10Factor(BaseFactor):
    """
    Ax10因子
    
    原始公式:
    ts = (high + low) / 2
    close_ma = MA(ts, n)
    tma = MA(close_ma, n)
    mtm = close / tma - 1
    mtm_mean = MA(mtm, n)
    atr = MA(TR, n)
    avg_price = MA(close, n)
    wd_atr = atr / avg_price
    vma = MA(quote_volume, n)
    taker_buy_ma = (taker_buy_quote_asset_volume / vma) * 100
    taker_buy_mean = MA(taker_buy_ma, n)
    factor = mtm_mean * wd_atr * taker_buy_mean * 100000000
    
    实现说明:
    结合动量、波动率和主动买入的综合因子
    """
    
    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        high = market_data.high
        low = market_data.low
        close = market_data.close
        quote_volume = market_data.quote_volume
        taker_buy_quote = market_data.taker_buy_quote_asset_volume
        
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': None,
                'ts_buffer': deque(maxlen=self.period),
                'close_ma_buffer': deque(maxlen=self.period),
                'mtm_buffer': deque(maxlen=self.period),
                'tr_buffer': deque(maxlen=self.period),
                'close_buffer': deque(maxlen=self.period),
                'volume_buffer': deque(maxlen=self.period),
                'taker_buy_ma_buffer': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        # 计算ts
        ts = (high + low) / 2
        state['ts_buffer'].append(ts)
        
        if len(state['ts_buffer']) < self.period:
            state['prev_close'] = close
            state['close_buffer'].append(close)
            state['volume_buffer'].append(quote_volume)
            return None
        
        # 计算close_ma
        close_ma = sum(state['ts_buffer']) / self.period
        state['close_ma_buffer'].append(close_ma)
        
        if len(state['close_ma_buffer']) < self.period:
            state['prev_close'] = close
            state['close_buffer'].append(close)
            state['volume_buffer'].append(quote_volume)
            return None
        
        # 计算tma
        tma = sum(state['close_ma_buffer']) / self.period
        
        if tma == 0:
            return None
        
        # 计算mtm
        mtm = close / tma - 1
        state['mtm_buffer'].append(mtm)
        
        # 计算TR
        if state['prev_close'] is not None:
            c1 = high - low
            c2 = abs(high - state['prev_close'])
            c3 = abs(low - state['prev_close'])
            tr = max(c1, c2, c3)
            state['tr_buffer'].append(tr)
        
        state['prev_close'] = close
        state['close_buffer'].append(close)
        state['volume_buffer'].append(quote_volume)
        
        if len(state['mtm_buffer']) < self.period or len(state['tr_buffer']) < self.period:
            return None
        
        # 计算mtm_mean
        mtm_mean = sum(state['mtm_buffer']) / self.period
        
        # 计算atr和avg_price
        atr = sum(state['tr_buffer']) / self.period
        avg_price = sum(state['close_buffer']) / self.period
        
        if avg_price == 0:
            return None
        
        # 计算wd_atr
        wd_atr = atr / avg_price
        
        # 计算vma
        vma = sum(state['volume_buffer']) / self.period
        
        if vma == 0:
            return None
        
        # 计算taker_buy_ma
        taker_buy_ma = (taker_buy_quote / vma) * 100
        state['taker_buy_ma_buffer'].append(taker_buy_ma)
        
        if len(state['taker_buy_ma_buffer']) < self.period:
            return None
        
        # 计算taker_buy_mean
        taker_buy_mean = sum(state['taker_buy_ma_buffer']) / self.period
        
        # 计算最终因子
        factor = mtm_mean * wd_atr * taker_buy_mean * 100000000
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
