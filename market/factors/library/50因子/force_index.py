#!/usr/bin/env python3
"""
Force Index强力指数因子

基于Force Index的技术分析因子
通过价格变化和成交量的结合衡量市场力量
"""

import numpy as np
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class ForceIndexFactor(BaseFactor):
    """
    Force Index强力指数因子

    原理：
    - Raw Force Index = change(close) * volume
    - Force Index = EMA(Raw Force Index, period)
    - 结合价格变化方向和成交量大小
    - 正值表示买方力量强，负值表示卖方力量强

    因子特征：
    - 范围：-1到+1（经过归一化）
    - +1：极强买方力量
    - -1：极强卖方力量
    - 0：买卖力量平衡
    - 使用历史百分位数归一化

    参数：
    - period: EMA平滑周期（默认13）
    """

    def __init__(self, name: str, period: int = 13, **params):
        super().__init__(name, **params)

        self.period = period
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return self.period + 20

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Force Index因子增量计算

        算法步骤：
        1. 计算价格变化 = close - close[1]
        2. 计算原始强力指数 = price_change * volume
        3. 计算EMA(原始强力指数, period)
        4. 使用历史百分位数归一化
        """
        current_close = market_data.close
        current_volume = market_data.volume

        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'prev_close': None,
                'force_index_ema': None,
                'fi_history': [],
                'max_history': 200
            }

        state = self._factor_states[symbol]

        # 第一次调用，保存当前价格
        if state['prev_close'] is None:
            state['prev_close'] = current_close
            return None

        # 1. 计算价格变化
        price_change = current_close - state['prev_close']

        # 2. 计算原始强力指数
        raw_force_index = price_change * current_volume

        # 3. 计算EMA
        alpha = 2.0 / (self.period + 1.0)
        if state['force_index_ema'] is None:
            state['force_index_ema'] = raw_force_index
        else:
            state['force_index_ema'] = alpha * raw_force_index + (1 - alpha) * state['force_index_ema']

        # 4. 保存历史用于归一化
        state['fi_history'].append(state['force_index_ema'])
        if len(state['fi_history']) > state['max_history']:
            state['fi_history'] = state['fi_history'][-state['max_history']:]

        # 更新前一收盘价
        state['prev_close'] = current_close

        # 数据不足
        if len(state['fi_history']) < 20:
            return None

        # 5. 归一化到[-1, 1]：使用历史数据的百分位
        fi_values = np.array(state['fi_history'])
        percentile_90 = np.percentile(fi_values, 90)
        percentile_10 = np.percentile(fi_values, 10)

        if abs(percentile_90 - percentile_10) < 1e-10:
            normalized = 0.0
        else:
            # 将当前值映射到[-1, 1]
            normalized = 2 * (state['force_index_ema'] - percentile_10) / (percentile_90 - percentile_10) - 1

        return float(np.clip(normalized, -1.0, 1.0))

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value >= 0.7:
            return f"极强买方力量 ({value:.2f})"
        elif value >= 0.3:
            return f"强买方 ({value:.2f})"
        elif value > 0:
            return f"偏多 ({value:.2f})"
        elif value <= -0.7:
            return f"极强卖方力量 ({value:.2f})"
        elif value <= -0.3:
            return f"强卖方 ({value:.2f})"
        elif value < 0:
            return f"偏空 ({value:.2f})"
        else:
            return f"平衡 ({value:.2f})"

    def __str__(self) -> str:
        return f"ForceIndexFactor(period={self.period})"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================

// This source code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/
//@version=4
study(title="013.Force Index强力指数", shorttitle="013.Force Index强力指数", format=format.volume, resolution="")
length = input(13, minval=1, title="FI Length")
efi = ema(change(close) * volume, length)
plot(efi, color=efi > 0 ? #26a69a : (efi < 0 ? #ef5350 : color.white), title="Force Index Line", linewidth=3)
hline(0, color=#606060, title="Zero", linestyle=hline.style_solid)

=============================================================================
"""
