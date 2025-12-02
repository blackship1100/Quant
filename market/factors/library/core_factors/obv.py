#!/usr/bin/env python3
"""
OBV因子 - 能量潮指标 (On Balance Volume)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class OBVFactor(BaseFactor):
    """
    OBV因子 - 成交量类因子

    原理：
    VA (成交量加权) = (CLOSE - LOW - (HIGH - CLOSE)) / (HIGH - LOW) * VOLUME
    OBV = SUM(VA, N)

    因子计算 (去量纲化):
    因子值 = OBV / MA(OBV, N)

    因子特征：
    - 结合价格位置和成交量
    - VA > 0: 收盘价偏上方，买盘占优
    - VA < 0: 收盘价偏下方，卖盘占优
    - OBV上升：资金流入
    - OBV下降：资金流出

    实现细节：
    - VA考虑了价格在当日振幅中的位置
    - 使用deque维护N周期的VA值
    - 归一化处理使因子值更稳定
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # OBV增量计算状态
        self._obv_states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        OBV增量计算

        算法：
        1. 计算VA = (CLOSE - LOW - (HIGH - CLOSE)) / (HIGH - LOW) * VOLUME
        2. 维护N周期的VA值
        3. OBV = SUM(VA, N)
        4. 归一化: OBV / MA(OBV, N)
        """
        current_high = market_data.high
        current_low = market_data.low
        current_close = market_data.close
        current_volume = market_data.volume

        # 初始化状态
        if symbol not in self._obv_states:
            self._obv_states[symbol] = {
                'va_values': deque(maxlen=self.period),    # VA序列
                'obv_values': deque(maxlen=self.period),   # OBV序列(用于计算均值)
            }
            return None

        state = self._obv_states[symbol]

        # 1. 计算VA
        # VA = (CLOSE - LOW - (HIGH - CLOSE)) / (HIGH - LOW) * VOLUME
        # 简化: VA = (2*CLOSE - HIGH - LOW) / (HIGH - LOW) * VOLUME
        range_hl = current_high - current_low

        if abs(range_hl) < 1e-8:
            # 振幅为0时，按收盘价与开盘价关系处理
            # 这里简化为0
            va = 0.0
        else:
            va = (2 * current_close - current_high - current_low) / range_hl * current_volume

        # 2. 收集VA数据
        state['va_values'].append(va)

        # 检查数据充足性
        if len(state['va_values']) < self.period:
            return None

        # 3. 计算OBV = SUM(VA, N)
        obv = sum(state['va_values'])

        # 4. 收集OBV数据用于计算均值
        state['obv_values'].append(obv)

        if len(state['obv_values']) < self.period:
            return None

        # 5. 归一化: OBV / MA(OBV, N)
        obv_mean = sum(state['obv_values']) / len(state['obv_values'])

        if abs(obv_mean) < 1e-8:
            return 1.0  # OBV均值接近0时返回中性值

        result = obv / obv_mean

        return float(result)

    def get_signal_threshold(self) -> dict:
        """获取信号阈值"""
        return {
            'strong_inflow': 1.2,     # 强势资金流入
            'strong_outflow': 0.8,    # 强势资金流出
            'neutral': 1.0            # 中性
        }

    def interpret_value(self, value: float) -> str:
        """解释因子值含义"""
        thresholds = self.get_signal_threshold()

        if value > thresholds['strong_inflow']:
            return f"资金流入({value:.3f})"
        elif value < thresholds['strong_outflow']:
            return f"资金流出({value:.3f})"
        else:
            return f"平衡({value:.3f})"

    def reset(self):
        """重置状态"""
        self._obv_states.clear()
