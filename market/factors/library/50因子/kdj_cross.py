#!/usr/bin/env python3
"""
KDJ随机指标 - 金叉死叉

基于Pine Script指标转换
"""

import numpy as np
from typing import Optional, Dict, Any, List
from market.factors.base import BaseFactor
from events import KlineEvent


class KDJCrossFactor(BaseFactor):
    """
    KDJ随机指标 - 金叉死叉

    原理：
    KDJ是基于随机振荡器（Stochastic Oscillator）的技术指标：
    - RSV (Raw Stochastic Value) = (Close - Lowest Low) / (Highest High - Lowest Low) * 100
    - K值 = SMA(RSV, smoothK)
    - D值 = SMA(K, periodD)

    交易信号：
    - 金叉：K值上穿D值（买入信号）
    - 死叉：K值下穿D值（卖出信号）
    - 结合趋势EMA过滤：仅在价格符合趋势方向时发出信号

    因子特征：
    - 返回值范围: -1到+1
    - +1: K线金叉D线且符合趋势（买入）
    - -1: K线死叉D线且符合趋势（卖出）
    - 0: 无明显信号
    - 中间值：根据K值和D值的相对位置及超买超卖区域

    参数：
    - period_k: K值计算周期（默认14）
    - period_d: D值平滑周期（默认3）
    - smooth_k: K值平滑周期（默认3）
    - ema_length: 趋势EMA周期（默认144）
    - use_trend_filter: 是否使用趋势过滤（默认True）
    """

    def __init__(self,
                 name: str,
                 period_k: int = 14,
                 period_d: int = 3,
                 smooth_k: int = 3,
                 ema_length: int = 144,
                 use_trend_filter: bool = True,
                 **params):
        super().__init__(name, **params)
        self.period_k = period_k
        self.period_d = period_d
        self.smooth_k = smooth_k
        self.ema_length = ema_length
        self.use_trend_filter = use_trend_filter

        # 因子状态管理
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return 1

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
            max_period = max(self.period_k, self.ema_length)
            self._factor_states[symbol] = {
                'price_history': [],
                'max_price_history': max(max_period + 10, 200),
                'high_history': [],
                'max_high_history': max(self.period_k + 10, 50),
                'low_history': [],
                'max_low_history': max(self.period_k + 10, 50),
                'rsv_history': [],
                'max_rsv_history': self.smooth_k + 10,
                'k_history': [],
                'max_k_history': self.period_d + 10,
                'prev_k': None,
                'prev_d': None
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

        # 需要足够的数据计算Stochastic
        min_required = max(self.period_k, self.ema_length)
        if len(state['price_history']) < min_required:
            return None

        # 1. 计算Stochastic (RSV)
        high_list = list(state['high_history'])
        low_list = list(state['low_history'])

        # 取最近period_k个bar的最高价和最低价
        highest_high = max(high_list[-self.period_k:])
        lowest_low = min(low_list[-self.period_k:])

        if highest_high == lowest_low:
            rsv = 50.0  # 避免除零，返回中性值
        else:
            rsv = (current_close - lowest_low) / (highest_high - lowest_low) * 100.0

        state['rsv_history'].append(rsv)
        if 'max_rsv_history' in state and len(state['rsv_history']) > state['max_rsv_history']:
            state['rsv_history'] = state['rsv_history'][-state['max_rsv_history']:]

        # 2. 计算K值（RSV的SMA）
        if len(state['rsv_history']) < self.smooth_k:
            return None

        rsv_list = list(state['rsv_history'])
        k_value = self._calculate_sma(rsv_list, self.smooth_k)
        state['k_history'].append(k_value)
        if 'max_k_history' in state and len(state['k_history']) > state['max_k_history']:
            state['k_history'] = state['k_history'][-state['max_k_history']:]

        # 3. 计算D值（K值的SMA）
        if len(state['k_history']) < self.period_d:
            return None

        k_list = list(state['k_history'])
        d_value = self._calculate_sma(k_list, self.period_d)

        # 4. 检测金叉和死叉
        golden_cross = False  # K上穿D（买入）
        death_cross = False   # K下穿D（卖出）

        if state['prev_k'] is not None and state['prev_d'] is not None:
            # 金叉：K从下方穿越D
            if state['prev_k'] <= state['prev_d'] and k_value > d_value:
                golden_cross = True

            # 死叉：K从上方穿越D
            if state['prev_k'] >= state['prev_d'] and k_value < d_value:
                death_cross = True

        # 5. 趋势过滤（使用EMA）
        if self.use_trend_filter and len(state['price_history']) >= self.ema_length:
            price_list = list(state['price_history'])
            trend_ema = self._calculate_ema(price_list, self.ema_length)

            # 仅在价格低于EMA时允许金叉信号（反转买入）
            # 仅在价格高于EMA时允许死叉信号（反转卖出）
            if golden_cross and current_close >= trend_ema:
                golden_cross = False  # 过滤掉不符合趋势的金叉

            if death_cross and current_close <= trend_ema:
                death_cross = False  # 过滤掉不符合趋势的死叉

        # 更新前一个值
        state['prev_k'] = k_value
        state['prev_d'] = d_value

        # 6. 返回因子值
        if golden_cross:
            return 1.0  # 强烈买入
        elif death_cross:
            return -1.0  # 强烈卖出
        else:
            # 根据K-D差值和超买超卖区域返回中间值
            k_d_diff = k_value - d_value

            # 超买超卖判断
            if k_value > 80 and d_value > 80:
                # 超买区域，轻微看跌
                return -0.3
            elif k_value < 20 and d_value < 20:
                # 超卖区域，轻微看涨
                return 0.3
            else:
                # 根据K-D差值标准化到[-0.5, 0.5]
                # K在D上方为正，K在D下方为负
                normalized_diff = k_d_diff / 100.0  # KDJ范围是0-100
                normalized_diff = max(-0.5, min(0.5, normalized_diff))
                return float(normalized_diff)

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value >= 1.0:
            return f"KD金叉（买入） ({value:.2f})"
        elif value >= 0.3:
            return f"KD超卖区（偏多） ({value:.2f})"
        elif value > 0:
            return f"K在D上方（偏多） ({value:.2f})"
        elif value <= -1.0:
            return f"KD死叉（卖出） ({value:.2f})"
        elif value <= -0.3:
            return f"KD超买区（偏空） ({value:.2f})"
        elif value < 0:
            return f"K在D下方（偏空） ({value:.2f})"
        else:
            return f"中性 ({value:.2f})"

    def __str__(self) -> str:
        return f"KDJFactor(K={self.period_k},D={self.period_d},Smooth={self.smooth_k})"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================

// This source code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/
//@version=4
study(title="016.KDJ随机指标金死叉", shorttitle="016.KDJ随机指标金死叉", format=format.price, precision=2, resolution="")
periodK = input(14, title="K", minval=1)
periodD = input(3, title="D", minval=1)
smoothK = input(3, title="Smooth", minval=1)
show_x_only = input(title="Show crosses only with EMA trend", type=input.bool, defval=true)
ema_length = input(title="EMA Length", type=input.integer, defval=144)

k = sma(stoch(close, high, low, periodK), smoothK)
d = sma(k, periodD)
kline = plot(k, title="%K", color=#0094FF)
dline = plot(d, title="%D", color=#FF6A00)
h0 = hline(80, "Upper Band", color=#606060)
h1 = hline(20, "Lower Band", color=#606060)
fill(h0, h1, color=color.white, transp=95, title="Background")
col_green = #4caf50
col_red = #f32024

trend_ema = ema(close, ema_length)
show_cross_only_up = show_x_only ? (close[1] < trend_ema ? true : false) : true
show_cross_only_down = show_x_only ? (close[1] > trend_ema ? true : false) : true

plot(crossunder(k, d) and show_cross_only_up ? d : na, color=col_red, style = plot.style_circles, linewidth = 3, title="KD under")
plot(crossover(k, d) and show_cross_only_down ? d : na, color=col_green, style = plot.style_circles, linewidth = 3, title="KD over")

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
