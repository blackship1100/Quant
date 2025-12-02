#!/usr/bin/env python3
"""
RwiH因子 - 随机漫步上涨指标
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class RwiHFactor(BaseFactor):
    """
    RwiH因子 - 随机漫步上涨指标（Random Walk Index High）

    原理：
    - 衡量高点相对于随机漫步的强度
    - 公式: RwiH = (high - ref_low) / (ATR * sqrt(n))
    - >1表示上涨趋势强于随机漫步

    因子特征：
    - 专注于上涨动能
    - 值越大，上涨趋势越强
    - >1为买入信号
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.sqrt_n = np.sqrt(period)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        RwiH增量计算

        维护TR窗口计算ATR，记录上一周期的low
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'last_close': current_close,
                'last_low': current_low,
                'tr_window': deque(maxlen=self.period)
            }
            return None

        state = self._states[symbol]

        # 计算TR
        tr = max(
            abs(current_high - current_low),
            abs(current_high - state['last_close']),
            abs(state['last_close'] - current_low)
        )

        # 添加到窗口
        state['tr_window'].append(tr)

        # 需要足够数据
        if len(state['tr_window']) < self.period:
            state['last_close'] = current_close
            state['last_low'] = current_low
            return None

        # 计算ATR
        atr = np.mean(state['tr_window'])

        # 计算RwiH
        if atr == 0:
            result = 0.0
        else:
            result = (current_high - state['last_low']) / (atr * self.sqrt_n)

        # 更新状态
        state['last_close'] = current_close
        state['last_low'] = current_low

        return result
