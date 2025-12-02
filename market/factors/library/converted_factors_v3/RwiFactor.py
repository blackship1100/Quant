#!/usr/bin/env python3
"""
Rwi因子 - 随机漫步指标（组合版本）
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class RwiFactor(BaseFactor):
    """
    Rwi因子 - 随机漫步指标（Random Walk Index）

    原理：
    - 计算RwiH和RwiL，然后归一化
    - RwiH = (high - ref_low) / (ATR * sqrt(n))
    - RwiL = (ref_high - low) / (ATR * sqrt(n))
    - Rwi = (close - RwiL) / (RwiH - RwiL)

    因子特征：
    - 衡量价格走势相对于随机漫步的偏离
    - 值域0-1，接近1表示上涨趋势
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.sqrt_n = np.sqrt(period)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Rwi增量计算

        维护TR窗口计算ATR，使用历史high/low计算RwiH/RwiL
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low
        eps = 1e-9

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'last_close': current_close,
                'last_high': current_high,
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
            state['last_high'] = current_high
            state['last_low'] = current_low
            return None

        # 计算ATR
        atr = np.mean(state['tr_window'])

        # 计算RwiH和RwiL
        rwih = (current_high - state['last_low']) / (self.sqrt_n * atr + eps)
        rwil = (state['last_high'] - current_low) / (self.sqrt_n * atr + eps)

        # 计算Rwi
        if abs(rwih - rwil) < eps:
            result = 0.5
        else:
            result = (current_close - rwil) / (eps + rwih - rwil)

        # 更新状态
        state['last_close'] = current_close
        state['last_high'] = current_high
        state['last_low'] = current_low

        return result
