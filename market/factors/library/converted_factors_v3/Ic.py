#!/usr/bin/env python3
"""
Ic因子 - KDJ类因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class IcFactor(BaseFactor):
    """
    Ic因子 - 超买超卖类因子

    原理:
    N1=9
        N2=26
        N3=52
        TS=(MAX(HIGH,N1)+MIN(LOW,N1))/2
        KS=(MAX(HIGH,N2)+MIN(LOW,N2))/2
        SPAN_A=(TS+KS)/2
        SPAN_B=(MAX(HIGH,N3)+MIN(LOW,N3))/2
        在 IC 指标中，SPAN_A 与 SPAN_B 之间的部分称为云。如果价格在
        云上，则说明是上涨趋势（如果 SPAN_A>SPAN_B，则上涨趋势强
        烈；否则上涨趋势较弱）；如果价格在云下，则为下跌趋势（如果
        SPAN_A<SPAN_B，则下跌趋势强烈；否则下跌趋势较弱）。该指
        标的使用方式与移动平均线有许多相似之处，比如较快的线（TS）突
        破较慢的线（KS），价格突破 KS,价格突破云，SPAN_A 突破 SPAN_B
        等。我们产生信号的方式是：如果价格在云上方 SPAN_A>SPAN_B，
        则当价格上穿 KS 时买入；如果价格在云下方且 SPAN_A<SPAN_B，
        则当价格下穿 KS 时卖出。

    实现说明:
    - 类型: KDJ类因子
    - 计算方式: RSV -> K -> D -> J
    - ⚠️  需要验证: 请对照原始公式检查计算逻辑
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 1.0 / 3.0  # com=2
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算

        ⚠️  警告: 此代码为自动生成的模板，需要人工验证！
        """
        current_high = market_data.high
        current_low = market_data.low
        current_close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'highs': deque(maxlen=self.period),
                'lows': deque(maxlen=self.period),
                'k_value': None,
                'd_value': None,
            }
            return None

        state = self._states[symbol]

        state['highs'].append(current_high)
        state['lows'].append(current_low)

        if len(state['highs']) < self.period:
            return None

        # 计算RSV
        max_high = max(state['highs'])
        min_low = min(state['lows'])

        if abs(max_high - min_low) < 1e-8:
            rsv = 50.0
        else:
            rsv = (current_close - min_low) / (max_high - min_low) * 100.0

        # 计算K值
        if state['k_value'] is None:
            state['k_value'] = rsv
        else:
            state['k_value'] = self.alpha * rsv + (1 - self.alpha) * state['k_value']

        # TODO: 根据原始公式调整计算逻辑（可能需要计算D或J）
        return float(state['k_value'])

    def reset(self):
        """重置状态"""
        self._states.clear()
