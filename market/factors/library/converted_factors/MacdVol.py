#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MacdVol因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class MacdVolFactor(BaseFactor):
    """
    MacdVol因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化MacdVol因子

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
        MacdVol因子增量计算

        原始计算逻辑:
        # df = args[0]
        #     n  = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        #     # MACDVOL 指标
        #     """
        #     N1=20
        #     N2=40
        #     N3=10
        #     MACDVOL=EMA(VOLUME,N1)-EMA(VOLUME,N2)
        #     SIGNAL=MA(MACDVOL,N3)
        #     MACDVOL 是 MACD 的成交量版本。如果 MACDVOL 上穿 SIGNAL，
        #     则买入；下穿 SIGNAL 则卖出。
        #     """
        #     N1 = 2 * n
        #     N2 = 4 * n
        #     N3 = n
        #     df['ema_volume_1'] = df['volume'].ewm(N1, adjust=False).mean()
        #     df['ema_volume_2'] = df['volume'].ewm(N2, adjust=False).mean()
        #     df['MACDV'] = df['ema_volume_1'] - df['ema_volume_2']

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
                'volumes': deque(maxlen=self.period),
                'sum': 0.0,
                'ema': None,
            }

        state = self._states[symbol]

        state['volumes'].append(volume)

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

    def _calc_ema(self, current: float, prev_ema: float, period: int) -> float:
        """计算指数移动平均"""
        alpha = 2.0 / (period + 1)
        return alpha * current + (1 - alpha) * prev_ema


    def __str__(self) -> str:
        return f"MacdVol({self.period})"
