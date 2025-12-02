#!/usr/bin/env python3
"""
ZhangDieFuAllHour因子 - 多周期平均涨跌幅
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class ZhangDieFuAllHourFactor(BaseFactor):
    """
    ZhangDieFuAllHour因子 - 多周期平均涨跌幅

    原始公式:
    zhangdiefu_hour_list = [2, 3, 5]
    for m in zhangdiefu_hour_list:
        涨跌幅_bh_m = close.pct_change(m)
    涨跌幅_all_hour = sum(涨跌幅_bh_m) / len(zhangdiefu_hour_list)
    
    计算2, 3, 5周期的平均涨跌幅

    实现说明:
    - 使用deque保存历史收盘价（最多6个）
    - 计算2, 3, 5周期的涨跌幅并求平均
    """

    def __init__(self, name: str, period: int = 5, **params):
        super().__init__(name, period=period, **params)
        self.periods = [2, 3, 5]
        self.max_period = 5
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算ZhangDieFuAllHour因子"""
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=self.max_period + 1)
            }

        state = self._states[symbol]
        state['closes'].append(close)

        if len(state['closes']) < self.max_period + 1:
            return None

        # 计算2, 3, 5周期的涨跌幅
        total_pct = 0.0
        closes_list = list(state['closes'])
        
        for m in self.periods:
            old_close = closes_list[-(m+1)]
            if abs(old_close) > 1e-10:
                pct = (close - old_close) / old_close
                total_pct += pct

        result = total_pct / len(self.periods)
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
