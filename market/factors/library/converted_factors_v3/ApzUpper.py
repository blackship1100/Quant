#!/usr/bin/env python3
"""
ApzUpper因子 - 自适应价格区间上轨
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class ApzUpperFactor(BaseFactor):
    """
    ApzUpper因子 - 自适应价格区间上轨指标

    原始公式:
    N=10
    M=20
    PARAM=2
    VOL = EMA(EMA(HIGH-LOW, N), N)
    MID = EMA(EMA(CLOSE, M), M)
    UPPER = MID + PARAM * VOL  # 上轨
    Signal = (UPPER - MID) / MID  # 归一化

    ApzUpper（Adaptive Price Zone 自适应性价格区间）计算上轨位置

    实现说明:
    - 使用双重EMA计算价格波动率 VOL
    - 使用双重EMA计算收盘价中轨 MID
    - 计算上轨：UPPER = MID + 2*VOL
    - 返回归一化的上轨偏离度
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.m_period = 2 * period  # M = 2*N
        self.param = 2  # 通道参数

        # 计算EMA的alpha系数
        self.alpha_n = 2.0 / (period + 1)
        self.alpha_m = 2.0 / (self.m_period + 1)

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算ApzUpper因子"""
        high = market_data.high
        low = market_data.low
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'ema_hl': None,          # EMA(HIGH-LOW, N)
                'ema_ema_hl': None,      # EMA(EMA(HIGH-LOW, N), N) = VOL
                'ema_close': None,       # EMA(CLOSE, M)
                'ema_ema_close': None,   # EMA(EMA(CLOSE, M), M) = MID
            }
            return None

        state = self._states[symbol]
        hl = high - low

        # 计算 VOL = EMA(EMA(HIGH-LOW, N), N)
        if state['ema_hl'] is None:
            state['ema_hl'] = hl
        else:
            state['ema_hl'] = self.alpha_n * hl + (1 - self.alpha_n) * state['ema_hl']

        if state['ema_ema_hl'] is None:
            state['ema_ema_hl'] = state['ema_hl']
        else:
            state['ema_ema_hl'] = self.alpha_n * state['ema_hl'] + (1 - self.alpha_n) * state['ema_ema_hl']

        # 计算 MID = EMA(EMA(CLOSE, M), M)
        if state['ema_close'] is None:
            state['ema_close'] = close
        else:
            state['ema_close'] = self.alpha_m * close + (1 - self.alpha_m) * state['ema_close']

        if state['ema_ema_close'] is None:
            state['ema_ema_close'] = state['ema_close']
            return None
        else:
            state['ema_ema_close'] = self.alpha_m * state['ema_close'] + (1 - self.alpha_m) * state['ema_ema_close']

        # 计算上轨: UPPER = MID + PARAM*VOL
        upper = state['ema_ema_close'] + self.param * state['ema_ema_hl']

        # 归一化: (UPPER - MID) / MID = PARAM * VOL / MID
        if abs(state['ema_ema_close']) < 1e-10:
            return 0.0

        result = (upper - state['ema_ema_close']) / state['ema_ema_close']
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
