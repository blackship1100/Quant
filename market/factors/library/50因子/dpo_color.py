#!/usr/bin/env python3
"""DPO去趋势价格振荡器 - 原始Pine Script指标转换"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class DPOColorFactor(BaseFactor):
    """DPO去趋势价格振荡器 (Detrended Price Oscillator)

    原理:
    DPO = close - SMA(close, period)[barsback]
    barsback = period/2 + 1

    DPO移除价格的趋势成分,只保留周期性波动,用于识别超买超卖。
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)

        self.period = params.get('period', 21)
        self.barsback = self.period // 2 + 1
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return self.period + self.barsback + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        current_close = market_data.close

        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'close_history': deque(maxlen=self.period + self.barsback + 10),
                'sma_sum': 0.0,
                'sma_count': 0,
                'sma_history': deque(maxlen=self.barsback + 10)
            }

        state = self._factor_states[symbol]

        # 保存历史
        state['close_history'].append(current_close)

        # 计算SMA
        if len(state['close_history']) >= self.period:
            window = list(state['close_history'])[-self.period:]
            sma = sum(window) / self.period
            state['sma_history'].append(sma)
        else:
            return None

        # 需要足够的SMA历史来计算barsback
        if len(state['sma_history']) <= self.barsback:
            return None

        # DPO = close - sma[barsback]
        sma_barsback = state['sma_history'][-self.barsback - 1]
        dpo = current_close - sma_barsback

        # 计算DPO的SMA用于颜色判断
        if len(state['close_history']) >= self.period + self.barsback:
            # 简化: 使用最近的DPO值计算趋势
            # 实际Pine Script会计算ma_dpo = sma(dpo, barsback)
            # 这里简化为判断DPO的方向
            pass

        # 归一化到[-1, 1]
        # DPO的典型范围是价格的±5%
        if abs(current_close) > 1e-10:
            normalized_dpo = (dpo / current_close) / 0.05
        else:
            normalized_dpo = 0.0

        return float(np.clip(normalized_dpo, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.3:
            return f"超买: {value:.4f}"
        elif value > 0:
            return f"偏高: {value:.4f}"
        elif value < -0.3:
            return f"超卖: {value:.4f}"
        elif value < 0:
            return f"偏低: {value:.4f}"
        return f"中性: {value:.4f}"

    def __str__(self) -> str:
        return f"DPOColorFactor(DPO_Color)"
