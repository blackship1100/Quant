#!/usr/bin/env python3
"""
威廉指标因子 (Williams %R)

基于威廉姆斯百分比R指标，衡量价格在一定周期内的相对位置
识别超买超卖区域和趋势反转信号
"""

import numpy as np
from typing import Optional, Dict, Any, List
from market.factors.base import BaseFactor
from events import KlineEvent


class WilliamsRFactor(BaseFactor):
    """
    威廉指标因子 (Williams %R)

    原理：
    - Williams %R = 100 * (Close - Highest(High, Length)) / (Highest(High, Length) - Lowest(Low, Length))
    - 衡量收盘价在最近N期价格区间中的相对位置
    - 值域：-100 到 0
    - -20以上为超买区域（卖点）
    - -80以下为超卖区域（买点）

    因子特征：
    - 范围：-1到+1
    - +1：从超卖区突破向上（强烈买入）
    - -1：从超买区突破向下（强烈卖出）
    - 0：中性区域
    - 中间值：标准化的Williams %R值

    参数：
    - length: 计算周期（默认14）
    """

    def __init__(self,
                 name: str,
                 length: int = 14,
                 **params):
        super().__init__(name, **params)
        self.length = length

        # 因子状态管理
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return self.length + 5

    def _calculate_williams_r(self, highs: List[float], lows: List[float], close: float, period: int) -> float:
        """计算威廉姆斯%R"""
        if len(highs) < period or len(lows) < period:
            return 0.0

        # 计算最近period期的最高价和最低价
        recent_highs = highs[-period:]
        recent_lows = lows[-period:]
        
        highest = max(recent_highs)
        lowest = min(recent_lows)

        # 避免除零
        if highest == lowest:
            return -50.0  # 返回中位数

        # 计算Williams %R
        williams_r = 100 * (close - highest) / (highest - lowest)
        
        return williams_r

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        威廉指标因子增量计算

        算法步骤：
        1. 维护高低价历史
        2. 计算Williams %R
        3. 检测超买超卖突破信号
        4. 返回标准化因子值
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low

        # 初始化状态
        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'high_history': [],
                'low_history': [],
                'williams_r_history': [],
                'max_history': self.length + 10,
                'prev_williams_r': None
            }

        state = self._factor_states[symbol]

        # 更新历史数据
        state['high_history'].append(current_high)
        state['low_history'].append(current_low)

        # 保持历史数据长度
        if len(state['high_history']) > state['max_history']:
            state['high_history'] = state['high_history'][-state['max_history']:]
        if len(state['low_history']) > state['max_history']:
            state['low_history'] = state['low_history'][-state['max_history']:]

        # 需要足够的数据
        if len(state['high_history']) < self.length:
            return None

        # 1. 计算Williams %R
        williams_r = self._calculate_williams_r(
            state['high_history'], 
            state['low_history'], 
            current_close, 
            self.length
        )

        # 记录Williams %R历史
        state['williams_r_history'].append(williams_r)
        if len(state['williams_r_history']) > 20:
            state['williams_r_history'] = state['williams_r_history'][-20:]

        # 2. 检测超买超卖突破信号
        overbought_breakthrough = False  # 从超买区向下突破
        oversold_breakthrough = False    # 从超卖区向上突破

        if state['prev_williams_r'] is not None:
            # 从超买区（>-20）向下突破-20
            if state['prev_williams_r'] > -20 and williams_r < -20:
                overbought_breakthrough = True

            # 从超卖区（<-80）向上突破-80
            if state['prev_williams_r'] < -80 and williams_r > -80:
                oversold_breakthrough = True

        # 更新前值
        state['prev_williams_r'] = williams_r

        # 3. 计算最终因子值
        if oversold_breakthrough:
            return 1.0  # 强烈买入信号
        elif overbought_breakthrough:
            return -1.0  # 强烈卖出信号
        else:
            # 将Williams %R从[-100, 0]标准化到[-1, 1]
            # Williams %R = -100 → factor = -1 (超卖)
            # Williams %R = 0 → factor = 1 (超买)
            # Williams %R = -50 → factor = 0 (中性)
            normalized_value = (williams_r + 100) / 100 * 2 - 1
            return float(np.clip(normalized_value, -1.0, 1.0))

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value >= 0.9:
            return f"超卖区突破向上 ({value:.2f})"
        elif value >= 0.6:
            return f"超买区域 ({value:.2f})"
        elif value > 0:
            return f"偏强 ({value:.2f})"
        elif value <= -0.9:
            return f"超买区突破向下 ({value:.2f})"
        elif value <= -0.6:
            return f"超卖区域 ({value:.2f})"
        elif value < 0:
            return f"偏弱 ({value:.2f})"
        else:
            return f"中性 ({value:.2f})"

    def __str__(self) -> str:
        return f"WilliamsRFactor({self.length})"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================

// This source code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/
//@version=5
indicator('026.威廉指标', format=format.price, precision=2, timeframe='')

length = input(title='Length', defval=14)
src = input(close, 'Source')

_pr(length) =>
    max = ta.highest(length)
    min = ta.lowest(length)
    100 * (src - max) / (max - min)

percentR = _pr(length)

obPlot = hline(-20, title='Upper Band', color=#606060)
hline(-50, title='Middle Level', linestyle=hline.style_dotted, color=color.red)
osPlot = hline(-80, title='Lower Band', color=#606060)
fill(obPlot, osPlot, title='Background', color=color.new(#9915ff, 90))

plot(percentR, title='%R', color=color.new(#3A6CA8, 0))

plotshape(percentR[1] > -20 and percentR < -20 ? percentR : na, style=shape.triangledown, color=color.new(color.red, 0), location=location.top, title='卖点')
plotshape(percentR[1] < -80 and percentR > -80 ? percentR : na, style=shape.triangleup, color=color.new(color.green, 0), location=location.bottom, title='买点')

=============================================================================
转换说明：
=============================================================================

完整实现了Williams %R指标逻辑：
1. _pr()函数 → _calculate_williams_r()方法
2. ta.highest/ta.lowest → max()/min()函数
3. 超买超卖突破检测 → overbought_breakthrough/oversold_breakthrough
4. plotshape信号 → 因子值映射

关键转换点：
- Williams %R计算公式完全按照Pine Script实现
- 超买(-20)超卖(-80)阈值保持一致
- 突破信号检测逻辑对应原始的plotshape条件
- 因子值标准化到[-1, 1]区间

"""