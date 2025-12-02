#!/usr/bin/env python3
"""
云图看涨因子 - Cloud Bullish Factor
先行带A > 先行带B（41周期前）复合判断
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from ...base import BaseFactor
from events import KlineEvent


class CloudBullishFactor(BaseFactor):
    """
    云图看涨因子 - 复合趋势类因子

    原理：
    - 先行带A (Senkou Span A) = (转换线 + 基准线) / 2
    - 先行带B (Senkou Span B) = 120周期唐奇安中点
    - 云图看涨条件：先行带A > 先行带B (41周期前)
    - 云图形成的区域表示支撑阻力带

    因子特征：
    - 复合多组件的趋势判断
    - 前瞻性指标（向前推移41周期）
    - 云图厚度反映趋势强度
    - 返回值：1=看涨云图，0=看跌云图，-1=数据不足

    策略参数：
    - tenkan_period: 转换线周期 (默认7)
    - kijun_period: 基准线周期 (默认211)
    - senkou_span_b_period: 先行带B周期 (默认120)
    - displacement: 位移周期 (默认41)
    """

    def __init__(
        self,
        name: str,
        tenkan_period: int = 7,
        kijun_period: int = 211,
        senkou_span_b_period: int = 120,
        displacement: int = 41,
        **params
    ):
        super().__init__(name, **params)
        self.tenkan_period = tenkan_period
        self.kijun_period = kijun_period
        self.senkou_span_b_period = senkou_span_b_period
        self.displacement = displacement

        # 云图因子状态管理
        self._cloud_states: Dict[str, Dict[str, Any]] = {}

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
        云图看涨因子增量计算

        算法：
        1. 维护高低价历史数据
        2. 计算转换线、基准线、先行带A和B
        3. 存储先行带历史值（需要41周期位移）
        4. 比较41周期前的先行带A和B
        5. 返回1（看涨）或0（看跌）
        """
        current_high = market_data.high
        current_low = market_data.low

        # 初始化状态
        if symbol not in self._cloud_states:
            max_period = max(
                self.tenkan_period,
                self.kijun_period,
                self.senkou_span_b_period,
                self.displacement
            )

            self._cloud_states[symbol] = {
                'high_deque': deque(maxlen=max_period + self.displacement),
                'low_deque': deque(maxlen=max_period + self.displacement),
                'senkou_span_a_history': deque(maxlen=self.displacement + 1),
                'senkou_span_b_history': deque(maxlen=self.displacement + 1),
                'count': 0
            }

        state = self._cloud_states[symbol]

        # 添加新数据
        state['high_deque'].append(current_high)
        state['low_deque'].append(current_low)
        state['count'] += 1

        # 数据不足检查
        max_required = max(self.kijun_period, self.senkou_span_b_period)
        if len(state['high_deque']) < max_required:
            return None

        # 1. 计算转换线 (Tenkan-sen)
        high_list = list(state['high_deque'])
        low_list = list(state['low_deque'])
        tenkan_sen = self._calculate_donchian_midpoint(high_list, low_list, self.tenkan_period)

        # 2. 计算基准线 (Kijun-sen)
        kijun_sen = self._calculate_donchian_midpoint(high_list, low_list, self.kijun_period)

        # 3. 计算先行带A (Senkou Span A) = (转换线 + 基准线) / 2
        if tenkan_sen is not None and kijun_sen is not None:
            senkou_span_a = (tenkan_sen + kijun_sen) / 2.0
            state['senkou_span_a_history'].append(senkou_span_a)
        else:
            state['senkou_span_a_history'].append(None)

        # 4. 计算先行带B (Senkou Span B) = 120周期唐奇安中点
        senkou_span_b = self._calculate_donchian_midpoint(high_list, low_list, self.senkou_span_b_period)
        state['senkou_span_b_history'].append(senkou_span_b)

        # 5. 获取41周期前的云图值
        if len(state['senkou_span_a_history']) <= self.displacement:
            return None

        senkou_span_a_displaced = state['senkou_span_a_history'][-self.displacement - 1]
        senkou_span_b_displaced = state['senkou_span_b_history'][-self.displacement - 1]

        # 检查位移后的值是否有效
        if senkou_span_a_displaced is None or senkou_span_b_displaced is None:
            return None

        # 6. 计算云图看涨因子值
        # 返回值：1=看涨（绿云），0=看跌（红云）
        if senkou_span_a_displaced > senkou_span_b_displaced:
            cloud_value = 1.0  # 看涨云图
        else:
            cloud_value = 0.0  # 看跌云图

        return cloud_value

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value is None:
            return "云图状态(数据不足)"
        elif value > 0.5:
            return "云图看涨(先行带A > 先行带B)"
        else:
            return "云图看跌(先行带A < 先行带B)"

    def get_cloud_thickness(self, symbol: str) -> Optional[float]:
        """获取云图厚度（用于判断趋势强度）"""
        if symbol not in self._cloud_states:
            return None

        state = self._cloud_states[symbol]
        if len(state['senkou_span_a_history']) <= self.displacement:
            return None

        senkou_span_a = state['senkou_span_a_history'][-self.displacement - 1]
        senkou_span_b = state['senkou_span_b_history'][-self.displacement - 1]

        if senkou_span_a is None or senkou_span_b is None:
            return None

        return abs(senkou_span_a - senkou_span_b)

    def __str__(self) -> str:
        return f"CloudBullish(T:{self.tenkan_period},K:{self.kijun_period},D:{self.displacement})"
