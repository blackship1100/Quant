#!/usr/bin/env python3
"""
MagicCci因子 - 神奇CCI

原始实现逻辑：
使用EMA代替WMA，更平滑
oma = EMA(OPEN, n)
hma = EMA(HIGH, n)
lma = EMA(LOW, n)
cma = EMA(CLOSE, n)
tp = (oma + hma + lma + cma) / 4
ma = EMA(tp, n)
md = EMA(abs(tp - ma), n)
MagicCci = (tp - ma) / md
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class MagicCciFactor(BaseFactor):
    """
    MagicCci因子 - 基于EMA的CCI变种

    原理：
    使用EMA代替SMA或WMA
    OMA = EMA(OPEN, N)
    HMA = EMA(HIGH, N)
    LMA = EMA(LOW, N)
    CMA = EMA(CLOSE, N)
    TP = (OMA + HMA + LMA + CMA) / 4
    MA = EMA(TP, N)
    MD = EMA(abs(TP - MA), N)
    MagicCci = (TP - MA) / MD

    因子特征：
    - 更平滑的CCI版本
    - 对趋势的跟踪更稳定
    - 减少虚假信号
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """MagicCci增量计算"""
        if symbol not in self._states:
            self._states[symbol] = {
                'oma': None,
                'hma': None,
                'lma': None,
                'cma': None,
                'tp_ema': None,
                'md_ema': None,
                'count': 0,
            }
            return None

        state = self._states[symbol]

        # 更新各价格的EMA
        if state['oma'] is None:
            state['oma'] = market_data.open
        else:
            state['oma'] = self.alpha * market_data.open + (1 - self.alpha) * state['oma']

        if state['hma'] is None:
            state['hma'] = market_data.high
        else:
            state['hma'] = self.alpha * market_data.high + (1 - self.alpha) * state['hma']

        if state['lma'] is None:
            state['lma'] = market_data.low
        else:
            state['lma'] = self.alpha * market_data.low + (1 - self.alpha) * state['lma']

        if state['cma'] is None:
            state['cma'] = market_data.close
        else:
            state['cma'] = self.alpha * market_data.close + (1 - self.alpha) * state['cma']

        state['count'] += 1

        if state['count'] < self.period:
            return None

        # 计算TP
        tp = (state['oma'] + state['hma'] + state['lma'] + state['cma']) / 4.0

        # 更新TP的EMA
        if state['tp_ema'] is None:
            state['tp_ema'] = tp
        else:
            state['tp_ema'] = self.alpha * tp + (1 - self.alpha) * state['tp_ema']

        # 计算abs_diff
        abs_diff = abs(tp - state['tp_ema'])

        # 更新MD的EMA
        if state['md_ema'] is None:
            state['md_ema'] = abs_diff
        else:
            state['md_ema'] = self.alpha * abs_diff + (1 - self.alpha) * state['md_ema']

        if state['count'] < self.period * 2:
            return None

        if abs(state['md_ema']) < 1e-8:
            return 0.0

        result = (tp - state['tp_ema']) / state['md_ema']

        return float(result)

    def reset(self):
        self._states.clear()
