#!/usr/bin/env python3
"""中枢支撑 - Pine Script转换"""
import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class CentralSupportFactor(BaseFactor):
    """中枢支撑阻力

    原理: 基于Pivot Points计算中枢支撑/阻力位
    - Pivot = (High + Low + Close) / 3
    - R1 = 2*Pivot - Low, S1 = 2*Pivot - High
    - R2 = Pivot + (High - Low), S2 = Pivot - (High - Low)
    - 价格接近支撑位看涨，接近阻力位看跌
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.period = params.get('period', 20)  # 用于计算Pivot的周期
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return self.period + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'high_history': deque(maxlen=self.period),
                'low_history': deque(maxlen=self.period),
                'close_history': deque(maxlen=self.period),
                'pivot': None,
                'r1': None, 'r2': None,
                's1': None, 's2': None,
                'count': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1

        state['high_history'].append(market_data.high)
        state['low_history'].append(market_data.low)
        state['close_history'].append(market_data.close)

        if state['count'] < self.period:
            return None

        # 使用过去period的数据计算Pivot
        period_high = max(state['high_history'])
        period_low = min(state['low_history'])
        period_close = state['close_history'][-1]

        # 计算Pivot点和支撑阻力位
        pivot = (period_high + period_low + period_close) / 3.0
        r1 = 2 * pivot - period_low
        r2 = pivot + (period_high - period_low)
        s1 = 2 * pivot - period_high
        s2 = pivot - (period_high - period_low)

        state['pivot'] = pivot
        state['r1'] = r1
        state['r2'] = r2
        state['s1'] = s1
        state['s2'] = s2

        current_price = market_data.close

        # 计算价格在支撑阻力区间的位置
        # 价格接近S2: 强支撑 -> 强买入信号
        # 价格接近R2: 强阻力 -> 强卖出信号
        if pivot > 0:
            # 归一化价格位置到[-1, 1]
            # -1: 在S2附近(超卖), 0: 在Pivot, +1: 在R2附近(超买)
            total_range = r2 - s2
            if total_range > 0:
                # 价格相对位置 (0=S2, 0.5=Pivot, 1=R2)
                price_position = (current_price - s2) / total_range

                # 转换为信号: 接近支撑位(低位)看涨，接近阻力位(高位)看跌
                # price_position接近0 -> signal接近+1 (看涨)
                # price_position接近1 -> signal接近-1 (看跌)
                position_signal = 1.0 - 2.0 * price_position

                # 额外检查: 价格突破阻力或支撑
                breakthrough_signal = 0.0
                if current_price > r1:
                    # 突破R1，可能继续上涨
                    breakthrough_signal = 0.3
                elif current_price < s1:
                    # 跌破S1，可能继续下跌
                    breakthrough_signal = -0.3

                # 价格动量
                if len(state['close_history']) >= 5:
                    closes = list(state['close_history'])
                    momentum = (closes[-1] - closes[-5]) / closes[-5] if closes[-5] > 0 else 0
                    momentum_signal = np.tanh(momentum * 20)
                else:
                    momentum_signal = 0.0

                # 综合信号
                signal = position_signal * 0.5 + breakthrough_signal * 0.3 + momentum_signal * 0.2
            else:
                signal = 0.0
        else:
            signal = 0.0

        return float(np.clip(signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.5:
            return f"接近强支撑位(看涨): {value:.4f}"
        elif value > 0:
            return f"接近支撑位: {value:.4f}"
        elif value < -0.5:
            return f"接近强阻力位(看跌): {value:.4f}"
        elif value < 0:
            return f"接近阻力位: {value:.4f}"
        return f"在中枢附近: {value:.4f}"

    def __str__(self) -> str:
        return f"CentralSupportFactor(Central_Support)"
