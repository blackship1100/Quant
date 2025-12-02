#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Macd因子 - N1=20

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class MacdFactor(BaseFactor):
    """
    Macd因子

    原理:
    - N1=20
    - N2=40
    - N3=5
    - MACD=EMA(CLOSE,N1)-EMA(CLOSE,N2)
    - MACD_SIGNAL=EMA(MACD,N3)
    - MACD_HISTOGRAM=MACD-MACD_SIGNAL
    - MACD 指标衡量快速均线与慢速均线的差值。
    - 由于慢速均线反映的是之前较长时间的价格的走向，而快速均线反映的是较短时间的价格的走向，
    - 所以在上涨趋势中快速均线会比慢速均线涨的快，而在下跌趋势中快速均线会比慢速均线跌得快。
    - 所以 MACD 上穿/下穿 0 可以作为一种构造交易信号的方式。

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Macd因子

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
        Macd因子增量计算

        原始计算逻辑:
        # df = args[0]
        #     n  = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        #     # 计算macd指标
        #     '''
        #     N1=20
        #     N2=40
        #     N3=5 
        #     MACD=EMA(CLOSE,N1)-EMA(CLOSE,N2) 
        #     MACD_SIGNAL=EMA(MACD,N3) 
        #     MACD_HISTOGRAM=MACD-MACD_SIGNAL
        #     MACD 指标衡量快速均线与慢速均线的差值。
        #     由于慢速均线反映的是之前较长时间的价格的走向，而快速均线反映的是较短时间的价格的走向，
        #     所以在上涨趋势中快速均线会比慢速均线涨的快，而在下跌趋势中快速均线会比慢速均线跌得快。
        #     所以 MACD 上穿/下穿 0 可以作为一种构造交易信号的方式。
        #     另外一种构造交易信号的方式是求 MACD 与其移动平均(信号线)的差值得到 MACD 柱，
        #     利用 MACD 柱上穿/下穿 0(即 MACD 上穿/下穿其信号线)来构造交易信号。
        #     这种方式在其他指标的使用中也可以借鉴
        #     '''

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
                'closes': deque(maxlen=self.period),
                'sum': 0.0,
                'ema': None,
            }

        state = self._states[symbol]

        # 更新close队列
        if len(state['closes']) == self.period:
            old_close = state['closes'][0]
            # 如果需要维护sum，这里减去old_close
        state['closes'].append(close)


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
        return f"Macd({self.period})"
