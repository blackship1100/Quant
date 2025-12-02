#!/usr/bin/env python3
"""
Adosc因子 - 累积/派发震荡指标
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class AdoscFactor(BaseFactor):
    """
    Adosc因子 - 累积/派发震荡指标

    原始公式:
    AD = ((CLOSE-LOW) - (HIGH-CLOSE)) * VOLUME / (HIGH-LOW)
    AD_SUM = CUMSUM(AD)
    AD_EMA1 = EMA(AD_SUM, N)
    AD_EMA2 = EMA(AD_SUM, 2*N)
    ADOSC = AD_EMA1 - AD_EMA2
    Result = (ADOSC - ADOSC.rolling(N).min()) / (ADOSC.rolling(N).max() - ADOSC.rolling(N).min())

    ADL（收集派发线）指标是成交量的加权累计求和，其中权重为 CLV
    指标。ADOSC 指标是 ADL（收集派发线）指标的短期移动平均与长期移动
    平均之差。如果 ADOSC 上穿 0，则产生买入信号；如果 ADOSC 下穿 0，则产生卖出信号。

    实现说明:
    - 计算AD值并累积
    - 对累积AD计算两个不同周期的EMA
    - 计算差值ADOSC
    - 对ADOSC进行滚动归一化
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha1 = 2.0 / (period + 1)
        self.alpha2 = 2.0 / (2 * period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Adosc因子"""
        high = market_data.high
        low = market_data.low
        close = market_data.close
        volume = market_data.volume

        if symbol not in self._states:
            self._states[symbol] = {
                'ad_sum': 0.0,
                'ad_ema1': None,
                'ad_ema2': None,
                'adosc_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 计算AD
        hl_diff = high - low
        if abs(hl_diff) < 1e-10:
            ad = 0.0
        else:
            ad = ((close - low) - (high - close)) * volume / hl_diff

        # 累积AD
        state['ad_sum'] += ad

        # 计算AD_EMA1
        if state['ad_ema1'] is None:
            state['ad_ema1'] = state['ad_sum']
        else:
            state['ad_ema1'] = self.alpha1 * state['ad_sum'] + (1 - self.alpha1) * state['ad_ema1']

        # 计算AD_EMA2
        if state['ad_ema2'] is None:
            state['ad_ema2'] = state['ad_sum']
            return None
        else:
            state['ad_ema2'] = self.alpha2 * state['ad_sum'] + (1 - self.alpha2) * state['ad_ema2']

        # 计算ADOSC
        adosc = state['ad_ema1'] - state['ad_ema2']
        state['adosc_queue'].append(adosc)

        if len(state['adosc_queue']) < self.period:
            return None

        # 归一化
        adosc_list = list(state['adosc_queue'])
        min_val = min(adosc_list)
        max_val = max(adosc_list)

        if abs(max_val - min_val) < 1e-10:
            return 0.5

        result = (adosc - min_val) / (max_val - min_val + 1e-10)
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
