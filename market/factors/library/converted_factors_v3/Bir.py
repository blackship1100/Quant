#!/usr/bin/env python3
"""
Bir因子 - 突破指标
基于价格突破的动量指标
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class BirFactor(BaseFactor):
    """Bir因子"""

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.short_period = max(period // 3, 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算Bir因子

        公式:
        P = (OPEN + HIGH + LOW + CLOSE) / 4
        P_MAX = MAX(P, N)
        P_MIN = MIN(P, N)
        SHORT_PERIOD = N//3
        UP = IF(P > REF(P_MAX, SHORT_PERIOD), P, REF(P_MAX, SHORT_PERIOD))
        UP_CHG = (UP - REF(P_MAX, SHORT_PERIOD)) / REF(P_MAX, SHORT_PERIOD)
        DOWN = IF(P < REF(P_MIN, SHORT_PERIOD), P, REF(P_MIN, SHORT_PERIOD))
        DOWN_CHG = (DOWN - REF(P_MIN, SHORT_PERIOD)) / REF(P_MIN, SHORT_PERIOD)
        BIR = MA(UP_CHG + DOWN_CHG, SHORT_PERIOD)
        """
        if symbol not in self._states:
            self._states[symbol] = {
                'p_queue': deque(maxlen=self.period),
                'p_max_queue': deque(maxlen=self.short_period),
                'p_min_queue': deque(maxlen=self.short_period),
                'chg_queue': deque(maxlen=self.short_period)
            }

        state = self._states[symbol]

        # 计算平均价格
        p = (market_data.open + market_data.high + market_data.low + market_data.close) / 4.0
        state['p_queue'].append(p)

        if len(state['p_queue']) < self.period:
            return None

        # 计算P的最大和最小值
        p_max = max(state['p_queue'])
        p_min = min(state['p_queue'])

        state['p_max_queue'].append(p_max)
        state['p_min_queue'].append(p_min)

        if len(state['p_max_queue']) < self.short_period:
            return None

        # 获取SHORT_PERIOD前的p_max和p_min
        prev_p_max = state['p_max_queue'][0]
        prev_p_min = state['p_min_queue'][0]

        # 计算UP和DOWN
        up = p if p > prev_p_max else prev_p_max
        down = p if p < prev_p_min else prev_p_min

        # 计算变化率
        up_chg = (up - prev_p_max) / prev_p_max if prev_p_max > 1e-9 else 0.0
        down_chg = (down - prev_p_min) / prev_p_min if prev_p_min > 1e-9 else 0.0

        # 累加变化率
        chg = up_chg + down_chg
        state['chg_queue'].append(chg)

        if len(state['chg_queue']) < self.short_period:
            return None

        # 计算平均值
        return sum(state['chg_queue']) / len(state['chg_queue'])

    def reset(self):
        """重置状态"""
        self._states.clear()
