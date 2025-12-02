#!/usr/bin/env python3
"""
DMI动向指标因子

基于DMI（方向性运动指标）的技术分析因子
通过+DI和-DI的差值判断趋势方向强度
"""

import numpy as np
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class DMIDirectionalFactor(BaseFactor):
    """
    DMI动向指标因子

    原理：
    - +DM：当日最高价减去前日最高价的值（上升动向值）
    - -DM：前日最低价减去当日最低价的值（下降动向值）
    - TR：真实波幅，衡量价格波动范围
    - +DI：100 * RMA(+DM) / RMA(TR)（上升方向指标）
    - -DI：100 * RMA(-DM) / RMA(TR)（下降方向指标）
    - ADX：趋势强度指标，基于+DI和-DI的差值计算

    因子特征：
    - 范围：-1到+1
    - +1：+DI完全强于-DI（强烈上涨趋势）
    - -1：-DI完全强于+DI（强烈下跌趋势）
    - 0：+DI和-DI相等（无明确趋势）
    - 中间值：基于(+DI - -DI)的标准化值

    参数：
    - adx_smoothing: ADX平滑周期（默认14）
    - di_length: DI计算周期（默认14）
    - threshold: ADX阈值（默认20，用于判断趋势强度）
    """

    def __init__(self,
                 name: str,
                 adx_smoothing: int = 14,
                 di_length: int = 14,
                 threshold: int = 20,
                 **params):
        super().__init__(name, **params)

        self.adx_smoothing = adx_smoothing
        self.di_length = di_length
        self.threshold = threshold
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return max(self.adx_smoothing, self.di_length) + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        DMI动向指标因子增量计算

        算法步骤：
        1. 计算+DM和-DM（方向性运动值）
        2. 计算TR（真实波幅）
        3. 使用RMA平滑+DM、-DM和TR
        4. 计算+DI和-DI
        5. 返回标准化的(+DI - -DI)差值
        """
        current_high = market_data.high
        current_low = market_data.low
        current_close = market_data.close

        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'prev_high': None,
                'prev_low': None,
                'prev_close': None,
                'plus_dm_rma': None,
                'minus_dm_rma': None,
                'tr_rma': None,
                'adx_rma': None
            }

        state = self._factor_states[symbol]

        if state['prev_high'] is None:
            state['prev_high'] = current_high
            state['prev_low'] = current_low
            state['prev_close'] = current_close
            return None

        # 计算DM
        up = current_high - state['prev_high']
        down = state['prev_low'] - current_low
        plus_dm = up if (up > down and up > 0) else 0
        minus_dm = down if (down > up and down > 0) else 0

        # 计算TR
        hl = current_high - current_low
        hc = abs(current_high - state['prev_close'])
        lc = abs(current_low - state['prev_close'])
        tr = max(hl, hc, lc)

        # RMA计算
        alpha = 1 / self.di_length
        if state['plus_dm_rma'] is None:
            state['plus_dm_rma'] = plus_dm
            state['minus_dm_rma'] = minus_dm
            state['tr_rma'] = tr
        else:
            state['plus_dm_rma'] = alpha * plus_dm + (1 - alpha) * state['plus_dm_rma']
            state['minus_dm_rma'] = alpha * minus_dm + (1 - alpha) * state['minus_dm_rma']
            state['tr_rma'] = alpha * tr + (1 - alpha) * state['tr_rma']

        # 计算DI
        if state['tr_rma'] < 1e-10:
            return 0.0

        plus_di = 100 * state['plus_dm_rma'] / state['tr_rma']
        minus_di = 100 * state['minus_dm_rma'] / state['tr_rma']

        # 计算ADX
        sum_di = plus_di + minus_di
        if sum_di < 1e-10:
            dx = 0
        else:
            dx = 100 * abs(plus_di - minus_di) / sum_di

        alpha_adx = 1 / self.adx_smoothing
        if state['adx_rma'] is None:
            state['adx_rma'] = dx
        else:
            state['adx_rma'] = alpha_adx * dx + (1 - alpha_adx) * state['adx_rma']

        state['prev_high'] = current_high
        state['prev_low'] = current_low
        state['prev_close'] = current_close

        # 归一化：(plus_di - minus_di) / 100
        signal = (plus_di - minus_di) / 100
        return float(np.clip(signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value >= 0.7:
            return f"强烈上涨趋势 ({value:.2f})"
        elif value >= 0.3:
            return f"上涨趋势 ({value:.2f})"
        elif value > 0:
            return f"弱上涨 ({value:.2f})"
        elif value <= -0.7:
            return f"强烈下跌趋势 ({value:.2f})"
        elif value <= -0.3:
            return f"下跌趋势 ({value:.2f})"
        elif value < 0:
            return f"弱下跌 ({value:.2f})"
        else:
            return f"无趋势 ({value:.2f})"

    def __str__(self) -> str:
        return f"DMIDirectionalFactor(adx={self.adx_smoothing},di={self.di_length})"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================

// This source code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/
//@version=4
study(title="DMI动向指标", shorttitle="DMI动向指标", format=format.price, precision=4, resolution="")
lensig = input(14, title="ADX Smoothing", minval=1)
len = input(14, minval=1, title="DI Length")
th = input(title="Threshold", type=input.integer, defval=20)
bg = input(title="Background Color", defval=true)

up = change(high)
down = -change(low)
plusDM = na(up) ? na : (up > down and up > 0 ? up : 0)
minusDM = na(down) ? na : (down > up and down > 0 ? down : 0)
trur = rma(tr, len)
plus = fixnan(100 * rma(plusDM, len) / trur)
minus = fixnan(100 * rma(minusDM, len) / trur)
sum = plus + minus
adx = 100 * rma(abs(plus - minus) / (sum == 0 ? 1 : sum), lensig)

plot(adx, color=adx >=th ? color.white : color.gray, title="ADX", linewidth=2)
plot(plus, color=color.blue, title="+DI")
plot(minus, color=color.red, title="-DI")

DMI_h1 = hline(th, color=color.gray)
DMI_h0 = hline(0, color=color.gray)
fill(DMI_h0, DMI_h1, title="No trend BG", color=color.black, transp=50)
bgcolor(bg ? (adx >= th ? (plus > minus ? color.blue : (plus < minus ? color.red : na)) : na) : na, transp=90)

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
