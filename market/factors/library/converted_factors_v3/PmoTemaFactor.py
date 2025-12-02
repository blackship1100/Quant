#!/usr/bin/env python3
"""
PmoTema因子 - 基于TEMA均线的PMO

原始公式:
ema = close.ewm(n, adjust=False).mean()
ema_ema = ema.ewm(n, adjust=False).mean()
ema_ema_ema = ema_ema.ewm(n, adjust=False).mean()
TEMA = 3 * ema - 3 * ema_ema + ema_ema_ema

ROC = (TEMA - TEMA.shift(1)) / TEMA.shift(1) * 100
ROC_MA = ROC.rolling(n).mean()
ROC_MA10 = ROC_MA * 10
PMO = ROC_MA10.rolling(4*n).mean()
factor = PMO.rolling(2*n).mean()

特征:
- 使用TEMA均线代替收盘价
- TEMA三重平滑减少滞后
- PMO多重平滑捕捉动量
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class PmoTemaFactor(BaseFactor):
    """
    PmoTema因子 - 基于TEMA均线的PMO

    计算逻辑:
    1. 计算TEMA = 3*EMA - 3*EMA(EMA) + EMA(EMA(EMA))
    2. 计算ROC = (TEMA - TEMA_prev) / TEMA_prev * 100
    3. 计算ROC的n期均值
    4. ROC_MA10 = ROC_MA * 10
    5. 计算PMO = ROC_MA10的4n期均值
    6. factor = PMO的2n期均值

    参数:
    - period: 基础滚动窗口周期，默认10
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算PmoTema因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'ema': None,
                'ema_ema': None,
                'ema_ema_ema': None,
                'prev_tema': None,
                'roc_queue': deque(maxlen=self.period),
                'roc_ma10_queue': deque(maxlen=4 * self.period),
                'pmo_queue': deque(maxlen=2 * self.period)
            }

        state = self._states[symbol]

        # 计算三层EMA
        if state['ema'] is None:
            state['ema'] = close
            state['ema_ema'] = close
            state['ema_ema_ema'] = close
            return None
        else:
            state['ema'] = self.alpha * close + (1.0 - self.alpha) * state['ema']
            state['ema_ema'] = self.alpha * state['ema'] + (1.0 - self.alpha) * state['ema_ema']
            state['ema_ema_ema'] = self.alpha * state['ema_ema'] + (1.0 - self.alpha) * state['ema_ema_ema']

        # 计算TEMA
        tema = 3.0 * state['ema'] - 3.0 * state['ema_ema'] + state['ema_ema_ema']

        # 第一次计算TEMA
        if state['prev_tema'] is None:
            state['prev_tema'] = tema
            return None

        # 计算ROC
        roc = (tema - state['prev_tema']) / (state['prev_tema'] + self.eps) * 100.0
        state['roc_queue'].append(roc)
        state['prev_tema'] = tema

        # 需要足够的ROC数据
        if len(state['roc_queue']) < self.period:
            return None

        # 计算ROC_MA
        roc_ma = sum(state['roc_queue']) / len(state['roc_queue'])

        # 计算ROC_MA10
        roc_ma10 = roc_ma * 10.0
        state['roc_ma10_queue'].append(roc_ma10)

        # 需要足够的ROC_MA10数据
        if len(state['roc_ma10_queue']) < 4 * self.period:
            return None

        # 计算PMO
        pmo = sum(state['roc_ma10_queue']) / len(state['roc_ma10_queue'])
        state['pmo_queue'].append(pmo)

        # 需要足够的PMO数据
        if len(state['pmo_queue']) < 2 * self.period:
            return None

        # 计算因子值
        result = sum(state['pmo_queue']) / len(state['pmo_queue'])

        return result

    def __str__(self) -> str:
        return f"PmoTema({self.period})"
