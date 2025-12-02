#!/usr/bin/env python3
"""
Bollinger Bands因子 - 布林带指标
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class BollingerFactor(BaseFactor):
    """
    Bollinger Bands因子 - 波动性类因子

    原理：
    MA = MA(CLOSE, N)
    STD = STD(CLOSE, N)
    UPPER = MA + k * STD  (上轨，k通常为1或2)
    LOWER = MA - k * STD  (下轨)

    因子计算：
    - 如果 CLOSE > UPPER: distance = CLOSE - UPPER (突破上轨)
    - 如果 CLOSE < LOWER: distance = CLOSE - LOWER (突破下轨)
    - 否则: distance = 0 (在轨道内)
    - 因子值 = distance / STD (归一化)

    因子特征：
    - 正值：价格突破上轨，可能超买
    - 负值：价格突破下轨，可能超卖
    - 接近0：价格在轨道内正常波动

    实现细节：
    - 使用deque维护N周期的收盘价
    - 使用滑动窗口计算均值和标准差
    - k默认为1.0 (可通过参数调整)
    """

    def __init__(self, name: str, period: int = 20, std_multiplier: float = 1.0, **params):
        """
        Args:
            name: 因子名称
            period: 布林带周期
            std_multiplier: 标准差倍数 (默认1.0)
        """
        super().__init__(name, period=period, **params)
        self.period = period
        self.std_multiplier = std_multiplier

        # Bollinger增量计算状态
        self._bollinger_states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Bollinger增量计算

        算法：
        1. 维护N周期的收盘价
        2. 计算MA和STD
        3. 计算上轨UPPER和下轨LOWER
        4. 计算distance (价格突破轨道的程度)
        5. 归一化: distance / STD
        """
        current_close = market_data.close

        # 初始化状态
        if symbol not in self._bollinger_states:
            self._bollinger_states[symbol] = {
                'closes': deque(maxlen=self.period),
            }
            return None

        state = self._bollinger_states[symbol]

        # 收集数据
        state['closes'].append(current_close)

        # 检查数据充足性
        if len(state['closes']) < self.period:
            return None

        # 1. 计算均值 MA
        closes_list = list(state['closes'])
        ma = sum(closes_list) / len(closes_list)

        # 2. 计算标准差 STD
        variance = sum((x - ma) ** 2 for x in closes_list) / len(closes_list)
        std = variance ** 0.5

        # 3. 计算上轨和下轨
        upper = ma + self.std_multiplier * std
        lower = ma - self.std_multiplier * std

        # 4. 计算distance
        if current_close > upper:
            distance = current_close - upper  # 突破上轨
        elif current_close < lower:
            distance = current_close - lower  # 突破下轨
        else:
            distance = 0.0  # 在轨道内

        # 5. 归一化
        if abs(std) < 1e-8:
            return 0.0  # 避免除零

        result = distance / std

        return float(result)

    def get_signal_threshold(self) -> dict:
        """获取信号阈值"""
        return {
            'overbought': 0.5,    # 超买 (突破上轨0.5倍标准差)
            'oversold': -0.5,     # 超卖 (突破下轨0.5倍标准差)
            'neutral': 0.0        # 中性
        }

    def interpret_value(self, value: float) -> str:
        """解释因子值含义"""
        thresholds = self.get_signal_threshold()

        if value > thresholds['overbought']:
            return f"突破上轨({value:.3f})"
        elif value < thresholds['oversold']:
            return f"突破下轨({value:.3f})"
        else:
            return f"轨道内({value:.3f})"

    def reset(self):
        """重置状态"""
        self._bollinger_states.clear()


class BollingerBandwidthFactor(BaseFactor):
    """
    Bollinger Bandwidth因子 - 布林带宽度

    原理：
    BBW = (UPPER - LOWER) / MA = 2 * k * STD / MA

    因子特征：
    - 衡量波动性的大小
    - BBW大：波动性高，可能有大行情
    - BBW小：波动性低，市场平静
    """

    def __init__(self, name: str, period: int = 20, std_multiplier: float = 1.0, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.std_multiplier = std_multiplier
        self._bbw_states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """计算布林带宽度"""
        current_close = market_data.close

        if symbol not in self._bbw_states:
            self._bbw_states[symbol] = {'closes': deque(maxlen=self.period)}
            return None

        state = self._bbw_states[symbol]
        state['closes'].append(current_close)

        if len(state['closes']) < self.period:
            return None

        closes_list = list(state['closes'])
        ma = sum(closes_list) / len(closes_list)
        variance = sum((x - ma) ** 2 for x in closes_list) / len(closes_list)
        std = variance ** 0.5

        if abs(ma) < 1e-8:
            return 0.0

        # BBW = 2 * k * STD / MA
        bbw = (2 * self.std_multiplier * std) / ma

        return float(bbw)

    def reset(self):
        """重置状态"""
        self._bbw_states.clear()
