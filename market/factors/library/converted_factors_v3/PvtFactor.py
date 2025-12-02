#!/usr/bin/env python3
"""
Pvt因子 - 价格成交量趋势 (Price Volume Trend)

原始公式:
PVT = (close - close.shift(1)) / close.shift(1) * volume
PVT_MA = PVT.rolling(n).mean()
PVT_SIGNAL = PVT / PVT_MA - 1
factor = PVT_SIGNAL.rolling(n).sum()

特征:
- 价格变化率加权的成交量
- 相对于均值的偏离
- 累计和衡量趋势
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class PvtFactor(BaseFactor):
    """
    Pvt因子 - 价格成交量趋势

    计算逻辑:
    1. 计算PVT = (close - close_prev) / close_prev * volume
    2. 计算PVT的n期均值
    3. 计算PVT_SIGNAL = PVT / PVT_MA - 1
    4. factor = sum(PVT_SIGNAL_n)

    参数:
    - period: 滚动窗口周期，默认14
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Pvt因子"""
        close = market_data.close
        volume = market_data.volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': None,
                'pvt_queue': deque(maxlen=self.period),
                'pvt_signal_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 第一次调用
        if state['prev_close'] is None:
            state['prev_close'] = close
            return None

        # 计算PVT
        pvt = (close - state['prev_close']) / (state['prev_close'] + self.eps) * volume
        state['pvt_queue'].append(pvt)
        state['prev_close'] = close

        # 需要足够的PVT数据
        if len(state['pvt_queue']) < self.period:
            return None

        # 计算PVT_MA
        pvt_ma = sum(state['pvt_queue']) / len(state['pvt_queue'])

        # 计算PVT_SIGNAL
        pvt_signal = pvt / (pvt_ma + self.eps) - 1.0
        state['pvt_signal_queue'].append(pvt_signal)

        # 需要足够的SIGNAL数据
        if len(state['pvt_signal_queue']) < self.period:
            return None

        # 计算因子值 - SIGNAL的累计和
        result = sum(state['pvt_signal_queue'])

        return result

    def __str__(self) -> str:
        return f"Pvt({self.period})"
