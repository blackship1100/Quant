#!/usr/bin/env python3
"""
TSI因子 - True Strength Index
双重移动平均指标，对收盘价差值取移动平均
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class TsiFactor(BaseFactor):
    """TSI因子"""

    def __init__(self, name: str, period: int = 13, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.period_long = 2 * period  # n1 = 2*n
        self.alpha_long = 2.0 / (self.period_long + 1)
        self.alpha_short = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算TSI因子

        公式:
        N1=25, N2=13
        DIFF = CLOSE - REF(CLOSE,1)
        TSI = EMA(EMA(DIFF, N1), N2) / EMA(EMA(ABS(DIFF), N1), N2) * 100
        """
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': None,
                'ema1_diff': None,
                'ema2_diff': None,
                'ema1_abs_diff': None,
                'ema2_abs_diff': None
            }

        state = self._states[symbol]
        close = market_data.close

        if state['prev_close'] is None:
            state['prev_close'] = close
            return None

        # 计算收盘价差值
        diff_close = close - state['prev_close']
        abs_diff_close = abs(diff_close)

        # 第一层EMA (长周期)
        if state['ema1_diff'] is None:
            state['ema1_diff'] = diff_close
            state['ema1_abs_diff'] = abs_diff_close
        else:
            state['ema1_diff'] = self.alpha_long * diff_close + (1 - self.alpha_long) * state['ema1_diff']
            state['ema1_abs_diff'] = self.alpha_long * abs_diff_close + (1 - self.alpha_long) * state['ema1_abs_diff']

        # 第二层EMA (短周期)
        if state['ema2_diff'] is None:
            state['ema2_diff'] = state['ema1_diff']
            state['ema2_abs_diff'] = state['ema1_abs_diff']
        else:
            state['ema2_diff'] = self.alpha_short * state['ema1_diff'] + (1 - self.alpha_short) * state['ema2_diff']
            state['ema2_abs_diff'] = self.alpha_short * state['ema1_abs_diff'] + (1 - self.alpha_short) * state['ema2_abs_diff']

        # 更新前一个收盘价
        state['prev_close'] = close

        # 计算TSI
        if abs(state['ema2_abs_diff']) > 1e-9:
            return (state['ema2_diff'] / state['ema2_abs_diff']) * 100.0

        return None

    def reset(self):
        """重置状态"""
        self._states.clear()
