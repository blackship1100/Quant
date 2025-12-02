#!/usr/bin/env python3
"""
海龟交易法因子

基于海龟交易法的突破策略因子
通过价格突破高低点通道和EMA过滤产生交易信号
"""

import numpy as np
from typing import Optional, Dict, Any, List
from market.factors.base import BaseFactor
from events import KlineEvent


class TurtleTradingFactor(BaseFactor):
    """
    海龟交易法因子

    原理：
    - 入场信号：价格突破20日最高价（做多）或最低价（做空）
    - 出场信号：价格突破10日最低价（平多）或最高价（平空）
    - EMA过滤：可选择使用55日EMA作为趋势过滤器
    - 多空分界线：根据最近突破方向确定当前市场状态

    因子特征：
    - 范围：-1到+1
    - +1：多头入场信号（突破20日高点且通过EMA过滤）
    - -1：空头入场信号（突破20日低点且通过EMA过滤）
    - 0：中性或出场信号
    - 中间值：基于当前位置相对于通道的强度

    参数：
    - ema_filter: 是否启用EMA过滤（默认True）
    - ema_len: EMA周期（默认55）
    - short_enter_len: 入场通道周期（默认20）
    - short_exit_len: 出场通道周期（默认10）
    """

    def __init__(self,
                 name: str,
                 ema_filter: bool = True,
                 ema_len: int = 55,
                 short_enter_len: int = 20,
                 short_exit_len: int = 10,
                 **params):
        super().__init__(name, **params)
        self.ema_filter = ema_filter
        self.ema_len = ema_len
        self.short_enter_len = short_enter_len
        self.short_exit_len = short_exit_len

        # 因子状态管理
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return max(self.ema_len, self.short_enter_len) + 10

    def _calculate_ema(self, values: List[float], period: int) -> float:
        """计算EMA"""
        if len(values) < period:
            return sum(values) / len(values) if values else 0.0

        alpha = 2.0 / (period + 1.0)
        ema = sum(values[:period]) / period

        for i in range(period, len(values)):
            ema = alpha * values[i] + (1 - alpha) * ema

        return ema

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        海龟交易法因子增量计算

        算法步骤：
        1. 维护价格和高低价历史
        2. 计算EMA、最高价和最低价通道
        3. 检测入场和出场信号
        4. 基于信号生成因子值
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low

        # 初始化状态
        if symbol not in self._factor_states:
            max_period = max(self.ema_len, self.short_enter_len, self.short_exit_len)
            self._factor_states[symbol] = {
                'close_history': [],
                'high_history': [],
                'low_history': [],
                'max_history': max_period + 10,
                'prev_highest_20': None,
                'prev_lowest_20': None,
                'prev_highest_10': None,
                'prev_lowest_10': None,
                'position_state': 0,  # 0: neutral, 1: long, -1: short
                'last_signal_bars': 0
            }

        state = self._factor_states[symbol]

        # 更新历史数据
        state['close_history'].append(current_close)
        state['high_history'].append(current_high)
        state['low_history'].append(current_low)
        
        # 保持历史数据长度
        for key in ['close_history', 'high_history', 'low_history']:
            if len(state[key]) > state['max_history']:
                state[key] = state[key][-state['max_history']:]

        # 需要足够的数据
        min_required = max(self.ema_len, self.short_enter_len, self.short_exit_len)
        if len(state['close_history']) < min_required:
            return None

        # 1. 计算EMA
        ema = self._calculate_ema(state['close_history'], self.ema_len)

        # 2. 计算通道
        highest_20 = max(state['high_history'][-self.short_enter_len:])
        lowest_20 = min(state['low_history'][-self.short_enter_len:])
        highest_10 = max(state['high_history'][-self.short_exit_len:])
        lowest_10 = min(state['low_history'][-self.short_exit_len:])

        # 3. 检测突破信号
        # 入场信号
        s1_enter_long = False
        s1_enter_short = False
        s1_exit_long = False
        s1_exit_short = False

        # Pine Script: if high == highest_20[1] or crossover(high,highest_20[1])
        if state['prev_highest_20'] is not None:
            # 多头入场：突破20日高点
            if current_high >= state['prev_highest_20']:
                if self.ema_filter:
                    if current_low >= ema:
                        s1_enter_long = True
                else:
                    s1_enter_long = True
            
            # 空头入场：突破20日低点
            if current_low <= state['prev_lowest_20']:
                if self.ema_filter:
                    if current_high <= ema:
                        s1_enter_short = True
                else:
                    s1_enter_short = True

        # Pine Script: if low == lowest_10[1] or crossover(lowest_20[1],low)
        if state['prev_lowest_10'] is not None:
            # 多头出场：跌破10日低点
            if current_low <= state['prev_lowest_10']:
                s1_exit_long = True

        if state['prev_highest_10'] is not None:
            # 空头出场：突破10日高点
            if current_high >= state['prev_highest_10']:
                s1_exit_short = True

        # 更新前值
        state['prev_highest_20'] = highest_20
        state['prev_lowest_20'] = lowest_20
        state['prev_highest_10'] = highest_10
        state['prev_lowest_10'] = lowest_10

        # 4. 状态管理和信号生成
        factor_value = 0.0
        
        if s1_enter_long:
            state['position_state'] = 1
            state['last_signal_bars'] = 0
            factor_value = 1.0  # 强烈多头信号
        elif s1_enter_short:
            state['position_state'] = -1
            state['last_signal_bars'] = 0
            factor_value = -1.0  # 强烈空头信号
        elif s1_exit_long and state['position_state'] == 1:
            state['position_state'] = 0
            state['last_signal_bars'] = 0
            factor_value = -0.3  # 多头出场信号
        elif s1_exit_short and state['position_state'] == -1:
            state['position_state'] = 0
            state['last_signal_bars'] = 0
            factor_value = 0.3  # 空头出场信号
        else:
            # 计算当前位置相对于通道的强度
            if state['position_state'] == 1:
                # 持有多头，计算相对于通道的位置
                channel_position = (current_close - lowest_20) / (highest_20 - lowest_20) if highest_20 != lowest_20 else 0.5
                factor_value = 0.3 + 0.4 * channel_position  # 0.3 到 0.7
            elif state['position_state'] == -1:
                # 持有空头，计算相对于通道的位置
                channel_position = (current_close - lowest_20) / (highest_20 - lowest_20) if highest_20 != lowest_20 else 0.5
                factor_value = -0.3 - 0.4 * (1 - channel_position)  # -0.7 到 -0.3
            else:
                # 中性状态，信号强度随时间衰减
                state['last_signal_bars'] += 1
                decay_factor = max(0, 1 - state['last_signal_bars'] / 10)
                factor_value = 0.0 * decay_factor

        return float(np.clip(factor_value, -1.0, 1.0))

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value >= 0.9:
            return f"突破入场做多 ({value:.2f})"
        elif value >= 0.5:
            return f"持有多头 ({value:.2f})"
        elif value > 0:
            return f"偏多或出场 ({value:.2f})"
        elif value <= -0.9:
            return f"突破入场做空 ({value:.2f})"
        elif value <= -0.5:
            return f"持有空头 ({value:.2f})"
        elif value < 0:
            return f"偏空或出场 ({value:.2f})"
        else:
            return f"中性观望 ({value:.2f})"

    def __str__(self) -> str:
        return f"TurtleTradingFactor(ema={self.ema_len},enter={self.short_enter_len},exit={self.short_exit_len})"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================

// This source code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/
//@version=4
study(title="028.海龟交易法", overlay=true)

col_green = #26a69a
col_lightgreen = #b2dfdb
col_red = #ef5350
col_lightred = #ffcdd2
col_blue = #2196f3
col_yellow = #ff9800
col_pink = #f5497a
col_purple = #d60f94
col_darkblue = #119999
col_black = #000000
col_gray = #d1d4dc

ema_filter = input(title="EMA线过滤", type=input.bool, defval=true)
ema_len = input(55,"EMA周期", minval=1)
short_enter_len = input(20,"入场", minval=1)
short_exit_len = input(10, "出场", minval=1)

show_lines = input(title="显示高低点线", type=input.bool, defval=false)
show_signals = input(title="显示买卖信号", type=input.bool, defval=true)
show_highlight = input(title="显示背景高亮", type=input.bool, defval=true)

ema  = ema(close, ema_len)
lowest_20 = lowest(low, short_enter_len)
highest_20 = highest(high, short_enter_len)
lowest_10 = lowest(low, short_exit_len)
highest_10 = highest(high, short_exit_len)

plot(ema_filter ? ema : na, color=col_purple, linewidth=3)
plot(show_lines ? highest_20 : na, color=col_purple)
plot(show_lines ? lowest_20 : na, color=col_purple)
plot(show_lines ? highest_10 : na, color=col_green)
plot(show_lines ? lowest_10 : na, color=col_green)

s1_upper = plot(highest_20, editable=false, transp=100)
s1_lower = plot(lowest_20, editable=false, transp=100)

s1_enter_long = if high == highest_20[1] or crossover(high,highest_20[1])
    if ema_filter
        if low >= ema
            true
        else
            false
    else
        true
else
    false
s1_exit_long = if low == lowest_10[1] or crossover(lowest_20[1],low)
    true
else
    false
s1_enter_short = if low == lowest_20[1] or crossover(lowest_20[1],low)
    if ema_filter
        if high <= ema
            true
        else
            false
    else
        true
else
    false
s1_exit_short = if high == highest_10[1] or crossover(high,highest_10[1])
    true
else
    false

O1= barssince(s1_enter_long)
O2= barssince(s1_enter_short)
O3= barssince(s1_exit_long)
O4= barssince(s1_exit_short)

E1= barssince(s1_enter_long[1])
E2= barssince(s1_enter_short[1])
E3= barssince(s1_exit_long[1])
E4= barssince(s1_exit_short[1])

if show_signals and s1_enter_long and O3<O1[1]
    label.new(bar_index, low, style = label.style_labelup, text="Open Buy\n@"+tostring(highest_20[1]), color = col_blue, textcolor = color.white, textalign=text.align_left)

if show_signals and s1_exit_long and O1<O3[1]
    label.new(bar_index, low, style = label.style_labelup, text="Close Buy\n@"+tostring(lowest_10[1]), color = col_blue, textcolor = color.white, textalign=text.align_left)

if show_signals and s1_enter_short and O4<O2[1]
    label.new(bar_index, high, style = label.style_labeldown, text="Open Sell\n@"+tostring(lowest_20[1]), color = col_pink, textcolor = color.white, textalign=text.align_left)

if show_signals and s1_exit_short and O2<O4[1]
    label.new(bar_index, high, style = label.style_labeldown, text="Close Sell\n@"+tostring(highest_10[1]), color = col_pink, textcolor = color.white, textalign=text.align_left)

mid_20_10=iff(barssince(high>=highest_20[1])<=barssince(low<=lowest_20[1]),lowest_10,highest_10)
// mid_20_10 = avg(highest_20, lowest_20)
s1_mid=plot(mid_20_10, color=col_yellow, title="多空分界线", linewidth=1)

s1_color1= show_highlight and min(O1,O2,O3)==O1 ? col_blue : na
s1_color2= show_highlight and min(O1,O2,O4)==O2 ? col_pink : na
fill(s1_upper, s1_mid, color=s1_color1, transp=90, title="Buy Background")
fill(s1_lower, s1_mid, color=s1_color2, transp=90, title="Sell Background")

=============================================================================
实现说明：
=============================================================================

此因子代码由pine_to_python_converter.py自动生成
包含基础框架和辅助函数，但核心计算逻辑需要手动实现

建议实现步骤：
1. 理解Pine Script的指标逻辑
2. 在_calculate方法中实现对应的Python计算
3. 设计合理的因子值返回规则（-1到+1）
4. 测试因子的IC值和稳定性

"""
