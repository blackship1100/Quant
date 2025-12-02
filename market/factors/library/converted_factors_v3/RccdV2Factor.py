#!/usr/bin/env python3
"""
RccdV2因子 - 价格比率变化差异EWM版本

原始公式:
RC = close / close.shift(2*n)
ARC1 = sma(RC, n, 1)  # EWM with alpha=1/n
MA1 = ARC1.shift(1).rolling(n).mean()
MA2 = ARC1.shift(1).rolling(2*n).mean()
DIF = MA1 - MA2
factor = sma(DIF, n, 1)  # EWM with alpha=1/n

特征:
- 使用EWM代替简单移动平均
- 对价格比率进行平滑
- 捕捉趋势变化
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class RccdV2Factor(BaseFactor):
    """
    RccdV2因子 - 价格比率变化差异EWM版本

    计算逻辑:
    1. 计算RC = close / close_2n
    2. 计算ARC1 = EWM(RC, alpha=1/n)
    3. 计算MA1 = mean(ARC1.shift(1)_n)
    4. 计算MA2 = mean(ARC1.shift(1)_2n)
    5. DIF = MA1 - MA2
    6. factor = EWM(DIF, alpha=1/n)

    参数:
    - period: 基础滚动窗口周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 1.0 / period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算RccdV2因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=2 * self.period + 1),
                'arc1_ewm': None,
                'arc1_queue': deque(maxlen=self.period + 1),
                'dif_ewm': None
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

        # 计算ARC1的EWM
        if state['arc1_ewm'] is None:
            state['arc1_ewm'] = rc
        else:
            state['arc1_ewm'] = self.alpha * rc + (1.0 - self.alpha) * state['arc1_ewm']

        # 保存ARC1历史
        state['arc1_queue'].append(state['arc1_ewm'])

        # 需要足够的ARC1数据
        if len(state['arc1_queue']) < self.period + 1:
            return None

        # 获取shifted ARC1队列
        arc1_shifted = list(state['arc1_queue'])[:-1]

        # 计算MA1和MA2
        ma1 = sum(arc1_shifted[-self.period:]) / self.period
        ma2 = sum(arc1_shifted) / len(arc1_shifted)

        # 计算DIF
        dif = ma1 - ma2

        # 计算DIF的EWM
        if state['dif_ewm'] is None:
            state['dif_ewm'] = dif
        else:
            state['dif_ewm'] = self.alpha * dif + (1.0 - self.alpha) * state['dif_ewm']

        return state['dif_ewm']

    def __str__(self) -> str:
        return f"RccdV2({self.period})"
