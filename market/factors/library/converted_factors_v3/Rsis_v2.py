#!/usr/bin/env python3
"""
Rsis_v2因子 - RSI类因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Rsis_v2Factor(BaseFactor):
    """
    Rsis_v2因子 - 动量类因子

    原理:
    N=120
        M=20
        CLOSE_DIFF_POS=IF(CLOSE>REF(CLOSE,1),CLOSE-REF(CL
        OSE,1),0)
        RSI=SMA(CLOSE_DIFF_POS,N,1)/SMA(ABS(CLOSE-REF(CLOS
        E,1)),N,1)*100
        RSIS=(RSI-MIN(RSI,N))/(MAX(RSI,N)-MIN(RSI,N))*100
        RSISMA=EMA(RSIS,M)
        RSIS 反映当前 RSI 在最近 N 天的 RSI 最大值和最小值之间的位置，
        与 KDJ 指标的构造思想类似。由于 RSIS 波动性比较大，我们先取移
        动平均再用其产生信号。其用法与 RSI 指标的用法类似。
        RSISMA 上穿 40 则产生买入信号；
        RSISMA 下穿 60 则产生卖出信号。

    实现说明:
    - 类型: RSI类因子
    - 计算方式: 分离上涨/下跌，分别计算EMA
    - ⚠️  需要验证: 请对照原始公式检查计算逻辑是否正确
    """

    def __init__(self, name: str, period: int = 120, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (self.period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算

        ⚠️  警告: 此代码为自动生成的模板，需要人工验证！
        """
        current_price = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'last_close': current_price,
                'avg_up': None,
                'avg_down': None,
                'count': 0
            }
            return None

        state = self._states[symbol]

        # 计算价格变化
        diff = current_price - state['last_close']
        state['last_close'] = current_price

        # 分离上涨和下跌
        up = max(diff, 0.0)
        down = max(-diff, 0.0)

        # 更新EMA
        if state['avg_up'] is None:
            state['avg_up'] = up
            state['avg_down'] = down
            state['count'] = 1
            return None
        else:
            state['avg_up'] = self.alpha * up + (1 - self.alpha) * state['avg_up']
            state['avg_down'] = self.alpha * down + (1 - self.alpha) * state['avg_down']
            state['count'] += 1

        if state['count'] < self.period:
            return None

        # TODO: 根据原始公式调整计算逻辑
        denominator = state['avg_up'] + state['avg_down']
        if denominator == 0:
            return 0.5

        result = state['avg_up'] / denominator
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
