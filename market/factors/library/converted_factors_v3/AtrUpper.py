#!/usr/bin/env python3
"""
AtrUpper因子 - ATR上轨

原始实现逻辑：
TR = max(HIGH-LOW, abs(HIGH-CLOSE_1), abs(LOW-CLOSE_1))
ATR = EMA(TR, alpha=1/n)
LOW_MIN = min(LOW, n/2)
AtrUpper = (LOW_MIN + 3*ATR) / MA(CLOSE, n)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class AtrUpperFactor(BaseFactor):
    """
    AtrUpper因子 - 基于ATR的上轨指标

    原理：
    计算ATR的上轨位置相对于均价的比率
    TR = max(H-L, abs(H-C1), abs(L-C1))
    ATR = EMA(TR, alpha=1/N)
    LOW_MIN = MIN(LOW, N/2)
    MA_CLOSE = MA(CLOSE, N)
    AtrUpper = (LOW_MIN + 3*ATR) / MA_CLOSE

    因子特征：
    - 动态支撑位指标
    - 值 > 1: 支撑位在均价上方
    - 值 < 1: 支撑位在均价下方
    - 可用于止损位设置
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.half_period = max(int(period / 2), 1)
        self.alpha_atr = 1.0 / period

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """AtrUpper增量计算"""
        if symbol not in self._states:
            self._states[symbol] = {
                'last_close': None,
                'atr_ema': None,
                'lows': deque(maxlen=self.half_period),
                'closes': deque(maxlen=self.period),
                'count': 0,
            }
            return None

        state = self._states[symbol]

        # 计算TR
        if state['last_close'] is not None:
            c1 = market_data.high - market_data.low
            c2 = abs(market_data.high - state['last_close'])
            c3 = abs(market_data.low - state['last_close'])
            tr = max(c1, c2, c3)

            # 更新ATR
            if state['atr_ema'] is None:
                state['atr_ema'] = tr
            else:
                state['atr_ema'] = self.alpha_atr * tr + (1 - self.alpha_atr) * state['atr_ema']

        state['last_close'] = market_data.close
        state['lows'].append(market_data.low)
        state['closes'].append(market_data.close)
        state['count'] += 1

        if state['count'] < self.period or state['atr_ema'] is None:
            return None

        # 计算LOW_MIN
        low_min = min(state['lows'])

        # 计算MA_CLOSE
        ma_close = sum(state['closes']) / len(state['closes'])

        if abs(ma_close) < 1e-8:
            return 0.0

        # 计算AtrUpper
        result = (low_min + 3.0 * state['atr_ema']) / ma_close

        return float(result)

    def reset(self):
        self._states.clear()
