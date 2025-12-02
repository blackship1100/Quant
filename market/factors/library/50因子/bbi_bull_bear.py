#!/usr/bin/env python3
"""
BBI多空指标因子

基于BBI（多空指标）的技术分析因子
通过短期和长期BBI的趋势变化判断多空信号
"""

import numpy as np
from typing import Optional, Dict, Any, List
from market.factors.base import BaseFactor
from events import KlineEvent


class BBIBullBearFactor(BaseFactor):
    """
    BBI多空指标因子

    原理：
    - 短期BBI：4个短期均线(8,13,21,34)的平均值
    - 长期BBI：4个长期均线(55,89,144,233)的平均值
    - 多空信号：基于长期BBI的连续上涨趋势判断
    - 当长期BBI连续5期上涨时为多头信号，否则为空头信号

    因子特征：
    - 范围：-1到+1
    - +1：长期BBI连续上涨，强烈看涨
    - -1：长期BBI非连续上涨，看跌
    - 中间值：基于BBI相对强度的细分信号

    参数：
    - s1_period: 短均线组1周期（默认8）
    - s2_period: 短均线组2周期（默认13）
    - s3_period: 短均线组3周期（默认21）
    - s4_period: 短均线组4周期（默认34）
    - s5_period: 长均线组1周期（默认55）
    - s6_period: 长均线组2周期（默认89）
    - s7_period: 长均线组3周期（默认144）
    - s8_period: 长均线组4周期（默认233）
    """

    def __init__(self,
                 name: str,
                 s1_period: int = 8,
                 s2_period: int = 13,
                 s3_period: int = 21,
                 s4_period: int = 34,
                 s5_period: int = 55,
                 s6_period: int = 89,
                 s7_period: int = 144,
                 s8_period: int = 233,
                 **params):
        super().__init__(name, **params)
        
        # 短期均线组
        self.s1_period = s1_period
        self.s2_period = s2_period
        self.s3_period = s3_period
        self.s4_period = s4_period
        
        # 长期均线组
        self.s5_period = s5_period
        self.s6_period = s6_period
        self.s7_period = s7_period
        self.s8_period = s8_period

        # 因子状态管理
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return self.s8_period + 10

    def _calculate_sma(self, values: List[float], period: int) -> float:
        """计算简单移动平均"""
        if len(values) < period:
            return sum(values) / len(values) if values else 0.0
        return sum(values[-period:]) / period

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        BBI多空指标因子增量计算

        算法步骤：
        1. 计算8个不同周期的SMA
        2. 计算短期BBI和长期BBI
        3. 检测长期BBI连续上涨趋势
        4. 基于趋势和相对强度计算因子值
        """
        current_close = market_data.close

        # 初始化状态
        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'close_history': [],
                'long_bbi_history': [],
                'max_history': self.s8_period + 10
            }

        state = self._factor_states[symbol]
        
        # 更新价格历史
        state['close_history'].append(current_close)
        
        # 保持历史数据长度
        if len(state['close_history']) > state['max_history']:
            state['close_history'] = state['close_history'][-state['max_history']:]

        # 需要足够的数据
        if len(state['close_history']) < self.s8_period:
            return None

        closes = state['close_history']

        # 1. 计算8个SMA
        s1 = self._calculate_sma(closes, self.s1_period)
        s2 = self._calculate_sma(closes, self.s2_period)
        s3 = self._calculate_sma(closes, self.s3_period)
        s4 = self._calculate_sma(closes, self.s4_period)
        s5 = self._calculate_sma(closes, self.s5_period)
        s6 = self._calculate_sma(closes, self.s6_period)
        s7 = self._calculate_sma(closes, self.s7_period)
        s8 = self._calculate_sma(closes, self.s8_period)

        # 2. 计算BBI
        short_bbi = (s1 + s2 + s3 + s4) / 4  # s in Pine Script
        long_bbi = (s5 + s6 + s7 + s8) / 4   # l in Pine Script

        # 3. 维护长期BBI历史用于趋势检测
        state['long_bbi_history'].append(long_bbi)
        if len(state['long_bbi_history']) > 10:
            state['long_bbi_history'] = state['long_bbi_history'][-10:]

        # 4. 检测长期BBI连续上涨趋势
        # Pine Script: l > l[1] and l[1]>l[2] and l[2]>l[3] and l[3]>l[4] and l[4]>l[5]
        is_bull_trend = False
        if len(state['long_bbi_history']) >= 6:
            long_bbi_hist = state['long_bbi_history']
            is_bull_trend = (
                long_bbi_hist[-1] > long_bbi_hist[-2] and
                long_bbi_hist[-2] > long_bbi_hist[-3] and
                long_bbi_hist[-3] > long_bbi_hist[-4] and
                long_bbi_hist[-4] > long_bbi_hist[-5] and
                long_bbi_hist[-5] > long_bbi_hist[-6]
            )

        # 5. 计算最终因子值
        if is_bull_trend:
            # 多头趋势，计算相对强度
            if long_bbi > 0:
                relative_strength = (short_bbi - long_bbi) / long_bbi
                # 标准化后加权到正值区间
                factor_value = 0.5 + 0.5 * np.tanh(relative_strength * 2)
            else:
                factor_value = 0.7  # 基础多头信号
        else:
            # 空头趋势，计算相对弱势
            if long_bbi > 0:
                relative_strength = (short_bbi - long_bbi) / long_bbi
                # 标准化后加权到负值区间
                factor_value = -0.5 + 0.5 * np.tanh(relative_strength * 2)
            else:
                factor_value = -0.7  # 基础空头信号

        return float(np.clip(factor_value, -1.0, 1.0))

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value >= 0.8:
            return f"强烈多头 ({value:.2f})"
        elif value >= 0.3:
            return f"偏多 ({value:.2f})"
        elif value > 0:
            return f"弱多 ({value:.2f})"
        elif value <= -0.8:
            return f"强烈空头 ({value:.2f})"
        elif value <= -0.3:
            return f"偏空 ({value:.2f})"
        elif value < 0:
            return f"弱空 ({value:.2f})"
        else:
            return f"中性 ({value:.2f})"

    def __str__(self) -> str:
        return f"BBIBullBearFactor(periods={self.s1_period},{self.s2_period},{self.s3_period},{self.s4_period}|{self.s5_period},{self.s6_period},{self.s7_period},{self.s8_period})"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================

// This source code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/
//@version=4
study("009.BBI多空指标", overlay=true)
col_green = color.new(#4caf50, 0)
col_red = color.new(#f32024, 0)
col_blue = color.new(#2196f3, 0)
col_yellow = color.new(#ff9800, 0)
col_pink = color.new(#f5497a, 0)
show_bbi = input(title="显示BBI", type=input.bool, defval=true)
show_color = input(title="变色", type=input.bool, defval=true)
s1_period = input(8, minval = 1, title = "短均线组1")
s2_period = input(13, minval = 1, title = "短均线组2")
s3_period = input(21, minval = 1, title = "短均线组3")
s4_period = input(34, minval = 1, title = "短均线组4")

s5_period = input(55, minval = 1, title = "长均线组1")
s6_period = input(89, minval = 1, title = "长均线组2")
s7_period = input(144, minval = 1, title = "长均线组3")
s8_period = input(233, minval = 1, title = "长均线组4")

s1 = sma(close, s1_period)
s2 = sma(close, s2_period)
s3 = sma(close, s3_period)
s4 = sma(close, s4_period)
s5 = sma(close, s5_period)
s6 = sma(close, s6_period)
s7 = sma(close, s7_period)
s8 = sma(close, s8_period)

s = (s1+s2+s3+s4)/4
l = (s5+s6+s7+s8)/4

bbi_colour = show_color ? (l > l[1] and l[1]>l[2] and l[2]>l[3] and l[3]>l[4] and l[4]>l[5] ? col_green : col_pink) : col_green

plot(show_bbi ? s : na, color = col_yellow,  title = "BBI短周期", linewidth = 2)
plot(show_bbi ? l : na, color = bbi_colour, title = "BBI长周期", linewidth = 3)

=============================================================================
转换说明：
=============================================================================

TODO: 将Pine Script逻辑转换为Python增量计算

关键转换点：
1. Pine Script的内置函数（ema, sma, rsi等）需要手动实现增量版本
2. Pine Script的时间序列操作（[n]访问历史值）需要用deque管理
3. Pine Script的plot变量需要转换为因子返回值
4. Pine Script的input参数需要转换为__init__参数

参考资料：
- BaseFactor接口: market/factors/base.py
- RSI因子实现: market/factors/library/rsi.py
- 云图因子实现: market/factors/library/云图复合/

"""
