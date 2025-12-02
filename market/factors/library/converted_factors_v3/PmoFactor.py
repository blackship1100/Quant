#!/usr/bin/env python3
"""
Pmo因子 - 价格动量振荡器 (Price Momentum Oscillator)

原始公式:
ROC = (close - close.shift(1)) / close.shift(1) * 100
ROC_MA = ROC.rolling(n).mean()
ROC_MA10 = ROC_MA * 10
PMO = ROC_MA10.rolling(4*n).mean()
factor = PMO.rolling(2*n).mean()

特征:
- ROC指标的双重平滑
- 多层移动平均
- 衡量价格动量趋势
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class PmoFactor(BaseFactor):
    """
    Pmo因子 - 价格动量振荡器

    计算逻辑:
    1. 计算ROC = (close - close_prev) / close_prev * 100
    2. 计算ROC的n期均值
    3. ROC_MA10 = ROC_MA * 10
    4. 计算PMO = ROC_MA10的4n期均值
    5. factor = PMO的2n期均值

    参数:
    - period: 基础滚动窗口周期，默认10
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Pmo因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': None,
                'roc_queue': deque(maxlen=self.period),
                'roc_ma10_queue': deque(maxlen=4 * self.period),
                'pmo_queue': deque(maxlen=2 * self.period)
            }

        state = self._states[symbol]

        # 第一次调用
        if state['prev_close'] is None:
            state['prev_close'] = close
            return None

        # 计算ROC
        roc = (close - state['prev_close']) / (state['prev_close'] + self.eps) * 100.0
        state['roc_queue'].append(roc)
        state['prev_close'] = close

        # 需要足够的ROC数据
        if len(state['roc_queue']) < self.period:
            return None

        # 计算ROC_MA
        roc_ma = sum(state['roc_queue']) / len(state['roc_queue'])

        # 计算ROC_MA10
        roc_ma10 = roc_ma * 10.0
        state['roc_ma10_queue'].append(roc_ma10)

        # 需要足够的ROC_MA10数据
        if len(state['roc_ma10_queue']) < 4 * self.period:
            return None

        # 计算PMO
        pmo = sum(state['roc_ma10_queue']) / len(state['roc_ma10_queue'])
        state['pmo_queue'].append(pmo)

        # 需要足够的PMO数据
        if len(state['pmo_queue']) < 2 * self.period:
            return None

        # 计算因子值
        result = sum(state['pmo_queue']) / len(state['pmo_queue'])

        return result

    def __str__(self) -> str:
        return f"Pmo({self.period})"
