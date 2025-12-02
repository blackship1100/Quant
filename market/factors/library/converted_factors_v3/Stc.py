#!/usr/bin/env python3
"""
Stc因子 - 简单均线类因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class StcFactor(BaseFactor):
    """
    Stc因子

    原理:
    N1=23
        N2=50
        N=40
        MACDX=EMA(CLOSE,N1)-EMA(CLOSE,N2)
        V1=MIN(MACDX,N)
        V2=MAX(MACDX,N)-V1
        FK=IF(V2>0,(MACDX-V1)/V2*100,REF(FK,1))
        FD=SMA(FK,N,1)
        V3=MIN(FD,N)
        V4=MAX(FD,N)-V3
        SK=IF(V4>0,(FD-V3)/V4*100,REF(SK,1))
        STC=SD=SMA(SK,N,1) 
        STC 指标结合了 MACD 指标和 KDJ 指标的算法。首先用短期均线与
        长期均线之差算出 MACD，再求 MACD 的随机快速随机指标 FK 和
        FD，最后求 MACD 的慢速随机指标 SK 和 SD。其中慢速随机指标就
        是 STC 指标。STC 指标可以用来反映市场的超买超卖状态。一般认
        为 STC 指标超过 75 为超买，STC 指标低于 25 为超卖。
        如果 STC 上穿 25，则产生买入信号；
        如果 STC 下穿 75，则产生卖出信号。

    实现说明:
    - 类型: 简单均线类因子
    - 计算方式: 基于滚动窗口的统计
    - ⚠️  需要验证: 请对照原始公式检查计算逻辑
    """

    def __init__(self, name: str, period: int = 40, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算

        ⚠️  警告: 此代码为自动生成的模板，需要人工验证！
        """
        current_close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=self.period),
            }
            return None

        state = self._states[symbol]
        state['closes'].append(current_close)

        if len(state['closes']) < self.period:
            return None

        # TODO: 根据原始公式调整计算逻辑
        ma = sum(state['closes']) / len(state['closes'])

        if abs(ma) < 1e-8:
            return 0.0

        result = current_close / ma - 1.0
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
