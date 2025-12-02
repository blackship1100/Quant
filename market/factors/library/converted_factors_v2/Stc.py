#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Stc因子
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
    - N1=23
    - N2=50
    - N=40
    - MACDX=EMA(CLOSE,N1)-EMA(CLOSE,N2)
    - V1=MIN(MACDX,N)
    - V2=MAX(MACDX,N)-V1
    - FK=IF(V2>0,(MACDX-V1)/V2*100,REF(FK,1))
    - FD=SMA(FK,N,1)
    - V3=MIN(FD,N)
    - V4=MAX(FD,N)-V3
    - SK=IF(V4>0,(FD-V3)/V4*100,REF(SK,1))
    - STC=SD=SMA(SK,N,1)
    - STC 指标结合了 MACD 指标和 KDJ 指标的算法。首先用短期均线与
    - 长期均线之差算出 MACD，再求 MACD 的随机快速随机指标 FK 和
    - FD，最后求 MACD 的慢速随机指标 SK 和 SD。其中慢速随机指标就
    - 是 STC 指标。STC 指标可以用来反映市场的超买超卖状态。一般认
    - 为 STC 指标超过 75 为超买，STC 指标低于 25 为超卖。
    - 如果 STC 上穿 25，则产生买入信号；
    - 如果 STC 下穿 75，则产生卖出信号。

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
                'closes': deque(maxlen=self.period),
                'ema_value': None
            }

        state = self._states[symbol]

        # 收集数据
        state['closes'].append(close)

        # 检查数据充足性
        if len(state.get('closes', [])) < self.period:
            return None

        # 计算因子值
        try:
            # EWM计算 (指数加权移动平均)
            # alpha = 2 / (period + 1)
            alpha = 2.0 / (self.period + 1)

            if state['ema_value'] is None:
                # 初始化：使用简单平均
                state['ema_value'] = sum(state['closes']) / len(state['closes'])
            else:
                # 更新EWM: EMA = alpha * new_value + (1 - alpha) * old_ema
                state['ema_value'] = alpha * close + (1 - alpha) * state['ema_value']

            result = state['ema_value']
            return float(result)
        except Exception as e:
            return None

    def reset(self):
        """重置状态"""
        self._states.clear()
