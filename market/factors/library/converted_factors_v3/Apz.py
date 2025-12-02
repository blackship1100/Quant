#!/usr/bin/env python3
"""
Apz因子 - Adaptive Price Zone (自适应性价格区间)
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class ApzFactor(BaseFactor):
    """
    Apz因子 - 自适应性价格区间波动率指标

    原始公式:
    N=10
    M=20
    PARAM=2
    VOL=EMA(EMA(HIGH-LOW,N),N)
    UPPER=EMA(EMA(CLOSE,M),M)+PARAM*VOL
    LOWER=EMA(EMA(CLOSE,M),M)-PARAM*VOL
    APZ = VOL / EMA(EMA(CLOSE,M),M)  # 归一化

    APZ（Adaptive Price Zone 自适应性价格区间）与布林线 Bollinger
    Band 和肯通纳通道 Keltner Channel 很相似，都是根据价格波动性围
    绕均线而制成的价格通道。只是在这三个指标中计算价格波动性的方
    法不同。在布林线中用了收盘价的标准差，在肯通纳通道中用了真波
    幅 ATR，而在 APZ 中运用了最高价与最低价差值的 N 日双重指数平
    均来反映价格的波动幅度。

    实现说明:
    - 使用双重EMA计算价格波动率 VOL
    - 使用双重EMA计算收盘价平均
    - 返回归一化的波动率指标
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.m_period = 2 * period  # M = 2*N

        # 计算EMA的alpha系数
        self.alpha_n = 2.0 / (period + 1)
        self.alpha_m = 2.0 / (self.m_period + 1)

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算APZ因子"""
        high = market_data.high
        low = market_data.low
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'ema_hl': None,          # EMA(HIGH-LOW, N)
                'ema_ema_hl': None,      # EMA(EMA(HIGH-LOW, N), N) = VOL
                'ema_close': None,       # EMA(CLOSE, M)
                'ema_ema_close': None,   # EMA(EMA(CLOSE, M), M)
            }
            return None

        state = self._states[symbol]
        hl = high - low

        # 计算 EMA(HIGH-LOW, N)
        if state['ema_hl'] is None:
            state['ema_hl'] = hl
        else:
            state['ema_hl'] = self.alpha_n * hl + (1 - self.alpha_n) * state['ema_hl']

        # 计算 VOL = EMA(EMA(HIGH-LOW, N), N)
        if state['ema_ema_hl'] is None:
            state['ema_ema_hl'] = state['ema_hl']
        else:
            state['ema_ema_hl'] = self.alpha_n * state['ema_hl'] + (1 - self.alpha_n) * state['ema_ema_hl']

        # 计算 EMA(CLOSE, M)
        if state['ema_close'] is None:
            state['ema_close'] = close
        else:
            state['ema_close'] = self.alpha_m * close + (1 - self.alpha_m) * state['ema_close']

        # 计算 EMA(EMA(CLOSE, M), M)
        if state['ema_ema_close'] is None:
            state['ema_ema_close'] = state['ema_close']
            return None
        else:
            state['ema_ema_close'] = self.alpha_m * state['ema_close'] + (1 - self.alpha_m) * state['ema_ema_close']

        # APZ = VOL / EMA(EMA(CLOSE, M), M) - 归一化
        if abs(state['ema_ema_close']) < 1e-10:
            return 0.0

        result = state['ema_ema_hl'] / state['ema_ema_close']
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
