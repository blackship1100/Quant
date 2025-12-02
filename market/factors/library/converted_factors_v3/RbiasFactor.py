#!/usr/bin/env python3
"""
Rbias因子 - 乖离率变化率

原始公式:
ma = close.rolling(n).mean()
factor = (close / ma) / (close.shift(1) / ma.shift(1)) - 1

特征:
- 当前乖离率相对于前期乖离率的变化
- 衡量偏离趋势的加速度
- 反映乖离率的动量
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class RbiasFactor(BaseFactor):
    """
    Rbias因子 - 乖离率变化率

    计算逻辑:
    1. 计算收盘价n期均线
    2. 计算当前乖离率 = close / ma
    3. 计算前期乖离率 = close_prev / ma_prev
    4. factor = 当前乖离率 / 前期乖离率 - 1

    参数:
    - period: 滚动窗口周期，默认14
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Rbias因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'prev_close': None,
                'prev_ma': None
            }

        state = self._states[symbol]

        # 更新close队列
        state['close_queue'].append(close)

        # 需要足够的数据
        if len(state['close_queue']) < self.period:
            return None

        # 计算当前均线
        ma = sum(state['close_queue']) / len(state['close_queue'])

        # 第一次计算
        if state['prev_close'] is None or state['prev_ma'] is None:
            state['prev_close'] = close
            state['prev_ma'] = ma
            return None

        # 计算当前和前期乖离率
        current_bias = close / (ma + self.eps)
        prev_bias = state['prev_close'] / (state['prev_ma'] + self.eps)

        # 计算因子值
        result = current_bias / (prev_bias + self.eps) - 1.0

        # 更新状态
        state['prev_close'] = close
        state['prev_ma'] = ma

        return result

    def __str__(self) -> str:
        return f"Rbias({self.period})"
