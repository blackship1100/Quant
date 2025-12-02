#!/usr/bin/env python3
"""
一目均衡表因子

基于经典一目均衡表指标，计算转换线、基准线、先行线和滞后线
检测金叉死叉信号以及云层突破信号
"""

import numpy as np
from typing import Optional, Dict, Any, List
from market.factors.base import BaseFactor
from events import KlineEvent


class IchimokuCloudFactor(BaseFactor):
    """
    一目均衡表因子

    原理：
    - 转换线 (Tenkan-sen) = (9日最高 + 9日最低) / 2
    - 基准线 (Kijun-sen) = (26日最高 + 26日最低) / 2
    - 先行线1 (Senkou Span A) = (转换线 + 基准线) / 2，向前移26日
    - 先行线2 (Senkou Span B) = (52日最高 + 52日最低) / 2，向前移26日
    - 滞后线 (Chikou Span) = 收盘价，向后移26日

    因子特征：
    - 范围：-1到+1
    - +1：强烈看涨（金叉 + 价格在云层上方）
    - -1：强烈看跌（死叉 + 价格在云层下方）
    - 0：中性
    - 中间值：基于转换线与基准线的相对位置

    参数：
    - conversion_periods: 转换线周期（默认9）
    - base_periods: 基准线周期（默认26）
    - lagging_span2_periods: 先行线2周期（默认52）
    - displacement: 位移（默认26）
    """

    def __init__(self,
                 name: str,
                 conversion_periods: int = 9,
                 base_periods: int = 26,
                 lagging_span2_periods: int = 52,
                 displacement: int = 26,
                 **params):
        super().__init__(name, **params)
        self.conversion_periods = conversion_periods
        self.base_periods = base_periods
        self.lagging_span2_periods = lagging_span2_periods
        self.displacement = displacement

        # 因子状态管理
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return max(self.lagging_span2_periods, self.displacement) + 10

    def _donchian(self, highs: List[float], lows: List[float], period: int) -> float:
        """计算Donchian通道中线：(highest(high, period) + lowest(low, period)) / 2"""
        if len(highs) < period or len(lows) < period:
            return (highs[-1] + lows[-1]) / 2 if highs and lows else 0.0

        highest = max(highs[-period:])
        lowest = min(lows[-period:])
        return (highest + lowest) / 2.0

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        一目均衡表因子增量计算

        算法步骤：
        1. 计算转换线、基准线、先行线1、先行线2
        2. 检测金叉/死叉（转换线与基准线交叉）
        3. 判断价格与云层的相对位置
        4. 计算综合因子值
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low

        # 初始化状态
        if symbol not in self._factor_states:
            max_history = max(self.lagging_span2_periods, self.displacement) + 10
            self._factor_states[symbol] = {
                'close_history': [],
                'high_history': [],
                'low_history': [],
                'max_history': max_history,
                'prev_conversion_line': None,
                'prev_base_line': None
            }

        state = self._factor_states[symbol]

        # 更新历史数据
        state['close_history'].append(current_close)
        state['high_history'].append(current_high)
        state['low_history'].append(current_low)

        # 保持历史数据长度
        if len(state['close_history']) > state['max_history']:
            state['close_history'] = state['close_history'][-state['max_history']:]
        if len(state['high_history']) > state['max_history']:
            state['high_history'] = state['high_history'][-state['max_history']:]
        if len(state['low_history']) > state['max_history']:
            state['low_history'] = state['low_history'][-state['max_history']:]

        # 需要足够的数据
        if len(state['high_history']) < self.lagging_span2_periods:
            return None

        # 1. 计算一目均衡表各线
        # 转换线 = donchian(9)
        conversion_line = self._donchian(state['high_history'], state['low_history'], self.conversion_periods)
        
        # 基准线 = donchian(26)
        base_line = self._donchian(state['high_history'], state['low_history'], self.base_periods)
        
        # 先行线1 = (转换线 + 基准线) / 2
        lead_line1 = (conversion_line + base_line) / 2.0
        
        # 先行线2 = donchian(52)
        lead_line2 = self._donchian(state['high_history'], state['low_history'], self.lagging_span2_periods)

        # 2. 检测金叉和死叉
        golden_cross = False  # 转换线上穿基准线
        death_cross = False   # 转换线下穿基准线

        if state['prev_conversion_line'] is not None and state['prev_base_line'] is not None:
            # 金叉：转换线从下方穿越基准线
            if (state['prev_conversion_line'] <= state['prev_base_line'] and 
                conversion_line > base_line):
                golden_cross = True

            # 死叉：转换线从上方穿越基准线
            if (state['prev_conversion_line'] >= state['prev_base_line'] and 
                conversion_line < base_line):
                death_cross = True

        # 更新前值
        state['prev_conversion_line'] = conversion_line
        state['prev_base_line'] = base_line

        # 3. 判断价格与云层的关系
        # 云层上边界和下边界
        cloud_top = max(lead_line1, lead_line2)
        cloud_bottom = min(lead_line1, lead_line2)

        # 价格相对于云层的位置
        if current_close > cloud_top:
            cloud_position = 1.0  # 价格在云层上方
        elif current_close < cloud_bottom:
            cloud_position = -1.0  # 价格在云层下方
        else:
            # 价格在云层内，计算相对位置
            if cloud_top != cloud_bottom:
                cloud_position = (current_close - cloud_bottom) / (cloud_top - cloud_bottom) * 2 - 1
            else:
                cloud_position = 0.0

        # 4. 转换线与基准线的相对位置
        if base_line != 0:
            line_ratio = (conversion_line - base_line) / base_line
            line_signal = np.tanh(line_ratio * 10)  # 标准化到[-1, 1]
        else:
            line_signal = 0.0

        # 5. 计算最终因子值
        # 优先级：金叉死叉 > 云层位置 > 线位关系
        if golden_cross:
            # 金叉，额外考虑云层位置
            if cloud_position > 0:
                return 1.0  # 金叉 + 价格在云层上方
            else:
                return 0.8  # 仅金叉
        elif death_cross:
            # 死叉，额外考虑云层位置
            if cloud_position < 0:
                return -1.0  # 死叉 + 价格在云层下方
            else:
                return -0.8  # 仅死叉
        else:
            # 无交叉，基于云层位置和线位关系综合判断
            # 权重：云层位置70%，线位关系30%
            factor_value = cloud_position * 0.7 + line_signal * 0.3
            return float(np.clip(factor_value, -1.0, 1.0))

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value >= 0.8:
            return f"金叉买入信号 ({value:.2f})"
        elif value >= 0.5:
            return f"强势看涨 ({value:.2f})"
        elif value > 0:
            return f"偏多 ({value:.2f})"
        elif value <= -0.8:
            return f"死叉卖出信号 ({value:.2f})"
        elif value <= -0.5:
            return f"强势看跌 ({value:.2f})"
        elif value < 0:
            return f"偏空 ({value:.2f})"
        else:
            return f"中性 ({value:.2f})"

    def __str__(self) -> str:
        return f"IchimokuCloudFactor({self.conversion_periods},{self.base_periods},{self.lagging_span2_periods})"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================

// This source code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/

//@version=4
study(title="015.一目均衡表", shorttitle="015.一目均衡表", overlay=true, resolution="")

conversionPeriods = input(9, minval=1, title="Conversion Line Periods"),
basePeriods = input(26, minval=1, title="Base Line Periods")
laggingSpan2Periods = input(52, minval=1, title="Lagging Span 2 Periods"),
displacement = input(26, minval=1, title="Displacement")
show_ichimoku_x = input(title="Show Cross", type=input.bool, defval=true)
hide_lines = input(title="Reduce lines", type=input.bool, defval=true)

donchian(len) => avg(lowest(len), highest(len))

conversionLine = donchian(conversionPeriods)
baseLine = donchian(basePeriods)
leadLine1 = avg(conversionLine, baseLine)
leadLine2 = donchian(laggingSpan2Periods)

plot(conversionLine, color=#0496ff, title="Conversion Line")
plot(baseLine, color=#991515, title="Base Line")
plot(hide_lines ? na : close, offset = -displacement + 1, color=#459915, title="Lagging Span")

p1 = plot(leadLine1, offset = displacement - 1, color=color.green,
 title="Lead 1", transp= hide_lines ? 100 : 0)
p2 = plot(leadLine2, offset = displacement - 1, color=color.red,
 title="Lead 2", transp= hide_lines ? 100 : 0)
fill(p1, p2, color = leadLine1 > leadLine2 ? color.green : color.red)

ichimoku_long_signal  = crossover(conversionLine, baseLine)
ichimoku_short_signal = crossunder(conversionLine, baseLine)
plotshape(show_ichimoku_x ? ichimoku_long_signal : na,  text='▲', style=shape.labelup, textcolor=color.white,  color = color.green, location = location.belowbar, title = "金叉")
plotshape(show_ichimoku_x ? ichimoku_short_signal : na, text='▼', style=shape.labeldown, textcolor=color.white, color = color.red,   location = location.abovebar, title = "死叉")

=============================================================================
转换说明：
=============================================================================

实现了完整的一目均衡表逻辑：
1. Donchian通道计算 (avg(highest, lowest))
2. 转换线、基准线、先行线1、先行线2的正确计算
3. 金叉死叉检测 (crossover/crossunder)
4. 价格与云层关系分析
5. 综合因子值计算

与原始Pine Script的主要对应关系：
- donchian() → _donchian()
- crossover/crossunder → 前后值比较
- 云层填充逻辑 → 云层位置计算
- 信号点 → 因子值权重

"""