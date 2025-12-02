#!/usr/bin/env python3
"""
VWAP因子 - 成交量加权平均价 (Volume Weighted Average Price)
这里实现的是WVAD变种
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class VWAPFactor(BaseFactor):
    """
    VWAP因子 (WVAD变种) - 成交量类因子

    原理：
    VAD (成交量加权价差) = (CLOSE - OPEN) / (HIGH - LOW) * VOLUME
    WVAD = SUM(VAD, N)

    因子计算 (归一化):
    因子值 = (WVAD - MIN(WVAD, N)) / (MAX(WVAD, N) - MIN(WVAD, N))

    因子特征：
    - 用价格信息对成交量加权
    - VAD > 0: 收盘价高于开盘价，多方占优
    - VAD < 0: 收盘价低于开盘价，空方占优
    - WVAD上穿0: 买方力量强
    - WVAD下穿0: 卖方力量强

    实现细节：
    - 与CMF类似但权重不同
    - WVAD用的是实体部分长度占振幅的比例
    - 归一化到0-1区间
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # VWAP增量计算状态
        self._vwap_states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        VWAP增量计算

        算法：
        1. 计算VAD = (CLOSE - OPEN) / (HIGH - LOW) * VOLUME
        2. 维护N周期的VAD值
        3. WVAD = SUM(VAD, N)
        4. 归一化: (WVAD - MIN) / (MAX - MIN)
        """
        current_high = market_data.high
        current_low = market_data.low
        current_close = market_data.close
        current_open = market_data.open
        current_volume = market_data.volume

        # 初始化状态
        if symbol not in self._vwap_states:
            self._vwap_states[symbol] = {
                'vad_values': deque(maxlen=self.period),    # VAD序列
                'wvad_values': deque(maxlen=self.period),   # WVAD序列(用于找最大最小)
            }
            return None

        state = self._vwap_states[symbol]

        # 1. 计算VAD
        # VAD = (CLOSE - OPEN) / (HIGH - LOW) * VOLUME
        range_hl = current_high - current_low

        if abs(range_hl) < 1e-8:
            # 振幅为0时，VAD为0
            vad = 0.0
        else:
            vad = (current_close - current_open) / range_hl * current_volume

        # 2. 收集VAD数据
        state['vad_values'].append(vad)

        # 检查数据充足性
        if len(state['vad_values']) < self.period:
            return None

        # 3. 计算WVAD = SUM(VAD, N)
        wvad = sum(state['vad_values'])

        # 4. 收集WVAD数据用于计算最大最小值
        state['wvad_values'].append(wvad)

        if len(state['wvad_values']) < self.period:
            return None

        # 5. 归一化: (WVAD - MIN) / (MAX - MIN)
        wvad_min = min(state['wvad_values'])
        wvad_max = max(state['wvad_values'])

        if abs(wvad_max - wvad_min) < 1e-8:
            return 0.5  # 最大最小值相同时返回中性值

        result = (wvad - wvad_min) / (wvad_max - wvad_min)

        return float(result)

    def get_signal_threshold(self) -> dict:
        """获取信号阈值"""
        return {
            'strong_buying': 0.7,     # 强势买方
            'strong_selling': 0.3,    # 强势卖方
            'neutral': 0.5            # 中性
        }

    def interpret_value(self, value: float) -> str:
        """解释因子值含义"""
        thresholds = self.get_signal_threshold()

        if value > thresholds['strong_buying']:
            return f"多方占优({value:.3f})"
        elif value < thresholds['strong_selling']:
            return f"空方占优({value:.3f})"
        else:
            return f"多空平衡({value:.3f})"

    def reset(self):
        """重置状态"""
        self._vwap_states.clear()
