#!/usr/bin/env python3
"""
KdjdK因子 - KDJ类因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class KdjdKFactor(BaseFactor):
    """
    KdjdK因子 - 超买超卖类因子

    原理:
    N=20
        M=60
        LOW_N=MIN(LOW,N)
        HIGH_N=MAX(HIGH,N)
        Stochastics=(CLOSE-LOW_N)/(HIGH_N-LOW_N)*100
        Stochastics_LOW=MIN(Stochastics,M)
        Stochastics_HIGH=MAX(Stochastics,M)
        Stochastics_DOUBLE=(Stochastics-Stochastics_LOW)/(Stochastics_HIGH-Stochastics_LOW)*100
        K=SMA(Stochastics_DOUBLE,3,1)
        D=SMA(K,3,1)
        KDJD 可以看作 KDJ 的变形。KDJ 计算过程中的变量 Stochastics 用
        来衡量收盘价位于最近 N 天最高价和最低价之间的位置。而 KDJD 计
        算过程中的 Stochastics_DOUBLE 可以用来衡量 Stochastics 在最近
        N 天的 Stochastics 最大值与最小值之间的位置。我们这里将其用作
        动量指标。当 D 上穿 70/下穿 30 时，产生买入/卖出信号。

    实现说明:
    - 类型: KDJ类因子
    - 计算方式: RSV -> K -> D -> J
    - ⚠️  需要验证: 请对照原始公式检查计算逻辑
    """

    def __init__(self, name: str, period: int = 20, **params):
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
