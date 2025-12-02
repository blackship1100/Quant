#!/usr/bin/env python3
"""
Mssi因子 - KDJ类因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MssiFactor(BaseFactor):
    """
    Mssi因子 - 超买超卖类因子

    原理:
    取一段时间内的平均最大回撤和平均最大反向回撤中的最大值构成市场情绪平稳度指数
        Market Sentiment Stability Index
        指标越小，说明趋势性越强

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
