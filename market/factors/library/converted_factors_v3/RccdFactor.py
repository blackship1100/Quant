#!/usr/bin/env python3
"""
Rccd因子 - 价格比率变化差异

原始公式:
RC = close / close.shift(2*n)
ARC1 = RC.rolling(2*n).mean()
MA1 = ARC1.shift(1).rolling(n).mean()
MA2 = ARC1.shift(1).rolling(2*n).mean()
DIF = MA1 - MA2
factor = DIF.rolling(2*n).mean()

特征:
- 价格比率的多重平滑
- 双均线差异的平滑
- 捕捉长期趋势变化
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class RccdFactor(BaseFactor):
    """
    Rccd因子 - 价格比率变化差异

    计算逻辑:
    1. 计算RC = close / close_2n
    2. 计算ARC1 = mean(RC_2n)
    3. 计算MA1 = mean(ARC1.shift(1)_n)
    4. 计算MA2 = mean(ARC1.shift(1)_2n)
    5. DIF = MA1 - MA2
    6. factor = mean(DIF_2n)

    参数:
    - period: 基础滚动窗口周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Rccd因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=2 * self.period + 1),
                'rc_queue': deque(maxlen=2 * self.period),
                'arc1_queue': deque(maxlen=self.period + 1),  # 需要shift(1)
                'dif_queue': deque(maxlen=2 * self.period)
            }

        state = self._states[symbol]

        # 更新close队列
        state['close_queue'].append(close)

        # 需要足够的数据计算RC
        if len(state['close_queue']) < 2 * self.period + 1:
            return None

        # 计算RC
        close_2n = state['close_queue'][0]
        rc = close / (close_2n + self.eps)
        state['rc_queue'].append(rc)

        # 需要足够的RC数据
        if len(state['rc_queue']) < 2 * self.period:
            return None

        # 计算ARC1
        arc1 = sum(state['rc_queue']) / len(state['rc_queue'])
        state['arc1_queue'].append(arc1)

        # 需要足够的ARC1数据（需要shift(1)后计算均值）
        if len(state['arc1_queue']) < self.period + 1:
            return None

        # 获取shifted ARC1队列（去掉最后一个）
        arc1_shifted = list(state['arc1_queue'])[:-1]

        # 计算MA1和MA2
        ma1 = sum(arc1_shifted[-self.period:]) / self.period
        ma2 = sum(arc1_shifted) / len(arc1_shifted)

        # 计算DIF
        dif = ma1 - ma2
        state['dif_queue'].append(dif)

        # 需要足够的DIF数据
        if len(state['dif_queue']) < 2 * self.period:
            return None

        # 计算因子值
        result = sum(state['dif_queue']) / len(state['dif_queue'])

        return result

    def __str__(self) -> str:
        return f"Rccd({self.period})"
