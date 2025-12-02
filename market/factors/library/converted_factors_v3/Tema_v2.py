#!/usr/bin/env python3
"""
Tema_v2因子 - 三重指数移动平均
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class Tema_v2Factor(BaseFactor):
    """
    Tema_v2因子 - 三重指数移动平均指标

    原始公式:
    TEMA = 3*EMA - 3*EMA(EMA) + EMA(EMA(EMA))
    Result = 100 * (close - TEMA) / (TEMA + eps)

    TEMA（三重指数移动平均）通过多重平滑减少滞后，更快地响应价格变化

    实现说明:
    - 计算三层EMA
    - 使用TEMA公式计算最终平滑值
    - 返回价格与TEMA的百分比偏离
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = 2 * period  # 原始公式使用2*n
        self.alpha = 2.0 / (self.period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Tema_v2因子"""
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'ema1': None,      # EMA(close)
                'ema2': None,      # EMA(EMA(close))
                'ema3': None,      # EMA(EMA(EMA(close)))
            }
            return None

        state = self._states[symbol]

        # 第一层EMA
        if state['ema1'] is None:
            state['ema1'] = close
        else:
            state['ema1'] = self.alpha * close + (1 - self.alpha) * state['ema1']

        # 第二层EMA
        if state['ema2'] is None:
            state['ema2'] = state['ema1']
        else:
            state['ema2'] = self.alpha * state['ema1'] + (1 - self.alpha) * state['ema2']

        # 第三层EMA
        if state['ema3'] is None:
            state['ema3'] = state['ema2']
            return None
        else:
            state['ema3'] = self.alpha * state['ema2'] + (1 - self.alpha) * state['ema3']

        # 计算TEMA: 3*EMA1 - 3*EMA2 + EMA3
        tema = 3 * state['ema1'] - 3 * state['ema2'] + state['ema3']

        if abs(tema) < 1e-10:
            return 0.0

        result = 100 * (close - tema) / (tema + 1e-10)
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
