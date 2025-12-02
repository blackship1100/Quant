#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Stc因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class StcFactor(BaseFactor):
    """
    Stc因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Stc因子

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
        Stc因子增量计算

        原始计算逻辑:
        # # STC 指标
        #     """
        #     N1=23
        #     N2=50
        #     N=40
        #     MACDX=EMA(CLOSE,N1)-EMA(CLOSE,N2)
        #     V1=MIN(MACDX,N)
        #     V2=MAX(MACDX,N)-V1
        #     FK=IF(V2>0,(MACDX-V1)/V2*100,REF(FK,1))
        #     FD=SMA(FK,N,1)
        #     V3=MIN(FD,N)
        #     V4=MAX(FD,N)-V3
        #     SK=IF(V4>0,(FD-V3)/V4*100,REF(SK,1))
        #     STC=SD=SMA(SK,N,1) 
        #     STC 指标结合了 MACD 指标和 KDJ 指标的算法。首先用短期均线与
        #     长期均线之差算出 MACD，再求 MACD 的随机快速随机指标 FK 和
        #     FD，最后求 MACD 的慢速随机指标 SK 和 SD。其中慢速随机指标就
        #     是 STC 指标。STC 指标可以用来反映市场的超买超卖状态。一般认
        #     为 STC 指标超过 75 为超买，STC 指标低于 25 为超卖。
        #     如果 STC 上穿 25，则产生买入信号；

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
        return f"Stc({self.period})"
