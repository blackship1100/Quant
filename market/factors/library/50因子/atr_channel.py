#!/usr/bin/env python3
"""
ATR通道 - 基于ATR的波动通道

基于Pine Script指标转换
"""

import numpy as np
from typing import Optional, Dict, Any, List
from market.factors.base import BaseFactor
from events import KlineEvent


class ATRChannelFactor(BaseFactor):
    """
    ATR通道 - 基于ATR的波动通道

    原理：
    使用ATR（平均真实波幅）构建价格通道：
    - 中轨 = EMA(close, length)
    - 上轨 = 中轨 + EMA(ATR, length) * multiplier
    - 下轨 = 中轨 - EMA(ATR, length) * multiplier

    交易信号：
    - 价格突破上轨：看涨
    - 价格跌破下轨：看跌
    - 价格在通道内：根据相对位置判断

    因子特征：
    - 返回值范围: -1到+1
    - +1: 价格在上轨之上（强势突破）
    - -1: 价格在下轨之下（弱势突破）
    - 0: 价格在中轨附近
    - 中间值：根据价格在通道中的相对位置标准化

    参数：
    - atr_period: ATR计算周期（默认10）
    - channel_mult: 通道宽度倍数（默认2.0）
    - ema_period: EMA周期（默认10）
    """

    def __init__(self,
                 name: str,
                 atr_period: int = 10,
                 channel_mult: float = 2.0,
                 ema_period: int = 10,
                 **params):
        super().__init__(name, **params)
        self.atr_period = atr_period
        self.channel_mult = channel_mult
        self.ema_period = ema_period

        # 因子状态管理
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return 1

    def _calculate_true_range(self, high: float, low: float, prev_close: float) -> float:
        """计算真实波幅（True Range）"""
        return max(
            high - low,                    # 当前高低价差
            abs(high - prev_close),        # 当前高价与前收盘价差
            abs(low - prev_close)          # 当前低价与前收盘价差
        )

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

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        因子增量计算

        算法步骤：
        1. 维护价格历史
        2. 计算技术指标
        3. 生成交易信号
        4. 返回标准化因子值
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low
        current_volume = market_data.volume

        # 初始化状态
        if symbol not in self._factor_states:
            max_period = max(self.atr_period, self.ema_period)
            self._factor_states[symbol] = {
                'price_history': [],
                'max_price_history': max(max_period + 10, 100),
                'high_history': [],
                'max_high_history': max(max_period + 10, 100),
                'low_history': [],
                'max_low_history': max(max_period + 10, 100),
                'tr_history': [],
                'max_tr_history': max(max_period + 10, 100),
                'prev_close': None
            }

        state = self._factor_states[symbol]

        # 计算True Range
        if state['prev_close'] is not None:
            tr = self._calculate_true_range(current_high, current_low, state['prev_close'])
            state['tr_history'].append(tr)
        if 'max_tr_history' in state and len(state['tr_history']) > state['max_tr_history']:
            state['tr_history'] = state['tr_history'][-state['max_tr_history']:]

        # 更新历史数据
        state['price_history'].append(current_close)
        if 'max_price_history' in state and len(state['price_history']) > state['max_price_history']:
            state['price_history'] = state['price_history'][-state['max_price_history']:]
        state['high_history'].append(current_high)
        if 'max_high_history' in state and len(state['high_history']) > state['max_high_history']:
            state['high_history'] = state['high_history'][-state['max_high_history']:]
        state['low_history'].append(current_low)
        if 'max_low_history' in state and len(state['low_history']) > state['max_low_history']:
            state['low_history'] = state['low_history'][-state['max_low_history']:]
        state['prev_close'] = current_close

        # 需要足够的数据
        min_required = max(self.atr_period, self.ema_period)
        if len(state['price_history']) < min_required or len(state['tr_history']) < min_required:
            return None

        # 计算中轨（价格的EMA）
        price_list = list(state['price_history'])
        middle_line = self._calculate_ema(price_list, self.ema_period)

        # 计算ATR（True Range的EMA）
        tr_list = list(state['tr_history'])
        atr = self._calculate_ema(tr_list, self.atr_period)

        # 计算上轨和下轨
        upper_line = middle_line + atr * self.channel_mult
        lower_line = middle_line - atr * self.channel_mult

        # 计算价格在通道中的相对位置
        if upper_line == lower_line:
            # 避免除零
            return 0.0

        # 价格相对位置：-1（下轨）到 +1（上轨）
        # (price - middle) / (upper - middle)
        # 如果价格在上轨之上，返回值 > 1
        # 如果价格在下轨之下，返回值 < -1
        channel_width = upper_line - middle_line

        if channel_width > 0:
            position = (current_close - middle_line) / channel_width
            # 限制在[-1.5, 1.5]范围内，然后归一化到[-1, 1]
            position = max(-1.5, min(1.5, position))
            normalized_position = position / 1.5

            return float(normalized_position)
        else:
            return 0.0

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value >= 0.67:
            return f"突破上轨（强势） ({value:.2f})"
        elif value >= 0.33:
            return f"接近上轨（偏强） ({value:.2f})"
        elif value > 0:
            return f"中轨上方（偏多） ({value:.2f})"
        elif value <= -0.67:
            return f"跌破下轨（弱势） ({value:.2f})"
        elif value <= -0.33:
            return f"接近下轨（偏弱） ({value:.2f})"
        elif value < 0:
            return f"中轨下方（偏空） ({value:.2f})"
        else:
            return f"中轨位置（中性） ({value:.2f})"

    def __str__(self) -> str:
        return f"ATRChannelFactor(ATRChannelFactor(period={self.atr_period},mult={self.channel_mult}))"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================

// This source code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/
//@version=4
study(title="006.ATR通道", overlay=true)

length=input(defval=10,title="ATR周期",minval=1,maxval=500)
Mult=input(defval=2,title="通道宽度",minval=0.1)
smoothing = input(title="平滑方式", defval="EMA", options=["RMA", "SMA", "EMA", "WMA", "ALMA"])
ema_length=input(defval=10,title="EMA")

ma_function(source, length) =>
    if smoothing == "RMA"
        rma(source, length)
    else
        if smoothing == "SMA"
            sma(source, length)
        else
            if smoothing == "EMA"
                ema(source, length)
            else
                if smoothing == "ALMA"
                    alma(source, length, 0.85, 6)
                else
                    wma(source, length)

line_mid = ma_function(close, length)
line_top = line_mid + ma_function(tr(true) * Mult, length)
line_bot = line_mid - ma_function(tr(true) * Mult, length)
pline_top = plot(line_top, title = "ATR Top", color=color.blue, linewidth=1, style=plot.style_circles)
pline_bot = plot(line_bot, title = "ATR Bot", color=color.orange, linewidth=1, style=plot.style_circles)
ema = ema(close, ema_length)
plot(ema, title = "EMA", color=color.white, linewidth=1)

percent = input(title="跳空幅度", defval=50)
show_bull = input(title="向上跳空", defval=false)
show_bear = input(title="向下跳空", defval=true)

find_bull_gap = low >= high[1] + abs(close[1]-open[1])*percent/100 and show_bull ? true : false
find_bear_gap = high <= low[1] - abs(close[1]-open[1])*percent/100 and show_bear ? true : false

bgcolor(find_bull_gap ? color.blue : find_bear_gap ? color.orange : na)

check_bear_gap(len) => 
    found = false
	for i = 1 to len
		if find_bear_gap[i]
			found := true
	found

above_ema = close[2]<=ema and close[1]>=ema and open >= ema ? true : false

signal_b = if check_bear_gap(10) and above_ema and above_ema[1]==false
	true
else
	false

signal_b_close = if close < ema
	true
else
	false

O1= barssince(signal_b)
O3= barssince(signal_b_close)

buy_enter = if signal_b and O3<O1[1]
    true
else
    false

buy_close = if signal_b_close and barssince(buy_enter)<O3[1]
    true
else
    false

if buy_enter
    label.new(bar_index, low, style = label.style_labelup, text="做多", color = color.blue, textcolor = color.white, textalign=text.align_left)
if buy_close
    label.new(bar_index, high, style = label.style_labeldown, text="平多", color = #95CF68, textcolor = color.white, textalign=text.align_left)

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
