#!/usr/bin/env python3
"""
MACD快速版

原始Pine Script指标转换而来 - 使用DEMA(双重指数移动平均)加速响应
"""

import numpy as np
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class MACDFastFactor(BaseFactor):
    """
    MACD快速版

    原理：
    使用双重指数移动平均(DEMA)代替标准EMA，使MACD对价格变化反应更快

    DEMA公式: DEMA = 2 * EMA - EMA(EMA)

    因子特征：
    - 快速MACD线和信号线的交叉
    - 归一化到[-1, 1]范围
    - 正值表示看涨，负值表示看跌

    参数：
    - fast_length: 快线周期，默认12
    - slow_length: 慢线周期，默认26
    - signal_length: 信号线周期，默认9
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)

        self.fast_length = params.get('fast_length', 12)
        self.slow_length = params.get('slow_length', 26)
        self.signal_length = params.get('signal_length', 9)

        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return max(self.slow_length, self.signal_length) * 2 + 10

    def _calculate_ema(self, value: float, prev_ema: Optional[float], period: int) -> float:
        """计算EMA"""
        alpha = 2.0 / (period + 1.0)
        if prev_ema is None:
            return value
        return alpha * value + (1 - alpha) * prev_ema

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        因子增量计算

        使用DEMA计算快速MACD
        """
        current_close = market_data.close

        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'fast_ma1': None,  # EMA(close, fast_length)
                'fast_ma2': None,  # EMA(fast_ma1, fast_length)
                'slow_ma1': None,  # EMA(close, slow_length)
                'slow_ma2': None,  # EMA(slow_ma1, slow_length)
                'signal1': None,   # EMA(macd, signal_length)
                'signal2': None,   # EMA(signal1, signal_length)
                'prev_macd': None,
                'prev_signal': None,
                'count': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1

        # 1. 计算快线的DEMA
        state['fast_ma1'] = self._calculate_ema(current_close, state['fast_ma1'], self.fast_length)
        state['fast_ma2'] = self._calculate_ema(state['fast_ma1'], state['fast_ma2'], self.fast_length)
        fast_ma = state['fast_ma1'] * 2 - state['fast_ma2']

        # 2. 计算慢线的DEMA
        state['slow_ma1'] = self._calculate_ema(current_close, state['slow_ma1'], self.slow_length)
        state['slow_ma2'] = self._calculate_ema(state['slow_ma1'], state['slow_ma2'], self.slow_length)
        slow_ma = state['slow_ma1'] * 2 - state['slow_ma2']

        # 3. 计算MACD
        macd = fast_ma - slow_ma

        # 4. 计算信号线的DEMA
        state['signal1'] = self._calculate_ema(macd, state['signal1'], self.signal_length)
        state['signal2'] = self._calculate_ema(state['signal1'], state['signal2'], self.signal_length)
        signal = state['signal1'] * 2 - state['signal2']

        # 5. 计算柱状图
        hist = macd - signal

        # 需要足够数据才返回值
        min_periods = max(self.slow_length, self.signal_length) * 2
        if state['count'] < min_periods:
            state['prev_macd'] = macd
            state['prev_signal'] = signal
            return None

        # 6. 检测交叉信号
        crossover = False  # MACD上穿信号线(买入)
        crossunder = False  # MACD下穿信号线(卖出)

        if state['prev_macd'] is not None and state['prev_signal'] is not None:
            # 上穿: 前一个MACD <= signal，当前MACD > signal
            if state['prev_macd'] <= state['prev_signal'] and macd > signal:
                crossover = True
            # 下穿: 前一个MACD >= signal，当前MACD < signal
            elif state['prev_macd'] >= state['prev_signal'] and macd < signal:
                crossunder = True

        state['prev_macd'] = macd
        state['prev_signal'] = signal

        # 7. 归一化输出到[-1, 1]
        # 基于hist的归一化，交叉时加强信号
        if current_close > 0:
            # 使用hist相对于价格的比例
            base_signal = hist / current_close

            # 交叉信号加权
            if crossover:
                return float(np.clip(base_signal + 0.5, -1, 1))
            elif crossunder:
                return float(np.clip(base_signal - 0.5, -1, 1))
            else:
                return float(np.clip(base_signal * 10, -1, 1))  # 放大10倍使其更敏感

        return 0.0

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value > 0.5:
            return f"强烈买入信号: {value:.4f}"
        elif value > 0:
            return f"买入倾向: {value:.4f}"
        elif value < -0.5:
            return f"强烈卖出信号: {value:.4f}"
        elif value < 0:
            return f"卖出倾向: {value:.4f}"
        else:
            return f"中性: {value:.4f}"

    def __str__(self) -> str:
        return f"MACDFastFactor(MACD_DEMA)"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================

// This source code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/
//@version=4
study(title="017.MACD快速版")

// Getting inputs
fast_length = input(title="Fast Length", type=input.integer, defval=12)
slow_length = input(title="Slow Length", type=input.integer, defval=26)
src = input(title="Source", type=input.source, defval=close)
signal_length = input(title="Signal Smoothing", type=input.integer, minval = 1, maxval = 50, defval = 9)

// Calculating - 使用DEMA加速
fast_ma1 = ema(src, fast_length)
fast_ma2 = ema(fast_ma1, fast_length)
fast_ma = fast_ma1 * 2 - fast_ma2  // DEMA

slow_ma1 = ema(src, slow_length)
slow_ma2 = ema(slow_ma1, slow_length)
slow_ma = slow_ma1 * 2 - slow_ma2  // DEMA

macd = fast_ma - slow_ma

signal1 = ema(macd, signal_length)
signal2 = ema(signal1, signal_length)
signal = signal1 * 2 - signal2  // DEMA信号线

hist = macd - signal

=============================================================================
"""
