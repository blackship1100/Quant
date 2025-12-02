#!/usr/bin/env python3
"""
Cci_v3因子 - 商品通道指数改进版
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class Cci_v3Factor(BaseFactor):
    """
    Cci_v3因子 - 最常用的T指标

    原始公式:
    oma = open.ewm(span=n, adjust=False).mean()
    hma = high.ewm(span=n, adjust=False).mean()
    lma = low.ewm(span=n, adjust=False).mean()
    cma = close.ewm(span=n, adjust=False).mean()
    tp = (oma + hma + lma + cma) / 4
    ma = tp.ewm(span=n, adjust=False).mean()
    md = abs(cma - ma).ewm(span=n, adjust=False).mean()
    CCI = (tp - ma) / (md + eps)

    实现说明:
    - 计算OHLC的EMA
    - 计算典型价格TP的EMA
    - 计算平均偏差MD
    - 返回标准化的CCI值
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Cci_v3因子"""
        open_price = market_data.open
        high = market_data.high
        low = market_data.low
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'oma': None,  # open的EMA
                'hma': None,  # high的EMA
                'lma': None,  # low的EMA
                'cma': None,  # close的EMA
                'ma': None,   # tp的EMA
                'md': None,   # mean deviation的EMA
            }
            return None

        state = self._states[symbol]

        # 更新OHLC的EMA
        if state['oma'] is None:
            state['oma'] = open_price
            state['hma'] = high
            state['lma'] = low
            state['cma'] = close
        else:
            state['oma'] = self.alpha * open_price + (1 - self.alpha) * state['oma']
            state['hma'] = self.alpha * high + (1 - self.alpha) * state['hma']
            state['lma'] = self.alpha * low + (1 - self.alpha) * state['lma']
            state['cma'] = self.alpha * close + (1 - self.alpha) * state['cma']

        # 计算典型价格
        tp = (state['oma'] + state['hma'] + state['lma'] + state['cma']) / 4

        # 更新tp的EMA
        if state['ma'] is None:
            state['ma'] = tp
            return None
        else:
            state['ma'] = self.alpha * tp + (1 - self.alpha) * state['ma']

        # 计算平均偏差的EMA
        deviation = abs(state['cma'] - state['ma'])
        if state['md'] is None:
            state['md'] = deviation
            return None
        else:
            state['md'] = self.alpha * deviation + (1 - self.alpha) * state['md']

        # 计算CCI
        if state['md'] < 1e-10:
            return 0.0

        result = (tp - state['ma']) / (state['md'] + 1e-10)
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
