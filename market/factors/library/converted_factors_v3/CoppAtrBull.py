#!/usr/bin/env python3
"""
CoppAtrBull因子 - Coppock ATR Bull Composite (Coppock-ATR-多头组合指标)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class CoppAtrBullFactor(BaseFactor):
    """
    CoppAtrBull因子

    原始公式:
    RC = 100 * ((CLOSE - REF(CLOSE, N)) / REF(CLOSE, N) + (CLOSE - REF(CLOSE, 2*N)) / REF(CLOSE, 2*N))
    RC_mean = MA(RC, N)
    
    TR = MAX(HIGH - LOW, ABS(HIGH - REF(CLOSE, 1)), ABS(LOW - REF(CLOSE, 1)))
    ATR = MA(TR, N) / MA(CLOSE, N)
    
    taker_buy_ma = MA(taker_buy_quote_asset_volume / MA(quote_volume, N), N) * 100
    
    Factor = RC_mean * ATR * taker_buy_ma

    实现说明:
    结合Coppock曲线、ATR波动率和主动买入比率的复合指标
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        close = market_data.close
        high = market_data.high
        low = market_data.low
        volume = market_data.volume
        quote_volume = market_data.quote_volume
        taker_buy_quote = getattr(market_data, 'taker_buy_quote_asset_volume', None)

        if None in (close, high, low, volume, quote_volume) or close <= 0:
            return None

        # 如果没有taker_buy数据，返回None
        if taker_buy_quote is None:
            return None

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_history': deque(maxlen=2 * self.period),
                'prev_close': close,
                'tr_history': deque(maxlen=self.period),
                'rc_history': deque(maxlen=self.period),
                'quote_volume_history': deque(maxlen=self.period),
                'taker_buy_ratio_history': deque(maxlen=self.period)
            }
            state = self._states[symbol]
            state['close_history'].append(close)
            return None

        state = self._states[symbol]

        # 计算TR
        c1 = high - low
        c2 = abs(high - state['prev_close'])
        c3 = abs(low - state['prev_close'])
        tr = max(c1, c2, c3)

        state['prev_close'] = close
        state['close_history'].append(close)
        state['tr_history'].append(tr)
        state['quote_volume_history'].append(quote_volume)

        # 需要至少2*period数据
        if len(state['close_history']) < 2 * self.period:
            return None

        # 计算RC
        ref_n = state['close_history'][-self.period-1] if len(state['close_history']) > self.period else state['close_history'][0]
        ref_2n = state['close_history'][0]

        if ref_n == 0 or ref_2n == 0:
            return None

        rc = 100 * ((close - ref_n) / ref_n + (close - ref_2n) / ref_2n)
        state['rc_history'].append(rc)

        if len(state['rc_history']) < self.period:
            return None

        # 计算RC_mean
        rc_mean = sum(state['rc_history']) / len(state['rc_history'])

        # 计算ATR
        atr_raw = sum(state['tr_history']) / len(state['tr_history'])
        median_close = sum(list(state['close_history'])[-self.period:]) / self.period
        if median_close == 0:
            return None
        atr = atr_raw / median_close

        # 计算主动买入比率
        vma = sum(state['quote_volume_history']) / len(state['quote_volume_history'])
        if vma == 0:
            return None

        taker_buy_ratio = (taker_buy_quote / vma) * 100
        state['taker_buy_ratio_history'].append(taker_buy_ratio)

        if len(state['taker_buy_ratio_history']) < self.period:
            return None

        taker_buy_mean = sum(state['taker_buy_ratio_history']) / len(state['taker_buy_ratio_history'])

        # 计算最终因子
        result = rc_mean * atr * taker_buy_mean

        return result

    def reset(self):
        """重置状态"""
        self._states.clear()
