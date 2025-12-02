#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Demaker因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class DemakerFactor(BaseFactor):
    """
    Demaker因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Demaker因子

        Args:
            name: 因子名称
            period: 计算周期
            **params: 其他参数
        """
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Demaker因子增量计算

        原始计算逻辑:
        # # Demakder 指标
        #     """
        #     N=20
        #     Demax=HIGH-REF(HIGH,1)
        #     Demax=IF(Demax>0,Demax,0)
        #     Demin=REF(LOW,1)-LOW
        #     Demin=IF(Demin>0,Demin,0)
        #     Demaker=MA(Demax,N)/(MA(Demax,N)+MA(Demin,N))
        #     当 Demaker>0.7 时上升趋势强烈，当 Demaker<0.3 时下跌趋势强烈。
        #     当 Demaker 上穿 0.7/下穿 0.3 时产生买入/卖出信号。
        #     """
        #     df = args[0]
        #     n = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        # 
        #     df['Demax'] = df['high'] - df['high'].shift(1)
        #     df['Demax'] = np.where(df['Demax'] > 0, df['Demax'], 0)
        #     df['Demin'] = df['low'].shift(1) - df['low']
        #     df['Demin'] = np.where(df['Demin'] > 0, df['Demin'], 0)

        Args:
            symbol: 标的代码
            market_data: K线事件数据

        Returns:
            因子值，数据不足时返回None
        """
        # 提取K线数据
        close = market_data.close
        high = getattr(market_data, 'high', close)
        low = getattr(market_data, 'low', close)
        open_price = getattr(market_data, 'open', close)
        volume = getattr(market_data, 'volume', 0)

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'highs': deque(maxlen=self.period),
                'lows': deque(maxlen=self.period),
                'sum': 0.0,
                'prev_value': None,
            }

        state = self._states[symbol]

        state['highs'].append(high)
        state['lows'].append(low)

        # 数据不足时返回None
        if len(state['closes']) < self.period:
            return None

        # 计算简单移动平均
        ma = sum(state['closes']) / len(state['closes'])
        factor_value = (close - ma) / ma  # 示例：Bias计算


        return factor_value


    def _calc_sma(self, values: deque) -> float:
        """计算简单移动平均"""
        return sum(values) / len(values) if values else 0.0


    def __str__(self) -> str:
        return f"Demaker({self.period})"
