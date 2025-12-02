#!/usr/bin/env python3
"""
CCI因子 - 商品通道指标 (Commodity Channel Index)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class CCIFactor(BaseFactor):
    """
    CCI因子 - 超买超卖类因子

    原理：
    TP (典型价格) = (HIGH + LOW + CLOSE) / 3
    MA = MA(TP, N)
    MD (平均绝对偏差) = MA(|TP - MA|, N)
    CCI = (TP - MA) / (0.015 * MD)

    因子特征：
    - 衡量典型价格与其移动平均的偏离程度
    - 超买：CCI > 100
    - 超卖：CCI < -100
    - CCI下穿100: 可能开始回落，考虑卖出
    - CCI上穿-100: 可能开始反弹，考虑买入

    实现细节：
    - 使用deque维护N周期的TP值
    - MA使用简单移动平均
    - MD也使用简单移动平均
    - 常数0.015是为了让CCI值在合理范围内
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # CCI增量计算状态
        self._cci_states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        CCI增量计算

        算法：
        1. 计算典型价格 TP = (HIGH + LOW + CLOSE) / 3
        2. 计算TP的N周期简单移动平均 MA
        3. 计算偏差的绝对值 |TP - MA|
        4. 计算偏差绝对值的N周期简单移动平均 MD
        5. CCI = (TP - MA) / (0.015 * MD)
        """
        current_high = market_data.high
        current_low = market_data.low
        current_close = market_data.close

        # 初始化状态
        if symbol not in self._cci_states:
            self._cci_states[symbol] = {
                'tp_values': deque(maxlen=self.period),      # 典型价格序列
                'deviations': deque(maxlen=self.period),     # 偏差序列
            }
            return None

        state = self._cci_states[symbol]

        # 1. 计算典型价格 TP
        tp = (current_high + current_low + current_close) / 3.0

        # 2. 收集TP数据
        state['tp_values'].append(tp)

        # 检查数据充足性
        if len(state['tp_values']) < self.period:
            return None

        # 3. 计算TP的简单移动平均 MA
        ma = sum(state['tp_values']) / len(state['tp_values'])

        # 4. 计算当前偏差的绝对值
        deviation = abs(tp - ma)

        # 5. 收集偏差数据
        state['deviations'].append(deviation)

        # 需要足够的偏差数据来计算MD
        if len(state['deviations']) < self.period:
            return None

        # 6. 计算偏差的简单移动平均 MD
        md = sum(state['deviations']) / len(state['deviations'])

        # 7. 计算CCI
        # 避免除零
        if abs(md) < 1e-8:
            return 0.0

        cci = (tp - ma) / (0.015 * md)

        return float(cci)

    def get_signal_threshold(self) -> dict:
        """获取信号阈值"""
        return {
            'overbought': 100,    # 超买线
            'oversold': -100,     # 超卖线
            'neutral': 0          # 中性线
        }

    def interpret_value(self, value: float) -> str:
        """解释因子值含义"""
        thresholds = self.get_signal_threshold()

        if value > thresholds['overbought']:
            return f"超买({value:.2f})"
        elif value < thresholds['oversold']:
            return f"超卖({value:.2f})"
        else:
            return f"中性({value:.2f})"

    def reset(self):
        """重置状态"""
        self._cci_states.clear()
