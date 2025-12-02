#!/usr/bin/env python3
"""
TradeNum因子 - 交易笔数总和
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class TradeNumFactor(BaseFactor):
    """
    TradeNum因子 - 交易笔数总和

    原理：
    - 计算过去n期的交易笔数总和
    - 公式: SUM(trade_num, n)

    因子特征：
    - 衡量市场活跃度
    - 值越大，交易越频繁
    - 反映市场参与度
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        TradeNum增量计算

        维护trade_num窗口，求和
        """
        # 获取交易笔数
        trade_num = getattr(market_data, 'trade_num', 0)

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'trade_num_window': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 添加到窗口
        state['trade_num_window'].append(trade_num)

        # 需要足够数据
        if len(state['trade_num_window']) < self.period:
            return None

        # 计算总和
        result = sum(state['trade_num_window'])

        return float(result)
