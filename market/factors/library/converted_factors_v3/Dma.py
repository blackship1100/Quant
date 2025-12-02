#!/usr/bin/env python3
"""
Dma因子 - 动态移动平均

原始实现逻辑：
atr = ATR(high, low, close, n)
atr_x = atr / sum(atr, n)
ma_short = MA(close, n)
ma_long = MA(close, 2*n)
ma_dif = ma_short - ma_long
dma = (ma_dif / sum(abs(ma_dif), 2*n)) + 1
Dma = dma * (1 + atr_x)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class DmaFactor(BaseFactor):
    """
    Dma因子 - 动态移动平均指标

    原理：
    结合ATR和双均线系统
    1. 计算ATR的归一化值
    2. 计算短期和长期MA的差值
    3. 归一化MA差值
    4. 结合ATR调整

    因子特征：
    - 综合趋势和波动性
    - 值 > 1: 上升趋势
    - 值 < 1: 下降趋势
    - ATR高时放大信号
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.long_period = 2 * period

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """Dma增量计算"""
        if symbol not in self._states:
            self._states[symbol] = {
                'last_close': None,
                'tr_values': deque(maxlen=self.period),
                'atr_values': deque(maxlen=self.period),
                'closes_short': deque(maxlen=self.period),
                'closes_long': deque(maxlen=self.long_period),
                'ma_dif_values': deque(maxlen=self.long_period),
            }
            return None

        state = self._states[symbol]

        # 计算TR
        if state['last_close'] is not None:
            c1 = market_data.high - market_data.low
            c2 = abs(market_data.high - state['last_close'])
            c3 = abs(market_data.low - state['last_close'])
            tr = max(c1, c2, c3)
            state['tr_values'].append(tr)

        state['last_close'] = market_data.close
        state['closes_short'].append(market_data.close)
        state['closes_long'].append(market_data.close)

        if len(state['tr_values']) < self.period:
            return None

        # 计算ATR
        atr = sum(state['tr_values']) / len(state['tr_values'])
        state['atr_values'].append(atr)

        if len(state['atr_values']) < self.period:
            return None

        # 计算atr_x
        atr_sum = sum(state['atr_values'])
        if abs(atr_sum) < 1e-8:
            atr_x = 0.0
        else:
            atr_x = atr / atr_sum

        # 计算MA
        if len(state['closes_long']) < self.long_period:
            return None

        ma_short = sum(state['closes_short']) / len(state['closes_short'])
        ma_long = sum(state['closes_long']) / len(state['closes_long'])
        ma_dif = ma_short - ma_long
        state['ma_dif_values'].append(ma_dif)

        if len(state['ma_dif_values']) < self.long_period:
            return None

        # 计算dma
        abs_ma_dif_sum = sum(abs(x) for x in state['ma_dif_values'])
        if abs(abs_ma_dif_sum) < 1e-8:
            dma = 1.0
        else:
            dma = (ma_dif / abs_ma_dif_sum) + 1.0

        # 计算最终因子值
        result = dma * (1.0 + atr_x)

        return float(result)

    def reset(self):
        self._states.clear()
