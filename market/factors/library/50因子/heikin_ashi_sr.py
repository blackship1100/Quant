#!/usr/bin/env python3
"""
Heikin Ashi平均K线支撑压力版

原始Pine Script指标转换而来
"""

import numpy as np
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class HeikinAshiSRFactor(BaseFactor):
    """
    Heikin Ashi平均K线支撑压力版

    原理：
    基于Pine Script指标转换，具体原理见原始代码

    因子特征：
    - TODO: 添加因子特征说明
    - TODO: 添加取值范围说明
    - TODO: 添加信号含义说明

    参数：
            - EMA周期: 默认值 144
        - 引线长度: 默认值 12
        - 上下引线容差: 默认值 5
        - 支撑压力线周期: 默认值 12
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)

        self.ema_length = params.get('ema_length', 144)
        self.wick_size = params.get('wick_size', 12)
        self.wick_size_range = params.get('wick_size_range', 5)
        self.length_rs = params.get('length_rs', 12)

        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return max(self.ema_length, self.length_rs) + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        因子增量计算

        基于Heikin Ashi K线的买卖信号判断
        买入信号: 长下引线+长上引线+价格在EMA上方+前一K线看跌转看涨
        卖出信号: 长下引线+长上引线+价格在EMA下方+前一K线看涨转看跌
        """
        current_open = market_data.open
        current_high = market_data.high
        current_low = market_data.low
        current_close = market_data.close

        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'ha_open': None,
                'ha_close': None,
                'prev_ha_open': None,
                'prev_ha_close': None,
                'ha_close_history': [],
                'ema': None
            }

        state = self._factor_states[symbol]

        # 计算Heikin Ashi K线
        # ha_close = (O+H+L+C) / 4
        ha_close = (current_open + current_high + current_low + current_close) / 4.0

        # ha_open = (prev_ha_open + prev_ha_close) / 2
        if state['ha_open'] is None:
            ha_open = (current_open + current_close) / 2.0
        else:
            ha_open = (state['ha_open'] + state['ha_close']) / 2.0

        # ha_high = max(H, ha_open, ha_close)
        ha_high = max(current_high, ha_open, ha_close)

        # ha_low = min(L, ha_open, ha_close)
        ha_low = min(current_low, ha_open, ha_close)

        # 更新历史
        state['ha_close_history'].append(ha_close)
        if len(state['ha_close_history']) > self.ema_length:
            state['ha_close_history'] = state['ha_close_history'][-self.ema_length:]

        # 保存上一个HA K线数据
        state['prev_ha_open'] = state['ha_open']
        state['prev_ha_close'] = state['ha_close']
        state['ha_open'] = ha_open
        state['ha_close'] = ha_close

        # 计算EMA
        alpha = 2.0 / (self.ema_length + 1.0)
        if state['ema'] is None:
            state['ema'] = ha_close
        else:
            state['ema'] = alpha * ha_close + (1 - alpha) * state['ema']

        # 数据不足时返回None
        if state['prev_ha_open'] is None or state['prev_ha_close'] is None:
            return None

        # 计算K线实体和引线
        body_size = abs(ha_close - ha_open)
        wick_bot = min(ha_close, ha_open) - ha_low  # 下引线
        wick_top = ha_high - max(ha_close, ha_open)  # 上引线

        # 买入信号判断
        show_buy = (
            body_size * self.wick_size < wick_bot and  # 长下引线
            body_size * self.wick_size < wick_top and  # 长上引线
            ha_close > state['ema'] and  # 价格在EMA上方
            state['prev_ha_close'] < state['prev_ha_open'] and  # 前一K线看跌
            abs(wick_top - wick_bot) < body_size * self.wick_size_range  # 上下引线相近
        )

        # 卖出信号判断
        show_sell = (
            body_size * self.wick_size < wick_bot and  # 长下引线
            body_size * self.wick_size < wick_top and  # 长上引线
            ha_close < state['ema'] and  # 价格在EMA下方
            state['prev_ha_close'] > state['prev_ha_open'] and  # 前一K线看涨
            abs(wick_top - wick_bot) < body_size * self.wick_size_range  # 上下引线相近
        )

        # 返回信号强度 [-1, 1]
        if show_buy:
            # 买入信号，根据价格相对EMA的距离计算强度
            strength = min((ha_close - state['ema']) / state['ema'], 1.0) if state['ema'] > 0 else 0
            return float(np.clip(strength, 0, 1))
        elif show_sell:
            # 卖出信号
            strength = min((state['ema'] - ha_close) / state['ema'], 1.0) if state['ema'] > 0 else 0
            return float(np.clip(-strength, -1, 0))
        else:
            # 无信号，返回趋势判断
            if state['ema'] > 0:
                trend = (ha_close - state['ema']) / state['ema']
                return float(np.clip(trend * 0.1, -1, 1))  # 弱化无明确信号时的值
            return 0.0

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        # TODO: 实现因子值解释逻辑
        return f"因子值: {value:.4f}"

    def __str__(self) -> str:
        return f"HeikinAshiSRFactor(HeikinAshiSR)"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================

// This source code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/

//@version=4
study(title="014.Heikin Ashi平均K线支撑压力版", overlay=true)

col_green = #26a69a
col_red = #ef5350

ema_length = input(title="EMA周期", type=input.integer, defval=144)
wick_size = input(title="引线长度", type=input.integer, defval=12)
wick_size_range = input(title="上下引线容差", type=input.integer, defval=5)

ha_t = heikinashi(syminfo.tickerid)
ha_open = security(ha_t, timeframe.period, open)
ha_close = security(ha_t, timeframe.period, close)
ha_high = security(ha_t, timeframe.period, high)
ha_low = security(ha_t, timeframe.period, low)

ema = ema(ha_close, ema_length)
plot(ema, color=color.white, linewidth=3)

bar_color = ha_close>ha_open ? col_green : col_red
plotshape(ha_close, style=shape.square, location = location.bottom, color=bar_color)

body_size = abs(ha_close-ha_open)
wick_bot = min(ha_close,ha_open)-ha_low
wick_top = ha_high - max(ha_close,ha_open)

show_buy = if (body_size*wick_size < wick_bot and body_size*wick_size< wick_top and ha_close > ema and ha_close[1]<ha_open[1] and abs(wick_top-wick_bot)<body_size*wick_size_range)
    true
else
    false
show_sell = if (body_size*wick_size < wick_bot and body_size*wick_size< wick_top and ha_close < ema and ha_close[1]>ha_open[1] and abs(wick_top-wick_bot)<body_size*wick_size_range)
    true
else
    false


plotshape(show_buy, text='B', style=shape.labelup, location=location.belowbar, color=col_green, textcolor=color.white)
plotshape(show_sell, text='S', style=shape.labeldown, location=location.abovebar, color=col_red, textcolor=color.white)

lengthRS = input(title="支撑压力线周期", defval=12)
highRS   = valuewhen(high >= highest(high, lengthRS), high, 0)
lowRS    = valuewhen(low <= lowest(low, lengthRS), low, 0)
plot(highRS ? highRS : na, color=col_red, linewidth=1,title="阻力", style=plot.style_circles)
plot(lowRS ? lowRS : na, color=col_green, linewidth=1,title="支撑", style=plot.style_circles)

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
