#!/usr/bin/env python3
"""
MACD因子 - Moving Average Convergence Divergence
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class MACDFactor(BaseFactor):
    """
    MACD因子 - 趋势类因子

    原理：
    N1=20 (short_period)
    N2=40 (long_period = 3 * short_period)
    N3=5  (signal_period = int(1.618 * N1))

    DIF(快线) = EMA(CLOSE, N1) - EMA(CLOSE, N2)
    DEA(慢线/信号线) = EMA(DIF, N3)
    MACD柱 = 2 * (DIF - DEA)

    最终因子值 = MACD / MA(MACD, N3) - 1

    因子特征：
    - 衡量快速均线与慢速均线的差值
    - MACD上穿/下穿0: 趋势转换信号
    - MACD柱上穿/下穿0: DIF上穿/下穿DEA信号
    - 归一化处理使因子值更稳定

    实现细节：
    - 使用EWM (指数加权移动平均) 计算短期、长期和信号线
    - alpha_short = 2 / (short_period + 1)
    - alpha_long = 2 / (long_period + 1)
    - alpha_signal = 2 / (signal_period + 1)
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.short_period = period
        self.long_period = 3 * period
        self.signal_period = int(1.618 * period)

        # EWM的alpha参数
        self.alpha_short = 2.0 / (self.short_period + 1)
        self.alpha_long = 2.0 / (self.long_period + 1)
        self.alpha_signal = 2.0 / (self.signal_period + 1)

        # MACD增量计算状态
        self._macd_states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        MACD增量计算

        算法：
        1. 计算短期EMA和长期EMA
        2. DIF = EMA_short - EMA_long
        3. DEA = EMA(DIF)
        4. MACD = 2 * (DIF - DEA)
        5. 归一化: MACD / MA(MACD) - 1
        """
        current_price = market_data.close

        # 初始化状态
        if symbol not in self._macd_states:
            self._macd_states[symbol] = {
                'ema_short': None,     # 短期EMA
                'ema_long': None,      # 长期EMA
                'dea': None,           # 信号线(DIF的EMA)
                'macd_values': [],     # 用于计算MACD均值的历史值
                'count': 0
            }
            return None

        state = self._macd_states[symbol]

        # 1. 更新短期EMA
        if state['ema_short'] is None:
            state['ema_short'] = current_price
        else:
            state['ema_short'] = (self.alpha_short * current_price +
                                 (1 - self.alpha_short) * state['ema_short'])

        # 2. 更新长期EMA
        if state['ema_long'] is None:
            state['ema_long'] = current_price
        else:
            state['ema_long'] = (self.alpha_long * current_price +
                                (1 - self.alpha_long) * state['ema_long'])

        state['count'] += 1

        # 需要至少long_period个数据点才开始计算DIF
        if state['count'] < self.long_period:
            return None

        # 3. 计算DIF (快线)
        dif = state['ema_short'] - state['ema_long']

        # 4. 更新DEA (慢线/信号线 - DIF的EMA)
        if state['dea'] is None:
            state['dea'] = dif
        else:
            state['dea'] = self.alpha_signal * dif + (1 - self.alpha_signal) * state['dea']

        # 需要额外signal_period个数据点来稳定DEA
        if state['count'] < self.long_period + self.signal_period:
            return None

        # 5. 计算MACD柱
        macd = 2 * (dif - state['dea'])

        # 6. 维护MACD历史值用于计算均值
        state['macd_values'].append(macd)
        if len(state['macd_values']) > self.signal_period:
            state['macd_values'].pop(0)

        # 需要足够的MACD历史值才能计算均值
        if len(state['macd_values']) < self.signal_period:
            return None

        # 7. 归一化: MACD / MA(MACD) - 1
        macd_mean = sum(state['macd_values']) / len(state['macd_values'])

        if abs(macd_mean) < 1e-8:  # 避免除零
            return 0.0

        result = macd / macd_mean - 1.0

        return float(result)

    def get_signal_threshold(self) -> dict:
        """获取信号阈值"""
        return {
            'bullish': 0.2,    # 强势上涨
            'bearish': -0.2,   # 强势下跌
            'neutral': 0.0     # 中性
        }

    def interpret_value(self, value: float) -> str:
        """解释因子值含义"""
        thresholds = self.get_signal_threshold()

        if value > thresholds['bullish']:
            return f"强势上涨({value:.3f})"
        elif value < thresholds['bearish']:
            return f"强势下跌({value:.3f})"
        else:
            return f"震荡({value:.3f})"

    def reset(self):
        """重置状态"""
        self._macd_states.clear()
