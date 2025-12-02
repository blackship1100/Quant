#!/usr/bin/env python3
"""
趋势一致性因子 - Trend Consistency Factor
当前收盘价 > 171周期EMA的趋势一致性判断
"""

import numpy as np
from typing import Optional, Dict, Any
from ...base import BaseFactor
from events import KlineEvent


class TrendConsistencyFactor(BaseFactor):
    """
    趋势一致性因子 - 复合趋势过滤类因子

    原理：
    - EMA = (Close × α) + (Previous_EMA × (1 - α))
    - α = 2 / (period + 1) 为平滑因子
    - 趋势一致性条件：当前收盘价 > 171周期EMA
    - 用于过滤逆势交易，确保与主趋势一致

    因子特征：
    - 长期趋势过滤器
    - 主要偏向判断
    - 防止逆势操作
    - 返回值：1=趋势一致（价格 > EMA），0=趋势不一致（价格 <= EMA）

    策略参数：
    - ema_period: EMA周期 (默认171)
    """

    def __init__(
        self,
        name: str,
        ema_period: int = 171,
        **params
    ):
        super().__init__(name, period=ema_period, **params)
        self.ema_period = ema_period
        self.alpha = 2.0 / (ema_period + 1)  # 平滑因子

        # 趋势一致性状态管理
        self._trend_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return self.ema_period + 5

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        趋势一致性因子增量计算

        算法：
        1. 首次计算使用SMA初始化EMA
        2. 后续使用指数递推公式更新EMA
        3. 比较当前收盘价与EMA
        4. 返回1（趋势一致）或0（趋势不一致）
        """
        current_close = market_data.close

        # 初始化状态
        if symbol not in self._trend_states:
            self._trend_states[symbol] = {
                'price_history': [],
                'ema_value': None,
                'is_initialized': False,
                'count': 0
            }

        state = self._trend_states[symbol]
        state['count'] += 1

        # 未初始化阶段：收集ema_period个数据点计算初始SMA
        if not state['is_initialized']:
            state['price_history'].append(current_close)

            if len(state['price_history']) < self.ema_period:
                return None  # 数据不足

            # 使用SMA初始化EMA
            initial_sma = sum(state['price_history']) / self.ema_period
            state['ema_value'] = initial_sma
            state['is_initialized'] = True

            # 清理历史数据，节省内存
            state['price_history'] = []

            # 初始化时的趋势判断
            if current_close > state['ema_value']:
                return 1.0
            else:
                return 0.0

        # 已初始化：使用EMA递推公式
        else:
            # EMA递推：EMA = α * Close + (1 - α) * Previous_EMA
            state['ema_value'] = (self.alpha * current_close +
                                 (1 - self.alpha) * state['ema_value'])

            # 趋势一致性判断：当前收盘价 > EMA
            if current_close > state['ema_value']:
                trend_signal = 1.0  # 趋势一致
            else:
                trend_signal = 0.0  # 趋势不一致

            return trend_signal

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value is None:
            return "趋势一致性(数据不足)"
        elif value > 0.5:
            return f"趋势一致(收盘价 > EMA{self.ema_period})"
        else:
            return f"趋势不一致(收盘价 <= EMA{self.ema_period})"

    def get_trend_strength(self, symbol: str, current_close: float) -> Optional[Dict]:
        """
        获取趋势强度信息
        返回价格与EMA的距离、强度等级等
        """
        if symbol not in self._trend_states:
            return None

        state = self._trend_states[symbol]
        if not state['is_initialized'] or state['ema_value'] is None:
            return None

        ema = state['ema_value']

        # 计算价格与EMA的距离
        distance = current_close - ema
        if ema > 0:
            distance_pct = (distance / ema) * 100
        else:
            distance_pct = 0.0

        # 趋势强度分类
        if distance_pct > 10:
            strength = "very_strong_bullish"
            description = f"极强上升趋势 (+{distance_pct:.2f}%)"
        elif distance_pct > 5:
            strength = "strong_bullish"
            description = f"强上升趋势 (+{distance_pct:.2f}%)"
        elif distance_pct > 2:
            strength = "moderate_bullish"
            description = f"中等上升趋势 (+{distance_pct:.2f}%)"
        elif distance_pct > 0:
            strength = "weak_bullish"
            description = f"弱上升趋势 (+{distance_pct:.2f}%)"
        elif distance_pct > -2:
            strength = "neutral"
            description = f"中性趋势 ({distance_pct:.2f}%)"
        elif distance_pct > -5:
            strength = "weak_bearish"
            description = f"弱下降趋势 ({distance_pct:.2f}%)"
        elif distance_pct > -10:
            strength = "moderate_bearish"
            description = f"中等下降趋势 ({distance_pct:.2f}%)"
        else:
            strength = "strong_bearish"
            description = f"强下降趋势 ({distance_pct:.2f}%)"

        return {
            'ema_value': ema,
            'current_close': current_close,
            'distance': distance,
            'distance_percentage': distance_pct,
            'strength': strength,
            'description': description,
            'is_consistent': distance > 0
        }

    def get_ema_value(self, symbol: str) -> Optional[float]:
        """获取当前EMA值"""
        if symbol not in self._trend_states:
            return None

        state = self._trend_states[symbol]
        return state.get('ema_value')

    def __str__(self) -> str:
        return f"TrendConsistency(EMA{self.ema_period})"
