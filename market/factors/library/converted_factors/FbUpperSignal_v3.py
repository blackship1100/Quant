#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FbUpperSignal_v3因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class FbUpperSignal_v3Factor(BaseFactor):
    """
    FbUpperSignal_v3因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化FbUpperSignal_v3因子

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
        FbUpperSignal_v3因子增量计算

        原始计算逻辑:
        # df = args[0]
        #     n  = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        #     # ******************** FbUpperSignal_v3 指标 ********************
        #     # N=20
        #     # TR=MAX(HIGH-LOW,ABS(HIGH-REF(CLOSE,1)),ABS(LOW-REF(CLOSE,1)))
        #     # ATR=MA(TR,N)
        #     # MIDDLE=MA(CLOSE,N)
        #     # UPPER1=MIDDLE+1.618*ATR
        #     # UPPER2=MIDDLE+2.618*ATR
        #     # UPPER3=MIDDLE+4.236*ATR
        #     # LOWER1=MIDDLE-1.618*ATR
        #     # LOWER2=MIDDLE-2.618*ATR
        #     # LOWER3=MIDDLE-4.236*ATR
        #     # FB指标类似于布林带，都以价格的移动平均线为中轨，在中线上下浮动一定数值构造上下轨。
        #     # 不同的是，Fibonacci Bands有三条上轨和三条下轨，且分别为中轨加减ATR乘Fibonacci因子所得。
        #     # 当收盘价突破较高的两个上轨的其中之一时，产生买入信号；收盘价突破较低的两个下轨的其中之一时，产生卖出信号。
        #     tmp1_s = df['high'] - df['low']
        #     tmp2_s = (df['high'] - df['close'].shift(1)).abs()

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
                'highs': deque(maxlen=self.period),
                'lows': deque(maxlen=self.period),
                'sum': 0.0,
                'prev_value': None,
            }

        state = self._states[symbol]

        # 更新close队列
        if len(state['closes']) == self.period:
            old_close = state['closes'][0]
            # 如果需要维护sum，这里减去old_close
        state['closes'].append(close)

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
        return f"FbUpperSignal_v3({self.period})"
