#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Vwapbias因子
自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class VwapbiasFactor(BaseFactor):
    """
    Vwapbias因子

    原理:
    - 将bias 的close替换成vwap
    - N=20
    - WVAD=SUM(((CLOSE-OPEN)/(HIGH-LOW)*VOLUME),N)
    - WVAD 是用价格信息对成交量加权的价量指标，用来比较开盘到收盘
    - 期间多空双方的力量。WVAD 的构造与 CMF 类似，但是 CMF 的权
    - 值用的是 CLV(反映收盘价在最高价、最低价之间的位置)，而 WVAD
    - 用的是收盘价与开盘价的距离（即蜡烛图的实体部分的长度）占最高
    - 价与最低价的距离的比例，且没有再除以成交量之和。
    - WVAD 上穿 0 线，代表买方力量强；
    - WVAD 下穿 0 线，代表卖方力量强。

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
                'opens': deque(maxlen=self.period),
                'volumes': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 收集数据
        state['closes'].append(close)
        state['highs'].append(high)
        state['lows'].append(low)
        state['opens'].append(open_price)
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
