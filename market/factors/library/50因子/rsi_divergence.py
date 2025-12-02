#!/usr/bin/env python3
"""
RSI背离 - 检测RSI与价格背离

基于Pine Script指标转换
"""

import numpy as np
from typing import Optional, Dict, Any, List
from market.factors.base import BaseFactor
from events import KlineEvent


class RSIDivergenceFactor(BaseFactor):
    """
    RSI背离 - 检测RSI与价格背离

    原理：
    检测RSI指标与价格走势的背离：
    - 看涨背离（Regular Bullish）：价格创新低，但RSI未创新低（Higher Low）
    - 看跌背离（Regular Bearish）：价格创新高，但RSI未创新高（Lower High）

    背离是强烈的反转信号：
    - 看涨背离：预示下跌趋势可能反转向上
    - 看跌背离：预示上涨趋势可能反转向下

    因子特征：
    - 返回值范围: -1到+1
    - +1: 检测到看涨背离（买入信号）
    - -1: 检测到看跌背离（卖出信号）
    - 0: 无背离信号
    - 中间值：根据RSI超买超卖状态给出弱信号

    参数：
    - rsi_period: RSI周期（默认14）
    - pivot_lookback_left: 枢轴点左侧回看周期（默认8）
    - pivot_lookback_right: 枢轴点右侧回看周期（默认1）
    - range_lower: 背离检测最小间隔（默认5）
    - range_upper: 背离检测最大间隔（默认60）
    """

    def __init__(self,
                 name: str,
                 rsi_period: int = 14,
                 pivot_lookback_left: int = 8,
                 pivot_lookback_right: int = 1,
                 range_lower: int = 5,
                 range_upper: int = 60,
                 **params):
        super().__init__(name, **params)
        self.rsi_period = rsi_period
        self.pivot_lookback_left = pivot_lookback_left
        self.pivot_lookback_right = pivot_lookback_right
        self.range_lower = range_lower
        self.range_upper = range_upper

        # 因子状态管理
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return 1

    def _calculate_rsi(self, prices: List[float], period: int) -> float:
        """计算RSI指标"""
        if len(prices) < period + 1:
            return 50.0  # 默认中性值

        # 计算价格变化
        changes = [prices[i] - prices[i-1] for i in range(1, len(prices))]

        # 分离上涨和下跌
        gains = [max(0, change) for change in changes]
        losses = [abs(min(0, change)) for change in changes]

        # 计算平均上涨和平均下跌（使用EMA平滑）
        avg_gain = sum(gains[-period:]) / period
        avg_loss = sum(losses[-period:]) / period

        if avg_loss == 0:
            return 100.0

        rs = avg_gain / avg_loss
        rsi = 100.0 - (100.0 / (1.0 + rs))

        return rsi

    def _is_pivot_low(self, values: List[float], index: int, left: int, right: int) -> bool:
        """检测是否为枢轴低点（局部最低点）"""
        if index < left or index + right >= len(values):
            return False

        center_val = values[index]

        # 检查左侧是否都大于中心
        for i in range(index - left, index):
            if values[i] <= center_val:
                return False

        # 检查右侧是否都大于中心
        for i in range(index + 1, index + right + 1):
            if values[i] <= center_val:
                return False

        return True

    def _is_pivot_high(self, values: List[float], index: int, left: int, right: int) -> bool:
        """检测是否为枢轴高点（局部最高点）"""
        if index < left or index + right >= len(values):
            return False

        center_val = values[index]

        # 检查左侧是否都小于中心
        for i in range(index - left, index):
            if values[i] >= center_val:
                return False

        # 检查右侧是否都小于中心
        for i in range(index + 1, index + right + 1):
            if values[i] >= center_val:
                return False

        return True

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
            max_len = max(self.range_upper + self.pivot_lookback_left + self.pivot_lookback_right + 10, 100)
            self._factor_states[symbol] = {
                'price_history': [],
                'max_price_history': max_len,
                'high_history': [],
                'max_high_history': max_len,
                'low_history': [],
                'max_low_history': max_len,
                'rsi_history': [],
                'max_rsi_history': max_len,
                'last_pivot_low_idx': None,
                'last_pivot_low_rsi': None,
                'last_pivot_low_price': None,
                'last_pivot_high_idx': None,
                'last_pivot_high_rsi': None,
                'last_pivot_high_price': None,
                'bar_count': 0,
            }

        state = self._factor_states[symbol]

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
        state['bar_count'] += 1

        # 需要足够的数据才能计算RSI
        min_required = self.rsi_period + self.pivot_lookback_left + self.pivot_lookback_right + 1
        if len(state['price_history']) < min_required:
            return None

        # 计算RSI
        price_list = list(state['price_history'])
        rsi = self._calculate_rsi(price_list, self.rsi_period)
        state['rsi_history'].append(rsi)
        if 'max_rsi_history' in state and len(state['rsi_history']) > state['max_rsi_history']:
            state['rsi_history'] = state['rsi_history'][-state['max_rsi_history']:]

        # 需要足够的RSI历史才能检测枢轴点
        if len(state['rsi_history']) < self.pivot_lookback_left + self.pivot_lookback_right + 1:
            return None

        # 转换为列表以便索引
        rsi_list = list(state['rsi_history'])
        high_list = list(state['high_history'])
        low_list = list(state['low_history'])

        # 检测当前是否为枢轴点（需要右侧数据，所以检测pivot_lookback_right位置之前的点）
        check_idx = len(rsi_list) - self.pivot_lookback_right - 1

        if check_idx >= self.pivot_lookback_left:
            # 检测枢轴低点
            if self._is_pivot_low(rsi_list, check_idx, self.pivot_lookback_left, self.pivot_lookback_right):
                current_pivot_low_rsi = rsi_list[check_idx]
                current_pivot_low_price = low_list[check_idx]

                # 检测看涨背离
                if (state['last_pivot_low_idx'] is not None and
                    state['last_pivot_low_rsi'] is not None and
                    state['last_pivot_low_price'] is not None):

                    bars_since = check_idx - state['last_pivot_low_idx']

                    # 确保在有效范围内
                    if self.range_lower <= bars_since <= self.range_upper:
                        # 看涨背离：价格创新低（Lower Low），但RSI未创新低（Higher Low）
                        if (current_pivot_low_price < state['last_pivot_low_price'] and
                            current_pivot_low_rsi > state['last_pivot_low_rsi']):
                            # 检测到看涨背离！
                            return 1.0

                # 更新最后一个枢轴低点
                state['last_pivot_low_idx'] = check_idx
                state['last_pivot_low_rsi'] = current_pivot_low_rsi
                state['last_pivot_low_price'] = current_pivot_low_price

            # 检测枢轴高点
            if self._is_pivot_high(rsi_list, check_idx, self.pivot_lookback_left, self.pivot_lookback_right):
                current_pivot_high_rsi = rsi_list[check_idx]
                current_pivot_high_price = high_list[check_idx]

                # 检测看跌背离
                if (state['last_pivot_high_idx'] is not None and
                    state['last_pivot_high_rsi'] is not None and
                    state['last_pivot_high_price'] is not None):

                    bars_since = check_idx - state['last_pivot_high_idx']

                    # 确保在有效范围内
                    if self.range_lower <= bars_since <= self.range_upper:
                        # 看跌背离：价格创新高（Higher High），但RSI未创新高（Lower High）
                        if (current_pivot_high_price > state['last_pivot_high_price'] and
                            current_pivot_high_rsi < state['last_pivot_high_rsi']):
                            # 检测到看跌背离！
                            return -1.0

                # 更新最后一个枢轴高点
                state['last_pivot_high_idx'] = check_idx
                state['last_pivot_high_rsi'] = current_pivot_high_rsi
                state['last_pivot_high_price'] = current_pivot_high_price

        # 没有检测到背离，返回基于RSI超买超卖的弱信号
        if rsi >= 70:
            # 超买，轻微看跌
            return -0.3
        elif rsi <= 30:
            # 超卖，轻微看涨
            return 0.3
        else:
            # 中性区域
            return 0.0

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value >= 1.0:
            return f"看涨背离（买入信号） ({value:.2f})"
        elif value > 0.5:
            return f"强势看涨 ({value:.2f})"
        elif value > 0:
            return f"RSI超卖区（偏多） ({value:.2f})"
        elif value <= -1.0:
            return f"看跌背离（卖出信号） ({value:.2f})"
        elif value < -0.5:
            return f"强势看跌 ({value:.2f})"
        elif value < 0:
            return f"RSI超买区（偏空） ({value:.2f})"
        else:
            return f"中性 ({value:.2f})"

    def __str__(self) -> str:
        return f"RSIDivergenceFactor(RSIDivergenceFactor(period={self.rsi_period}))"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================

// This source code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/
//@version=4
study(title="004.RSI背离", overlay=false)

len = input(title="RSI Period", minval=1, defval=14)
src = input(title="RSI Source", defval=close)
lbR = input(title="Pivot Lookback Right", defval=1)
lbL = input(title="Pivot Lookback Left", defval=8)

rangeUpper = input(title="Max of Lookback Range", defval=60)
rangeLower = input(title="Min of Lookback Range", defval=5)
plotBull = input(title="Plot Bullish", defval=true)
plotBear = input(title="Plot Bearish", defval=true)

bearColor = color.red
bullColor = color.green
textColor = color.white
noneColor = color.new(color.white, 100)

osc = rsi(src, len)

plot(osc, title="RSI", linewidth=1, color=color.purple)
rsi_top = plot(osc >=70 ? osc : na, transp=100, editable=false, linewidth=1)
rsi_bot = plot(osc <=30 ? osc : na, transp=100, editable=false, linewidth=1)

hline(50, title="Middle Line")
obLevel = hline(70, title="Overbought", linestyle=hline.style_dotted)
osLevel = hline(30, title="Oversold", linestyle=hline.style_dotted)
fill(obLevel, osLevel, title="Background", color=#9915FF, transp=95)
fill(rsi_top, plot(70, transp=100,editable=false), color=color.green, transp=30)
fill(rsi_bot, plot(30, transp=100,editable=false), color=color.red, transp=30)

plFound = na(pivotlow(osc, lbL, lbR)) ? false : true
phFound = na(pivothigh(osc, lbL, lbR)) ? false : true

_inRange(cond) =>
    bars = barssince(cond == true)
    rangeLower <= bars and bars <= rangeUpper

//------------------------------------------------------------------------------
// Regular Bullish

// Osc: Higher Low
oscHL = osc[lbR] > valuewhen(plFound, osc[lbR], 1) and _inRange(plFound[1])

// Price: Lower Low
priceLL = low[lbR] < valuewhen(plFound, low[lbR], 1)

bullCond = plotBull and priceLL and oscHL and plFound

plot(
	 plFound ? osc[lbR] : na,
	 offset=-lbR,
	 title="Regular Bullish",
	 linewidth=1,
	 color=(bullCond ? bullColor : noneColor),
	 transp=0
	 )

//------------------------------------------------------------------------------
// Regular Bearish

// Osc: Lower High
oscLH = osc[lbR] < valuewhen(phFound, osc[lbR], 1) and _inRange(phFound[1])

// Price: Higher High
priceHH = high[lbR] > valuewhen(phFound, high[lbR], 1)

bearCond = plotBear and priceHH and oscLH and phFound

plot(
	 phFound ? osc[lbR] : na,
	 offset=-lbR,
	 title="Regular Bearish",
	 linewidth=1,
	 color=(bearCond ? bearColor : noneColor),
	 transp=0
	 )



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
