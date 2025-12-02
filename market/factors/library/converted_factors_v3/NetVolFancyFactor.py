#!/usr/bin/env python3
"""
NetVolFancy因子 - 资金净流入/流出模拟

原始公式:
ret_sign = sign(close.pct_change())
factor = (ret_sign * volume).rolling(n).sum()

特征:
- 使用收益率符号加权成交量
- 模拟资金净流入净流出
- 正值表示资金流入，负值表示流出
"""

from collections import deque
from typing import Optional, Dict, Any
import math
from market.factors.base import BaseFactor
from events import KlineEvent


class NetVolFancyFactor(BaseFactor):
    """
    NetVolFancy因子 - 资金净流入/流出模拟

    计算逻辑:
    1. 计算收益率符号 ret_sign = sign(close - close_prev)
    2. 计算加权成交量 = ret_sign * volume
    3. factor = sum(加权成交量_n)

    参数:
    - period: 滚动窗口周期，默认14
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算NetVolFancy因子"""
        close = market_data.close
        volume = market_data.volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': None,
                'weighted_volume_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 第一次调用
        if state['prev_close'] is None:
            state['prev_close'] = close
            return None

        # 计算收益率符号
        ret = close - state['prev_close']
        if ret > 0:
            ret_sign = 1.0
        elif ret < 0:
            ret_sign = -1.0
        else:
            ret_sign = 0.0

        # 计算加权成交量
        weighted_volume = ret_sign * volume
        state['weighted_volume_queue'].append(weighted_volume)

        # 更新prev_close
        state['prev_close'] = close

        # 需要足够的数据
        if len(state['weighted_volume_queue']) < self.period:
            return None

        # 计算因子值 - 加权成交量的累计和
        result = sum(state['weighted_volume_queue'])

        return result

    def __str__(self) -> str:
        return f"NetVolFancy({self.period})"
