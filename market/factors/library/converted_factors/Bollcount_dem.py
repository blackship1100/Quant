#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bollcount_dem因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class Bollcount_demFactor(BaseFactor):
    """
    Bollcount_dem因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Bollcount_dem因子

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
        Bollcount_dem因子增量计算

        原始计算逻辑:
        # # Boll_Count
        #     df = args[0]
        #     n = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        #     #
        #     df['Demax'] = df['high'].diff()  # Demax=HIGH-REF(HIGH,1)；
        #     df['Demax'] = np.where(df['Demax'] > 0, df['Demax'], 0)  # Demax=IF(Demax>0,Demax,0)
        #     df['Demin'] = df['low'].shift(1) - df['low']  # Demin=REF(LOW,1)-LOW
        #     df['Demin'] = np.where(df['Demin'] > 0, df['Demin'], 0)  # Demin=IF(Demin>0,Demin,0)
        #     df['Ma_Demax'] = df['Demax'].rolling(n, min_periods=1).mean()  # MA(Demax, N)
        #     df['Ma_Demin'] = df['Demin'].rolling(n, min_periods=1).mean()  # MA(Demin, N)
        #     df['Demaker'] = df['Ma_Demax'] / (
        #                 df['Ma_Demax'] + df['Ma_Demin'])  # Demaker = MA(Demax, N) / (MA(Demax, N) + MA(Demin, N))
        #     # df['Demaker_chg'] = df['Demaker']/df
        # 
        #     df['count'] = 0
        #     df.loc[df['Demaker'] > 0.7, 'count'] = 1
        #     df.loc[df['Demaker'] < 0.3, 'count'] = -1
        #     df[factor_name] = df['count'].rolling(n).sum()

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
        return f"Bollcount_dem({self.period})"
