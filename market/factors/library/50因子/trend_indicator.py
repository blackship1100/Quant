#!/usr/bin/env python3
"""
趋势指标因子

基于EMA差值和ATR的趋势判断因子
通过快慢EMA差值与ATR的比较，结合均线交叉判断趋势
"""

import numpy as np
from typing import Optional, Dict, Any, List
from market.factors.base import BaseFactor
from events import KlineEvent


class TrendIndicatorFactor(BaseFactor):
    """
    趋势指标因子

    原理：
    - 快慢EMA差值：计算快速和慢速EMA的差值
    - ATR过滤：差值需要超过ATR的一定倍数才确认趋势
    - EMA/SMA交叉：短期EMA和长期SMA的交叉作为辅助确认
    - 多头条件：ema_diff > atr_margin * ATR 且 ema_cross > sma_cross
    - 空头条件：ema_diff < -atr_margin * ATR 且 ema_cross < sma_cross

    因子特征：
    - 范围：-1到+1
    - +1：强烈多头趋势（买入信号）
    - -1：强烈空头趋势（卖出信号）
    - 0：无明确趋势
    - 中间值：基于趋势强度的分级

    参数：
    - ema_fast: 快速EMA周期（默认30）
    - ema_slow: 慢速EMA周期（默认60）
    - atr_length: ATR计算周期（默认60）
    - atr_margin: ATR倍数（默认0.3）
    - ema_cross: 交叉EMA周期（默认20）
    - sma_cross: 交叉SMA周期（默认140）
    """

    def __init__(self,
                 name: str,
                 ema_fast: int = 30,
                 ema_slow: int = 60,
                 atr_length: int = 60,
                 atr_margin: float = 0.3,
                 ema_cross: int = 20,
                 sma_cross: int = 140,
                 **params):
        super().__init__(name, **params)
        self.ema_fast = ema_fast
        self.ema_slow = ema_slow
        self.atr_length = atr_length
        self.atr_margin = atr_margin
        self.ema_cross = ema_cross
        self.sma_cross = sma_cross

        # 因子状态管理
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return max(self.ema_fast, self.ema_slow, self.atr_length, self.ema_cross, self.sma_cross) + 10

    def _calculate_ema(self, values: List[float], period: int) -> float:
        """计算EMA"""
        if len(values) < period:
            return sum(values) / len(values) if values else 0.0

        alpha = 2.0 / (period + 1.0)
        ema = sum(values[:period]) / period

        for i in range(period, len(values)):
            ema = alpha * values[i] + (1 - alpha) * ema

        return ema

    def _calculate_sma(self, values: List[float], period: int) -> float:
        """计算SMA"""
        if len(values) < period:
            return sum(values) / len(values) if values else 0.0
        return sum(values[-period:]) / period

    def _calculate_tr(self, high: float, low: float, prev_close: float) -> float:
        """计算真实波幅"""
        hl = high - low
        hc = abs(high - prev_close)
        lc = abs(low - prev_close)
        return max(hl, hc, lc)

    def _calculate_atr(self, tr_values: List[float], period: int) -> float:
        """计算ATR（使用RMA平滑）"""
        if len(tr_values) < period:
            return sum(tr_values) / len(tr_values) if tr_values else 0.0

        # 使用RMA（类似EMA但alpha不同）
        alpha = 1.0 / period
        atr = sum(tr_values[:period]) / period

        for i in range(period, len(tr_values)):
            atr = alpha * tr_values[i] + (1 - alpha) * atr

        return atr

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        趋势指标因子增量计算

        算法步骤：
        1. 维护价格和高低价历史
        2. 计算快慢EMA及其差值
        3. 计算ATR
        4. 判断多空趋势条件
        5. 计算EMA/SMA交叉
        6. 综合生成因子值
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low

        # 初始化状态
        if symbol not in self._factor_states:
            max_period = max(self.ema_fast, self.ema_slow, self.atr_length, self.ema_cross, self.sma_cross)
            self._factor_states[symbol] = {
                'close_history': [],
                'high_history': [],
                'low_history': [],
                'tr_history': [],
                'max_history': max_period + 10,
                'prev_close': None,
                'is_long': False
            }

        state = self._factor_states[symbol]

        # 更新历史数据
        state['close_history'].append(current_close)
        state['high_history'].append(current_high)
        state['low_history'].append(current_low)

        # 计算TR
        if state['prev_close'] is not None:
            tr = self._calculate_tr(current_high, current_low, state['prev_close'])
            state['tr_history'].append(tr)

        state['prev_close'] = current_close

        # 保持历史数据长度
        for key in ['close_history', 'high_history', 'low_history', 'tr_history']:
            if len(state[key]) > state['max_history']:
                state[key] = state[key][-state['max_history']:]

        # 需要足够的数据
        min_required = max(self.ema_fast, self.ema_slow, self.atr_length, self.ema_cross, self.sma_cross)
        if len(state['close_history']) < min_required or len(state['tr_history']) < self.atr_length:
            return None

        # 1. 计算快慢EMA
        ema_fast = self._calculate_ema(state['close_history'], self.ema_fast)
        ema_slow = self._calculate_ema(state['close_history'], self.ema_slow)
        ema_diff = ema_fast - ema_slow

        # 2. 计算ATR
        atr = self._calculate_atr(state['tr_history'], self.atr_length)

        # 3. 判断趋势
        atr_threshold = self.atr_margin * atr
        ema_bull = ema_diff > atr_threshold
        ema_bear = ema_diff < -atr_threshold

        # 4. 计算EMA/SMA交叉
        ema_cross_val = self._calculate_ema(state['close_history'], self.ema_cross)
        sma_cross_val = self._calculate_sma(state['close_history'], self.sma_cross)
        ema_cross_bull = ema_cross_val > sma_cross_val
        ema_cross_bear = ema_cross_val < sma_cross_val

        # 5. 综合判断买卖信号
        buy_bull = ema_bull and ema_cross_bull
        sell_bear = ema_bear and ema_cross_bear

        # Pine Script状态机逻辑
        is_buy = (not state['is_long']) and buy_bull
        is_sell = state['is_long'] and sell_bear

        # 更新状态
        if is_buy:
            state['is_long'] = True
        elif is_sell:
            state['is_long'] = False

        # 6. 生成因子值
        factor_value = 0.0

        if is_buy:
            factor_value = 1.0  # 买入信号
        elif is_sell:
            factor_value = -1.0  # 卖出信号
        elif state['is_long']:
            # 持有多头，根据趋势强度分级
            if buy_bull:
                # 趋势依然强劲
                strength = min(abs(ema_diff) / atr, 3.0) / 3.0  # 标准化到0-1
                factor_value = 0.5 + 0.3 * strength  # 0.5到0.8
            else:
                # 趋势减弱
                factor_value = 0.3
        else:
            # 未持仓或持有空头
            if ema_bull and ema_cross_bull:
                # 出现多头趋势但还未买入
                factor_value = 0.6
            elif sell_bear:
                # 空头趋势强劲
                strength = min(abs(ema_diff) / atr, 3.0) / 3.0
                factor_value = -0.5 - 0.3 * strength  # -0.8到-0.5
            elif ema_bear and ema_cross_bear:
                # 出现空头趋势
                factor_value = -0.6
            elif ema_cross_bull:
                # 仅交叉多头
                factor_value = 0.2
            elif ema_cross_bear:
                # 仅交叉空头
                factor_value = -0.2
            else:
                # 中性
                factor_value = 0.0

        return float(np.clip(factor_value, -1.0, 1.0))

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value >= 0.9:
            return f"买入信号 ({value:.2f})"
        elif value >= 0.6:
            return f"强多头趋势 ({value:.2f})"
        elif value >= 0.3:
            return f"多头趋势 ({value:.2f})"
        elif value > 0:
            return f"偏多 ({value:.2f})"
        elif value <= -0.9:
            return f"卖出信号 ({value:.2f})"
        elif value <= -0.6:
            return f"强空头趋势 ({value:.2f})"
        elif value <= -0.3:
            return f"空头趋势 ({value:.2f})"
        elif value < 0:
            return f"偏空 ({value:.2f})"
        else:
            return f"中性 ({value:.2f})"

    def __str__(self) -> str:
        return f"TrendIndicatorFactor(ema={self.ema_fast}/{self.ema_slow},atr={self.atr_length})"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================

//@version=5
indicator('042.趋势指标', overlay=true, timeframe = "D")
ema_fast_input = input(defval = 30, title = "EMA Fast")
ema_slow_input = input(defval = 60, title = "EMA Slow")
atr_length_input = input(defval = 60, title = "ATR Length")
atr_margin_input = input(defval = 0.3, title = "ATR Margin")
ema_cross_input = input(defval = 20, title = "EMA Cross")
sma_cross_input = input(defval = 140, title = "SMA Cross")
ema_fast = ta.ema(close, ema_fast_input)
ema_slow = ta.ema(close, ema_slow_input)
ema_diff = ema_fast - ema_slow
ema_bull = ema_diff > atr_margin_input * ta.atr(atr_length_input)
ema_bear = ema_diff < -atr_margin_input * ta.atr(atr_length_input)
ema_cross = ta.ema(close, ema_cross_input)
sma_cross = ta.sma(close, sma_cross_input)
ema_cross_bull = ema_cross > sma_cross
ema_cross_bear = ema_cross < sma_cross
var is_long = false
buy_bull = ema_bull and ema_cross_bull
sell_bear = ema_bear and ema_cross_bear
is_buy = not is_long and buy_bull
is_sell = is_long and sell_bear
is_long := is_buy ? true : is_sell ? false : is_long
plotshape(is_buy, text='Bull', title="Bull", color=color.new(color.green, 0), textcolor=color.new(color.white, 0), style=shape.labelup, size=size.normal, location=location.belowbar)
plotshape(is_sell, text='Bear', title="Bear", color=color.new(color.red, 0), textcolor=color.new(color.white, 0), style=shape.labeldown, size=size.normal, location=location.abovebar)

=============================================================================
"""
