#!/usr/bin/env python3
"""
Rsih因子 - RSI与其EMA的差值
"""

import numpy as np
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class RsihFactor(BaseFactor):
    """
    Rsih因子 - RSI偏离其平滑线

    原理：
    - 计算RSI指标及其长期EMA
    - Rsih = RSI - EMA(RSI, 4*n)
    - RSI使用EWM计算上涨动能与总动能比值

    因子特征：
    - 正值表示RSI高于平滑线，短期超买
    - 负值表示RSI低于平滑线，短期超卖
    - 捕捉RSI的短期偏离
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha_rsi = 2.0 / (period + 1)
        self.alpha_signal = 2.0 / (4 * period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Rsih增量计算

        公式:
        - close_diff_pos = max(0, close - ref_close)
        - sma_diff_pos = EWM(close_diff_pos, n)
        - abs_sma_diff_pos = EWM(abs(close - ref_close), n)
        - RSI = 100 * sma_diff_pos / abs_sma_diff_pos
        - RSI_ema = EWM(RSI, 4*n)
        - Rsih = RSI - RSI_ema
        """
        current_price = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'last_price': current_price,
                'sma_diff_pos': 0.0,
                'abs_sma_diff_pos': 0.0,
                'rsi_ema': 50.0,
                'initialized': False
            }
            return None

        state = self._states[symbol]

        # 计算价格变化
        close_diff = current_price - state['last_price']
        close_diff_pos = max(0, close_diff)
        abs_diff = abs(close_diff)

        # 更新EWM
        if not state['initialized']:
            state['sma_diff_pos'] = close_diff_pos
            state['abs_sma_diff_pos'] = abs_diff
            state['initialized'] = True
        else:
            state['sma_diff_pos'] = self.alpha_rsi * close_diff_pos + (1 - self.alpha_rsi) * state['sma_diff_pos']
            state['abs_sma_diff_pos'] = self.alpha_rsi * abs_diff + (1 - self.alpha_rsi) * state['abs_sma_diff_pos']

        state['last_price'] = current_price

        # 计算RSI
        if state['abs_sma_diff_pos'] == 0:
            rsi = 50.0
        else:
            rsi = 100.0 * state['sma_diff_pos'] / state['abs_sma_diff_pos']

        # 计算RSI的EMA
        state['rsi_ema'] = self.alpha_signal * rsi + (1 - self.alpha_signal) * state['rsi_ema']

        # 计算Rsih
        result = rsi - state['rsi_ema']

        return result
