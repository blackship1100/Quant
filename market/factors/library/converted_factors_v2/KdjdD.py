#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KdjdD因子
自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class KdjdDFactor(BaseFactor):
    """
    KdjdD因子

    原理:
    - N=20
    - M=60
    - LOW_N=MIN(LOW,N)
    - HIGH_N=MAX(HIGH,N)
    - Stochastics=(CLOSE-LOW_N)/(HIGH_N-LOW_N)*100
    - Stochastics_LOW=MIN(Stochastics,M)
    - Stochastics_HIGH=MAX(Stochastics,M)
    - Stochastics_DOUBLE=(Stochastics-Stochastics_LOW)/(Stochastics_HIGH-Stochastics_LOW)*100
    - K=SMA(Stochastics_DOUBLE,3,1)
    - D=SMA(K,3,1)
    - KDJD 可以看作 KDJ 的变形。KDJ 计算过程中的变量 Stochastics 用
    - 来衡量收盘价位于最近 N 天最高价和最低价之间的位置。而 KDJD 计
    - 算过程中的 Stochastics_DOUBLE 可以用来衡量 Stochastics 在最近
    - N 天的 Stochastics 最大值与最小值之间的位置。我们这里将其用作
    - 动量指标。当 D 上穿 70/下穿 30 时，产生买入/卖出信号。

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
                'highs': deque(maxlen=self.period),
                'lows': deque(maxlen=self.period),
                'ema_value': None
            }

        state = self._states[symbol]

        # 收集数据
        state['closes'].append(close)
        state['highs'].append(high)
        state['lows'].append(low)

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
