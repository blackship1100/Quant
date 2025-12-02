#!/usr/bin/env python3
"""
KDJ因子 - 随机指标 (Stochastic Oscillator)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class KDJFactor(BaseFactor):
    """
    KDJ因子 - 超买超卖类因子

    原理：
    RSV (Raw Stochastic Value) = (CLOSE - MIN(LOW, N)) / (MAX(HIGH, N) - MIN(LOW, N)) * 100
    K = EMA(RSV, 3)  (使用com=2, 即alpha = 1/(1+com) = 1/3)
    D = EMA(K, 3)
    J = 3*K - 2*D

    因子特征：
    - 范围：K和D在0-100之间，J可能超出此范围
    - 超买：K或D > 80
    - 超卖：K或D < 20
    - 金叉：K上穿D，买入信号
    - 死叉：K下穿D，卖出信号
    - J值更敏感，可作为超前指标

    实现细节：
    - 使用deque维护N周期内的high和low
    - K和D使用EWM计算，com=2 意味着 alpha = 1/3
    - J = 3*K - 2*D
    """

    def __init__(self, name: str, period: int = 14, output_type: str = 'K', **params):
        """
        Args:
            name: 因子名称
            period: KDJ周期
            output_type: 输出类型，可选 'K', 'D', 'J'
        """
        super().__init__(name, period=period, **params)
        self.period = period
        self.output_type = output_type

        # EWM参数：com=2 表示 alpha = 1/(1+com) = 1/3
        self.alpha = 1.0 / 3.0

        # KDJ增量计算状态
        self._kdj_states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        KDJ增量计算

        算法：
        1. 维护N周期的high和low
        2. 计算RSV = (close - min_low) / (max_high - min_low) * 100
        3. K = EMA(RSV, alpha=1/3)
        4. D = EMA(K, alpha=1/3)
        5. J = 3*K - 2*D
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low

        # 初始化状态
        if symbol not in self._kdj_states:
            self._kdj_states[symbol] = {
                'highs': deque(maxlen=self.period),
                'lows': deque(maxlen=self.period),
                'k_value': None,  # K值
                'd_value': None,  # D值
            }
            return None

        state = self._kdj_states[symbol]

        # 收集high和low数据
        state['highs'].append(current_high)
        state['lows'].append(current_low)

        # 检查数据充足性
        if len(state['highs']) < self.period:
            return None

        # 1. 计算RSV
        max_high = max(state['highs'])
        min_low = min(state['lows'])

        # 避免除零
        if abs(max_high - min_low) < 1e-8:
            rsv = 50.0  # 价格无波动时，取中性值
        else:
            rsv = (current_close - min_low) / (max_high - min_low) * 100.0

        # 2. 计算K值 (RSV的EMA)
        if state['k_value'] is None:
            state['k_value'] = rsv  # 初始化
        else:
            state['k_value'] = self.alpha * rsv + (1 - self.alpha) * state['k_value']

        # 3. 计算D值 (K的EMA)
        if state['d_value'] is None:
            state['d_value'] = state['k_value']  # 初始化
        else:
            state['d_value'] = self.alpha * state['k_value'] + (1 - self.alpha) * state['d_value']

        # 4. 计算J值
        j_value = 3 * state['k_value'] - 2 * state['d_value']

        # 根据output_type返回对应的值
        if self.output_type == 'K':
            return float(state['k_value'])
        elif self.output_type == 'D':
            return float(state['d_value'])
        elif self.output_type == 'J':
            return float(j_value)
        else:
            # 默认返回K值
            return float(state['k_value'])

    def get_signal_threshold(self) -> dict:
        """获取信号阈值"""
        return {
            'overbought': 80,   # 超买线
            'oversold': 20,     # 超卖线
            'neutral': 50       # 中性线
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
        self._kdj_states.clear()


class KDJKFactor(KDJFactor):
    """KDJ K线因子"""
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, output_type='K', **params)


class KDJDFactor(KDJFactor):
    """KDJ D线因子"""
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, output_type='D', **params)


class KDJJFactor(KDJFactor):
    """KDJ J线因子"""
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, output_type='J', **params)
