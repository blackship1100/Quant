#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Er因子 - N=20

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class ErFactor(BaseFactor):
    """
    Er因子

    原理:
    - N=20
    - BullPower=HIGH-EMA(CLOSE,N)
    - BearPower=LOW-EMA(CLOSE,N)
    - ER 为动量指标, 用来衡量市场的多空力量对比。
    - 在多头市场，人们会更贪婪地在接近高价的地方买入，BullPower 越高则当前多头力量越强;
    - 在空头市场，人们可能因为恐惧而在接近低价的地方卖出, BearPower 越低则当前空头力量越强。
    - 当两者都大于 0 时，反映当前多头力量占据主导地位;
    - 两者都小于 0 则反映空头力量占据主导地位。
    - 如果 BearPower 上穿 0，则产生买入信号;
    - 如果 BullPower 下穿 0，则产生卖出信号。

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Er因子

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
        Er因子增量计算

        原始计算逻辑:
        # # Er 指标
        #     df = args[0]
        #     n  = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        # 
        #     '''
        #     N=20 
        #     BullPower=HIGH-EMA(CLOSE,N) 
        #     BearPower=LOW-EMA(CLOSE,N)
        #     ER 为动量指标, 用来衡量市场的多空力量对比。
        #     在多头市场，人们会更贪婪地在接近高价的地方买入，BullPower 越高则当前多头力量越强;
        #     在空头市场，人们可能因为恐惧而在接近低价的地方卖出, BearPower 越低则当前空头力量越强。
        #     当两者都大于 0 时，反映当前多头力量占据主导地位;
        #     两者都小于 0 则反映空头力量占据主导地位。 
        #     如果 BearPower 上穿 0，则产生买入信号; 
        #     如果 BullPower 下穿 0，则产生卖出信号。
        #     '''
        # 
        #     a = 2 / (n + 1)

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
                'ema': None,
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
        return f"Er({self.period})"
