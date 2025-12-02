#!/usr/bin/env python3
"""
PvtV4因子 - 价格成交量趋势比率

原始公式:
PVT = (close - close.shift(1)) / close.shift(1) * volume
PVT_MA1 = PVT.rolling(n).mean()
PVT_MA2 = PVT.rolling(2*n).mean()
Pvt_v2 = PVT_MA1 - PVT_MA2
factor = PVT / Pvt_v2 - 1

特征:
- 当前PVT相对于双均线差的比率
- 衡量当前值与趋势的偏离
- 去量纲化
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class PvtV4Factor(BaseFactor):
    """
    PvtV4因子 - 价格成交量趋势比率

    计算逻辑:
    1. 计算PVT = (close - close_prev) / close_prev * volume
    2. 计算PVT_MA1 = mean(PVT_n)
    3. 计算PVT_MA2 = mean(PVT_2n)
    4. Pvt_v2 = PVT_MA1 - PVT_MA2
    5. factor = PVT / Pvt_v2 - 1

    参数:
    - period: 滚动窗口周期，默认14
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算PvtV4因子"""
        close = market_data.close
        volume = market_data.volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': None,
                'pvt_queue_short': deque(maxlen=self.period),
                'pvt_queue_long': deque(maxlen=2 * self.period)
            }

        state = self._states[symbol]

        # 第一次调用
        if state['prev_close'] is None:
            state['prev_close'] = close
            return None

        # 计算PVT
        pvt = (close - state['prev_close']) / (state['prev_close'] + self.eps) * volume
        state['pvt_queue_short'].append(pvt)
        state['pvt_queue_long'].append(pvt)
        state['prev_close'] = close

        # 需要足够的数据
        if len(state['pvt_queue_long']) < 2 * self.period:
            return None

        # 计算双均线
        pvt_ma1 = sum(state['pvt_queue_short']) / len(state['pvt_queue_short'])
        pvt_ma2 = sum(state['pvt_queue_long']) / len(state['pvt_queue_long'])

        # 计算Pvt_v2
        pvt_v2 = pvt_ma1 - pvt_ma2

        # 计算因子值
        result = pvt / (pvt_v2 + self.eps) - 1.0

        return result

    def __str__(self) -> str:
        return f"PvtV4({self.period})"
