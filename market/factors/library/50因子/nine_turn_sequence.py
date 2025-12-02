#!/usr/bin/env python3
"""
九转序列因子

基于TD Sequential（九转序列）的技术分析因子
通过连续的价格比较模式识别潜在反转点
"""

import numpy as np
from typing import Optional, Dict, Any, List
from market.factors.base import BaseFactor
from events import KlineEvent


class NineTurnSequenceFactor(BaseFactor):
    """
    九转序列因子（TD Sequential）

    原理：
    - 上升序列：当收盘价 > 4日前收盘价时，序列计数+1
    - 下降序列：当收盘价 < 4日前收盘价时，序列计数+1
    - 序列最多计数到9，然后重置
    - 当序列达到7、8、9时，产生反转信号
    - 9转完成时为最强反转信号

    因子特征：
    - 范围：-1到+1
    - +1：上升序列达到9（强烈卖出信号，顶部反转）
    - -1：下降序列达到9（强烈买入信号，底部反转）
    - 0：无序列或序列较弱
    - 中间值：基于序列进度的信号强度

    参数：
    - lookback_period: 价格比较回看周期（默认4）
    """

    def __init__(self,
                 name: str,
                 lookback_period: int = 4,
                 **params):
        super().__init__(name, **params)
        
        self.lookback_period = lookback_period
        # 因子状态管理
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return self.lookback_period + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        九转序列因子增量计算

        算法步骤：
        1. 维护价格历史（至少5期用于比较）
        2. 检测上升和下降条件
        3. 更新序列计数器
        4. 基于序列状态生成因子值
        """
        current_close = market_data.close

        # 初始化状态
        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'close_history': [],
                'max_history': self.lookback_period + 20,
                'bull_count': 0,  # 上升序列计数
                'bear_count': 0   # 下降序列计数
            }

        state = self._factor_states[symbol]

        # 更新价格历史
        state['close_history'].append(current_close)
        if len(state['close_history']) > state['max_history']:
            state['close_history'] = state['close_history'][-state['max_history']:]

        # 需要足够的数据
        if len(state['close_history']) <= self.lookback_period:
            return None

        close_history = state['close_history']
        
        # 获取当前价格和lookback_period前的价格
        current_price = close_history[-1]
        lookback_price = close_history[-(self.lookback_period + 1)]

        # 检测序列条件
        is_bull_condition = current_price > lookback_price  # close > close[4]
        is_bear_condition = current_price < lookback_price  # close < close[4]

        # 更新上升序列计数
        if is_bull_condition:
            if state['bear_count'] > 0:
                state['bear_count'] = 0  # 重置下降序列
            state['bull_count'] = min(state['bull_count'] + 1, 9)
        else:
            if state['bull_count'] > 0:
                # 上升序列中断，检查是否重置
                state['bull_count'] = 0

        # 更新下降序列计数
        if is_bear_condition:
            if state['bull_count'] > 0:
                state['bull_count'] = 0  # 重置上升序列
            state['bear_count'] = min(state['bear_count'] + 1, 9)
        else:
            if state['bear_count'] > 0:
                # 下降序列中断，检查是否重置
                state['bear_count'] = 0

        # 计算因子值
        bull_count = state['bull_count']
        bear_count = state['bear_count']

        # 基于序列计数生成信号
        if bull_count >= 7:
            # 上升序列7-9，反转卖出信号
            signal_strength = 0.6 + 0.1 * (bull_count - 7)  # 7->0.6, 8->0.7, 9->0.8
            factor_value = signal_strength
        elif bear_count >= 7:
            # 下降序列7-9，反转买入信号
            signal_strength = 0.6 + 0.1 * (bear_count - 7)  # 7->0.6, 8->0.7, 9->0.8
            factor_value = -signal_strength
        elif bull_count >= 4:
            # 上升序列4-6，弱反转信号
            factor_value = 0.2 + 0.1 * (bull_count - 4)  # 4->0.2, 5->0.3, 6->0.4
        elif bear_count >= 4:
            # 下降序列4-6，弱反转信号
            factor_value = -(0.2 + 0.1 * (bear_count - 4))  # 4->-0.2, 5->-0.3, 6->-0.4
        else:
            # 序列不足，无信号
            factor_value = 0.0

        return float(np.clip(factor_value, -1.0, 1.0))

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value >= 0.8:
            return f"九转顶部信号 ({value:.2f})"
        elif value >= 0.6:
            return f"七转反转信号 ({value:.2f})"
        elif value > 0.2:
            return f"上升序列 ({value:.2f})"
        elif value > 0:
            return f"弱上升 ({value:.2f})"
        elif value <= -0.8:
            return f"九转底部信号 ({value:.2f})"
        elif value <= -0.6:
            return f"七转反转信号 ({value:.2f})"
        elif value < -0.2:
            return f"下降序列 ({value:.2f})"
        elif value < 0:
            return f"弱下降 ({value:.2f})"
        else:
            return f"无序列 ({value:.2f})"

    def __str__(self) -> str:
        return f"NineTurnSequenceFactor(lookback={self.lookback_period})"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================

// This source code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/
//@version=4
study("024.九转序列", overlay=true)
//---------------------9s start---------------------------------------

col_green = #4caf50
col_red = #f32024
cloud_col_green = color.new(#4caf50, 80)
cloud_col_red = color.new(#f32024, 80)

Count1 = 0
Count = close > close[4] ? 1 : 0
Count1 := Count == 1 ? nz(Count1[1]) == 0 ? 1 : Count1[1] == 1 ? 2 : Count1[1] == 2 ? 3 : 
   Count1[1] == 3 ? 4 : Count1[1] == 4 ? 5 : Count1[1] == 5 ? 6 : 
   Count1[1] == 6 ? 7 : Count1[1] == 7 ? 8 : Count1[1] == 8 ? 9 : 0 : 0

Count2 = 0
Counta = close < close[4] ? 1 : 0
Count2 := Counta == 1 ? 
   nz(Count2[1]) == 0 ? 1 : Count2[1] == 1 ? 2 : Count2[1] == 2 ? 3 : 
   Count2[1] == 3 ? 4 : Count2[1] == 4 ? 5 : Count2[1] == 5 ? 6 : 
   Count2[1] == 6 ? 7 : Count2[1] == 7 ? 8 : Count2[1] == 8 ? 9 : 0 : 0

// plotshape(Count1 == 1, text='1', style=shape.labeldown, location=location.abovebar, color=cloud_col_green, textcolor=color.white, offset=0)
// plotshape(Count1 == 2, text='2', style=shape.labeldown, location=location.abovebar, color=cloud_col_green, textcolor=color.white, offset=0)
// plotshape(Count1 == 3, text='3', style=shape.labeldown, location=location.abovebar, color=cloud_col_green, textcolor=color.white, offset=0)
// plotshape(Count1 == 4, text='4', style=shape.labeldown, location=location.abovebar, color=cloud_col_green, textcolor=color.white, offset=0)
// plotshape(Count1 == 5, text='5', style=shape.labeldown, location=location.abovebar, color=cloud_col_green, textcolor=color.white, offset=0)
// plotshape(Count1 == 6, text='6', style=shape.labeldown, location=location.abovebar, color=cloud_col_green, textcolor=color.white, offset=0)
plotshape(Count1 == 7, text='7', style=shape.labeldown, location=location.abovebar, color=cloud_col_green, textcolor=color.white, offset=0)
plotshape(Count1 == 8, text='8', style=shape.labeldown, location=location.abovebar, color=cloud_col_green, textcolor=color.white, offset=0)
plotshape(Count1 == 9, text='9', style=shape.labeldown, location=location.abovebar, color=col_green, textcolor=color.white, offset=0)

// plotshape(Count2 == 1, text='1', style=shape.labelup, location=location.belowbar, color=cloud_col_red, textcolor=color.white, offset=0)
// plotshape(Count2 == 2, text='2', style=shape.labelup, location=location.belowbar, color=cloud_col_red, textcolor=color.white, offset=0)
// plotshape(Count2 == 3, text='3', style=shape.labelup, location=location.belowbar, color=cloud_col_red, textcolor=color.white, offset=0)
// plotshape(Count2 == 4, text='4', style=shape.labelup, location=location.belowbar, color=cloud_col_red, textcolor=color.white, offset=0)
// plotshape(Count2 == 5, text='5', style=shape.labelup, location=location.belowbar, color=cloud_col_red, textcolor=color.white, offset=0)
// plotshape(Count2 == 6, text='6', style=shape.labelup, location=location.belowbar, color=cloud_col_red, textcolor=color.white, offset=0)
plotshape(Count2 == 7, text='7', style=shape.labelup, location=location.belowbar, color=cloud_col_red, textcolor=color.white, offset=0)
plotshape(Count2 == 8, text='8', style=shape.labelup, location=location.belowbar, color=cloud_col_red, textcolor=color.white, offset=0)
plotshape(Count2 == 9, text='9', style=shape.labelup, location=location.belowbar, color=col_red, textcolor=color.white, offset=0)

//---------------------9s end---------------------------------------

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
