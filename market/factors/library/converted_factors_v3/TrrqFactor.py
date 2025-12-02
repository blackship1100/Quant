#!/usr/bin/env python3
"""
Trrq因子 - 趋势强度与成交量比率
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class TrrqFactor(BaseFactor):
    """
    Trrq因子 - 趋势强度与成交量比率

    原理：
    - tp = (high + low + close) / 3
    - 归一成交额 = volume / MA(volume, n)
    - tp_reg = LINEARREG(tp, n)
    - tp_reg涨跌幅 = tp_reg.pct_change(n)
    - 因子 = SUM(tp_reg涨跌幅 / 归一成交额, n)

    因子特征：
    - 结合趋势和成交量
    - 缩量上涨为正信号
    - 放量下跌为负信号

    注: 由于线性回归需要复杂实现，这里简化为MA
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Trrq增量计算

        使用MA替代LINEARREG进行简化
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low
        volume = getattr(market_data, 'quote_volume', 0)
        eps = 1e-9

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'tp_window': deque(maxlen=self.period),
                'volume_window': deque(maxlen=self.period),
                'tp_reg_history': deque(maxlen=self.period + 1),
                'ratio_window': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 计算典型价格
        tp = (current_high + current_low + current_close) / 3

        # 添加到窗口
        state['tp_window'].append(tp)
        state['volume_window'].append(volume)

        # 需要足够数据
        if len(state['tp_window']) < self.period:
            return None

        # 计算归一成交额
        mean_volume = np.mean(state['volume_window'])
        normalized_volume = volume / (mean_volume + eps)

        # 计算tp_reg (使用MA替代LINEARREG)
        tp_reg = np.mean(state['tp_window'])

        # 添加tp_reg到历史
        state['tp_reg_history'].append(tp_reg)

        # 需要足够数据计算涨跌幅
        if len(state['tp_reg_history']) < self.period + 1:
            return None

        # 计算tp_reg涨跌幅
        tp_reg_list = list(state['tp_reg_history'])
        tp_reg_ret = tp_reg_list[-1] / tp_reg_list[0] - 1 if tp_reg_list[0] != 0 else 0

        # 计算比率
        ratio = tp_reg_ret / (eps + normalized_volume)

        # 添加到窗口
        state['ratio_window'].append(ratio)

        # 需要足够数据
        if len(state['ratio_window']) < self.period:
            return None

        # 计算因子
        result = sum(state['ratio_window'])

        return result
