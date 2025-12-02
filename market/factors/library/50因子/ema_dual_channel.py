#!/usr/bin/env python3
"""
EMA双通道因子

基于EMA双通道的技术分析因子
通过快速和慢速EMA通道判断价格相对位置
"""

import numpy as np
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class EMADualChannelFactor(BaseFactor):
    """
    EMA双通道因子

    原理：
    - 快速通道：基于快周期EMA的高价和低价通道
    - 慢速通道：基于慢周期EMA的高价和低价通道
    - 通道中心：(EMA_High + EMA_Low) / 2
    - 价格位置：收盘价相对于通道中心的位置

    因子特征：
    - 范围：-1到+1
    - +1：价格远高于通道中心（强烈看涨）
    - -1：价格远低于通道中心（强烈看跌）
    - 0：价格处于通道中心（中性）
    - 中间值：价格相对于通道的偏离程度

    参数：
    - fast_period: 快速通道周期（默认21）
    - slow_period: 慢速通道周期（默认55）
    """

    def __init__(self,
                 name: str,
                 fast_period: int = 21,
                 slow_period: int = 55,
                 **params):
        super().__init__(name, **params)

        self.fast_period = fast_period
        self.slow_period = slow_period
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return max(self.fast_period, self.slow_period) + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        EMA双通道因子增量计算

        算法步骤：
        1. 计算快速通道的EMA高价和低价
        2. 计算慢速通道的EMA高价和低价
        3. 计算两个通道的中心线
        4. 计算价格相对于平均中心线的位置
        """
        current_high = market_data.high
        current_low = market_data.low
        current_close = market_data.close

        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'ema_fast_high': None,
                'ema_fast_low': None,
                'ema_slow_high': None,
                'ema_slow_low': None
            }

        state = self._factor_states[symbol]

        # EMA计算
        alpha_fast = 2 / (self.fast_period + 1)
        alpha_slow = 2 / (self.slow_period + 1)

        if state['ema_fast_high'] is None:
            state['ema_fast_high'] = current_high
            state['ema_fast_low'] = current_low
            state['ema_slow_high'] = current_high
            state['ema_slow_low'] = current_low
            return None

        state['ema_fast_high'] = alpha_fast * current_high + (1 - alpha_fast) * state['ema_fast_high']
        state['ema_fast_low'] = alpha_fast * current_low + (1 - alpha_fast) * state['ema_fast_low']
        state['ema_slow_high'] = alpha_slow * current_high + (1 - alpha_slow) * state['ema_slow_high']
        state['ema_slow_low'] = alpha_slow * current_low + (1 - alpha_slow) * state['ema_slow_low']

        # 计算通道中心
        fast_mid = (state['ema_fast_high'] + state['ema_fast_low']) / 2
        slow_mid = (state['ema_slow_high'] + state['ema_slow_low']) / 2

        # 归一化
        avg_mid = (fast_mid + slow_mid) / 2
        if avg_mid < 1e-10:
            return 0.0

        signal = (current_close - avg_mid) / avg_mid
        return float(np.clip(signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value >= 0.6:
            return f"远高于通道 ({value:.2f})"
        elif value >= 0.2:
            return f"高于通道中心 ({value:.2f})"
        elif value > 0:
            return f"略高于中心 ({value:.2f})"
        elif value <= -0.6:
            return f"远低于通道 ({value:.2f})"
        elif value <= -0.2:
            return f"低于通道中心 ({value:.2f})"
        elif value < 0:
            return f"略低于中心 ({value:.2f})"
        else:
            return f"通道中心 ({value:.2f})"

    def __str__(self) -> str:
        return f"EMADualChannelFactor(fast={self.fast_period},slow={self.slow_period})"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================

// This source code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/
//@version=4
study(title="012.EMA双通道", overlay=true)
col_green = color.new(#4caf50, 0)
col_red = color.new(#f32024, 0)
col_blue = color.new(#2196f3, 0)
col_yellow = color.new(#ff9800, 0)
col_black = color.new(#000000, 0)
col_purple = color.new(#cd2ce6, 0)
cloud_col_green = color.new(#4caf50, 80)
cloud_col_red = color.new(#f32024, 80)
cloud_col_blue = color.new(#2196f3, 80)
cloud_col_yellow = color.new(#ff9800, 80)

ma1 = input(21, minval = 1, title = "快速通道")
ma2 = input(55, minval = 1, title = "慢速通道")


e1 = ema(high, ma1)
e2 = ema(low, ma1)
e3 = ema(high, ma2)
e4 = ema(low, ma2)

t1=plot(e1, color = col_blue)
t2=plot(e2, color = col_blue)
t3=plot(e3, color = col_red)
t4=plot(e4, color = col_red)

fill(t1, t2, color=cloud_col_blue, title = "快速通道填充")
fill(t3, t4, color=cloud_col_red, title = "慢速通道填充")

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
