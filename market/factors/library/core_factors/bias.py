#!/usr/bin/env python3
"""
Bias因子 - 乖离率指标
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class BiasFactor(BaseFactor):
    """
    Bias因子 - 趋势类因子

    原理：
    MA = MA(CLOSE, N)
    BIAS = CLOSE / MA - 1

    因子特征：
    - 衡量价格与均线的偏离程度
    - BIAS > 0: 价格在均线上方
    - BIAS < 0: 价格在均线下方
    - 绝对值越大，偏离越严重，可能有回归需求

    实现细节：
    - 使用deque维护N周期的收盘价
    - 计算简单移动平均
    - 归一化处理
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # Bias增量计算状态
        self._bias_states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Bias增量计算

        算法：
        1. 维护N周期的收盘价
        2. 计算MA
        3. BIAS = CLOSE / MA - 1
        """
        current_close = market_data.close

        # 初始化状态
        if symbol not in self._bias_states:
            self._bias_states[symbol] = {
                'closes': deque(maxlen=self.period),
            }
            return None

        state = self._bias_states[symbol]

        # 收集数据
        state['closes'].append(current_close)

        # 检查数据充足性
        if len(state['closes']) < self.period:
            return None

        # 1. 计算MA
        ma = sum(state['closes']) / len(state['closes'])

        # 2. 计算BIAS
        if abs(ma) < 1e-8:
            return 0.0

        bias = current_close / ma - 1.0

        return float(bias)

    def get_signal_threshold(self) -> dict:
        """获取信号阈值"""
        return {
            'overbought': 0.05,    # 超买 (偏离+5%)
            'oversold': -0.05,     # 超卖 (偏离-5%)
            'neutral': 0.0         # 中性
        }

    def interpret_value(self, value: float) -> str:
        """解释因子值含义"""
        thresholds = self.get_signal_threshold()

        if value > thresholds['overbought']:
            return f"超买({value*100:.2f}%)"
        elif value < thresholds['oversold']:
            return f"超卖({value*100:.2f}%)"
        else:
            return f"正常({value*100:.2f}%)"

    def reset(self):
        """重置状态"""
        self._bias_states.clear()
