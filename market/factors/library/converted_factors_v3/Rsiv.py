#!/usr/bin/env python3
"""
Rsiv因子 - RSI成交量版本
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class RsivFactor(BaseFactor):
    """
    Rsiv因子 - 成交量动量指标

    原理:
    VOLUP = IF(CLOSE>REF(CLOSE,1), VOLUME, 0)
    VOLDOWN = IF(CLOSE<REF(CLOSE,1), VOLUME, 0)
    SUMUP = SUM(VOLUP, N)
    SUMDOWN = SUM(VOLDOWN, N)
    RSIV = 100*SUMUP/(SUMUP+SUMDOWN)

    特点:
    - 用成交量代替价格变化
    - 反映资金流向的强弱
    - 上穿60买入，下穿40卖出
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算

        算法:
        1. 判断价格涨跌
        2. 上涨时volup=volume，下跌时voldown=volume
        3. 滚动求和
        4. rsiv = sum_volup / (sum_volup + sum_voldown)
        """
        current_price = market_data.close
        current_volume = market_data.volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'last_close': current_price,
                'volups': deque(maxlen=self.period),
                'voldowns': deque(maxlen=self.period),
                'sum_volup': 0.0,
                'sum_voldown': 0.0,
            }
            return None

        state = self._states[symbol]

        # 判断涨跌
        if current_price > state['last_close']:
            volup = current_volume
            voldown = 0.0
        elif current_price < state['last_close']:
            volup = 0.0
            voldown = current_volume
        else:
            volup = 0.0
            voldown = 0.0

        state['last_close'] = current_price

        # 更新滚动窗口
        if len(state['volups']) == self.period:
            state['sum_volup'] -= state['volups'][0]
            state['sum_voldown'] -= state['voldowns'][0]

        state['volups'].append(volup)
        state['voldowns'].append(voldown)
        state['sum_volup'] += volup
        state['sum_voldown'] += voldown

        # 需要足够数据
        if len(state['volups']) < self.period:
            return None

        # 计算RSIV
        denominator = state['sum_volup'] + state['sum_voldown']
        if denominator == 0:
            return 0.5

        rsiv = state['sum_volup'] / denominator

        return float(rsiv)

    def reset(self):
        """重置状态"""
        self._states.clear()
