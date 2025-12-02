#!/usr/bin/env python3
"""
市川看涨信号因子 - Ichimoku Bullish Factor
转换线 > 基准线的看涨信号判断
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from ...base import BaseFactor
from events import KlineEvent


class IchimokuBullishFactor(BaseFactor):
    """
    市川看涨信号因子 - 复合趋势类因子

    原理：
    - 转换线(Tenkan-sen) = 7周期唐奇安中点（短期趋势）
    - 基准线(Kijun-sen) = 211周期唐奇安中点（中期趋势）
    - 看涨信号：转换线 > 基准线（短期强于中期）
    - 这是经典一目均衡表的TK交叉信号

    因子特征：
    - 短期与中期趋势比较
    - 动态趋势转换信号
    - 双重唐奇安通道共振
    - 返回值：1=看涨（转换线 > 基准线），0=看跌（转换线 <= 基准线）

    策略参数：
    - tenkan_period: 转换线周期 (默认7)
    - kijun_period: 基准线周期 (默认211)
    """

    def __init__(
        self,
        name: str,
        tenkan_period: int = 7,
        kijun_period: int = 211,
        **params
    ):
        super().__init__(name, **params)
        self.tenkan_period = tenkan_period
        self.kijun_period = kijun_period

        # 市川信号状态管理
        self._ichimoku_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        # 返回1以立即开始调用_calculate，在_calculate内部管理数据累积
        return 1

    def _calculate_donchian_midpoint(self, high_list: list, low_list: list, period: int) -> Optional[float]:
        """计算唐奇安通道中点"""
        if len(high_list) < period or len(low_list) < period:
            return None

        period_high = max(high_list[-period:])
        period_low = min(low_list[-period:])
        return (period_high + period_low) / 2.0

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        市川看涨信号增量计算

        算法：
        1. 维护高低价历史数据
        2. 计算转换线（7周期唐奇安中点）
        3. 计算基准线（211周期唐奇安中点）
        4. 比较转换线与基准线
        5. 返回1（看涨）或0（看跌）
        """
        current_high = market_data.high
        current_low = market_data.low

        # 初始化状态
        if symbol not in self._ichimoku_states:
            max_period = max(self.tenkan_period, self.kijun_period)

            self._ichimoku_states[symbol] = {
                'high_buffer': deque(maxlen=max_period + 10),
                'low_buffer': deque(maxlen=max_period + 10),
                'tenkan_sen': None,
                'kijun_sen': None,
                'count': 0
            }

        state = self._ichimoku_states[symbol]

        # 添加新数据
        state['high_buffer'].append(current_high)
        state['low_buffer'].append(current_low)
        state['count'] += 1

        # 数据不足检查
        if len(state['high_buffer']) < self.kijun_period:
            return None

        # 1. 计算转换线 (Tenkan-sen)
        high_list = list(state['high_buffer'])
        low_list = list(state['low_buffer'])
        tenkan_sen = self._calculate_donchian_midpoint(high_list, low_list, self.tenkan_period)
        state['tenkan_sen'] = tenkan_sen

        # 2. 计算基准线 (Kijun-sen)
        kijun_sen = self._calculate_donchian_midpoint(high_list, low_list, self.kijun_period)
        state['kijun_sen'] = kijun_sen

        # 检查计算结果
        if tenkan_sen is None or kijun_sen is None:
            return None

        # 3. 市川看涨信号判断：转换线 > 基准线
        if tenkan_sen > kijun_sen:
            ichimoku_signal = 1.0  # 看涨信号
        else:
            ichimoku_signal = 0.0  # 看跌信号

        return ichimoku_signal

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value is None:
            return "市川信号(数据不足)"
        elif value > 0.5:
            return "市川看涨(转换线 > 基准线)"
        else:
            return "市川看跌(转换线 <= 基准线)"

    def get_tk_distance(self, symbol: str) -> Optional[Dict]:
        """
        获取转换线与基准线的距离信息
        用于判断信号强度
        """
        if symbol not in self._ichimoku_states:
            return None

        state = self._ichimoku_states[symbol]
        if state['tenkan_sen'] is None or state['kijun_sen'] is None:
            return None

        tenkan = state['tenkan_sen']
        kijun = state['kijun_sen']

        # 计算距离和距离百分比
        distance = tenkan - kijun
        if kijun > 0:
            distance_pct = (distance / kijun) * 100
        else:
            distance_pct = 0.0

        return {
            'tenkan_sen': tenkan,
            'kijun_sen': kijun,
            'distance': distance,
            'distance_percentage': distance_pct,
            'signal': 'bullish' if distance > 0 else 'bearish'
        }

    def __str__(self) -> str:
        return f"IchimokuBullish(T:{self.tenkan_period},K:{self.kijun_period})"
