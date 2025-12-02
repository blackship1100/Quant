#!/usr/bin/env python3
"""
Trrq_v3因子 - 趋势强度与成交量比率（条件版本）
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class TrrqV3Factor(BaseFactor):
    """
    Trrq_v3因子 - 趋势强度与成交量比率（条件版本）

    原理：
    - 与Trrq类似，但添加条件判断
    - 若涨跌幅>0: 涨跌幅_sum / 归一成交额_sum（缩量上涨）
    - 若涨跌幅<0: 涨跌幅_sum * 归一成交额_sum（放量下跌）

    因子特征：
    - 缩量上涨为正信号
    - 放量下跌为负信号
    - 区别于Trrq的简单比率

    注: 使用MA替代LINEARREG
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Trrq_v3增量计算

        使用MA替代LINEARREG，添加条件判断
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
                'ret_window': deque(maxlen=self.period),
                'normalized_volume_window': deque(maxlen=self.period)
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

        # 添加到窗口
        state['ret_window'].append(tp_reg_ret)
        state['normalized_volume_window'].append(normalized_volume)

        # 需要足够数据
        if len(state['ret_window']) < self.period:
            return None

        # 计算sum
        ret_sum = sum(state['ret_window'])
        volume_sum = sum(state['normalized_volume_window'])

        # 条件判断
        if ret_sum > 0:
            # 缩量上涨
            result = ret_sum / (eps + volume_sum)
        else:
            # 放量下跌
            result = ret_sum * volume_sum

        return result
