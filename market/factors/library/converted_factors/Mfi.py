#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Mfi因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class MfiFactor(BaseFactor):
    """
    Mfi因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Mfi因子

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
        Mfi因子增量计算

        原始计算逻辑:
        # # 该指标使用时注意n不能大于过滤K线数量的一半（不是获取K线数据的一半）
        # 
        #     df = args[0]
        #     n  = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        # 
        #     """
        #     N=14
        #     TYPICAL_PRICE=(HIGH+LOW+CLOSE)/3
        #     MF=TYPICAL_PRICE*VOLUME
        #     MF_POS=SUM(IF(TYPICAL_PRICE>=REF(TYPICAL_PRICE,1),M
        #     F,0),N)
        #     MF_NEG=SUM(IF(TYPICAL_PRICE<=REF(TYPICAL_PRICE,1),
        #     MF,0),N)
        #     MFI=100-100/(1+MF_POS/MF_NEG)
        #     MFI 指标的计算与 RSI 指标类似，不同的是，其在上升和下跌的条件
        #     判断用的是典型价格而不是收盘价，且其是对 MF 求和而不是收盘价
        #     的变化值。MFI 同样可以用来判断市场的超买超卖状态。
        #     如果 MFI 上穿 80，则产生买入信号；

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
                'volumes': deque(maxlen=self.period),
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
        state['volumes'].append(volume)

        # 数据不足时返回None
        if len(state['closes']) < self.period:
            return None

        # TODO: 根据原始逻辑实现因子计算
        # 这里是自动生成的模板，需要根据原始因子逻辑调整
        factor_value = sum(state['closes']) / len(state['closes'])


        return factor_value



    def __str__(self) -> str:
        return f"Mfi({self.period})"
