#!/usr/bin/env python3
"""
CoppMinRoute因子 - 最短路径归一化因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class CoppMinRouteFactor(BaseFactor):
    """
    CoppMinRoute因子 - 最短路径归一化与涨跌幅比率

    原始公式:
    route_1 = (high - open) + (high - low) + (close - low)
    route_2 = (open - low) + (high - low) + (high - close)
    min_route = min(route_1, route_2) / open  # 最短路径归一化
    RC = 100 * (close / close.shift(n) - 1 + close / close.shift(2*n) - 1)
    RC_ema = RC.ewm(n, adjust=False).mean()
    min_route_ema = min_route.ewm(n, adjust=False).mean()
    CoppMinRoute = RC_ema / (min_route_ema + eps)

    实现说明:
    - 计算两条价格路径，取最短路径
    - 计算多周期涨跌幅RC
    - 对两者分别进行EMA平滑
    - 返回RC与min_route的比率
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算CoppMinRoute因子"""
        open_price = market_data.open
        high = market_data.high
        low = market_data.low
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=2 * self.period + 1),
                'rc_ema': None,
                'min_route_ema': None
            }

        state = self._states[symbol]
        state['closes'].append(close)

        # 计算最短路径
        route_1 = (high - open_price) + (high - low) + (close - low)
        route_2 = (open_price - low) + (high - low) + (high - close)
        min_route = min(route_1, route_2) / (open_price + 1e-10)

        # 更新min_route的EMA
        if state['min_route_ema'] is None:
            state['min_route_ema'] = min_route
        else:
            state['min_route_ema'] = self.alpha * min_route + (1 - self.alpha) * state['min_route_ema']

        # 计算RC (需要n和2n周期的历史数据)
        if len(state['closes']) < 2 * self.period + 1:
            return None

        closes_list = list(state['closes'])
        close_n = closes_list[-(self.period + 1)]
        close_2n = closes_list[0]

        rc = 100 * ((close / (close_n + 1e-10) - 1) + (close / (close_2n + 1e-10) - 1))

        # 更新RC的EMA
        if state['rc_ema'] is None:
            state['rc_ema'] = rc
        else:
            state['rc_ema'] = self.alpha * rc + (1 - self.alpha) * state['rc_ema']

        # 计算最终结果
        if abs(state['min_route_ema']) < 1e-10:
            return 0.0

        result = state['rc_ema'] / (state['min_route_ema'] + 1e-10)
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
