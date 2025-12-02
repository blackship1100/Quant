#!/usr/bin/env python3
"""
突破确认信号因子 - Breakout Signal Factor
当前收盘价 > 25周期高点的突破确认
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from ...base import BaseFactor
from events import KlineEvent


class BreakoutSignalFactor(BaseFactor):
    """
    突破确认信号因子 - 复合动量类因子

    原理：
    - 检测当前收盘价是否突破period周期内的最高点
    - 突破确认是强势趋势启动的重要信号
    - 结合其他因子可以过滤假突破

    因子特征：
    - 动量突破验证
    - 趋势启动确认
    - 假信号过滤
    - 返回值：1=突破确认（收盘价 >= 历史高点），0=未突破

    策略参数：
    - breakout_period: 突破周期 (默认25)
    """

    def __init__(
        self,
        name: str,
        breakout_period: int = 25,
        **params
    ):
        super().__init__(name, period=breakout_period, **params)
        self.breakout_period = breakout_period

        # 突破信号状态管理
        self._breakout_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return self.breakout_period + 5

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        突破确认信号增量计算

        算法：
        1. 维护breakout_period长度的高价历史
        2. 计算历史最高点
        3. 比较当前收盘价与历史最高点
        4. 返回1（突破）或0（未突破）
        """
        current_high = market_data.high
        current_close = market_data.close

        # 初始化状态
        if symbol not in self._breakout_states:
            self._breakout_states[symbol] = {
                'high_buffer': deque(maxlen=self.breakout_period),
                'close_buffer': deque(maxlen=self.breakout_period),
                'count': 0
            }

        state = self._breakout_states[symbol]

        # 添加新数据
        state['high_buffer'].append(current_high)
        state['close_buffer'].append(current_close)
        state['count'] += 1

        # 数据不足检查
        if len(state['high_buffer']) < self.breakout_period:
            return None

        # 计算历史最高价
        breakout_high = max(state['high_buffer'])

        # 突破确认判断：当前收盘价 >= 历史最高点
        # 使用 >= 而不是 > 以允许等于的情况（价格刚好触及高点）
        if current_close >= breakout_high:
            breakout_signal = 1.0  # 突破确认
        else:
            breakout_signal = 0.0  # 未突破

        return breakout_signal

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value is None:
            return "突破信号(数据不足)"
        elif value > 0.5:
            return f"突破确认(收盘价 >= {self.breakout_period}周期高点)"
        else:
            return f"未突破({self.breakout_period}周期高点)"

    def get_breakout_strength(self, symbol: str, current_close: float) -> Optional[Dict]:
        """
        获取突破强度信息
        返回突破幅度、历史高点等详细信息
        """
        if symbol not in self._breakout_states:
            return None

        state = self._breakout_states[symbol]
        if len(state['high_buffer']) < self.breakout_period:
            return None

        breakout_high = max(state['high_buffer'])

        # 计算突破幅度百分比
        if breakout_high > 0:
            breakout_pct = ((current_close - breakout_high) / breakout_high) * 100
        else:
            breakout_pct = 0.0

        return {
            'breakout_high': breakout_high,
            'current_close': current_close,
            'breakout_percentage': breakout_pct,
            'is_breakout': current_close >= breakout_high
        }

    def __str__(self) -> str:
        return f"BreakoutSignal({self.breakout_period})"
