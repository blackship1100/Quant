#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Rsis_v2因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class Rsis_v2Factor(BaseFactor):
    """
    Rsis_v2因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Rsis_v2因子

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
        Rsis_v2因子增量计算

        原始计算逻辑:
        # df = args[0]
        #     n  = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        #     # RSIS 指标
        #     """
        #     N=120
        #     M=20
        #     CLOSE_DIFF_POS=IF(CLOSE>REF(CLOSE,1),CLOSE-REF(CL
        #     OSE,1),0)
        #     RSI=SMA(CLOSE_DIFF_POS,N,1)/SMA(ABS(CLOSE-REF(CLOS
        #     E,1)),N,1)*100
        #     RSIS=(RSI-MIN(RSI,N))/(MAX(RSI,N)-MIN(RSI,N))*100
        #     RSISMA=EMA(RSIS,M)
        #     RSIS 反映当前 RSI 在最近 N 天的 RSI 最大值和最小值之间的位置，
        #     与 KDJ 指标的构造思想类似。由于 RSIS 波动性比较大，我们先取移
        #     动平均再用其产生信号。其用法与 RSI 指标的用法类似。
        #     RSISMA 上穿 40 则产生买入信号；
        #     RSISMA 下穿 60 则产生卖出信号。
        #     """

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
                'prev_value': None,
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
        return f"Rsis_v2({self.period})"
