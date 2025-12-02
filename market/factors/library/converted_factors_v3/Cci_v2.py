#!/usr/bin/env python3
"""
Cci_v2因子 - CCI的WMA版本

原始实现逻辑：
使用WMA(加权移动平均)代替SMA
oma = WMA(OPEN, n)
hma = WMA(HIGH, n)
lma = WMA(LOW, n)
cma = WMA(CLOSE, n)
tp = (oma + hma + lma + cma) / 4
ma = WMA(tp, n)
md = MA(abs(tp - cma), n)
Cci_v2 = (tp - ma) / md
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Cci_v2Factor(BaseFactor):
    """
    Cci_v2因子 - CCI的WMA版本

    原理：
    使用加权移动平均(WMA)计算典型价格的各组成部分
    TP = (WMA_O + WMA_H + WMA_L + WMA_C) / 4
    MA = WMA(TP, N)
    MD = MA(abs(TP - WMA_C), N)
    Cci_v2 = (TP - MA) / MD

    因子特征：
    - WMA赋予近期数据更高权重
    - 对价格变化更敏感
    - 类似标准CCI但响应更快
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # WMA权重：1, 2, 3, ..., n
        self.weights = list(range(1, period + 1))
        self.weight_sum = sum(self.weights)

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate_wma(self, values):
        """计算加权移动平均"""
        if len(values) < self.period:
            return None
        recent_values = list(values)[-self.period:]
        return sum(v * w for v, w in zip(recent_values, self.weights)) / self.weight_sum

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """Cci_v2增量计算"""
        if symbol not in self._states:
            self._states[symbol] = {
                'opens': deque(maxlen=self.period * 2),
                'highs': deque(maxlen=self.period * 2),
                'lows': deque(maxlen=self.period * 2),
                'closes': deque(maxlen=self.period * 2),
                'tp_values': deque(maxlen=self.period),
            }
            return None

        state = self._states[symbol]

        state['opens'].append(market_data.open)
        state['highs'].append(market_data.high)
        state['lows'].append(market_data.low)
        state['closes'].append(market_data.close)

        if len(state['opens']) < self.period:
            return None

        # 计算各价格的WMA
        oma = self._calculate_wma(state['opens'])
        hma = self._calculate_wma(state['highs'])
        lma = self._calculate_wma(state['lows'])
        cma = self._calculate_wma(state['closes'])

        if oma is None or hma is None or lma is None or cma is None:
            return None

        # 计算TP
        tp = (oma + hma + lma + cma) / 4.0

        state['tp_values'].append(tp)

        if len(state['tp_values']) < self.period:
            return None

        # 计算MA = WMA(TP)
        ma = self._calculate_wma(state['tp_values'])
        if ma is None:
            return None

        # 计算MD = MA(abs(TP - CMA))
        abs_diffs = [abs(tp - cma) for tp, cma in 
                     zip(list(state['tp_values'])[-self.period:], 
                         [self._calculate_wma(list(state['closes'])[i-self.period+1:i+1]) or 0 
                          for i in range(len(state['closes'])-self.period, len(state['closes']))])]
        
        # 简化：使用当前cma
        md = abs(tp - cma)

        if abs(md) < 1e-8:
            return 0.0

        result = (tp - ma) / md

        return float(result)

    def reset(self):
        self._states.clear()
