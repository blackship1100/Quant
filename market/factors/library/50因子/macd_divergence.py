#!/usr/bin/env python3
"""
MACD背离版

原始Pine Script指标转换而来 - 检测MACD与价格的背离
"""

import numpy as np
from typing import Optional, Dict, Any, Deque
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MACDDivergenceFactor(BaseFactor):
    """
    MACD背离版

    原理：
    检测MACD与价格的背离信号
    - 牛市背离: 价格创新低，但MACD未创新低
    - 熊市背离: 价格创新高，但MACD未创新高

    因子特征：
    - 检测pivot点(转折点)
    - 识别背离形态
    - 归一化到[-1, 1]范围

    参数：
    - fast_length: 快线周期，默认12
    - slow_length: 慢线周期，默认26
    - signal_length: 信号线周期，默认9
    - lbL: 左侧回溯周期，默认12
    - lbR: 右侧回溯周期，默认1
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)

        self.fast_length = params.get('fast_length', 12)
        self.slow_length = params.get('slow_length', 26)
        self.signal_length = params.get('signal_length', 9)
        self.lbL = params.get('lbL', 12)
        self.lbR = params.get('lbR', 1)
        self.range_lower = params.get('range_lower', 1)
        self.range_upper = params.get('range_upper', 100)

        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return max(self.slow_length, self.lbL + self.lbR) + self.range_upper + 10

    def _calculate_ema(self, value: float, prev_ema: Optional[float], period: int) -> float:
        """计算EMA"""
        alpha = 2.0 / (period + 1.0)
        if prev_ema is None:
            return value
        return alpha * value + (1 - alpha) * prev_ema

    def _find_pivot_low(self, values: Deque, lbL: int, lbR: int) -> bool:
        """查找pivot低点"""
        if len(values) < lbL + lbR + 1:
            return False

        # 中心点位置
        center_idx = lbL
        center_val = values[center_idx]

        # 检查左侧是否都大于中心点
        for i in range(lbL):
            if values[i] <= center_val:
                return False

        # 检查右侧是否都大于中心点
        for i in range(center_idx + 1, center_idx + 1 + lbR):
            if i < len(values) and values[i] <= center_val:
                return False

        return True

    def _find_pivot_high(self, values: Deque, lbL: int, lbR: int) -> bool:
        """查找pivot高点"""
        if len(values) < lbL + lbR + 1:
            return False

        center_idx = lbL
        center_val = values[center_idx]

        # 检查左侧是否都小于中心点
        for i in range(lbL):
            if values[i] >= center_val:
                return False

        # 检查右侧是否都小于中心点
        for i in range(center_idx + 1, center_idx + 1 + lbR):
            if i < len(values) and values[i] >= center_val:
                return False

        return True

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        因子增量计算

        检测MACD与价格的背离
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low

        if symbol not in self._factor_states:
            max_history = self.lbL + self.lbR + self.range_upper + 10
            self._factor_states[symbol] = {
                'fast_ema': None,
                'slow_ema': None,
                'signal_ema': None,
                'macd_history': deque(maxlen=max_history),
                'high_history': deque(maxlen=max_history),
                'low_history': deque(maxlen=max_history),
                'pivot_low_bars': [],  # 记录pivot low出现的bar数
                'pivot_high_bars': [],  # 记录pivot high出现的bar数
                'count': 0,
                'last_bull_signal': 0,
                'last_bear_signal': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1

        # 1. 计算MACD
        state['fast_ema'] = self._calculate_ema(current_close, state['fast_ema'], self.fast_length)
        state['slow_ema'] = self._calculate_ema(current_close, state['slow_ema'], self.slow_length)
        macd = state['fast_ema'] - state['slow_ema']

        state['signal_ema'] = self._calculate_ema(macd, state['signal_ema'], self.signal_length)

        # 2. 保存历史
        state['macd_history'].append(macd)
        state['high_history'].append(current_high)
        state['low_history'].append(current_low)

        # 需要足够数据
        min_periods = max(self.slow_length, self.lbL + self.lbR) + 10
        if state['count'] < min_periods:
            return None

        # 3. 检测pivot点
        plFound = self._find_pivot_low(state['macd_history'], self.lbL, self.lbR)
        phFound = self._find_pivot_high(state['macd_history'], self.lbL, self.lbR)

        # 4. 检测背离
        bullCond = False
        bearCond = False

        if plFound:
            # 记录pivot low
            state['pivot_low_bars'].append(0)

        if phFound:
            # 记录pivot high
            state['pivot_high_bars'].append(0)

        # 更新bars计数
        state['pivot_low_bars'] = [b + 1 for b in state['pivot_low_bars'] if b < self.range_upper]
        state['pivot_high_bars'] = [b + 1 for b in state['pivot_high_bars'] if b < self.range_upper]

        # 检测牛市背离 (价格新低，MACD未新低)
        if plFound and len(state['pivot_low_bars']) >= 2:
            # 找到上一个pivot low
            for bars_ago in state['pivot_low_bars']:
                if self.range_lower <= bars_ago <= self.range_upper:
                    if bars_ago + self.lbR < len(state['low_history']) and bars_ago + self.lbR < len(state['macd_history']):
                        prev_low = state['low_history'][-(bars_ago + self.lbR + 1)]
                        prev_macd = state['macd_history'][-(bars_ago + self.lbR + 1)]
                        curr_low = state['low_history'][self.lbR] if self.lbR < len(state['low_history']) else current_low
                        curr_macd = state['macd_history'][self.lbR] if self.lbR < len(state['macd_history']) else macd

                        # 牛市背离: 价格新低但MACD更高
                        if curr_low < prev_low and curr_macd > prev_macd:
                            bullCond = True
                            state['last_bull_signal'] = state['count']
                            break

        # 检测熊市背离 (价格新高，MACD未新高)
        if phFound and len(state['pivot_high_bars']) >= 2:
            for bars_ago in state['pivot_high_bars']:
                if self.range_lower <= bars_ago <= self.range_upper:
                    if bars_ago + self.lbR < len(state['high_history']) and bars_ago + self.lbR < len(state['macd_history']):
                        prev_high = state['high_history'][-(bars_ago + self.lbR + 1)]
                        prev_macd = state['macd_history'][-(bars_ago + self.lbR + 1)]
                        curr_high = state['high_history'][self.lbR] if self.lbR < len(state['high_history']) else current_high
                        curr_macd = state['macd_history'][self.lbR] if self.lbR < len(state['macd_history']) else macd

                        # 熊市背离: 价格新高但MACD更低
                        if curr_high > prev_high and curr_macd < prev_macd:
                            bearCond = True
                            state['last_bear_signal'] = state['count']
                            break

        # 5. 归一化输出
        # 基于MACD值和背离信号
        if current_close > 0:
            base_signal = macd / current_close

            # 背离信号加权
            signal_decay = 20  # 信号衰减周期
            if bullCond or (state['count'] - state['last_bull_signal']) < signal_decay:
                strength = 1.0 - (state['count'] - state['last_bull_signal']) / signal_decay
                return float(np.clip(base_signal * 10 + strength * 0.5, -1, 1))
            elif bearCond or (state['count'] - state['last_bear_signal']) < signal_decay:
                strength = 1.0 - (state['count'] - state['last_bear_signal']) / signal_decay
                return float(np.clip(base_signal * 10 - strength * 0.5, -1, 1))
            else:
                return float(np.clip(base_signal * 10, -1, 1))

        return 0.0

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value > 0.5:
            return f"牛市背离(买入): {value:.4f}"
        elif value > 0:
            return f"上涨倾向: {value:.4f}"
        elif value < -0.5:
            return f"熊市背离(卖出): {value:.4f}"
        elif value < 0:
            return f"下跌倾向: {value:.4f}"
        else:
            return f"中性: {value:.4f}"

    def __str__(self) -> str:
        return f"MACDDivergenceFactor(MACD_Divergence)"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================

//@version=4
study(title="018.MACD背离版")

fast_length = input(title="Fast Length", type=input.integer, defval=12)
slow_length = input(title="Slow Length", type=input.integer, defval=26)
signal_length = input(title="Signal Smoothing", type=input.integer, defval = 9)
lbR = 1
lbL = 12
rangeUpper = 100
rangeLower = 1

fast_ma = ema(src, fast_length)
slow_ma = ema(src, slow_length)
macd = fast_ma - slow_ma
signal = ema(macd, signal_length)

plFound = na(pivotlow(macd, lbL, lbR)) ? false : true
phFound = na(pivothigh(macd, lbL, lbR)) ? false : true

_inRange(cond) =>
    bars = barssince(cond == true)
    rangeLower <= bars and bars <= rangeUpper

oscHL = macd[lbR] > valuewhen(plFound, macd[lbR], 1) and _inRange(plFound[1])
priceLL = low[lbR] < valuewhen(plFound, low[lbR], 1)
bullCond = priceLL and oscHL and plFound

oscLH = macd[lbR] < valuewhen(phFound, macd[lbR], 1) and _inRange(phFound[1])
priceHH = high[lbR] > valuewhen(phFound, high[lbR], 1)
bearCond = priceHH and oscLH and phFound

=============================================================================
"""
