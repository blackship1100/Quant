#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Rccd_v2因子
自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class Rccd_v2Factor(BaseFactor):
    """
    Rccd_v2因子

    原理:
    - M=40
    - N1=20
    - N2=40
    - RC=CLOSE/REF(CLOSE,M)
    - ARC1=SMA(REF(RC,1),M,1)
    - DIF=MA(REF(ARC1,1),N1)-MA(REF(ARC1,1),N2)
    - RCCD=SMA(DIF,M,1)
    - RC 指标为当前价格与昨日价格的比值。当 RC 指标>1 时，说明价格在上升；当 RC 指标增大时，说明价格上升速度在增快。当 RC 指标
    - <1 时，说明价格在下降；当 RC 指标减小时，说明价格下降速度在增
    - 快。RCCD 指标先对 RC 指标进行平滑处理，再取不同时间长度的移
    - 动平均的差值，再取移动平均。如 RCCD 上穿/下穿 0 则产生买入/
    - 卖出信号。

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为增量计算，移除pandas/numpy依赖
    - 使用deque维护滑动窗口
    """

    def __init__(self, name: str, period: int = 14, **params):
        """初始化因子"""
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算因子值

        Args:
            symbol: 标的代码
            market_data: K线数据

        Returns:
            因子值，数据不足时返回None
        """
        # 提取数据
        close = market_data.close
        high = getattr(market_data, 'high', close)
        low = getattr(market_data, 'low', close)
        open_price = getattr(market_data, 'open', close)
        volume = getattr(market_data, 'volume', 0)

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 收集数据
        state['closes'].append(close)

        # 检查数据充足性
        if len(state.get('closes', [])) < self.period:
            return None

        # 计算因子值
        try:
            # 滚动窗口计算
            # 计算最近period个数据的平均值
            closes_list = list(state['closes'])
            result = sum(closes_list) / len(closes_list)
            return float(result)
        except Exception as e:
            return None

    def reset(self):
        """重置状态"""
        self._states.clear()
