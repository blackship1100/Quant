#!/usr/bin/env python3
"""
Pac因子 - RSI类因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class PacFactor(BaseFactor):
    """
    Pac因子 - 动量类因子

    原理:
    N1=20
        N2=20
        UPPER=SMA(HIGH,N1,1)
        LOWER=SMA(LOW,N2,1)
        用最高价和最低价的移动平均来构造价格变化的通道，如果价格突破
        上轨则做多，突破下轨则做空。

    实现说明:
    - 类型: RSI类因子
    - 计算方式: 分离上涨/下跌，分别计算EMA
    - ⚠️  需要验证: 请对照原始公式检查计算逻辑是否正确
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (self.period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算

        ⚠️  警告: 此代码为自动生成的模板，需要人工验证！
        """
        current_price = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'last_close': current_price,
                'avg_up': None,
                'avg_down': None,
                'count': 0
            }
            return None

        state = self._states[symbol]

        # 计算价格变化
        diff = current_price - state['last_close']
        state['last_close'] = current_price

        # 分离上涨和下跌
        up = max(diff, 0.0)
        down = max(-diff, 0.0)

        # 更新EMA
        if state['avg_up'] is None:
            state['avg_up'] = up
            state['avg_down'] = down
            state['count'] = 1
            return None
        else:
            state['avg_up'] = self.alpha * up + (1 - self.alpha) * state['avg_up']
            state['avg_down'] = self.alpha * down + (1 - self.alpha) * state['avg_down']
            state['count'] += 1

        if state['count'] < self.period:
            return None

        # TODO: 根据原始公式调整计算逻辑
        denominator = state['avg_up'] + state['avg_down']
        if denominator == 0:
            return 0.5

        result = state['avg_up'] / denominator
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
