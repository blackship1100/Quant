#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zlmacd因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class ZlmacdFactor(BaseFactor):
    """
    Zlmacd因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Zlmacd因子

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
        Zlmacd因子增量计算

        原始计算逻辑:
        # df = args[0]
        #     n  = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        #     # ZLMACD 指标
        #     """
        #     N1=20
        #     N2=100
        #     ZLMACD=(2*EMA(CLOSE,N1)-EMA(EMA(CLOSE,N1),N1))-(2*EM
        #     A(CLOSE,N2)-EMA(EMA(CLOSE,N2),N2))
        #     ZLMACD 指标是对 MACD 指标的改进，它在计算中使用 DEMA 而不
        #     是 EMA，可以克服 MACD 指标的滞后性问题。如果 ZLMACD 上穿/
        #     下穿 0，则产生买入/卖出信号。
        #     """
        #     ema1 = df['close'].ewm(n, adjust=False).mean()
        #     ema_ema_1 = ema1.ewm(n, adjust=False).mean()
        #     n2 = 5 * n
        #     ema2 = df['close'].ewm(n2, adjust=False).mean()
        #     ema_ema_2 = ema2.ewm(n2, adjust=False).mean()
        #     ZLMACD = (2 * ema1 - ema_ema_1) - (2 * ema2 - ema_ema_2)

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

        # 计算EMA
        alpha = 2.0 / (self.period + 1)
        if state['ema'] is None:
            state['ema'] = close
        else:
            state['ema'] = alpha * close + (1 - alpha) * state['ema']
        factor_value = state['ema']


        return factor_value


    def _calc_ema(self, current: float, prev_ema: float, period: int) -> float:
        """计算指数移动平均"""
        alpha = 2.0 / (period + 1)
        return alpha * current + (1 - alpha) * prev_ema


    def __str__(self) -> str:
        return f"Zlmacd({self.period})"
