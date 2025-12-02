#!/usr/bin/env python3
"""
Tii因子 - 趋势强度指标
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class TiiFactor(BaseFactor):
    """
    Tii因子 - 趋势强度指标（Trend Intensity Index）

    原理：
    - 类似RSI，但用价格与均线的偏离替代价格变化
    - close_ma = MA(close, n)
    - dev = close - close_ma
    - devpos = max(0, dev)
    - devneg = max(0, -dev)
    - sumpos = SUM(devpos, n/2+1)
    - sumneg = SUM(devneg, n/2+1)
    - TII = 100 * sumpos / (sumpos + sumneg)
    - 然后0-1归一化

    因子特征：
    - 衡量价格偏离均线的方向
    - >80强烈上涨，<20强烈下跌
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.m = int(1 + period / 2)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Tii增量计算

        维护close窗口计算MA，维护dev窗口计算sumpos/sumneg
        """
        current_close = market_data.close
        eps = 1e-9

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_window': deque(maxlen=self.period),
                'devpos_window': deque(maxlen=self.m),
                'devneg_window': deque(maxlen=self.m),
                'tii_window': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 添加close
        state['close_window'].append(current_close)

        # 需要足够数据计算MA
        if len(state['close_window']) < self.period:
            return None

        # 计算close_ma
        close_ma = np.mean(state['close_window'])

        # 计算dev
        dev = current_close - close_ma
        devpos = max(0, dev)
        devneg = max(0, -dev)

        # 添加到窗口
        state['devpos_window'].append(devpos)
        state['devneg_window'].append(devneg)

        # 需要足够数据
        if len(state['devpos_window']) < self.m:
            return None

        # 计算sumpos和sumneg
        sumpos = sum(state['devpos_window'])
        sumneg = sum(state['devneg_window'])

        # 计算TII
        if sumpos + sumneg < eps:
            tii = 50.0
        else:
            tii = 100.0 * sumpos / (sumpos + sumneg)

        # 添加到TII窗口用于归一化
        state['tii_window'].append(tii)

        if len(state['tii_window']) < self.period:
            return None

        # 0-1归一化
        tii_array = np.array(state['tii_window'])
        tii_min = np.min(tii_array)
        tii_max = np.max(tii_array)

        if tii_max - tii_min < eps:
            result = 0.5
        else:
            result = (tii - tii_min) / (eps + tii_max - tii_min)

        return result
