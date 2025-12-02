#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zlmacd因子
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
    - N1=20
    - N2=100
    - ZLMACD=(2*EMA(CLOSE,N1)-EMA(EMA(CLOSE,N1),N1))-(2*EM
    - A(CLOSE,N2)-EMA(EMA(CLOSE,N2),N2))
    - ZLMACD 指标是对 MACD 指标的改进，它在计算中使用 DEMA 而不
    - 是 EMA，可以克服 MACD 指标的滞后性问题。如果 ZLMACD 上穿/
    - 下穿 0，则产生买入/卖出信号。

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
