#!/usr/bin/env python3
"""
Damaov10因子 - 复合动量指标
结合RC、BBW和ATR的复合指标
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Damaov10Factor(BaseFactor):
    """Damaov10因子"""

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算Damaov10因子

        公式:
        RC = 100 * ((CLOSE - REF(CLOSE,N))/REF(CLOSE,N) + (CLOSE - REF(CLOSE,2*N))/REF(CLOSE,2*N))
        RC_MEAN = MA(RC, N)
        MEDIAN = MA(CLOSE, N)
        STD = STD(CLOSE, N)
        Z_SCORE = ABS(CLOSE - MEDIAN) / STD
        M = MA(Z_SCORE, N)
        BBW = STD * M * 2 / MEDIAN
        BBW_MEAN = MA(BBW, N)
        TR = MAX(HIGH-LOW, ABS(HIGH-REF(CLOSE,1)), ABS(LOW-REF(CLOSE,1)))
        ATR = MA(TR, N) / MEDIAN
        Factor = RC_MEAN * BBW_MEAN * ATR
        """
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=2 * self.period),
                'rc_queue': deque(maxlen=self.period),
                'z_score_queue': deque(maxlen=self.period),
                'bbw_queue': deque(maxlen=self.period),
                'tr_queue': deque(maxlen=self.period),
                'prev_close': None
            }

        state = self._states[symbol]
        close = market_data.close
        high = market_data.high
        low = market_data.low

        state['close_queue'].append(close)

        if len(state['close_queue']) < 2 * self.period:
            state['prev_close'] = close
            return None

        # 计算RC
        close_n = state['close_queue'][-self.period - 1]
        close_2n = state['close_queue'][0]
        if close_n > 1e-9 and close_2n > 1e-9:
            rc = 100.0 * ((close - close_n) / close_n + (close - close_2n) / close_2n)
        else:
            rc = 0.0

        state['rc_queue'].append(rc)

        # 计算MEDIAN和STD
        recent_closes = list(state['close_queue'])[-self.period:]
        median = sum(recent_closes) / len(recent_closes)
        variance = sum((x - median) ** 2 for x in recent_closes) / len(recent_closes)
        std = variance ** 0.5

        if std < 1e-9:
            std = 1e-9

        # 计算Z_SCORE
        z_score = abs(close - median) / std
        state['z_score_queue'].append(z_score)

        # 计算BBW
        if len(state['z_score_queue']) >= self.period:
            m = sum(state['z_score_queue']) / len(state['z_score_queue'])
            bbw = (std * m * 2.0) / median if median > 1e-9 else 0.0
            state['bbw_queue'].append(bbw)

        # 计算TR
        if state['prev_close'] is not None:
            c1 = high - low
            c2 = abs(high - state['prev_close'])
            c3 = abs(low - state['prev_close'])
            tr = max(c1, c2, c3)
            state['tr_queue'].append(tr)

        state['prev_close'] = close

        if len(state['rc_queue']) < self.period or len(state['bbw_queue']) < self.period or len(state['tr_queue']) < self.period:
            return None

        # 计算各均值
        rc_mean = sum(state['rc_queue']) / len(state['rc_queue'])
        bbw_mean = sum(state['bbw_queue']) / len(state['bbw_queue'])
        atr = sum(state['tr_queue']) / len(state['tr_queue'])
        atr = atr / median if median > 1e-9 else 0.0

        # 计算最终因子
        return rc_mean * bbw_mean * atr

    def reset(self):
        """重置状态"""
        self._states.clear()
