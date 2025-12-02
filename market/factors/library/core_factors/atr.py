#!/usr/bin/env python3
"""
ATR因子 - 平均真实波幅 (Average True Range)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class ATRFactor(BaseFactor):
    """
    ATR因子 - 波动性类因子

    原理：
    TR (真实波幅) = MAX(
        HIGH - LOW,
        ABS(HIGH - REF(CLOSE, 1)),
        ABS(LOW - REF(CLOSE, 1))
    )
    ATR = MA(TR, N)

    因子计算 (去量纲化):
    MIDDLE = MA(CLOSE, N)
    因子值 = ATR / MIDDLE

    因子特征：
    - 衡量价格波动的大小
    - ATR大：波动性高，风险大
    - ATR小：波动性低，风险小
    - 常用于止损和仓位管理

    实现细节：
    - TR考虑了跳空缺口的影响
    - 使用deque维护N周期的TR值
    - 归一化处理使不同价格水平的股票可比
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # ATR增量计算状态
        self._atr_states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        ATR增量计算

        算法：
        1. 计算真实波幅 TR
        2. 维护N周期的TR值
        3. 计算ATR = MA(TR, N)
        4. 计算价格均值 MIDDLE
        5. 归一化: ATR / MIDDLE
        """
        current_high = market_data.high
        current_low = market_data.low
        current_close = market_data.close

        # 初始化状态
        if symbol not in self._atr_states:
            self._atr_states[symbol] = {
                'last_close': None,
                'tr_values': deque(maxlen=self.period),
                'closes': deque(maxlen=self.period),
            }
            return None

        state = self._atr_states[symbol]

        # 第一次调用，初始化last_close
        if state['last_close'] is None:
            state['last_close'] = current_close
            state['closes'].append(current_close)
            return None

        # 1. 计算真实波幅 TR
        # TR = MAX(HIGH-LOW, ABS(HIGH-PREV_CLOSE), ABS(LOW-PREV_CLOSE))
        c1 = current_high - current_low
        c2 = abs(current_high - state['last_close'])
        c3 = abs(current_low - state['last_close'])
        tr = max(c1, c2, c3)

        # 更新last_close
        state['last_close'] = current_close

        # 2. 收集TR和CLOSE数据
        state['tr_values'].append(tr)
        state['closes'].append(current_close)

        # 检查数据充足性
        if len(state['tr_values']) < self.period or len(state['closes']) < self.period:
            return None

        # 3. 计算ATR = MA(TR, N)
        atr = sum(state['tr_values']) / len(state['tr_values'])

        # 4. 计算价格均值 MIDDLE
        middle = sum(state['closes']) / len(state['closes'])

        # 5. 归一化
        if abs(middle) < 1e-8:
            return 0.0

        result = atr / middle

        return float(result)

    def get_signal_threshold(self) -> dict:
        """获取信号阈值"""
        return {
            'high_volatility': 0.05,    # 高波动 (5%)
            'low_volatility': 0.02,     # 低波动 (2%)
            'normal': 0.035             # 正常波动 (3.5%)
        }

    def interpret_value(self, value: float) -> str:
        """解释因子值含义"""
        thresholds = self.get_signal_threshold()

        if value > thresholds['high_volatility']:
            return f"高波动({value*100:.2f}%)"
        elif value < thresholds['low_volatility']:
            return f"低波动({value*100:.2f}%)"
        else:
            return f"正常波动({value*100:.2f}%)"

    def reset(self):
        """重置状态"""
        self._atr_states.clear()
