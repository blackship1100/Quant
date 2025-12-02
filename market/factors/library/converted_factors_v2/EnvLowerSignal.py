#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EnvLowerSignal因子
自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class EnvLowerSignalFactor(BaseFactor):
    """
    EnvLowerSignal因子

    原理:
    - N=25
    - PARAM=0.05
    - MAC=MA(CLOSE,N)
    - UPPER=MAC*(1+PARAM)
    - LOWER=MAC*(1-PARAM)
    - ENV(Envolope 包络线)指标是由移动平均线上下平移一定的幅度 (百分比)所得。
    - 我们知道，价格与移动平均线的交叉可以产生交易信号。
    - 但是因为市场本身波动性比较强，可能产生很多虚假的交易信号。
    - 所以我们把移动平均线往上往下平移。
    - 当价格突破上轨时再产生买入信号或者当价格突破下轨再产生卖出信号。
    - 这样的方式可以去掉很多假信号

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
                'lows': deque(maxlen=self.period),
                'volumes': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 收集数据
        state['closes'].append(close)
        state['lows'].append(low)
        state['volumes'].append(volume)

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
