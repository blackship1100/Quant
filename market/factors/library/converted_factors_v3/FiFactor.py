#!/usr/bin/env python3
"""
Fi因子 - Force Index (力度指标)
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class FiFactor(BaseFactor):
    """
    Fi因子 - Force Index (力度指标)

    原理：
    - FI = VOLUME * (CLOSE - CLOSE.shift(1))
    - FI_ZSCORE = (FI - MA(FI,N)) / STD(FI,N)
    - Signal = EWM(FI_ZSCORE, N)

    因子特征：
    - 结合成交量和价格变化
    - Z-score标准化后进行指数加权
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Fi实时计算
        """
        close = market_data.close
        volume = market_data.volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'last_close': close,
                'fi_queue': deque(maxlen=self.period),
                'ewm_fi_zscore': 0.0,
                'alpha': 2.0 / (self.period + 1)
            }
            return None

        state = self._states[symbol]

        # 计算FI
        fi = volume * (close - state['last_close'])
        state['fi_queue'].append(fi)
        state['last_close'] = close

        # 需要足够数据
        if len(state['fi_queue']) < self.period:
            return None

        # 计算FI的均值和标准差
        fi_mean = np.mean(state['fi_queue'])
        fi_std = np.std(state['fi_queue'], ddof=0)

        # 计算Z-score
        eps = 1e-9
        fi_zscore = (fi - fi_mean) / (fi_std + eps)

        # EWM平滑
        alpha = state['alpha']
        state['ewm_fi_zscore'] = alpha * fi_zscore + (1 - alpha) * state['ewm_fi_zscore']

        return state['ewm_fi_zscore']

    def __str__(self) -> str:
        return f"Fi({self.period})"
