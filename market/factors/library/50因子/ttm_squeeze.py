#!/usr/bin/env python3
"""
TTM挤压指标因子

基于TTM Squeeze的技术分析因子
通过布林带和Keltner通道的关系识别市场挤压和突破
"""

import numpy as np
from typing import Optional, Dict, Any, List
from market.factors.base import BaseFactor
from events import KlineEvent


class TTMSqueezeFactor(BaseFactor):
    """
    TTM挤压指标因子

    原理：
    - 布林带：基于价格标准差的波动通道
    - Keltner通道：基于ATR的波动通道
    - 挤压状态：布林带完全在Keltner通道内（市场波动收缩）
    - 释放状态：布林带突破Keltner通道（市场波动扩张）
    - 动量值：基于线性回归的价格动量

    因子特征：
    - 范围：-1到+1
    - +1：强烈多头信号（挤压释放+正动量）
    - -1：强烈空头信号（挤压释放+负动量）
    - 0：中性或挤压中
    - 中间值：基于动量强度和挤压状态

    参数：
    - bb_length: 布林带周期（默认20）
    - bb_mult: 布林带宽度倍数（默认2.0）
    - kc_length: Keltner通道周期（默认20）
    - kc_mult: Keltner通道宽度倍数（默认1.5）
    """

    def __init__(self,
                 name: str,
                 bb_length: int = 20,
                 bb_mult: float = 2.0,
                 kc_length: int = 20,
                 kc_mult: float = 1.5,
                 **params):
        super().__init__(name, **params)
        self.bb_length = bb_length
        self.bb_mult = bb_mult
        self.kc_length = kc_length
        self.kc_mult = kc_mult

        # 因子状态管理
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return max(self.bb_length, self.kc_length) + 10

    def _calculate_sma(self, values: List[float], period: int) -> float:
        """计算简单移动平均"""
        if len(values) < period:
            return sum(values) / len(values) if values else 0.0
        return sum(values[-period:]) / period

    def _calculate_stdev(self, values: List[float], period: int) -> float:
        """计算标准差"""
        if len(values) < period:
            period = len(values)
        if period < 2:
            return 0.0

        recent_values = values[-period:]
        mean = sum(recent_values) / period
        variance = sum((x - mean) ** 2 for x in recent_values) / period
        return variance ** 0.5

    def _calculate_tr(self, high: float, low: float, prev_close: float) -> float:
        """计算真实波幅"""
        hl = high - low
        hc = abs(high - prev_close)
        lc = abs(low - prev_close)
        return max(hl, hc, lc)

    def _calculate_linreg(self, values: List[float], period: int) -> float:
        """计算线性回归值"""
        if len(values) < period:
            return 0.0

        y = values[-period:]
        n = len(y)
        x = list(range(n))

        # 计算线性回归 y = a + b*x
        sum_x = sum(x)
        sum_y = sum(y)
        sum_xy = sum(x[i] * y[i] for i in range(n))
        sum_xx = sum(x[i] * x[i] for i in range(n))

        # 斜率
        denominator = n * sum_xx - sum_x * sum_x
        if abs(denominator) < 1e-10:
            return 0.0

        slope = (n * sum_xy - sum_x * sum_y) / denominator
        intercept = (sum_y - slope * sum_x) / n

        # 返回最后一个点的回归值
        return intercept + slope * (n - 1)

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        TTM挤压指标因子增量计算

        算法步骤：
        1. 维护价格、高低价历史
        2. 计算布林带上下轨
        3. 计算Keltner通道上下轨
        4. 判断挤压状态
        5. 计算线性回归动量
        6. 生成交易信号
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low

        # 初始化状态
        if symbol not in self._factor_states:
            max_period = max(self.bb_length, self.kc_length)
            self._factor_states[symbol] = {
                'close_history': [],
                'high_history': [],
                'low_history': [],
                'tr_history': [],
                'max_history': max_period + 10,
                'prev_close': None,
                'prev_sqz_on': False,
                'prev_val': None
            }

        state = self._factor_states[symbol]

        # 更新历史数据
        state['close_history'].append(current_close)
        state['high_history'].append(current_high)
        state['low_history'].append(current_low)

        # 计算TR
        if state['prev_close'] is not None:
            tr = self._calculate_tr(current_high, current_low, state['prev_close'])
            state['tr_history'].append(tr)

        state['prev_close'] = current_close

        # 保持历史数据长度
        for key in ['close_history', 'high_history', 'low_history', 'tr_history']:
            if len(state[key]) > state['max_history']:
                state[key] = state[key][-state['max_history']:]

        # 需要足够的数据
        min_required = max(self.bb_length, self.kc_length)
        if len(state['close_history']) < min_required:
            return None

        # 1. 计算布林带
        bb_basis = self._calculate_sma(state['close_history'], self.bb_length)
        bb_dev = self.bb_mult * self._calculate_stdev(state['close_history'], self.bb_length)
        upper_bb = bb_basis + bb_dev
        lower_bb = bb_basis - bb_dev

        # 2. 计算Keltner通道
        kc_ma = self._calculate_sma(state['close_history'], self.kc_length)
        kc_range = self._calculate_sma(state['tr_history'], self.kc_length) if len(state['tr_history']) >= self.kc_length else 0
        upper_kc = kc_ma + kc_range * self.kc_mult
        lower_kc = kc_ma - kc_range * self.kc_mult

        # 3. 判断挤压状态
        sqz_on = (lower_bb > lower_kc) and (upper_bb < upper_kc)  # 挤压中
        sqz_off = (lower_bb < lower_kc) and (upper_bb > upper_kc)  # 挤压释放

        # 4. 计算动量值（线性回归）
        # Pine Script: linreg(source - avg(avg(highest(high, lengthKC), lowest(low, lengthKC)),sma(close,lengthKC)), lengthKC, 0)
        highest_high = max(state['high_history'][-self.kc_length:])
        lowest_low = min(state['low_history'][-self.kc_length:])
        mid_line = (highest_high + lowest_low) / 2
        kc_sma = self._calculate_sma(state['close_history'], self.kc_length)
        avg_line = (mid_line + kc_sma) / 2

        # 计算偏离值序列
        deviation_values = []
        for i in range(len(state['close_history']) - self.kc_length, len(state['close_history'])):
            if i >= 0:
                deviation_values.append(state['close_history'][i] - avg_line)

        val = self._calculate_linreg(deviation_values, self.kc_length) if deviation_values else 0.0

        # 5. 生成交易信号
        factor_value = 0.0

        # 买入信号：val>0 and sqzOff and (sqzOn[1] or val[1]<0)
        buy_signal = val > 0 and sqz_off and (state['prev_sqz_on'] or (state['prev_val'] is not None and state['prev_val'] < 0))

        # 卖出信号：val<0 and sqzOff and (sqzOn[1] or val[1]>0)
        sell_signal = val < 0 and sqz_off and (state['prev_sqz_on'] or (state['prev_val'] is not None and state['prev_val'] > 0))

        if buy_signal:
            factor_value = 1.0  # 强烈买入信号
        elif sell_signal:
            factor_value = -1.0  # 强烈卖出信号
        elif sqz_on:
            # 挤压中，基于动量方向给出弱信号
            if val > 0:
                factor_value = 0.3  # 挤压中正动量
            elif val < 0:
                factor_value = -0.3  # 挤压中负动量
            else:
                factor_value = 0.0
        else:
            # 非挤压状态，基于动量强度
            if val > 0:
                # 正动量，检查是否上升
                if state['prev_val'] is not None and val > state['prev_val']:
                    factor_value = 0.6  # 上升动量
                else:
                    factor_value = 0.4  # 减弱动量
            elif val < 0:
                # 负动量，检查是否下降
                if state['prev_val'] is not None and val < state['prev_val']:
                    factor_value = -0.6  # 下降动量
                else:
                    factor_value = -0.4  # 减弱动量
            else:
                factor_value = 0.0

        # 更新前值
        state['prev_sqz_on'] = sqz_on
        state['prev_val'] = val

        return float(np.clip(factor_value, -1.0, 1.0))

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value >= 0.9:
            return f"挤压释放-强烈买入 ({value:.2f})"
        elif value >= 0.5:
            return f"上升动量 ({value:.2f})"
        elif value > 0.2:
            return f"挤压中-正动量 ({value:.2f})"
        elif value > 0:
            return f"弱多 ({value:.2f})"
        elif value <= -0.9:
            return f"挤压释放-强烈卖出 ({value:.2f})"
        elif value <= -0.5:
            return f"下降动量 ({value:.2f})"
        elif value < -0.2:
            return f"挤压中-负动量 ({value:.2f})"
        elif value < 0:
            return f"弱空 ({value:.2f})"
        else:
            return f"中性 ({value:.2f})"

    def __str__(self) -> str:
        return f"TTMSqueezeFactor(bb={self.bb_length},kc={self.kc_length})"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================

// This source code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/
//@version=4
study(title="036.TTM挤压指标", overlay=false)

length = input(20, title="布林带周期")
mult = input(2.0,title="布林带宽度")
lengthKC=input(20, title="Keltner通道周期")
multKC = input(1.5, title="Keltner通道宽度")
signal_close = input(title="平仓信号", type=input.bool, defval=true)
ma_filter = input(title="EMA过滤", type=input.bool, defval=false)
ma_length = input(title="EMA周期", type=input.integer, defval=144)

ema = ema(close, ma_length)

// Calculate BB
source = close
basis = sma(source, length)
dev = multKC * stdev(source, length)
upperBB = basis + dev
lowerBB = basis - dev

// Calculate KC
ma = sma(source, lengthKC)
range = tr
rangema = sma(range, lengthKC)
upperKC = ma + rangema * multKC
lowerKC = ma - rangema * multKC

sqzOn  = (lowerBB > lowerKC) and (upperBB < upperKC)
sqzOff = (lowerBB < lowerKC) and (upperBB > upperKC)
noSqz  = (sqzOn == false) and (sqzOff == false)

val = linreg(source  -  avg(avg(highest(high, lengthKC), lowest(low, lengthKC)),sma(close,lengthKC)), lengthKC,0)

bcolor = if val > 0
    if val > nz(val[1])
        #26A69A
    else
        #B2DFDB
else
    if val < nz(val[1])
        #EF5350
    else
        #FFCDD2

plot(val, color=bcolor, style=plot.style_histogram, linewidth=2)

scolor = if noSqz
    color.gray
else
    if sqzOn
        color.white
bgcolor(scolor)

//long condition
buy_signal = if val>0 and sqzOff and (sqzOn[1] or val[1]<0)
    true
else
    false
//short condition
sell_signal = if val<0 and sqzOff and (sqzOn[1] or val[1]>0)
    true
else
    false

=============================================================================
"""
