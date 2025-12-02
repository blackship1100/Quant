#!/usr/bin/env python3
"""
压力支撑位因子

基于EMA和动态支撑阻力位计算，判断价格相对于关键价位的位置
识别突破支撑阻力的交易信号
"""

import numpy as np
from typing import Optional, Dict, Any, List
from market.factors.base import BaseFactor
from events import KlineEvent


class SupportResistanceFactor(BaseFactor):
    """
    压力支撑位因子

    原理：
    - EMA作为主趋势线
    - 支撑位：当低点≤最近N期最低点时记录该低点
    - 阻力位：当高点≥最近N期最高点时记录该高点
    - 因子值基于价格突破支撑阻力位的情况

    因子特征：
    - 范围：-1到+1
    - +1：突破阻力位向上（强烈买入）
    - -1：跌破支撑位向下（强烈卖出）
    - 0：在支撑阻力区间内
    - 中间值：价格相对于EMA和支撑阻力位的位置

    参数：
    - ema_length: EMA周期（默认144）
    - rs_length: 支撑阻力计算周期（默认5）
    """

    def __init__(self,
                 name: str,
                 ema_length: int = 144,
                 rs_length: int = 5,
                 **params):
        super().__init__(name, **params)
        self.ema_length = ema_length
        self.rs_length = rs_length

        # 因子状态管理
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return max(self.ema_length, self.rs_length) + 10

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
        压力支撑位因子增量计算

        算法步骤：
        1. 计算EMA主趋势线
        2. 动态更新支撑位和阻力位
        3. 判断价格相对位置
        4. 检测突破信号
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low

        # 初始化状态
        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'price_history': [],
                'high_history': [],
                'low_history': [],
                'max_history': max(self.ema_length, 50),
                'current_resistance': None,
                'current_support': None,
                'prev_resistance': None,
                'prev_support': None
            }

        state = self._factor_states[symbol]

        # 更新历史数据
        state['price_history'].append(current_close)
        state['high_history'].append(current_high)
        state['low_history'].append(current_low)

        # 保持历史数据长度
        for key in ['price_history', 'high_history', 'low_history']:
            if len(state[key]) > state['max_history']:
                state[key] = state[key][-state['max_history']:]

        # 需要足够的数据
        if len(state['price_history']) < max(self.ema_length, self.rs_length):
            return None

        # 1. 计算EMA
        ema = self._calculate_ema(state['price_history'], self.ema_length)

        # 2. 计算支撑阻力位
        # 获取最近rs_length期的最高最低点
        recent_highs = state['high_history'][-self.rs_length:]
        recent_lows = state['low_history'][-self.rs_length:]
        
        highest_in_period = max(recent_highs)
        lowest_in_period = min(recent_lows)

        # 更新阻力位：当当前高点>=最近N期最高点时
        if current_high >= highest_in_period:
            state['prev_resistance'] = state['current_resistance']
            state['current_resistance'] = current_high

        # 更新支撑位：当当前低点<=最近N期最低点时
        if current_low <= lowest_in_period:
            state['prev_support'] = state['current_support']
            state['current_support'] = current_low

        # 3. 计算因子值
        resistance = state['current_resistance']
        support = state['current_support']

        # 基础信号：价格相对于EMA的位置
        if ema != 0:
            ema_signal = (current_close - ema) / ema
            ema_signal = np.tanh(ema_signal * 5)  # 标准化到[-1, 1]
        else:
            ema_signal = 0.0

        # 支撑阻力突破信号
        sr_signal = 0.0
        
        if resistance is not None and support is not None:
            # 突破阻力位
            if current_close > resistance:
                sr_signal = 0.8  # 强烈买入信号
            # 跌破支撑位
            elif current_close < support:
                sr_signal = -0.8  # 强烈卖出信号
            else:
                # 在支撑阻力区间内，根据相对位置计算
                range_size = resistance - support
                if range_size > 0:
                    relative_position = (current_close - support) / range_size
                    sr_signal = (relative_position - 0.5) * 0.4  # 映射到[-0.2, 0.2]

        # 4. 综合计算最终因子值
        # 权重：突破信号60% + EMA信号40%
        if abs(sr_signal) >= 0.7:  # 强突破信号
            factor_value = sr_signal
        else:
            factor_value = sr_signal * 0.6 + ema_signal * 0.4

        return float(np.clip(factor_value, -1.0, 1.0))

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value >= 0.7:
            return f"突破阻力位 ({value:.2f})"
        elif value >= 0.3:
            return f"接近阻力位 ({value:.2f})"
        elif value > 0:
            return f"偏强 ({value:.2f})"
        elif value <= -0.7:
            return f"跌破支撑位 ({value:.2f})"
        elif value <= -0.3:
            return f"接近支撑位 ({value:.2f})"
        elif value < 0:
            return f"偏弱 ({value:.2f})"
        else:
            return f"中性 ({value:.2f})"

    def __str__(self) -> str:
        return f"SupportResistanceFactor(ema={self.ema_length},rs={self.rs_length})"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================

// This source code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/
//@version=4
study("008.压力支撑位",overlay=true, resolution="")
len = input(144, minval=1, title="周期")
out = ema(close, len)
plot(out, title="EMA", color=color.white, linewidth=2)
//-----------------Resistance, Support------------------------------------
showRS   = input(title="支撑阻力开关", defval=true)
lengthRS = input(title="周期", defval=5)
highRS   = valuewhen(high >= highest(high, lengthRS), high, 0)
lowRS    = valuewhen(low <= lowest(low, lengthRS), low, 0)
plot(title="Resistance", series=showRS and highRS ? highRS : na, color=highRS != highRS[1] ? na : color.blue, linewidth=1, transp=25, offset=0)
plot(title="Support", series=showRS and lowRS ? lowRS : na, color=lowRS != lowRS[1] ? na : color.yellow, linewidth=1, transp=25, offset=0)
//-----------------Resistance, Support------------------------------------

=============================================================================
转换说明：
=============================================================================

完整实现了压力支撑位逻辑：
1. EMA计算 → _calculate_ema()方法
2. valuewhen()逻辑 → 动态支撑阻力位更新
3. highest()/lowest()函数 → max()/min()实现
4. 支撑阻力突破检测 → 因子值计算

关键转换点：
- EMA周期144保持一致
- 支撑阻力计算周期5保持一致
- valuewhen条件转换为Python的条件判断
- plot显示转换为因子值量化

"""