#!/usr/bin/env python3
"""
Bbw因子 - 复合布林带宽度因子

原始实现逻辑：
结合RSI和布林带宽度变化
close_dif = diff(CLOSE)
up = where(close_dif > 0, close_dif, 0)
down = where(close_dif < 0, abs(close_dif), 0)
rsi = sum(up, n) / (sum(up, n) + sum(down, n)) * 100
median = MA(CLOSE, n)
std = STD(CLOSE, n)
bbw = (std / median).diff(n)
Bbw = abs(bbw) * (CLOSE/CLOSE_n - 1) * rsi
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class BbwFactor(BaseFactor):
    """
    Bbw因子 - 复合布林带宽度因子

    原理：
    结合RSI、布林带宽度变化和价格涨跌幅
    1. 计算RSI
    2. 计算布林带宽度(STD/MA)的N周期变化
    3. 结合价格N周期涨跌幅
    Bbw = abs(bbw_diff) * price_change * rsi

    因子特征：
    - 多维度综合指标
    - 正值：上涨趋势中波动性增加
    - 负值：下跌趋势中波动性增加
    - 绝对值大：趋势强且波动大
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """Bbw增量计算"""
        current_close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=self.period + 1),
                'ups': deque(maxlen=self.period),
                'downs': deque(maxlen=self.period),
                'bbw_values': deque(maxlen=self.period + 1),
                'last_close': None,
            }
            return None

        state = self._states[symbol]

        # 计算价格变化
        if state['last_close'] is not None:
            close_dif = current_close - state['last_close']
            up = close_dif if close_dif > 0 else 0
            down = abs(close_dif) if close_dif < 0 else 0
            state['ups'].append(up)
            state['downs'].append(down)

        state['last_close'] = current_close
        state['closes'].append(current_close)

        if len(state['closes']) < self.period + 1:
            return None

        # 计算RSI
        if len(state['ups']) >= self.period and len(state['downs']) >= self.period:
            sum_up = sum(state['ups'])
            sum_down = sum(state['downs'])
            total = sum_up + sum_down
            if abs(total) < 1e-8:
                rsi = 50.0
            else:
                rsi = (sum_up / total) * 100.0
        else:
            return None

        # 计算布林带宽度
        closes_list = list(state['closes'])[-self.period:]
        median = sum(closes_list) / len(closes_list)
        variance = sum((x - median) ** 2 for x in closes_list) / len(closes_list)
        std = variance ** 0.5

        if abs(median) < 1e-8:
            return 0.0

        bbw = std / median
        state['bbw_values'].append(bbw)

        if len(state['bbw_values']) < self.period + 1:
            return None

        # 计算bbw的N周期变化
        bbw_diff = bbw - state['bbw_values'][0]

        # 计算价格N周期涨跌幅
        close_n_periods_ago = state['closes'][0]
        if abs(close_n_periods_ago) < 1e-8:
            price_change = 0.0
        else:
            price_change = current_close / close_n_periods_ago - 1.0

        # 计算最终因子值
        result = abs(bbw_diff) * price_change * rsi

        return float(result)

    def reset(self):
        self._states.clear()
