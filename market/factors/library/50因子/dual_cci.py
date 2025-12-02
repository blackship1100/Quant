#!/usr/bin/env python3
"""
双CCI指标

原始Pine Script指标转换而来
"""

import numpy as np
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class DualCCIFactor(BaseFactor):
    """
    双CCI指标

    原理：
    基于Pine Script指标转换，具体原理见原始代码

    因子特征：
    - TODO: 添加因子特征说明
    - TODO: 添加取值范围说明
    - TODO: 添加信号含义说明

    参数：
            - 快线: 默认值 未指定
        - 慢线: 默认值 未指定
        - 高亮区域: 默认值 true
        - 使用趋势过滤: 默认值 false
        - 趋势快线: 默认值 未指定
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)

        self.fast_length = params.get('fast_length', 55)
        self.slow_length = params.get('slow_length', 144)
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return max(self.fast_length, self.slow_length) + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        因子增量计算

        双CCI指标：快慢CCI的差值
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low

        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'hlc3_history': [],
                'max_hlc3_history': self.slow_length
            }

        state = self._factor_states[symbol]
        hlc3 = (current_high + current_low + current_close) / 3
        state['hlc3_history'].append(hlc3)
        if 'max_hlc3_history' in state and len(state['hlc3_history']) > state['max_hlc3_history']:
            state['hlc3_history'] = state['hlc3_history'][-state['max_hlc3_history']:]

        if len(state['hlc3_history']) < self.slow_length:
            return None

        # 计算CCI
        def calc_cci(length):
            data = list(state['hlc3_history'])[-length:]
            ma = np.mean(data)
            md = np.mean([abs(x - ma) for x in data])
            if md < 1e-10:
                return 0
            return (hlc3 - ma) / (0.015 * md)

        cci_fast = calc_cci(self.fast_length)
        cci_slow = calc_cci(self.slow_length)

        # 归一化到[-1, 1]
        signal = np.tanh((cci_fast - cci_slow) / 200)
        return float(np.clip(signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        # TODO: 实现因子值解释逻辑
        return f"因子值: {value:.4f}"

    def __str__(self) -> str:
        return f"DualCCIFactor(DualCCI)"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================

// This source code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/
//@version=4
study(title="011.双CCI指标", shorttitle="011.双CCI指标")
length1 = input(55, minval=1,title="快线")
length2 = input(144, minval=1,title="慢线")
showhightlight = input(title="高亮区域",type=input.bool, defval=true)
showhightrend = input(title="使用趋势过滤",type=input.bool, defval=false)
length3 = input(144, minval=1,title="趋势快线")
length4 = input(233, minval=1,title="趋势慢线")
showcross = input(title="金死叉",type=input.bool, defval=false)
src = input(close, title="Source")
ma1 = sma(src, length1)
ma2 = sma(src, length2)
ma3 = ema(src, length3)
ma4 = ema(src, length4)
cci1 = (src - ma1) / (0.015 * dev(src, length1))
cci2 = (src - ma2) / (0.015 * dev(src, length2))
cci1l = plot(cci1, color=#2194f3,title="快线")
cci2l = plot(cci2, color=#e91c64,title="慢线")
fill(cci1l, cci2l, title="Highlight", color= (cci1 > cci2+100 and cci1>120 and (showhightrend ? ma3<ma4 : true) and showhightlight ? #e91c64 : (cci1 < cci2-100 and cci1<-120 and (showhightrend ? ma3>ma4 : true) and showhightlight? #2194f3 : color.new(color.white, 100))), transp=50)

obLevel = hline(100, title="100", color=color.gray, linestyle=hline.style_dotted)
osLevel = hline(-100, title="-100", color=color.gray, linestyle=hline.style_dotted)
fill(obLevel, osLevel, title="Background", color=color.yellow, transp=95)

plot(crossunder(cci1, cci2) and showcross ? cci1 : na, color=color.red, style = plot.style_circles, linewidth = 4, transp = 0, title="死叉")
plot(crossover(cci1, cci2) and showcross ? cci1 : na, color=color.green, style = plot.style_circles, linewidth = 4, transp = 0, title="金叉")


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
