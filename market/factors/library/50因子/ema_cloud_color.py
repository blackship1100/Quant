#!/usr/bin/env python3
"""EMA云变色版 - 原始Pine Script指标转换"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class EMACloudColorFactor(BaseFactor):
    """EMA云变色版

    原理:
    1. 计算短期EMA(100)和长期EMA(200)
    2. 云图颜色由两条EMA的相对位置决定:
       - mashort >= malong: 多头云图(绿色/蓝色)
       - mashort < malong: 空头云图(红色/黄色)
    3. 额外判断EMA的连续下跌/上涨趋势来细化颜色

    返回: 价格相对于EMA云图的位置和云图状态
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)

        self.length_short = params.get('length_short', 100)
        self.length_long = params.get('length_long', 200)
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return self.length_long + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        current_close = market_data.close

        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'ema_short': None,
                'ema_long': None,
                'ema_short_history': deque(maxlen=6),  # 保存6个历史值用于趋势判断
                'ema_long_history': deque(maxlen=6),
                'count': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1

        # 计算短期和长期EMA
        alpha_short = 2.0 / (self.length_short + 1.0)
        alpha_long = 2.0 / (self.length_long + 1.0)

        if state['ema_short'] is None:
            state['ema_short'] = current_close
            state['ema_long'] = current_close
        else:
            state['ema_short'] = alpha_short * current_close + (1 - alpha_short) * state['ema_short']
            state['ema_long'] = alpha_long * current_close + (1 - alpha_long) * state['ema_long']

        # 保存历史
        state['ema_short_history'].append(state['ema_short'])
        state['ema_long_history'].append(state['ema_long'])

        # 需要足够数据
        if state['count'] < self.length_long:
            return None

        # 1. 计算价格相对于云图的位置
        cloud_upper = max(state['ema_short'], state['ema_long'])
        cloud_lower = min(state['ema_short'], state['ema_long'])
        cloud_mid = (cloud_upper + cloud_lower) / 2.0

        # 价格在云图上方/内部/下方
        if current_close > cloud_upper:
            position = (current_close - cloud_upper) / cloud_upper
        elif current_close < cloud_lower:
            position = (current_close - cloud_lower) / cloud_lower
        else:
            # 价格在云图内部
            if abs(cloud_upper - cloud_lower) > 1e-10:
                position = (current_close - cloud_mid) / (cloud_upper - cloud_lower) * 0.3
            else:
                position = 0.0

        # 2. 判断云图状态 (多头/空头)
        cloud_bullish = state['ema_short'] >= state['ema_long']

        # 3. 判断EMA趋势 (连续下跌/上涨)
        if len(state['ema_short_history']) >= 5:
            # 检查短期EMA是否连续下跌
            short_declining = all(
                state['ema_short_history'][i] > state['ema_short_history'][i+1]
                for i in range(len(state['ema_short_history'])-5, len(state['ema_short_history'])-1)
            )
            long_declining = all(
                state['ema_long_history'][i] > state['ema_long_history'][i+1]
                for i in range(len(state['ema_long_history'])-5, len(state['ema_long_history'])-1)
            )
        else:
            short_declining = False
            long_declining = False

        # 4. 综合信号
        # 基础信号: 位置 + 云图状态
        signal = position

        # 云图状态调整
        if cloud_bullish:
            signal += 0.2  # 多头云图加分
            if short_declining:
                signal -= 0.1  # 但短期EMA下跌减分
        else:
            signal -= 0.2  # 空头云图减分
            if long_declining:
                signal -= 0.1  # 长期EMA下跌再减分

        return float(np.clip(signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.5:
            return f"强多头(价格远超云图): {value:.4f}"
        elif value > 0.2:
            return f"多头(价格在云图上方): {value:.4f}"
        elif value > -0.2:
            return f"震荡(价格在云图内): {value:.4f}"
        elif value > -0.5:
            return f"空头(价格在云图下方): {value:.4f}"
        else:
            return f"强空头(价格远低于云图): {value:.4f}"

    def __str__(self) -> str:
        return f"EMACloudColorFactor(EMA_Cloud_Color)"
